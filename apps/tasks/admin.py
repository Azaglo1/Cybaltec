from django.contrib import admin, messages

from .models import Task
from .permissions import can_approve_task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "assigned_to",
        "department",
        "approved",
        "approved_by",
        "status",
        "priority",
        "due_date",
    )
    list_filter = ("status", "priority", "department")
    search_fields = ("title",)
    readonly_fields = ("approved", "approved_by")

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if can_approve_task(request.user):
            return queryset
        return queryset.filter(approved=True)

    def save_model(self, request, obj, form, change):
        created = obj.pk is None
        approval_details_changed = bool(
            {
                "title",
                "description",
                "assigned_to",
                "department",
                "priority",
                "due_date",
            }
            & set(form.changed_data)
        )
        if change and obj.approved and approval_details_changed:
            obj.approved = False
            obj.approved_by = None
        super().save_model(request, obj, form, change)
        if created or approval_details_changed:
            from .notifications import notify_task_approvers

            if not notify_task_approvers(obj):
                messages.error(
                    request,
                    "The task is pending, but no active HR or CEO approver is available.",
                )