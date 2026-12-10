"""Let authorized staff upload originals and curate catalog metadata."""

from django import forms
from django.contrib import admin

from .models import Video
from .workflow import queue_existing_video


class VideoAdminForm(forms.ModelForm):
    """Use a file input that does not request a private download URL."""

    class Meta:
        """Select editable fields and the private source upload widget."""

        model = Video
        fields = [
            "title", "description", "category", "source_file", "thumbnail",
        ]
        widgets = {"source_file": forms.FileInput}


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    """Expose the catalog with a category filter and title search."""

    form = VideoAdminForm
    list_display = ("title", "category", "state", "created_at")
    list_filter = ("category", "state")
    search_fields = ("title", "description")
    actions = ("queue_processing",)


    @admin.action(
        permissions=["change"],
        description="Queue pending uploads or retry failed videos",
    )
    def queue_processing(self, request, queryset):
        """Queue selected legacy or failed uploads from the admin."""
        queued = sum(queue_existing_video(video.pk) for video in queryset)
        self.message_user(request, f"Queued {queued} video(s) for processing.")
