from datetime import time, timedelta
from decimal import Decimal

from django import forms
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth import views as auth_views
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Prefetch, Q, Sum
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import DeleteView, View, TemplateView

from apps.attendance.models import Attendance
from apps.reports.models import DailyReport
from apps.departments.models import Department

from .activity import close_session_and_notify, get_open_session


class StaffLoginView(auth_views.LoginView):
    """Send accounts with temporary passwords directly to password change."""

    def form_valid(self, form):
        response = super().form_valid(form)
        country = self.request.POST.get("country", "").strip()
        if country and country != self.request.user.country:
            self.request.user.country = country
            self.request.user.save(update_fields=["country"])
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
    """Logout that checks for daily report before allowing logout."""

    next_page = "/login/"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            # Allow skipping daily report check with ?skip_report=1
            if request.GET.get("skip_report") == "1":
                logout(request)
                return redirect("/login/")
            
            today = timezone.localdate()
            has_report = DailyReport.objects.filter(user=request.user, date=today).exists()
            if not has_report:
                # Store intended logout and redirect to daily report
                request.session["pending_logout"] = True
                return redirect("accounts:daily_report_create")
        logout(request)
        return redirect("/login/")


from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.mixins import UserPassesTestMixin
from django.views.generic import DetailView, UpdateView, ListView, CreateView
from django.urls import reverse_lazy
from django.db.models import Prefetch

from apps.employees.models import EmployeeProfile
from .models import (
    PortfolioSnapshot,
    PortfolioStock,
    PortfolioTransaction,
    SupportTicket,
    Customer,
    Invoice,
    InvoiceLine,
    Payment,
    PayrollPeriod,
    SalaryComponent,
    EmployeeSalary,
    EmployeeSalaryComponent,
    Payslip,
    PayslipLine,
    PayrollPayment,
)
from .portfolio_forms import (
    PortfolioPriceForm,
    PortfolioSnapshotForm,
    PortfolioStockForm,
    PortfolioTransactionForm,
    CustomerForm,
    InvoiceForm,
    InvoiceLineForm,
    PaymentForm,
    PayrollPeriodForm,
    SalaryComponentForm,
    EmployeeSalaryForm,
    EmployeeSalaryComponentForm,
    PayslipForm,
    PayslipLineForm,
    PayrollPaymentForm,
)


def has_accounts_access(user):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    role = getattr(user, "role", None)
    if role and role.name.casefold() in {"accounts", "accounting", "accounts_manager", "admin", "super_admin"}:
        return True
    return EmployeeProfile.objects.filter(
        user=user, department__name__iexact="Accounting"
    ).exists()


def staff_dashboard(request):
    """Route Accounting staff to their separate portfolio workspace."""
    from apps.core.views import dashboard

    if (
        request.user.is_authenticated
        and not request.user.is_superuser
        and has_accounts_access(request.user)
    ):
        if request.user.is_staff_member or request.user.is_superuser:
            session = get_open_session(request, create=True)
            if (
                session is None
                or not session.checked_in
                or not session.checkin_photo
            ):
                return redirect("checkin")
        return redirect("accounts:portfolio")
    return dashboard(request)


class AccountsOnlyMixin(LoginRequiredMixin, UserPassesTestMixin):
    raise_exception = True

    def test_func(self):
        return has_accounts_access(self.request.user)


@login_required
def portfolio_dashboard(request):
    if not has_accounts_access(request.user):
        return HttpResponseForbidden("You need Accounts access to view the portfolio.")

    stocks = PortfolioStock.objects.prefetch_related(
        Prefetch("transactions", queryset=PortfolioTransaction.objects.order_by("transaction_date", "recorded_at"))
    )
    stock_rows = []
    for stock in stocks:
        shares_held = sum(
            (
                transaction.quantity
                if transaction.transaction_type == PortfolioTransaction.BUY
                else -transaction.quantity
                for transaction in stock.transactions.all()
            ),
            start=0,
        )
        stock_rows.append(
            {
                "stock": stock,
                "shares_held": shares_held,
                "position_value": (
                    stock.current_price * shares_held
                    if stock.current_price is not None
                    else None
                ),
            }
        )

    return render(
        request,
        "accounts/portfolio_dashboard.html",
        {
            "stock_rows": stock_rows,
            "transactions": PortfolioTransaction.objects.select_related("stock")[:20],
            "snapshots": PortfolioSnapshot.objects.all()[:12],
            "latest_snapshot": PortfolioSnapshot.objects.first(),
        },
    )


def salary_calculator(request):
    """Salary calculator for the staff portal accounting workspace.

    Pick a staff member, enter their salary, and the calculator divides
    the salary by the number of days the staff logged in (attendance
    records), then reports the amount to be paid and the days present.
    """
    if not has_accounts_access(request.user):
        return HttpResponseForbidden("You need Accounts access to view the salary calculator.")

    staff_profiles = list(
        EmployeeProfile.objects.filter(is_active=True).select_related("user").order_by("employee_id")
    )
    staff_rows = []
    for profile in staff_profiles:
        days = profile.user.attendance.count()
        staff_rows.append({"profile": profile, "days": days})

    selected = None
    days = 0
    salary = None

    staff_param = (request.GET.get("staff") or "").strip()
    if staff_param:
        for row in staff_rows:
            if str(row["profile"].pk) == staff_param:
                selected = row["profile"]
                days = row["days"]
                break

    raw_salary = (request.GET.get("salary") or "").strip()
    if raw_salary:
        try:
            salary = Decimal(raw_salary)
        except Exception:
            salary = None

    daily = None
    if salary is not None and days > 0:
        daily = salary / days

    return render(
        request,
        "accounts/salary_calculator.html",
        {
            "staff_rows": staff_rows,
            "selected": selected,
            "days": days,
            "salary": salary,
            "daily": daily,
        },
    )


