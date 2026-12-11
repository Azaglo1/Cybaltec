#!/usr/bin/env python3
"""Flask web application for the Multi-Site Monetary Transaction Tracking System.

Features:
- Flask-Login authentication with RBAC
- Web dashboard with Bootstrap 5
- Payment webhook API (Stripe, Flutterwave, Paystack)
- Reversing entries instead of DELETE
- Per-site dashboards
- CSV/JSON export
- REST API for external integration
"""

from __future__ import annotations

import csv
import io
import json
import os
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import wraps
from werkzeug.security import check_password_hash, generate_password_hash

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, jsonify, session, make_response, abort
)
from flask_login import (
    LoginManager, login_user, logout_user, login_required,
    current_user, UserMixin, AnonymousUserMixin
)

from ledger import (
    TransactionLedger, LineItem, TransactionError, AuthorizationError,
    UserContext,
)

DB_PATH = "transactions.db"

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me-in-production")

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "warning"

class AnonymousAppUser(AnonymousUserMixin):
    def can(self, action: str) -> bool:
        return False


login_manager.anonymous_user = AnonymousAppUser


@app.context_processor
def inject_template_vars():
    """Inject common template variables."""
    vars = {"nav_sites": [], "pending": []}
    try:
        ledger = TransactionLedger(DB_PATH)
        vars["nav_sites"] = ledger.conn.execute(
            "SELECT code, name FROM sites WHERE is_active=1 ORDER BY code"
        ).fetchall()
        if current_user.is_authenticated and current_user.can("approve"):
            vars["pending"] = [None] * len(ledger.pending_approvals())
        ledger.close()
    except Exception:
        pass
    return vars


# ------------------------------------------------------------------
# Flask-Login user wrapper
# ------------------------------------------------------------------
class AppUser(UserMixin):
    def __init__(self, id, username, full_name, role):
        self.id = id
        self.username = username
        self.full_name = full_name
        self.role = role

    def can(self, action: str) -> bool:
        permissions = {
            "viewer": {"view"},
            "accountant": {"view", "create", "submit"},
            "manager": {"view", "create", "submit", "approve", "reports"},
            "admin": {"view", "create", "submit", "approve", "reject", "void", "reverse", "reports", "webhook", "audit"},
            "auditor": {"view", "reports", "audit"},
        }
        return action in permissions.get(self.role, set())


@login_manager.user_loader
def load_user(user_id):
    ledger = TransactionLedger(DB_PATH)
    try:
        row = ledger.conn.execute(
            "SELECT id, username, full_name, role FROM users WHERE id = ? AND is_active = 1",
            (user_id,),
        ).fetchone()
    finally:
        ledger.close()
    if row:
        return AppUser(row["id"], row["username"], row["full_name"], row["role"])
    return None


def get_ledger(user=None):
    uc = None
    if user is not None:
        uc = UserContext(user.id, user.username, user.full_name, user.role)
    return TransactionLedger(DB_PATH, uc)


