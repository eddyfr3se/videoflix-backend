"""Schedule new uploads and reliably discard obsolete generations."""

import logging
from functools import partial
from uuid import uuid4

import django_rq
from django.db import transaction

from .media_files import remove_media
from .models import Video
from .tasks import mark_failed, process_video

logger = logging.getLogger(__name__)


def enqueue_video(video_id, revision):
    """Submit a committed record to the same worker as the original starter."""
    try:
        django_rq.get_queue("default").enqueue(
            process_video, video_id, str(revision),
            job_id=f"video-{video_id}-{revision}",
        )
    except Exception:
        mark_failed(video_id, revision)
        logger.exception("Could not queue processing for video %s", video_id)


def schedule_video(video):
    """Submit the job only after the video transaction commits."""
    enqueue = partial(enqueue_video, video.pk, video.processing_revision)
    transaction.on_commit(enqueue)


def schedule_cleanup(video, *, source=True, thumbnail=True, streams=True):
    """Delete detached media only after the database change commits."""
    cleanup = partial(
        remove_media, video.pk, video.processing_revision if streams else None,
        video.source_file.name if source else "",
        video.thumbnail.name if thumbnail else "",
    )
    transaction.on_commit(lambda: cleanup(), robust=True)


@transaction.atomic
def queue_existing_video(video_id):
    """Queue an unprocessed legacy upload or retry a failed video."""
    video = Video.objects.select_for_update().filter(pk=video_id).first()
    if video is None or video.state == Video.State.PROCESSING:
        return False
    if video.state == Video.State.READY or (
        video.state == Video.State.PENDING and video.processing_revision
    ):
        return False
    Video.objects.filter(pk=video.pk).update(**new_processing_fields(video))
    schedule_video(video)
    return True


def new_processing_fields(video):
    """Assign a fresh generation for a new upload or a deliberate retry."""
    video.processing_revision = uuid4()
    video.state = Video.State.PENDING
    return {
        "processing_revision": video.processing_revision, "state": video.state,
    }
