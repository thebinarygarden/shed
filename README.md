# shed

Binary Garden's scheduled jobs: small programs that start, do one thing and exit. Each job
is a folder under `src/shed/jobs/` and runs in production as its own Cloud Run Job triggered in different ways e.g.
Cloud Scheduler.

## Jobs

### news

The daily news briefing in English and Spanish, shown at binarygarden.com/projects/news.
How it works, its sources and the files it writes are in
[its own README](src/shed/jobs/news/README.md).

```bash
uv run shed news                     # all topics
uv run shed news --local health      # writes to out/, not the bucket
```

## Development

Needs [uv](https://docs.astral.sh/uv/); it installs the right Python and the dependencies
on first run.

To call Claude from your own machine, sign in once with Anthropic's CLI; the SDK then uses
that sign-in and there is no API key to store:

```bash
brew install anthropics/tap/ant
ant auth login
```

In production the job authenticates as its Google service account through Workload
Identity Federation, again with no stored key.

```bash
uv run ruff check
uv run ruff format
uv run pytest        # no network, bucket or Claude needed
```

## Deployment

Each job has its own image, built from the one `Dockerfile` with only that job's folder
and dependencies (`docker build --build-arg JOB=news .`), and its own deploy workflow.
Pushing a change to the news job to `main` builds its image and updates the Cloud Run Job `shed-news`; Cloud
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
