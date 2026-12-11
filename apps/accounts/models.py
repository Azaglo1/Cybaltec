from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator
from decimal import Decimal


class Role(models.Model):
    """Access role within the organisation (e.g. Admin, Manager, Staff)."""

    name = models.CharField(max_length=50, unique=True)
    display_name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    is_privileged = models.BooleanField(default=False)
    is_system = models.BooleanField(default=False, help_text="System roles cannot be deleted")
    created_at = models.DateTimeField(auto_now_add=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, null=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.display_name or self.name

    def has_permission(self, codename, app_label):
        """Check if this role has a specific permission."""
        return self.core_permissions.filter(
            permission__codename=codename,
            permission__content_type__app_label=app_label
        ).exists()


class User(AbstractUser):
    """Custom user with an organisation role and contact metadata."""

    role = models.ForeignKey(
        Role, null=True, blank=True, on_delete=models.SET_NULL, related_name="users"
    )
    phone = models.CharField(max_length=30, blank=True)
    country = models.CharField(max_length=100, default="Ghana", blank=True)
    is_staff_member = models.BooleanField(
        default=False, help_text="Counts as an active staff member of the company."
    )
    must_change_password = models.BooleanField(
        default=False,
        help_text="Require a password change after signing in with a temporary password.",
    )
    temporary_password_issued = models.BooleanField(
        default=False,
        help_text="Indicates that a temporary password has already been emailed.",
    )

    def __str__(self):
        return self.get_full_name() or self.username


class StaffSession(models.Model):
    """A single staff login session, used for disclosed activity auditing.

    A     session is opened automatically on the first tracked request after a
    staff member signs in and is closed on logout. The staff member is shown a
    disclosure notice before signing in and must provide a check-in photo after
    acknowledging its storage. A summary of the in-app activity is emailed to
    the administrator when the session ends.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="staff_sessions",
    )
    session_key = models.CharField(max_length=64, db_index=True)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=400, blank=True)
    consent = models.BooleanField(
        default=False, help_text="Staff acknowledged the activity/ photo disclosure."
    )
    checked_in = models.BooleanField(
        default=False, help_text="Staff completed the check-in step before the dashboard."
    )
    checkin_photo = models.ImageField(
        upload_to="staff_checkin/", null=True, blank=True
    )

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.user} session @ {self.started_at:%Y-%m-%d %H:%M}"

    @property
    def is_open(self):
        return self.ended_at is None

    def duration_seconds(self):
        end = self.ended_at or timezone.now()
        return max(int((end - self.started_at).total_seconds()), 0)


class SupportTicket(models.Model):
    """IT support ticket submitted by a staff member."""

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]

    STATUS_CHOICES = [
        ("open", "Open"),
        ("in_progress", "In Progress"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="support_tickets",
    )
    subject = models.CharField(max_length=200)
    description = models.TextField()
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default="medium")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="open")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.subject} — {self.user}"


class StaffActivity(models.Model):
    """A single in-app action performed during a :class:`StaffSession`."""

    session = models.ForeignKey(
        StaffSession, on_delete=models.CASCADE, related_name="activities"
    )
    timestamp = models.DateTimeField(default=timezone.now)
    method = models.CharField(max_length=8)
    path = models.CharField(max_length=300)
    status_code = models.PositiveSmallIntegerField(default=0)
    note = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["timestamp"]

    def __str__(self):
        return f"{self.method} {self.path} ({self.status_code})"


# =====================================================================
# BILLING / INVOICING
# =====================================================================

class Customer(models.Model):
    """Customer from the main website or manual entry."""

    name = models.CharField(max_length=200)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    company = models.CharField(max_length=200, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, default="Ghana")
    tax_id = models.CharField(max_length=50, blank=True, help_text="TIN/VAT number")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.email})"


class Invoice(models.Model):
    """Invoice issued to a customer."""

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("sent", "Sent"),
        ("paid", "Paid"),
        ("overdue", "Overdue"),
        ("cancelled", "Cancelled"),
    ]

    invoice_number = models.CharField(max_length=30, unique=True)
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name="invoices"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    currency = models.CharField(max_length=3, default="GHS")
    subtotal = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))]
    )
    tax_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0.00"),
        help_text="Percentage (e.g. 12.50 for 12.5%)"
    )
    tax_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    total = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))]
    )
    amount_paid = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    notes = models.TextField(blank=True)
    terms = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="invoices_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-issue_date", "-invoice_number"]

    def __str__(self):
        return f"Invoice {self.invoice_number} — {self.customer.name}"

    @property
    def balance_due(self):
        return self.total - self.amount_paid

    @property
    def is_overdue(self):
        if self.status in ("paid", "cancelled"):
            return False
        return timezone.localdate() > self.due_date


class InvoiceLine(models.Model):
    """Line item on an invoice."""

    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name="lines"
    )
    description = models.CharField(max_length=300)
    quantity = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("1.00"),
        validators=[MinValueValidator(Decimal("0.01"))]
    )
    unit_price = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))]
    )
    line_total = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"{self.invoice.invoice_number} — {self.description}"

    def save(self, *args, **kwargs):
        self.line_total = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class Payment(models.Model):
    """Payment received against an invoice."""

    METHOD_CHOICES = [
        ("cash", "Cash"),
        ("bank_transfer", "Bank Transfer"),
        ("mobile_money", "Mobile Money"),
        ("card", "Card"),
        ("cheque", "Cheque"),
        ("other", "Other"),
    ]

    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name="payments"
    )
    amount = models.DecimalField(
        max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    method = models.CharField(max_length=20, choices=METHOD_CHOICES)
    reference = models.CharField(max_length=100, blank=True)
    payment_date = models.DateField(default=timezone.localdate)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="payments_recorded",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date", "-created_at"]

    def __str__(self):
        return f"Payment {self.amount} {self.invoice.currency} for {self.invoice.invoice_number}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Update invoice amount_paid
        self.invoice.amount_paid = sum(p.amount for p in self.invoice.payments.all())
        if self.invoice.amount_paid >= self.invoice.total:
            self.invoice.status = "paid"
            self.invoice.paid_at = timezone.now()
        elif self.invoice.amount_paid > 0:
            self.invoice.status = "sent"  # partial payment
        self.invoice.save(update_fields=["amount_paid", "status", "paid_at"])


# =====================================================================
# PAYROLL
# =====================================================================

class PayrollPeriod(models.Model):
    """A payroll period (e.g., monthly)."""

    PERIOD_TYPES = [
        ("monthly", "Monthly"),
        ("biweekly", "Bi-weekly"),
        ("weekly", "Weekly"),
    ]

    name = models.CharField(max_length=50, help_text="e.g., December 2026")
    period_type = models.CharField(max_length=20, choices=PERIOD_TYPES, default="monthly")
    start_date = models.DateField()
    end_date = models.DateField()
    pay_date = models.DateField()
    is_processed = models.BooleanField(default=False)
    is_closed = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="payroll_periods_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(fields=["start_date", "end_date", "period_type"], name="unique_payroll_period")
        ]

    def __str__(self):
        return f"{self.name} ({self.start_date} to {self.end_date})"

    @property
    def duration_days(self):
        return (self.end_date - self.start_date).days + 1

    @property
    def status(self):
        if self.is_closed:
            return "closed"
        elif self.is_processed:
            return "processed"
        return "draft"

    @property
    def total_net_pay(self):
        from decimal import Decimal
        return self.payslips.aggregate(total=models.Sum("net_pay"))["total"] or Decimal("0")

    @property
    def currency(self):
        first_payslip = self.payslips.first()
        return first_payslip.currency if first_payslip else "GHS"


class SalaryComponent(models.Model):
    """A component of salary (basic, allowance, deduction, etc.)."""

    COMPONENT_TYPES = [
        ("earning", "Earning"),
        ("deduction", "Deduction"),
    ]

    CALCULATION_TYPES = [
        ("fixed", "Fixed Amount"),
        ("percentage", "Percentage of Basic"),
        ("per_day", "Per Day"),
        ("per_hour", "Per Hour"),
    ]

    name = models.CharField(max_length=100)
    component_type = models.CharField(max_length=20, choices=COMPONENT_TYPES)
    calculation_type = models.CharField(max_length=20, choices=CALCULATION_TYPES, default="fixed")
    default_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0.00"),
        help_text="Used when calculation_type is 'percentage'"
    )
    is_taxable = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    description = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["component_type", "sort_order", "name"]

    def __str__(self):
        return f"{self.name} ({self.get_component_type_display()})"


class EmployeeSalary(models.Model):
    """Employee's salary structure for a period."""

    employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="salary_structures",
    )
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    basic_salary = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.00"))]
    )
    currency = models.CharField(max_length=3, default="GHS")
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="salary_structures_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-effective_from"]

    def __str__(self):
        return f"{self.employee} — {self.basic_salary} {self.currency} from {self.effective_from}"


