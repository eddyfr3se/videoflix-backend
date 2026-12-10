"""Run and publish versioned video jobs in the RQ worker."""

import logging
from pathlib import Path
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.files import File
from django.core.files.storage import default_storage
from django.db import transaction

from .encoding import encode_video
from .media_files import remove_streams, stream_directory
from .models import Video

logger = logging.getLogger(__name__)


def claim_job(video_id, revision):
    """Allow only the current pending generation to start processing."""
    pending = Video.objects.filter(
        pk=video_id, processing_revision=revision, state=Video.State.PENDING,
    )
    if pending.update(state=Video.State.PROCESSING):
        return Video.objects.filter(
            pk=video_id, processing_revision=revision,
        ).first()
    return None


def move_products(video, work):
    """Publish the complete private directory and its public thumbnail."""
    target = stream_directory(video.pk, video.processing_revision)
    target.parent.mkdir(parents=True, exist_ok=True)
    (work / "streams").rename(target)
    name = f"thumbnail/{video.pk}-{video.processing_revision}.jpg"
    with (work / "cover.jpg").open("rb") as cover:
        return default_storage.save(name, File(cover))


def mark_ready(video, thumbnail):
    """Switch the catalog to the new cover and discard the old one."""
    previous = video.thumbnail.name
    Video.objects.filter(pk=video.pk).update(
        thumbnail=thumbnail, state=Video.State.READY,
    )
    if previous and previous != thumbnail:
        transaction.on_commit(
            lambda: default_storage.delete(previous), robust=True,
        )


def find_locked_video(video_id, revision):
    """Lock the record only if it still refers to this generation."""
    return Video.objects.select_for_update().filter(
        pk=video_id, processing_revision=revision,
    ).first()


def publish_video(video_id, revision, work):
    """Check that the job is current again before moving any staged file."""
    thumbnail = None
    try:
        with transaction.atomic():
            video = find_locked_video(video_id, revision)
            if video is not None:
                thumbnail = move_products(video, work)
                mark_ready(video, thumbnail)
    except Exception:
        remove_streams(video_id, revision)
        if thumbnail:
            default_storage.delete(thumbnail)
        raise


def mark_failed(video_id, revision):
    """Record a terminal failure only for the current job."""
    Video.objects.filter(pk=video_id, processing_revision=revision).exclude(
        state=Video.State.READY,
    ).update(state=Video.State.FAILED)


def process_video(video_id, revision):
    """Process one queued video and discard the staging area after use."""
    video = claim_job(video_id, revision)
    if video is None:
        return
    try:
        process_source(video, revision)
    except Exception as error:
        mark_failed(video_id, revision)
        if isinstance(error, CalledProcessError):
            logger.error("FFmpeg failed for %s: %r", video_id, error.stderr)
        raise


def process_source(video, revision):
    """Finish the products in private staging before publishing them."""
    staging = settings.PRIVATE_MEDIA_ROOT / "work"
    staging.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=f"{revision}-", dir=staging) as directory:
        work = Path(directory)
        encode_video(Path(video.source_file.path), work)
        publish_video(video.pk, revision, work)
