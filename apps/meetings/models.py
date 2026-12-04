from django.conf import settings
from django.db import models


class Meeting(models.Model):
    MEETING_TYPES = [
        ("zoom", "Zoom"),
        ("google_meet", "Google Meet"),
        ("teams", "Microsoft Teams"),
        ("in_person", "In Person"),
        ("other", "Other"),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    scheduled_at = models.DateTimeField()
    meeting_type = models.CharField(max_length=20, choices=MEETING_TYPES, default="other")
    meeting_url = models.URLField(blank=True, help_text="Meeting link (Zoom, Google Meet, Teams, etc.)")
    location = models.CharField(max_length=200, blank=True, help_text="Physical location for in-person meetings")
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="organized_meetings",
    )
    attendees = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="meetings"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-scheduled_at"]
        permissions = [
            ("join_meeting", "Can join meeting"),
        ]

    def __str__(self):
        return self.title

    @property
    def join_url(self):
        """Return the meeting URL if available."""
        return self.meeting_url or ""

    @property
    def meeting_type_display(self):
        """Return the human-readable meeting type."""
        return dict(self.MEETING_TYPES).get(self.meeting_type, self.meeting_type)