class PortfolioStockCreateView(AccountsOnlyMixin, CreateView):
    model = PortfolioStock
    form_class = PortfolioStockForm
    template_name = "accounts/portfolio_form.html"
    success_url = reverse_lazy("accounts:portfolio")
    extra_context = {
        "page_title": "Add a tracked company",
        "form_description": "Enter a company and its stock details. Prices are manual; no live feed or currency conversion is configured.",
    }


class PortfolioPriceUpdateView(AccountsOnlyMixin, UpdateView):
    model = PortfolioStock
    form_class = PortfolioPriceForm
    template_name = "accounts/portfolio_form.html"
    success_url = reverse_lazy("accounts:portfolio")
    extra_context = {
        "page_title": "Update stock price",
        "form_description": "Enter the manually checked price and the date it applies to.",
    }


class PortfolioTransactionCreateView(AccountsOnlyMixin, CreateView):
    model = PortfolioTransaction
    form_class = PortfolioTransactionForm
    template_name = "accounts/portfolio_form.html"
    success_url = reverse_lazy("accounts:portfolio")
    extra_context = {
        "page_title": "Record a portfolio transaction",
        "form_description": "This records a buy or sell for portfolio tracking only; it does not place a trade.",
    }

    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        return super().form_valid(form)


class PortfolioSnapshotCreateView(AccountsOnlyMixin, CreateView):
    model = PortfolioSnapshot
    form_class = PortfolioSnapshotForm
    template_name = "accounts/portfolio_form.html"
    success_url = reverse_lazy("accounts:portfolio")
    extra_context = {
        "page_title": "Record monthly portfolio figures",
        "form_description": "Add only figures that Accounts has confirmed. Portfolio value is recorded in GBP; exchange rates are not assumed.",
    }

    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        return super().form_valid(form)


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


# =====================================================================
# BILLING / INVOICING VIEWS
# =====================================================================

class CustomerListView(AccountsOnlyMixin, ListView):
    model = Customer
    template_name = "accounts/customer_list.html"
    context_object_name = "customers"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.GET.get("q")
        if search:
            qs = qs.filter(
                Q(name__icontains=search) |
                Q(email__icontains=search) |
                Q(company__icontains=search)
            )
        return qs


class CustomerCreateView(AccountsOnlyMixin, CreateView):
    model = Customer
    form_class = CustomerForm
    template_name = "accounts/customer_form.html"
    success_url = reverse_lazy("accounts:customer_list")


class CustomerDetailView(AccountsOnlyMixin, DetailView):
    model = Customer
    template_name = "accounts/customer_detail.html"
    context_object_name = "customer"


class CustomerUpdateView(AccountsOnlyMixin, UpdateView):
    model = Customer
    form_class = CustomerForm
    template_name = "accounts/customer_form.html"
    success_url = reverse_lazy("accounts:customer_list")


class InvoiceListView(AccountsOnlyMixin, ListView):
    model = Invoice
    template_name = "accounts/invoice_list.html"
    context_object_name = "invoices"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("customer")
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        search = self.request.GET.get("q")
        if search:
            qs = qs.filter(
                Q(invoice_number__icontains=search) |
                Q(customer__name__icontains=search) |
                Q(customer__email__icontains=search)
            )
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["invoice_status_choices"] = Invoice.STATUS_CHOICES
        return context


