"""Validate every record in data/mentions/. Usage: python scripts/validate.py [--check-urls]

Exit codes: 0 when the data is valid, 1 when there are errors, 2 for wrong arguments.
"""

import argparse
import json
import logging
import sys
import urllib.error
import urllib.request
from pathlib import Path

from mentions import ROOT, load_schema, make_validator, record_paths

log = logging.getLogger("validate")

DEAD_STATUSES = {404, 410}


def asset_paths(record: dict) -> list[str]:
    assets = record["assets"]
    single = [assets[key] for key in ("thumbnail", "pdf") if key in assets]
    return single + assets.get("screenshots", [])


def has_backup(record: dict) -> bool:
    """A thumbnail alone does not preserve the publication, so it does not count."""
    assets = record["assets"]
    return bool(record.get("archive_url") or assets.get("screenshots") or assets.get("pdf"))


def validate(root: Path = ROOT) -> tuple[list[str], list[str]]:
    """Return the errors and warnings of all the records."""
    errors: list[str] = []
    warnings: list[str] = []
    validator = make_validator(load_schema(root))
    seen: dict[str, str] = {}

    for path in record_paths(root):
        name = path.name
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            errors.append(f"{name}: not valid UTF-8 JSON. {error}")
            continue

        problems = sorted(validator.iter_errors(record), key=lambda problem: problem.json_path)
        if problems:
            errors += [f"{name}: {problem.json_path}: {problem.message}" for problem in problems]
            continue

        record_id = record["id"]
        if record_id in seen:
            errors.append(f"{name}: id '{record_id}' is already used in {seen[record_id]}")
        seen.setdefault(record_id, name)
        if path.stem != record_id:
            errors.append(f"{name}: the file must be named {record_id}.json")
        if not record_id.startswith(record["date"][:7]):
            errors.append(f"{name}: the id must start with {record['date'][:7]}, the month of its date")

        folder = f"assets/{record['date'][:4]}/{record_id}/"
        for asset in asset_paths(record):
            if not asset.startswith(folder):
                errors.append(f"{name}: {asset} must be inside {folder}")
            elif not (root / asset).is_file():
                errors.append(f"{name}: {asset} does not exist")
        if not has_backup(record):
            warnings.append(f"{name}: no backup. Add a screenshot, a PDF or an archive_url")

    return errors, warnings


def check_url(url: str) -> tuple[str, str]:
    """Return ("ok" | "warning" | "error", detail) for a link.

    Only 404 and 410 prove that a page is gone. LinkedIn answers 999 and Instagram answers 429 or
    redirects to a login page to any script, so every other failure is only a warning.
    """
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (link check)"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            final_url = response.url
    except urllib.error.HTTPError as error:
        return ("error" if error.code in DEAD_STATUSES else "warning"), f"HTTP {error.code}"
    except (OSError, ValueError) as error:
        return "warning", f"could not be reached: {error}"
    if "login" in final_url and "login" not in url:
        return "warning", "redirects to a login page"
    return "ok", ""


def check_urls(root: Path = ROOT) -> tuple[list[str], list[str]]:
    """Check the links of valid records. A dead link with a backup is only a warning."""
    errors: list[str] = []
    warnings: list[str] = []
    for path in record_paths(root):
        record = json.loads(path.read_text(encoding="utf-8"))
        for field in ("url", "archive_url"):
            if field not in record:
                continue
            level, detail = check_url(record[field])
            if level == "ok":
                continue
            message = f"{path.name}: {field} {detail}"
            if level == "error" and not has_backup(record):
                errors.append(f"{message}, and there is no backup")
            else:
                warnings.append(message)
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate the records in data/mentions/.",
        epilog="Exit codes: 0 valid, 1 errors found, 2 wrong arguments.",
    )
    parser.add_argument("--check-urls", action="store_true", help="also request every link (needs network)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    errors, warnings = validate()
    if args.check_urls and not errors:
        url_errors, url_warnings = check_urls()
        errors += url_errors
        warnings += url_warnings
    for message in warnings:
        log.warning(message)
    for message in errors:
        log.error(message)
    log.info("%d records, %d errors, %d warnings", len(record_paths()), len(errors), len(warnings))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
