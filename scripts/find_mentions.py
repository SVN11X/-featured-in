"""Look for new publications about the owner. Usage: python scripts/find_mentions.py [--create-issues]

It reads the search of the WordPress sites listed in data/config.json and the Google Alerts feeds in
the ALERT_FEEDS environment variable. It never opens LinkedIn, Instagram or Facebook, which forbid
robots: their public posts arrive through Google Alerts.

Exit codes: 0 when every source answered, 1 when a source or an issue failed, 2 for wrong arguments.
"""

import argparse
import html
import json
import logging
import os
import re
import string
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from typing import NamedTuple
from urllib.parse import parse_qs, parse_qsl, quote, unquote, urlencode, urlsplit

from add_mention import guess_platform, parse_issue, slugify
from mentions import ROOT, load_mentions, load_schema, make_validator

log = logging.getLogger("find_mentions")

ATOM = "{http://www.w3.org/2005/Atom}"
TRACKING = re.compile(r"^(utm_.*|igshid|igsh|fbclid|gclid|trk|rcm)$")
MAX_ISSUES = 10
ATTEMPTS = 3


class Candidate(NamedTuple):
    url: str
    title: str
    date: str


def plain_text(markup: str) -> str:
    """Return one line of text. It drops '@' so that an issue never notifies a stranger."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(markup)))
    return " ".join(text.replace("@", "").split())


def fold(text: str) -> str:
    """Lowercase and drop accents, because many sites write the name without them."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def url_key(url: str) -> str:
    """Return a form that is equal for the same page with another subdomain, tracking or final slash."""
    parts = urlsplit(url)
    host = re.sub(r"^(www|m|[a-z]{2}(-[a-z]{2})?)\.(?=[^.]+\.)", "", (parts.hostname or "").lower())
    query = urlencode([(key, value) for key, value in parse_qsl(parts.query) if not TRACKING.match(key)])
    return f"{host}{unquote(parts.path).rstrip('/')}{'?' + query if query else ''}"


