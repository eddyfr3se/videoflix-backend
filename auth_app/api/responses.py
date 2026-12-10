"""Build documented account responses and HttpOnly cookie headers."""

from django.conf import settings
from rest_framework.response import Response
from rest_framework_simplejwt.settings import api_settings

from .sessions import issue_refresh_token


def set_token_cookie(response, name, token, lifetime):
    """Apply the same host-only cookie policy for each JWT."""
    response.set_cookie(
        name, str(token), max_age=int(lifetime.total_seconds()),
        httponly=True, secure=settings.JWT_COOKIE_SECURE,
        samesite="Lax", path="/",
    )


def create_login_response(user):
    """Set both JWT cookies and return only documented user information."""
    refresh = issue_refresh_token(user)
    response = Response({
        "detail": "Login successful",
        "user": {"id": user.pk, "username": user.email},
    })
    set_token_cookie(
        response, "access_token", refresh.access_token,
        api_settings.ACCESS_TOKEN_LIFETIME,
    )
    lifetime = api_settings.REFRESH_TOKEN_LIFETIME
    set_token_cookie(response, "refresh_token", refresh, lifetime)
    return response


def create_refresh_response(token):
    """Return the documented access field and replace its matching cookie."""
    access = token.access_token
    response = Response({"detail": "Token refreshed", "access": str(access)})
    set_token_cookie(
        response, "access_token", access, api_settings.ACCESS_TOKEN_LIFETIME,
    )
    return response


def create_logout_response():
    """Expire both cookies using the original path and security flags."""
    response = Response({
        "detail": "Logout successful! All tokens will be deleted. "
                  "Refresh token is now invalid.",
    })
    for name in ("access_token", "refresh_token"):
        response.delete_cookie(name, path="/", samesite="Lax")
        response.cookies[name]["httponly"] = True
        response.cookies[name]["secure"] = settings.JWT_COOKIE_SECURE
    return response
