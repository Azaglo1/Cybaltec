from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
from django.utils import timezone
from django.contrib.contenttypes.models import ContentType

from .models import Notification, NotificationPreference


def create_notification(user, notification_type, title, message="", related_object=None, send_email=True):
    """Create a notification and optionally send email."""
    content_type = None
    object_id = None
    if related_object:
        content_type = ContentType.objects.get_for_model(related_object)
        object_id = related_object.pk

    notification = Notification.objects.create(
        user=user,
        type=notification_type,
        title=title,
        message=message,
        related_content_type=content_type,
        related_object_id=object_id,
    )

    if send_email:
        send_notification_email(notification)

    return notification


def send_notification_email(notification):
    """Send email for a notification based on its type."""
    user = notification.user
    
    # Check user preferences
    try:
        prefs = user.notification_preferences
        if not prefs.email_enabled:
            return
        # Check specific type preference
        type_field = f"email_on_{notification.type}"
        if hasattr(prefs, type_field) and not getattr(prefs, type_field):
            return
    except NotificationPreference.DoesNotExist:
        # Default to sending all emails
        pass

    # Determine template based on notification type
    template_map = {
        "task_assigned": "notifications/task_assigned",
        "task_approved": "notifications/task_approved",
        "task_declined": "notifications/task_declined",
        "task_completed": "notifications/task_completed",
        "leave_submitted": "notifications/leave_submitted",
        "leave_approved": "notifications/leave_approved",
        "leave_declined": "notifications/leave_declined",
        "meeting_invitation": "notifications/meeting_invitation",
        "meeting_reminder": "notifications/meeting_reminder",
        "daily_report_reminder": "notifications/daily_report_reminder",
    }
    
    template_base = template_map.get(notification.type)
    if not template_base:
        # Fallback to generic notification
        send_generic_notification_email(notification)
        return

    try:
        # Render both text and HTML versions
        text_content = render_to_string(f"{template_base}.txt", {"notification": notification, "user": user})
        html_content = render_to_string(f"{template_base}.html", {"notification": notification, "user": user})
        
        send_mail(
            subject=notification.title,
            message=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            html_message=html_content,
            fail_silently=False,
        )
    except Exception as e:
        # Log error but don't fail the notification creation
        import logging
        logging.getLogger(__name__).error(f"Failed to send notification email: {e}")


def send_generic_notification_email(notification):
    """Send a generic notification email."""
    user = notification.user
    try:
        send_mail(
            subject=notification.title,
            message=notification.message or "You have a new notification.",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Failed to send generic notification email: {e}")


def send_bulk_notification(users, notification_type, title, message="", related_object=None):
    """Send notification to multiple users."""
    for user in users:
        create_notification(user, notification_type, title, message, related_object)


def get_unread_count(user):
    """Get count of unread notifications for a user."""
    return Notification.objects.filter(user=user, is_read=False).count()


def mark_all_read(user):
    """Mark all notifications as read for a user."""
    Notification.objects.filter(user=user, is_read=False).update(
        is_read=True, read_at=timezone.now()
    )