"""Add the missing Wayback Machine copies. Usage: python scripts/archive_mentions.py

Exit codes: 0 when every mention has a copy, 1 when some copy is missing or the data is invalid, 2 for wrong arguments.
"""

import argparse
import json
import logging
import re
import sys
import urllib.request
from pathlib import Path
from urllib.parse import quote

from build_readme import build
from mentions import ROOT, record_paths, to_json, write_text
from validate import validate

log = logging.getLogger("archive_mentions")

COPY = re.compile(r"^https?://web\.archive\.org/web/\d{14}/")
# These networks show a login page to the Wayback Machine, so a copy would be useless.
LOGIN_WALLS = {"linkedin", "instagram", "facebook"}


def request(url: str, timeout: int) -> tuple[str, bytes]:
    """Return the final address and the content."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; featured-in)"}
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as response:
        return response.url, response.read()


def find_copy(url: str) -> str | None:
    """Return the closest copy that already exists."""
    _, content = request(f"https://archive.org/wayback/available?url={quote(url, safe='')}", timeout=20)
    closest = json.loads(content).get("archived_snapshots", {}).get("closest", {})
    return closest["url"] if closest.get("available") and closest.get("status") == "200" else None


def save_copy(url: str) -> str:
    """Ask for a new copy. The answer redirects to it, unless the capture is still in progress."""
    final_url, _ = request(f"https://web.archive.org/save/{url}", timeout=120)
    return final_url


def archive(url: str, platform: str) -> str | None:
    """Return the address of a copy, or None. A missing copy never stops the caller, so it only logs why."""
    if platform in LOGIN_WALLS:
        log.warning("%s asks for a login, so it cannot be archived. Keep a screenshot", platform)
        return None
    for step in (find_copy, save_copy):
        try:
            copy = step(url)
        except (OSError, ValueError) as error:
            log.warning("the Wayback Machine did not answer: %s", error)
            continue
        if copy and COPY.match(copy):
            return copy.replace("http://", "https://", 1)
    return None


def with_copy(record: dict, copy: str) -> dict:
    """Place the copy next to the original link."""
    items = [(key, value) for key, value in record.items() if key != "archive_url"]
    position = [key for key, _ in items].index("url") + 1
    return dict([*items[:position], ("archive_url", copy), *items[position:]])


def archive_missing(root: Path = ROOT) -> int:
    """Archive every mention without a copy and return how many still miss one."""
    missing = 0
    for path in record_paths(root):
        record = json.loads(path.read_text(encoding="utf-8"))
        if "archive_url" in record or record["platform"] in LOGIN_WALLS:
            continue
        copy = archive(record["url"], record["platform"])
        if copy:
            write_text(path, to_json(with_copy(record, copy)))
            log.info("%s: archived", path.stem)
        else:
            missing += 1
            log.warning("%s: no copy yet", path.stem)
    build(root)
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Save in the Wayback Machine every mention that has no copy. It can take a minute for each one.",
        epilog="Exit codes: 0 nothing is missing, 1 a copy is missing or the data is invalid, 2 wrong arguments.",
    )
    parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    errors, _ = validate()
    for message in errors:
        log.error(message)
    if errors:
        return 1
    return 1 if archive_missing() else 0


if __name__ == "__main__":
    sys.exit(main())
