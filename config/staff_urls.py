"""Root URLconf for the staff portal domain (e.g. staff.cybaltec.com).

No /staff/ prefix is needed here because the domain itself separates the
staff portal from the public website.
"""

from django.shortcuts import redirect
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

from apps.accounts.views import StaffLoginView, StaffLogoutView, StaffPasswordChangeView, StaffProfileView, StaffProfileEditView, SupportTicketList, SupportTicketCreate, SupportTicketListView, SupportTicketCreateView, SupportTicketDetailView, staff_dashboard
from apps.core import views

urlpatterns = [
    path("", lambda request: redirect("management:home")),
    path("admin/", admin.site.urls),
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
    path("password-reset/", auth_views.PasswordResetView.as_view(template_name="accounts/password_reset_form.html"), name="password_reset"),
    path("password-reset/done/", auth_views.PasswordResetDoneView.as_view(template_name="accounts/password_reset_done.html"), name="password_reset_done"),
    path("reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(template_name="accounts/password_reset_confirm.html"), name="password_reset_confirm"),
    path("reset/done/", auth_views.PasswordResetCompleteView.as_view(template_name="accounts/password_reset_complete.html"), name="password_reset_complete"),
    path("profile/", StaffProfileView.as_view(), name="profile"),
    path("profile/edit/", StaffProfileEditView.as_view(), name="profile_edit"),
    path("support/", SupportTicketList.as_view(), name="support_ticket_list"),
    path("support/new/", SupportTicketCreate.as_view(), name="support_ticket_create"),
    path("dashboard/", staff_dashboard, name="dashboard"),
    path("check-in/", views.checkin, name="checkin"),
    path("support/tickets/", SupportTicketListView.as_view(), name="support_ticket_list"),
    path("support/tickets/new/", SupportTicketCreateView.as_view(), name="support_ticket_create"),
    path("support/tickets/<int:pk>/", SupportTicketDetailView.as_view(), name="support_ticket_detail"),
    path("service-worker.js", views.staff_service_worker, name="staff_service_worker"),
    path("accounts/", include("apps.accounts.urls")),
    path("management/", include("apps.management.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
