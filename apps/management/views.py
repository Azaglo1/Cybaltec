from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView
from django.views import View
from django.urls import reverse_lazy
from django.contrib import messages
from django.shortcuts import redirect
from django.http import HttpResponse, HttpResponseForbidden
import csv


# ---------------------------------------------------------------------------
# Access control
# ---------------------------------------------------------------------------
class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Any authenticated staff member (or privileged user)."""

    def test_func(self):
        u = self.request.user
        return u.is_authenticated and (
            u.is_superuser
            or getattr(u, "is_staff_member", False)
            or (getattr(u, "role", None) and u.role.is_privileged)
        )

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            from django.conf import settings

            return redirect(f"{settings.LOGIN_URL}?next={self.request.path}")
        return HttpResponseForbidden("You need staff access to view that page.")


class PrivilegedRequiredMixin(StaffRequiredMixin):
    """Only admins / managers (privileged role) may change data."""

    def test_func(self):
        u = self.request.user
        base = super().test_func()
        return base and (u.is_superuser or (getattr(u, "role", None) and u.role.is_privileged))


# ---------------------------------------------------------------------------
# Generic CRUD
# ---------------------------------------------------------------------------
class EntityListView(StaffRequiredMixin, ListView):
    template_name = "management/list.html"
    paginate_by = 20
    list_fields = []
    field_labels = {}
    link_fields = []
    entity = "Items"
    slug = ""
    create_url_name = ""
    staff_can_create = False

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        columns = [
            {
                "key": f,
                "label": self.field_labels.get(f, f.replace("_", " ").title()),
                "link": f in self.link_fields,
            }
            for f in self.list_fields
        ]
        ctx["columns"] = columns
        ctx["list_fields"] = self.list_fields
        ctx["entity"] = self.entity
        ctx["can_edit"] = self.request.user.is_superuser or (
            getattr(self.request.user, "role", None) and self.request.user.role.is_privileged
        )
        ctx["can_create"] = ctx["can_edit"] or self.staff_can_create
        if self.create_url_name:
            ctx["create_url"] = self.create_url_name
        if self.slug:
            ctx.setdefault("create_url", f"management:{self.slug}_create")
            ctx["update_url"] = f"management:{self.slug}_update"
            ctx["delete_url"] = f"management:{self.slug}_delete"
        return ctx


class PrivilegedEntityListView(EntityListView):
    def test_func(self):
        user = self.request.user
        return super().test_func() and bool(
            user.is_superuser
            or (
                getattr(user, "role", None)
                and user.role.is_privileged
            )
        )


class EntityCreateView(PrivilegedRequiredMixin, CreateView):
    template_name = "management/form.html"
    fields = "__all__"
    entity = "Item"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["entity"] = self.entity
        ctx["title"] = f"New {self.entity}"
        ctx["cancel_url"] = str(self.success_url)
        return ctx


class StaffCreateView(StaffRequiredMixin, CreateView):
    """Like EntityCreateView but any staff member may create (e.g. upload)."""

    template_name = "management/form.html"
    fields = "__all__"
    entity = "Item"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["entity"] = self.entity
        ctx["title"] = f"New {self.entity}"
        ctx["cancel_url"] = str(self.success_url)
        return ctx


class StaffUpdateView(StaffRequiredMixin, UpdateView):
    """Like EntityUpdateView but any staff member may update (scoped per view)."""

    template_name = "management/form.html"
    fields = "__all__"
    entity = "Item"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["entity"] = self.entity
        ctx["title"] = f"Edit {self.entity}"
        ctx["cancel_url"] = str(self.success_url)
        return ctx


class EntityUpdateView(PrivilegedRequiredMixin, UpdateView):
    template_name = "management/form.html"
    fields = "__all__"
    entity = "Item"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["entity"] = self.entity
        ctx["title"] = f"Edit {self.entity}"
        ctx["cancel_url"] = str(self.success_url)
        return ctx


class EntityDeleteView(PrivilegedRequiredMixin, DeleteView):
    template_name = "management/confirm_delete.html"
    entity = "Item"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["entity"] = self.entity
        ctx["cancel_url"] = str(self.success_url)
        return ctx


class StaffDeleteView(StaffRequiredMixin, DeleteView):
    """Like EntityDeleteView but any staff member may delete (scoped per view)."""

    template_name = "management/confirm_delete.html"
    entity = "Item"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["entity"] = self.entity
        ctx["cancel_url"] = str(self.success_url)
        return ctx


# ---------------------------------------------------------------------------
# Concrete entities
# ---------------------------------------------------------------------------
from apps.tasks.models import Task
from apps.attendance.models import Attendance
from apps.leave.models import LeaveRequest
from apps.announcements.models import Announcement
from apps.files.models import Document
from apps.communication.models import Message
from apps.meetings.models import Meeting
from apps.employees.models import EmployeeProfile
from apps.departments.models import Department
from apps.notifications.models import Notification
from apps.reports.models import Report
from apps.management.models import Note
from apps.tasks.notifications import (
    notify_task_approvers,
    notify_task_assignee,
    notify_leave_approvers,
)
from apps.tasks.permissions import (
    can_approve_task,
    can_view_all_tasks,
)


# Tasks
class TaskList(EntityListView):
    model = Task
    template_name = "management/task_list.html"
    list_fields = ["title", "assigned_to", "department", "status", "priority", "due_date"]
    entity = "Tasks"
    slug = "task"

    def get_queryset(self):
        queryset = super().get_queryset()
        if can_approve_task(self.request.user):
            return queryset
        if can_view_all_tasks(self.request.user):
            return queryset.filter(approved=True)
        return queryset.filter(assigned_to=self.request.user, approved=True)


class TaskCreate(EntityCreateView):
    model = Task
    fields = ["title", "description", "assigned_to", "department", "status", "priority", "due_date"]
    entity = "Task"
    success_url = reverse_lazy("management:task_list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        if not notify_task_approvers(self.object):
            messages.error(
                self.request,
                "The task is pending, but no active HR or CEO approver is available.",
            )
        return response


class TaskUpdate(StaffUpdateView):
    model = Task
    fields = ["title", "description", "assigned_to", "department", "status", "priority", "due_date"]
    entity = "Task"
    success_url = reverse_lazy("management:task_list")

    def form_valid(self, form):
        old_task = Task.objects.get(pk=form.instance.pk)
        approval_details_changed = any(
            getattr(old_task, field) != getattr(form.instance, field)
            for field in (
                "title",
                "description",
                "assigned_to_id",
                "department_id",
                "priority",
                "due_date",
            )
        )
        if old_task.approved and approval_details_changed:
            form.instance.approved = False
            form.instance.approved_by = None

        response = super().form_valid(form)
        if approval_details_changed:
            if not notify_task_approvers(self.object):
                messages.error(
                    self.request,
                    "The task is pending, but no active HR or CEO approver is available.",
                )
        return response

    def get_queryset(self):
        qs = super().get_queryset()
        u = self.request.user
        if can_approve_task(u):
            return qs
        if can_view_all_tasks(u):
            return qs.filter(approved=True)
        return qs.filter(assigned_to=u, approved=True)


class TaskDelete(EntityDeleteView):
    model = Task
    entity = "Task"
    success_url = reverse_lazy("management:task_list")


class TaskDetail(StaffRequiredMixin, DetailView):
    """Full task detail view — read before approving."""
    model = Task
    template_name = "management/task_detail.html"
    context_object_name = "task"

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if can_approve_task(user):
            return queryset
        if can_view_all_tasks(user):
            return queryset.filter(approved=True)
        return queryset.filter(assigned_to=user, approved=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_approve_task"] = can_approve_task(self.request.user)
        context["comments"] = self.object.comments.select_related("author").all()
        return context

    def post(self, request, *args, **kwargs):
        from apps.tasks.models import TaskComment

        self.object = self.get_object()
        body = request.POST.get("body", "").strip()
        if body:
            TaskComment.objects.create(
                task=self.object,
                author=request.user,
                body=body,
            )
            from django.contrib import messages

            messages.success(request, "Comment added.")
        return redirect("management:task_detail", pk=self.object.pk)


class TaskApproverRequiredMixin(StaffRequiredMixin):
    def test_func(self):
        return super().test_func() and can_approve_task(self.request.user)


class TaskApprove(TaskApproverRequiredMixin, View):
    """Allow an HR approver or the CEO to release a task to its assignee."""

    def post(self, request, pk):
        from django.shortcuts import get_object_or_404

        task = get_object_or_404(Task, pk=pk)
        if not task.approved:
            task.approved = True
            task.approved_by = request.user
            task.save(update_fields=["approved", "approved_by"])
            notify_task_assignee(task)
            messages.success(request, f"Task “{task.title}” approved.")
        else:
            messages.info(request, f"Task “{task.title}” is already approved.")
        return redirect("management:task_list")


# Attendance
class AttendanceList(PrivilegedEntityListView):
    model = Attendance
    list_fields = [
        "employee",
        "date",
        "check_in",
        "check_out",
        "status_display",
        "work_location_display",
        "arrival_status",
    ]
    field_labels = {
        "status_display": "Status",
        "work_location_display": "Work location",
        "arrival_status": "Arrival",
    }
    entity = "Attendance"
    slug = "attendance"

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if user.is_superuser or (
            getattr(user, "role", None) and user.role.is_privileged
        ):
            return queryset
        return queryset.filter(employee=user)


class AttendanceCreate(EntityCreateView):
    model = Attendance
    fields = [
        "employee",
        "date",
        "check_in",
        "check_out",
        "status",
        "work_location",
        "is_late",
        "note",
    ]
    entity = "Attendance record"
    success_url = reverse_lazy("management:attendance_list")


class AttendanceUpdate(EntityUpdateView):
    model = Attendance
    fields = [
        "employee",
        "date",
        "check_in",
        "check_out",
        "status",
        "work_location",
        "is_late",
        "note",
    ]
    entity = "Attendance record"
    success_url = reverse_lazy("management:attendance_list")


class AttendanceDelete(EntityDeleteView):
    model = Attendance
    entity = "Attendance record"
    success_url = reverse_lazy("management:attendance_list")


# Leave
class LeaveList(EntityListView):
    model = LeaveRequest
    list_fields = ["employee", "leave_type", "start_date", "end_date", "status"]
    entity = "Leave requests"
    slug = "leave"
    staff_can_create = True


class LeaveCreate(StaffCreateView):
    model = LeaveRequest
    fields = ["leave_type", "start_date", "end_date", "reason"]
    entity = "Leave request"
    success_url = reverse_lazy("management:leave_list")

    def form_valid(self, form):
        form.instance.employee = self.request.user
        response = super().form_valid(form)
        notify_leave_approvers(self.object)
        return response


class LeaveUpdate(EntityUpdateView):
    model = LeaveRequest
    fields = ["leave_type", "start_date", "end_date", "reason", "status"]
    entity = "Leave request"
    success_url = reverse_lazy("management:leave_list")


class LeaveDelete(EntityDeleteView):
    model = LeaveRequest
    entity = "Leave request"
    success_url = reverse_lazy("management:leave_list")


# Announcements
class AnnouncementList(EntityListView):
    model = Announcement
    list_fields = ["title", "author", "is_published", "created_at"]
    entity = "Announcements"
    slug = "announcement"


class AnnouncementCreate(EntityCreateView):
    model = Announcement
    fields = ["title", "body", "is_published"]
    entity = "Announcement"
    success_url = reverse_lazy("management:announcement_list")

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


class AnnouncementUpdate(EntityUpdateView):
    model = Announcement
    fields = ["title", "body", "is_published"]
    entity = "Announcement"
    success_url = reverse_lazy("management:announcement_list")


class AnnouncementDelete(EntityDeleteView):
    model = Announcement
    entity = "Announcement"
    success_url = reverse_lazy("management:announcement_list")


# Documents
class DocumentList(EntityListView):
    model = Document
    list_fields = ["title", "department", "uploaded_by", "created_at", "file_url"]
    field_labels = {"file_url": "File"}
    link_fields = ["file_url"]
    entity = "Documents"
    slug = "document"
    staff_can_create = True


class DocumentCreate(StaffCreateView):
    model = Document
    fields = ["title", "file", "department"]
    entity = "Document"
    success_url = reverse_lazy("management:document_list")

    def form_valid(self, form):
        form.instance.uploaded_by = self.request.user
        return super().form_valid(form)


class DocumentUpdate(EntityUpdateView):
    model = Document
    fields = ["title", "file", "department"]
    entity = "Document"
    success_url = reverse_lazy("management:document_list")


class DocumentDelete(EntityDeleteView):
    model = Document
    entity = "Document"
    success_url = reverse_lazy("management:document_list")


# Messages
class MessageList(EntityListView):
    model = Message
    list_fields = ["subject", "sender", "recipient", "is_read", "sent_at"]
    field_labels = {"is_read": "Read"}
    link_fields = ["subject"]
    entity = "Messages"
    slug = "message"
    create_url_name = "management:message_create"
    staff_can_create = True

    def get_queryset(self):
        u = self.request.user
        return Message.objects.filter(recipient=u) | Message.objects.filter(sender=u)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Messages are not editable through the list view, but can be deleted
        ctx.pop("update_url", None)
        return ctx


class MessageDetail(StaffRequiredMixin, DetailView):
    """View a single message's full body."""

    model = Message
    template_name = "management/message_detail.html"
    context_object_name = "message"

    def get_queryset(self):
        u = self.request.user
        return Message.objects.filter(recipient=u) | Message.objects.filter(sender=u)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        message = self.object
        if message.recipient == self.request.user and not message.is_read:
            message.is_read = True
            message.save(update_fields=["is_read"])
        return ctx


