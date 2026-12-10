"""Authenticate JWT cookies without accepting authorization headers."""

from rest_framework.exceptions import APIException
from rest_framework_simplejwt.authentication import JWTAuthentication

from .sessions import get_auth_session, read_refresh_token


class MissingRefreshCookie(APIException):
    """Represent the documented missing-cookie response."""

    status_code = 400
    default_detail = "Refresh token missing."
    default_code = "missing_refresh_cookie"


class CookieJWTAuthentication(JWTAuthentication):
    """Require a valid access cookie, active user and live login session."""

    def authenticate(self, request):
        """Ignore headers and authenticate only the access_token cookie."""
        raw_token = request.COOKIES.get("access_token")
        if not raw_token:
            return None
        token = self.get_validated_token(raw_token)
        user = self.get_user(token)
        get_auth_session(token, user)
        return user, token


class CookieRefreshAuthentication(JWTAuthentication):
    """Allow refresh and logout independently of an expired access cookie."""

    def authenticate(self, request):
        """Require the documented refresh cookie and its live session."""
        raw_token = request.COOKIES.get("refresh_token")
        if not raw_token:
            raise MissingRefreshCookie()
        token = read_refresh_token(raw_token)
        user = self.get_user(token)
        get_auth_session(token, user)
        return user, token
