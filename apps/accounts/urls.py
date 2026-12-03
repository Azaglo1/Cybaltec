from django.urls import path

from .views import (
    StaffLoginView,
    StaffLogoutView,
    StaffPasswordChangeView,
    staff_checkin,
)

app_name = "accounts"

urlpatterns = [
    path(
        "login/",
        StaffLoginView.as_view(template_name="accounts/login.html"),
        name="login",
    ),
    path("logout/", StaffLogoutView.as_view(), name="logout"),
    path(
        "password-change/",
        StaffPasswordChangeView.as_view(),
        name="password_change",
    ),
    path("checkin/", staff_checkin, name="checkin"),
]