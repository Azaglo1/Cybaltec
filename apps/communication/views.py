from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, View
from django.http import JsonResponse, HttpResponseForbidden
from django.utils import timezone
from django.db.models import Q, Count, Prefetch, Avg, DurationField, ExpressionWrapper
from django.contrib import messages
from django.urls import reverse_lazy, reverse
from django.views.decorators.http import require_POST
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt

from .models import ChatRoom, ChatMessage, ChatAgent, ChatCannedResponse, ChatOfflineMessage
from apps.departments.models import Department


def get_chat_agent(user):
    """Get ChatAgent for user or create if doesn't exist."""
    if not user.is_authenticated:
        return None
    agent, _ = ChatAgent.objects.get_or_create(user=user)
    return agent


@method_decorator(login_required, name="dispatch")
class ChatDashboardView(LoginRequiredMixin, View):
    """Main chat dashboard for agents."""

    def get(self, request):
        agent = get_chat_agent(request.user)
        if not agent:
            messages.error(request, "You are not configured as a chat agent.")
            return redirect("dashboard")

        # Get stats
        waiting_count = ChatRoom.objects.filter(status="waiting").count()
        my_active_count = agent.assigned_rooms.filter(status="active").count()
        my_waiting_count = agent.assigned_rooms.filter(status="waiting").count()
        closed_today = ChatRoom.objects.filter(
            agent=agent, status="closed", closed_at__date=timezone.localdate()
        ).count()

        # Get rooms
        waiting_rooms = ChatRoom.objects.filter(status="waiting").select_related(
            "department"
        ).order_by("priority", "created_at")[:20]

        my_active_rooms = agent.assigned_rooms.filter(status="active").select_related(
            "department"
        ).order_by("-last_message_at")

        my_waiting_rooms = agent.assigned_rooms.filter(status="waiting").select_related(
            "department"
        ).order_by("created_at")

        # Recent closed
        recent_closed = ChatRoom.objects.filter(
            agent=agent, status="closed"
        ).select_related("department").order_by("-closed_at")[:10]

        # Available agents
        available_agents = ChatAgent.objects.filter(is_available=True).select_related("user")

        # Canned responses
        canned_responses = ChatCannedResponse.objects.filter(is_active=True).order_by("category", "title")

        ctx = {
            "agent": agent,
            "waiting_count": waiting_count,
            "my_active_count": my_active_count,
            "my_waiting_count": my_waiting_count,
            "closed_today": closed_today,
            "waiting_rooms": waiting_rooms,
            "my_active_rooms": my_active_rooms,
            "my_waiting_rooms": my_waiting_rooms,
            "recent_closed": recent_closed,
            "available_agents": available_agents,
            "canned_responses": canned_responses,
            "departments": Department.objects.all(),
        }
        return render(request, "communication/chat_dashboard.html", ctx)


