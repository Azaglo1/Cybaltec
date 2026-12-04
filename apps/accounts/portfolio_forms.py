from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.utils import timezone

from .models import (
    PortfolioSnapshot,
    PortfolioStock,
    PortfolioTransaction,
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


# =====================================================================
# BILLING / INVOICING FORMS
# =====================================================================

class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = [
            "name", "email", "phone", "company", "address",
            "city", "country", "tax_id", "is_active",
        ]


class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = [
            "customer", "invoice_number", "status", "issue_date", "due_date",
            "currency", "tax_rate", "notes", "terms",
        ]
        widgets = {
            "issue_date": forms.DateInput(attrs={"type": "date"}),
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
            "terms": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_invoice_number(self):
        invoice_number = self.cleaned_data["invoice_number"].strip().upper()
        qs = Invoice.objects.filter(invoice_number__iexact=invoice_number)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("An invoice with this number already exists.")
        return invoice_number


class InvoiceLineForm(forms.ModelForm):
    class Meta:
        model = InvoiceLine
        fields = ["description", "quantity", "unit_price", "sort_order"]
        widgets = {
            "description": forms.TextInput(attrs={"placeholder": "Description"}),
        }


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["invoice", "amount", "method", "reference", "payment_date", "notes"]
        widgets = {
            "payment_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show invoices with balance due
        self.fields["invoice"].queryset = Invoice.objects.exclude(status__in=["paid", "cancelled"]).order_by("-issue_date")


# =====================================================================
# PAYROLL FORMS
# =====================================================================

class PayrollPeriodForm(forms.ModelForm):
    class Meta:
        model = PayrollPeriod
        fields = ["name", "period_type", "start_date", "end_date", "pay_date", "notes"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "pay_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("start_date")
        end = cleaned_data.get("end_date")
        pay_date = cleaned_data.get("pay_date")
        if start and end and start > end:
            self.add_error("end_date", "End date must be after start date.")
        if start and pay_date and pay_date < start:
            self.add_error("pay_date", "Pay date cannot be before period start.")
        return cleaned_data


class SalaryComponentForm(forms.ModelForm):
    class Meta:
        model = SalaryComponent
        fields = [
            "name", "component_type", "calculation_type", "default_amount",
            "percentage", "is_taxable", "is_active", "description", "sort_order",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 2}),
        }


class EmployeeSalaryForm(forms.ModelForm):
    class Meta:
        model = EmployeeSalary
        fields = [
            "employee", "effective_from", "effective_to", "basic_salary",
            "currency", "is_active", "notes",
        ]
        widgets = {
            "effective_from": forms.DateInput(attrs={"type": "date"}),
            "effective_to": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employee"].queryset = self.fields["employee"].queryset.filter(is_active=True)


class EmployeeSalaryComponentForm(forms.ModelForm):
    class Meta:
        model = EmployeeSalaryComponent
        fields = ["component", "amount", "is_active"]


class PayslipForm(forms.ModelForm):
    class Meta:
        model = Payslip
        fields = [
            "payroll_period", "employee", "salary_structure", "status",
            "days_worked", "notes",
        ]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employee"].queryset = self.fields["employee"].queryset.filter(is_active=True)


class PayslipLineForm(forms.ModelForm):
    class Meta:
        model = PayslipLine
        fields = ["component", "amount", "sort_order"]


class PayrollPaymentForm(forms.ModelForm):
    class Meta:
        model = PayrollPayment
        fields = ["payslip", "amount", "method", "reference", "payment_date"]
        widgets = {
            "payment_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show payslips that are generated but not fully paid
        self.fields["payslip"].queryset = Payslip.objects.filter(
            status__in=["generated", "draft"]
        ).select_related("employee", "payroll_period").order_by("-payroll_period__start_date")


# =====================================================================
# PORTFOLIO FORMS (existing)
# =====================================================================

class PortfolioStockForm(forms.ModelForm):
    class Meta:
        model = PortfolioStock
        fields = [
            "company_name",
            "ticker",
            "exchange",
            "currency",
            "current_price",
            "price_as_of",
        ]
        widgets = {
            "price_as_of": forms.DateInput(attrs={"type": "date"}),
        }

    def clean_ticker(self):
        return self.cleaned_data["ticker"].strip().upper()

    def clean_currency(self):
        currency = self.cleaned_data["currency"].strip().upper()
        if len(currency) != 3 or not currency.isalpha():
            raise ValidationError("Enter a three-letter currency code, such as GBP or USD.")
        return currency

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("current_price") is not None and not cleaned_data.get(
            "price_as_of"
        ):
            self.add_error("price_as_of", "Enter the date for this manually entered price.")
        return cleaned_data


class PortfolioPriceForm(forms.ModelForm):
    class Meta:
        model = PortfolioStock
        fields = ["current_price", "price_as_of"]
        widgets = {
            "price_as_of": forms.DateInput(attrs={"type": "date"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("current_price") is not None and not cleaned_data.get(
            "price_as_of"
        ):
            self.add_error("price_as_of", "Enter the date for this manually entered price.")
        return cleaned_data


class PortfolioTransactionForm(forms.ModelForm):
    class Meta:
        model = PortfolioTransaction
        fields = ["stock", "transaction_type", "quantity", "price_per_share", "transaction_date"]
        widgets = {
            "transaction_date": forms.DateInput(attrs={"type": "date"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        stock = cleaned_data.get("stock")
        transaction_type = cleaned_data.get("transaction_type")
        quantity = cleaned_data.get("quantity")
        transaction_date = cleaned_data.get("transaction_date")

        if (
            stock
            and transaction_type == PortfolioTransaction.SELL
            and quantity is not None
            and transaction_date
        ):
            prior_transactions = PortfolioTransaction.objects.filter(stock=stock)
            prior_transactions = prior_transactions.filter(
                transaction_date__lte=transaction_date
            )
            bought = prior_transactions.filter(
                transaction_type=PortfolioTransaction.BUY
            ).aggregate(total=Sum("quantity"))["total"] or Decimal("0")
            sold = prior_transactions.filter(
                transaction_type=PortfolioTransaction.SELL
            ).aggregate(total=Sum("quantity"))["total"] or Decimal("0")
            if quantity > bought - sold:
                self.add_error(
                    "quantity",
                    f"Only {bought - sold} shares are recorded as available to sell.",
                )
        return cleaned_data


class PortfolioSnapshotForm(forms.ModelForm):
    class Meta:
        model = PortfolioSnapshot
        fields = ["month", "value_gbp", "monthly_change_percent", "note"]
        widgets = {
            "month": forms.DateInput(attrs={"type": "date"}),
        }

    def clean_month(self):
        month = self.cleaned_data["month"]
        if month.day != 1:
            raise ValidationError("Choose the first day of the month this snapshot represents.")
        if month > timezone.localdate().replace(day=1):
            raise ValidationError("A portfolio snapshot cannot be dated in a future month.")
        return month
