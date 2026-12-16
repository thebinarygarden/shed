FROM python:3.14-slim

# One Dockerfile builds every job's image: `docker build --build-arg JOB=hermes_news .`
# JOB is the job's folder name under src/shed/jobs/.
# The image holds only that job's folder and that job's dependencies.
ARG JOB
ENV JOB=${JOB}

# uv installs the locked dependencies; the version matches local development.
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1
# Print each log line as it happens, not all at once when the job ends.
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies first, so a code-only change reuses this layer.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-default-groups --group ${JOB} --no-install-project

COPY src/shed/__init__.py src/shed/run.py ./src/shed/
COPY src/shed/jobs/__init__.py ./src/shed/jobs/
COPY src/shed/jobs/${JOB} ./src/shed/jobs/${JOB}
RUN uv sync --frozen --no-default-groups --group ${JOB}

RUN useradd --system shed
USER shed

# Starts this image's job; arguments given to the container are passed on to it.
ENTRYPOINT ["/bin/sh", "-c", "exec /app/.venv/bin/shed \"$JOB\" \"$@\"", "--"]
