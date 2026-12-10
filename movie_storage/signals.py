"""Connect video storage changes with post-commit processing."""

from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Video
from .workflow import new_processing_fields, schedule_cleanup, schedule_video


def get_previous_video(video):
    """Read the current version under the lock held by Video.save."""
    return Video.objects.select_for_update().filter(pk=video.pk).first()


def keep_current_processing(video, previous):
    """Preserve worker changes during a concurrent admin metadata edit."""
    video.processing_revision = previous.processing_revision
    video.state = previous.state
    if video.thumbnail._committed:
        video.thumbnail = previous.thumbnail.name


def prepare_new_source(video, previous):
    """Hide the old cover and give the replacement its own generation."""
    new_processing_fields(video)
    if previous and video.thumbnail.name == previous.thumbnail.name:
        video.thumbnail = ""
    video._queue_processing = True


def source_is_current(video, previous):
    """Distinguish a changed source from an outdated metadata form."""
    if not video.source_file._committed:
        return False
    if video.source_file.name == getattr(video, "_loaded_source", None):
        video.source_file = previous.source_file.name
    return video.source_file.name == previous.source_file.name


@receiver(pre_save, sender=Video)
def prepare_processing(instance, raw, update_fields, **kwargs):
    """Create a generation only when the original has changed."""
    instance._queue_processing = False
    if raw or (update_fields and "source_file" not in update_fields):
        return
    previous = get_previous_video(instance)
    instance._previous_video = previous
    if previous and source_is_current(instance, previous):
        keep_current_processing(instance, previous)
        return
    prepare_new_source(instance, previous)


def cover_changed(video, previous):
    """Detect a replaced cover so its previous file can be removed."""
    return video.thumbnail.name != previous.thumbnail.name


@receiver(post_save, sender=Video)
def queue_processing(instance, raw, update_fields, **kwargs):
    """Queue new originals and unlink obsolete media after commit."""
    if raw or (update_fields and "source_file" not in update_fields):
        return
    previous = instance._previous_video
    replaced = instance._queue_processing
    if previous and (replaced or cover_changed(instance, previous)):
        schedule_cleanup(
            previous, source=replaced, streams=replaced,
            thumbnail=cover_changed(instance, previous),
        )
    if replaced:
        schedule_video(instance)


@receiver(post_delete, sender=Video)
def delete_video_media(instance, **kwargs):
    """Remove files on a committed deletion, including bulk deletion."""
    schedule_cleanup(instance)
