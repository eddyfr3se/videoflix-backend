"""Let authorized staff upload originals and curate catalog metadata."""

from django import forms
from django.contrib import admin

from .models import Video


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
    list_display = ("title", "category", "created_at")
    list_filter = ("category",)
    search_fields = ("title", "description")
