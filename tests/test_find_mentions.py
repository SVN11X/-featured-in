import json
import urllib.error
import urllib.request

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


def test_name_without_accents_is_found():
    posts = [post({"rendered": "indica SEBASTIAN VALDERAS."})]
    assert len(parse_wordpress(json.dumps(posts).encode(), NAMES)) == 1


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
        "https://es-la.linkedin.com/posts/a%5Fb-1",
    ],
)
def test_same_page_has_the_same_key(url):
    assert url_key(url) == "linkedin.com/posts/a_b-1"


def test_query_that_names_the_page_is_kept():
    assert url_key("https://www.youtube.com/watch?v=1") != url_key("https://www.youtube.com/watch?v=2")


def test_known_copied_excluded_and_invalid_pages_are_dropped():
    found = [
        Candidate("https://a.com/known/", "Other", ""),
        Candidate("https://copy.com/x", "The same: Long title", ""),
        Candidate("https://www.linkedin.com/in/someone", "Profile", ""),
        Candidate("javascript:alert(1)", "Bad", ""),
        Candidate("https://a.com/new", "New", ""),
        Candidate("https://a.com/new?utm_source=x", "New again", ""),
    ]
    known = [("https://a.com/known", ""), ("https://a.com/y", "The same long title")]
    assert [item.url for item in select_new(found, known, ["linkedin.com/in/"])] == ["https://a.com/new"]


def test_repeated_title_only_means_a_copy_on_news_sites():
    found = [
        Candidate("https://a.com/1", "Instagram", ""),
        Candidate("https://b.com/2", "Instagram", ""),
        Candidate("https://linkedin.com/posts/1", "UTEM on LinkedIn: robots and more", ""),
        Candidate("https://linkedin.com/posts/2", "UTEM on LinkedIn: robots and more", ""),
    ]
    assert select_new(found, [], []) == found


def test_address_with_accents_is_kept():
    found = [Candidate("https://linkedin.com/posts/tecnol\u00f3gica_1", "A post", "")]
    assert select_new(found, [], [])[0].url == "https://linkedin.com/posts/tecnol%C3%B3gica_1"


def test_slow_site_is_tried_again(monkeypatch):
    calls = []

    def fail(request, timeout):
        calls.append(request)
        raise urllib.error.URLError("timed out")

    monkeypatch.setattr(urllib.request, "urlopen", fail)
    monkeypatch.setattr(find_mentions.time, "sleep", lambda seconds: None)
    with pytest.raises(urllib.error.URLError):
        find_mentions.fetch("https://example.com")
    assert len(calls) == find_mentions.ATTEMPTS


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
