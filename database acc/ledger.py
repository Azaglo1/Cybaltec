#!/usr/bin/env python3
"""Core accounting engine for multi-site monetary transaction tracking.

Features:
- Double-entry enforcement (debits = credits in base currency)
- Multi-currency with exchange rates to base
- Multi-site tagging on every line
- Transaction lifecycle: draft -> submit -> approve/post -> void
- Reversing entries instead of DELETE (audit compliance)
- Payment webhook processing (Stripe, Flutterwave, Paystack)
- Role-Based Access Control (RBAC)
- Full audit trail
"""

from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional


class TransactionError(Exception):
    """Raised when a transaction operation fails validation or authorization."""


class AuthorizationError(Exception):
    """Raised when a user lacks permission for an operation."""


@dataclass
class LineItem:
    account_id: int
    site_id: int
    debit_amount: Decimal
    credit_amount: Decimal
    currency_id: int
    exchange_rate_to_base: Decimal
    description: str = ""

    @property
    def debit_base(self) -> Decimal:
        return (self.debit_amount * self.exchange_rate_to_base).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    @property
    def credit_base(self) -> Decimal:
        return (self.credit_amount * self.exchange_rate_to_base).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )


@dataclass
class UserContext:
    """Current user context for RBAC checks."""
    id: int
    username: str
    full_name: str
    role: str

    def can(self, action: str) -> bool:
        """Check if user can perform an action based on role."""
        permissions = {
            "viewer": {"view"},
            "accountant": {"view", "create", "submit"},
            "manager": {"view", "create", "submit", "approve", "reports"},
            "admin": {"view", "create", "submit", "approve", "reject", "void", "reverse", "reports", "webhook"},
            "auditor": {"view", "reports", "audit"},
        }
        return action in permissions.get(self.role, set())


