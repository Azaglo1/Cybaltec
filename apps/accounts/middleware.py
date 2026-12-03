"""Middleware that records disclosed in-app activity for staff sessions."""
import logging

from django.shortcuts import redirect
from django.urls import reverse

from .activity import record_activity

logger = logging.getLogger(__name__)


class RequirePasswordChangeMiddleware:
    """Limit staff with temporary passwords to changing passwords or logging out."""

    ALLOWED_URL_NAMES = {"password_change", "logout"}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if (
            getattr(request, "urlconf", None) != "config.staff_urls"
            or not request.user.is_authenticated
            or not request.user.must_change_password
        ):
            return None

        if (
            request.resolver_match
            and request.resolver_match.url_name in self.ALLOWED_URL_NAMES
        ):
            return None

        return redirect(
            reverse("accounts:password_change", urlconf="config.staff_urls")
        )


class StaffActivityMiddleware:
    """Log each request made by an authenticated staff member.

    Activity is only recorded for users flagged as staff members (or admins)
    and is grouped into a :class:`~apps.accounts.models.StaffSession`. Logging
    never blocks a response: any failure is swallowed and logged.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            record_activity(request, response)
        except Exception:  # pragma: no cover - auditing must never break UX
            logger.exception("Failed to record staff activity")
        return response