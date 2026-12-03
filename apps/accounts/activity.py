"""Helpers for disclosed staff activity auditing.

These utilities back the staff session log: opening a session on the first
tracked request, recording in-app activity, and emailing a session summary to
the administrator on logout. The staff member is shown a disclosure notice and
must acknowledge it before the required check-in photo is stored.
"""
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import StaffActivity, StaffSession

# Requests that should never be recorded as staff activity.
_EXCLUDED_PREFIXES = (
    "/static",
    "/media",
    "/accounts/logout",
    "/accounts/checkin",
    "/accounts/activity",
)


def _client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def get_open_session(request, create=True):
    """Return the open :class:`StaffSession` for the request's session, if any."""
    session_key = request.session.session_key
    if not session_key:
        return None
    session = (
        StaffSession.objects.filter(session_key=session_key, ended_at__isnull=True)
        .order_by("-started_at")
        .first()
    )
    if session is None and create:
        user = request.user
        session = StaffSession.objects.create(
            user=user,
            session_key=session_key,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:400],
        )
    return session


def record_activity(request, response):
    """Record a single in-app request against the open staff session."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return
    if not (getattr(user, "is_staff_member", False) or user.is_superuser):
        return

    path = request.path
    if path.startswith(_EXCLUDED_PREFIXES):
        return

    session = get_open_session(request, create=True)
    if session is None:
        return

    StaffActivity.objects.create(
        session=session,
        method=request.method,
        path=path[:300],
        status_code=getattr(response, "status_code", 0) or 0,
    )


def close_session_and_notify(request):
    """Close the open session for the request and email a digest to the admin."""
    session = get_open_session(request, create=False)
    if session is None:
        return None
    if session.ended_at is None:
        session.ended_at = timezone.now()
        session.save(update_fields=["ended_at"])
    send_session_digest(session)
    return session


def send_session_digest(session):
    """Email a plain-text summary of a staff session to the administrator."""
    recipient = getattr(settings, "STAFF_AUDIT_EMAIL", "info.cybaltec@gmail.com")
    activities = list(session.activities.all())
    duration = session.duration_seconds()
    hours, remainder = divmod(duration, 3600)
    minutes, seconds = divmod(remainder, 60)

    lines = [
        "Cybaltec — Staff activity summary",
        "=" * 40,
        f"Staff:        {session.user.get_full_name() or session.user.username}",
        f"Username:     {session.user.username}",
        f"Started:      {session.started_at:%Y-%m-%d %H:%M:%S}",
        f"Ended:        {session.ended_at:%Y-%m-%d %H:%M:%S}" if session.ended_at else "Ended:        (still open)",
        f"Duration:     {hours}h {minutes}m {seconds}s",
        f"IP address:   {session.ip_address or 'unknown'}",
        f"Check-in photo attached: {'yes' if session.checkin_photo else 'no'}",
        f"Consent recorded: {'yes' if session.consent else 'no'}",
        "",
        f"Activity ({len(activities)} events)",
        "-" * 40,
    ]
    for a in activities:
        lines.append(f"{a.timestamp:%H:%M:%S}  {a.method:<5} {a.path}  [{a.status_code}]")
    if not activities:
        lines.append("(no in-app activity recorded)")

    send_mail(
        subject=f"Staff activity summary — {session.user.username}",
        message="\n".join(lines),
        from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@cybaltech.com"),
        recipient_list=[recipient],
        fail_silently=True,
    )