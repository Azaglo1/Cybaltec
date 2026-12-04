from django.conf import settings
from django.db import models


class Attendance(models.Model):
    STATUS = [
        ("present", "Present"),
        ("absent", "Absent"),
        ("late", "Late (Present)"),
        ("half_day", "Half Day"),
        ("remote", "Remote"),
    ]
    WORK_LOCATION = [
        ("office", "Office"),
        ("remote", "Remote"),
    ]

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attendance"
    )
    date = models.DateField()
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="present")
    work_location = models.CharField(
        max_length=8, choices=WORK_LOCATION, blank=True, default=""
    )
    is_late = models.BooleanField(default=False)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-date"]
        unique_together = ("employee", "date")
        permissions = [
            ("view_own_attendance", "Can view own attendance"),
        ]

    def __str__(self):
        return f"{self.employee} — {self.date} ({self.status})"

    @property
    def status_display(self):
        return self.get_status_display()

    @property
    def work_location_display(self):
        return self.get_work_location_display() or "Not selected"

    @property
    def arrival_status(self):
        if self.check_in is None:
            return "Not checked in"
        return "Late" if self.is_late else "On time"