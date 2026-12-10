"""Route public account registration and activation requests."""

from django.urls import path

from .views import (
    ActivationView, LoginView, LogoutView, RefreshView, RegistrationView,
)

urlpatterns = [
    path("register/", RegistrationView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("token/refresh/", RefreshView.as_view(), name="token-refresh"),
    path(
        "activate/<str:uidb64>/<str:token>/", ActivationView.as_view(),
        name="activate",
    ),
]
