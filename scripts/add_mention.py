"""Add a mention by answering questions. Usage: python scripts/add_mention.py [--from-issue NUMBER]

Exit codes: 0 when the mention was added, 1 on error or cancel, 2 for wrong arguments.
"""

import argparse
import re
import shutil
import subprocess
import sys
import unicodedata
from collections.abc import Callable
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from archive_mentions import archive, with_copy
from build_readme import build
from mentions import ROOT, load_schema, make_validator, to_json, write_text
from validate import validate

PLATFORM_HOSTS = {
    "linkedin.com": "linkedin",
    "lnkd.in": "linkedin",
    "instagram.com": "instagram",
    "facebook.com": "facebook",
    "fb.watch": "facebook",
    "youtube.com": "youtube",
    "youtu.be": "youtube",
    "x.com": "x",
    "twitter.com": "x",
    "open.spotify.com": "podcast",
    "podcasts.apple.com": "podcast",
}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
# Labels of .github/ISSUE_TEMPLATE/new-mention.yml and the field each one fills.
ISSUE_LABELS = {
    "Link": "url",
    "Subject": "subject",
    "Title": "title",
    "Publisher": "publisher",
    "Platform": "platform",
    "Category": "category",
    "Date": "date",
    "Summary": "summary",
    "Language": "language",
    "Highlight": "featured",
    "Tags": "tags",
    "Archived copy": "archive_url",
}


class AddError(Exception):
    """The mention could not be added. Nothing was left on disk."""


