from django.conf import settings
from django.db import models


class Report(models.Model):
    title = models.CharField(max_length=200)
    summary = models.TextField(blank=True)
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    file = models.FileField(upload_to="reports/", null=True, blank=True)
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="reports",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class DailyReport(models.Model):
    """End-of-day report submitted by staff before logging out."""
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="daily_reports",
    )
    date = models.DateField()
    summary = models.TextField(help_text="What did you accomplish today?")
    blockers = models.TextField(blank=True, help_text="Any blockers or issues?")
    tomorrow_plan = models.TextField(blank=True, help_text="What's planned for tomorrow?")
    hours_worked = models.DecimalField(max_digits=4, decimal_places=1, default=8.0)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["user", "date"]
        ordering = ["-date"]

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.date}"