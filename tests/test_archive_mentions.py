import json

import archive_mentions
import pytest
from archive_mentions import archive, archive_missing

URL = "https://example.com/talk"
COPY = f"https://web.archive.org/web/20260101000000/{URL}"


@pytest.fixture
def answers(monkeypatch):
    """Simulate the Wayback Machine. The keys are the first characters of each address."""
    replies = {}
    calls = []

    def request(url, timeout):
        calls.append(url)
        reply = next(value for prefix, value in replies.items() if url.startswith(prefix))
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(archive_mentions, "request", request)
    replies["https://archive.org/wayback/available"] = ("", b'{"archived_snapshots": {}}')
    replies["https://web.archive.org/save/"] = (COPY, b"")
    return replies, calls


def test_existing_copy_is_reused(answers):
    replies, calls = answers
    closest = {"available": True, "status": "200", "url": COPY.replace("https://web", "http://web")}
    content = json.dumps({"archived_snapshots": {"closest": closest}}).encode()
    replies["https://archive.org/wayback/available"] = ("", content)
    assert archive(URL, "web") == COPY
    assert len(calls) == 1


def test_new_copy_is_requested(answers):
    assert archive(URL, "web") == COPY


@pytest.mark.parametrize("reply", [OSError("reset"), ("https://web.archive.org/save/" + URL, b"")])
def test_failure_or_pending_capture_gives_no_copy(answers, reply):
    answers[0]["https://web.archive.org/save/"] = reply
    assert archive(URL, "web") is None


def test_login_walls_are_not_requested(answers):
    assert archive("https://www.instagram.com/p/a/", "instagram") is None
    assert answers[1] == []


def test_missing_copies_are_added_next_to_the_link(repo, add, make_record, answers):
    record = make_record()
    del record["archive_url"]
    add(record)
    assert archive_missing(repo) == 0
    saved = json.loads((repo / "data" / "mentions" / "2026-05-talk.json").read_text(encoding="utf-8"))
    assert saved["archive_url"] == COPY
    keys = list(saved)
    assert keys[keys.index("url") + 1] == "archive_url"
    assert COPY in (repo / "README.md").read_text(encoding="utf-8")
