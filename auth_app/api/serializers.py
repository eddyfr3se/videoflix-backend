"""Validate the documented account registration fields."""

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed

from auth_app.services import register_account

REGISTRATION_ERROR = "Please check your entries and try again."


class RegistrationSerializer(serializers.Serializer):
    """Create accounts without revealing whether an email already exists."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=128,
    )
    confirmed_password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=128,
    )

    def run_validation(self, data=serializers.empty):
        """Return the same public error for all invalid registration data."""
        try:
            return super().run_validation(data)
        except serializers.ValidationError:
            raise serializers.ValidationError({"detail": REGISTRATION_ERROR})

    def validate_email(self, value):
        """Normalize email and reject existing accounts."""
        value = value.strip().lower()
        if get_user_model().objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(REGISTRATION_ERROR)
        return value

    def validate(self, attrs):
        """Check password confirmation and Django's configured validators."""
        if attrs["password"] != attrs["confirmed_password"]:
            raise serializers.ValidationError(REGISTRATION_ERROR)
        validate_password(
            attrs["password"], user=get_user_model()(email=attrs["email"]),
        )
        return attrs

    def create(self, validated_data):
        """Handle concurrent duplicate registrations with the same error."""
        validated_data.pop("confirmed_password")
        try:
            return register_account(validated_data)
        except IntegrityError:
            raise serializers.ValidationError({"detail": REGISTRATION_ERROR})


class LoginSerializer(serializers.Serializer):
    """Validate email credentials without exposing account existence."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=128,
    )

    def validate(self, attrs):
        """Authenticate active accounts using normalized email addresses."""
        user = authenticate(
            request=self.context.get("request"),
            email=attrs["email"].strip().lower(), password=attrs["password"],
        )
        if user is None:
            raise AuthenticationFailed("Invalid email or password.")
        return {"user": user}


class PasswordResetSerializer(serializers.Serializer):
    """Validate the email address receiving a reset link."""

    email = serializers.EmailField(max_length=254)


class PasswordConfirmSerializer(serializers.Serializer):
    """Require the documented password fields and matching values."""

    new_password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=128,
    )
    confirm_password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=128,
    )

    def validate(self, attrs):
        """Reject a mismatched password confirmation."""
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": "Passwords do not match."},
            )
        return attrs
