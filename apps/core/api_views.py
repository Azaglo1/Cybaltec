"""Read-only JSON API for the public (main) site.

Used by external portals to view bookings, payments and other public-site
records. Authentication is a single shared API key (``CYB_MAIN_API_KEY``)
sent as ``X-API-Key`` or ``Authorization: Bearer <key>`` -- never a staff
login, so this grants no access to the staff portal or Django admin.
All endpoints are GET-only. Disabled (503) when no key is configured.
"""

import re
from datetime import timedelta
from decimal import Decimal
from functools import wraps
from secrets import compare_digest

from django.conf import settings
from django.db.models import DecimalField, F, Sum
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods


def main_api_key_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        expected = getattr(settings, "CYB_MAIN_API_KEY", "") or ""
        if not expected:
            return JsonResponse({"error": "api_disabled"}, status=503)
        provided = request.headers.get("X-API-Key", "")
        if not provided:
            auth = request.headers.get("Authorization", "")
            if auth.lower().startswith("bearer "):
                provided = auth[7:].strip()
        if not provided or not compare_digest(provided, expected):
            return JsonResponse({"error": "unauthorized"}, status=401)
        return view(request, *args, **kwargs)

    return wrapped


def _page(request, queryset, serializer):
    try:
        limit = int(request.GET.get("limit", 50))
    except ValueError:
        limit = 50
    try:
        offset = int(request.GET.get("offset", 0))
    except ValueError:
        offset = 0
    limit = max(1, min(limit, 200))
    offset = max(0, offset)
    total = queryset.count()
    rows = list(queryset[offset:offset + limit])
    return JsonResponse({"count": total, "results": [serializer(r) for r in rows]})


def _iso(value):
    return value.isoformat() if value is not None and hasattr(value, "isoformat") else value


def _dec(value):
    return str(value) if value is not None else None


@main_api_key_required
@require_http_methods(["GET"])
def bookings_api(request):
    """Public /book/ submissions (stored as 'Service request:' tasks)."""
    from apps.tasks.models import Task

    qs = (
        Task.objects.filter(title__startswith="Service request:")
        .select_related("assigned_to", "department", "approved_by")
        .order_by("-created_at")
    )
    status = request.GET.get("status", "").strip()
    if status:
        qs = qs.filter(status=status)
    approved = request.GET.get("approved", "").strip().lower()
    if approved in ("true", "1"):
        qs = qs.filter(approved=True)
    elif approved in ("false", "0"):
        qs = qs.filter(approved=False, declined=False)

    def serialize(task):
        name = email = ""
        details = task.description or ""
        m = re.search(r"^From:\s*(.*?)\s*<([^>]*)>", details, re.MULTILINE)
        if m:
            name, email = m.group(1).strip(), m.group(2).strip()
            details = (details[:m.start()] + details[m.end():]).strip(" \n")
        return {
            "id": task.id,
            "service": task.title.removeprefix("Service request:").strip(),
            "name": name,
            "email": email,
            "details": details,
            "status": task.status,
            "priority": task.priority,
            "approved": task.approved,
            "declined": task.declined,
            "decline_reason": task.decline_reason,
            "department": task.department.name if task.department else None,
            "assigned_to": task.assigned_to.username if task.assigned_to else None,
            "approved_by": task.approved_by.username if task.approved_by else None,
            "due_date": _iso(task.due_date),
            "created_at": _iso(task.created_at),
        }

    return _page(request, qs, serialize)


@main_api_key_required
@require_http_methods(["GET"])
def payments_api(request):
    """Invoice payments recorded against customers (read-only)."""
    from apps.accounts.models import Payment

    qs = (
        Payment.objects.select_related("invoice__customer", "recorded_by")
        .order_by("-payment_date", "-created_at")
    )
    method = request.GET.get("method", "").strip()
    if method:
        qs = qs.filter(method=method)
    since = request.GET.get("since", "").strip()
    if since:
        try:
            from datetime import date

            qs = qs.filter(payment_date__gte=date.fromisoformat(since))
        except ValueError:
            return JsonResponse({"error": "since must be YYYY-MM-DD"}, status=400)

    def serialize(p):
        return {
            "id": p.id,
            "amount": _dec(p.amount),
            "currency": p.invoice.currency,
            "method": p.method,
            "reference": p.reference,
            "payment_date": _iso(p.payment_date),
            "notes": p.notes,
            "invoice_number": p.invoice.invoice_number,
            "invoice_status": p.invoice.status,
            "customer_name": p.invoice.customer.name,
            "customer_email": p.invoice.customer.email,
            "recorded_by": p.recorded_by.username if p.recorded_by else None,
            "created_at": _iso(p.created_at),
        }

    return _page(request, qs, serialize)


