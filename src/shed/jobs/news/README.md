# news

The daily news briefing shown at [binarygarden.com/projects/news](https://binarygarden.com/projects/news).
Every morning this job reads free news feeds, has Claude write the day's stories in English
and Spanish, and saves the result as JSON files for the website to read.

## What a run does

1. **Collect.** For each topic it reads that topic's feeds and saves every article
   published in the last 26 hours, up to 50 per feed. Only the headline and the feed's own
   description are used; article pages are never fetched.
2. **Summarize.** One Claude call per topic picks the stories that matter most and writes
   each in both languages. Claude cites articles by id, and the job drops any id it did not
   fetch, so a story always points at articles that were collected. A story that continues
   one from an earlier day is tied to it.
3. **Reflect.** Once every topic is saved, one more call looks across the whole day and
   writes a few thoughts: what is new in a continuing story, how stories connect, useful
   background.

## Topics and sources

"Top stories" on the website is the `general` topic: the publishers' front-page feeds.

| Topic | Publishers |
|---|---|
| `general` | BBC News, NPR, The Guardian, PBS NewsHour |
| `world` | BBC News, Al Jazeera, The Guardian, NPR, France 24 |
| `business` | BBC News, The Guardian, NPR, CNBC, MarketWatch |
| `technology` | BBC News, Ars Technica, The Verge, The Guardian, Hacker News |
| `science` | BBC News, The Guardian, NPR, ScienceDaily, Nature |
| `health` | BBC News, NPR, The Guardian, STAT, KFF Health News |
| `sports` | BBC Sport, ESPN, The Guardian |
| `entertainment` | BBC News, The Guardian, Variety, NPR |

The feed addresses are in `feeds.py`.

## What it writes

Everything is saved in the `binarygarden-news` bucket:

| File | Holds |
|---|---|
| `<date>/articles/<topic>.json` | Every article collected for the topic, cited or not |
| `<date>/<language>/<topic>.json` | The topic's stories |
| `<date>/<language>/day.json` | The day's thoughts |

- **Stories** hold a headline, a summary and `article_ids`; look each id up in the articles
  file for the title, publisher and link. English and Spanish files hold the same stories in
  the same order. A topic with no stories still gets its file, marked `skipped` with a reason.
- **Continuing stories.** A story is named `<date>/<topic>/<number>`. One that continues an
  earlier story records it in `previous`, and `thread` names the first story of the chain,
  so a story can be followed back day by day however long it has run.
- **Thoughts** name the stories they are about as `<topic>/<number>`: one story, several,
  or none for a thought on the day as a whole.

The exact shapes are in `files.py`.

## Running it

From the repository root (setup is in the [main README](../../../../README.md)):

```bash
uv run shed news                     # all topics
uv run shed news world technology
uv run shed news --local health      # try a prompt change; writes to out/, not the bucket
```

The job checks the bucket before doing any work. A topic already saved for today is
loaded, not written again, so a second run on the same day makes no Claude calls. A file
that records an error is the exception: it is made again, and a run that leaves one behind
exits with an error so the job is retried.

A normal run on your machine reads and writes the real bucket with your own Google sign-in
(`gcloud auth application-default login`), so a file you write for today is the one
production will find and keep. To work on the prompts without touching the bucket, add
`--local`: it always calls Claude and reads and writes the same files under `out/`.

## The code

| File | Does |
|---|---|
| `__init__.py` | Runs the three steps |
| `topics.py`, `feeds.py` | The topic list and each topic's feeds |
| `fetch.py` | Reads the feeds, cleans links and gives each article its id |
| `summarize.py`, `reflect.py` | The summarize and reflect steps |
| `prompts.py` | What Claude is asked |
| `claude.py` | The one way the job calls Claude |
| `threads.py` | Stories that continue across days |
| `files.py`, `store.py` | The shape of the files, and reading and writing them |

The prompt borrows ideas from [feed-summarizer](https://github.com/rcarmo/feed-summarizer) (MIT).
