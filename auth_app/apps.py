"""Configure the account application."""

from django.apps import AppConfig


class AuthAppConfig(AppConfig):
    """Register account models and administration."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "auth_app"
