"""Shared access to the mention records. The other scripts import it, it is not a command."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parent.parent


def load_schema(root: Path = ROOT) -> dict:
    return json.loads((root / "schemas" / "mention.schema.json").read_text(encoding="utf-8"))


def make_validator(schema: dict) -> Draft202012Validator:
    """Build a validator that also checks real calendar dates, which JSON Schema skips by default."""
    return Draft202012Validator(schema, format_checker=FormatChecker(["date"]))


def record_paths(root: Path = ROOT) -> list[Path]:
    return sorted((root / "data" / "mentions").glob("*.json"))


def load_mentions(root: Path = ROOT) -> list[dict]:
    """Return every record, newest first. The id breaks ties so the order never depends on the disk."""
    records = [json.loads(path.read_text(encoding="utf-8")) for path in record_paths(root)]
    return sorted(records, key=lambda record: (record["date"], record["id"]), reverse=True)


def to_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")