class InvoiceCreateView(AccountsOnlyMixin, CreateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = "accounts/invoice_form.html"
    success_url = reverse_lazy("accounts:invoice_list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class InvoiceDetailView(AccountsOnlyMixin, DetailView):
    model = Invoice
    template_name = "accounts/invoice_detail.html"
    context_object_name = "invoice"

    def get_queryset(self):
        return super().get_queryset().select_related("customer").prefetch_related("lines", "payments")


class InvoiceUpdateView(AccountsOnlyMixin, UpdateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = "accounts/invoice_form.html"
    success_url = reverse_lazy("accounts:invoice_list")


class InvoiceLineCreateView(AccountsOnlyMixin, CreateView):
    model = InvoiceLine
    form_class = InvoiceLineForm
    template_name = "accounts/invoice_line_form.html"

    def get_success_url(self):
        return reverse("accounts:invoice_detail", kwargs={"pk": self.object.invoice.pk})

    def form_valid(self, form):
        form.instance.invoice = get_object_or_404(Invoice, pk=self.kwargs["invoice_pk"])
        response = super().form_valid(form)
        # Recalculate invoice totals
        invoice = form.instance.invoice
        invoice.subtotal = sum(line.line_total for line in invoice.lines.all())
        invoice.tax_amount = (invoice.subtotal * invoice.tax_rate / Decimal("100")).quantize(Decimal("0.01"))
        invoice.total = invoice.subtotal + invoice.tax_amount
        invoice.save(update_fields=["subtotal", "tax_amount", "total"])
        return response


class InvoiceLineUpdateView(AccountsOnlyMixin, UpdateView):
    model = InvoiceLine
    form_class = InvoiceLineForm
    template_name = "accounts/invoice_line_form.html"

    def get_success_url(self):
        return reverse("accounts:invoice_detail", kwargs={"pk": self.object.invoice.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        # Recalculate invoice totals
        invoice = form.instance.invoice
        invoice.subtotal = sum(line.line_total for line in invoice.lines.all())
        invoice.tax_amount = (invoice.subtotal * invoice.tax_rate / Decimal("100")).quantize(Decimal("0.01"))
        invoice.total = invoice.subtotal + invoice.tax_amount
        invoice.save(update_fields=["subtotal", "tax_amount", "total"])
        return response


class InvoiceLineDeleteView(AccountsOnlyMixin, DeleteView):
    model = InvoiceLine
    template_name = "accounts/confirm_delete.html"

    def get_success_url(self):
        return reverse("accounts:invoice_detail", kwargs={"pk": self.object.invoice.pk})

    def delete(self, request, *args, **kwargs):
        line = self.get_object()
        invoice = line.invoice
        response = super().delete(request, *args, **kwargs)
        # Recalculate invoice totals
        invoice.subtotal = sum(l.line_total for l in invoice.lines.all())
        invoice.tax_amount = (invoice.subtotal * invoice.tax_rate / Decimal("100")).quantize(Decimal("0.01"))
        invoice.total = invoice.subtotal + invoice.tax_amount
        invoice.save(update_fields=["subtotal", "tax_amount", "total"])
        return response


class PaymentCreateView(AccountsOnlyMixin, CreateView):
    model = Payment
    form_class = PaymentForm
    template_name = "accounts/payment_form.html"

    def get_success_url(self):
        return reverse("accounts:invoice_detail", kwargs={"pk": self.object.invoice.pk})

    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        return super().form_valid(form)


# =====================================================================
# PAYROLL VIEWS
# =====================================================================

class PayrollDashboardView(AccountsOnlyMixin, TemplateView):
    """Payroll dashboard with analytics and overview."""
    template_name = "accounts/payroll_dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        from apps.accounts.models import PayrollPeriod, Payslip, PayrollPayment, SalaryComponent
        from apps.employees.models import EmployeeProfile
        from apps.departments.models import Department
        from django.db.models import Sum, Count, Avg
        from decimal import Decimal
        from datetime import timedelta
        
        # Current period (latest processed)
        current_period = PayrollPeriod.objects.filter(is_processed=True).order_by("-start_date").first()
        
        # Period statistics
        total_periods = PayrollPeriod.objects.count()
        processed_periods = PayrollPeriod.objects.filter(is_processed=True).count()
        draft_periods = PayrollPeriod.objects.filter(is_processed=False, is_closed=False).count()
        closed_periods = PayrollPeriod.objects.filter(is_closed=True).count()
        
        # Payslip statistics
        total_payslips = Payslip.objects.count()
        paid_payslips = Payslip.objects.filter(status="paid").count()
        pending_payslips = Payslip.objects.filter(status__in=["draft", "generated"]).count()
        
        # Financial totals
        total_net_pay = Payslip.objects.aggregate(total=Sum("net_pay"))["total"] or Decimal("0")
        total_paid = PayrollPayment.objects.aggregate(total=Sum("amount"))["total"] or Decimal("0")
        total_pending = total_net_pay - total_paid
        
        # Current period details
        current_period_payslips = 0
        current_period_net_pay = Decimal("0")
        current_period_paid = Decimal("0")
        if current_period:
            current_period_payslips = current_period.payslips.count()
            current_period_net_pay = current_period.total_net_pay
            current_period_paid = current_period.payslips.aggregate(
                total=Sum("payments__amount")
            )["total"] or Decimal("0")
        
        # Department breakdown for current period
        dept_breakdown = []
        if current_period:
            for dept in Department.objects.all():
                dept_payslips = current_period.payslips.filter(employee__department=dept)
                if dept_payslips.exists():
                    totals = dept_payslips.aggregate(
                        total_net_pay=Sum("net_pay"),
                        count=Count("id")
                    )
                    dept_breakdown.append({
                        "name": dept.name,
                        "employee_count": totals["count"],
                        "total_net_pay": totals["total_net_pay"] or Decimal("0"),
                    })
        
        # Recent periods
        recent_periods = PayrollPeriod.objects.select_related("created_by").prefetch_related("payslips").order_by("-start_date")[:5]
        
        # Top earners (current period)
        top_earners = []
        if current_period:
            top_earners = current_period.payslips.select_related("employee__user", "employee__department").order_by("-net_pay")[:5]
        
        # Payment method distribution
        payment_methods = PayrollPayment.objects.values("method").annotate(
            total=Sum("amount"),
            count=Count("id")
        ).order_by("-total")
        
        ctx.update({
            "current_period": current_period,
            "total_periods": total_periods,
            "processed_periods": processed_periods,
            "draft_periods": draft_periods,
            "closed_periods": closed_periods,
            "total_payslips": total_payslips,
            "paid_payslips": paid_payslips,
            "pending_payslips": pending_payslips,
            "total_net_pay": total_net_pay,
            "total_paid": total_paid,
            "total_pending": total_pending,
            "current_period_payslips": current_period_payslips,
            "current_period_net_pay": current_period_net_pay,
            "current_period_paid": current_period_paid,
            "dept_breakdown": dept_breakdown,
            "recent_periods": recent_periods,
            "top_earners": top_earners,
            "payment_methods": payment_methods,
            "employee_count": EmployeeProfile.objects.filter(is_active=True).count(),
        })
        return ctx


class PayrollPeriodListView(AccountsOnlyMixin, ListView):
    model = PayrollPeriod
    template_name = "accounts/payroll_period_list.html"
    context_object_name = "periods"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().select_related("created_by").prefetch_related("payslips")
        
        # Search
        search = self.request.GET.get("q")
        if search:
            qs = qs.filter(models.Q(name__icontains=search))
        
        # Status filter
        status = self.request.GET.get("status")
        if status == "draft":
            qs = qs.filter(is_processed=False, is_closed=False)
        elif status == "processed":
            qs = qs.filter(is_processed=True, is_closed=False)
        elif status == "closed":
            qs = qs.filter(is_closed=True)
        
        # Type filter
        period_type = self.request.GET.get("type")
        if period_type:
            qs = qs.filter(period_type=period_type)
        
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        all_periods = PayrollPeriod.objects.all()
        
        ctx["total_periods"] = all_periods.count()
        ctx["processed_periods"] = all_periods.filter(is_processed=True, is_closed=False).count()
        ctx["draft_periods"] = all_periods.filter(is_processed=False, is_closed=False).count()
        ctx["closed_periods"] = all_periods.filter(is_closed=True).count()
        
        # Total payslips across all periods
        from apps.accounts.models import Payslip
        ctx["total_payslips"] = Payslip.objects.count()
        
        # Preserve filters in pagination
        ctx["search_query"] = self.request.GET.get("q", "")
        ctx["status_filter"] = self.request.GET.get("status", "")
        ctx["type_filter"] = self.request.GET.get("type", "")
        
        return ctx


class PayrollPeriodCreateView(AccountsOnlyMixin, CreateView):
    model = PayrollPeriod
    form_class = PayrollPeriodForm
    template_name = "accounts/payroll_period_form.html"
    success_url = reverse_lazy("accounts:payroll_period_list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class PayrollPeriodDetailView(AccountsOnlyMixin, DetailView):
    model = PayrollPeriod
    template_name = "accounts/payroll_period_detail.html"
    context_object_name = "period"

    def get_queryset(self):
        return super().get_queryset().prefetch_related(
            "payslips__employee__user",
            "payslips__employee__department",
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        period = self.object
        
        # Aggregated totals
        from decimal import Decimal
        from django.db.models import Sum
        
        payslips = period.payslips.all()
        totals = payslips.aggregate(
            total_earnings=Sum("total_earnings"),
            total_deductions=Sum("total_deductions"),
            total_net_pay=Sum("net_pay"),
        )
        
        ctx["total_earnings"] = totals["total_earnings"] or Decimal("0")
        ctx["total_deductions"] = totals["total_deductions"] or Decimal("0")
        ctx["total_net_pay"] = totals["total_net_pay"] or Decimal("0")
        
        # Department breakdown
        from apps.departments.models import Department
        dept_breakdown = []
        for dept in Department.objects.all():
            dept_payslips = payslips.filter(employee__department=dept)
            if dept_payslips.exists():
                dept_totals = dept_payslips.aggregate(
                    total_earnings=Sum("total_earnings"),
                    total_deductions=Sum("total_deductions"),
                    total_net_pay=Sum("net_pay"),
                )
                dept_breakdown.append({
                    "name": dept.name,
                    "employee_count": dept_payslips.count(),
                    "total_earnings": dept_totals["total_earnings"] or Decimal("0"),
                    "total_deductions": dept_totals["total_deductions"] or Decimal("0"),
                    "total_net_pay": dept_totals["total_net_pay"] or Decimal("0"),
                })
        
        ctx["department_breakdown"] = dept_breakdown
        
        # Handle close action
        if self.request.GET.get("action") == "close" and self.request.method == "POST":
            if not period.is_closed and period.is_processed:
                period.is_closed = True
                period.save(update_fields=["is_closed"])
                from django.contrib import messages
                messages.success(self.request, f"Payroll period '{period.name}' has been closed.")
                return redirect("accounts:payroll_period_detail", pk=period.pk)
        
        return ctx


class PayrollPeriodUpdateView(AccountsOnlyMixin, UpdateView):
    model = PayrollPeriod
    form_class = PayrollPeriodForm
    template_name = "accounts/payroll_period_form.html"
    success_url = reverse_lazy("accounts:payroll_period_list")


class SalaryComponentListView(AccountsOnlyMixin, ListView):
    model = SalaryComponent
    template_name = "accounts/salary_component_list.html"
    context_object_name = "components"


class SalaryComponentCreateView(AccountsOnlyMixin, CreateView):
    model = SalaryComponent
    form_class = SalaryComponentForm
    template_name = "accounts/salary_component_form.html"
    success_url = reverse_lazy("accounts:salary_component_list")


class SalaryComponentUpdateView(AccountsOnlyMixin, UpdateView):
    model = SalaryComponent
    form_class = SalaryComponentForm
    template_name = "accounts/salary_component_form.html"
    success_url = reverse_lazy("accounts:salary_component_list")


class EmployeeSalaryListView(AccountsOnlyMixin, ListView):
    model = EmployeeSalary
    template_name = "accounts/employee_salary_list.html"
    context_object_name = "salaries"
    paginate_by = 25

    def get_queryset(self):
        return super().get_queryset().select_related("employee", "employee__user", "employee__department")


class EmployeeSalaryCreateView(AccountsOnlyMixin, CreateView):
    model = EmployeeSalary
    form_class = EmployeeSalaryForm
    template_name = "accounts/employee_salary_form.html"
    success_url = reverse_lazy("accounts:employee_salary_list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class EmployeeSalaryDetailView(AccountsOnlyMixin, DetailView):
    model = EmployeeSalary
    template_name = "accounts/employee_salary_detail.html"
    context_object_name = "salary"

    def get_queryset(self):
        return super().get_queryset().select_related("employee", "employee__user", "employee__department").prefetch_related("components__component")


class EmployeeSalaryUpdateView(AccountsOnlyMixin, UpdateView):
    model = EmployeeSalary
    form_class = EmployeeSalaryForm
    template_name = "accounts/employee_salary_form.html"
    success_url = reverse_lazy("accounts:employee_salary_list")


class EmployeeSalaryComponentCreateView(AccountsOnlyMixin, CreateView):
    model = EmployeeSalaryComponent
    form_class = EmployeeSalaryComponentForm
    template_name = "accounts/employee_salary_component_form.html"

    def get_success_url(self):
        return reverse("accounts:employee_salary_detail", kwargs={"pk": self.object.salary.pk})

    def form_valid(self, form):
        form.instance.salary = get_object_or_404(EmployeeSalary, pk=self.kwargs["salary_pk"])
        return super().form_valid(form)


class EmployeeSalaryComponentUpdateView(AccountsOnlyMixin, UpdateView):
    model = EmployeeSalaryComponent
    form_class = EmployeeSalaryComponentForm
    template_name = "accounts/employee_salary_component_form.html"

    def get_success_url(self):
        return reverse("accounts:employee_salary_detail", kwargs={"pk": self.object.salary.pk})


class PayslipListView(AccountsOnlyMixin, ListView):
    model = Payslip
    template_name = "accounts/payslip_list.html"
    context_object_name = "payslips"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("employee", "employee__user", "payroll_period", "salary_structure")
        period = self.request.GET.get("period")
        if period:
            qs = qs.filter(payroll_period_id=period)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["payroll_periods"] = PayrollPeriod.objects.all().order_by("-start_date")
        return context


class PayslipCreateView(AccountsOnlyMixin, CreateView):
    model = Payslip
    form_class = PayslipForm
    template_name = "accounts/payslip_form.html"
    success_url = reverse_lazy("accounts:payslip_list")

    def form_valid(self, form):
        form.instance.generated_by = self.request.user
        # Auto-calculate from salary structure
        salary = form.instance.salary_structure
        form.instance.basic_salary = salary.basic_salary
        form.instance.currency = salary.currency
        return super().form_valid(form)


class PayslipDetailView(AccountsOnlyMixin, DetailView):
    model = Payslip
    template_name = "accounts/payslip_detail.html"
    context_object_name = "payslip"

    def get_queryset(self):
        return super().get_queryset().select_related(
            "employee", "employee__user", "payroll_period", "salary_structure"
        ).prefetch_related("lines__component", "payments")


class PayslipUpdateView(AccountsOnlyMixin, UpdateView):
    model = Payslip
    form_class = PayslipForm
    template_name = "accounts/payslip_form.html"
    success_url = reverse_lazy("accounts:payslip_list")


class PayslipLineCreateView(AccountsOnlyMixin, CreateView):
    model = PayslipLine
    form_class = PayslipLineForm
    template_name = "accounts/payslip_line_form.html"

    def get_success_url(self):
        return reverse("accounts:payslip_detail", kwargs={"pk": self.object.payslip.pk})

    def form_valid(self, form):
        form.instance.payslip = get_object_or_404(Payslip, pk=self.kwargs["payslip_pk"])
        return super().form_valid(form)


class PayslipLineUpdateView(AccountsOnlyMixin, UpdateView):
    model = PayslipLine
    form_class = PayslipLineForm
    template_name = "accounts/payslip_line_form.html"

    def get_success_url(self):
        return reverse("accounts:payslip_detail", kwargs={"pk": self.object.payslip.pk})


class PayslipLineDeleteView(AccountsOnlyMixin, DeleteView):
    model = PayslipLine
    template_name = "accounts/confirm_delete.html"

    def get_success_url(self):
        return reverse("accounts:payslip_detail", kwargs={"pk": self.object.payslip.pk})


class PayrollPaymentCreateView(AccountsOnlyMixin, CreateView):
    model = PayrollPayment
    form_class = PayrollPaymentForm
    template_name = "accounts/payroll_payment_form.html"

    def get_success_url(self):
        return reverse("accounts:payslip_detail", kwargs={"pk": self.object.payslip.pk})

    def form_valid(self, form):
        form.instance.processed_by = self.request.user
        response = super().form_valid(form)
        # Update payslip status if fully paid
        payslip = form.instance.payslip
        total_paid = sum(p.amount for p in payslip.payments.all())
        if total_paid >= payslip.net_pay:
            payslip.status = "paid"
            payslip.paid_at = timezone.now()
            payslip.save(update_fields=["status", "paid_at"])
        return response


# Generate payslips for a period
@login_required
def generate_payslips(request, period_pk):
    if not has_accounts_access(request.user):
        return HttpResponseForbidden("You need Accounts access.")

    period = get_object_or_404(PayrollPeriod, pk=period_pk)

    if period.is_processed:
        messages.warning(request, "This period has already been processed.")
        return redirect("accounts:payroll_period_detail", pk=period.pk)

    # Get all active employees with salary structures
    from apps.employees.models import EmployeeProfile
    employees = EmployeeProfile.objects.filter(is_active=True).select_related("user", "department")

    created = 0
    for emp in employees:
        # Find applicable salary structure
        salary = EmployeeSalary.objects.filter(
            employee=emp,
            effective_from__lte=period.end_date,
            is_active=True,
        ).filter(
            models.Q(effective_to__isnull=True) | models.Q(effective_to__gte=period.start_date)
        ).order_by("-effective_from").first()

        if not salary:
            continue

        # Check if payslip already exists
        if Payslip.objects.filter(payroll_period=period, employee=emp).exists():
            continue

        # Create payslip
        payslip = Payslip.objects.create(
            payroll_period=period,
            employee=emp,
            salary_structure=salary,
            basic_salary=salary.basic_salary,
            currency=salary.currency,
            days_worked=Decimal("22.00"),  # Default working days
            status="draft",
            generated_by=request.user,
        )

        # Add salary components
        for esc in salary.components.filter(is_active=True).select_related("component"):
            PayslipLine.objects.create(
                payslip=payslip,
                component=esc.component,
                amount=esc.amount,
                sort_order=esc.component.sort_order,
            )

        # Calculate totals
        earnings = payslip.lines.filter(component__component_type="earning").aggregate(
            total=Sum("amount")
        )["total"] or Decimal("0")
        deductions = payslip.lines.filter(component__component_type="deduction").aggregate(
            total=Sum("amount")
        )["total"] or Decimal("0")

        payslip.total_earnings = earnings
        payslip.total_deductions = deductions
        payslip.net_pay = earnings - deductions
        payslip.save(update_fields=["total_earnings", "total_deductions", "net_pay"])

        created += 1

    period.is_processed = True
    period.save(update_fields=["is_processed"])

    messages.success(request, f"Generated {created} payslips for {period.name}.")
    return redirect("accounts:payroll_period_detail", pk=period.pk)


# =====================================================================
# ACCOUNTS SECTION - Employee & Department Views
# =====================================================================

class AccountsEmployeeList(AccountsOnlyMixin, ListView):
    """List all employees for accounts/payroll purposes."""
    model = EmployeeProfile
    template_name = "accounts/employee_list.html"
    context_object_name = "employees"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().filter(is_active=True).select_related("user", "department")
        search = self.request.GET.get("q")
        if search:
            qs = qs.filter(
                models.Q(user__first_name__icontains=search) |
                models.Q(user__last_name__icontains=search) |
                models.Q(user__email__icontains=search) |
                models.Q(employee_id__icontains=search) |
                models.Q(department__name__icontains=search)
            )
        return qs.order_by("user__first_name", "user__last_name")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["search_query"] = self.request.GET.get("q", "")
        return ctx


class AccountsEmployeeDetail(AccountsOnlyMixin, DetailView):
    """View employee details with salary info."""
    model = EmployeeProfile
    template_name = "accounts/employee_detail.html"
    context_object_name = "employee"

    def get_queryset(self):
        return super().get_queryset().select_related("user", "department").prefetch_related("salaries__components__component")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        employee = self.object
        # Get current salary structure
        from apps.accounts.models import EmployeeSalary
        current_salary = EmployeeSalary.objects.filter(
            employee=employee,
            is_active=True,
            effective_from__lte=timezone.localdate(),
        ).filter(
            models.Q(effective_to__isnull=True) | models.Q(effective_to__gte=timezone.localdate())
        ).order_by("-effective_from").first()
        ctx["current_salary"] = current_salary
        return ctx


class AccountsDepartmentList(AccountsOnlyMixin, ListView):
    """List all departments for accounts/payroll purposes."""
    model = Department
    template_name = "accounts/department_list.html"
    context_object_name = "departments"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().annotate(
            employee_count=models.Count("employees", filter=models.Q(employees__is_active=True))
        )
        search = self.request.GET.get("q")
        if search:
            qs = qs.filter(
                models.Q(name__icontains=search) |
                models.Q(code__icontains=search)
            )
        return qs.order_by("name")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["search_query"] = self.request.GET.get("q", "")
        return ctx


class AccountsDashboard(AccountsOnlyMixin, View):
    """Dashboard for accounts users showing their tasks, attendance, leave, notifications."""

    def get(self, request):
        from apps.tasks.models import Task
        from apps.attendance.models import Attendance
        from apps.leave.models import LeaveRequest
        from apps.notifications.models import Notification
        from apps.employees.models import EmployeeProfile
        from apps.departments.models import Department
        from django.db.models import Q
        from datetime import timedelta

        user = request.user

        employee = getattr(user, "employee", None)
        my_tasks = Task.objects.filter(assigned_to=user, approved=True)
        status_map = dict(Task.STATUS)
        task_rows = [
            {"key": k, "label": status_map[k], "n": my_tasks.filter(status=k).count()}
            for k, _ in Task.STATUS
        ]
        task_max = max([r["n"] for r in task_rows] + [1])

        # Attendance over the last 30 days
        since = timezone.localdate() - timedelta(days=30)
        att = Attendance.objects.filter(employee=user, date__gte=since)
        att_map = dict(Attendance.STATUS)
        att_rows = [
            {"key": k, "label": att_map[k], "n": att.filter(status=k).count()}
            for k, _ in Attendance.STATUS
            if k != "remote"
        ]
        att_total = att.count()
        remote_days = att.filter(
            Q(work_location="remote") | Q(status="remote")
        ).count()

        leave_map = dict(LeaveRequest.STATUS)
        leave_rows = [
            {"key": k, "label": leave_map[k], "n": LeaveRequest.objects.filter(employee=user, status=k).count()}
            for k, _ in LeaveRequest.STATUS
        ]

        ctx = {
            "employee": employee,
            "task_count": my_tasks.count(),
            "pending_leaves": LeaveRequest.objects.filter(status="pending").count(),
            "unread_notifications": Notification.objects.filter(user=user, is_read=False).count(),
            "recent_tasks": my_tasks[:5],
            "notifications": Notification.objects.filter(user=user)[:5],
            "task_rows": task_rows,
            "task_max": task_max,
            "att_rows": att_rows,
            "att_total": att_total,
            "remote_days": remote_days,
            "leave_rows": leave_rows,
            "emp_count": EmployeeProfile.objects.count(),
            "dept_count": Department.objects.count(),
        }
        return render(request, "accounts/dashboard.html", ctx)


# =====================================================================
# TRANSACTION LEDGER VIEWS (from database acc)
# =====================================================================

from .models import (
    LedgerSite, LedgerAccount, LedgerCurrency, LedgerTransaction,
    LedgerTransactionLine, LedgerTransactionApproval, LedgerPaymentWebhook, LedgerPaymentGateway
)
from django.db.models import Sum, Q, Count
from decimal import Decimal
from datetime import date


class LedgerDashboardView(AccountsOnlyMixin, TemplateView):
    """Main dashboard for the transaction ledger."""
    template_name = "accounts/ledger/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        
        # Recent transactions
        recent_transactions = LedgerTransaction.objects.select_related(
            "site", "currency", "created_by"
        ).order_by("-transaction_date", "-created_at")[:20]
        
        # Pending approvals
        pending_approvals = LedgerTransaction.objects.filter(
            status="pending"
        ).select_related("site", "currency", "created_by").order_by("-created_at")
        
        # Site balances summary
        sites = LedgerSite.objects.filter(is_active=True)
        site_stats = []
        for site in sites:
            posted_txns = LedgerTransaction.objects.filter(site=site, status="posted")
            total_debit = posted_txns.aggregate(
                total=Sum("lines__debit_amount_base")
            )["total"] or Decimal("0")
            total_credit = posted_txns.aggregate(
                total=Sum("lines__credit_amount_base")
            )["total"] or Decimal("0")
            site_stats.append({
                "site": site,
                "transaction_count": posted_txns.count(),
                "total_debit": total_debit,
                "total_credit": total_credit,
                "balanced": total_debit == total_credit,
            })
        
        # Trial balance summary
        trial_balance = self.get_trial_balance()
        
        ctx.update({
            "recent_transactions": recent_transactions,
            "pending_approvals": pending_approvals,
            "site_stats": site_stats,
            "trial_balance": trial_balance,
            "total_sites": sites.count(),
            "total_accounts": LedgerAccount.objects.filter(is_active=True).count(),
            "total_currencies": LedgerCurrency.objects.filter(is_active=True).count(),
        })
        return ctx

    def get_trial_balance(self, site_code=None):
        """Compute trial balance by account type."""
        from django.db.models import Sum
        from decimal import Decimal
        
        lines = LedgerTransactionLine.objects.select_related(
            "account", "transaction__site"
        ).filter(transaction__status="posted")
        
        if site_code:
            lines = lines.filter(transaction__site__code=site_code)
        
        result = lines.values("account__type").annotate(
            total_debit=Sum("debit_amount_base"),
            total_credit=Sum("credit_amount_base"),
        ).order_by("account__type")
        
        tb = {}
        grand_debit = Decimal("0")
        grand_credit = Decimal("0")
        for r in result:
            atype = r["account__type"]
            debit = r["total_debit"] or Decimal("0")
            credit = r["total_credit"] or Decimal("0")
            tb[atype] = {"debit": debit, "credit": credit}
            grand_debit += debit
            grand_credit += credit
        
        tb["grand_total"] = {
            "debit": grand_debit,
            "credit": grand_credit,
            "balanced": grand_debit == grand_credit,
        }
        return tb


class LedgerTransactionListView(AccountsOnlyMixin, ListView):
    """List all transactions with filters."""
    model = LedgerTransaction
    template_name = "accounts/ledger/transaction_list.html"
    context_object_name = "transactions"
    paginate_by = 50

    def get_queryset(self):
        qs = super().get_queryset().select_related(
            "site", "currency", "created_by", "posted_by"
        ).prefetch_related("lines__account")
        
        # Filters
        site_code = self.request.GET.get("site")
        if site_code:
            qs = qs.filter(site__code=site_code)
        
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        
        source = self.request.GET.get("source")
        if source:
            qs = qs.filter(source=source)
        
        start_date = self.request.GET.get("start_date")
        if start_date:
            qs = qs.filter(transaction_date__gte=start_date)
        
        end_date = self.request.GET.get("end_date")
        if end_date:
            qs = qs.filter(transaction_date__lte=end_date)
        
        search = self.request.GET.get("search")
        if search:
            qs = qs.filter(
                Q(reference__icontains=search) |
                Q(description__icontains=search) |
                Q(external_reference__icontains=search)
            )
        
        return qs.order_by("-transaction_date", "-reference")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["sites"] = LedgerSite.objects.filter(is_active=True).order_by("code")
        ctx["status_choices"] = LedgerTransaction.STATUS_CHOICES
        ctx["source_choices"] = LedgerTransaction.SOURCE_CHOICES
        ctx["filters"] = {
            "site": self.request.GET.get("site", ""),
            "status": self.request.GET.get("status", ""),
            "source": self.request.GET.get("source", ""),
            "start_date": self.request.GET.get("start_date", ""),
            "end_date": self.request.GET.get("end_date", ""),
            "search": self.request.GET.get("search", ""),
        }
        return ctx


class LedgerTransactionDetailView(AccountsOnlyMixin, DetailView):
    """View a single transaction with all lines and approvals."""
    model = LedgerTransaction
    template_name = "accounts/ledger/transaction_detail.html"
    context_object_name = "transaction"

    def get_queryset(self):
        return super().get_queryset().select_related(
            "site", "currency", "created_by", "submitted_by", "posted_by", "voided_by", "reversing_entry"
        ).prefetch_related(
            "lines__account", "lines__site", "lines__currency",
            "approvals__user"
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        transaction = self.object
        ctx["lines"] = transaction.lines.select_related("account", "site", "currency").order_by("line_number")
        ctx["approvals"] = transaction.approvals.select_related("user").order_by("created_at")
        ctx["is_reversal"] = transaction.reversing_entry_id is not None
        if ctx["is_reversal"]:
            ctx["original"] = LedgerTransaction.objects.filter(
                id=transaction.reversing_entry_id
            ).select_related("site", "currency").first()
        return ctx


class LedgerSiteListView(AccountsOnlyMixin, ListView):
    """List all sites."""
    model = LedgerSite
    template_name = "accounts/ledger/site_list.html"
    context_object_name = "sites"
    paginate_by = 50

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.GET.get("search")
        if search:
            qs = qs.filter(
                Q(code__icontains=search) |
                Q(name__icontains=search) |
                Q(city__icontains=search) |
                Q(country__icontains=search)
            )
        return qs.order_by("code")


class LedgerSiteDetailView(AccountsOnlyMixin, DetailView):
    """Site dashboard with transactions and balances."""
    model = LedgerSite
    template_name = "accounts/ledger/site_detail.html"
    context_object_name = "site"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        site = self.object
        
        # Transactions for this site
        transactions = LedgerTransaction.objects.filter(site=site).select_related(
            "currency", "created_by"
        ).order_by("-transaction_date")[:50]
        
        # Account balances for this site
        balances = LedgerTransactionLine.objects.filter(
            transaction__site=site,
            transaction__status="posted"
        ).values(
            "account__code", "account__name", "account__type"
        ).annotate(
            balance=Sum("debit_amount_base") - Sum("credit_amount_base"),
            transaction_count=Count("transaction", distinct=True)
        ).order_by("account__code")
        
        # Trial balance for this site
        trial_balance = {}
        grand_debit = Decimal("0")
        grand_credit = Decimal("0")
        for bal in balances:
            atype = bal["account__type"]
            debit = LedgerTransactionLine.objects.filter(
                transaction__site=site,
                transaction__status="posted",
                account__type=atype
            ).aggregate(total=Sum("debit_amount_base"))["total"] or Decimal("0")
            credit = LedgerTransactionLine.objects.filter(
                transaction__site=site,
                transaction__status="posted",
                account__type=atype
            ).aggregate(total=Sum("credit_amount_base"))["total"] or Decimal("0")
            if atype not in trial_balance:
                trial_balance[atype] = {"debit": Decimal("0"), "credit": Decimal("0")}
            trial_balance[atype]["debit"] += debit
            trial_balance[atype]["credit"] += credit
            grand_debit += debit
            grand_credit += credit
        
        trial_balance["grand_total"] = {
            "debit": grand_debit,
            "credit": grand_credit,
            "balanced": grand_debit == grand_credit,
        }
        
        ctx.update({
            "transactions": transactions,
            "balances": balances,
            "trial_balance": trial_balance,
        })
        return ctx


class LedgerAccountListView(AccountsOnlyMixin, ListView):
    """List all accounts (chart of accounts)."""
    model = LedgerAccount
    template_name = "accounts/ledger/account_list.html"
    context_object_name = "accounts"
    paginate_by = 100

    def get_queryset(self):
        qs = super().get_queryset().filter(is_active=True)
        search = self.request.GET.get("search")
        if search:
            qs = qs.filter(
                Q(code__icontains=search) |
                Q(name__icontains=search)
            )
        return qs.order_by("code")


class LedgerCurrencyListView(AccountsOnlyMixin, ListView):
    """List all currencies."""
    model = LedgerCurrency
    template_name = "accounts/ledger/currency_list.html"
    context_object_name = "currencies"

    def get_queryset(self):
        return super().get_queryset().filter(is_active=True).order_by("code")


class LedgerTrialBalanceView(AccountsOnlyMixin, TemplateView):
    """Trial balance report."""
    template_name = "accounts/ledger/trial_balance.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        site_code = self.request.GET.get("site")
        
        # Get trial balance
        lines = LedgerTransactionLine.objects.select_related(
            "account", "transaction__site"
        ).filter(transaction__status="posted")
        
        if site_code:
            lines = lines.filter(transaction__site__code=site_code)
        
        result = lines.values("account__code", "account__name", "account__type").annotate(
            total_debit=Sum("debit_amount_base"),
            total_credit=Sum("credit_amount_base"),
        ).order_by("account__code")
        
        # Group by account type
        by_type = {}
        grand_debit = Decimal("0")
        grand_credit = Decimal("0")
        
        for r in result:
            atype = r["account__type"]
            debit = r["total_debit"] or Decimal("0")
            credit = r["total_credit"] or Decimal("0")
            
            if atype not in by_type:
                by_type[atype] = {
                    "accounts": [],
                    "total_debit": Decimal("0"),
                    "total_credit": Decimal("0"),
                }
            
            by_type[atype]["accounts"].append({
                "code": r["account__code"],
                "name": r["account__name"],
                "debit": debit,
                "credit": credit,
            })
            by_type[atype]["total_debit"] += debit
            by_type[atype]["total_credit"] += credit
            grand_debit += debit
            grand_credit += credit
        
        ctx.update({
            "trial_balance": by_type,
            "grand_total": {
                "debit": grand_debit,
                "credit": grand_credit,
                "balanced": grand_debit == grand_credit,
            },
            "sites": LedgerSite.objects.filter(is_active=True).order_by("code"),
            "selected_site": site_code,
        })
        return ctx


class LedgerBalancesView(AccountsOnlyMixin, TemplateView):
    """Site balances report."""
    template_name = "accounts/ledger/balances.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        site_code = self.request.GET.get("site")
        
        sites = LedgerSite.objects.filter(is_active=True)
        if site_code:
            sites = sites.filter(code=site_code)
        
        all_balances = []
        for site in sites:
            balances = LedgerTransactionLine.objects.filter(
                transaction__site=site,
                transaction__status="posted"
            ).values(
                "account__code", "account__name", "account__type"
            ).annotate(
                balance=Sum("debit_amount_base") - Sum("credit_amount_base"),
                transaction_count=Count("transaction", distinct=True)
            ).order_by("account__code")
            
            for bal in balances:
                all_balances.append({
                    "site_code": site.code,
                    "site_name": site.name,
                    "account_code": bal["account__code"],
                    "account_name": bal["account__name"],
                    "account_type": bal["account__type"],
                    "balance": bal["balance"] or Decimal("0"),
                    "transaction_count": bal["transaction_count"],
                })
        
        ctx.update({
            "balances": all_balances,
            "sites": LedgerSite.objects.filter(is_active=True).order_by("code"),
            "selected_site": site_code,
        })
        return ctx


class LedgerAuditTrailView(AccountsOnlyMixin, TemplateView):
    """Audit trail for all transactions."""
    template_name = "accounts/ledger/audit_trail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        reference = self.request.GET.get("reference")
        
        approvals = LedgerTransactionApproval.objects.select_related(
            "transaction__site", "transaction__currency", "user"
        ).order_by("-created_at")
        
        if reference:
            approvals = approvals.filter(transaction__reference=reference)
        
        approvals = approvals[:100]
        
        ctx.update({
            "approvals": approvals,
            "reference": reference,
        })
        return ctx


class LedgerReversingEntriesView(AccountsOnlyMixin, ListView):
    """List all reversing entries (voided transactions)."""
    model = LedgerTransaction
    template_name = "accounts/ledger/reversing_entries.html"
    context_object_name = "reversals"
    paginate_by = 50

    def get_queryset(self):
        return super().get_queryset().filter(
            status="voided"
        ).select_related(
            "site", "currency", "reversing_entry__site", "reversing_entry__currency"
        ).order_by("-voided_at")


class LedgerWebhookLogView(AccountsOnlyMixin, ListView):
    """Payment webhook logs."""
    model = LedgerPaymentWebhook
    template_name = "accounts/ledger/webhook_logs.html"
    context_object_name = "webhooks"
    paginate_by = 50

    def get_queryset(self):
        return super().get_queryset().select_related(
            "processed_by", "transaction__site", "transaction__currency"
        ).order_by("-received_at")