class EmployeeSalaryComponent(models.Model):
    """Specific component values for an employee's salary."""

    salary = models.ForeignKey(
        EmployeeSalary, on_delete=models.CASCADE, related_name="components"
    )
    component = models.ForeignKey(
        SalaryComponent, on_delete=models.PROTECT, related_name="employee_values"
    )
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ["salary", "component"]

    def __str__(self):
        return f"{self.salary.employee} — {self.component.name}: {self.amount}"


class Payslip(models.Model):
    """Generated payslip for an employee for a payroll period."""

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("generated", "Generated"),
        ("paid", "Paid"),
    ]

    payroll_period = models.ForeignKey(
        PayrollPeriod, on_delete=models.PROTECT, related_name="payslips"
    )
    employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="payslips",
    )
    salary_structure = models.ForeignKey(
        EmployeeSalary, on_delete=models.PROTECT, related_name="payslips"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    basic_salary = models.DecimalField(max_digits=12, decimal_places=2)
    total_earnings = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_deductions = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    net_pay = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    days_worked = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="GHS")
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="payslips_generated",
        null=True, blank=True,
    )
    generated_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-payroll_period__start_date", "employee__employee_id"]
        unique_together = ["payroll_period", "employee"]

    def __str__(self):
        return f"Payslip {self.employee} — {self.payroll_period.name}"

    @property
    def paid_amount(self):
        from decimal import Decimal
        return self.payments.aggregate(total=models.Sum("amount"))["total"] or Decimal("0")

    @property
    def balance_due(self):
        return self.net_pay - self.paid_amount


