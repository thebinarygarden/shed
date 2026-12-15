# shed

Binary Garden's scheduled jobs: small programs that start, do one thing and exit. Each job
is a folder under `src/shed/jobs/` and runs in production as its own Cloud Run Job triggered in different ways e.g.
Cloud Scheduler.

## Jobs

### hermes-news

Hermes-news builds the daily news briefing. For each topic it reads free RSS feeds (plus
Hacker News), asks Claude for a short briefing in English and Spanish, and writes the result
as JSON. Claude cites articles by id and the job drops any id it did not fetch, so a story
always points at articles that were actually collected.

```bash
uv run shed hermes-news                     # all topics, both languages
uv run shed hermes-news world technology
uv run shed hermes-news --local health      # try a prompt change; writes to out/, not the bucket
```

Each topic is saved to its own file in the `binarygarden-news` bucket, at
`<date>/<language>/<topic>.json`, so a reader of the files fetches only the topics it
wants. A topic is published when it has at least one story; with none it still gets its
file, marked `skipped` with a reason.
The topic list is in `topics.py` and the feed list in `feeds.py`.

Every article hermes collected for a topic is saved in `<date>/articles/<topic>.json`,
whether or not a story was written from it. A story holds only `article_ids`; look each id
up in that file for the title, publisher and link. Articles are the same for both
languages, so they are stored once. An id is derived from the article's link, so it is the
same in every run and on every day.

Hermes checks the bucket before doing any work. A topic already saved for today is loaded,
not written again, so a second run on the same day makes no Claude calls. A topic whose
file records an error is the exception and is tried again.

A normal run on your machine reads and writes the real bucket with your own Google sign-in
(`gcloud auth application-default login`), so a file you write for today is the one
production will find and keep. To work on the prompts in `prompts.py` without touching the
bucket, add `--local`: it always calls Claude and writes the same JSON files under `out/`.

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
