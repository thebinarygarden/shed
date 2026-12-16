import json
from collections import defaultdict
from typing import Literal

from pydantic import BaseModel, create_model

from shed.jobs.hermes_news.claude import ask
from shed.jobs.hermes_news.files import Briefing, Thought
from shed.jobs.hermes_news.prompts import reflect_request
from shed.jobs.hermes_news.threads import Read, history
from shed.jobs.hermes_news.topics import LANGUAGES, Language, Topic


def reflect(
    day: str, briefings: dict[Topic, Briefing], read: Read
) -> dict[Language, list[Thought]]:
    """One Claude call: the whole day's stories in, the day's thoughts out.

    Claude is given what code already knows for certain: which stories in
    different topics cite the same article, and the full history of every story
    that continues from an earlier day.
    """
    stories, histories = [], []
    cited_by: dict[str, list[str]] = defaultdict(list)
    for topic, briefing in briefings.items():
        articles = {
            article["id"]: article
            for article in json.loads(read(f"{day}/articles/{topic}.json") or "[]")
        }
        for number, story in enumerate(briefing.stories, start=1):
            name = f"{topic}/{number}"
            sources = "\n".join(
                f"  {article['publisher']} | {article['title']} | {article['description']}"
                for article_id in story.article_ids
                if (article := articles.get(article_id))
            )
            stories.append(f"{name} | {story.headline}\n{story.summary}\n{sources}")
            for article_id in story.article_ids:
                cited_by[article_id].append(name)
            if story.previous:
                before = "\n".join(
                    f"  {earlier.day} | {earlier.headline}\n  {earlier.summary}"
                    for earlier in history(story.previous, read)
                )
                histories.append(f"{name} continues these earlier stories:\n{before}")
    if not stories:
        return {language: [] for language in LANGUAGES}

    shared = sorted({" and ".join(names) for names in cited_by.values() if len(names) > 1})
    names = [story.split(" | ")[0] for story in stories]
    drafted = create_model(
        "DraftNote", en=(str, ...), es=(str, ...), stories=(list[Literal[*names]], ...)
    )
    answer: BaseModel = ask(
        reflect_request("\n\n".join(stories), "\n".join(shared), "\n\n".join(histories)),
        create_model("Draft", notes=(list[drafted], ...)),
        label="day",
    )
    return {
        language: [
            Thought(text=getattr(thought, language), stories=list(dict.fromkeys(thought.stories)))
            for thought in answer.notes
        ]
        for language in LANGUAGES
    }
