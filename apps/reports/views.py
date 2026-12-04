from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import CreateView, UpdateView
from django.urls import reverse_lazy
from django.utils import timezone
from django.contrib import messages
from django.shortcuts import redirect

from .models import DailyReport


class DailyReportCreateView(LoginRequiredMixin, CreateView):
    """Submit end-of-day report before logging out."""
    model = DailyReport
    template_name = "reports/daily_report_form.html"
    fields = ["summary", "blockers", "tomorrow_plan", "hours_worked"]
    success_url = reverse_lazy("accounts:logout")

    def get_initial(self):
        initial = super().get_initial()
        initial["date"] = timezone.localdate()
        return initial

    def form_valid(self, form):
        form.instance.user = self.request.user
        form.instance.date = timezone.localdate()
        messages.success(self.request, "Daily report submitted. You can now log out.")
        return super().form_valid(form)

    def dispatch(self, request, *args, **kwargs):
        today = timezone.localdate()
        if DailyReport.objects.filter(user=request.user, date=today).exists():
            messages.info(request, "You've already submitted today's report.")
            return redirect("accounts:logout")
        return super().dispatch(request, *args, **kwargs)


class DailyReportUpdateView(LoginRequiredMixin, UpdateView):
    """Update today's daily report."""
    model = DailyReport
    template_name = "reports/daily_report_form.html"
    fields = ["summary", "blockers", "tomorrow_plan", "hours_worked"]
    success_url = reverse_lazy("accounts:logout")

    def get_queryset(self):
        return DailyReport.objects.filter(user=self.request.user, date=timezone.localdate())

    def form_valid(self, form):
        messages.success(self.request, "Daily report updated.")
        return super().form_valid(form)