"""Hermes-news, the daily news briefing.

`shed hermes-news [--local] [topic ...]`
With no topics, runs all of them.

A run has three steps, and `files.py` describes what each one writes:

1. Collect each topic's articles from its feeds and save all of them.
2. Summarize each topic into stories, in English and Spanish at once. A story
   that continues one from an earlier day is tied to it (`threads.py`).
3. Reflect on the whole day once every topic is saved: the day's thoughts.

A file already saved for today is loaded instead of being made again, so a
second run in a day costs nothing. A file that records an error is the
exception: it is made again, and a run that leaves one behind exits with an
error so that the job is retried.

`--local` is for trying out prompt changes: it reads and writes the same files
under `out/`, never the bucket, and always makes today's files again.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date, datetime, timedelta
from functools import partial
from zoneinfo import ZoneInfo

from shed.jobs.hermes_news import store
from shed.jobs.hermes_news.fetch import Article, fetch_topic
from shed.jobs.hermes_news.files import Briefing, Day
from shed.jobs.hermes_news.reflect import reflect
from shed.jobs.hermes_news.summarize import summarize_topic
from shed.jobs.hermes_news.threads import open_threads
from shed.jobs.hermes_news.topics import LANGUAGES, TOPICS, Language, Topic

News = dict[Topic, dict[Language, Briefing]]


def todays_news(today: date, selected: list[Topic], local: bool) -> News:
    """Today's briefing for every selected topic, loaded if saved and made if not."""
    day = today.isoformat()
    read = partial(store.read, local=local)

    def saved(topic: Topic) -> dict[Language, Briefing] | None:
        """Today's files for the topic, if every language is saved without an error."""
        if local:
            return None
        briefings = {}
        for language in LANGUAGES:
            text = read(f"{day}/{language}/{topic}.json")
            briefing = Briefing.model_validate_json(text) if text else None
            if briefing is None or briefing.reason == "error":
                return None
            briefings[language] = briefing
        return briefings

    def collect(topic: Topic) -> list[Article]:
        """Fetches the topic's articles and saves all of them, cited in a story or not.

        An article that yesterday's stories cited is left out, so a late or
        re-dated article is not reported twice. Stories point at articles by
        id, so an article already in today's file is kept: a later run that no
        longer sees it must not break a saved story.
        """
        yesterday = read(f"{today - timedelta(days=1)}/en/{topic}.json")
        reported = {
            article_id
            for story in (Briefing.model_validate_json(yesterday).stories if yesterday else [])
            for article_id in story.article_ids
        }
        articles = [article for article in fetch_topic(topic) if article.id not in reported]
        file = f"{day}/articles/{topic}.json"
        earlier = None if local else read(file)
        rows = {row["id"]: row for row in json.loads(earlier)} if earlier else {}
        for article in articles:
            rows[article.id] = {**asdict(article), "published": article.published.isoformat()}
        store.write(file, json.dumps(list(rows.values()), indent=2, ensure_ascii=False), local)
        return articles

    def make(topic: Topic) -> dict[Language, Briefing]:
        articles = collect(topic)
        stories, reason = None, None
        if not articles:
            reason = "no_articles"
        else:
            try:
                earlier = open_threads(today, topic, read)
                stories = summarize_topic(day, topic, articles, earlier)
                if not stories["en"]:
                    reason = "no_stories"
            except Exception as error:  # one failed topic must not cost the rest
                print(f"[hermes] {topic}: failed: {error!r}")
                reason = "error"
        briefings = {}
        for language in LANGUAGES:
            if reason:
                briefings[language] = Briefing(status="skipped", reason=reason)
            else:
                briefings[language] = Briefing(status="published", stories=stories[language])
            text = briefings[language].model_dump_json(indent=2)
            store.write(f"{day}/{language}/{topic}.json", text, local)
        continuing = sum(bool(story.previous) for story in briefings["en"].stories)
        outcome = reason or f"{len(briefings['en'].stories)} stories, {continuing} continuing"
        print(f"[hermes] {topic}: {briefings['en'].status} ({outcome})")
        return briefings

    with ThreadPoolExecutor(max_workers=len(selected)) as pool:
        # Results come back in the order of `selected`.
        news = dict(zip(selected, pool.map(saved, selected), strict=True))
        for topic in [topic for topic, briefings in news.items() if briefings]:
            print(f"[hermes] {topic}: already saved, not made again")
        pending = [topic for topic, briefings in news.items() if briefings is None]
        news.update(zip(pending, pool.map(make, pending), strict=True))
    return news


def todays_thoughts(today: date, news: News, local: bool) -> bool:
    """Writes the day's thoughts, once, when every topic of the day is saved.

    Returns False when the thoughts could not be written and should be retried.
    """
    day = today.isoformat()
    read = partial(store.read, local=local)

    if set(news) != set(TOPICS):
        print("[hermes] day: thoughts are written by a run of every topic, not this one")
        return True
    if any(briefings["en"].reason == "error" for briefings in news.values()):
        print("[hermes] day: a topic failed, so no thoughts yet")
        return True
    files = {language: f"{day}/{language}/day.json" for language in LANGUAGES}
    if not local:
        found = [read(file) for file in files.values()]
        if all(text and Day.model_validate_json(text).reason != "error" for text in found):
            print("[hermes] day: already saved, not made again")
            return True
    thoughts, reason = None, None
    try:
        thoughts = reflect(day, {topic: briefings["en"] for topic, briefings in news.items()}, read)
        if not thoughts["en"]:
            reason = "no_thoughts"
    except Exception as error:  # the briefings are saved; only the thoughts are retried
        print(f"[hermes] day: failed: {error!r}")
        reason = "error"
    for language, file in files.items():
        if reason:
            written = Day(status="skipped", reason=reason)
        else:
            written = Day(status="published", thoughts=thoughts[language])
        store.write(file, written.model_dump_json(indent=2), local)
    print(f"[hermes] day: {reason or f'{len(thoughts["en"])} thoughts'}")
    return reason != "error"


def run(args: list[str]) -> None:
    # A mistyped --local must not fall through to a run against the real bucket.
    if unknown := [arg for arg in args if arg.startswith("--") and arg != "--local"]:
        raise SystemExit(f"Unknown options: {', '.join(unknown)}")
    asked = [arg for arg in args if not arg.startswith("--")]
    if unknown := [arg for arg in asked if arg not in TOPICS]:
        raise SystemExit(f"Unknown topics: {', '.join(unknown)}")
    selected = [topic for topic in TOPICS if topic in asked] or list(TOPICS)
    local = "--local" in args

    # The briefing is dated by the morning it is sent, in the schedule's timezone.
    today = datetime.now(ZoneInfo("America/New_York")).date()
    news = todays_news(today, selected, local)
    thoughts_written = todays_thoughts(today, news, local)
    failed = [topic for topic, briefings in news.items() if briefings["en"].reason == "error"]
    published = sum(briefings["en"].status == "published" for briefings in news.values())
    print(f"[hermes] done: {published} of {len(news)} topics published")
    if failed or not thoughts_written:
        # A failing exit makes Cloud Run retry the job; what is saved is not made again.
        raise SystemExit(f"[hermes] failed: {', '.join(failed) or "the day's thoughts"}")
