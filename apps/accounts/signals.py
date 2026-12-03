from datetime import time

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from django.utils import timezone

from apps.attendance.models import Attendance


@receiver(user_logged_in)
def auto_mark_attendance(sender, request, user, **kwargs):
    """Automatically mark attendance when a staff member logs in."""
    if not user.is_authenticated:
        return
    is_staff = getattr(user, "is_staff_member", False) or user.is_superuser
    if not is_staff:
        return
    now = timezone.localtime()
    is_late = now.time() > time(9, 0)
    Attendance.objects.get_or_create(
        employee=user,
        date=now.date(),
        defaults={
            "status": "late" if is_late else "present",
            "check_in": now.time(),
            "is_late": is_late,
        },
    )
