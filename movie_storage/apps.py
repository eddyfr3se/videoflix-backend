"""Connect video lifecycle handlers at application startup."""

from importlib import import_module

from django.apps import AppConfig


class MovieStorageConfig(AppConfig):
    """Register the catalog's processing signals."""

    name = "movie_storage"

    def ready(self):
        """Load the model signal receivers."""
        import_module("movie_storage.signals")
