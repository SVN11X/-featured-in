import builtins
import json

import add_mention
import pytest
from add_mention import AddError, clean_path, guess_platform, parse_issue, parse_tags, save_mention, suggest_id
from mentions import ROOT, load_schema

FORM = (ROOT / ".github" / "ISSUE_TEMPLATE" / "new-mention.yml").read_text(encoding="utf-8")


def test_suggested_id_has_no_accents_or_symbols():
    assert suggest_id("2026-11-03", "¡Titulación: Robot Ñandú!") == "2026-11-titulacion-robot-nandu"


@pytest.mark.parametrize(
    ("url", "platform"),
    [
        ("https://www.linkedin.com/posts/a", "linkedin"),
        ("https://youtu.be/a", "youtube"),
        ("https://x.com/a", "x"),
        ("https://m.facebook.com/a", "facebook"),
        ("https://netflix.com/a", "web"),
    ],
)
def test_platform_is_guessed_from_the_host(url, platform):
    assert guess_platform(url) == platform


def test_tags_are_normalized():
    assert parse_tags("Robotics, machine Learning, robotics,") == ["machine-learning", "robotics"]


@pytest.mark.parametrize("text", ["a b.png", '"a b.png"', "& 'a b.png'"])
def test_dropped_paths_are_cleaned(text):
    assert clean_path(text).name == "a b.png"


def test_issue_answers_are_read():
    body = "### Link\r\n\r\nhttps://example.com/a\r\n\r\n### Title\r\n\r\n_No response_\r\n\r\n### Highlight\r\n\r\nyes"
    assert parse_issue(body) == {"url": "https://example.com/a", "featured": "yes"}


def test_issue_form_matches_the_code_and_the_schema():
    for label in add_mention.ISSUE_LABELS:
        assert f"      label: {label}\n" in FORM
    for name in ("subject", "platform", "category"):
        assert f"options: [{', '.join(load_schema()['properties'][name]['enum'])}]" in FORM


def test_save_copies_backups_and_rebuilds(repo, tmp_path, make_record):
    shot = tmp_path / "Shot 1.PNG"
    shot.write_bytes(b"image")
    save_mention(make_record(), {"screenshots": [shot]}, repo)
    compiled = json.loads((repo / "data" / "mentions.json").read_text(encoding="utf-8"))
    asset = compiled[0]["assets"]["screenshots"][0]
    assert asset == "assets/2026/2026-05-talk/screenshot-1.png"
    assert (repo / asset).read_bytes() == b"image"
    assert "A talk" in (repo / "README.md").read_text(encoding="utf-8")


def test_failed_save_leaves_nothing_behind(repo, make_record):
    with pytest.raises(AddError):
        save_mention(make_record(platform="myspace"), {}, repo)
    assert list((repo / "data" / "mentions").iterdir()) == []
    assert not (repo / "assets" / "2026" / "2026-05-talk").exists()


def test_existing_mention_is_never_overwritten(repo, make_record):
    path = save_mention(make_record(), {}, repo)
    before = path.read_bytes()
    with pytest.raises(AddError, match="already exists"):
        save_mention(make_record(title="Other"), {}, repo)
    assert path.read_bytes() == before


@pytest.mark.parametrize(("copy", "closed"), [("https://web.archive.org/web/20260101000000/a", True), (None, False)])
def test_command_adds_the_copy_and_closes_the_issue(monkeypatch, repo, make_record, copy, closed):
    record = make_record()
    del record["archive_url"]
    saved, issues = [], []
    monkeypatch.setattr("sys.argv", ["add_mention.py", *(["--from-issue", "12"] if closed else [])])
    monkeypatch.setattr(add_mention, "read_issue", lambda number: {})
    monkeypatch.setattr(add_mention, "ask_record", lambda answers: record)
    monkeypatch.setattr(add_mention, "ask_files", lambda: {})
    monkeypatch.setattr(add_mention, "archive", lambda url, platform: copy)
    monkeypatch.setattr(add_mention, "save_mention", lambda item, files: saved.append(item) or ROOT / "x.json")
    monkeypatch.setattr(add_mention, "close_issue", issues.append)
    assert add_mention.main() == 0
    assert saved[0].get("archive_url") == copy
    assert issues == ([12] if closed else [])


def test_invalid_answers_are_asked_again(monkeypatch):
    answers = iter(
        ["nope", "https://youtu.be/a", "", "My talk", "A channel", "", "talk", "2026-02-30", "2026-02-03"]
        + ["", "Why.", "", "y", "AI, Talks", ""]
    )
    monkeypatch.setattr(builtins, "input", lambda question: next(answers))
    record = add_mention.ask_record({})
    assert record["id"] == "2026-02-my-talk"
    assert record["subject"] == "owner"
    assert record["platform"] == "youtube"
    assert record["language"] == "es"
    assert record["featured"] is True
    assert record["tags"] == ["ai", "talks"]
    assert "archive_url" not in record
