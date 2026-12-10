"""Locate and remove versioned video products."""

from pathlib import Path
from shutil import rmtree
from uuid import uuid4

from django.conf import settings
from django.core.files.storage import default_storage

from .storage import get_private_video_storage


def original_upload_path(instance, filename):
    """Keep new uploads unique even when the name is reused."""
    return f"originals/{uuid4().hex}{Path(filename).suffix.lower()}"


def stream_directory(video_id, revision):
    """Locate a single private HLS generation."""
    return settings.PRIVATE_MEDIA_ROOT / "hls" / str(video_id) / str(revision)


def remove_streams(video_id, revision):
    """Remove only the specified generation if it exists."""
    if revision is None:
        return
    try:
        rmtree(stream_directory(video_id, revision))
    except FileNotFoundError:
        pass


def remove_media(video_id, revision, original, thumbnail):
    """Remove files detached from a saved or deleted record."""
    remove_streams(video_id, revision)
    if original:
        get_private_video_storage().delete(original)
    if thumbnail:
        default_storage.delete(thumbnail)
