from django.contrib import admin
from .models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "date",
        "check_in",
        "check_out",
        "status",
        "work_location",
        "is_late",
    )
    list_filter = ("status", "date")
    search_fields = ("employee__username",)