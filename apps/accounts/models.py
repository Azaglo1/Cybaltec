from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.db import models
from django.utils import timezone


class Role(models.Model):
    """Access role within the organisation (e.g. Admin, Manager, Staff)."""

    name = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    is_privileged = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class User(AbstractUser):
    """Custom user with an organisation role and contact metadata."""

    role = models.ForeignKey(
        Role, null=True, blank=True, on_delete=models.SET_NULL, related_name="users"
    )
    phone = models.CharField(max_length=30, blank=True)
    is_staff_member = models.BooleanField(
        default=False, help_text="Counts as an active staff member of the company."
    )
    must_change_password = models.BooleanField(
        default=False,
        help_text="Require a password change after signing in with a temporary password.",
    )
    temporary_password_issued = models.BooleanField(
        default=False,
        help_text="Indicates that a temporary password has already been emailed.",
    )

    def __str__(self):
        return self.get_full_name() or self.username


class StaffSession(models.Model):
    """A single staff login session, used for disclosed activity auditing.

    A     session is opened automatically on the first tracked request after a
    staff member signs in and is closed on logout. The staff member is shown a
    disclosure notice before signing in and must provide a check-in photo after
    acknowledging its storage. A summary of the in-app activity is emailed to
    the administrator when the session ends.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="staff_sessions",
    )
    session_key = models.CharField(max_length=64, db_index=True)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=400, blank=True)
    consent = models.BooleanField(
        default=False, help_text="Staff acknowledged the activity/ photo disclosure."
    )
    checked_in = models.BooleanField(
        default=False, help_text="Staff completed the check-in step before the dashboard."
    )
    checkin_photo = models.ImageField(
        upload_to="staff_checkin/", null=True, blank=True
    )

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.user} session @ {self.started_at:%Y-%m-%d %H:%M}"

    @property
    def is_open(self):
        return self.ended_at is None

    def duration_seconds(self):
        end = self.ended_at or timezone.now()
        return max(int((end - self.started_at).total_seconds()), 0)


class SupportTicket(models.Model):
    """IT support ticket submitted by a staff member."""

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]

    STATUS_CHOICES = [
        ("open", "Open"),
        ("in_progress", "In Progress"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="support_tickets",
    )
    subject = models.CharField(max_length=200)
    description = models.TextField()
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default="medium")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="open")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.subject} — {self.user}"


class StaffActivity(models.Model):
    """A single in-app action performed during a :class:`StaffSession`."""

    session = models.ForeignKey(
        StaffSession, on_delete=models.CASCADE, related_name="activities"
    )
    timestamp = models.DateTimeField(default=timezone.now)
    method = models.CharField(max_length=8)
    path = models.CharField(max_length=300)
    status_code = models.PositiveSmallIntegerField(default=0)
    note = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["timestamp"]

    def __str__(self):
        return f"{self.method} {self.path} ({self.status_code})"