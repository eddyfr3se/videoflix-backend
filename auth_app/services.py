"""Create inactive accounts and consume activation links."""

import django_rq
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.http import urlsafe_base64_decode
from rq import Retry

from .emails import send_activation_email
from .tokens import activation_token


def queue_activation_email(user_id, token):
    """Queue delivery after the account transaction has committed."""
    django_rq.get_queue("default").enqueue(
        send_activation_email, user_id, token, result_ttl=0, job_timeout=60,
        retry=Retry(max=2),
    )


@transaction.atomic
def register_account(data):
    """Persist an inactive user and schedule the activation email."""
    user = get_user_model().objects.create_user(**data)
    token = activation_token.make_token(user)
    transaction.on_commit(
        lambda: queue_activation_email(user.pk, token), robust=True,
    )
    return {"user": user, "token": token}


def get_activation_user(uidb64):
    """Decode the identifier and lock the account for activation."""
    user_model = get_user_model()
    try:
        user_id = urlsafe_base64_decode(uidb64).decode()
        return user_model.objects.select_for_update().get(pk=user_id)
    except (ValueError, TypeError, OverflowError, user_model.DoesNotExist):
        return None


@transaction.atomic
def activate_account(uidb64, token):
    """Activate once, rejecting malformed, expired and already-used links."""
    user = get_activation_user(uidb64)
    if user is None or user.is_active:
        return False
    if not activation_token.check_token(user, token):
        return False
    user.is_active = True
    user.save(update_fields=["is_active"])
    return True
