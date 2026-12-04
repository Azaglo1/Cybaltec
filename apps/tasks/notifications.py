from django.contrib.auth import get_user_model
from django.db.models import Q

from apps.notifications.services import create_notification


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
    for approver in approvers:
        create_notification(
            user=approver,
            notification_type="info",
            title="Task awaiting approval",
            message=f"{task.title} is waiting for HR or CEO approval.",
            related_object=task,
            send_email=False,  # Approvers don't need email for pending tasks
        )
    return approvers.count()


def notify_task_assignee(task):
    if task.assigned_to_id:
        create_notification(
            user=task.assigned_to,
            notification_type="task_assigned",
            title="New task assigned",
            message=task.title,
            related_object=task,
        )


def notify_task_approved(task):
    if task.assigned_to_id:
        create_notification(
            user=task.assigned_to,
            notification_type="task_approved",
            title="Task approved",
            message=f"Your task '{task.title}' has been approved.",
            related_object=task,
        )


def notify_task_declined(task, decline_reason=""):
    if task.assigned_to_id:
        create_notification(
            user=task.assigned_to,
            notification_type="task_declined",
            title="Task declined",
            message=f"Your task '{task.title}' has been declined.",
            related_object=task,
        )


def notify_task_completed(task):
    """Notify when a task is marked as completed (status = done)."""
    if task.assigned_to_id:
        create_notification(
            user=task.assigned_to,
            notification_type="task_completed",
            title="Task completed",
            message=f"Your task '{task.title}' has been marked as completed.",
            related_object=task,
        )
    # Also notify the creator if different from assignee
    if task.created_by_id and task.created_by_id != task.assigned_to_id:
        create_notification(
            user=task.created_by,
            notification_type="task_completed",
            title="Task completed",
            message=f"Task '{task.title}' assigned to {task.assigned_to} has been completed.",
            related_object=task,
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
    for approver in approvers:
        create_notification(
            user=approver,
            notification_type="leave_submitted",
            title="Leave request awaiting approval",
            message=f"{leave.employee} requested {leave.get_leave_type_display()} leave "
                    f"from {leave.start_date} to {leave.end_date}.",
            related_object=leave,
        )
    return approvers.count()


def notify_leave_approved(leave):
    """Notify employee when their leave request is approved."""
    create_notification(
        user=leave.employee,
        notification_type="leave_approved",
        title="Leave request approved",
        message=f"Your {leave.get_leave_type_display()} leave from {leave.start_date} to {leave.end_date} has been approved.",
        related_object=leave,
    )


def notify_leave_declined(leave):
    """Notify employee when their leave request is declined."""
    create_notification(
        user=leave.employee,
        notification_type="leave_declined",
        title="Leave request declined",
        message=f"Your {leave.get_leave_type_display()} leave from {leave.start_date} to {leave.end_date} has been declined.",
        related_object=leave,
    )


def notify_meeting_invitation(meeting):
    """Notify attendees when invited to a meeting."""
    for attendee in meeting.attendees.all():
        create_notification(
            user=attendee,
            notification_type="meeting_invitation",
            title="Meeting invitation",
            message=f"You have been invited to '{meeting.title}' on {meeting.scheduled_at.strftime('%b %d, %Y at %H:%M')}.",
            related_object=meeting,
        )


def notify_meeting_reminder(meeting):
    """Send reminder for upcoming meeting (can be called by cron)."""
    for attendee in meeting.attendees.all():
        create_notification(
            user=attendee,
            notification_type="meeting_reminder",
            title="Meeting reminder",
            message=f"Reminder: '{meeting.title}' starts soon on {meeting.scheduled_at.strftime('%b %d, %Y at %H:%M')}.",
            related_object=meeting,
        )


def notify_daily_report_reminder(user):
    """Send daily report reminder to a user."""
    create_notification(
        user=user,
        notification_type="daily_report_reminder",
        title="Daily report reminder",
        message="Don't forget to submit your daily report before logging out.",
        related_object=None,
    )
