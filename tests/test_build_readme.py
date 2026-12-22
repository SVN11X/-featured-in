import json
import re

import pytest
from build_readme import build, outdated, render_all


def test_build_repairs_outdated_files(repo, add, make_record):
    add(make_record())
    assert outdated(repo) == ["README.md", "data/mentions.json", ".lycheeignore"]
    build(repo)
    assert outdated(repo) == []
    assert build(repo) == []


def test_mentions_are_sorted_newest_first(repo, add, make_record):
    add(make_record(id="2024-01-old", date="2024-01-02"))
    add(make_record(id="2026-05-new"))
    add(make_record(id="2025-03-middle", date="2025-03-04"))
    compiled = json.loads(render_all(repo)["data/mentions.json"])
    assert [record["id"] for record in compiled] == ["2026-05-new", "2025-03-middle", "2024-01-old"]


def test_counters_and_highlights(repo, add, make_record):
    add(make_record(title="Newest", featured=True, platform="linkedin"))
    add(make_record(id="2025-03-old", date="2025-03-04", title="Older"))
    readme = render_all(repo)["README.md"]
    assert "**2** appearances · **2** platforms" in readme
    highlights = readme.split("## Highlights")[1].split("## About Sebastián Valderas")[0]
    assert "Newest" in highlights
    assert "Older" not in highlights
    assert "### 2026" in readme
    assert "### 2025" in readme
    assert "## About the UTEM Robotics Club" not in readme


def test_club_is_apart_and_does_not_count_as_an_appearance(repo, add, make_record):
    add(make_record(title="Mine"))
    add(make_record(id="2026-06-club", date="2026-06-01", title="Club", subject="club", platform="press"))
    readme = render_all(repo)["README.md"]
    assert "**1** appearance · **1** platform · **1** about the club" in readme
    owner, club = readme.split("## About the UTEM Robotics Club")
    assert "Mine" in owner
    assert "[Club]" not in owner
    assert "[Club]" in club


def test_links_to_original_and_backups(repo, add, make_record):
    folder = "assets/2026/2026-05-talk"
    add(make_record(assets={"pdf": f"{folder}/document.pdf", "screenshots": [f"{folder}/a.png", f"{folder}/b.png"]}))
    readme = render_all(repo)["README.md"]
    assert "[Original](<https://example.com/talk>)" in readme
    assert "[Web archive](<https://example.com/archive/talk>)" in readme
    assert f"[PDF]({folder}/document.pdf)" in readme
    assert f"[Screenshot 2]({folder}/b.png)" in readme


def test_text_cannot_inject_markup(repo, add, make_record):
    add(make_record(title="[a](b) <img src=x>"))
    readme = render_all(repo)["README.md"]
    assert r"\[a\](b) \<img src=x\>" in readme


def test_empty_repository_renders(repo):
    files = render_all(repo)
    assert "No publications yet." in files["README.md"]
    assert "## Highlights" not in files["README.md"]
    assert files["data/mentions.json"] == "[]\n"


@pytest.mark.parametrize(("language", "expected"), [("en", "## About Sebastián"), ("es", "## Sobre Sebastián")])
def test_language_comes_from_the_config(repo, add, make_record, language, expected):
    path = repo / "data" / "config.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "language": language}))
    add(make_record())
    assert expected in render_all(repo)["README.md"]


def test_third_party_links_are_ignored_by_the_link_checker(repo, add, make_record):
    add(make_record(url="https://www.linkedin.com/posts/a?b=1"))
    patterns = render_all(repo)[".lycheeignore"].splitlines()[1:]
    assert any(re.match(pattern, "https://www.linkedin.com/posts/a?b=1") for pattern in patterns)
    assert not any(re.match(pattern, "https://github.com/SVN11X") for pattern in patterns)