class MessageCreate(StaffCreateView):
    model = Message
    fields = ["recipient", "subject", "body"]
    entity = "Message"
    success_url = reverse_lazy("management:message_list")

    def form_valid(self, form):
        form.instance.sender = self.request.user
        resp = super().form_valid(form)
        Notification.objects.create(
            user=form.instance.recipient,
            title="New message",
            message=form.instance.subject,
        )
        return resp


class MessageDelete(StaffDeleteView):
    model = Message
    entity = "Message"
    success_url = reverse_lazy("management:message_list")

    def get_queryset(self):
        u = self.request.user
        return Message.objects.filter(sender=u) | Message.objects.filter(recipient=u)


# Meetings
class MeetingList(EntityListView):
    model = Meeting
    template_name = "management/meeting_list.html"
    list_fields = ["title", "scheduled_at", "location", "organizer"]
    entity = "Meetings"
    slug = "meeting"


class MeetingCreate(EntityCreateView):
    model = Meeting
    fields = ["title", "description", "scheduled_at", "location", "attendees"]
    entity = "Meeting"
    success_url = reverse_lazy("management:meeting_list")

    def form_valid(self, form):
        form.instance.organizer = self.request.user
        return super().form_valid(form)


class MeetingUpdate(EntityUpdateView):
    model = Meeting
    fields = ["title", "description", "scheduled_at", "location", "attendees"]
    entity = "Meeting"
    success_url = reverse_lazy("management:meeting_list")


