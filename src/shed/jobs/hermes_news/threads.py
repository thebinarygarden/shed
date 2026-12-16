"""Stories that continue across days.

Deciding that today's story is the same affair as an earlier one is a judgment,
and Claude makes it by picking from the list `open_threads` returns. Everything
else is bookkeeping done here: each story records the story before it, so a
thread is followed back through the files however long it has run. The story
files are the only record; there is no index to fall out of step.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from shed.jobs.hermes_news.files import Briefing
from shed.jobs.hermes_news.topics import Topic

# A thread with no story for this many days is closed: a later story on the
# same subject starts a new thread.
OPEN_DAYS = 7

Read = Callable[[str], str | None]


@dataclass
class Earlier:
    """A story from a previous day."""

    name: str  # `<date>/<topic>/<number>`
    thread: str
    previous: str | None
    headline: str
    summary: str

    @property
    def day(self) -> str:
        return self.name.split("/")[0]


def stories_on(day: str, topic: str, read: Read) -> list[Earlier]:
    """The topic's stories on one day. English is read; Spanish holds the same stories."""
    text = read(f"{day}/en/{topic}.json")
    if not text:
        return []
    return [
        Earlier(
            name=f"{day}/{topic}/{number}",
            thread=story.thread,
            previous=story.previous,
            headline=story.headline,
            summary=story.summary,
        )
        for number, story in enumerate(Briefing.model_validate_json(text).stories, start=1)
    ]


def open_threads(today: date, topic: Topic, read: Read) -> list[Earlier]:
    """The latest story of each thread seen in the last week, newest first."""
    latest: dict[str, Earlier] = {}
    for back in range(1, OPEN_DAYS + 1):
        day = (today - timedelta(days=back)).isoformat()
        for story in stories_on(day, topic, read):
            latest.setdefault(story.thread, story)
    return list(latest.values())


def history(name: str, read: Read) -> list[Earlier]:
    """The named story and every story before it in its thread, oldest first.

    If an earlier file is gone, the history starts after the gap.
    """
    chain: list[Earlier] = []
    while name:
        day, topic, number = name.split("/")
        stories = stories_on(day, topic, read)
        if int(number) > len(stories):
            break
        chain.append(stories[int(number) - 1])
        name = chain[-1].previous
    return chain[::-1]
