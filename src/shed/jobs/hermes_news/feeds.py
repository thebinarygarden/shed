from dataclasses import dataclass

from shed.jobs.hermes_news.topics import Topic


@dataclass(frozen=True)
class Feed:
    publisher: str
    url: str


# Free RSS/Atom feeds per topic. Only the headline and the feed's own
# description are used; article pages are never fetched. A feed that fails is
# logged and skipped, so a dead URL here never stops the run.
FEEDS: dict[Topic, list[Feed]] = {
    "general": [
        Feed("BBC News", "https://feeds.bbci.co.uk/news/rss.xml"),
        Feed("NPR", "https://feeds.npr.org/1001/rss.xml"),
        Feed("The Guardian", "https://www.theguardian.com/international/rss"),
        Feed("PBS NewsHour", "https://www.pbs.org/newshour/feeds/rss/headlines"),
    ],
    "world": [
        Feed("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        Feed("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
        Feed("The Guardian", "https://www.theguardian.com/world/rss"),
        Feed("NPR", "https://feeds.npr.org/1004/rss.xml"),
        Feed("France 24", "https://www.france24.com/en/rss"),
    ],
    "business": [
        Feed("BBC News", "https://feeds.bbci.co.uk/news/business/rss.xml"),
        Feed("The Guardian", "https://www.theguardian.com/business/rss"),
        Feed("NPR", "https://feeds.npr.org/1006/rss.xml"),
        Feed("CNBC", "https://www.cnbc.com/id/10001147/device/rss/rss.html"),
        Feed("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
    ],
    "technology": [
        Feed("BBC News", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
        Feed("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index"),
        Feed("The Verge", "https://www.theverge.com/rss/index.xml"),
        Feed("The Guardian", "https://www.theguardian.com/technology/rss"),
    ],
    "science": [
        Feed("BBC News", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
        Feed("The Guardian", "https://www.theguardian.com/science/rss"),
        Feed("NPR", "https://feeds.npr.org/1007/rss.xml"),
        Feed("ScienceDaily", "https://www.sciencedaily.com/rss/top/science.xml"),
        Feed("Nature", "https://www.nature.com/nature.rss"),
    ],
    "health": [
        Feed("BBC News", "https://feeds.bbci.co.uk/news/health/rss.xml"),
        Feed("NPR", "https://feeds.npr.org/1128/rss.xml"),
        Feed("The Guardian", "https://www.theguardian.com/society/health/rss"),
        Feed("STAT", "https://www.statnews.com/feed/"),
        Feed("KFF Health News", "https://kffhealthnews.org/feed/"),
    ],
    "sports": [
        Feed("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml"),
        Feed("ESPN", "https://www.espn.com/espn/rss/news"),
        Feed("The Guardian", "https://www.theguardian.com/sport/rss"),
    ],
    "entertainment": [
        Feed("BBC News", "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml"),
        Feed("The Guardian", "https://www.theguardian.com/culture/rss"),
        Feed("Variety", "https://variety.com/feed/"),
        Feed("NPR", "https://feeds.npr.org/1008/rss.xml"),
    ],
}

# Hacker News front page, read through its official API, feeds `technology`.
HACKER_NEWS_API = "https://hacker-news.firebaseio.com/v0"
