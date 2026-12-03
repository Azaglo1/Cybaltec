from django.contrib.auth import get_user_model
from django.db.models import Q

from apps.notifications.models import Notification


def notify_task_approvers(task):
    User = get_user_model()
    approvers = (
        User.objects.filter(is_active=True)
        .filter(
            Q(is_superuser=True)
            | Q(role__name__iexact="CEO")
            | (
                Q(employee__is_active=True)
                & (
                    Q(employee__department__name__iexact="Human Resource")
                    | Q(
                        employee__additional_departments__name__iexact="Human Resource"
                    )
                )
            )
        )
        .distinct()
    )
    return Notification.objects.bulk_create(
        [
            Notification(
                user=approver,
                title="Task awaiting approval",
                message=f"{task.title} is waiting for HR or CEO approval.",
            )
            for approver in approvers
        ]
    )


def notify_task_assignee(task):
    if task.assigned_to_id:
        Notification.objects.create(
            user=task.assigned_to,
            title="New task assigned",
            message=task.title,
        )


def _approvers():
    User = get_user_model()
    return (
        User.objects.filter(is_active=True)
        .filter(
            Q(is_superuser=True)
            | Q(role__name__iexact="CEO")
            | (
                Q(employee__is_active=True)
                & (
                    Q(employee__department__name__iexact="Human Resource")
                    | Q(
                        employee__additional_departments__name__iexact="Human Resource"
                    )
                )
            )
        )
        .distinct()
    )


def notify_leave_approvers(leave):
    approvers = _approvers()
    return Notification.objects.bulk_create(
        [
            Notification(
                user=approver,
                title="Leave request awaiting approval",
                message=f"{leave.employee} requested {leave.get_leave_type_display()} leave "
                f"from {leave.start_date} to {leave.end_date}.",
            )
            for approver in approvers
        ]
    )
