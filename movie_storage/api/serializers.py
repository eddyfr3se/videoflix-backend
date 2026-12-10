"""Expose exactly the documented catalog fields."""

from rest_framework import serializers

from movie_storage.models import Video


class VideoSerializer(serializers.ModelSerializer):
    """Represent catalog metadata and its absolute thumbnail URL."""

    thumbnail_url = serializers.ImageField(source="thumbnail", read_only=True)

    class Meta:
        """Keep private file paths out of catalog responses."""

        model = Video
        fields = (
            "id", "created_at", "title", "description", "thumbnail_url",
            "category",
        )
