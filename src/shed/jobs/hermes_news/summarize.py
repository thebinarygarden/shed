from typing import Literal

from pydantic import BaseModel, create_model

from shed.jobs.hermes_news.claude import ask
from shed.jobs.hermes_news.fetch import Article
from shed.jobs.hermes_news.files import Story
from shed.jobs.hermes_news.prompts import summarize_request
from shed.jobs.hermes_news.threads import Earlier
from shed.jobs.hermes_news.topics import LANGUAGES, Language, Topic


class Text(BaseModel):
    headline: str
    summary: str


def _answer(earlier: list[Earlier]) -> type[BaseModel]:
    """The shape Claude must answer in.

    `continues` can only be one of the earlier stories' names, so a story can
    never be tied to a thread that does not exist. With no earlier stories the
    field is left out altogether.
    """
    fields = {"en": Text, "es": Text, "article_ids": list[str]}
    if earlier:
        fields["continues"] = Literal[*(story.name for story in earlier)] | None
    story = create_model("DraftStory", **{name: (kind, ...) for name, kind in fields.items()})
    return create_model("Draft", stories=(list[story], ...))


def summarize_topic(
    day: str, topic: Topic, articles: list[Article], earlier: list[Earlier]
) -> dict[Language, list[Story]]:
    """One Claude call: a topic's articles in, its stories out in every language."""
    draft = ask(
        summarize_request(
            topic,
            articles="\n\n".join(
                f"{article.id} | {article.publisher} | {article.title}\n{article.description}"
                for article in articles
            ),
            earlier="\n".join(
                f"{story.name} | first reported {story.thread.split('/')[0]} | {story.headline}"
                for story in earlier
            ),
        ),
        _answer(earlier),
        label=topic,
    )
    return check_stories(draft.stories, day, topic, articles, earlier)


def check_stories(
    drafted_stories: list, day: str, topic: Topic, articles: list[Article], earlier: list[Earlier]
) -> dict[Language, list[Story]]:
    """Turns Claude's answer into the stories to save, the same in every language.

    Nothing here trusts the model: an article id that was never fetched is
    dropped, and so is a story left citing no article. Each earlier story can be
    continued by one story only; a second claim starts a thread of its own.
    """
    known = {article.id for article in articles}
    by_name = {story.name: story for story in earlier}
    continued: set[str] = set()
    stories: dict[Language, list[Story]] = {language: [] for language in LANGUAGES}
    for drafted in drafted_stories:
        cited = list(dict.fromkeys(drafted.article_ids))  # no repeats, order kept
        article_ids = [article_id for article_id in cited if article_id in known]
        if unknown := [article_id for article_id in cited if article_id not in known]:
            print(f'[hermes] {topic}: dropped unknown ids {unknown} from "{drafted.en.headline}"')
        if not article_ids:
            print(f'[hermes] {topic}: dropped story with no valid article: "{drafted.en.headline}"')
            continue
        name = f"{day}/{topic}/{len(stories['en']) + 1}"
        before = by_name.get(getattr(drafted, "continues", None))
        if before and before.name in continued:
            print(f'[hermes] {topic}: "{drafted.en.headline}" is a second story for one thread')
            before = None
        if before:
            continued.add(before.name)
        for language in LANGUAGES:
            text: Text = getattr(drafted, language)
            stories[language].append(
                Story(
                    headline=text.headline,
                    summary=text.summary,
                    article_ids=article_ids,
                    thread=before.thread if before else name,
                    previous=before.name if before else None,
                )
            )
    return stories
