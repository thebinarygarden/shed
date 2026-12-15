from typing import Literal

from pydantic import BaseModel

from shed.jobs.hermes_news.fetch import Article
from shed.jobs.hermes_news.summarize import Story


class Briefing(BaseModel):
    """One topic's file for one day in one language, read by trunk.

    The date, language and topic are the file's path and are not repeated inside.
    Hermes writes this file on every run, even with nothing to publish, so an
    absent file always means hermes did not run that day.
    """

    status: Literal["published", "skipped"]
    # Why a skipped topic has no stories; None when published.
    reason: Literal["no_articles", "no_stories", "error"] | None = None
    stories: list[Story] = []


def check_stories(drafts: list[Story], articles: list[Article]) -> list[Story]:
    """Keeps only what the fetched articles back up.

    Nothing here trusts the model: an id that was never fetched is dropped, and
    so is a story left citing no article.
    """
    known = {article.id for article in articles}
    stories = []
    for draft in drafts:
        cited = list(dict.fromkeys(draft.article_ids))  # no repeats, order kept
        for article_id in cited:
            if article_id not in known:
                print(f'[hermes] dropped unknown article id "{article_id}" from "{draft.headline}"')
        article_ids = [article_id for article_id in cited if article_id in known]
        if not article_ids:
            print(f'[hermes] dropped story with no valid article: "{draft.headline}"')
            continue
        stories.append(
            Story(headline=draft.headline, summary=draft.summary, article_ids=article_ids)
        )
    return stories
