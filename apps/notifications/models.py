from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):
    TYPE_CHOICES = [
        ("info", "Information"),
        ("task_assigned", "Task Assigned"),
        ("task_approved", "Task Approved"),
        ("task_declined", "Task Declined"),
        ("leave_submitted", "Leave Request Submitted"),
        ("leave_approved", "Leave Approved"),
        ("leave_declined", "Leave Declined"),
        ("meeting_invitation", "Meeting Invitation"),
        ("meeting_reminder", "Meeting Reminder"),
        ("daily_report_reminder", "Daily Report Reminder"),
        ("announcement", "Announcement"),
        ("system", "System"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    type = models.CharField(max_length=30, choices=TYPE_CHOICES, default="info")
    title = models.CharField(max_length=200)
    message = models.TextField(blank=True)
    is_read = models.BooleanField(default=False)
    related_object_id = models.PositiveIntegerField(null=True, blank=True)
    related_content_type = models.ForeignKey(
        "contenttypes.ContentType", null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read"]),
            models.Index(fields=["user", "type"]),
        ]
        permissions = [
            ("mark_read", "Can mark notification as read"),
        ]

    def __str__(self):
        return f"{self.get_type_display()}: {self.title}"

    def mark_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=["is_read", "read_at"])


class NotificationPreference(models.Model):
    """User preferences for notification delivery."""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preferences"
    )
    email_enabled = models.BooleanField(default=True)
    email_on_task_assigned = models.BooleanField(default=True)
    email_on_task_approved = models.BooleanField(default=True)
    email_on_task_declined = models.BooleanField(default=True)
    email_on_leave_submitted = models.BooleanField(default=True)
    email_on_leave_approved = models.BooleanField(default=True)
    email_on_leave_declined = models.BooleanField(default=True)
    email_on_meeting_invitation = models.BooleanField(default=True)
    email_on_meeting_reminder = models.BooleanField(default=True)
    email_on_daily_report_reminder = models.BooleanField(default=True)
    email_on_announcement = models.BooleanField(default=True)
    in_app_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} preferences"