def read(request: urllib.request.Request) -> bytes:
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def fetch(url: str) -> bytes:
    """Download a page. It tries again after a timeout, but not when the site gives an answer."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; featured-in)"})
    for attempt in range(1, ATTEMPTS):
        try:
            return read(request)
        except urllib.error.HTTPError:
            raise
        except OSError:
            time.sleep(5 * attempt)
    return read(request)


def parse_wordpress(payload: bytes, names: list[str]) -> list[Candidate]:
    """Keep the posts that contain a full name. The site search also matches single words."""
    found = []
    for post in json.loads(payload):
        title = plain_text(post["title"]["rendered"])
        text = f"{title} {plain_text(post['content']['rendered'])}"
        if any(fold(name) in fold(text) for name in names):
            found.append(Candidate(post["link"], title, post["date"][:10]))
    return found


def parse_alerts(payload: bytes) -> list[Candidate]:
    """Read a Google Alerts feed. Each link is a Google redirect that holds the real address."""
    found = []
    for entry in ElementTree.fromstring(payload).iter(f"{ATOM}entry"):
        link = entry.find(f"{ATOM}link")
        href = link.get("href", "") if link is not None else ""
        url = parse_qs(urlsplit(href).query).get("url", [href])[0]
        title = plain_text(entry.findtext(f"{ATOM}title", ""))
        found.append(Candidate(url, title, entry.findtext(f"{ATOM}published", "")[:10]))
    return found


def search_sources(search: dict, feeds: list[str]) -> tuple[list[Candidate], int]:
    """Return what every source found and how many sources failed."""
    found: list[Candidate] = []
    failed = 0
    for site in search["wordpress"]:
        for name in search["names"]:
            query = urlencode({"search": name, "per_page": 50, "_fields": "link,title,date,content"})
            try:
                found += parse_wordpress(fetch(f"{site}/wp-json/wp/v2/posts?{query}"), search["names"])
            except (OSError, ValueError, KeyError, TypeError) as error:
                log.error("%s failed: %s", site, error)
                failed += 1
    for number, feed in enumerate(feeds, start=1):
        try:
            found += parse_alerts(fetch(feed))
        except (OSError, ValueError, ElementTree.ParseError) as error:
            # The address of a feed is private, so the public log shows only its position.
            log.error("alert feed %d failed: %s", number, type(error).__name__)
            failed += 1
    return found, failed


def copy_key(url: str, title: str) -> str:
    """Return the title when it can identify a copy of an article on another site, or an empty text.

    Social networks repeat titles, and short ones such as "Instagram" say nothing about the page.
    """
    slug = slugify(title)
    return slug if guess_platform(url) == "web" and slug.count("-") >= 3 else ""


def select_new(found: list[Candidate], known: list[tuple[str, str]], excluded: list[str]) -> list[Candidate]:
    """Drop invalid, excluded and known pages, and copies of an article on another site."""
    schema = load_schema()
    link = make_validator({**schema["properties"]["url"], "$defs": schema["$defs"]})
    urls = {url_key(url) for url, _ in known}
    titles = {copy_key(url, title) for url, title in known} - {""}
    new = []
    for candidate in found:
        candidate = candidate._replace(url=quote(candidate.url, safe=string.punctuation))
        key, title = url_key(candidate.url), copy_key(candidate.url, candidate.title)
        if not link.is_valid(candidate.url) or any(key.startswith(prefix) for prefix in excluded):
            continue
        if key in urls or title in titles:
            continue
        urls.add(key)
        if title:
            titles.add(title)
        new.append(candidate)
    return new


def issue_body(candidate: Candidate) -> str:
    """Use the headings of the issue form, so add_mention.py --from-issue can read it."""
    answers = {
        "Link": candidate.url,
        "Title": candidate.title[:200],
        "Platform": guess_platform(candidate.url),
        "Date": candidate.date,
    }
    sections = [f"### {label}\n\n{value or '_No response_'}" for label, value in answers.items()]
    note = "Found by `scripts/find_mentions.py`. Close this issue to discard it. It will not come back."
    return "\n\n".join([*sections, "### Note", note]) + "\n"


def run_gh(*arguments: str, text: str | None = None) -> str:
    result = subprocess.run(
        ["gh", *arguments], cwd=ROOT, input=text, capture_output=True, text=True, encoding="utf-8", check=True
    )
    return result.stdout


def known_from_issues() -> list[tuple[str, str]]:
    """Read open and closed issues, so a discarded page is never proposed again."""
    issues = json.loads(run_gh("issue", "list", "--state", "all", "--limit", "1000", "--json", "body"))
    answers = [parse_issue(issue["body"]) for issue in issues]
    return [(answer["url"], answer.get("title", "")) for answer in answers if "url" in answer]


def load_search(root: Path = ROOT) -> dict:
    return json.loads((root / "data" / "config.json").read_text(encoding="utf-8"))["search"]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Look for new publications about the owner and list them.",
        epilog="Exit codes: 0 every source answered, 1 a source or an issue failed, 2 wrong arguments.",
    )
    parser.add_argument("--create-issues", action="store_true", help="open one issue for each page (needs gh)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    search = load_search()
    feeds = os.environ.get("ALERT_FEEDS", "").split()
    if not feeds:
        log.warning("ALERT_FEEDS is empty, so social networks are not covered. See CONTRIBUTING.md")
    known = [(record["url"], record["title"]) for record in load_mentions()]
    try:
        if args.create_issues:
            known += known_from_issues()
        found, failed = search_sources(search, feeds)
        new = select_new(found, known, search["exclude"])
        for candidate in new[:MAX_ISSUES]:
            log.info("new: %s", candidate.url)
            if args.create_issues:
                title = f"mention: {candidate.title[:100] or candidate.url}"
                run_gh("issue", "create", "--title", title, "--body-file", "-", text=issue_body(candidate))
    except FileNotFoundError:
        log.error("GitHub CLI (gh) is not installed")
        return 1
    except subprocess.CalledProcessError as error:
        log.error("GitHub CLI failed: %s", error.stderr.strip())
        return 1
    if len(new) > MAX_ISSUES:
        log.warning("%d more pages wait for the next run", len(new) - MAX_ISSUES)
    log.info("%d found, %d new, %d sources failed", len(found), len(new), failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
