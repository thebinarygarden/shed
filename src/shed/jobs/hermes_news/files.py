"""The shape of the files hermes-news writes. trunk reads these: a contract.

    <date>/articles/<topic>.json     every article collected, cited or not
    <date>/<language>/<topic>.json   Briefing: one topic's stories
    <date>/<language>/day.json       Day: thoughts on the day's stories

The date, language and topic are the path and are not repeated inside. English
and Spanish files hold the same stories in the same order; only the text differs.
"""

from typing import Literal

from pydantic import BaseModel


class Story(BaseModel):
    headline: str
    summary: str
    # Ids of the articles this story is drawn from; see `<date>/articles/<topic>.json`.
    article_ids: list[str]
    # A story is named `<date>/<topic>/<number>`, its place in its file. A story that
    # develops over several days is a thread: `thread` is the name of its first
    # story and `previous` the story before this one, None on the first day.
    # Files written before threads existed have neither.
    thread: str | None = None
    previous: str | None = None


class Briefing(BaseModel):
    """Written on every run for every topic, even with nothing to publish, so an
    absent file always means hermes-news did not run that day."""

    status: Literal["published", "skipped"]
    # Why a skipped topic has no stories; None when published.
    reason: Literal["no_articles", "no_stories", "error"] | None = None
    stories: list[Story] = []


class Thought(BaseModel):
    text: str
    # The stories it is about, as `<topic>/<number>` within the same day and
    # language. One for a thought on a single story, several for a thought that
    # links stories, none for a thought on the day as a whole.
    stories: list[str]


class Day(BaseModel):
    """Written once every topic of the day is saved."""

    status: Literal["published", "skipped"]
    reason: Literal["no_thoughts", "error"] | None = None
    thoughts: list[Thought] = []
