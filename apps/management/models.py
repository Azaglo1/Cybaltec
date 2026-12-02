from django.conf import settings
from django.db import models


class Note(models.Model):
    """A quick personal notepad entry for staff to capture ideas."""

    title = models.CharField(max_length=200, blank=True)
    body = models.TextField(blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notes"
    )
    pinned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-pinned", "-updated_at"]

    def __str__(self):
        return self.title or (self.body[:40] if self.body else "Note")