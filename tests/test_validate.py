import io
import urllib.error
import urllib.request

import pytest
import validate as module
from mentions import load_schema, make_validator
from validate import check_url, check_urls, validate


def test_schema_is_valid():
    make_validator(load_schema()).check_schema(load_schema())


def test_committed_data_is_valid():
    assert validate()[0] == []


def test_valid_record_has_no_errors_or_warnings(repo, add, make_record):
    add(make_record())
    assert validate(repo) == ([], [])


@pytest.mark.parametrize(
    "change",
    [
        {"date": "2026-02-30"},
        {"date": "20-05-2026"},
        {"platform": "myspace"},
        {"subject": "someone"},
        {"category": "unknown"},
        {"url": "example.com/talk"},
        {"url": "javascript:alert(1)"},
        {"tags": ["Upper"]},
        {"language": "english"},
        {"featured": "yes"},
        {"title": ""},
        {"summary": "two\nlines"},
        {"extra": 1},
        {"id": "Talk"},
        {"assets": {"pdf": "assets/2026/../secret.pdf"}},
        {"assets": {"thumbnail": "assets/2026/2026-05-talk/page.html"}},
    ],
)
def test_schema_rejects(repo, add, make_record, change):
    add(make_record(**change), name="2026-05-talk")
    assert validate(repo)[0]


def test_missing_field_is_rejected(repo, add, make_record):
    record = make_record()
    del record["publisher"]
    add(record)
    assert "'publisher' is a required property" in validate(repo)[0][0]


def test_broken_json_is_reported(repo):
    (repo / "data" / "mentions" / "broken.json").write_text("{", encoding="utf-8")
    assert "not valid UTF-8 JSON" in validate(repo)[0][0]


def test_duplicate_id_is_reported(repo, add, make_record):
    add(make_record())
    add(make_record(), name="copy")
    assert any("already used" in error for error in validate(repo)[0])


def test_id_must_match_the_month(repo, add, make_record):
    add(make_record(id="2025-05-talk"))
    assert any("must start with 2026-05" in error for error in validate(repo)[0])


def test_asset_must_exist_in_its_own_folder(repo, add, make_record):
    add(
        make_record(
            assets={"pdf": "assets/2026/2026-05-talk/document.pdf", "thumbnail": "assets/2026/2026-05-other/a.png"}
        )
    )
    errors = validate(repo)[0]
    assert any("does not exist" in error for error in errors)
    assert any("must be inside" in error for error in errors)


def test_record_without_backup_is_a_warning(repo, add, make_record):
    record = make_record()
    del record["archive_url"]
    add(record)
    errors, warnings = validate(repo)
    assert errors == []
    assert "no backup" in warnings[0]


@pytest.mark.parametrize(
    ("status", "level"), [(999, "warning"), (429, "warning"), (403, "warning"), (500, "warning"), (404, "error")]
)
def test_blocked_links_are_warnings(monkeypatch, status, level):
    def fail(request, timeout):
        raise urllib.error.HTTPError(request.full_url, status, "", {}, io.BytesIO())

    monkeypatch.setattr(urllib.request, "urlopen", fail)
    assert check_url("https://example.com")[0] == level


def test_login_wall_is_a_warning(monkeypatch):
    response = io.BytesIO()
    response.url = "https://www.instagram.com/accounts/login/"
    monkeypatch.setattr(urllib.request, "urlopen", lambda request, timeout: response)
    assert check_url("https://www.instagram.com/p/1/")[0] == "warning"


def test_dead_link_is_an_error_only_without_backup(repo, add, make_record, monkeypatch):
    monkeypatch.setattr(module, "check_url", lambda url: ("error", "HTTP 404"))
    unprotected = make_record(id="2026-05-lost")
    del unprotected["archive_url"]
    add(make_record())
    add(unprotected)
    errors, warnings = check_urls(repo)
    assert [error.split(":")[0] for error in errors] == ["2026-05-lost.json"]
    assert len(warnings) == 2
