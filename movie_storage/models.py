"""Persist the source video and its catalog metadata."""

from django.core.validators import FileExtensionValidator
from django.db import models, transaction

from .media_files import original_upload_path
from .storage import get_private_video_storage


class Video(models.Model):
    """Store an original and optional cover image for the video catalog."""

    class State(models.TextChoices):
        """Describe progress in the admin and control catalog visibility."""

        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    title = models.CharField(max_length=255)
    description = models.TextField()
    category = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    state = models.CharField(
        max_length=10, choices=State.choices, default=State.PENDING,
        editable=False,
    )
    processing_revision = models.UUIDField(null=True, editable=False)
    source_file = models.FileField(
        upload_to=original_upload_path,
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


    @classmethod
    def from_db(cls, db, field_names, values):
        """Remember which source this instance originally loaded."""
        video = super().from_db(db, field_names, values)
        video._loaded_source = video.__dict__.get("source_file")
        return video

    @transaction.atomic
    def save(self, *args, **kwargs):
        """Serialize source changes with processing and publish callbacks."""
        fields = kwargs.get("update_fields")
        if fields and "source_file" in fields:
            kwargs["update_fields"] = set(fields) | {
                "state", "processing_revision", "thumbnail",
            }
        super().save(*args, **kwargs)
        if not fields or "source_file" in fields:
            self._loaded_source = self.source_file.name
