from datetime import time, timedelta

from django import forms
from django.contrib.auth import logout
from django.contrib.auth import views as auth_views
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.attendance.models import Attendance

from .activity import close_session_and_notify, get_open_session


class StaffLoginView(auth_views.LoginView):
    """Send accounts with temporary passwords directly to password change."""

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.request.POST.get("keep_signed_in") == "on":
            self.request.session.set_expiry(timezone.now() + timedelta(hours=8))
        else:
            self.request.session.set_expiry(0)
        return response

    def get_success_url(self):
        if self.request.user.must_change_password:
            return reverse(
                "accounts:password_change", urlconf="config.staff_urls"
            )
        return super().get_success_url()


class StaffPasswordChangeView(auth_views.PasswordChangeView):
    """Allow staff to change their password and clear the forced-change flag."""

    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("checkin", urlconf="config.staff_urls")

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.request.user.must_change_password:
            self.request.user.must_change_password = False
            self.request.user.save(update_fields=["must_change_password"])
        return response


class StaffLogoutView(auth_views.LogoutView):
    """Logout that closes the staff session and emails an activity digest."""

    next_page = "/login/"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            try:
                now = timezone.localtime()
                attendance = Attendance.objects.filter(
                    employee=request.user, date=now.date()
                ).first()
                if attendance is not None and attendance.check_in is not None:
                    attendance.check_out = now.time()
                    if now.time() < time(17, 0):
                        attendance.status = "half_day"
                    elif attendance.status == "half_day":
                        attendance.status = "late" if attendance.is_late else "present"
                    attendance.save(update_fields=["check_out", "status"])
                close_session_and_notify(request)
            except Exception:
                pass
        logout(request)
        return redirect("/login/")


from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import DetailView, UpdateView, ListView, CreateView
from django.urls import reverse_lazy
from django import forms

from apps.employees.models import EmployeeProfile
from .models import SupportTicket


class StaffProfileView(LoginRequiredMixin, DetailView):
    """My-account page for the signed-in staff member."""

    model = EmployeeProfile
    template_name = "accounts/profile.html"
    context_object_name = "profile"

    def get_object(self, queryset=None):
        return EmployeeProfile.objects.get(user=self.request.user)


class StaffProfileEditView(LoginRequiredMixin, UpdateView):
    """Edit basic profile fields (phone, address, job title)."""

    model = EmployeeProfile
    template_name = "accounts/profile_edit.html"
    fields = ["phone", "address", "job_title"]
    success_url = reverse_lazy("accounts:profile", urlconf="config.staff_urls")

    def get_object(self, queryset=None):
        return EmployeeProfile.objects.get(user=self.request.user)


class SupportTicketList(LoginRequiredMixin, ListView):
    """List of support tickets for the signed-in staff member."""

    model = SupportTicket
    template_name = "accounts/support_ticket_list.html"
    context_object_name = "tickets"
    paginate_by = 20

    def get_queryset(self):
        return SupportTicket.objects.filter(user=self.request.user)


class SupportTicketCreate(LoginRequiredMixin, CreateView):
    """Submit a new IT support ticket."""

    model = SupportTicket
    template_name = "accounts/support_ticket_create.html"
    fields = ["subject", "description", "priority"]
    success_url = reverse_lazy("accounts:support_ticket_list", urlconf="config.staff_urls")

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


@require_POST
def staff_checkin(request):
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "error": "auth"}, status=401)

    session = get_open_session(request, create=True)
    if session is None:
        return JsonResponse({"ok": False, "error": "session"}, status=400)

    if request.POST.get("consent") != "on":
        return JsonResponse(
            {"ok": False, "error": "consent_required"}, status=400
        )

    photo = request.FILES.get("photo")
    if photo is None or photo.size == 0:
        return JsonResponse({"ok": False, "error": "photo_required"}, status=400)
    if photo.size > 5 * 1024 * 1024:
        return JsonResponse({"ok": False, "error": "photo_too_large"}, status=400)
    try:
        photo = forms.ImageField().clean(photo)
    except ValidationError:
        return JsonResponse({"ok": False, "error": "invalid_photo"}, status=400)

    work_location = request.POST.get("work_location")
    if work_location not in {"office", "remote"}:
        return JsonResponse(
            {"ok": False, "error": "work_location_required"}, status=400
        )

    now = timezone.localtime()
    attendance, _ = Attendance.objects.get_or_create(
        employee=request.user,
        date=now.date(),
        defaults={
            "check_in": now.time(),
            "status": "late" if now.time() > time(9, 0) else "present",
            "is_late": now.time() > time(9, 0),
        },
    )
    attendance.work_location = work_location
    if attendance.status == "half_day":
        attendance.status = "late" if attendance.is_late else "present"
    attendance.check_out = None
    attendance.save(update_fields=["work_location", "status", "check_out"])

    session.checkin_photo = photo
    session.consent = True
    session.checked_in = True
    session.save()
    return JsonResponse(
        {
            "ok": True,
            "consent": session.consent,
            "photo": True,
            "work_location": attendance.work_location,
        }
    )


# ---------------------------------------------------------------------------
# IT Support Ticket system
# ---------------------------------------------------------------------------
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, CreateView, DetailView, UpdateView
from django.urls import reverse_lazy
from django.db.models import Q

from .models import SupportTicket


class SupportTicketListView(LoginRequiredMixin, ListView):
    """List the current user's support tickets."""

    model = SupportTicket
    template_name = "accounts/support_ticket_list.html"
    context_object_name = "tickets"
    paginate_by = 20

    def get_queryset(self):
        qs = SupportTicket.objects.filter(user=self.request.user)
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs


class SupportTicketCreateView(LoginRequiredMixin, CreateView):
    """Submit a new IT support ticket."""

    model = SupportTicket
    template_name = "accounts/support_ticket_form.html"
    fields = ["subject", "description", "priority"]
    success_url = reverse_lazy("accounts:support_ticket_list", urlconf="config.staff_urls")

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class SupportTicketDetailView(LoginRequiredMixin, DetailView):
    """View a single support ticket (owner only)."""

    model = SupportTicket
    template_name = "accounts/support_ticket_detail.html"
    context_object_name = "ticket"

    def get_queryset(self):
        return SupportTicket.objects.filter(user=self.request.user)