@method_decorator(login_required, name="dispatch")
class ChatRoomView(LoginRequiredMixin, DetailView):
    """View a specific chat room."""
    model = ChatRoom
    template_name = "communication/chat_room.html"
    context_object_name = "room"

    def get_queryset(self):
        agent = get_chat_agent(self.request.user)
        if not agent:
            return ChatRoom.objects.none()
        # Agents can view waiting rooms, their assigned rooms, and recently closed
        return ChatRoom.objects.filter(
            Q(status="waiting") | Q(agent=agent) | Q(status="closed", agent=agent)
        ).select_related("agent__user", "department").prefetch_related(
            Prefetch("messages", queryset=ChatMessage.objects.select_related("sender").order_by("created_at"))
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        agent = get_chat_agent(self.request.user)
        ctx["agent"] = agent
        ctx["canned_responses"] = ChatCannedResponse.objects.filter(is_active=True).order_by("category", "title")
        ctx["available_agents"] = ChatAgent.objects.filter(is_available=True).select_related("user").exclude(user=self.request.user)
        return ctx


@login_required
@require_POST
def chat_room_assign(request, pk):
    """Assign agent to a waiting room."""
    agent = get_chat_agent(request.user)
    if not agent:
        return JsonResponse({"success": False, "error": "Not a chat agent"})

    room = get_object_or_404(ChatRoom, pk=pk, status="waiting")

    if not agent.can_accept_chat:
        return JsonResponse({"success": False, "error": "Maximum concurrent chats reached"})

    room.assign_agent(agent)

    # Create system message
    ChatMessage.objects.create(
        room=room,
        sender=request.user,
        message_type="system",
        content=f"{request.user.get_full_name()} joined the chat.",
        is_from_client=False,
    )

    return JsonResponse({"success": True, "redirect": reverse("chat_room", kwargs={"pk": room.pk})})


@login_required
@require_POST
def chat_room_transfer(request, pk):
    """Transfer chat to another agent."""
    agent = get_chat_agent(request.user)
    if not agent:
        return JsonResponse({"success": False, "error": "Not a chat agent"})

    room = get_object_or_404(ChatRoom, pk=pk, agent=agent)
    new_agent_id = request.POST.get("agent_id")
    reason = request.POST.get("reason", "")

    if not new_agent_id:
        return JsonResponse({"success": False, "error": "Agent required"})

    try:
        new_agent = ChatAgent.objects.get(pk=new_agent_id)
    except ChatAgent.DoesNotExist:
        return JsonResponse({"success": False, "error": "Agent not found"})

    if not new_agent.can_accept_chat:
        return JsonResponse({"success": False, "error": "Target agent at capacity"})

    old_agent_name = agent.user.get_full_name()
    room.agent = new_agent
    room.status = "transferred"
    room.save(update_fields=["agent", "status", "last_message_at"])

    ChatMessage.objects.create(
        room=room,
        sender=request.user,
        message_type="transfer",
        content=f"Chat transferred from {old_agent_name} to {new_agent.user.get_full_name()}. Reason: {reason}",
        is_from_client=False,
    )

    return JsonResponse({"success": True})


@login_required
@require_POST
def chat_room_close(request, pk):
    """Close a chat room."""
    agent = get_chat_agent(request.user)
    if not agent:
        return JsonResponse({"success": False, "error": "Not a chat agent"})

    room = get_object_or_404(ChatRoom, pk=pk)
    if room.agent != agent and room.status != "waiting":
        return JsonResponse({"success": False, "error": "Not authorized"})

    rating = request.POST.get("rating")
    feedback = request.POST.get("feedback", "")

    room.status = "closed"
    room.closed_at = timezone.now()
    if rating:
        room.rating = int(rating)
    if feedback:
        room.feedback = feedback
    room.save(update_fields=["status", "closed_at", "rating", "feedback"])

    ChatMessage.objects.create(
        room=room,
        sender=request.user,
        message_type="system",
        content=f"Chat closed by {request.user.get_full_name()}.",
        is_from_client=False,
    )

    return JsonResponse({"success": True})


@login_required
@require_POST
def chat_send_message(request, pk):
    """Send a message in a chat room (fallback for non-WebSocket)."""
    agent = get_chat_agent(request.user)
    if not agent:
        return JsonResponse({"success": False, "error": "Not a chat agent"})

    room = get_object_or_404(ChatRoom, pk=pk, agent=agent)
    content = request.POST.get("content", "").strip()
    message_type = request.POST.get("message_type", "text")

    if not content:
        return JsonResponse({"success": False, "error": "Message required"})

    message = ChatMessage.objects.create(
        room=room,
        sender=request.user,
        message_type=message_type,
        content=content,
        is_from_client=False,
    )

    return JsonResponse({
        "success": True,
        "message": {
            "id": message.id,
            "sender_name": request.user.get_full_name(),
            "content": message.content,
            "message_type": message.message_type,
            "created_at": message.created_at.isoformat(),
        }
    })


@login_required
def chat_room_messages(request, pk):
    """Get messages for a chat room (AJAX polling fallback)."""
    agent = get_chat_agent(request.user)
    if not agent:
        return JsonResponse({"success": False, "error": "Not a chat agent"})

    room = get_object_or_404(ChatRoom, pk=pk)
    if room.agent != agent and room.status != "waiting":
        return JsonResponse({"success": False, "error": "Not authorized"})

    before_id = request.GET.get("before_id")
    messages_qs = room.messages.select_related("sender").order_by("-created_at")
    if before_id:
        messages_qs = messages_qs.filter(id__lt=before_id)
    messages_list = list(messages_qs[:50])
    messages_list.reverse()

    data = [{
        "id": m.id,
        "sender_id": m.sender_id,
        "sender_name": m.sender.get_full_name() if m.sender else m.client_name,
        "is_from_client": m.is_from_client,
        "message_type": m.message_type,
        "content": m.content,
        "file_url": m.file.url if m.file else None,
        "file_name": m.file_name,
        "file_size": m.file_size,
        "created_at": m.created_at.isoformat(),
        "is_read_by_agent": m.is_read_by_agent,
        "is_read_by_client": m.is_read_by_client,
    } for m in messages_list]

    return JsonResponse({"messages": data})


@method_decorator(login_required, name="dispatch")
class ChatCannedResponseListView(LoginRequiredMixin, ListView):
    model = ChatCannedResponse
    template_name = "communication/canned_response_list.html"
    context_object_name = "responses"

    def get_queryset(self):
        return ChatCannedResponse.objects.filter(is_active=True).order_by("category", "title")


@method_decorator(login_required, name="dispatch")
class ChatCannedResponseCreateView(LoginRequiredMixin, View):
    def get(self, request):
        return render(request, "communication/canned_response_form.html")

    def post(self, request):
        ChatCannedResponse.objects.create(
            title=request.POST.get("title"),
            shortcut=request.POST.get("shortcut"),
            content=request.POST.get("content"),
            category=request.POST.get("category", ""),
            created_by=request.user,
        )
        messages.success(request, "Canned response created.")
        return redirect("chat_canned_list")


@method_decorator(login_required, name="dispatch")
class ChatOfflineMessageListView(LoginRequiredMixin, ListView):
    model = ChatOfflineMessage
    template_name = "communication/offline_message_list.html"
    context_object_name = "messages"
    paginate_by = 20

    def get_queryset(self):
        return ChatOfflineMessage.objects.select_related("department").order_by("-created_at")


@login_required
def chat_agent_toggle_availability(request):
    """Toggle agent availability."""
    agent = get_chat_agent(request.user)
    if not agent:
        return JsonResponse({"success": False, "error": "Not a chat agent"})

    agent.is_available = not agent.is_available
    agent.last_activity = timezone.now()
    agent.save(update_fields=["is_available", "last_activity"])

    return JsonResponse({
        "success": True,
        "is_available": agent.is_available,
    })


@login_required
def chat_stats_api(request):
    """Get chat statistics for dashboard."""
    agent = get_chat_agent(request.user)
    if not agent:
        return JsonResponse({"success": False, "error": "Not a chat agent"})

    today = timezone.localdate()
    week_ago = today - timezone.timedelta(days=7)

    stats = {
        "waiting": ChatRoom.objects.filter(status="waiting").count(),
        "my_active": agent.assigned_rooms.filter(status="active").count(),
        "my_waiting": agent.assigned_rooms.filter(status="waiting").count(),
        "closed_today": ChatRoom.objects.filter(agent=agent, status="closed", closed_at__date=today).count(),
        "avg_response_time": ChatRoom.objects.filter(
            agent=agent, first_response_at__isnull=False, created_at__date__gte=week_ago
        ).aggregate(
            avg=Avg(ExpressionWrapper(
                models.F("first_response_at") - models.F("created_at"),
                output_field=DurationField()
            ))
        )["avg"],
        "avg_rating": ChatRoom.objects.filter(
            agent=agent, rating__isnull=False, closed_at__date__gte=week_ago
        ).aggregate(avg=Avg("rating"))["avg"],
    }

    return JsonResponse(stats)


# =====================================================================
# PUBLIC CHAT WIDGET ENDPOINTS
# =====================================================================

@csrf_exempt
def chat_widget(request):
    """Embeddable chat widget for website."""
    return render(request, "communication/chat_widget.html", {
        "departments": Department.objects.filter(chat_agents__is_available=True).distinct(),
    })


@csrf_exempt
def chat_start(request):
    """Start a new chat session from website."""
    if request.method != "POST":
        return JsonResponse({"success": False, "error": "POST required"})

    import json
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        data = request.POST

    # Create chat room
    room = ChatRoom.objects.create(
        client_name=data.get("name", "Visitor"),
        client_email=data.get("email", ""),
        client_phone=data.get("phone", ""),
        client_ip=get_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
        referrer=data.get("referrer", ""),
        page_url=data.get("page_url", ""),
        subject=data.get("subject", ""),
        initial_message=data.get("message", ""),
        department_id=data.get("department_id") or None,
        priority=data.get("priority", "normal"),
        status="waiting",
    )

    # Create initial message if provided
    if data.get("message"):
        ChatMessage.objects.create(
            room=room,
            client_name=data.get("name", "Visitor"),
            client_email=data.get("email", ""),
            content=data.get("message"),
            is_from_client=True,
        )

    return JsonResponse({
        "success": True,
        "room_id": room.id,
        "ws_url": f"/ws/chat/{room.id}/",
    })


def get_client_ip(request):
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def chat_page(request):
    """Redirect to home with chat widget auto-open."""
    from django.shortcuts import redirect
    return redirect("/?chat=1")