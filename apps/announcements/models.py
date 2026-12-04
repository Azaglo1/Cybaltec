from django.conf import settings
from django.db import models


def announcement_attachment_path(instance, filename):
    return f"announcements/{instance.pk or 'temp'}/{filename}"


def announcement_video_path(instance, filename):
    return f"announcements/{instance.pk or 'temp'}/videos/{filename}"


class Announcement(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="announcements",
    )
    # Attachments: documents, flyers, images
    attachment = models.FileField(
        upload_to=announcement_attachment_path,
        blank=True,
        null=True,
        help_text="PDF, DOC, images, or other documents (max 50MB)",
    )
    # Video upload
    video = models.FileField(
        upload_to=announcement_video_path,
        blank=True,
        null=True,
        help_text="Video file (MP4, WebM, max 100MB)",
    )
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def attachment_type(self):
        """Return the type of attachment for display purposes."""
        if not self.attachment:
            return None
        name = self.attachment.name.lower()
        if name.endswith(('.pdf',)):
            return 'pdf'
        elif name.endswith(('.doc', '.docx')):
            return 'doc'
        elif name.endswith(('.xls', '.xlsx')):
            return 'spreadsheet'
        elif name.endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
            return 'image'
        return 'file'

    @property
    def attachment_type_display(self):
        """Display-friendly attachment type with icon."""
        if not self.attachment:
            return '—'
        type_map = {
            'pdf': '📄 PDF',
            'doc': '📝 Word',
            'spreadsheet': '📊 Spreadsheet',
            'image': '🖼️ Image',
            'file': '📎 File',
        }
        return type_map.get(self.attachment_type, '📎 File')

    @property
    def has_video_display(self):
        """Display-friendly video indicator."""
        return '🎬 Video' if self.video else '—'

    @property
    def is_video(self):
        return bool(self.video)