class MeetingDelete(EntityDeleteView):
    model = Meeting
    entity = "Meeting"
    success_url = reverse_lazy("management:meeting_list")


# Employees
class EmployeeList(PrivilegedEntityListView):
    model = EmployeeProfile
    list_fields = [
        "profile_photo",
        "employee_id",
        "user",
        "department_display",
        "job_title",
        "is_active",
    ]
    entity = "Employees"
    slug = "employee"


class EmployeeCreate(EntityCreateView):
    model = EmployeeProfile
    fields = ["user", "employee_id", "profile_photo", "department", "additional_departments", "job_title", "employment_type", "phone", "address", "hire_date", "is_active"]
    entity = "Employee"
    success_url = reverse_lazy("management:employee_list")


class EmployeeUpdate(EntityUpdateView):
    model = EmployeeProfile
    fields = ["user", "employee_id", "profile_photo", "department", "additional_departments", "job_title", "employment_type", "phone", "address", "hire_date", "is_active"]
    entity = "Employee"
    success_url = reverse_lazy("management:employee_list")


class EmployeeDelete(EntityDeleteView):
    model = EmployeeProfile
    entity = "Employee"
    success_url = reverse_lazy("management:employee_list")


# Departments
class DepartmentList(PrivilegedEntityListView):
    model = Department
    list_fields = ["name", "code", "manager", "created_at"]
    entity = "Departments"
    slug = "department"


