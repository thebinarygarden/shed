"""Entry point for every job: `shed <job> [args]`.

A job is a folder under `shed/jobs/` whose package has a `run(args)` function.
Its name is the folder's, with dashes for underscores: `hermes-news`.
Each job has its own image holding only its own folder, so a job is imported by
name and never listed here.
"""

import sys
from importlib import import_module
from pathlib import Path

JOBS = sorted(
    path.parent.name.replace("_", "-")
    for path in (Path(__file__).parent / "jobs").glob("*/__init__.py")
)


def main() -> None:
    name, *args = sys.argv[1:] or [""]
    name = name.replace("_", "-")
    if name not in JOBS:
        sys.exit(f'Unknown job "{name}". Jobs: {", ".join(JOBS)}')
    import_module(f"shed.jobs.{name.replace('-', '_')}").run(args)
