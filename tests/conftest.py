import json
import shutil

import pytest
from mentions import ROOT


@pytest.fixture
def repo(tmp_path):
    """An empty repository with the real schema, templates and config, and no mentions."""
    for folder in ("schemas", "templates"):
        shutil.copytree(ROOT / folder, tmp_path / folder)
    (tmp_path / "data" / "mentions").mkdir(parents=True)
    shutil.copy(ROOT / "data" / "config.json", tmp_path / "data")
    return tmp_path


@pytest.fixture
def make_record():
    def make(**changes):
        record = {
            "id": "2026-05-talk",
            "subject": "owner",
            "title": "A talk",
            "publisher": "A university",
            "platform": "web",
            "category": "talk",
            "date": "2026-05-20",
            "url": "https://example.com/talk",
            "archive_url": "https://example.com/archive/talk",
            "summary": "Why it matters.",
            "language": "en",
            "featured": False,
            "tags": ["talk"],
            "assets": {},
        }
        return {**record, **changes}

    return make


@pytest.fixture
def add(repo):
    def write(record, name=None):
        path = repo / "data" / "mentions" / f"{name or record['id']}.json"
        path.write_text(json.dumps(record), encoding="utf-8")

    return write
