"""Expose registration and account activation."""

from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from auth_app.services import activate_account

from .authentication import CookieRefreshAuthentication
from .permissions import HasTrustedOrigin
from .responses import (
    create_login_response, create_logout_response, create_refresh_response,
)
from .serializers import LoginSerializer, RegistrationSerializer
from .sessions import revoke_session


class PublicAccountView(APIView):
    """Keep public account responses independent of existing login cookies."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def finalize_response(self, request, response, *args, **kwargs):
        """Prevent caching of account data and link tokens."""
        response = super().finalize_response(
            request, response, *args, **kwargs,
        )
        response["Cache-Control"] = "no-store"
        return response


class RegistrationView(PublicAccountView):
    """Create an inactive account and return the documented response."""

    permission_classes = [HasTrustedOrigin]
    http_method_names = ["post", "options"]

    def post(self, request):
        """Validate the request and expose only user ID, email and token."""
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save()
        user = result["user"]
        return Response({
            "user": {"id": user.pk, "email": user.email},
            "token": result["token"],
        }, status=201)


class ActivationView(PublicAccountView):
    """Consume an activation link without requiring authentication."""

    http_method_names = ["get", "options"]

    def get(self, request, uidb64, token):
        """Return the documented message or a controlled error."""
        if activate_account(uidb64, token):
            return Response({"message": "Account successfully activated."})
        message = {"message": "Invalid or expired activation link."}
        return Response(message, status=400)


class LoginView(PublicAccountView):
    """Issue JWT cookies after successful email authentication."""

    permission_classes = [HasTrustedOrigin]
    http_method_names = ["post", "options"]

    def get_authenticate_header(self, request):
        """Keep rejected login credentials as HTTP 401."""
        return "Bearer"

    def post(self, request):
        """Authenticate the submitted email and password."""
        serializer = LoginSerializer(
            data=request.data, context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        return create_login_response(serializer.validated_data["user"])


class RefreshCookieView(PublicAccountView):
    """Require a refresh cookie on trusted account requests."""

    authentication_classes = [CookieRefreshAuthentication]
    permission_classes = [IsAuthenticated, HasTrustedOrigin]
    http_method_names = ["post", "options"]


class RefreshView(RefreshCookieView):
    """Renew access using only a valid refresh cookie."""

    def post(self, request):
        """Replace access without extending or rotating refresh."""
        return create_refresh_response(request.auth)


class LogoutView(RefreshCookieView):
    """Revoke the current cookie login and expire both JWT cookies."""

    def post(self, request):
        """Blacklist refresh and invalidate this session's access tokens."""
        revoke_session(request.auth["jti"])
        return create_logout_response()
