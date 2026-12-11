from django.db import models
from django.utils.text import slugify
from django.urls import reverse
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.models import Permission


class BlogPost(models.Model):
    """Public news / blog post for the Cybaltec website."""

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    excerpt = models.TextField(max_length=300, blank=True)
    content = models.TextField()
    featured_image = models.ImageField(
        upload_to="blog/", null=True, blank=True
    )
    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]
        get_latest_by = "published_at"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        if self.is_published and not self.published_at:
            from django.utils import timezone

            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("core:blog_detail", kwargs={"slug": self.slug})

    def __str__(self):
        return self.title


class Testimonial(models.Model):
    """Client testimonial for the public website."""

    name = models.CharField(max_length=100)
    role = models.CharField(max_length=100, blank=True)
    company = models.CharField(max_length=100, blank=True)
    avatar_initials = models.CharField(max_length=4, blank=True)
    quote = models.TextField()
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} — {self.company or 'Client'}"


class Inquiry(models.Model):
    """Per-product enquiry submitted from the public website."""

    product_slug = models.SlugField(max_length=200, db_index=True)
    name = models.CharField(max_length=120)
    email = models.EmailField()
    company = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    message = models.TextField()
    is_replied = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Product Inquiry"
        verbose_name_plural = "Product Inquiries"

    def __str__(self):
        return f"{self.product_slug}: {self.name} <{self.email}>"


class FAQ(models.Model):
    """Frequently asked question for the public website."""

    question = models.CharField(max_length=300)
    answer = models.TextField()
    category = models.CharField(max_length=80, blank=True)
    is_published = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "created_at"]
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"

    def __str__(self):
        return self.question


class RolePermission(models.Model):
    """Granular permission assignment to roles."""
    role = models.ForeignKey('accounts.Role', on_delete=models.CASCADE, related_name="core_permissions")
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)
    granted_at = models.DateTimeField(auto_now_add=True)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="granted_core_permissions"
    )

    class Meta:
        unique_together = ["role", "permission"]
        ordering = ["content_type__app_label", "content_type__model", "permission__codename"]

    def __str__(self):
        return f"{self.role.name} - {self.permission.codename}"


class Trophy(models.Model):
    """Award/achievement for the Trophy Room page."""

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=100, blank=True)
    year = models.PositiveIntegerField()
    image = models.ImageField(upload_to="trophies/", null=True, blank=True)
    is_published = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-year", "order", "-created_at"]

    def __str__(self):
        return f"{self.name} ({self.year})"


class CareerApplication(models.Model):
    name = models.CharField(max_length=150)
    previous_occupation = models.CharField(max_length=150)
    about = models.TextField(max_length=2000)
    why_applying = models.TextField(max_length=2000)
    cv = models.FileField(upload_to="careers/cv/")
    id_document = models.FileField(upload_to="careers/id/")
    interview_datetime = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.interview_datetime:
            from django.utils import timezone
            import datetime
            self.interview_datetime = timezone.now() + datetime.timedelta(days=7)
        super().save(*args, **kwargs)