class DepartmentCreate(EntityCreateView):
    model = Department
    fields = ["name", "code", "description", "manager"]
    entity = "Department"
    success_url = reverse_lazy("management:department_list")


class DepartmentUpdate(EntityUpdateView):
    model = Department
    fields = ["name", "code", "description", "manager"]
    entity = "Department"
    success_url = reverse_lazy("management:department_list")


class DepartmentDelete(EntityDeleteView):
    model = Department
    entity = "Department"
    success_url = reverse_lazy("management:department_list")


# Notifications (list only)
class NotificationList(EntityListView):
    model = Notification
    template_name = "management/notification_list.html"
    list_fields = ["title", "message", "is_read", "created_at"]
    entity = "Notifications"

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)


# Reports
class ReportList(EntityListView):
    model = Report
    list_fields = ["title", "generated_by", "period_start", "period_end", "created_at"]
    entity = "Reports"
    slug = "report"


class ReportCreate(EntityCreateView):
    model = Report
    fields = ["title", "summary", "period_start", "period_end", "file"]
    entity = "Report"
    success_url = reverse_lazy("management:report_list")

    def form_valid(self, form):
        form.instance.generated_by = self.request.user
        return super().form_valid(form)


class ReportUpdate(EntityUpdateView):
    model = Report
    fields = ["title", "summary", "period_start", "period_end", "file"]
    entity = "Report"
    success_url = reverse_lazy("management:report_list")