@main_api_key_required
@require_http_methods(["GET"])
def invoices_api(request):
    from apps.accounts.models import Invoice

    qs = (
        Invoice.objects.select_related("customer", "created_by")
        .order_by("-issue_date", "-invoice_number")
    )
    status = request.GET.get("status", "").strip()
    if status:
        qs = qs.filter(status=status)

    def serialize(inv):
        return {
            "id": inv.id,
            "invoice_number": inv.invoice_number,
            "status": inv.status,
            "currency": inv.currency,
            "total": _dec(inv.total),
            "amount_paid": _dec(inv.amount_paid),
            "balance_due": _dec(inv.balance_due),
            "issue_date": _iso(inv.issue_date),
            "due_date": _iso(inv.due_date),
            "paid_at": _iso(inv.paid_at),
            "customer_name": inv.customer.name,
            "customer_email": inv.customer.email,
            "created_by": inv.created_by.username if inv.created_by else None,
            "created_at": _iso(inv.created_at),
        }

    return _page(request, qs, serialize)


@main_api_key_required
@require_http_methods(["GET"])
def customers_api(request):
    from apps.accounts.models import Customer

    qs = Customer.objects.order_by("-created_at")

    def serialize(c):
        return {
            "id": c.id,
            "name": c.name,
            "email": c.email,
            "phone": c.phone,
            "company": c.company,
            "city": c.city,
            "country": c.country,
            "is_active": c.is_active,
            "created_at": _iso(c.created_at),
        }

    return _page(request, qs, serialize)


@main_api_key_required
@require_http_methods(["GET"])
def inquiries_api(request):
    """Product enquiries submitted from the public website."""
    from .models import Inquiry

    qs = Inquiry.objects.order_by("-created_at")
    if request.GET.get("replied", "").strip().lower() in ("true", "1"):
        qs = qs.filter(is_replied=True)
    elif request.GET.get("replied", "").strip().lower() in ("false", "0"):
        qs = qs.filter(is_replied=False)

    def serialize(i):
        return {
            "id": i.id,
            "product_slug": i.product_slug,
            "name": i.name,
            "email": i.email,
            "company": i.company,
            "phone": i.phone,
            "message": i.message,
            "is_replied": i.is_replied,
            "created_at": _iso(i.created_at),
        }

    return _page(request, qs, serialize)


@main_api_key_required
@require_http_methods(["GET"])
def summary_api(request):
    from apps.accounts.models import Customer, Invoice, Payment
    from apps.tasks.models import Task

    from .models import Inquiry

    bookings = Task.objects.filter(title__startswith="Service request:")
    since = timezone.localdate() - timedelta(days=30)
    recent_payments = Payment.objects.filter(payment_date__gte=since)
    outstanding = (
        Invoice.objects.exclude(status__in=["paid", "cancelled"])
        .filter(total__gt=F("amount_paid"))
        .aggregate(
            value=Coalesce(
                Sum(F("total") - F("amount_paid")),
                Decimal("0"),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            )
        )["value"]
    )
    return JsonResponse(
        {
            "ok": True,
            "bookings_total": bookings.count(),
            "bookings_pending_approval": bookings.filter(
                approved=False, declined=False
            ).count(),
            "payments_count_30d": recent_payments.count(),
            "payments_amount_30d": _dec(
                recent_payments.aggregate(
                    v=Coalesce(
                        Sum("amount"),
                        Decimal("0"),
                        output_field=DecimalField(max_digits=14, decimal_places=2),
                    )
                )["v"]
            ),
            "invoices_outstanding_total": _dec(outstanding),
            "inquiries_unreplied": Inquiry.objects.filter(is_replied=False).count(),
            "customers_total": Customer.objects.count(),
        }
    )
