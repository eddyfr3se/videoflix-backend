"""Issue single-use account activation tokens."""

from django.contrib.auth.tokens import PasswordResetTokenGenerator


class ActivationTokenGenerator(PasswordResetTokenGenerator):
    """Bind activation links to the account's inactive state."""

    key_salt = "auth_app.tokens.ActivationTokenGenerator"

    def _make_hash_value(self, user, timestamp):
        """Invalidate the token as soon as the account becomes active."""
        return f"{super()._make_hash_value(user, timestamp)}{user.is_active}"


activation_token = ActivationTokenGenerator()