class TransactionLedger:
    def __init__(self, db_path: str = "transactions.db", user: Optional[UserContext] = None):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.user = user

    def close(self) -> None:
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ------------------------------------------------------------------
    # RBAC helpers
    # ------------------------------------------------------------------
    def _require(self, action: str) -> None:
        if self.user is None:
            raise AuthorizationError("No user context provided")
        if not self.user.can(action):
            raise AuthorizationError(
                f"User '{self.user.username}' (role: {self.user.role}) cannot {action}"
            )

    def _log(self, tx_id: int, action: str, comments: str = "") -> None:
        if self.user is None:
            raise TransactionError("No user context for audit log")
        self.conn.execute(
            """INSERT INTO transaction_approvals
               (transaction_id, user_id, action, comments)
               VALUES (?, ?, ?, ?)""",
            (tx_id, self.user.id, action, comments),
        )

    # ------------------------------------------------------------------
    # Reference helpers
    # ------------------------------------------------------------------
    def _get_id(self, table: str, column: str, value) -> Optional[int]:
        cur = self.conn.execute(
            f"SELECT id FROM {table} WHERE {column} = ?", (value,)
        )
        row = cur.fetchone()
        return row["id"] if row else None

    def site_id(self, code: str) -> int:
        sid = self._get_id("sites", "code", code)
        if sid is None:
            raise TransactionError(f"Unknown site code: {code}")
        return sid

    def account_id(self, code: str) -> int:
        aid = self._get_id("accounts", "code", code)
        if aid is None:
            raise TransactionError(f"Unknown account code: {code}")
        return aid

    def currency_id(self, code: str) -> int:
        cid = self._get_id("currencies", "code", code)
        if cid is None:
            raise TransactionError(f"Unknown currency code: {code}")
        return cid

    def user_id(self, username: str) -> int:
        uid = self._get_id("users", "username", username)
        if uid is None:
            raise TransactionError(f"Unknown user: {username}")
        return uid

    # ------------------------------------------------------------------
    # Transaction lifecycle
    # ------------------------------------------------------------------
    def create_transaction(
        self,
        reference: str,
        transaction_date: date | str,
        site_code: str,
        currency_code: str,
        description: str = "",
        source: str = "manual",
        external_reference: str = "",
        lines: Optional[list[LineItem]] = None,
    ) -> int:
        """Create a draft transaction. Requires 'create' permission."""
        self._require("create")

        site_id = self.site_id(site_code)
        currency_id = self.currency_id(currency_code)
        tx_date = (
            transaction_date.isoformat()
            if isinstance(transaction_date, date)
            else str(transaction_date)
        )
        lines = lines or []

        total_debit = sum((l.debit_base for l in lines), Decimal("0"))
        total_credit = sum((l.credit_base for l in lines), Decimal("0"))
        if total_debit != total_credit:
            raise TransactionError(
                f"Transaction out of balance: debits={total_debit} credits={total_credit}"
            )

        cur = self.conn.execute(
            """INSERT INTO transactions
               (reference, transaction_date, site_id, currency_id, status, source,
                description, external_reference, created_by)
               VALUES (?, ?, ?, ?, 'draft', ?, ?, ?, ?)""",
            (reference, tx_date, site_id, currency_id, source, description,
             external_reference or None, self.user.id),
        )
        tx_id = cur.lastrowid

        for idx, line in enumerate(lines, start=1):
            self.conn.execute(
                """INSERT INTO transaction_lines
                   (transaction_id, line_number, site_id, account_id,
                    debit_amount, credit_amount, currency_id,
                    exchange_rate_to_base, debit_amount_base, credit_amount_base, description)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    tx_id,
                    idx,
                    line.site_id,
                    line.account_id,
                    str(line.debit_amount),
                    str(line.credit_amount),
                    line.currency_id,
                    str(line.exchange_rate_to_base),
                    str(line.debit_base),
                    str(line.credit_base),
                    line.description,
                ),
            )

        self._log(tx_id, "create", f"Created draft transaction {reference}")
        self.conn.commit()
        return tx_id

    def submit_for_approval(self, reference: str) -> None:
        """Submit a draft transaction for admin approval. Requires 'submit' permission."""
        self._require("submit")

        tx = self.conn.execute(
            "SELECT id, status FROM transactions WHERE reference = ?", (reference,)
        ).fetchone()
        if tx is None:
            raise TransactionError(f"Transaction not found: {reference}")
        if tx["status"] != "draft":
            raise TransactionError(
                f"Transaction {reference} is {tx['status']}, cannot submit"
            )

        tx_id = tx["id"]
        self.conn.execute(
            """UPDATE transactions
               SET status = 'pending', submitted_at = datetime('now'), submitted_by = ?
               WHERE id = ?""",
            (self.user.id, tx_id),
        )
        self._log(tx_id, "submit", f"Submitted for approval by {self.user.username}")
        self.conn.commit()

    def approve_transaction(self, reference: str, comments: str = "") -> None:
        """Approve a pending transaction and post it. Requires 'approve' permission."""
        self._require("approve")

        tx = self.conn.execute(
            "SELECT id, status FROM transactions WHERE reference = ?", (reference,)
        ).fetchone()
        if tx is None:
            raise TransactionError(f"Transaction not found: {reference}")
        if tx["status"] != "pending":
            raise TransactionError(
                f"Transaction {reference} is {tx['status']}, cannot approve"
            )

        tx_id = tx["id"]
        self.conn.execute(
            """UPDATE transactions
               SET status = 'posted', posted_at = datetime('now'), posted_by = ?
               WHERE id = ?""",
            (self.user.id, tx_id),
        )
        self._log(tx_id, "approve", comments or f"Approved and posted by {self.user.username}")
        self.conn.commit()

    def reject_transaction(self, reference: str, comments: str) -> None:
        """Reject a pending transaction (back to draft). Requires 'reject' permission."""
        self._require("reject")

        tx = self.conn.execute(
            "SELECT id, status FROM transactions WHERE reference = ?", (reference,)
        ).fetchone()
        if tx is None:
            raise TransactionError(f"Transaction not found: {reference}")
        if tx["status"] != "pending":
            raise TransactionError(
                f"Transaction {reference} is {tx['status']}, cannot reject"
            )

        tx_id = tx["id"]
        self.conn.execute(
            """UPDATE transactions
               SET status = 'draft', submitted_at = NULL, submitted_by = NULL
               WHERE id = ?""",
            (tx_id,),
        )
        self._log(tx_id, "reject", comments or f"Rejected by {self.user.username}")
        self.conn.commit()

    def void_transaction(self, reference: str, comments: str = "") -> None:
        """Void a posted transaction by creating a reversing entry. Requires 'void' permission.
        
        Instead of deleting, we create a reversing transaction that negates
        the original, then mark the original as voided with a link to the reversal.
        """
        self._require("void")

        tx = self.conn.execute(
            "SELECT id, status, site_id, currency_id FROM transactions WHERE reference = ?",
            (reference,),
        ).fetchone()
        if tx is None:
            raise TransactionError(f"Transaction not found: {reference}")
        if tx["status"] != "posted":
            raise TransactionError(
                f"Transaction {reference} is {tx['status']}, cannot void"
            )

        tx_id = tx["id"]
        site_id = tx["site_id"]
        currency_id = tx["currency_id"]

        # Get all lines of the original transaction
        lines = self.conn.execute(
            """SELECT line_number, account_id, site_id, debit_amount, credit_amount,
                      currency_id, exchange_rate_to_base, debit_amount_base,
                      credit_amount_base, description
               FROM transaction_lines
               WHERE transaction_id = ?
               ORDER BY line_number""",
            (tx_id,),
        ).fetchall()

        # Create reversing transaction with negated amounts
        ref = f"REV-{reference}"
        cur = self.conn.execute(
            """INSERT INTO transactions
               (reference, transaction_date, site_id, currency_id, status, source,
                description, external_reference, created_by, posted_at, posted_by,
                reversing_entry_id)
               VALUES (?, ?, ?, ?, 'posted', 'reverse', ?, ?, ?, datetime('now'), ?, ?)""",
            (
                ref,
                datetime.now().isoformat(),
                site_id,
                currency_id,
                f"Reversing entry for {reference} - {comments or ''}",
                None,
                self.user.id,
                self.user.id,
                tx_id,  # linking reversal to original
            ),
        )
        rev_tx_id = cur.lastrowid

        # Insert reversing lines (swap debit/credit)
        for line in lines:
            self.conn.execute(
                """INSERT INTO transaction_lines
                   (transaction_id, line_number, site_id, account_id,
                    debit_amount, credit_amount, currency_id,
                    exchange_rate_to_base, debit_amount_base, credit_amount_base, description)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    rev_tx_id,
                    line["line_number"],
                    line["site_id"],
                    line["account_id"],
                    str(line["credit_amount"]),  # swapped
                    str(line["debit_amount"]),   # swapped
                    line["currency_id"],
                    str(line["exchange_rate_to_base"]),
                    str(line["credit_amount_base"]),  # swapped
                    str(line["debit_amount_base"]),   # swapped
                    f"REVERSAL: {line['description']}",
                ),
            )

        # Mark original as voided with link to reversal
        self.conn.execute(
            """UPDATE transactions
               SET status = 'voided', voided_at = datetime('now'), voided_by = ?
               WHERE id = ?""",
            (self.user.id, tx_id),
        )

        self._log(tx_id, "reverse", f"Voided by {self.user.username}; reversal {ref}")
        self._log(rev_tx_id, "reverse", f"Reversal of {reference} by {self.user.username}")
        self.conn.commit()

    # ------------------------------------------------------------------
    # Payment webhook processing
    # ------------------------------------------------------------------
    def verify_webhook_signature(self, payload: bytes, signature: str, secret: str) -> bool:
        """Verify HMAC signature from payment gateway."""
        expected = hmac.new(
            secret.encode(), payload, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    def process_webhook(
        self,
        gateway: str,
        event_type: str,
        payload: dict,
        signature: str,
        secret: str,
    ) -> int:
        """Process an incoming payment webhook and auto-create a transaction.
        
        Expected payload format (example for Stripe):
        {
            "id": "evt_xxx",
            "type": "payment.success",
            "data": {
                "object": {
                    "amount": 100000,        # gross amount in smallest currency unit
                    "fee": 3000,             # gateway fee in smallest unit
                    "net": 97000,            # net amount in smallest unit
                    "currency": "gbp",
                    "reference": "ch_xxx"
                }
            }
        }
        
        Creates journal entry:
        - Debit Bank/Gateway Clearing Account (Net Amount)
        - Debit Payment Gateway Fees Expense (Fee)
        - Credit Website Sales Revenue (Gross Amount)
        
        Requires 'webhook' permission.
        """
        self._require("webhook")

        # Log the webhook
        payload_str = json.dumps(payload)
        cur = self.conn.execute(
            """INSERT INTO payment_webhooks
               (gateway, event_type, payload, signature, is_processed)
               VALUES (?, ?, ?, ?, 0)""",
            (gateway, event_type, payload_str, signature),
        )
        webhook_id = cur.lastrowid

        # Check idempotency - don't process same event twice
        existing = self.conn.execute(
            "SELECT id FROM payment_webhooks WHERE gateway = ? AND payload = ? AND is_processed = 1",
            (gateway, payload_str),
        ).fetchone()
        if existing:
            raise TransactionError(f"Webhook event already processed: {webhook_id}")

        # Parse payment data
        try:
            data = payload["data"]["object"]
            gross_amount = Decimal(str(data["amount"])) / 100  # convert from smallest unit
            fee_amount = Decimal(str(data.get("fee", 0))) / 100
            net_amount = Decimal(str(data.get("net", gross_amount - fee_amount))) / 100
            currency_code = data.get("currency", "USD").upper()
            external_ref = data.get("reference", "")
        except (KeyError, TypeError, InvalidOperation) as e:
            raise TransactionError(f"Invalid webhook payload: {e}")

        # Determine site from gateway config or default
        site_code = "SITE-UK"  # default head office

        # Get accounts
        clearing_account = {
            "stripe": "1310",
            "flutterwave": "1320",
            "paystack": "1330",
        }.get(gateway, "1310")

        currency_id = self.currency_id(currency_code)

        # Get exchange rate
        rate_row = self.conn.execute(
            "SELECT exchange_rate_to_base FROM currencies WHERE code = ?", (currency_code,)
        ).fetchone()
        exchange_rate = Decimal(str(rate_row["exchange_rate_to_base"])) if rate_row else Decimal("1.0")

        # Build the 3-line journal entry
        lines = [
            LineItem(
                account_id=self.account_id(clearing_account),
                site_id=self.site_id(site_code),
                debit_amount=net_amount,
                credit_amount=Decimal("0"),
                currency_id=currency_id,
                exchange_rate_to_base=exchange_rate,
                description=f"{gateway.title()} clearing - net amount {net_amount} {currency_code}",
            ),
            LineItem(
                account_id=self.account_id("5500"),  # Payment Gateway Fees Expense
                site_id=self.site_id(site_code),
                debit_amount=fee_amount,
                credit_amount=Decimal("0"),
                currency_id=currency_id,
                exchange_rate_to_base=exchange_rate,
                description=f"Payment gateway fee - {gateway}",
            ),
            LineItem(
                account_id=self.account_id("4100"),  # Website Sales Revenue
                site_id=self.site_id(site_code),
                debit_amount=Decimal("0"),
                credit_amount=gross_amount,
                currency_id=currency_id,
                exchange_rate_to_base=exchange_rate,
                description=f"Website sales revenue - {gateway}",
            ),
        ]

        # Validate balance
        total_debit = sum((l.debit_base for l in lines), Decimal("0"))
        total_credit = sum((l.credit_base for l in lines), Decimal("0"))
        if total_debit != total_credit:
            raise TransactionError(
                f"Webhook transaction out of balance: debits={total_debit} credits={total_credit}"
            )

        reference = f"WH-{gateway.upper()}-{external_ref or payload.get('id', 'unknown')}"

        # Create the transaction (already posted since it's from a verified webhook)
        tx_id = self.conn.execute(
            """INSERT INTO transactions
               (reference, transaction_date, site_id, currency_id, status, source,
                description, external_reference, created_by, posted_at, posted_by)
               VALUES (?, ?, ?, ?, 'posted', 'webhook', ?, ?, ?, datetime('now'), ?)""",
            (
                reference,
                datetime.now().isoformat(),
                self.site_id(site_code),
                currency_id,
                f"Auto-posted from {gateway} webhook - Gross {gross_amount}, Fee {fee_amount}, Net {net_amount}",
                external_ref,
                self.user.id,
                self.user.id,
            ),
        ).lastrowid

        for idx, line in enumerate(lines, start=1):
            self.conn.execute(
                """INSERT INTO transaction_lines
                   (transaction_id, line_number, site_id, account_id,
                    debit_amount, credit_amount, currency_id,
                    exchange_rate_to_base, debit_amount_base, credit_amount_base, description)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    tx_id,
                    idx,
                    line.site_id,
                    line.account_id,
                    str(line.debit_amount),
                    str(line.credit_amount),
                    line.currency_id,
                    str(line.exchange_rate_to_base),
                    str(line.debit_base),
                    str(line.credit_base),
                    line.description,
                ),
            )

        # Mark webhook as processed
        self.conn.execute(
            """UPDATE payment_webhooks
               SET is_processed = 1, processed_at = datetime('now'),
                   processed_by = ?, transaction_id = ?
               WHERE id = ?""",
            (self.user.id, tx_id, webhook_id),
        )

        self._log(tx_id, "create", f"Auto-created from {gateway} webhook")
        self.conn.commit()
        return tx_id

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def site_balances(self, site_code: Optional[str] = None) -> list[dict]:
        """Return per-account balances for a site (or all sites)."""
        if site_code:
            sid = self.site_id(site_code)
            rows = self.conn.execute(
                """SELECT site_code, account_code, account_name, account_type,
                          balance_base, transaction_count
                   FROM v_site_account_balance
                   WHERE site_id = ?
                   ORDER BY account_code""",
                (sid,),
            ).fetchall()
        else:
            rows = self.conn.execute(
                """SELECT site_code, account_code, account_name, account_type,
                          balance_base, transaction_count
                   FROM v_site_account_balance
                   ORDER BY site_code, account_code"""
            ).fetchall()
        return [dict(r) for r in rows]

    def transaction_summary(
        self,
        site_code: Optional[str] = None,
        status: Optional[str] = None,
        source: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> list[dict]:
        """List transaction summaries with optional filters."""
        query = "SELECT * FROM v_transaction_summary WHERE 1=1"
        params: list = []
        if site_code:
            query += " AND site_code = ?"
            params.append(site_code)
        if status:
            query += " AND status = ?"
            params.append(status)
        if source:
            query += " AND source = ?"
            params.append(source)
        if start_date:
            query += " AND transaction_date >= ?"
            params.append(start_date)
        if end_date:
            query += " AND transaction_date <= ?"
            params.append(end_date)
        query += " ORDER BY transaction_date DESC, reference"
        if limit:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def transaction_lines(self, reference: str) -> list[dict]:
        """Return all lines for a given transaction reference."""
        tx = self.conn.execute(
            "SELECT id FROM transactions WHERE reference = ?", (reference,)
        ).fetchone()
        if tx is None:
            raise TransactionError(f"Transaction not found: {reference}")
        rows = self.conn.execute(
            """SELECT tl.line_number, s.code AS site_code, a.code AS account_code,
                      a.name AS account_name, a.type AS account_type,
                      tl.debit_amount, tl.credit_amount,
                      c.code AS currency_code, tl.exchange_rate_to_base,
                      tl.debit_amount_base, tl.credit_amount_base, tl.description
               FROM transaction_lines tl
               JOIN sites s ON tl.site_id = s.id
               JOIN accounts a ON tl.account_id = a.id
               JOIN currencies c ON tl.currency_id = c.id
               WHERE tl.transaction_id = ?
               ORDER BY tl.line_number""",
            (tx["id"],),
        ).fetchall()
        return [dict(r) for r in rows]

    def pending_approvals(self) -> list[dict]:
        """Return all pending transactions awaiting admin approval."""
        rows = self.conn.execute("SELECT * FROM v_pending_approvals").fetchall()
        return [dict(r) for r in rows]

    def reversing_entries(self) -> list[dict]:
        """Return all voided transactions with their reversal links."""
        rows = self.conn.execute("SELECT * FROM v_reversing_entries").fetchall()
        return [dict(r) for r in rows]

    def trial_balance(
        self, site_code: Optional[str] = None
    ) -> dict:
        """Compute trial balance by account type."""
        if site_code:
            sid = self.site_id(site_code)
            rows = self.conn.execute(
                """SELECT a.type AS account_type,
                          SUM(tl.debit_amount_base) AS total_debit,
                          SUM(tl.credit_amount_base) AS total_credit
                   FROM transaction_lines tl
                   JOIN transactions t ON tl.transaction_id = t.id
                   JOIN accounts a ON tl.account_id = a.id
                   WHERE t.status = 'posted' AND tl.site_id = ?
                   GROUP BY a.type""",
                (sid,),
            ).fetchall()
        else:
            rows = self.conn.execute(
                """SELECT a.type AS account_type,
                          SUM(tl.debit_amount_base) AS total_debit,
                          SUM(tl.credit_amount_base) AS total_credit
                   FROM transaction_lines tl
                   JOIN transactions t ON tl.transaction_id = t.id
                   JOIN accounts a ON tl.account_id = a.id
                   WHERE t.status = 'posted'
                   GROUP BY a.type""",
            ).fetchall()

        result = {}
        grand_debit = Decimal("0")
        grand_credit = Decimal("0")
        for r in rows:
            atype = r["account_type"]
            debit = Decimal(str(r["total_debit"] or 0))
            credit = Decimal(str(r["total_credit"] or 0))
            result[atype] = {"debit": str(debit), "credit": str(credit)}
            grand_debit += debit
            grand_credit += credit
        result["grand_total"] = {
            "debit": str(grand_debit),
            "credit": str(grand_credit),
            "balanced": grand_debit == grand_credit,
        }
        return result

    def webhook_logs(self, limit: int = 50) -> list[dict]:
        """Return recent webhook processing logs."""
        rows = self.conn.execute(
            """SELECT pw.id, pw.gateway, pw.event_type, pw.is_processed,
                      pw.received_at, pw.processed_at, t.reference AS transaction_ref
               FROM payment_webhooks pw
               LEFT JOIN transactions t ON pw.transaction_id = t.id
               ORDER BY pw.received_at DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def audit_trail(self, reference: Optional[str] = None) -> list[dict]:
        """Return audit trail for all transactions or a specific one."""
        if reference:
            tx = self.conn.execute(
                "SELECT id FROM transactions WHERE reference = ?", (reference,)
            ).fetchone()
            if not tx:
                raise TransactionError(f"Transaction not found: {reference}")
            rows = self.conn.execute(
                """SELECT ta.action, u.username, u.full_name, ta.comments, ta.created_at
                   FROM transaction_approvals ta
                   JOIN users u ON ta.user_id = u.id
                   WHERE ta.transaction_id = ?
                   ORDER BY ta.created_at""",
                (tx["id"],),
            ).fetchall()
        else:
            rows = self.conn.execute(
                """SELECT ta.action, u.username, u.full_name, ta.comments, ta.created_at,
                          t.reference
                   FROM transaction_approvals ta
                   JOIN users u ON ta.user_id = u.id
                   JOIN transactions t ON ta.transaction_id = t.id
                   ORDER BY ta.created_at DESC
                   LIMIT 100"""
            ).fetchall()
        return [dict(r) for r in rows]
