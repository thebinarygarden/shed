"""Hermes's briefing files, kept in a Cloud Storage bucket that trunk reads.

Paths are `<date>/<language>/<topic>.json`. A normal run on a developer machine
reads and writes the same bucket as production, using that developer's own
Google sign-in (`gcloud auth application-default login`). `write_local` is for
`--local` runs, which never touch the bucket.
"""

from functools import cache
from pathlib import Path

from google.api_core.exceptions import NotFound
from google.cloud import storage

BUCKET = "binarygarden-news"
LOCAL_ROOT = Path("out")


@cache
def _bucket() -> storage.Bucket:
    return storage.Client().bucket(BUCKET)


def read(path: str) -> str | None:
    """The file's text, or None when it does not exist."""
    try:
        return _bucket().blob(path).download_as_text()
    except NotFound:
        return None


def write(path: str, text: str) -> None:
    _bucket().blob(path).upload_from_string(text, content_type="application/json")


def write_local(path: str, text: str) -> None:
    file = LOCAL_ROOT / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text)
