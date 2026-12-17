# news

The daily news briefing shown at [binarygarden.com/projects/news](https://binarygarden.com/projects/news).
Every morning this job reads free news feeds, has Claude write the day's stories in English
and Spanish, and saves them as JSON files for the website to read.

## What a run does

1. **Collect.** Read each topic's feeds and save every article from the last 26 hours.
   Only the headline and the feed's description are used; article pages are never fetched.
2. **Summarize.** One Claude call per topic picks the stories that matter most and writes
   each in both languages. Claude cites articles by id, and any id that was not collected
   is dropped. A story that continues one from an earlier day is tied to it.
3. **Reflect.** One more call looks across the whole day and writes a few thoughts: what is
   new in a continuing story, how stories connect, useful background.

## Topics and sources

| Topic | Publishers |
|---|---|
| `general` (top stories) | BBC News, NPR, The Guardian, PBS NewsHour |
| `world` | BBC News, Al Jazeera, The Guardian, NPR, France 24 |
| `business` | BBC News, The Guardian, NPR, CNBC, MarketWatch |
| `technology` | BBC News, Ars Technica, The Verge, The Guardian, Hacker News |
| `science` | BBC News, The Guardian, NPR, ScienceDaily, Nature |
| `health` | BBC News, NPR, The Guardian, STAT, KFF Health News |
| `sports` | BBC Sport, ESPN, The Guardian |
| `entertainment` | BBC News, The Guardian, Variety, NPR |

The feed addresses are in `feeds.py`.

## What it writes

To the `binarygarden-news` bucket; the exact shapes are in `files.py`.

| File | Holds |
|---|---|
| `<date>/articles/<topic>.json` | Every article collected for the topic, cited or not |
| `<date>/<language>/<topic>.json` | The topic's stories |
| `<date>/<language>/day.json` | The day's thoughts |

- A story holds a headline, a summary and `article_ids`, which are looked up in the
  articles file. English and Spanish files hold the same stories in the same order.
- A story is named `<date>/<topic>/<number>`. One that continues an earlier story records
  it in `previous`, so a story can be followed back day by day.
- A topic with no stories still gets its file, marked `skipped` with a reason.

## Running it

From the repository root; setup is in the [main README](../../../../README.md).

```bash
uv run shed news                     # all topics
uv run shed news world technology
uv run shed news --local health      # writes to out/, not the bucket
```

A normal run reads and writes the real bucket, so what you write for today is what
production keeps. A topic already saved for today is not made again. Use `--local` to try
a prompt change: it always calls Claude and never touches the bucket.