class ReportDelete(EntityDeleteView):
    model = Report
    entity = "Report"
    success_url = reverse_lazy("management:report_list")

# ---------------------------------------------------------------------------
# Export & notification actions
# ---------------------------------------------------------------------------
# Notepad (personal notes)
class NoteList(EntityListView):
    model = Note
    template_name = "management/note_list.html"
    list_fields = ["title", "body", "pinned", "updated_at"]
    entity = "Notepad"
    slug = "note"
    staff_can_create = True

    def get_queryset(self):
        return Note.objects.filter(owner=self.request.user)


class NoteCreate(StaffCreateView):
    model = Note
    fields = ["title", "body", "pinned"]
    entity = "Note"
    success_url = reverse_lazy("management:note_list")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class NoteUpdate(StaffUpdateView):
    model = Note
    fields = ["title", "body", "pinned"]
    entity = "Note"
    success_url = reverse_lazy("management:note_list")

    def get_queryset(self):
        return Note.objects.filter(owner=self.request.user)


class NoteDelete(StaffDeleteView):
    model = Note
    entity = "Note"
    success_url = reverse_lazy("management:note_list")

    def get_queryset(self):
        return Note.objects.filter(owner=self.request.user)


class TaskExport(StaffRequiredMixin, View):
    def get(self, request):
        user = request.user
        if can_approve_task(user):
            qs = Task.objects.all()
        elif can_view_all_tasks(user):
            qs = Task.objects.filter(approved=True)
        else:
            qs = Task.objects.filter(assigned_to=user, approved=True)
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="cybaltec-tasks.csv"'
        writer = csv.writer(resp)
        writer.writerow(["Title", "Assigned to", "Department", "Status", "Priority", "Due date"])
        for t in qs:
            writer.writerow([
                t.title,
                str(t.assigned_to or ""),
                str(t.department or ""),
                t.get_status_display(),
                t.get_priority_display(),
                t.due_date or "",
            ])
        return resp


class NotificationRead(StaffRequiredMixin, View):
    def post(self, request):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return redirect("management:notification_list")


class MeetingJoin(StaffRequiredMixin, View):
    """Toggle the current user's attendance (RSVP) for a meeting."""

    def post(self, request, pk):
        from django.shortcuts import get_object_or_404

        meeting = get_object_or_404(Meeting, pk=pk)
        if meeting.attendees.filter(pk=request.user.pk).exists():
            meeting.attendees.remove(request.user)
        else:
            meeting.attendees.add(request.user)
        return redirect("management:meeting_list")
