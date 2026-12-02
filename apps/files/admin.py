from django.contrib import admin
from .models import Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "department", "uploaded_by", "created_at")
    list_filter = ("department",)
    search_fields = ("title",)