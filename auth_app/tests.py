"""Verify account storage before public API implementation."""

from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AccountModelTests(TestCase):
    """Check email uniqueness, activation and starter compatibility."""

    def test_normal_user_is_inactive_and_password_is_hashed(self):
        """Normalize email and keep the new account inactive."""
        user = User.objects.create_user(
            " Viewer@Example.COM ", "local-test-pass",
        )
        self.assertEqual(user.email, "viewer@example.com")
        self.assertTrue(user.check_password("local-test-pass"))
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.username)

    def test_case_insensitive_duplicate_is_rejected_by_database(self):
        """Protect uniqueness even when a write bypasses model saving."""
        User.objects.create_user("viewer@example.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.bulk_create([
                User(email="VIEWER@example.com", username="another-viewer"),
            ])

    def test_missing_email_is_rejected(self):
        """Require email for manager-created accounts."""
        for email in (None, "", "   "):
            with self.subTest(email=email), self.assertRaises(ValueError):
                User.objects.create_user(email)

    def test_starter_can_create_superuser_with_username(self):
        """Accept the exact keyword arguments used by the entrypoint."""
        user = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="local-pass",
        )
        self.assertEqual(User.objects.get(username="admin"), user)
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)

    def test_superuser_requires_all_administrative_flags(self):
        """Reject inactive or unprivileged superusers."""
        for field in ("is_active", "is_staff", "is_superuser"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                User.objects.create_superuser(
                    "admin@example.com", **{field: False},
                )

    def test_email_authentication_requires_activation(self):
        """Use email credentials and reject inactive accounts."""
        user = User.objects.create_user(
            "viewer@example.com", "local-test-pass",
        )
        credentials = {"email": user.email, "password": "local-test-pass"}
        self.assertIsNone(authenticate(**credentials))
        user.is_active = True
        user.save(update_fields=["is_active"])
        self.assertEqual(authenticate(**credentials), user)

    def test_admin_lists_custom_users_for_staff(self):
        """Verify the custom account admin against the configured model."""
        admin = User.objects.create_superuser(
            "admin@example.com", "local-pass",
        )
        self.client.force_login(admin)
        response = self.client.get(reverse("admin:auth_app_user_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, admin.email)

    def test_admin_add_form_requires_email(self):
        """Include email when adding an account in admin."""
        admin = User.objects.create_superuser(
            "admin@example.com", "local-pass",
        )
        self.client.force_login(admin)
        response = self.client.get(reverse("admin:auth_app_user_add"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="email"')
