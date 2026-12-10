"""Issue and revoke cookie login sessions."""

from datetime import datetime, timezone as datetime_timezone

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken, OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken

from auth_app.models import AuthSession


@transaction.atomic
def issue_refresh_token(user):
    """Link both JWTs to a server-side session for this login."""
    refresh = RefreshToken.for_user(user)
    refresh["session_id"] = refresh["jti"]
    AuthSession.objects.create(
        user=user, refresh_jti=refresh["jti"],
        expires_at=datetime.fromtimestamp(
            refresh["exp"], datetime_timezone.utc,
        ),
    )
    OutstandingToken.objects.filter(jti=refresh["jti"]).update(
        token=str(refresh),
    )
    return refresh


def get_auth_session(token, user):
    """Reject revoked, missing or expired sessions for the token's user."""
    try:
        return AuthSession.objects.get(
            refresh_jti=token.get("session_id"), user=user,
            expires_at__gt=timezone.now(),
        )
    except AuthSession.DoesNotExist as error:
        raise AuthenticationFailed("Invalid or expired session.") from error


def read_refresh_token(raw_token):
    """Validate token type, signature, expiration and blacklist membership."""
    try:
        token = RefreshToken(raw_token)
    except TokenError as error:
        raise InvalidToken("Invalid refresh token.") from error
    if token.get("session_id") != token["jti"]:
        raise InvalidToken("Invalid refresh session.")
    return token


@transaction.atomic
def revoke_session(refresh_jti):
    """Blacklist refresh and revoke every access token from this login."""
    for token in OutstandingToken.objects.filter(jti=refresh_jti):
        BlacklistedToken.objects.get_or_create(token=token)
    AuthSession.objects.filter(refresh_jti=refresh_jti).delete()