def slugify(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def suggest_id(day: str, title: str) -> str:
    return f"{day[:7]}-{slugify(title)[:50].strip('-') or 'mention'}"


def guess_platform(url: str) -> str:
    host = urlparse(url).hostname or ""
    for known, platform in PLATFORM_HOSTS.items():
        if host == known or host.endswith(f".{known}"):
            return platform
    return "web"


def split_list(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def parse_tags(text: str) -> list[str]:
    return sorted({"-".join(tag.lower().split()) for tag in split_list(text)})


def parse_issue(body: str) -> dict[str, str]:
    """Read the answers of the issue form, which GitHub stores as '### Label' followed by the value."""
    answers = {}
    for label, value in re.findall(r"^### (.+?)\s*\n(.*?)(?=^### |\Z)", body.replace("\r", ""), re.M | re.S):
        text = " ".join(value.split())
        if label in ISSUE_LABELS and text and text != "_No response_":
            answers[ISSUE_LABELS[label]] = text
    return answers


def read_issue(number: int) -> dict[str, str]:
    command = ["gh", "issue", "view", str(number), "--json", "body", "--jq", ".body"]
    try:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
    except FileNotFoundError as error:
        raise AddError("GitHub CLI (gh) is not installed") from error
    except subprocess.CalledProcessError as error:
        raise AddError(f"could not read issue {number}: {error.stderr.strip()}") from error
    return parse_issue(result.stdout)


def close_issue(number: int) -> None:
    """Close the issue of an added mention. The mention is already saved, so a failure only prints a reminder."""
    try:
        subprocess.run(["gh", "issue", "close", str(number)], cwd=ROOT, capture_output=True, check=True)
        print(f"Closed issue {number}")
    except (FileNotFoundError, subprocess.CalledProcessError):
        print(f"Could not close issue {number}. Close it on GitHub.", file=sys.stderr)


def clean_path(text: str) -> Path:
    """Accept a path typed by hand or dropped on the terminal. PowerShell adds quotes and sometimes '& '."""
    return Path(text.strip().removeprefix("& ").strip("'\"")).expanduser()


def ask(question: str, check: Callable[[str], str | None], default: str = "") -> str:
    """Ask until the answer passes. The check returns the reason for rejecting it, or None."""
    while True:
        answer = input(f"{question}{f' [{default}]' if default else ''}: ").strip() or default
        problem = check(answer)
        if problem is None:
            return answer
        print(f"  {problem}")


def ask_record(answers: dict[str, str]) -> dict:
    """Ask for every field. The answers of an issue, when given, become the defaults."""
    properties = load_schema()["properties"]
    schema_defs = load_schema()["$defs"]

    def field_check(name: str, optional: bool = False) -> Callable[[str], str | None]:
        validator = make_validator({**properties[name], "$defs": schema_defs})

        def check(value: str) -> str | None:
            if optional and not value:
                return None
            if not value:
                return "This field is required."
            problem = next(validator.iter_errors(value), None)
            if problem and problem.validator == "pattern":
                return f"Wrong format. {properties[name].get('description', '')}".strip()
            return problem.message if problem else None

        return check

    def field(name: str, question: str, default: str = "", optional: bool = False) -> str:
        choices = f" ({', '.join(properties[name]['enum'])})" if "enum" in properties[name] else ""
        return ask(question + choices, field_check(name, optional), answers.get(name, default))

    def check_tags(text: str) -> str | None:
        problem = next(make_validator(properties["tags"]).iter_errors(parse_tags(text)), None)
        return problem.message if problem else None

    record: dict = {"id": ""}
    url = field("url", "Link")
    record["subject"] = field("subject", "Subject, the owner or only the club", "owner")
    record["title"] = field("title", "Title")
    record["publisher"] = field("publisher", "Publisher")
    record["platform"] = field("platform", "Platform", guess_platform(url))
    record["category"] = field("category", "Category", "mention")
    record["date"] = field("date", "Date, YYYY-MM-DD", date.today().isoformat())
    record["url"] = url
    archive_url = field("archive_url", "Archived copy, optional", optional=True)
    if archive_url:
        record["archive_url"] = archive_url
    record["summary"] = field("summary", "Summary, why it matters")
    record["language"] = field("language", "Language", "es")
    highlight = ask(
        "Highlight at the top (y, n)",
        lambda text: None if text.lower() in {"y", "yes", "n", "no"} else "Answer y or n.",
        answers.get("featured", "n"),
    )
    record["featured"] = highlight.lower() in {"y", "yes"}
    record["tags"] = parse_tags(ask("Tags, separated by commas", check_tags, answers.get("tags", "")))

    id_check = field_check("id")

    def check_id(value: str) -> str | None:
        if (ROOT / "data" / "mentions" / f"{value}.json").exists():
            return "That id is already used."
        if not value.startswith(record["date"][:7]):
            return f"It must start with {record['date'][:7]}."
        return id_check(value)

    record["id"] = ask("Id", check_id, suggest_id(record["date"], record["title"]))
    record["assets"] = {}
    return record


def ask_files() -> dict[str, list[Path]]:
    """Ask for the backup files by kind."""

    def ask_kind(question: str, suffixes: set[str], many: bool = False) -> list[Path]:
        def parse(text: str) -> list[Path]:
            return [clean_path(item) for item in (split_list(text) if many else [text]) if item]

        def check(text: str) -> str | None:
            for path in parse(text):
                if not path.is_file():
                    return f"File not found: {path}"
                if path.suffix.lower() not in suffixes:
                    return f"Use one of these types: {', '.join(sorted(suffixes))}"
            return None

        return parse(ask(question, check))

    return {
        "thumbnail": ask_kind("Thumbnail image path, optional", IMAGE_SUFFIXES),
        "screenshots": ask_kind("Screenshot paths separated by commas, optional", IMAGE_SUFFIXES, many=True),
        "pdf": ask_kind("PDF path, optional", {".pdf"}),
    }


def save_mention(record: dict, files: dict[str, list[Path]], root: Path = ROOT) -> Path:
    """Copy the backups, write the record and rebuild. On any failure, remove what it created."""
    folder = f"assets/{record['date'][:4]}/{record['id']}"
    target = root / folder
    path = root / "data" / "mentions" / f"{record['id']}.json"
    if path.exists() or target.exists():
        raise AddError(f"{record['id']} already exists in data/mentions/ or assets/")

    copies = {}
    assets: dict = {}
    for source in files.get("thumbnail", []):
        assets["thumbnail"] = f"{folder}/thumbnail{source.suffix.lower()}"
        copies[assets["thumbnail"]] = source
    for number, source in enumerate(files.get("screenshots", []), start=1):
        name = f"{folder}/screenshot-{number}{source.suffix.lower()}"
        assets.setdefault("screenshots", []).append(name)
        copies[name] = source
    for source in files.get("pdf", []):
        assets["pdf"] = f"{folder}/document.pdf"
        copies[assets["pdf"]] = source

    try:
        target.mkdir(parents=True)
        for name, source in copies.items():
            shutil.copyfile(source, root / name)
        path.parent.mkdir(parents=True, exist_ok=True)
        write_text(path, to_json({**record, "assets": assets}))
        errors, _ = validate(root)
        if errors:
            raise AddError("\n".join(errors))
        build(root)
    except (AddError, OSError) as error:
        path.unlink(missing_ok=True)
        shutil.rmtree(target, ignore_errors=True)
        raise AddError(str(error)) from error
    return path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Add a mention by answering questions. Press Enter to accept the value in brackets.",
        epilog="Exit codes: 0 added, 1 error or cancelled, 2 wrong arguments.",
    )
    parser.add_argument(
        "--from-issue",
        type=int,
        metavar="NUMBER",
        help="take the defaults from a 'New mention' issue, and close it at the end",
    )
    args = parser.parse_args()
    try:
        record = ask_record(read_issue(args.from_issue) if args.from_issue else {})
        files = ask_files()
        if "archive_url" not in record:
            print("Looking for a copy in the Wayback Machine. It can take up to two minutes.")
            copy = archive(record["url"], record["platform"])
            if copy:
                record = with_copy(record, copy)
            else:
                print("No copy for now. Try later with: python scripts/archive_mentions.py")
        path = save_mention(record, files)
    except AddError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled. Nothing was saved.", file=sys.stderr)
        return 1
    print(f"Added {path.relative_to(ROOT).as_posix()} and rebuilt README.md")
    if args.from_issue:
        close_issue(args.from_issue)
    return 0


if __name__ == "__main__":
    sys.exit(main())
