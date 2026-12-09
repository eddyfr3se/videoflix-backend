"""Verify registration, activation mail and single-use links."""

from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core import mail
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APITestCase

from auth_app.api.serializers import REGISTRATION_ERROR
from auth_app.emails import get_activation_context, send_activation_email
from auth_app.tokens import activation_token

User = get_user_model()


class RegistrationTests(APITestCase):
    """Check the exact registration contract and controlled failures."""

    def setUp(self):
        """Replace queue submission while keeping the real account database."""
        self.queue = self.enterContext(
            patch("auth_app.services.queue_activation_email"),
        )
        self.data = {
            "email": "viewer@example.com", "password": "MoonRiver-48-Cinema",
            "confirmed_password": "MoonRiver-48-Cinema",
        }

    def register(self, data=None, **headers):
        """Execute commit callbacks without contacting Redis."""
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                reverse("register"), self.data if data is None else data,
                format="json", **headers,
            )

    def test_registration_matches_documented_response(self):
        """Return 201 with exactly user ID/email and an activation token."""
        response = self.register()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(response.data), {"user", "token"})
        user = User.objects.get(email=self.data["email"])
        expected = {"id": user.pk, "email": user.email}
        self.assertEqual(response.data["user"], expected)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertFalse(response.cookies)
        self.queue.assert_called_once_with(user.pk, response.data["token"])

    def test_registration_token_and_persisted_account(self):
        """Issue an activation token for an inactive account."""
        response = self.register()
        user = User.objects.get(email=self.data["email"])
        self.assertTrue(
            activation_token.check_token(user, response.data["token"]),
        )
        self.assertFalse(user.is_active)
        self.assertTrue(user.check_password(self.data["password"]))

    def test_invalid_fields_share_one_general_error(self):
        """Reject missing, invalid, weak and mismatched input generically."""
        cases = [
            {}, {**self.data, "email": "invalid"},
            {**self.data, "confirmed_password": "different"},
            {**self.data, "password": "123", "confirmed_password": "123"},
            {**self.data, "email": ""}, {**self.data, "password": ""},
        ]
        for data in cases:
            with self.subTest(data=data):
                response = self.register(data)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data, {"detail": REGISTRATION_ERROR})
        self.assertEqual((User.objects.count(), self.queue.call_count), (0, 0))

    def test_duplicate_email_is_case_insensitive_and_general(self):
        """Hide account existence and do not send another activation email."""
        self.register()
        self.queue.reset_mock()
        response = self.register({**self.data, "email": "VIEWER@EXAMPLE.COM"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {"detail": REGISTRATION_ERROR})
        self.assertEqual(User.objects.count(), 1)
        self.queue.assert_not_called()

    def test_concurrent_duplicate_returns_controlled_error(self):
        """Handle a uniqueness race after serializer validation."""
        with patch("auth_app.api.serializers.register_account") as create:
            create.side_effect = IntegrityError("duplicate")
            response = self.register()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {"detail": REGISTRATION_ERROR})

    def test_email_is_normalized_and_privileges_cannot_be_supplied(self):
        """Ignore undeclared fields and preserve inactive normal accounts."""
        response = self.register({
            **self.data, "email": "Viewer@Example.COM", "is_active": True,
            "is_staff": True, "is_superuser": True, "username": "admin",
        })
        user = User.objects.get(pk=response.data["user"]["id"])
        self.assertEqual(user.email, "viewer@example.com")
        self.assertFalse(user.is_active or user.is_staff or user.is_superuser)
        self.assertNotEqual(user.username, "admin")

    def test_untrusted_browser_origins_are_rejected(self):
        """Reject cross-site submissions before creating an account."""
        for headers in (
            {"HTTP_ORIGIN": "http://untrusted.example"},
            {"HTTP_ORIGIN": "null"}, {"HTTP_SEC_FETCH_SITE": "cross-site"},
        ):
            with self.subTest(headers=headers):
                self.assertEqual(self.register(**headers).status_code, 403)
        self.assertFalse(User.objects.exists())
        self.queue.assert_not_called()

    def test_frontend_origin_is_allowed_with_stale_cookies(self):
        """Registration is public and independent of previous login state."""
        self.client.cookies["access_token"] = "expired-cookie"
        response = self.register(HTTP_ORIGIN="http://127.0.0.1:5500")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response["Access-Control-Allow-Origin"], "http://127.0.0.1:5500",
        )

    def test_registration_rejects_other_methods(self):
        """Expose only the documented POST operation and OPTIONS."""
        self.assertEqual(self.client.get(reverse("register")).status_code, 405)
        self.assertFalse(User.objects.exists())

    def test_delivery_is_deferred_until_commit(self):
        """Avoid email jobs before the account transaction is committed."""
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            self.client.post(reverse("register"), self.data, format="json")
            self.queue.assert_not_called()
        self.assertEqual(len(callbacks), 1)
        callbacks[0]()
        self.queue.assert_called_once()

    def test_rollback_discards_account_and_delivery_callback(self):
        """Do not send activation mail for a rolled-back account."""
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with transaction.atomic():
                self.client.post(reverse("register"), self.data, format="json")
                transaction.set_rollback(True)
        self.assertFalse(User.objects.exists())
        self.assertEqual(callbacks, [])
        self.queue.assert_not_called()

    def test_queue_outage_is_logged_without_losing_the_created_account(self):
        """Keep the committed account and report queue submission failures."""
        self.queue.side_effect = ConnectionError("queue unavailable")
        with self.assertLogs("django.test", level="ERROR"):
            response = self.register()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.count(), 1)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class ActivationTests(APITestCase):
    """Check mail content, activation and invalid link handling."""

    def setUp(self):
        """Create an inactive fixture account and its activation URL."""
        self.user = User.objects.create_user(
            "viewer@example.com", "Local-48-Pass",
        )
        self.token = activation_token.make_token(self.user)
        self.uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        self.url = reverse("activate", args=[self.uid, self.token])

    def test_activation_matches_documented_response(self):
        """Activate the account without cookies and consume the link once."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        expected = {"message": "Account successfully activated."}
        self.assertEqual(response.data, expected)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertFalse(response.cookies)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertEqual(self.client.get(self.url).status_code, 400)

    def test_malformed_unknown_and_wrong_user_links_fail(self):
        """Return controlled 400 responses without activating the account."""
        for uid, token in (
            ("bad", self.token), ("_w", self.token), (self.uid, "invalid"),
            (urlsafe_base64_encode(b"99999999"), self.token),
            (urlsafe_base64_encode(b"not-a-number"), self.token),
        ):
            with self.subTest(uid=uid):
                url = reverse("activate", args=[uid, token])
                response = self.client.get(url)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(set(response.data), {"message"})
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    @override_settings(PASSWORD_RESET_TIMEOUT=60)
    def test_expired_link_fails(self):
        """Reject a correctly signed activation token after its timeout."""
        later = datetime.now() + timedelta(seconds=61)
        with patch.object(activation_token, "_now", return_value=later):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_token_cannot_activate_a_different_account(self):
        """Bind every activation token to its original account."""
        other = User.objects.create_user("other@example.com")
        uid = urlsafe_base64_encode(force_bytes(other.pk))
        response = self.client.get(reverse("activate", args=[uid, self.token]))
        self.assertEqual(response.status_code, 400)
        other.refresh_from_db()
        self.assertFalse(other.is_active)

    def test_activation_rejects_post(self):
        """Keep the documented activation route GET-only."""
        self.assertEqual(self.client.post(self.url).status_code, 405)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)

    def test_email_contains_frontend_link_and_html_alternative(self):
        """Keep the mail link compatible with the supplied frontend page."""
        send_activation_email(self.user.pk, self.token)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.user.email])
        self.assertEqual(message.subject, "Confirm your email")
        context = get_activation_context(self.user, self.token)
        url = urlparse(context["activation_url"])
        self.assertEqual(url.path, "/pages/auth/activate.html")
        expected = {"uid": [self.uid], "token": [self.token]}
        self.assertEqual(parse_qs(url.query), expected)
        self.assertIn(context["activation_url"], message.body)
        self.assertEqual(message.alternatives[0].mimetype, "text/html")
        self.assertIn("Activate account", message.alternatives[0].content)

    def test_stale_account_does_not_receive_queued_email(self):
        """Skip messages when the account no longer needs activation."""
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])
        send_activation_email(self.user.pk, self.token)
        self.user.delete()
        send_activation_email(self.user.pk, self.token)
        self.assertEqual(len(mail.outbox), 0)

    def test_mail_delivery_error_reaches_the_worker(self):
        """Do not silently treat an SMTP failure as delivered mail."""
        with patch("auth_app.emails.EmailMultiAlternatives.send") as send:
            send.side_effect = OSError("mail backend unavailable")
            with self.assertRaises(OSError):
                send_activation_email(self.user.pk, self.token)
