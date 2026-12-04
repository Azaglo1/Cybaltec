from django.urls import path, include
from apps.accounts.views import staff_dashboard
from . import views

app_name = "management"

urlpatterns = [
    path("", staff_dashboard, name="home"),
    # Tasks
    path("tasks/", views.TaskList.as_view(), name="task_list"),
    path("tasks/new/", views.TaskCreate.as_view(), name="task_create"),
    path("tasks/<int:pk>/edit/", views.TaskUpdate.as_view(), name="task_update"),
    path("tasks/<int:pk>/delete/", views.TaskDelete.as_view(), name="task_delete"),
    path("tasks/<int:pk>/", views.TaskDetail.as_view(), name="task_detail"),
    path("tasks/<int:pk>/approve/", views.TaskApprove.as_view(), name="task_approve"),
    path("tasks/<int:pk>/decline/", views.TaskDecline.as_view(), name="task_decline"),
    path("tasks/api/user-department/", views.user_department_api, name="user_department_api"),
    path("tasks/export.csv/", views.TaskExport.as_view(), name="task_export"),
    # Attendance
    path("attendance/", views.AttendanceList.as_view(), name="attendance_list"),
    path("attendance/new/", views.AttendanceCreate.as_view(), name="attendance_create"),
    path("attendance/<int:pk>/edit/", views.AttendanceUpdate.as_view(), name="attendance_update"),
    path("attendance/<int:pk>/delete/", views.AttendanceDelete.as_view(), name="attendance_delete"),
    # Leave
    path("leave/", views.LeaveList.as_view(), name="leave_list"),
    path("leave/new/", views.LeaveCreate.as_view(), name="leave_create"),
    path("leave/<int:pk>/edit/", views.LeaveUpdate.as_view(), name="leave_update"),
    path("leave/<int:pk>/delete/", views.LeaveDelete.as_view(), name="leave_delete"),
    # Announcements
    path("announcements/", views.AnnouncementList.as_view(), name="announcement_list"),
    path("announcements/new/", views.AnnouncementCreate.as_view(), name="announcement_create"),
    path("announcements/<int:pk>/edit/", views.AnnouncementUpdate.as_view(), name="announcement_update"),
    path("announcements/<int:pk>/delete/", views.AnnouncementDelete.as_view(), name="announcement_delete"),
    # Documents
    path("documents/", views.DocumentList.as_view(), name="document_list"),
    path("documents/new/", views.DocumentCreate.as_view(), name="document_create"),
    path("documents/<int:pk>/edit/", views.DocumentUpdate.as_view(), name="document_update"),
    path("documents/<int:pk>/delete/", views.DocumentDelete.as_view(), name="document_delete"),
    # Messages
    path("messages/", views.MessageList.as_view(), name="message_list"),
    path("messages/new/", views.MessageCreate.as_view(), name="message_create"),
    path("messages/<int:pk>/", views.MessageDetail.as_view(), name="message_detail"),
    path("messages/<int:pk>/delete/", views.MessageDelete.as_view(), name="message_delete"),
    # Meetings
    path("meetings/", views.MeetingList.as_view(), name="meeting_list"),
    path("meetings/new/", views.MeetingCreate.as_view(), name="meeting_create"),
    path("meetings/<int:pk>/join/", views.MeetingJoin.as_view(), name="meeting_join"),
    path("meetings/<int:pk>/edit/", views.MeetingUpdate.as_view(), name="meeting_update"),
    path("meetings/<int:pk>/delete/", views.MeetingDelete.as_view(), name="meeting_delete"),
    # Employees
    path("employees/", views.EmployeeList.as_view(), name="employee_list"),
    path("employees/new/", views.EmployeeCreate.as_view(), name="employee_create"),
    path("employees/<int:pk>/edit/", views.EmployeeUpdate.as_view(), name="employee_update"),
    path("employees/<int:pk>/delete/", views.EmployeeDelete.as_view(), name="employee_delete"),
    # Departments
    path("departments/", views.DepartmentList.as_view(), name="department_list"),
    path("departments/new/", views.DepartmentCreate.as_view(), name="department_create"),
    path("departments/<int:pk>/edit/", views.DepartmentUpdate.as_view(), name="department_update"),
    path("departments/<int:pk>/delete/", views.DepartmentDelete.as_view(), name="department_delete"),
    # Notifications
    path("notifications/", views.NotificationList.as_view(), name="notification_list"),
    path("notifications/read/", views.NotificationRead.as_view(), name="notification_read"),
    # Reports
    path("reports/", views.ReportList.as_view(), name="report_list"),
    path("reports/new/", views.ReportCreate.as_view(), name="report_create"),
    path("reports/<int:pk>/edit/", views.ReportUpdate.as_view(), name="report_update"),
    path("reports/<int:pk>/delete/", views.ReportDelete.as_view(), name="report_delete"),
    # Notepad
    path("notes/", views.NoteList.as_view(), name="note_list"),
    path("notes/new/", views.NoteCreate.as_view(), name="note_create"),
    path("notes/<int:pk>/edit/", views.NoteUpdate.as_view(), name="note_update"),
    path("notes/<int:pk>/delete/", views.NoteDelete.as_view(), name="note_delete"),
    # Communication (Live Chat)
    path("chat/", include(("apps.communication.urls", "communication"), namespace="communication")),
]