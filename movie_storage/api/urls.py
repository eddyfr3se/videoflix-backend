"""Route requests to the video catalog and protected streams."""

from django.urls import path

from .views import PlaylistView, SegmentView, VideoListView

urlpatterns = [
    path("", VideoListView.as_view(), name="video-list"),
    path(
        "<int:movie_id>/<str:resolution>/index.m3u8",
        PlaylistView.as_view(),
        name="video-playlist",
    ),
    path(
        "<int:movie_id>/<str:resolution>/<str:segment>/",
        SegmentView.as_view(),
        name="video-segment",
    ),
]