class PayslipLine(models.Model):
    """Line item on a payslip."""

    payslip = models.ForeignKey(
        Payslip, on_delete=models.CASCADE, related_name="lines"
    )
    component = models.ForeignKey(
        SalaryComponent, on_delete=models.PROTECT, related_name="payslip_lines"
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"{self.payslip} — {self.component.name}: {self.amount}"


class PayrollPayment(models.Model):
    """Payment record for payroll (bank transfer, cash, etc.)."""

    METHOD_CHOICES = [
        ("bank_transfer", "Bank Transfer"),
        ("cash", "Cash"),
        ("mobile_money", "Mobile Money"),
        ("cheque", "Cheque"),
    ]

    payslip = models.ForeignKey(
        Payslip, on_delete=models.CASCADE, related_name="payments"
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES)
    reference = models.CharField(max_length=100, blank=True)
    payment_date = models.DateField(default=timezone.localdate)
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="payroll_payments_processed",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date"]

    def __str__(self):
        return f"Payroll payment {self.amount} for {self.payslip}"


# =====================================================================
# PORTFOLIO (existing)
# =====================================================================

class PortfolioStock(models.Model):
    """A manually tracked company/security in the Accounts portfolio."""

    company_name = models.CharField(max_length=160)
    ticker = models.CharField(max_length=20, unique=True)
    exchange = models.CharField(max_length=80, blank=True)
    currency = models.CharField(max_length=3, default="GBP")
    current_price = models.DecimalField(
        max_digits=16, decimal_places=4, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    price_as_of = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["company_name"]

    def __str__(self):
        return f"{self.company_name} ({self.ticker})"


class PortfolioTransaction(models.Model):
    """A manually recorded portfolio entry; it does not place a trade."""

    BUY = "buy"
    SELL = "sell"
    TRANSACTION_TYPES = [(BUY, "Buy"), (SELL, "Sell")]

    stock = models.ForeignKey(
        PortfolioStock, on_delete=models.PROTECT, related_name="transactions"
    )
    transaction_type = models.CharField(max_length=4, choices=TRANSACTION_TYPES)
    quantity = models.DecimalField(
        max_digits=16, decimal_places=4, validators=[MinValueValidator(0.0001)]
    )
    price_per_share = models.DecimalField(
        max_digits=16, decimal_places=4, validators=[MinValueValidator(0.0001)]
    )
    transaction_date = models.DateField(default=timezone.localdate)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="portfolio_transactions",
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-transaction_date", "-recorded_at"]

    def __str__(self):
        return f"{self.get_transaction_type_display()} {self.quantity} {self.stock.ticker}"


class PortfolioSnapshot(models.Model):
    """A manually entered monthly portfolio value and performance figure."""

    month = models.DateField(unique=True)
    value_gbp = models.DecimalField(
        max_digits=16, decimal_places=2, validators=[MinValueValidator(0)]
    )
    monthly_change_percent = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )
    note = models.CharField(max_length=240, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="portfolio_snapshots",
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-month"]

    def __str__(self):
        return f"Portfolio snapshot for {self.month:%Y-%m}"


# =====================================================================
# TRANSACTION LEDGER (from database acc Flask app)
# =====================================================================

class LedgerSite(models.Model):
    """Site/location for multi-site accounting."""
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=200)
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    country = models.CharField(max_length=100, blank=True, null=True)
    currency_code = models.CharField(max_length=3, default="USD")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, null=True)

    class Meta:
        managed = False
        db_table = "sites"
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class LedgerAccount(models.Model):
    """Chart of accounts."""
    ACCOUNT_TYPES = [
        ("asset", "Asset"),
        ("liability", "Liability"),
        ("equity", "Equity"),
        ("revenue", "Revenue"),
        ("expense", "Expense"),
    ]

    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=200)
    type = models.CharField(max_length=20, choices=ACCOUNT_TYPES)
    parent = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, db_column="parent_id", related_name="children")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    class Meta:
        managed = False
        db_table = "accounts"
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class LedgerCurrency(models.Model):
    """Currency with exchange rates."""
    code = models.CharField(max_length=3, unique=True)
    name = models.CharField(max_length=100)
    symbol = models.CharField(max_length=10)
    is_base = models.BooleanField(default=False)
    exchange_rate_to_base = models.DecimalField(max_digits=16, decimal_places=8, default=1.0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    class Meta:
        managed = False
        db_table = "currencies"
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class LedgerUser(models.Model):
    """Users in the ledger system."""
    ROLE_CHOICES = [
        ("accountant", "Accountant"),
        ("manager", "Manager"),
        ("admin", "Admin"),
        ("auditor", "Auditor"),
        ("viewer", "Viewer"),
    ]

    username = models.CharField(max_length=150, unique=True)
    password_hash = models.CharField(max_length=255)
    full_name = models.CharField(max_length=200)
    email = models.EmailField(blank=True, null=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    class Meta:
        managed = False
        db_table = "users"
        ordering = ["username"]

    def __str__(self):
        return f"{self.username} ({self.full_name})"


class LedgerTransaction(models.Model):
    """Financial transactions."""
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("pending", "Pending"),
        ("posted", "Posted"),
        ("voided", "Voided"),
    ]
    SOURCE_CHOICES = [
        ("manual", "Manual"),
        ("webhook", "Webhook"),
        ("api", "API"),
        ("reverse", "Reverse"),
    ]

    reference = models.CharField(max_length=100, unique=True)
    transaction_date = models.DateField()
    site = models.ForeignKey(LedgerSite, on_delete=models.PROTECT, db_column="site_id", related_name="transactions")
    currency = models.ForeignKey(LedgerCurrency, on_delete=models.PROTECT, db_column="currency_id", related_name="transactions")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default="manual")
    description = models.TextField(blank=True, null=True)
    external_reference = models.CharField(max_length=100, blank=True, null=True)
    created_by = models.ForeignKey(LedgerUser, on_delete=models.PROTECT, db_column="created_by", related_name="transactions_created")
    created_at = models.DateTimeField(auto_now_add=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(LedgerUser, on_delete=models.PROTECT, null=True, blank=True, db_column="submitted_by", related_name="transactions_submitted")
    posted_at = models.DateTimeField(null=True, blank=True)
    posted_by = models.ForeignKey(LedgerUser, on_delete=models.PROTECT, null=True, blank=True, db_column="posted_by", related_name="transactions_posted")
    voided_at = models.DateTimeField(null=True, blank=True)
    voided_by = models.ForeignKey(LedgerUser, on_delete=models.PROTECT, null=True, blank=True, db_column="voided_by", related_name="transactions_voided")
    reversing_entry = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, db_column="reversing_entry_id", related_name="reversed_by")

    class Meta:
        managed = False
        db_table = "transactions"
        ordering = ["-transaction_date", "-reference"]

    def __str__(self):
        return f"{self.reference} - {self.status}"


