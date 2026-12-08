"""Manage email accounts through the Django administration."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class AccountAdmin(UserAdmin):
    """Display activation status and search accounts by email."""

    list_display = ("email", "username", "is_active", "is_staff")
    ordering = ("email",)
    search_fields = ("email", "username")
    add_fieldsets = ((None, {
        "classes": ("wide",),
        "fields": ("username", "email", "password1", "password2", "is_active"),
    }),)
