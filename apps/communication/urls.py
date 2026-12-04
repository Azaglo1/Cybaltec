from django.urls import path
from . import views

app_name = "communication"

urlpatterns = [
    # Chat Dashboard
    path("", views.ChatDashboardView.as_view(), name="chat_dashboard"),
    path("room/<int:pk>/", views.ChatRoomView.as_view(), name="chat_room"),
    path("room/<int:pk>/assign/", views.chat_room_assign, name="chat_room_assign"),
    path("room/<int:pk>/transfer/", views.chat_room_transfer, name="chat_room_transfer"),
    path("room/<int:pk>/close/", views.chat_room_close, name="chat_room_close"),
    path("room/<int:pk>/send/", views.chat_send_message, name="chat_send_message"),
    path("room/<int:pk>/messages/", views.chat_room_messages, name="chat_room_messages"),

    # Agent controls
    path("toggle-availability/", views.chat_agent_toggle_availability, name="chat_toggle_availability"),
    path("stats/", views.chat_stats_api, name="chat_stats"),

    # Canned Responses
    path("canned/", views.ChatCannedResponseListView.as_view(), name="chat_canned_list"),
    path("canned/new/", views.ChatCannedResponseCreateView.as_view(), name="chat_canned_create"),

    # Offline Messages
    path("offline/", views.ChatOfflineMessageListView.as_view(), name="chat_offline_list"),

    # Public chat widget endpoint (for embedding on website)
    path("widget/", views.chat_widget, name="chat_widget"),
    path("start/", views.chat_start, name="chat_start"),

    # Customer-facing full-page chat
    path("page/", views.chat_page, name="chat_page"),
]