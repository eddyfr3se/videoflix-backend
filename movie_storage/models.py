"""Persist the source video and its catalog metadata."""

from django.core.validators import FileExtensionValidator
from django.db import models

from .storage import get_private_video_storage


class Video(models.Model):
    """Store an original and optional cover image for the video catalog."""

    title = models.CharField(max_length=255)
    description = models.TextField()
    category = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    source_file = models.FileField(
        upload_to="originals/",
        storage=get_private_video_storage,
        validators=[FileExtensionValidator(["mp4", "mov", "mkv", "webm"])],
    )
    thumbnail = models.ImageField(
        upload_to="thumbnail/",
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
    )

    class Meta:
        """Show the newest records first with a stable tie breaker."""

        ordering = ["-created_at", "-pk"]

    def __str__(self):
        """Identify the video in the admin."""
        return self.title
