# shed

Binary Garden's scheduled jobs: small programs that start, do one thing and exit. Each job
is a folder under `src/shed/jobs/` and runs in production as its own Cloud Run Job triggered in different ways e.g.
Cloud Scheduler.

## Jobs

### hermes-news

Hermes-news builds the daily news briefing in English and Spanish. Each run has three
steps:

1. **Collect.** For each topic it reads free RSS feeds (plus Hacker News) and saves every
   article from the last day.
2. **Summarize.** Claude writes each topic's stories, citing articles by id. The job drops
   any id it did not fetch, so a story always points at articles that were collected. A
   story that continues one from an earlier day is tied to it.
3. **Reflect.** Once every topic is saved, Claude looks across the whole day and writes a
   few thoughts: what is new in a continuing story, how stories connect, useful background.

```bash
uv run shed hermes-news                     # all topics
uv run shed hermes-news world technology
uv run shed hermes-news --local health      # try a prompt change; writes to out/, not the bucket
```

Everything is saved as JSON in the `binarygarden-news` bucket:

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

The exact shapes are in `files.py`, the topic list in `topics.py` and the feeds in `feeds.py`.

Hermes-news checks the bucket before doing any work. A topic already saved for today is
loaded, not written again, so a second run on the same day makes no Claude calls. A file
that records an error is the exception: it is made again, and a run that leaves one behind
exits with an error so the job is retried.

A normal run on your machine reads and writes the real bucket with your own Google sign-in
(`gcloud auth application-default login`), so a file you write for today is the one
production will find and keep. To work on the prompts in `prompts.py` without touching the
bucket, add `--local`: it always calls Claude and reads and writes the same files under `out/`.

## Development

Needs [uv](https://docs.astral.sh/uv/); it installs the right Python and the dependencies
on first run.

To call Claude from your own machine, sign in once with Anthropic's CLI; the SDK then uses
that sign-in and there is no API key to store:

```bash
brew install anthropics/tap/ant
ant auth login
```

In production hermes will authenticate as its Google service account through Workload
Identity Federation, again with no stored key.

```bash
uv run ruff check
uv run ruff format
uv run pytest        # no network, bucket or Claude needed
```

The news prompt borrows ideas from
[feed-summarizer](https://github.com/rcarmo/feed-summarizer) (MIT).

## Deployment

Each job has its own image, built from the one `Dockerfile` with only that job's folder
and dependencies (`docker build --build-arg JOB=hermes_news .`), and its own deploy workflow.
Pushing a hermes change to `main` builds its image and updates the Cloud Run Job `shed-hermes-news`; Cloud
Scheduler runs it every morning at 06:00 Eastern.

## License

shed is licensed under the GNU Affero General Public License, version 3 or any later
version (`AGPL-3.0-or-later`). You can use, change and sell it. If you distribute a
modified version, or run one that people use over a network, you must make its source
code available to them under the same license. The full text is in [LICENSE](LICENSE).

```
Copyright (C) 2026 Binary Garden

This program is free software: you can redistribute it and/or modify it under the terms
of the GNU Affero General Public License as published by the Free Software Foundation,
either version 3 of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
PARTICULAR PURPOSE. See the GNU Affero General Public License for more details.
```
