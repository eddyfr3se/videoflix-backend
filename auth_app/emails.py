"""Build and send account activation messages."""

from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


def get_email_context(user, token, page):
    """Build a frontend account link and email context."""
    base_url = settings.FRONTEND_BASE_URL.rstrip("/")
    query = urlencode({
        "uid": urlsafe_base64_encode(force_bytes(user.pk)), "token": token,
    })
    return {
        "email": user.email,
        "account_url": f"{base_url}/pages/auth/{page}.html?{query}",
        "logo_url": f"{base_url}/EmailTemplates_Backend/Logo.svg",
    }


def get_activation_context(user, token):
    """Provide the activation link for the activation template."""
    context = get_email_context(user, token, "activate")
    return {**context, "activation_url": context["account_url"]}


def send_account_email(subject, template, user, context):
    """Send text and HTML alternatives using the configured mail backend."""
    message = EmailMultiAlternatives(
        subject, render_to_string(f"emails/{template}.txt", context),
        settings.DEFAULT_FROM_EMAIL, [user.email],
    )
    html = render_to_string(f"emails/{template}.html", context)
    message.attach_alternative(html, "text/html")
    message.send()


def send_activation_email(user_id, token):
    """Send activation mail while the account remains inactive."""
    user = get_user_model().objects.filter(pk=user_id, is_active=False).first()
    if user is not None:
        context = get_activation_context(user, token)
        send_account_email("Confirm your email", "activation", user, context)


def send_password_reset_email(email):
    """Send a reset link for an active account with a usable password."""
    user = get_user_model().objects.filter(email=email, is_active=True).first()
    if user is None or not user.has_usable_password():
        return
    token = default_token_generator.make_token(user)
    context = get_email_context(user, token, "confirm_password")
    send_account_email("Reset your password", "password_reset", user, context)
