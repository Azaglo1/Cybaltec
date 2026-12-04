from django.conf import settings
from django.db import models


class LeaveRequest(models.Model):
    TYPES = [
        ("annual", "Annual"),
        ("sick", "Sick"),
        ("casual", "Casual"),
        ("maternity", "Maternity"),
        ("paternity", "Paternity"),
        ("unpaid", "Unpaid"),
    ]
    STATUS = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="leave_requests"
    )
    leave_type = models.CharField(max_length=12, choices=TYPES, default="annual")
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="pending")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="reviewed_leaves",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        permissions = [
            ("approve_leaverequest", "Can approve leave request"),
            ("view_own_leaverequest", "Can view own leave request"),
        ]

    def __str__(self):
        return f"{self.employee} — {self.leave_type} ({self.status})"