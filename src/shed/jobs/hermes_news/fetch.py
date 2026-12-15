import calendar
import hashlib
import html
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser

from shed.jobs.hermes_news.feeds import FEEDS, HACKER_NEWS_API, Feed
from shed.jobs.hermes_news.topics import Topic


@dataclass
class Article:
    title: str
    description: str
    url: str
    publisher: str
    published: datetime
    # Derived from the URL, so the same article has the same id in every run and
    # on every day. Stories cite articles by this id, in the prompt and on disk.
    id: str = field(init=False)

    def __post_init__(self) -> None:
        self.id = hashlib.sha1(self.url.encode()).hexdigest()[:10]


# The job runs once a day; two extra hours cover feeds that publish late.
WINDOW = timedelta(hours=26)
# Newest items kept per feed, so one busy feed cannot crowd out the others.
MAX_PER_FEED = 50
MAX_DESCRIPTION = 600
HACKER_NEWS_STORIES = 30
USER_AGENT = "shed-hermes/0.1"
TIMEOUT_SECONDS = 15
TRACKING_PARAMS = ("at_medium", "at_campaign", "traffic_source", "mod")


def clean_url(raw: str) -> str:
    """Drops the fragment and tracking parameters so a story dedupes across feeds."""
    parts = urlsplit(raw)
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.startswith("utm_") and key not in TRACKING_PARAMS
    ]
    return urlunsplit(parts._replace(query=urlencode(query), fragment=""))


def plain_text(markup: str) -> str:
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", markup))).strip()
    return text[:MAX_DESCRIPTION] + "…" if len(text) > MAX_DESCRIPTION else text


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.read()


def _newest(articles: list[Article], limit: int | None = None) -> list[Article]:
    return sorted(articles, key=lambda article: article.published, reverse=True)[:limit]


def fetch_feed(feed: Feed, since: datetime) -> list[Article]:
    articles = []
    for entry in feedparser.parse(_get(feed.url)).entries:
        stamp = entry.get("published_parsed") or entry.get("updated_parsed")
        title, link = entry.get("title"), entry.get("link")
        if not (stamp and title and link):
            continue
        published = datetime.fromtimestamp(calendar.timegm(stamp), UTC)
        if published < since:
            continue
        articles.append(
            Article(
                title=plain_text(title),
                description=plain_text(entry.get("summary", "")),
                url=clean_url(link),
                publisher=feed.publisher,
                published=published,
            )
        )
    return _newest(articles, MAX_PER_FEED)


def fetch_hacker_news(since: datetime) -> list[Article]:
    def get(path: str):
        return json.loads(_get(f"{HACKER_NEWS_API}/{path}.json"))

    ids = get("topstories")[:HACKER_NEWS_STORIES]
    with ThreadPoolExecutor(max_workers=10) as pool:
        items = list(pool.map(lambda item_id: get(f"item/{item_id}"), ids))
    articles = []
    for item in items:
        if not (item and item.get("title") and item.get("url") and item.get("time")):
            continue
        published = datetime.fromtimestamp(item["time"], UTC)
        if published < since:
            continue
        articles.append(
            Article(
                title=item["title"],
                description=f"Hacker News front page, {item.get('score', 0)} points.",
                url=clean_url(item["url"]),
                publisher="Hacker News",
                published=published,
            )
        )
    return articles


def fetch_topic(topic: Topic) -> list[Article]:
    """Every article from the last day for one topic, deduped by URL, newest first."""
    since = datetime.now(UTC) - WINDOW
    with ThreadPoolExecutor(max_workers=8) as pool:
        sources = [
            (f"{feed.publisher} ({feed.url})", pool.submit(fetch_feed, feed, since))
            for feed in FEEDS[topic]
        ]
        if topic == "technology":
            sources.append(("Hacker News", pool.submit(fetch_hacker_news, since)))

    by_url: dict[str, Article] = {}
    for label, future in sources:
        try:
            found = future.result()
        except Exception as error:  # one bad feed must not stop the run
            print(f"[hermes] {topic}: skipped {label}: {error}")
            continue
        print(f"[hermes] {topic}: {len(found)} from {label}")
        for article in found:
            by_url.setdefault(article.url, article)

    return _newest(list(by_url.values()))
