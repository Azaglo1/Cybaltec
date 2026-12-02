from django.contrib import admin
from .models import EmployeeProfile


@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    list_display = ("employee_id", "user", "department", "job_title", "is_active")
    list_filter = ("department", "employment_type", "is_active")
    search_fields = ("employee_id", "user__username", "user__first_name", "user__last_name")