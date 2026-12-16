import json
from collections import defaultdict
from typing import Literal

from pydantic import create_model

from shed.jobs.hermes_news.claude import ask
from shed.jobs.hermes_news.files import Briefing, Thought
from shed.jobs.hermes_news.prompts import reflect_request
from shed.jobs.hermes_news.threads import Read, history
from shed.jobs.hermes_news.topics import LANGUAGES, Language, Topic


def material(
    day: str, briefings: dict[Topic, Briefing], read: Read
) -> tuple[list[str], list[str], list[str], list[str]]:
    """What Claude is shown about the day: names, stories, shared articles, histories.

    Each story is named `<topic>/<number>` and listed with the articles it
    cites. The last two are what code already knows for certain: which stories
    in different topics cite the same article, and the full history of every
    story that continues from an earlier day.
    """
    names, stories, histories = [], [], []
    cited_by: dict[str, dict[Topic, str]] = defaultdict(dict)  # article id -> topic -> story
    for topic, briefing in briefings.items():
        saved = read(f"{day}/articles/{topic}.json")
        articles = {article["id"]: article for article in json.loads(saved or "[]")}
        for number, story in enumerate(briefing.stories, start=1):
            name = f"{topic}/{number}"
            names.append(name)
            sources = "\n".join(
                f"  {article['publisher']} | {article['title']} | {article['description']}"
                for article_id in story.article_ids
                if (article := articles.get(article_id))
            )
            stories.append(f"{name} | {story.headline}\n{story.summary}\n{sources}")
            for article_id in story.article_ids:
                cited_by[article_id].setdefault(topic, name)
            if story.previous:
                before = "\n".join(
                    f"  {earlier.day} | {earlier.headline}\n  {earlier.summary}"
                    for earlier in history(story.previous, read)
                )
                histories.append(f"{name} continues these earlier stories:\n{before}")
    shared = sorted({" and ".join(by.values()) for by in cited_by.values() if len(by) > 1})
    return names, stories, shared, histories


def reflect(
    day: str, briefings: dict[Topic, Briefing], read: Read
) -> dict[Language, list[Thought]]:
    """One Claude call: the whole day's stories in, the day's thoughts out."""
    names, stories, shared, histories = material(day, briefings, read)
    if not names:
        return {language: [] for language in LANGUAGES}
    # A note can only name today's stories, so it can never point at one that does not exist.
    note = create_model("Note", en=(str, ...), es=(str, ...), stories=(list[Literal[*names]], ...))
    answer = ask(
        reflect_request("\n\n".join(stories), "\n".join(shared), "\n\n".join(histories)),
        create_model("Notes", notes=(list[note], ...)),
        label="day",
    )
    return {
        language: [
            Thought(text=getattr(note, language), stories=list(dict.fromkeys(note.stories)))
            for note in answer.notes
        ]
        for language in LANGUAGES
    }
