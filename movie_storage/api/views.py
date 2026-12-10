"""Expose the video catalog to active cookie sessions."""

from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated

from movie_storage.models import Video

from .serializers import VideoSerializer


@method_decorator(never_cache, name="dispatch")
class VideoListView(ListAPIView):
    """Return catalog entries with a thumbnail in newest-first order."""

    permission_classes = [IsAuthenticated]
    serializer_class = VideoSerializer
    queryset = Video.objects.exclude(thumbnail="")
    pagination_class = None
    http_method_names = ["get", "head", "options"]
