"""Queue password reset emails and consume single-use reset links."""

import django_rq
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from rq import Retry

from .emails import send_password_reset_email
from .models import AuthSession
from .services import get_locked_user


class InvalidResetLink(Exception):
    """Indicate an unusable password reset link."""


def queue_password_reset(email):
    """Use the same queue path for every syntactically valid address."""
    django_rq.get_queue("default").enqueue(
        send_password_reset_email, email.strip().lower(),
        result_ttl=0, job_timeout=60, retry=Retry(max=2),
    )


@transaction.atomic
def confirm_password_reset(uidb64, token, password):
    """Check and consume a reset link while holding the account lock."""
    user = get_locked_user(uidb64)
    if user is None or not user.is_active or not user.has_usable_password():
        raise InvalidResetLink()
    if not default_token_generator.check_token(user, token):
        raise InvalidResetLink()
    validate_password(password, user=user)
    user.set_password(password)
    user.save(update_fields=["password"])
    AuthSession.objects.filter(user=user).delete()
