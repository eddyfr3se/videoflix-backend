"""Expose the catalog and private streams to active cookie sessions."""

from django.http import FileResponse, HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from movie_storage.models import Video
from movie_storage.streaming import (
    open_segment, read_playlist, rendition_directory,
)

from .serializers import VideoSerializer


@method_decorator(never_cache, name="dispatch")
class VideoListView(ListAPIView):
    """Return catalog entries with completed video processing."""

    permission_classes = [IsAuthenticated]
    serializer_class = VideoSerializer
    queryset = Video.objects.filter(state=Video.State.READY).exclude(
        thumbnail="",
    )
    pagination_class = None
    http_method_names = ["get", "head", "options"]


@method_decorator(never_cache, name="dispatch")
class StreamView(APIView):
    """Require a live cookie session for each protected file request."""

    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "head", "options"]


class PlaylistView(StreamView):
    """Serve the HLS playlist for one finished rendition."""

    def get(self, request, movie_id, resolution):
        """Return the manifest with URLs handled by SegmentView."""
        directory = rendition_directory(movie_id, resolution)
        playlist = read_playlist(directory)
        media_type = "application/vnd.apple.mpegurl"
        return HttpResponse(playlist, content_type=media_type)


class SegmentView(StreamView):
    """Serve a generated MPEG-TS segment from the private rendition."""

    def get(self, request, movie_id, resolution, segment):
        """Stream the requested file after checking the access cookie."""
        directory = rendition_directory(movie_id, resolution)
        return FileResponse(
            open_segment(directory, segment), content_type="video/MP2T",
        )