class LedgerTransactionLine(models.Model):
    """Line items for transactions."""
    transaction = models.ForeignKey(LedgerTransaction, on_delete=models.PROTECT, db_column="transaction_id", related_name="lines")
    line_number = models.PositiveIntegerField()
    site = models.ForeignKey(LedgerSite, on_delete=models.PROTECT, db_column="site_id", related_name="transaction_lines")
    account = models.ForeignKey(LedgerAccount, on_delete=models.PROTECT, db_column="account_id", related_name="transaction_lines")
    debit_amount = models.DecimalField(max_digits=16, decimal_places=4, default=0)
    credit_amount = models.DecimalField(max_digits=16, decimal_places=4, default=0)
    currency = models.ForeignKey(LedgerCurrency, on_delete=models.PROTECT, db_column="currency_id", related_name="transaction_lines")
    exchange_rate_to_base = models.DecimalField(max_digits=16, decimal_places=8, default=1.0)
    debit_amount_base = models.DecimalField(max_digits=16, decimal_places=4, default=0)
    credit_amount_base = models.DecimalField(max_digits=16, decimal_places=4, default=0)
    description = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = "transaction_lines"
        ordering = ["transaction", "line_number"]
        unique_together = ["transaction", "line_number"]

    def __str__(self):
        return f"{self.transaction.reference} - Line {self.line_number}"


