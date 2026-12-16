"""Tests for hermes-news's own logic. Nothing here reaches the network, the
bucket or Claude: files live in a dict, and the feed and Claude steps are faked."""

import json
from datetime import UTC, date, datetime

import pytest

from shed.jobs import hermes_news
from shed.jobs.hermes_news.fetch import Article
from shed.jobs.hermes_news.files import Briefing, Day, Story, Thought
from shed.jobs.hermes_news.reflect import material
from shed.jobs.hermes_news.summarize import _answer, check_stories
from shed.jobs.hermes_news.threads import Earlier, history, open_threads
from shed.jobs.hermes_news.topics import LANGUAGES, TOPICS

TODAY = date(2026, 12, 20)


def story(headline: str, articles: list[str], thread: str, previous: str | None = None) -> Story:
    return Story(
        headline=headline, summary="...", article_ids=articles, thread=thread, previous=previous
    )


def briefing(*stories: Story) -> str:
    return Briefing(status="published", stories=list(stories)).model_dump_json()


def article(url: str) -> Article:
    return Article(
        title=url,
        description="",
        url=url,
        publisher="p",
        published=datetime(2026, 12, 19, tzinfo=UTC),
    )


def earlier(name: str, thread: str | None = None) -> Earlier:
    return Earlier(name=name, thread=thread or name, previous=None, headline="h", summary="s")


def drafts(earlier_stories: list[Earlier], *stories: dict) -> list:
    answer = _answer(earlier_stories)
    text = {"headline": "h", "summary": "s"}
    return answer(stories=[{"en": text, "es": text, **given} for given in stories]).stories


# ---------------------------------------------------------------- threads


def test_open_threads_gives_the_latest_story_of_each_thread_from_the_last_week():
    files = {
        "2026-12-12/en/world.json": briefing(story("too old", ["a"], "2026-12-12/world/1")),
        "2026-12-17/en/world.json": briefing(story("first", ["b"], "2026-12-17/world/1")),
        # 2026-12-18 is missing: the job did not run that day.
        "2026-12-19/en/world.json": briefing(
            story("other", ["c"], "2026-12-19/world/1"),
            story("second", ["d"], "2026-12-17/world/1", previous="2026-12-17/world/1"),
        ),
    }
    found = open_threads(TODAY, "world", files.get)
    assert [(s.name, s.thread) for s in found] == [
        ("2026-12-19/world/1", "2026-12-19/world/1"),
        ("2026-12-19/world/2", "2026-12-17/world/1"),
    ]


def test_history_follows_a_thread_back_past_a_week_oldest_first():
    files = {}
    previous = None
    for day in range(1, 11):
        name = f"2026-12-{day:02d}/world/1"
        files[f"2026-12-{day:02d}/en/world.json"] = briefing(
            story(f"day {day}", ["a"], "2026-12-01/world/1", previous)
        )
        previous = name
    chain = history("2026-12-10/world/1", files.get)
    assert [s.headline for s in chain] == [f"day {day}" for day in range(1, 11)]


def test_history_starts_after_a_gap_when_an_earlier_file_is_gone():
    files = {
        "2026-12-19/en/world.json": briefing(
            story("kept", ["a"], "2026-12-18/world/1", previous="2026-12-18/world/1")
        )
    }
    assert [s.headline for s in history("2026-12-19/world/1", files.get)] == ["kept"]


# ------------------------------------------------- checks after Claude answers


def test_unknown_and_repeated_article_ids_are_dropped_and_stories_renumbered():
    a, b = article("https://x/a"), article("https://x/b")
    made = check_stories(
        drafts(
            [],
            {"article_ids": ["invented"]},
            {"article_ids": [a.id, "invented", a.id, b.id]},
        ),
        "2026-12-20",
        "world",
        [a, b],
        [],
    )
    assert len(made["en"]) == 1
    assert made["en"][0].article_ids == [a.id, b.id]
    assert made["en"][0].thread == "2026-12-20/world/1"
    assert made["en"][0].previous is None


def test_a_continuing_story_joins_the_earlier_storys_thread():
    a = article("https://x/a")
    before = earlier("2026-12-19/world/2", thread="2026-12-17/world/1")
    made = check_stories(
        drafts([before], {"article_ids": [a.id], "continues": before.name}),
        "2026-12-20",
        "world",
        [a],
        [before],
    )
    assert made["en"][0].previous == "2026-12-19/world/2"
    assert made["en"][0].thread == "2026-12-17/world/1"


def test_only_one_story_can_continue_an_earlier_story():
    a = article("https://x/a")
    before = earlier("2026-12-19/world/1")
    claim = {"article_ids": [a.id], "continues": before.name}
    made = check_stories(drafts([before], claim, claim), "2026-12-20", "world", [a], [before])
    assert [s.previous for s in made["en"]] == [before.name, None]
    assert made["en"][1].thread == "2026-12-20/world/2"


def test_every_language_gets_the_same_stories():
    a = article("https://x/a")
    before = earlier("2026-12-19/world/1")
    made = check_stories(
        drafts(
            [before],
            {"article_ids": [a.id], "continues": before.name},
            {"article_ids": [a.id], "continues": None},
        ),
        "2026-12-20",
        "world",
        [a],
        [before],
    )

    def links(stories):
        return [(s.article_ids, s.thread, s.previous) for s in stories]

    assert all(links(made[language]) == links(made["en"]) for language in LANGUAGES)


def test_claude_cannot_name_an_earlier_story_that_was_not_offered():
    with pytest.raises(ValueError):
        drafts(
            [earlier("2026-12-19/world/1")],
            {"article_ids": ["a"], "continues": "2026-12-19/world/9"},
        )


