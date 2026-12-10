"""Verify the password reset endpoints, delivery and session revocation."""

from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APITestCase

from auth_app.emails import send_password_reset_email
from auth_app.models import AuthSession
from auth_app.tokens import activation_token

OLD_PASSWORD = "Local-Moon-Cinema-845"
NEW_PASSWORD = "Different-Maple-462!"
RESET = "/api/password_reset/"
LOGIN = "/api/login/"


class PasswordResetTests(APITestCase):
    """Cover both public password routes and the local mail content."""

    def setUp(self):
        """Create an active account with a reset link."""
        self.user = get_user_model().objects.create_user(
            "viewer@example.com", OLD_PASSWORD, is_active=True,
        )
        self.uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        self.token = default_token_generator.make_token(self.user)
        self.confirm_url = reverse(
            "password-confirm", args=[self.uid, self.token],
        )
        self.payload = {
            "new_password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD,
        }

    def test_request_response_is_identical_for_all_valid_addresses(self):
        """Use the same outward response and queue path for every address."""
        addresses = [self.user.email, "unknown@example.com"]
        with patch("auth_app.api.views.queue_password_reset") as queue:
            for email in addresses:
                response = self.client.post(RESET, {"email": email})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data, {
                    "detail": "An email has been sent to reset your password.",
                })
                self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(queue.call_count, 2)

    def test_bad_address_and_foreign_origin_do_not_queue(self):
        """Reject invalid requests before contacting the worker."""
        with patch("auth_app.api.views.queue_password_reset") as queue:
            self.assertEqual(self.client.post(RESET).status_code, 400)
            response = self.client.post(
                RESET, {"email": self.user.email},
                HTTP_ORIGIN="https://foreign.example",
            )
            self.assertEqual(response.status_code, 403)
        queue.assert_not_called()

    def test_mail_targets_frontend_with_valid_token(self):
        """Deliver matching plain and HTML alternatives for the active user."""
        send_password_reset_email(self.user.email)
        message, = mail.outbox
        lines = message.body.splitlines()
        link = next(line for line in lines if "?uid=" in line)
        parsed = urlparse(link)
        params = parse_qs(parsed.query)
        self.assertEqual(parsed.path, "/pages/auth/confirm_password.html")
        self.assertEqual(params["uid"], [self.uid])
        token, = params["token"]
        self.assertTrue(default_token_generator.check_token(self.user, token))
        self.assertEqual(message.to, [self.user.email])
        self.assertEqual(message.alternatives[0].mimetype, "text/html")

    def test_worker_skips_unknown_inactive_and_unusable_accounts(self):
        """Only send reset messages for accounts that can sign in."""
        send_password_reset_email("unknown@example.com")
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        send_password_reset_email(self.user.email)
        self.user.is_active = True
        self.user.set_unusable_password()
        self.user.save(update_fields=["is_active", "password"])
        send_password_reset_email(self.user.email)
        self.assertEqual(mail.outbox, [])

    def test_success_changes_password_and_consumes_link(self):
        """Save the new password securely and reject a replay."""
        response = self.client.post(self.confirm_url, self.payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {
            "detail": "Your Password has been successfully reset.",
        })
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        self.assertFalse(self.user.check_password(OLD_PASSWORD))
        repeated = self.client.post(self.confirm_url, self.payload)
        self.assertEqual(repeated.status_code, 400)

    def test_invalid_identifier_and_activation_token_are_rejected(self):
        """Reject malformed links and the token for a different purpose."""
        for uid, token in (
            ("broken", self.token),
            (self.uid, "invalid"),
            (self.uid, activation_token.make_token(self.user)),
        ):
            url = reverse("password-confirm", args=[uid, token])
            response = self.client.post(url, self.payload)
            self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD_PASSWORD))

    @override_settings(PASSWORD_RESET_TIMEOUT=60)
    def test_expired_link_returns_400(self):
        """Reject correctly signed reset tokens after their lifetime."""
        later = datetime.now() + timedelta(seconds=61)
        with patch.object(default_token_generator, "_now", return_value=later):
            response = self.client.post(self.confirm_url, self.payload)
        self.assertEqual(response.status_code, 400)

    def test_bad_password_does_not_consume_link(self):
        """Keep the link usable after invalid or mismatched passwords."""
        for payload in (
            {**self.payload, "confirm_password": "different"},
            {"new_password": "123", "confirm_password": "123"},
            {"new_password": NEW_PASSWORD},
        ):
            response = self.client.post(self.confirm_url, payload)
            self.assertEqual(response.status_code, 400)
        response = self.client.post(self.confirm_url, self.payload)
        self.assertEqual(response.status_code, 200)

    def test_reset_revokes_existing_sessions_and_allows_new_login(self):
        """Invalidate the old login while accepting the new password."""
        credentials = {"email": self.user.email, "password": OLD_PASSWORD}
        self.assertEqual(self.client.post(LOGIN, credentials).status_code, 200)
        self.assertTrue(AuthSession.objects.filter(user=self.user).exists())
        self.assertEqual(
            self.client.post(self.confirm_url, self.payload).status_code, 200,
        )
        self.assertFalse(AuthSession.objects.filter(user=self.user).exists())
        refresh = self.client.post("/api/token/refresh/")
        self.assertEqual(refresh.status_code, 401)
        self.assertEqual(self.client.post(LOGIN, credentials).status_code, 401)
        credentials["password"] = NEW_PASSWORD
        self.assertEqual(self.client.post(LOGIN, credentials).status_code, 200)
