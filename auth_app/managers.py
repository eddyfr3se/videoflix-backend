"""Create email accounts compatible with the supplied Docker starter."""

from uuid import uuid4

from django.contrib.auth.base_user import BaseUserManager


class UserManager(BaseUserManager):
    """Create inactive users and active administrative accounts."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        """Normalize email and hash the password before saving."""
        if not email or not email.strip():
            raise ValueError("An email address is required.")
        extra_fields.setdefault("username", uuid4().hex)
        user = self.model(email=email.strip().lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        """Create an account that requires email activation."""
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        """Create an active superuser, accepting the starter's username."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        for field in ("is_staff", "is_superuser", "is_active"):
            if extra_fields[field] is not True:
                raise ValueError(f"Superuser must have {field}=True.")
        return self._create_user(email, password, **extra_fields)