# ------------------------------------------------------------ a whole run


@pytest.fixture
def run(monkeypatch):
    """Runs hermes-news against a dict of files, with the feeds and Claude faked."""

    class Run:
        files: dict[str, str] = {}
        articles = [article("https://x/a")]
        failing: set[str] = set()
        summarized: list[str] = []
        reflected = 0

        def go(self, topics=TOPICS, today=TODAY):
            news = hermes_news.todays_news(today, list(topics), local=False)
            return news, hermes_news.todays_thoughts(today, news, local=False)

    state = Run()
    state.files, state.failing, state.summarized = {}, set(), []

    def summarize(day, topic, articles, earlier_stories):
        state.summarized.append(topic)
        if topic in state.failing:
            raise RuntimeError("Claude is down")
        name = f"{day}/{topic}/1"
        return {language: [story("h", [articles[0].id], name)] for language in LANGUAGES}

    def reflect(day, briefings, read):
        state.reflected += 1
        return {language: [Thought(text="t", stories=["world/1"])] for language in LANGUAGES}

    monkeypatch.setattr(hermes_news.store, "read", lambda path, local: state.files.get(path))
    monkeypatch.setattr(
        hermes_news.store, "write", lambda path, text, local: state.files.__setitem__(path, text)
    )
    monkeypatch.setattr(hermes_news, "fetch_topic", lambda topic: list(state.articles))
    monkeypatch.setattr(hermes_news, "summarize_topic", summarize)
    monkeypatch.setattr(hermes_news, "reflect", reflect)
    return state


def test_a_second_run_in_a_day_makes_nothing_again(run):
    run.go()
    assert sorted(run.summarized) == sorted(TOPICS) and run.reflected == 1
    before = dict(run.files)
    run.go()
    assert len(run.summarized) == len(TOPICS) and run.reflected == 1
    assert run.files == before


def test_a_failed_topic_is_made_again_and_the_thoughts_wait_for_it(run):
    run.failing = {"world"}
    news, _ = run.go()
    assert news["world"]["en"].reason == "error"
    assert "2026-12-20/en/day.json" not in run.files

    run.failing, run.summarized = set(), []
    news, thoughts_written = run.go()
    assert run.summarized == ["world"]
    assert news["world"]["en"].status == "published"
    assert thoughts_written
    assert Day.model_validate_json(run.files["2026-12-20/es/day.json"]).status == "published"


def test_a_topic_missing_one_language_is_made_again(run):
    run.go()
    del run.files["2026-12-20/es/health.json"]
    run.summarized = []
    run.go()
    assert run.summarized == ["health"]


def test_a_run_of_some_topics_writes_no_thoughts(run):
    _, thoughts_written = run.go(topics=["world"])
    assert thoughts_written and run.reflected == 0
    assert "2026-12-20/en/day.json" not in run.files


def test_failed_thoughts_are_reported_and_made_again(run, monkeypatch):
    def broken(day, briefings, read):
        raise RuntimeError("Claude is down")

    working = hermes_news.reflect
    monkeypatch.setattr(hermes_news, "reflect", broken)
    _, thoughts_written = run.go()
    assert not thoughts_written
    assert Day.model_validate_json(run.files["2026-12-20/en/day.json"]).reason == "error"

    monkeypatch.setattr(hermes_news, "reflect", working)
    _, thoughts_written = run.go()
    assert thoughts_written and run.reflected == 1


def test_an_article_reported_yesterday_is_skipped_today(run):
    run.go(today=date(2026, 12, 19))
    news, _ = run.go()
    assert all(briefings["en"].reason == "no_articles" for briefings in news.values())


def test_an_article_saved_yesterday_but_never_reported_is_still_used(run):
    run.failing = set(TOPICS)
    run.go(today=date(2026, 12, 19))
    run.failing = set()
    news, _ = run.go()
    assert all(briefings["en"].status == "published" for briefings in news.values())


def test_a_refetch_keeps_the_articles_already_saved_today(run):
    run.failing = {"world"}
    run.go()
    run.failing, run.articles = set(), [article("https://x/later")]
    run.go()
    saved = json.loads(run.files["2026-12-20/articles/world.json"])
    assert [row["url"] for row in saved] == ["https://x/a", "https://x/later"]


# ---------------------------------------------------- what reflect is shown


def test_reflect_is_shown_cross_topic_links_and_histories():
    shared, alone = article("https://x/shared"), article("https://x/alone")
    rows = json.dumps(
        [
            {"id": a.id, "publisher": "p", "title": a.title, "description": "d"}
            for a in (shared, alone)
        ]
    )
    files = {
        "2026-12-20/articles/world.json": rows,
        "2026-12-20/articles/business.json": rows,
        "2026-12-19/en/world.json": briefing(story("yesterday", ["z"], "2026-12-19/world/1")),
    }
    briefings = {
        "world": Briefing(
            status="published",
            stories=[
                story("one", [shared.id], "2026-12-19/world/1", previous="2026-12-19/world/1"),
                story("two", [shared.id, alone.id], "2026-12-20/world/2"),
            ],
        ),
        "business": Briefing(
            status="published", stories=[story("three", [shared.id], "2026-12-20/business/1")]
        ),
        "health": Briefing(status="skipped", reason="no_articles"),
    }
    names, stories, shared_lines, histories = material("2026-12-20", briefings, files.get)
    assert names == ["world/1", "world/2", "business/1"]
    assert len(stories) == 3
    # Two stories in one topic citing the same article are not called the same event.
    assert shared_lines == ["world/1 and business/1"]
    assert len(histories) == 1 and "yesterday" in histories[0]