class LedgerTransactionApproval(models.Model):
    """Audit trail for transaction approvals."""
    ACTION_CHOICES = [
        ("create", "Create"),
        ("submit", "Submit"),
        ("approve", "Approve"),
        ("reject", "Reject"),
        ("void", "Void"),
        ("reverse", "Reverse"),
    ]

    transaction = models.ForeignKey(LedgerTransaction, on_delete=models.PROTECT, db_column="transaction_id", related_name="approvals")
    user = models.ForeignKey(LedgerUser, on_delete=models.PROTECT, db_column="user_id", related_name="approvals")
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    comments = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    class Meta:
        managed = False
        db_table = "transaction_approvals"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.transaction.reference} - {self.action} by {self.user.username}"


class LedgerPaymentWebhook(models.Model):
    """Payment webhook logs."""
    gateway = models.CharField(max_length=50)
    event_type = models.CharField(max_length=100)
    payload = models.TextField()
    signature = models.TextField(blank=True, null=True)
    is_processed = models.BooleanField(default=False)
    processed_at = models.DateTimeField(null=True, blank=True)
    processed_by = models.ForeignKey(LedgerUser, on_delete=models.PROTECT, null=True, blank=True, db_column="processed_by", related_name="webhooks_processed")
    transaction = models.ForeignKey(LedgerTransaction, on_delete=models.PROTECT, null=True, blank=True, db_column="transaction_id", related_name="webhooks")
    received_at = models.DateTimeField(auto_now_add=True, null=True)

    class Meta:
        managed = False
        db_table = "payment_webhooks"
        ordering = ["-received_at"]

    def __str__(self):
        return f"{self.gateway} - {self.event_type} - {self.received_at}"


class LedgerPaymentGateway(models.Model):
    """Configured payment gateways."""
    name = models.CharField(max_length=50, unique=True)
    webhook_url = models.URLField(blank=True, null=True)
    secret_key = models.CharField(max_length=255, blank=True, null=True)
    public_key = models.CharField(max_length=255, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    class Meta:
        managed = False
        db_table = "payment_gateways"
        ordering = ["name"]

    def __str__(self):
        return self.name