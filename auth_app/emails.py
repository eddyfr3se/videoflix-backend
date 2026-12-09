"""Build and send account activation messages."""

from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


def get_activation_context(user, token):
    """Build the URL expected by the supplied activation page."""
    base_url = settings.FRONTEND_BASE_URL.rstrip("/")
    query = urlencode({
        "uid": urlsafe_base64_encode(force_bytes(user.pk)), "token": token,
    })
    return {
        "email": user.email,
        "activation_url": f"{base_url}/pages/auth/activate.html?{query}",
        "logo_url": f"{base_url}/EmailTemplates_Backend/Logo.svg",
    }


def send_activation_email(user_id, token):
    """Send text and HTML alternatives using the configured mail backend."""
    user = get_user_model().objects.filter(pk=user_id, is_active=False).first()
    if user is None:
        return
    context = get_activation_context(user, token)
    message = EmailMultiAlternatives(
        "Confirm your email",
        render_to_string("emails/activation.txt", context),
        settings.DEFAULT_FROM_EMAIL, [user.email],
    )
    html = render_to_string("emails/activation.html", context)
    message.attach_alternative(html, "text/html")
    message.send()
