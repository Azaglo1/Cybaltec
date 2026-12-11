#!/usr/bin/env python3
"""Interactive CLI system for multi-site monetary transaction tracking.

Accounting department can use this to create, post, void, and query
transactions across all sites without writing code.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from ledger import TransactionLedger, LineItem, TransactionError


DB_PATH = "transactions.db"


def money(prompt: str) -> Decimal:
    while True:
        raw = input(prompt).strip()
        try:
            return Decimal(raw)
        except (InvalidOperation, ValueError):
            print("  Invalid amount. Please enter a number (e.g. 1000.00).")


def pick(options: list[str], prompt: str = "Choose") -> int:
    for i, opt in enumerate(options, 1):
        print(f"  {i}. {opt}")
    while True:
        raw = input(f"{prompt} (1-{len(options)}): ").strip()
        try:
            choice = int(raw)
            if 1 <= choice <= len(options):
                return choice
        except ValueError:
            pass
        print("  Invalid choice.")


def press_enter() -> None:
    input("\nPress Enter to continue...")


# ------------------------------------------------------------------
# Menu actions
# ------------------------------------------------------------------
def cmd_list_sites(ledger: TransactionLedger) -> None:
    rows = ledger.conn.execute(
        "SELECT code, name, city, country FROM sites ORDER BY code"
    ).fetchall()
    print("\n=== Sites ===")
    for r in rows:
        print(f"  {r['code']} | {r['name']} | {r['city']}, {r['country']}")


def cmd_list_accounts(ledger: TransactionLedger) -> None:
    rows = ledger.conn.execute(
        "SELECT code, name, type FROM accounts WHERE is_active=1 ORDER BY code"
    ).fetchall()
    print("\n=== Chart of Accounts ===")
    for r in rows:
        print(f"  {r['code']} | {r['name']} ({r['type']})")


def cmd_list_currencies(ledger: TransactionLedger) -> None:
    rows = ledger.conn.execute(
        "SELECT code, name, symbol, exchange_rate_to_base FROM currencies WHERE is_active=1 ORDER BY code"
    ).fetchall()
    print("\n=== Currencies ===")
    for r in rows:
        base = " (BASE)" if r["exchange_rate_to_base"] == 1.0 else ""
        print(f"  {r['code']} | {r['name']} ({r['symbol']}) | 1 {r['code']} = {r['exchange_rate_to_base']} USD{base}")


def cmd_create_transaction(ledger: TransactionLedger) -> None:
    print("\n=== Create New Transaction ===")
    reference = input("Reference (e.g. T-0100): ").strip()
    if not reference:
        print("  Reference is required.")
        return

    tx_date = input("Date (YYYY-MM-DD) [today]: ").strip() or date.today().isoformat()

    sites = ledger.conn.execute("SELECT code, name FROM sites WHERE is_active=1 ORDER BY code").fetchall()
    if not sites:
        print("  No sites found.")
        return
    print("Sites:")
    for s in sites:
        print(f"  {s['code']} - {s['name']}")
    site_code = input("Site code: ").strip()

    currencies = ledger.conn.execute("SELECT code FROM currencies WHERE is_active=1 ORDER BY code").fetchall()
    print("Currencies:", ", ".join(c["code"] for c in currencies))
    currency_code = input("Currency code: ").strip()

    created_by = input("Created by (username): ").strip()
    description = input("Description: ").strip()

    lines: list[LineItem] = []
    while True:
        add = input("\nAdd a line? (y/n): ").strip().lower()
        if add != "y":
            break

        accounts = ledger.conn.execute("SELECT code, name, type FROM accounts WHERE is_active=1 ORDER BY code").fetchall()
        print("Accounts:")
        for a in accounts:
            print(f"  {a['code']} - {a['name']} ({a['type']})")
        account_code = input("Account code: ").strip()

        site_line = input(f"Site code [{site_code}]: ").strip() or site_code
        curr_line = input(f"Currency [{currency_code}]: ").strip() or currency_code
        rate = money(f"Exchange rate to base [1.0]: ") or Decimal("1.0")

        print("  1. Debit")
        print("  2. Credit")
        side = pick(["Debit", "Credit"], "Side")
        debit = Decimal("0")
        credit = Decimal("0")
        if side == 1:
            debit = money("  Debit amount: ")
        else:
            credit = money("  Credit amount: ")
        desc = input("  Line description: ").strip()

        try:
            lines.append(LineItem(
                account_id=ledger.account_id(account_code),
                site_id=ledger.site_id(site_line),
                debit_amount=debit,
                credit_amount=credit,
                currency_id=ledger.currency_id(curr_line),
                exchange_rate_to_base=rate,
                description=desc,
            ))
        except TransactionError as e:
            print(f"  Error: {e}")
            continue

    if not lines:
        print("  No lines entered. Transaction cancelled.")
        return

    try:
        tx_id = ledger.create_transaction(
            reference=reference,
            transaction_date=tx_date,
            site_code=site_code,
            currency_code=currency_code,
            created_by_username=created_by,
            description=description,
            lines=lines,
        )
        print(f"  Draft transaction created (id={tx_id}). Not yet posted.")
    except TransactionError as e:
        print(f"  Failed: {e}")


def cmd_post_transaction(ledger: TransactionLedger) -> None:
    print("\n=== Post Transaction ===")
    reference = input("Reference to post: ").strip()
    if not reference:
        return
    approver = input("Approved by (username): ").strip()
    if not approver:
        return
    try:
        ledger.post_transaction(reference, approver)
        print(f"  {reference} posted successfully.")
    except TransactionError as e:
        print(f"  Failed: {e}")


def cmd_void_transaction(ledger: TransactionLedger) -> None:
    print("\n=== Void Transaction ===")
    reference = input("Reference to void: ").strip()
    if not reference:
        return
    user = input("Voided by (username): ").strip()
    if not user:
        return
    try:
        ledger.void_transaction(reference, user)
        print(f"  {reference} voided.")
    except TransactionError as e:
        print(f"  Failed: {e}")


def cmd_view_transaction(ledger: TransactionLedger) -> None:
    print("\n=== View Transaction ===")
    reference = input("Reference: ").strip()
    if not reference:
        return
    try:
        lines = ledger.transaction_lines(reference)
        if not lines:
            print("  No lines found.")
            return
        print(f"\nTransaction {reference}:")
        total_debit = Decimal("0")
        total_credit = Decimal("0")
        for l in lines:
            print(
                f"  Line {l['line_number']}: {l['site_code']} | {l['account_code']} {l['account_name']} | "
                f"Debit {l['debit_amount']} {l['currency_code']} | Credit {l['credit_amount']} {l['currency_code']} | "
                f"{l['description']}"
            )
            total_debit += Decimal(str(l["debit_amount_base"]))
            total_credit += Decimal(str(l["credit_amount_base"]))
        print(f"  Totals (base): Debit {total_debit} | Credit {total_credit}")
    except TransactionError as e:
        print(f"  {e}")


def cmd_site_balances(ledger: TransactionLedger) -> None:
    print("\n=== Site Balances ===")
    sites = ledger.conn.execute("SELECT code, name FROM sites WHERE is_active=1 ORDER BY code").fetchall()
    for s in sites:
        print(f"\n--- {s['code']} - {s['name']} ---")
        balances = ledger.site_balances(s["code"])
        if not balances:
            print("  No posted transactions.")
            continue
        for b in balances:
            print(f"  {b['account_code']} {b['account_name']} ({b['account_type']}): {b['balance_base']}")


def cmd_all_balances(ledger: TransactionLedger) -> None:
    print("\n=== All Site Balances ===")
    balances = ledger.site_balances()
    if not balances:
        print("  No posted transactions.")
        return
    current_site = None
    for b in balances:
        if b["site_code"] != current_site:
            current_site = b["site_code"]
            print(f"\n--- {current_site} ---")
        print(f"  {b['account_code']} {b['account_name']} ({b['account_type']}): {b['balance_base']}")


def cmd_trial_balance(ledger: TransactionLedger) -> None:
    print("\n=== Trial Balance ===")
    tb = ledger.trial_balance()
    for atype, vals in tb.items():
        if atype == "grand_total":
            print(f"\nGRAND TOTAL: Debit {vals['debit']} | Credit {vals['credit']} | Balanced: {vals['balanced']}")
        else:
            print(f"{atype}: Debit {vals['debit']} | Credit {vals['credit']}")


def cmd_record_expense(ledger: TransactionLedger) -> None:
    """Record an expense: debit expense account, credit cash/bank."""
    print("\n=== Record Expense ===")
    reference = input("Reference (e.g. EXP-0100): ").strip()
    if not reference:
        return
    tx_date = input("Date (YYYY-MM-DD) [today]: ").strip() or date.today().isoformat()

    sites = ledger.conn.execute("SELECT code, name FROM sites WHERE is_active=1 ORDER BY code").fetchall()
    print("Sites:")
    for s in sites:
        print(f"  {s['code']} - {s['name']}")
    site_code = input("Site code: ").strip()

    currencies = ledger.conn.execute("SELECT code FROM currencies WHERE is_active=1 ORDER BY code").fetchall()
    print("Currencies:", ", ".join(c["code"] for c in currencies))
    currency_code = input("Currency code: ").strip()

    created_by = input("Recorded by (username): ").strip()
    description = input("Description: ").strip()

    # Debit side: expense account
    print("\n--- Debit (Expense) ---")
    expense_accounts = ledger.conn.execute(
        "SELECT code, name FROM accounts WHERE type='expense' AND is_active=1 ORDER BY code"
    ).fetchall()
    for a in expense_accounts:
        print(f"  {a['code']} - {a['name']}")
    expense_account = input("Expense account code: ").strip()
    amount = money("Expense amount: ")

    # Credit side: cash/bank account (asset)
    print("\n--- Credit (Cash/Bank) ---")
    cash_accounts = ledger.conn.execute(
        "SELECT code, name FROM accounts WHERE type='asset' AND is_active=1 ORDER BY code"
    ).fetchall()
    for a in cash_accounts:
        print(f"  {a['code']} - {a['name']}")
    cash_account = input("Cash/bank account code: ").strip()

    rate_input = input(f"Exchange rate to base [1.0]: ").strip()
    rate = Decimal(rate_input) if rate_input else Decimal("1.0")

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
            description="Cash payment for " + description,
        ),
    ]

    try:
        tx_id = ledger.create_transaction(
            reference=reference,
            transaction_date=tx_date,
            site_code=site_code,
            currency_code=currency_code,
            created_by_username=created_by,
            description="Expense: " + description,
            lines=lines,
        )
        print(f"  Expense recorded as draft (id={tx_id}). Post it to finalize.")
        post_now = input("Post now? (y/n): ").strip().lower()
        if post_now == "y":
            approver = input("Approved by (username): ").strip()
            ledger.post_transaction(reference, approver)
            print(f"  {reference} posted.")
    except TransactionError as e:
        print(f"  Failed: {e}")


def cmd_record_deposit(ledger: TransactionLedger) -> None:
    """Record a deposit: debit cash/bank, credit revenue or customer advance."""
    print("\n=== Record Deposit ===")
    reference = input("Reference (e.g. DEP-0100): ").strip()
    if not reference:
        return
    tx_date = input("Date (YYYY-MM-DD) [today]: ").strip() or date.today().isoformat()

    sites = ledger.conn.execute("SELECT code, name FROM sites WHERE is_active=1 ORDER BY code").fetchall()
    print("Sites:")
    for s in sites:
        print(f"  {s['code']} - {s['name']}")
    site_code = input("Site code: ").strip()

    currencies = ledger.conn.execute("SELECT code FROM currencies WHERE is_active=1 ORDER BY code").fetchall()
    print("Currencies:", ", ".join(c["code"] for c in currencies))
    currency_code = input("Currency code: ").strip()

    created_by = input("Recorded by (username): ").strip()
    description = input("Description: ").strip()

    # Debit side: cash/bank account (asset)
    print("\n--- Debit (Cash/Bank) ---")
    cash_accounts = ledger.conn.execute(
        "SELECT code, name FROM accounts WHERE type='asset' AND is_active=1 ORDER BY code"
    ).fetchall()
    for a in cash_accounts:
        print(f"  {a['code']} - {a['name']}")
    cash_account = input("Cash/bank account code: ").strip()
    amount = money("Deposit amount: ")

    # Credit side: revenue or liability
    print("\n--- Credit (Revenue / Liability) ---")
    credit_accounts = ledger.conn.execute(
        "SELECT code, name, type FROM accounts WHERE (type='revenue' OR type='liability') AND is_active=1 ORDER BY type, code"
    ).fetchall()
    for a in credit_accounts:
        print(f"  {a['code']} - {a['name']} ({a['type']})")
    credit_account = input("Credit account code: ").strip()

    rate_input = input(f"Exchange rate to base [1.0]: ").strip()
    rate = Decimal(rate_input) if rate_input else Decimal("1.0")

    lines = [
        LineItem(
            account_id=ledger.account_id(cash_account),
            site_id=ledger.site_id(site_code),
            debit_amount=amount,
            credit_amount=Decimal("0"),
            currency_id=ledger.currency_id(currency_code),
            exchange_rate_to_base=rate,
            description="Cash deposit: " + description,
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

    try:
        tx_id = ledger.create_transaction(
            reference=reference,
            transaction_date=tx_date,
            site_code=site_code,
            currency_code=currency_code,
            created_by_username=created_by,
            description="Deposit: " + description,
            lines=lines,
        )
        print(f"  Deposit recorded as draft (id={tx_id}). Post it to finalize.")
        post_now = input("Post now? (y/n): ").strip().lower()
        if post_now == "y":
            approver = input("Approved by (username): ").strip()
            ledger.post_transaction(reference, approver)
            print(f"  {reference} posted.")
    except TransactionError as e:
        print(f"  Failed: {e}")


def cmd_transaction_history(ledger: TransactionLedger) -> None:
    print("\n=== Transaction History ===")
    status = input("Filter by status (draft/posted/voided, blank=all): ").strip() or None
    rows = ledger.transaction_summary(status=status)
    if not rows:
        print("  No transactions found.")
        return
    for t in rows:
        print(
            f"  {t['reference']} | {t['transaction_date']} | {t['site_code']} | {t['currency_code']} | "
            f"{t['status']} | {t['description']} | Debit {t['total_debit_base']} | Credit {t['total_credit_base']}"
        )


def cmd_seed_database(ledger: TransactionLedger) -> None:
    print("\n=== Re-seed Database ===")
    confirm = input("This will wipe all data and reload seed data. Type 'YES' to confirm: ").strip()
    if confirm != "YES":
        print("  Cancelled.")
        return
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    with open("schema.sql", "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    with open("seed.sql", "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()
    print("  Database re-seeded.")


# ------------------------------------------------------------------
# Main menu
# ------------------------------------------------------------------
MENU = [
    ("List sites", cmd_list_sites),
    ("List chart of accounts", cmd_list_accounts),
    ("List currencies", cmd_list_currencies),
    ("Create new transaction", cmd_create_transaction),
    ("Post a draft transaction", cmd_post_transaction),
    ("Void a posted transaction", cmd_void_transaction),
    ("View a transaction", cmd_view_transaction),
    ("View site balances", cmd_site_balances),
    ("View all site balances", cmd_all_balances),
    ("View trial balance", cmd_trial_balance),
    ("View transaction history", cmd_transaction_history),
    ("Record expense", cmd_record_expense),
    ("Record deposit", cmd_record_deposit),
    ("Re-seed database (wipe data)", cmd_seed_database),
    ("Exit", None),
]


def main() -> None:
    print("=" * 60)
    print("  MULTI-SITE MONETARY TRANSACTION TRACKING SYSTEM")
    print("  Accounting Department")
    print("=" * 60)

    try:
        ledger = TransactionLedger(DB_PATH)
    except Exception as e:
        print(f"Failed to open database: {e}")
        print("Run 'python demo.py' first to create the database.")
        return

    while True:
        print("\n--- Main Menu ---")
        for i, (label, _) in enumerate(MENU, 1):
            print(f"  {i}. {label}")
        choice = input("\nSelect option: ").strip()
        try:
            idx = int(choice) - 1
            if not (0 <= idx < len(MENU)):
                raise ValueError
        except ValueError:
            print("  Invalid option.")
            continue

        label, action = MENU[idx]
        if action is None:
            print("  Goodbye.")
            break

        try:
            action(ledger)
        except Exception as e:
            print(f"  Error: {e}")
        press_enter()

    ledger.close()


if __name__ == "__main__":
    main()
