"""Expose the administration interface and API routes."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("auth_app.api.urls")),
    path("api/video/", include("movie_storage.api.urls")),
]
