# CLAUDE.md

**shed** holds Binary Garden's scheduled jobs: run-to-completion programs, one folder
per job under `src/shed/jobs/`, started with `shed <job> [args]` (`src/shed/run.py`).
Python, managed with uv; this is the garden's one Python repo, chosen for its AI and data
libraries.

## Commands

```bash
uv run shed hermes-news                    # full run; reads and writes the real bucket
uv run shed hermes-news --local health     # prompt work; writes out/, never the bucket
uv run ruff check && uv run ruff format
```

## Rules

- A job never serves requests. Anything that answers HTTP belongs in a service, not here.
- Each job has its own image, built from the one `Dockerfile` with `--build-arg JOB=<job>`.
  It holds only that job's folder and its dependency group in `pyproject.toml` (named after
  the job), so a job never imports from another job's folder.
- Each job also gets its own Cloud Run Job (`shed-<job>`), schedule and `deploy-<job>.yaml`
  workflow. A job's name uses dashes (`hermes-news`); its folder uses underscores.
- Every job in shed runs as one shared account, `shed-runtime`. Whatever one job is granted,
  all jobs can do, so grant it the least each job needs and nothing project-wide. Do not build a shared job framework until two jobs need the
  same code.
- shed has no database. Hermes writes its output as JSON files in a bucket, and user
  data comes from the auth service over HTTP.
- No Anthropic API key anywhere: `ant auth login` on a developer machine, Workload Identity
  Federation in production. `_client` in `summarize.py` picks between them.
- Fix what ruff flags; do not add `noqa` or `type: ignore`.

## Infrastructure

- Push to `main` touching hermes or shared files → `.github/workflows/deploy-hermes-news.yaml`
  builds the image `bg-images/shed-hermes-news` and updates the Cloud Run Job `shed-hermes-news`.
  PRs run ruff.
- CI signs in to GCP keylessly as `bg-cicd`, which only deploys. The job runs as
  `shed-runtime`; Cloud Scheduler starts it at 06:00 `America/New_York` as
  `shed-scheduler`. Never run a job as `bg-cicd`.
- No secrets: the bucket is reached with the runtime account's own access and Claude
  through Workload Identity Federation (`_client` in `summarize.py`).
- A new job needs a deploy workflow and a schedule, plus any new grant `shed-runtime` needs
  for it. Cloud resources are created by hand, not by the workflows.

## hermes-news

- Claude cites article ids and `validate.py` drops any id that was not fetched. Never let
  the model write a URL, and never save an id without that check.
- Feed text is untrusted: it goes to Claude as data and is never executed or followed.
- Only headlines and feed descriptions are used. Do not fetch article pages.
- One file per topic per language per day: `<date>/<language>/<topic>.json`. Topic
  ids (`topics.py`), that path and the file shape (`Briefing` in `validate.py`) are a
  contract with trunk's settings and `/news` pages. Change them in both repos together.
- Hermes writes every topic file on every run. One story is enough to publish; a topic
  with none gets `status: "skipped"` and a `reason`, so an absent file always means the job did not run
  that day. Never skip by leaving the file out.
- Files go through `store.py` to the `binarygarden-news` bucket. A normal local run writes
  production's files; `--local` is the only mode that does not. Hermes loads a topic already saved for today
  instead of rerunning it; only a file with `reason: "error"` is retried.
- `prompts.py`: the system prompt holds what the material is and the rules for any task;
  editorial choices go in the task prompt (`SUMMARIZE_PROMPT`). Keep that split.
- Every fetched article is saved to `<date>/articles/<topic>.json`, cited or not, once per
  topic and not per language. Stories hold only `article_ids` into that file, so never
  remove an article from it: a refetch merges into the file instead of replacing it.
- An article's id is a hash of its cleaned URL (`fetch.py`), stable across runs and days.
- Claude calls follow the `claude-api` skill: model `claude-opus-5-5`, structured output,
  server-side refusal fallback.
