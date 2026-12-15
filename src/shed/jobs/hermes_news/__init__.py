"""Hermes, the daily news briefing: fetch feeds, summarize per topic, save to the bucket.

`shed hermes-news [--local] [topic ...]`
With no topics, runs all of them.

- `--local` is for trying out prompt changes: it never reads or writes the
  bucket, always calls Claude, and writes the same JSON files under `out/`.

Every article fetched for a topic is saved in `<date>/articles/<topic>.json`,
whether or not a story cites it. Stories hold only article ids; the title,
publisher and link of each id are in that file.

Without `--local`, a topic already in the bucket for today is loaded instead of
being written again, so running hermes twice in a day costs nothing the second
time.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime
from itertools import product
from zoneinfo import ZoneInfo

from shed.jobs.hermes_news import store
from shed.jobs.hermes_news.fetch import Article, fetch_topic
from shed.jobs.hermes_news.summarize import summarize_topic
from shed.jobs.hermes_news.topics import LANGUAGES, TOPICS, Language, Topic
from shed.jobs.hermes_news.validate import Briefing, check_stories


def todays_briefings(selected: list[Topic], local: bool):
    """Today's briefing for every (topic, language) pair.

    A pair already in the bucket is loaded; the rest are made and saved. With
    `local`, nothing is loaded and everything is made and written to `out/`.
    """
    # The briefing is dated by the morning it is sent, in the schedule's timezone.
    date = datetime.now(ZoneInfo("America/New_York")).date().isoformat()

    def path(topic: Topic, language: Language) -> str:
        return f"{date}/{language}/{topic}.json"

    def save(file: str, text: str) -> None:
        if local:
            store.write_local(file, text)
        else:
            store.write(file, text)

    def collect(topic: Topic) -> list[Article]:
        """Fetches a topic's articles and saves all of them, cited in a story or not.

        Stories point at these by id, so an article already in today's file is
        kept: a later run that no longer sees it must not break a saved story.
        """
        articles = fetch_topic(topic)
        file = f"{date}/articles/{topic}.json"
        earlier = None if local else store.read(file)
        rows = {row["id"]: row for row in json.loads(earlier)} if earlier else {}
        for article in articles:
            details = asdict(article)
            rows[article.id] = {
                "id": details.pop("id"),
                **details,
                "published": article.published.isoformat(),
            }
        save(file, json.dumps(list(rows.values()), indent=2, ensure_ascii=False))
        return articles

    def saved(topic: Topic, language: Language) -> Briefing | None:
        """Today's file for this pair if it is already in the bucket.

        A file skipped because of an error does not count: that topic is tried
        again, so a rerun repairs a failed run instead of repeating its failure.
        """
        if local:
            return None
        text = store.read(path(topic, language))
        briefing = Briefing.model_validate_json(text) if text else None
        return None if briefing and briefing.reason == "error" else briefing

    pairs = list(product(selected, LANGUAGES))  # [("world", "en"), ("world", "es"), ...]
    with ThreadPoolExecutor(max_workers=len(pairs)) as pool:
        # Look every pair up at the same time; results come back in the order of `pairs`.
        found = pool.map(lambda pair: saved(*pair), pairs)
        briefings = dict(zip(pairs, found, strict=True))
        for (topic, language), briefing in briefings.items():
            if briefing:
                print(f"[hermes] {topic}/{language}: already in the bucket, not rerun")
        pending = [pair for pair, briefing in briefings.items() if briefing is None]
        if not pending:
            return briefings

        # Only topics still to write are fetched.
        topics_to_fetch = list(dict.fromkeys(topic for topic, _ in pending))
        articles_found = pool.map(collect, topics_to_fetch)
        fetched = dict(zip(topics_to_fetch, articles_found, strict=True))

        def summarize(topic: Topic, language: Language) -> Briefing:
            articles = fetched[topic]
            if not articles:
                return Briefing(status="skipped", reason="no_articles")
            try:
                stories = check_stories(summarize_topic(topic, language, articles), articles)
            except Exception as error:  # one failed topic must not cost the rest
                print(f"[hermes] {topic}/{language}: failed: {error!r}")
                return Briefing(status="skipped", reason="error")
            if not stories:
                return Briefing(status="skipped", reason="no_stories")
            return Briefing(status="published", stories=stories)

        def brief(topic: Topic, language: Language) -> Briefing:
            briefing = summarize(topic, language)
            file = path(topic, language)
            save(file, briefing.model_dump_json(indent=2))
            outcome = briefing.reason or f"{len(briefing.stories)} stories"
            where = f"{store.LOCAL_ROOT}/{file}" if local else "the bucket"
            print(f"[hermes] {topic}/{language}: {briefing.status} ({outcome}), saved to {where}")
            return briefing

        made = pool.map(lambda pair: brief(*pair), pending)
        briefings.update(zip(pending, made, strict=True))
    return briefings


def run(args: list[str]) -> None:
    # A mistyped --local must not fall through to a run against the real bucket.
    if unknown := [arg for arg in args if arg.startswith("--") and arg != "--local"]:
        raise SystemExit(f"Unknown options: {', '.join(unknown)}")
    asked = [arg for arg in args if not arg.startswith("--")]
    if unknown := [arg for arg in asked if arg not in TOPICS]:
        raise SystemExit(f"Unknown topics: {', '.join(unknown)}")
    selected = [topic for topic in TOPICS if topic in asked] or list(TOPICS)

    briefings = todays_briefings(selected, local="--local" in args)
    published = sum(briefing.status == "published" for briefing in briefings.values())
    print(f"[hermes] done: {published} of {len(briefings)} briefings published")
