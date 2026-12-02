from django.contrib.auth.models import AbstractUser
from django.db import models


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

    def __str__(self):
        return self.get_full_name() or self.username