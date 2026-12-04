from django.conf import settings
from django.db import models


class EmployeeProfile(models.Model):
    """Extended staff record linked to a login account."""

    EMPLOYMENT_TYPES = [
        ("full_time", "Full Time"),
        ("part_time", "Part Time"),
        ("contract", "Contract"),
        ("intern", "Intern"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="employee"
    )
    employee_id = models.CharField(max_length=30, unique=True)
    profile_photo = models.ImageField(
        upload_to="employee_photos/", null=True, blank=True
    )
    department = models.ForeignKey(
        "departments.Department",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employees",
    )
    additional_departments = models.ManyToManyField(
        "departments.Department",
        blank=True,
        related_name="additional_employees",
    )
    job_title = models.CharField(max_length=100, blank=True)
    employment_type = models.CharField(
        max_length=20, choices=EMPLOYMENT_TYPES, default="full_time"
    )
    phone = models.CharField(max_length=30, blank=True)
    address = models.CharField(max_length=255, blank=True)
    hire_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["employee_id"]
        permissions = [
            ("view_own_profile", "Can view own profile"),
            ("view_department", "Can view department"),
        ]

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.employee_id})"

    @property
    def department_display(self):
        names = [self.department.name] if self.department_id else []
        names.extend(
            self.additional_departments.exclude(pk=self.department_id)
            .order_by("name")
            .values_list("name", flat=True)
        )
        return ", ".join(names) or "Unassigned"