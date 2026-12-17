# news

The daily news briefing at [binarygarden.com/projects/news](https://binarygarden.com/projects/news).
Each morning it reads free news feeds, has Claude write the stories in English and Spanish,
and saves them as JSON files.

## What a run does

1. **Collect.** Save every article from the last 26 hours of each topic's feeds. Only
   headlines and feed descriptions are read, never the article pages.
2. **Summarize.** Claude picks each topic's top stories and writes them in both languages.
   Every story cites the articles it came from.
3. **Reflect.** Claude reads the whole day and adds a few thoughts on it.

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

The feeds are listed in `feeds.py`.

## What it writes

Files go to the `binarygarden-news` bucket. Their shapes are in `files.py`.

| File | Holds |
|---|---|
| `<date>/articles/<topic>.json` | Every article collected, cited or not |
| `<date>/<language>/<topic>.json` | The topic's stories |
| `<date>/<language>/day.json` | The day's thoughts |

- A story has a headline, a summary and the ids of its articles.
- English and Spanish hold the same stories in the same order.
- A story that continues an earlier one points to it in `previous`.
- A topic with no stories is marked `skipped`, with a reason.

## Running it

Run from the repository root. Setup is in the [main README](../../../../README.md).

```bash
uv run shed news                     # all topics
uv run shed news world technology    # some topics
uv run shed news --local health      # save to out/
```

- A normal run writes to the real bucket.
- A topic already saved today is skipped.
- Use `--local` to save the output locally. Useful for prompt changes.
