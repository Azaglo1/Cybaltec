from django.contrib import admin
from .models import Meeting


@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):
    list_display = ("title", "scheduled_at", "location", "organizer")
    list_filter = ("scheduled_at",)
    search_fields = ("title",)