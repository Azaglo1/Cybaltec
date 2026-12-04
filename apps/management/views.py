from django import forms
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView
from django.views import View
from django.urls import reverse_lazy
from django.contrib import messages
from django.shortcuts import redirect
from django.http import HttpResponse, HttpResponseForbidden
import csv

from apps.tasks.permissions import can_approve_task, can_view_all_tasks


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
            from django.urls import reverse

            login_url = reverse("login")  # Resolves to /login/
            return redirect(f"{login_url}?next={self.request.path}")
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
    notify_task_completed,
    notify_leave_approved,
    notify_leave_declined,
    notify_meeting_invitation,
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

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["due_date"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        return form

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["is_approver"] = can_approve_task(self.request.user)
        return ctx

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        if can_approve_task(self.request.user):
            form.instance.approved = True
            form.instance.approved_by = self.request.user
        response = super().form_valid(form)
        if not can_approve_task(self.request.user) and not notify_task_approvers(self.object):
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

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["due_date"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        return form

    def form_valid(self, form):
        # Track status before save to detect completion
        old_status = None
        if self.object.pk:
            old_status = Task.objects.get(pk=self.object.pk).status
        
        response = super().form_valid(form)
        
        # Notify if task status changed to "done"
        if old_status and old_status != "done" and self.object.status == "done":
            notify_task_completed(self.object)
        
        # Notify approvers if approval details changed
        approval_details_changed = (
            "assigned_to" in form.changed_data or "department" in form.changed_data
        )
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
        # Assignees can view their tasks even before approval
        return queryset.filter(assigned_to=user)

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


def user_department_api(request):
    """API endpoint to get a user's department."""
    from django.http import JsonResponse
    from django.contrib.auth import get_user_model
    from apps.employees.models import EmployeeProfile

    user_id = request.GET.get("user_id")
    if not user_id:
        return JsonResponse({"department_id": None, "department_name": None})

    try:
        user = get_user_model().objects.get(pk=user_id)
        profile = EmployeeProfile.objects.select_related("department").filter(user=user).first()
        if profile and profile.department:
            return JsonResponse({"department_id": profile.department.pk, "department_name": profile.department.name})
    except get_user_model().DoesNotExist:
        pass
    return JsonResponse({"department_id": None, "department_name": None})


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


class TaskDecline(TaskApproverRequiredMixin, View):
    """Allow an HR approver or the CEO to decline a task."""

    def post(self, request, pk):
        from django.shortcuts import get_object_or_404

        task = get_object_or_404(Task, pk=pk)
        if not task.declined and not task.approved:
            task.declined = True
            task.declined_by = request.user
            task.decline_reason = request.POST.get("decline_reason", "")
            task.save(update_fields=["declined", "declined_by", "decline_reason"])
            notify_task_declined(task, task.decline_reason)
            messages.success(request, f"Task “{task.title}” declined.")
        elif task.approved:
            messages.error(request, f"Task “{task.title}” is already approved and cannot be declined.")
        else:
            messages.info(request, f"Task “{task.title}” is already declined.")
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

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["date"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        return form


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

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["date"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        return form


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

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["start_date"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        form.fields["end_date"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        return form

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

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["start_date"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        form.fields["end_date"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        return form

    def form_valid(self, form):
        old_status = None
        if self.object.pk:
            old_status = LeaveRequest.objects.get(pk=self.object.pk).status
        
        response = super().form_valid(form)
        
        # Send notification on status change
        if old_status and old_status != self.object.status:
            if self.object.status == "approved":
                notify_leave_approved(self.object)
            elif self.object.status == "rejected":
                notify_leave_declined(self.object)
        
        return response


class LeaveDelete(EntityDeleteView):
    model = LeaveRequest
    entity = "Leave request"
    success_url = reverse_lazy("management:leave_list")


# Announcements
class AnnouncementList(EntityListView):
    model = Announcement
    list_fields = ["title", "author", "attachment_type_display", "has_video_display", "is_published", "created_at"]
    field_labels = {
        "attachment_type_display": "Attachment",
        "has_video_display": "Video",
    }
    entity = "Announcements"
    slug = "announcement"


class AnnouncementCreate(EntityCreateView):
    model = Announcement
    fields = ["title", "body", "attachment", "video", "is_published"]
    entity = "Announcement"
    success_url = reverse_lazy("management:announcement_list")

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


class AnnouncementUpdate(EntityUpdateView):
    model = Announcement
    fields = ["title", "body", "attachment", "video", "is_published"]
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
    list_fields = ["title", "scheduled_at", "meeting_type_display", "location", "organizer"]
    entity = "Meetings"
    slug = "meeting"


class MeetingCreate(EntityCreateView):
    model = Meeting
    fields = ["title", "description", "scheduled_at", "meeting_type", "meeting_url", "location", "attendees"]
    entity = "Meeting"
    success_url = reverse_lazy("management:meeting_list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["scheduled_at"].widget = forms.DateTimeInput(attrs={"type": "datetime-local", "class": "input"})
        return form

    def form_valid(self, form):
        form.instance.organizer = self.request.user
        response = super().form_valid(form)
        # Send meeting invitations to attendees
        if self.object.attendees.exists():
            notify_meeting_invitation(self.object)
        return response


class MeetingUpdate(EntityUpdateView):
    model = Meeting
    fields = ["title", "description", "scheduled_at", "meeting_type", "meeting_url", "location", "attendees"]
    entity = "Meeting"
    success_url = reverse_lazy("management:meeting_list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["scheduled_at"].widget = forms.DateTimeInput(attrs={"type": "datetime-local", "class": "input"})
        return form

    def form_valid(self, form):
        old_attendees = set()
        if self.object.pk:
            old_attendees = set(Meeting.objects.get(pk=self.object.pk).attendees.all())
        
        response = super().form_valid(form)
        
        # Send invitations to new attendees
        new_attendees = set(self.object.attendees.all()) - old_attendees
        if new_attendees:
            for attendee in new_attendees:
                from apps.notifications.services import create_notification
                create_notification(
                    user=attendee,
                    notification_type="meeting_invitation",
                    title="Meeting invitation",
                    message=f"You have been invited to '{self.object.title}' on {self.object.scheduled_at.strftime('%b %d, %Y at %H:%M')}.",
                    related_object=self.object,
                )
        return response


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
    template_name = "management/employee_list.html"

    def get_queryset(self):
        queryset = super().get_queryset()
        department_id = self.request.GET.get("department")
        if department_id:
            queryset = queryset.filter(department_id=department_id)
        return queryset.select_related("user", "department")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        from apps.departments.models import Department
        ctx["departments"] = Department.objects.all().order_by("name")
        ctx["selected_department"] = self.request.GET.get("department", "")
        return ctx


class EmployeeCreate(EntityCreateView):
    model = EmployeeProfile
    fields = ["user", "employee_id", "profile_photo", "department", "additional_departments", "job_title", "employment_type", "phone", "address", "hire_date", "is_active"]
    entity = "Employee"
    success_url = reverse_lazy("management:employee_list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["hire_date"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        return form


class EmployeeUpdate(EntityUpdateView):
    model = EmployeeProfile
    fields = ["user", "employee_id", "profile_photo", "department", "additional_departments", "job_title", "employment_type", "phone", "address", "hire_date", "is_active"]
    entity = "Employee"
    success_url = reverse_lazy("management:employee_list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["hire_date"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        return form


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

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["period_start"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        form.fields["period_end"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        return form

    def form_valid(self, form):
        form.instance.generated_by = self.request.user
        return super().form_valid(form)


class ReportUpdate(EntityUpdateView):
    model = Report
    fields = ["title", "summary", "period_start", "period_end", "file"]
    entity = "Report"
    success_url = reverse_lazy("management:report_list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["period_start"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        form.fields["period_end"].widget = forms.DateInput(attrs={"type": "date", "class": "input"})
        return form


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


class NotificationMarkRead(StaffRequiredMixin, View):
    """Mark a single notification as read."""
    def post(self, request, pk):
        from django.shortcuts import get_object_or_404
        notification = get_object_or_404(Notification, pk=pk, user=request.user)
        notification.mark_read()
        return redirect("management:notification_list")


class NotificationUnreadCount(StaffRequiredMixin, View):
    """Get unread notification count for badge (AJAX)."""
    def get(self, request):
        from django.http import JsonResponse
        from apps.notifications.services import get_unread_count
        count = get_unread_count(request.user)
        return JsonResponse({"count": count})


class NotificationPreferences(StaffRequiredMixin, View):
    """View for managing notification preferences."""
    template_name = "management/notification_preferences.html"

    def get(self, request):
        from apps.notifications.models import NotificationPreference
        prefs, _ = NotificationPreference.objects.get_or_create(user=request.user)
        return render(request, self.template_name, {"prefs": prefs})

    def post(self, request):
        from apps.notifications.models import NotificationPreference
        prefs, _ = NotificationPreference.objects.get_or_create(user=request.user)
        
        # Update all boolean fields from POST data
        boolean_fields = [
            "email_enabled",
            "email_on_task_assigned",
            "email_on_task_approved",
            "email_on_task_declined",
            "email_on_leave_submitted",
            "email_on_leave_approved",
            "email_on_leave_declined",
            "email_on_meeting_invitation",
            "email_on_meeting_reminder",
            "email_on_daily_report_reminder",
            "email_on_announcement",
            "in_app_enabled",
        ]
        
        for field in boolean_fields:
            setattr(prefs, field, request.POST.get(field) == "on")
        
        prefs.save()
        messages.success(request, "Notification preferences updated.")
        return redirect("management:notification_preferences")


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
