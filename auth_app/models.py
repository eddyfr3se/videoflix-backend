"""Store accounts with unique email addresses."""

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower

from .managers import UserManager


class User(AbstractUser):
    """Use email for authentication and preserve the starter's username."""

    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=False)
    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        """Reject case-insensitive email duplicates at database level."""

        constraints = [
            models.UniqueConstraint(
                Lower("email"), name="unique_user_email_lower",
            ),
        ]

    def save(self, *args, **kwargs):
        """Normalize email for manager and admin writes."""
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)


class AuthSession(models.Model):
    """Track a login and allow immediate access token revocation."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
    )
    refresh_jti = models.CharField(max_length=255, unique=True)
    expires_at = models.DateTimeField()
