"""Verify the cookie login contract and session revocation."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import path
from rest_framework.response import Response
from rest_framework.test import APIClient, APITestCase
from rest_framework.views import APIView
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import AccessToken

from core.urls import urlpatterns as project_urls

ORIGIN = "http://127.0.0.1:5500"
PASSWORD = "Local-Moon-Cinema-845"
REFRESH_URL = "/api/token/refresh/"
JWT_COOKIES = {"access_token", "refresh_token"}
INVALID_CREDENTIALS = "Invalid email or password."


class SessionProbe(APIView):
    """Exercise the default authentication policy in tests."""

    def get(self, request):
        """Return the authenticated account ID."""
        return Response({"id": request.user.pk})


urlpatterns = [*project_urls, path("test-session/", SessionProbe.as_view())]


@override_settings(ROOT_URLCONF=__name__)
class SessionTests(APITestCase):
    """Exercise the account routes and their cookie-only access policy."""

    def setUp(self):
        """Create an active account with an internal username."""
        self.user = get_user_model().objects.create_user(
            "viewer@example.com", PASSWORD, is_active=True,
        )
        self.credentials = {"email": self.user.email, "password": PASSWORD}

    def login(self, client=None, **headers):
        """Log in using the public email field."""
        return (client or self.client).post(
            "/api/login/", self.credentials, format="json", **headers,
        )

    def assert_cookie(self, cookie, lifetime, secure=False):
        """Check the host-only cookie attributes and lifetime."""
        self.assertTrue(cookie["httponly"])
        self.assertEqual(bool(cookie["secure"]), secure)
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(cookie["path"], "/")
        self.assertEqual(cookie["domain"], "")
        self.assertEqual(int(cookie["max-age"]), lifetime)

    @override_settings(JWT_COOKIE_SECURE=False)
    def test_login_response_and_cookie_lifetimes(self):
        """Return the documented email alias and two HttpOnly cookies."""
        self.credentials["email"] = self.user.email.upper()
        response = self.login(HTTP_ORIGIN=ORIGIN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "detail": "Login successful",
            "user": {"id": self.user.pk, "username": self.user.email},
        })
        self.assertEqual(set(response.cookies), JWT_COOKIES)
        self.assert_cookie(response.cookies["access_token"], 1800)
        self.assert_cookie(response.cookies["refresh_token"], 86400)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(response["Access-Control-Allow-Credentials"], "true")

    def test_bad_credentials_and_inactive_user_share_one_error(self):
        """Avoid disclosing whether the email belongs to an active account."""
        for data in (
            {**self.credentials, "password": "wrong"},
            {**self.credentials, "email": "unknown@example.com"},
            self.credentials,
        ):
            if data is self.credentials:
                self.user.is_active = False
                self.user.save(update_fields=["is_active"])
            result = self.client.post("/api/login/", data)
            self.assertEqual(result.status_code, 401)
            self.assertEqual(result.data["detail"], INVALID_CREDENTIALS)
            self.assertFalse(result.cookies)

    def test_login_requires_email_field(self):
        """Reject an incomplete payload using the old username field."""
        result = self.client.post(
            "/api/login/", {"username": self.user.email, "password": PASSWORD},
        )
        self.assertEqual(result.status_code, 400)

    def test_refresh_and_logout_require_cookie_even_with_access(self):
        """Reject the refresh JWT in the body and require its cookie."""
        self.login()
        token = self.client.cookies.pop("refresh_token").value
        for url in (REFRESH_URL, "/api/logout/"):
            response = self.client.post(url, {"refresh": token}, format="json")
            self.assertEqual(response.status_code, 400)

    def test_invalid_refresh_cookie_returns_401(self):
        """Reject an invalid refresh cookie without issuing a new one."""
        self.client.cookies["refresh_token"] = "invalid"
        for url in (REFRESH_URL, "/api/logout/"):
            response = self.client.post(url)
            self.assertEqual(response.status_code, 401)
            self.assertFalse(response.cookies)

    @override_settings(JWT_COOKIE_SECURE=False)
    def test_refresh_replaces_expired_access_without_rotation(self):
        """Return the exact new access JWT in the body and in its cookie."""
        self.login()
        old = AccessToken(self.client.cookies["access_token"].value)
        old.set_exp(lifetime=timedelta(seconds=-5))
        self.client.cookies["access_token"] = str(old)
        self.assertEqual(self.client.get("/test-session/").status_code, 401)
        response = self.client.post(REFRESH_URL)
        new = response.cookies["access_token"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "detail": "Token refreshed", "access": new.value,
        })
        self.assertEqual(set(response.cookies), {"access_token"})

    def test_access_token_requires_cookie_and_live_session(self):
        """Reject a bearer header and accept the signed host cookie."""
        response = self.login()
        raw = response.cookies["access_token"].value
        result = APIClient().get(
            "/test-session/", HTTP_AUTHORIZATION=f"Bearer {raw}",
        )
        self.assertEqual(result.status_code, 401)
        authenticated = self.client.get("/test-session/")
        self.assertEqual(authenticated.json(), {"id": self.user.pk})

    @override_settings(JWT_COOKIE_SECURE=True)
    def test_secure_login_and_logout_cookies(self):
        """Use Secure with HTTPS and expire the same two cookie names."""
        response = self.login(secure=True)
        self.assert_cookie(response.cookies["access_token"], 1800, secure=True)
        refresh = response.cookies["refresh_token"]
        self.assert_cookie(refresh, 86400, secure=True)
        self.client.cookies.pop("access_token")
        response = self.client.post("/api/logout/", secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.cookies), JWT_COOKIES)
        for name in ("access_token", "refresh_token"):
            self.assert_cookie(response.cookies[name], 0, secure=True)

    def test_logout_revokes_only_current_session(self):
        """Reject the old tokens while leaving a second login usable."""
        response = self.login()
        cookies = {name: item.value for name, item in response.cookies.items()}
        other = APIClient()
        self.login(other)
        self.assertEqual(self.client.post("/api/logout/").status_code, 200)
        self.assertTrue(BlacklistedToken.objects.filter(
            token__user=self.user, token__token=cookies["refresh_token"],
        ).exists())
        self.client.cookies.load(cookies)
        self.assertEqual(self.client.get("/test-session/").status_code, 401)
        self.assertEqual(self.client.post(REFRESH_URL).status_code, 401)
        self.assertEqual(other.get("/test-session/").status_code, 200)

    def test_foreign_origins_cannot_change_cookie_session(self):
        """Reject foreign origins despite valid credentials or cookies."""
        headers = {"HTTP_ORIGIN": "https://foreign.example"}
        self.assertEqual(self.login(**headers).status_code, 403)
        self.login()
        for url in (REFRESH_URL, "/api/logout/"):
            self.assertEqual(self.client.post(url, **headers).status_code, 403)
        self.assertEqual(self.client.get("/test-session/").status_code, 200)

    def test_password_change_invalidates_both_existing_tokens(self):
        """Reject both tokens after the stored password changes."""
        self.login()
        self.user.set_password("New-Local-Cinema-928")
        self.user.save(update_fields=["password"])
        self.assertEqual(self.client.get("/test-session/").status_code, 401)
        self.assertEqual(self.client.post(REFRESH_URL).status_code, 401)