def require_permission(action):
    """Decorator to check RBAC permission."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("login"))
            if not current_user.can(action):
                flash(
                    f"Access denied: {current_user.role} cannot {action}",
                    "error",
                )
                return redirect(url_for("index"))
            return f(*args, **kwargs)
        return decorated
    return decorator


def flash_error(msg):
    flash(msg, "error")


def flash_success(msg):
    flash(msg, "success")


# ------------------------------------------------------------------
# Authentication
# ------------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        ledger = TransactionLedger(DB_PATH)
        try:
            row = ledger.conn.execute(
                "SELECT id, username, full_name, role, password_hash FROM users WHERE username = ? AND is_active = 1",
                (username,),
            ).fetchone()
        finally:
            ledger.close()

        # Check password
        if row and check_password_hash(row["password_hash"], password):
            user = AppUser(row["id"], row["username"], row["full_name"], row["role"])
            login_user(user)
            flash_success(f"Welcome back, {user.full_name}!")
            next_page = request.args.get("next")
            return redirect(next_page or url_for("index"))
        else:
            flash_error("Invalid username or password")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash_success("Logged out successfully.")
    return redirect(url_for("login"))


# ------------------------------------------------------------------
# Dashboard
# ------------------------------------------------------------------
@app.route("/")
@login_required
@require_permission("view")
def index():
    ledger = get_ledger(current_user)
    try:
        txns = ledger.transaction_summary(limit=20)
        tb = ledger.trial_balance()
        pending = ledger.pending_approvals()
        sites = ledger.conn.execute(
            "SELECT code, name FROM sites WHERE is_active = 1 ORDER BY code"
        ).fetchall()
    finally:
        ledger.close()
    return render_template(
        "index.html",
        transactions=txns,
        trial_balance=tb,
        pending=pending,
        sites=sites,
    )


# ------------------------------------------------------------------
# Sites
# ------------------------------------------------------------------
@app.route("/sites")
@login_required
@require_permission("view")
def sites_list():
    ledger = get_ledger(current_user)
    try:
        rows = ledger.conn.execute(
            "SELECT * FROM sites ORDER BY code"
        ).fetchall()
    finally:
        ledger.close()
    return render_template("sites.html", sites=rows)


# ------------------------------------------------------------------
# Site Dashboard
# ------------------------------------------------------------------
@app.route("/site/<site_code>")
@login_required
@require_permission("view")
def site_dashboard(site_code):
    ledger = get_ledger(current_user)
    try:
        site = ledger.conn.execute(
            "SELECT * FROM sites WHERE code = ?", (site_code,)
        ).fetchone()
        if site is None:
            flash_error(f"Site {site_code} not found.")
            return redirect(url_for("index"))

        txns = ledger.transaction_summary(site_code=site_code, limit=50)
        balances = ledger.site_balances(site_code)
        tb = ledger.trial_balance(site_code)
    finally:
        ledger.close()
    return render_template(
        "site_dashboard.html",
        site=site,
        transactions=txns,
        balances=balances,
        trial_balance=tb,
    )


# ------------------------------------------------------------------
# Chart of Accounts
# ------------------------------------------------------------------
@app.route("/accounts")
@login_required
@require_permission("view")
def accounts_list():
    ledger = get_ledger(current_user)
    try:
        rows = ledger.conn.execute(
            "SELECT * FROM accounts ORDER BY code"
        ).fetchall()
    finally:
        ledger.close()
    return render_template("accounts.html", accounts=rows)


# ------------------------------------------------------------------
# Currencies
# ------------------------------------------------------------------
@app.route("/currencies")
@login_required
@require_permission("view")
def currencies_list():
    ledger = get_ledger(current_user)
    try:
        rows = ledger.conn.execute(
            "SELECT * FROM currencies ORDER BY code"
        ).fetchall()
    finally:
        ledger.close()
    return render_template("currencies.html", currencies=rows)


# ------------------------------------------------------------------
# Trial Balance
# ------------------------------------------------------------------
@app.route("/trial-balance")
@login_required
@require_permission("reports")
def trial_balance():
    ledger = get_ledger(current_user)
    try:
        tb = ledger.trial_balance()
    finally:
        ledger.close()
    return render_template("trial_balance.html", trial_balance=tb)


# ------------------------------------------------------------------
# Site Balances
# ------------------------------------------------------------------
@app.route("/balances")
@login_required
@require_permission("view")
def balances():
    ledger = get_ledger(current_user)
    try:
        rows = ledger.site_balances()
    finally:
        ledger.close()
    return render_template("balances.html", balances=rows)


# ------------------------------------------------------------------
# Audit Trail
# ------------------------------------------------------------------
@app.route("/audit")
@login_required
@require_permission("audit")
def audit_trail():
    ledger = get_ledger(current_user)
    try:
        rows = ledger.audit_trail()
    finally:
        ledger.close()
    return render_template("audit.html", audit_rows=rows)


# ------------------------------------------------------------------
# Reversing Entries
# ------------------------------------------------------------------
@app.route("/reversing")
@login_required
@require_permission("view")
def reversing_entries():
    ledger = get_ledger(current_user)
    try:
        rows = ledger.reversing_entries()
    finally:
        ledger.close()
    return render_template("reversing.html", reversals=rows)


# ------------------------------------------------------------------
# Transaction Summary / History
# ------------------------------------------------------------------
@app.route("/transactions")
@login_required
@require_permission("view")
def transactions_list():
    ledger = get_ledger(current_user)
    try:
        site_filter = request.args.get("site")
        status_filter = request.args.get("status")
        source_filter = request.args.get("source")
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")
        search = request.args.get("search")

        txns = ledger.transaction_summary(
            site_code=site_filter,
            status=status_filter,
            source=source_filter,
            start_date=start_date,
            end_date=end_date,
        )

        # Apply search filter
        if search:
            txns = [
                t for t in txns
                if search.lower() in t["reference"].lower()
                or search.lower() in (t["description"] or "").lower()
                or search.lower() in t["site_code"].lower()
            ]

        sites = ledger.conn.execute(
            "SELECT code, name FROM sites WHERE is_active = 1 ORDER BY code"
        ).fetchall()
    finally:
        ledger.close()
    return render_template(
        "transactions.html",
        transactions=txns,
        sites=sites,
        filters={
            "site": site_filter,
            "status": status_filter,
            "source": source_filter,
            "start_date": start_date,
            "end_date": end_date,
            "search": search,
        },
    )


# ------------------------------------------------------------------
# View Transaction
# ------------------------------------------------------------------
@app.route("/transaction/<reference>")
@login_required
@require_permission("view")
def view_transaction(reference):
    ledger = get_ledger(current_user)
    try:
        tx = ledger.conn.execute(
            "SELECT * FROM transactions WHERE reference = ?", (reference,)
        ).fetchone()
        if tx is None:
            flash_error("Transaction not found.")
            return redirect(url_for("transactions_list"))

        lines = ledger.transaction_lines(reference)
        approvals = ledger.conn.execute(
            """SELECT ta.action, u.username, u.full_name, ta.comments, ta.created_at
               FROM transaction_approvals ta
               JOIN users u ON ta.user_id = u.id
               WHERE ta.transaction_id = ?
               ORDER BY ta.created_at""",
            (tx["id"],),
        ).fetchall()

        # Check if this is a reversing entry
        is_reversal = tx["reversing_entry_id"] is not None
        original = None
        if is_reversal:
            original = ledger.conn.execute(
                "SELECT reference FROM transactions WHERE id = ?",
                (tx["reversing_entry_id"],),
            ).fetchone()

    finally:
        ledger.close()
    return render_template(
        "view_transaction.html",
        transaction=tx,
        lines=lines,
        approvals=approvals,
        is_reversal=is_reversal,
        original=original,
    )


# ------------------------------------------------------------------
# Create Transaction (manual)
# ------------------------------------------------------------------
@app.route("/transaction/new", methods=["GET", "POST"])
@login_required
@require_permission("create")
def new_transaction():
    ledger = get_ledger(current_user)
    if request.method == "POST":
        try:
            reference = request.form["reference"].strip()
            tx_date = request.form["transaction_date"].strip() or date.today().isoformat()
            site_code = request.form["site_code"].strip()
            currency_code = request.form["currency_code"].strip()
            description = request.form.get("description", "").strip()
            source = request.form.get("source", "manual")
            external_reference = request.form.get("external_reference", "").strip()

            account_codes = request.form.getlist("account_code")
            line_site_codes = request.form.getlist("line_site_code")
            line_currency_codes = request.form.getlist("line_currency_code")
            rates = request.form.getlist("line_rate")
            sides = request.form.getlist("line_side")
            amounts = request.form.getlist("line_amount")
            line_descs = request.form.getlist("line_description")

            lines = []
            for i in range(len(account_codes)):
                if not account_codes[i].strip():
                    continue
                debit = Decimal("0")
                credit = Decimal("0")
                amount = Decimal(amounts[i] or "0")
                rate = Decimal(rates[i] or "1.0")
                if sides[i] == "debit":
                    debit = amount
                else:
                    credit = amount
                lines.append(LineItem(
                    account_id=ledger.account_id(account_codes[i]),
                    site_id=ledger.site_id(line_site_codes[i] or site_code),
                    debit_amount=debit,
                    credit_amount=credit,
                    currency_id=ledger.currency_id(line_currency_codes[i] or currency_code),
                    exchange_rate_to_base=rate,
                    description=line_descs[i],
                ))

            tx_id = ledger.create_transaction(
                reference=reference,
                transaction_date=tx_date,
                site_code=site_code,
                currency_code=currency_code,
                description=description,
                source=source,
                external_reference=external_reference,
                lines=lines,
            )
            flash_success(f"Draft transaction {reference} created. Submit for approval.")
            return redirect(url_for("view_transaction", reference=reference))
        except (TransactionError, AuthorizationError, InvalidOperation) as e:
            flash_error(str(e))

    try:
        sites = ledger.conn.execute(
            "SELECT code, name FROM sites WHERE is_active = 1 ORDER BY code"
        ).fetchall()
        accounts = ledger.conn.execute(
            "SELECT code, name, type FROM accounts WHERE is_active = 1 ORDER BY code"
        ).fetchall()
        currencies = ledger.conn.execute(
            "SELECT code FROM currencies WHERE is_active = 1 ORDER BY code"
        ).fetchall()
    finally:
        ledger.close()
    return render_template(
        "new_transaction.html",
        sites=sites,
        accounts=accounts,
        currencies=currencies,
    )


# ------------------------------------------------------------------
# Submit for Approval
# ------------------------------------------------------------------
@app.route("/transaction/<reference>/submit", methods=["POST"])
@login_required
@require_permission("submit")
def submit_transaction(reference):
    ledger = get_ledger(current_user)
    try:
        ledger.submit_for_approval(reference)
        flash_success(f"{reference} submitted for admin approval.")
    except (TransactionError, AuthorizationError) as e:
        flash_error(str(e))
    finally:
        ledger.close()
    return redirect(url_for("view_transaction", reference=reference))


# ------------------------------------------------------------------
# Approve Transaction (Admin)
# ------------------------------------------------------------------
@app.route("/transaction/<reference>/approve", methods=["POST"])
@login_required
@require_permission("approve")
def approve_transaction(reference):
    comments = request.form.get("comments", "").strip()
    ledger = get_ledger(current_user)
    try:
        ledger.approve_transaction(reference, comments)
        flash_success(f"{reference} approved and posted.")
    except (TransactionError, AuthorizationError) as e:
        flash_error(str(e))
    finally:
        ledger.close()
    return redirect(url_for("admin_approvals"))


# ------------------------------------------------------------------
# Reject Transaction (Admin)
# ------------------------------------------------------------------
@app.route("/transaction/<reference>/reject", methods=["POST"])
@login_required
@require_permission("reject")
def reject_transaction(reference):
    comments = request.form.get("comments", "").strip()
    if not comments:
        flash_error("Rejection reason is required.")
        return redirect(url_for("admin_approvals"))
    ledger = get_ledger(current_user)
    try:
        ledger.reject_transaction(reference, comments)
        flash_success(f"{reference} rejected and returned to draft.")
    except (TransactionError, AuthorizationError) as e:
        flash_error(str(e))
    finally:
        ledger.close()
    return redirect(url_for("admin_approvals"))


# ------------------------------------------------------------------
# Void Transaction (Admin) - creates reversing entry
# ------------------------------------------------------------------
@app.route("/transaction/<reference>/void", methods=["POST"])
@login_required
@require_permission("void")
def void_transaction(reference):
    comments = request.form.get("comments", "").strip()
    if not comments:
        flash_error("Void reason is required.")
        return redirect(url_for("view_transaction", reference=reference))
    ledger = get_ledger(current_user)
    try:
        ledger.void_transaction(reference, comments)
        flash_success(f"{reference} voided. Reversing entry created.")
    except (TransactionError, AuthorizationError) as e:
        flash_error(str(e))
    finally:
        ledger.close()
    return redirect(url_for("view_transaction", reference=reference))


# ------------------------------------------------------------------
# Admin Approvals Queue
# ------------------------------------------------------------------
@app.route("/admin/approvals")
@login_required
@require_permission("approve")
def admin_approvals():
    ledger = get_ledger(current_user)
    try:
        pending = ledger.pending_approvals()
    finally:
        ledger.close()
    return render_template("admin_approvals.html", pending=pending)


# ------------------------------------------------------------------
# Record Expense
# ------------------------------------------------------------------
@app.route("/expense/new", methods=["GET", "POST"])
@login_required
@require_permission("create")
def new_expense():
    ledger = get_ledger(current_user)
    if request.method == "POST":
        try:
            reference = request.form["reference"].strip()
            tx_date = request.form["transaction_date"].strip() or date.today().isoformat()
            site_code = request.form["site_code"].strip()
            currency_code = request.form["currency_code"].strip()
            created_by = current_user.username
            description = request.form["description"].strip()
            expense_account = request.form["expense_account"].strip()
            cash_account = request.form["cash_account"].strip()
            amount = Decimal(request.form["amount"].strip() or "0")
            rate = Decimal(request.form.get("rate", "1.0") or "1.0")

            lines = [
                LineItem(
                    account_id=ledger.account_id(expense_account),
                    site_id=ledger.site_id(site_code),
                    debit_amount=amount,
                    credit_amount=Decimal("0"),
                    currency_id=ledger.currency_id(currency_code),
                    exchange_rate_to_base=rate,
                    description=description,
                ),
                LineItem(
                    account_id=ledger.account_id(cash_account),
                    site_id=ledger.site_id(site_code),
                    debit_amount=Decimal("0"),
                    credit_amount=amount,
                    currency_id=ledger.currency_id(currency_code),
                    exchange_rate_to_base=rate,
                    description=f"Cash payment for {description}",
                ),
            ]
            tx_id = ledger.create_transaction(
                reference=reference,
                transaction_date=tx_date,
                site_code=site_code,
                currency_code=currency_code,
                description=f"Expense: {description}",
                lines=lines,
            )
            flash_success(f"Expense {reference} recorded as draft. Submit for approval.")
            return redirect(url_for("view_transaction", reference=reference))
        except (TransactionError, AuthorizationError, InvalidOperation) as e:
            flash_error(str(e))

    try:
        sites = ledger.conn.execute(
            "SELECT code, name FROM sites WHERE is_active = 1 ORDER BY code"
        ).fetchall()
        expense_accounts = ledger.conn.execute(
            "SELECT code, name FROM accounts WHERE type = 'expense' AND is_active = 1 ORDER BY code"
        ).fetchall()
        cash_accounts = ledger.conn.execute(
            "SELECT code, name FROM accounts WHERE type = 'asset' AND is_active = 1 ORDER BY code"
        ).fetchall()
        currencies = ledger.conn.execute(
            "SELECT code FROM currencies WHERE is_active = 1 ORDER BY code"
        ).fetchall()
    finally:
        ledger.close()
    return render_template(
        "expense.html",
        sites=sites,
        expense_accounts=expense_accounts,
        cash_accounts=cash_accounts,
        currencies=currencies,
    )


# ------------------------------------------------------------------
# Record Deposit
# ------------------------------------------------------------------
@app.route("/deposit/new", methods=["GET", "POST"])
@login_required
@require_permission("create")
def new_deposit():
    ledger = get_ledger(current_user)
    if request.method == "POST":
        try:
            reference = request.form["reference"].strip()
            tx_date = request.form["transaction_date"].strip() or date.today().isoformat()
            site_code = request.form["site_code"].strip()
            currency_code = request.form["currency_code"].strip()
            description = request.form["description"].strip()
            cash_account = request.form["cash_account"].strip()
            credit_account = request.form["credit_account"].strip()
            amount = Decimal(request.form["amount"].strip() or "0")
            rate = Decimal(request.form.get("rate", "1.0") or "1.0")

            lines = [
                LineItem(
                    account_id=ledger.account_id(cash_account),
                    site_id=ledger.site_id(site_code),
                    debit_amount=amount,
                    credit_amount=Decimal("0"),
                    currency_id=ledger.currency_id(currency_code),
                    exchange_rate_to_base=rate,
                    description=f"Cash deposit: {description}",
                ),
                LineItem(
                    account_id=ledger.account_id(credit_account),
                    site_id=ledger.site_id(site_code),
                    debit_amount=Decimal("0"),
                    credit_amount=amount,
                    currency_id=ledger.currency_id(currency_code),
                    exchange_rate_to_base=rate,
                    description=description,
                ),
            ]
            tx_id = ledger.create_transaction(
                reference=reference,
                transaction_date=tx_date,
                site_code=site_code,
                currency_code=currency_code,
                created_by_username=current_user.username,
                description=f"Deposit: {description}",
                lines=lines,
            )
            flash_success(f"Deposit {reference} recorded as draft. Submit for approval.")
            return redirect(url_for("view_transaction", reference=reference))
        except (TransactionError, AuthorizationError, InvalidOperation) as e:
            flash_error(str(e))

    try:
        sites = ledger.conn.execute(
            "SELECT code, name FROM sites WHERE is_active = 1 ORDER BY code"
        ).fetchall()
        cash_accounts = ledger.conn.execute(
            "SELECT code, name FROM accounts WHERE type = 'asset' AND is_active = 1 ORDER BY code"
        ).fetchall()
        credit_accounts = ledger.conn.execute(
            "SELECT code, name, type FROM accounts WHERE (type = 'revenue' OR type = 'liability') AND is_active = 1 ORDER BY type, code"
        ).fetchall()
        currencies = ledger.conn.execute(
            "SELECT code FROM currencies WHERE is_active = 1 ORDER BY code"
        ).fetchall()
    finally:
        ledger.close()
    return render_template(
        "deposit.html",
        sites=sites,
        cash_accounts=cash_accounts,
        credit_accounts=credit_accounts,
        currencies=currencies,
    )


@app.route("/mobile-money/deposit", methods=["GET", "POST"])
@login_required
@require_permission("create")
def mobile_money_deposit():
    """Simplified Mobile Money deposit entry.
    
    Customer pays via Mobile Money → you record it here → Admin approves → posts to ledger.
    Double-entry: Debit Mobile Money/Cash account, Credit Website Sales Revenue.
    """
    ledger = get_ledger(current_user)
    if request.method == "POST":
        try:
            reference = request.form["reference"].strip() or f"MM-{date.today().strftime('%Y%m%d')}-{datetime.now().strftime('%H%M%S')}"
            tx_date = request.form["transaction_date"].strip() or date.today().isoformat()
            site_code = request.form["site_code"].strip()
            currency_code = request.form["currency_code"].strip()
            customer_phone = request.form.get("customer_phone", "").strip()
            customer_name = request.form.get("customer_name", "").strip()
            amount = Decimal(request.form["amount"].strip() or "0")
            transaction_id_mm = request.form.get("mm_transaction_id", "").strip()  # Mobile Money transaction ID
            rate = Decimal(request.form.get("rate", "1.0") or "1.0")

            description = f"Mobile Money deposit"
            if customer_name:
                description += f" - {customer_name}"
            if customer_phone:
                description += f" ({customer_phone})"
            if transaction_id_mm:
                description += f" [MM Ref: {transaction_id_mm}]"

            # Use Mobile Money cash account (asset) and Website Sales Revenue
            lines = [
                LineItem(
                    account_id=ledger.account_id("1110"),  # Cash - USD (or site's cash account)
                    site_id=ledger.site_id(site_code),
                    debit_amount=amount,
                    credit_amount=Decimal("0"),
                    currency_id=ledger.currency_id(currency_code),
                    exchange_rate_to_base=rate,
                    description=f"Mobile Money receipt: {description}",
                ),
                LineItem(
                    account_id=ledger.account_id("4100"),  # Website Sales Revenue
                    site_id=ledger.site_id(site_code),
                    debit_amount=Decimal("0"),
                    credit_amount=amount,
                    currency_id=ledger.currency_id(currency_code),
                    exchange_rate_to_base=rate,
                    description=description,
                ),
            ]
            tx_id = ledger.create_transaction(
                reference=reference,
                transaction_date=tx_date,
                site_code=site_code,
                currency_code=currency_code,
                description=f"Mobile Money Deposit: {description}",
                external_reference=transaction_id_mm or None,
                lines=lines,
            )
            flash_success(f"Mobile Money deposit {reference} recorded as draft. Submit for admin approval.")
            return redirect(url_for("view_transaction", reference=reference))
        except (TransactionError, AuthorizationError, InvalidOperation) as e:
            flash_error(str(e))

    try:
        sites = ledger.conn.execute(
            "SELECT code, name FROM sites WHERE is_active = 1 ORDER BY code"
        ).fetchall()
        currencies = ledger.conn.execute(
            "SELECT code FROM currencies WHERE is_active = 1 ORDER BY code"
        ).fetchall()
    finally:
        ledger.close()
    return render_template(
        "mobile_money_deposit.html",
        sites=sites,
        currencies=currencies,
    )

@app.route("/webhooks")
@login_required
@require_permission("view")
def webhook_logs():
    ledger = get_ledger(current_user)
    try:
        rows = ledger.webhook_logs()
    finally:
        ledger.close()
    return render_template("webhooks.html", webhooks=rows)


# ------------------------------------------------------------------
# API: Payment Webhook Endpoint (for external payment gateways)
# ------------------------------------------------------------------
@app.route("/api/webhook/<gateway>", methods=["POST"])
def api_webhook(gateway):
    """Receive webhook from payment gateway.
    
    Expected headers:
    - X-Signature: HMAC-SHA256 signature
    
    Expected body: JSON payload
    """
    # Get user context for webhook processing (use a service account)
    ledger = get_ledger()
    # Set a system user for webhook processing
    system_user = UserContext(1, "system", "System", "admin")
    ledger.user = system_user

    signature = request.headers.get("X-Signature", "")
    payload = request.get_data()

    # Get gateway secret
    gw = ledger.conn.execute(
        "SELECT secret_key FROM payment_gateways WHERE name = ? AND is_active = 1",
        (gateway,),
    ).fetchone()

    if not gw:
        ledger.close()
        return jsonify({"error": f"Gateway {gateway} not configured"}), 404

    # Verify signature
    if not ledger.verify_webhook_signature(payload, signature, gw["secret_key"]):
        ledger.close()
        return jsonify({"error": "Invalid signature"}), 401

    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        ledger.close()
        return jsonify({"error": "Invalid JSON"}), 400

    event_type = data.get("type", "unknown")

    try:
        tx_id = ledger.process_webhook(
            gateway=gateway,
            event_type=event_type,
            payload=data,
            signature=signature,
            secret=gw["secret_key"],
        )
        ledger.close()
        return jsonify({
            "status": "processed",
            "transaction_id": tx_id,
        })
    except TransactionError as e:
        ledger.close()
        return jsonify({"error": str(e)}), 400


# ------------------------------------------------------------------
# API: Create Transaction (REST)
# ------------------------------------------------------------------
@app.route("/api/transactions", methods=["POST"])
@login_required
@require_permission("create")
def api_create_transaction():
    data = request.get_json()
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    ledger = get_ledger(current_user)
    try:
        lines = []
        for line in data.get("lines", []):
            lines.append(LineItem(
                account_id=ledger.account_id(line["account_code"]),
                site_id=ledger.site_id(line["site_code"]),
                debit_amount=Decimal(str(line.get("debit_amount", 0))),
                credit_amount=Decimal(str(line.get("credit_amount", 0))),
                currency_id=ledger.currency_id(line.get("currency_code", "USD")),
                exchange_rate_to_base=Decimal(str(line.get("exchange_rate_to_base", 1))),
                description=line.get("description", ""),
            ))

        tx_id = ledger.create_transaction(
            reference=data["reference"],
            transaction_date=data.get("transaction_date", date.today().isoformat()),
            site_code=data["site_code"],
            currency_code=data.get("currency_code", "USD"),
            description=data.get("description", ""),
            source="api",
            external_reference=data.get("external_reference", ""),
            lines=lines,
        )
        ledger.close()
        return jsonify({
            "status": "created",
            "transaction_id": tx_id,
            "reference": data["reference"],
        })
    except (TransactionError, AuthorizationError, InvalidOperation) as e:
        ledger.close()
        return jsonify({"error": str(e)}), 400


# ------------------------------------------------------------------
# API: Trial Balance
# ------------------------------------------------------------------
@app.route("/api/reports/trial-balance")
@login_required
@require_permission("reports")
def api_trial_balance():
    site_code = request.args.get("site")
    ledger = get_ledger(current_user)
    try:
        tb = ledger.trial_balance(site_code)
    finally:
        ledger.close()
    return jsonify(tb)


# ------------------------------------------------------------------
# API: Site Balances
# ------------------------------------------------------------------
@app.route("/api/reports/balances")
@login_required
@require_permission("reports")
def api_balances():
    site_code = request.args.get("site")
    ledger = get_ledger(current_user)
    try:
        rows = ledger.site_balances(site_code)
    finally:
        ledger.close()
    return jsonify(rows)


# ------------------------------------------------------------------
# Export: CSV
# ------------------------------------------------------------------
@app.route("/export/transactions.csv")
@login_required
@require_permission("reports")
def export_transactions_csv():
    site = request.args.get("site")
    status = request.args.get("status")
    ledger = get_ledger(current_user)
    try:
        txns = ledger.transaction_summary(site_code=site, status=status)
    finally:
        ledger.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Reference", "Date", "Site", "Currency", "Status",
        "Description", "Debit (Base)", "Credit (Base)", "Created By", "Posted By"
    ])
    for t in txns:
        writer.writerow([
            t["reference"], t["transaction_date"], t["site_code"],
            t["currency_code"], t["status"], t["description"] or "",
            t["total_debit_base"], t["total_credit_base"],
            t["created_by"], t["posted_by"] or "",
        ])

    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = "attachment; filename=transactions.csv"
    response.headers["Content-Type"] = "text/csv"
    return response


# ------------------------------------------------------------------
# Error handlers
# ------------------------------------------------------------------
@app.errorhandler(403)
def forbidden(e):
    return render_template("error.html", code=403, message="Access Forbidden"), 403


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, message="Page Not Found"), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("error.html", code=500, message="Internal Server Error"), 500


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
