import json

import find_mentions
import pytest
from add_mention import parse_issue
from find_mentions import (
    Candidate,
    issue_body,
    load_search,
    parse_alerts,
    parse_wordpress,
    search_sources,
    select_new,
    url_key,
)

NAMES = ["Sebastián Valderas"]
ALERTS = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Google Alert</title><entry>
<title type="html">Robots of &lt;b&gt;Sebastián Valderas&lt;/b&gt; &amp;amp; team @someone</title>
<link href="https://www.google.com/url?rct=j&amp;sa=t&amp;url=https://www.instagram.com/p/abc/&amp;ct=ga"/>
<published>2026-12-01T10:00:00Z</published></entry></feed>""".encode()


def post(content, link="https://example.com/a"):
    return {
        "link": link,
        "date": "2023-05-11T07:00:00",
        "title": {"rendered": "A &#8220;title&#8221;"},
        "content": content,
    }


def test_wordpress_needs_the_full_name():
    posts = [
        post({"rendered": "<p>indica <b>Sebasti&aacute;n</b> Valderas.</p>"}),
        post({"rendered": "Sebastián Pérez y Ana Valderas"}, "https://example.com/b"),
    ]
    found = parse_wordpress(json.dumps(posts).encode(), NAMES)
    assert found == [Candidate("https://example.com/a", "A “title”", "2023-05-11")]


def test_alert_gives_the_real_address_and_clean_title():
    expected = Candidate(
        "https://www.instagram.com/p/abc/", "Robots of Sebastián Valderas & team someone", "2026-12-01"
    )
    assert parse_alerts(ALERTS) == [expected]


@pytest.mark.parametrize(
    "url",
    [
        "https://es.linkedin.com/posts/a_b-1/",
        "http://www.linkedin.com/posts/a_b-1?utm_source=share&trk=x",
        "https://linkedin.com/posts/a_b-1",
    ],
)
def test_same_page_has_the_same_key(url):
    assert url_key(url) == "linkedin.com/posts/a_b-1"


def test_query_that_names_the_page_is_kept():
    assert url_key("https://www.youtube.com/watch?v=1") != url_key("https://www.youtube.com/watch?v=2")


def test_known_copied_excluded_and_invalid_pages_are_dropped():
    found = [
        Candidate("https://a.com/known/", "Other", ""),
        Candidate("https://copy.com/x", "Same: Title", ""),
        Candidate("https://www.linkedin.com/in/someone", "Profile", ""),
        Candidate("javascript:alert(1)", "Bad", ""),
        Candidate("https://a.com/new", "New", ""),
        Candidate("https://a.com/new?utm_source=x", "New again", ""),
    ]
    known = [("https://a.com/known", ""), ("https://a.com/y", "Same title")]
    assert [item.url for item in select_new(found, known, ["linkedin.com/in/"])] == ["https://a.com/new"]


def test_issue_can_be_read_by_add_mention():
    answers = parse_issue(issue_body(Candidate("https://www.instagram.com/p/abc/", "A title", "")))
    assert answers == {"url": "https://www.instagram.com/p/abc/", "title": "A title", "platform": "instagram"}


def test_failed_source_does_not_stop_the_others_or_show_its_address(monkeypatch, caplog):
    def fetch(url):
        if "bad" in url:
            raise OSError(f"cannot open {url}")
        return ALERTS

    monkeypatch.setattr(find_mentions, "fetch", fetch)
    found, failed = search_sources({"names": NAMES, "wordpress": []}, ["https://bad/secret", "https://good"])
    assert (len(found), failed) == (1, 1)
    assert "secret" not in caplog.text


def test_committed_search_settings_are_complete():
    assert all(load_search()[key] for key in ("names", "wordpress", "exclude"))
