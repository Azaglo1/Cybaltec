from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Message(models.Model):
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages"
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="received_messages"
    )
    subject = models.CharField(max_length=200)
    body = models.TextField()
    is_read = models.BooleanField(default=False)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sent_at"]

    def __str__(self):
        return f"{self.subject} → {self.recipient}"

    def get_absolute_url(self):
        return reverse("management:message_detail", kwargs={"pk": self.pk})


# =====================================================================
# LIVE CHAT SYSTEM
# =====================================================================

class ChatAgent(models.Model):
    """Staff member who can handle live chat sessions."""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_agent"
    )
    is_available = models.BooleanField(default=True)
    max_concurrent_chats = models.PositiveIntegerField(default=3)
    departments = models.ManyToManyField(
        "departments.Department", blank=True, related_name="chat_agents",
        help_text="Departments this agent can handle"
    )
    auto_accept = models.BooleanField(default=False)
    last_activity = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["user__first_name", "user__last_name"]

    def __str__(self):
        return f"{self.user.get_full_name()} ({'Available' if self.is_available else 'Busy'})"

    @property
    def active_chats_count(self):
        return self.assigned_rooms.filter(status__in=["waiting", "active"]).count()

    @property
    def can_accept_chat(self):
        return self.is_available and self.active_chats_count < self.max_concurrent_chats


class ChatRoom(models.Model):
    """A live chat session between a client and an agent."""
    STATUS_CHOICES = [
        ("waiting", "Waiting for Agent"),
        ("active", "Active"),
        ("closed", "Closed"),
        ("transferred", "Transferred"),
    ]

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("normal", "Normal"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]

    # Client info (for anonymous visitors)
    client_name = models.CharField(max_length=100, blank=True)
    client_email = models.EmailField(blank=True)
    client_phone = models.CharField(max_length=30, blank=True)
    client_ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    referrer = models.URLField(blank=True)
    page_url = models.URLField(blank=True, help_text="Page where chat was initiated")

    # Session info
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default="waiting")
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="normal")
    subject = models.CharField(max_length=200, blank=True)
    initial_message = models.TextField(blank=True)

    # Assignment
    agent = models.ForeignKey(
        ChatAgent, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="assigned_rooms"
    )
    department = models.ForeignKey(
        "departments.Department", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="chat_rooms"
    )

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    assigned_at = models.DateTimeField(null=True, blank=True)
    first_response_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    last_message_at = models.DateTimeField(auto_now_add=True)

    # Rating
    rating = models.PositiveSmallIntegerField(null=True, blank=True, help_text="1-5 stars")
    feedback = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["agent", "status"]),
        ]

    def __str__(self):
        return f"Chat #{self.pk} - {self.client_name or 'Anonymous'} ({self.get_status_display()})"

    @property
    def wait_time(self):
        if self.assigned_at:
            return self.assigned_at - self.created_at
        return timezone.now() - self.created_at

    @property
    def duration(self):
        end = self.closed_at or timezone.now()
        return end - self.created_at

    def assign_agent(self, agent):
        self.agent = agent
        self.status = "active"
        self.assigned_at = timezone.now()
        self.save(update_fields=["agent", "status", "assigned_at", "last_message_at"])


class ChatMessage(models.Model):
    """Individual message in a chat room."""
    MESSAGE_TYPES = [
        ("text", "Text"),
        ("image", "Image"),
        ("file", "File"),
        ("system", "System"),
        ("transfer", "Transfer"),
    ]

    room = models.ForeignKey(
        ChatRoom, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="chat_messages"
    )
    # For client messages (no user account)
    client_name = models.CharField(max_length=100, blank=True)
    client_email = models.EmailField(blank=True)

    message_type = models.CharField(max_length=10, choices=MESSAGE_TYPES, default="text")
    content = models.TextField()
    file = models.FileField(upload_to="chat/files/", null=True, blank=True)
    file_name = models.CharField(max_length=255, blank=True)
    file_size = models.PositiveIntegerField(null=True, blank=True)

    is_from_client = models.BooleanField(default=True)
    is_read_by_agent = models.BooleanField(default=False)
    is_read_by_client = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["room", "created_at"]),
        ]

    def __str__(self):
        sender_name = self.sender.get_full_name() if self.sender else (self.client_name or "Client")
        return f"{sender_name}: {self.content[:50]}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            self.room.last_message_at = self.created_at
            self.room.save(update_fields=["last_message_at"])


class ChatCannedResponse(models.Model):
    """Pre-written responses for agents."""
    title = models.CharField(max_length=100)
    shortcut = models.CharField(max_length=20, unique=True, help_text="Type /shortcut to insert")
    content = models.TextField()
    category = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="created_canned_responses"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "title"]

    def __str__(self):
        return f"/{self.shortcut} - {self.title}"


class ChatOfflineMessage(models.Model):
    """Messages left when no agents are available."""
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    department = models.ForeignKey(
        "departments.Department", null=True, blank=True, on_delete=models.SET_NULL
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Offline: {self.name} - {self.subject}"