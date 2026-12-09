"""Expose registration and account activation."""

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from auth_app.services import activate_account

from .permissions import HasTrustedOrigin
from .serializers import RegistrationSerializer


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
