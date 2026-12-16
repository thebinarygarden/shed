"""The news job's files, kept in a Cloud Storage bucket that trunk reads.

A normal run on a developer machine reads and writes the same bucket as
production, using that developer's own Google sign-in (`gcloud auth
application-default login`). With `local`, the same paths are read and written
under `out/` instead, and the bucket is never touched.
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


def read(path: str, local: bool) -> str | None:
    """The file's text, or None when it does not exist."""
    if local:
        file = LOCAL_ROOT / path
        return file.read_text() if file.exists() else None
    try:
        return _bucket().blob(path).download_as_text()
    except NotFound:
        return None


def write(path: str, text: str, local: bool) -> None:
    if local:
        file = LOCAL_ROOT / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
    else:
        _bucket().blob(path).upload_from_string(text, content_type="application/json")
