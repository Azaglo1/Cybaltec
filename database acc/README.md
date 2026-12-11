# Multi-Site Monetary Transaction Tracking System

A double-entry accounting database that tracks all monetary transactions across multiple sites. Built on SQLite with a Python access layer, CLI menu, and Flask web UI.

## Files

| File | Purpose |
|------|---------|
| `schema.sql` | Database schema: sites, accounts, currencies, users, transactions, transaction_lines, approvals, views, triggers |
| `seed.sql` | Sample data: 5 sites, chart of accounts, 4 currencies, 5 users, 4 posted transactions |
| `ledger.py` | Python backend: create/submit/approve/void transactions, balances, summary, trial balance |
| `cli.py` | Interactive menu system (no Flask required) |
| `app.py` | Flask web UI (browser-based) |
| `demo.py` | Runnable demonstration |
| `query.py` | Direct database inspection |
| `templates/` | HTML templates for the web UI |
| `setup.bat` | One-time setup (installs Flask + initializes DB) |
| `start_cli.bat` | Launch the CLI menu system |
| `start_web.bat` | Launch the web UI |
| `requirements.txt` | Python dependencies |

## Workflow

Every transaction follows this lifecycle:

1. **Create** (accountant) — enters a draft transaction (double-entry, debits must equal credits)
2. **Submit** (accountant) — submits the draft for admin approval (status: `pending`)
3. **Approve** (admin) — admin reviews and approves, posting the transaction (status: `posted`)
4. **Void** (admin) — voids a posted transaction (status: `voided`)

Only **approved/posted** transactions appear on site dashboards and in balances.

## Quick Start

```powershell
# One-time setup
.\setup.bat

# Web UI (recommended)
.\start_web.bat
# Then open: http://127.0.0.1:5000

# Or CLI menu
.\start_cli.bat
```

## Web UI Features

- **Dashboard** — overview of all posted transactions + trial balance
- **Sites / Chart of Accounts / Currencies** — reference data
- **New Transaction** — create a custom double-entry transaction
- **Record Expense** — debit expense, credit cash/bank (money going out)
- **Record Deposit** — debit cash/bank, credit revenue/liability (money coming in)
- **Site Dashboards** — one per site (SITE-001 through SITE-005). Shows only that site's posted transactions and balances.
- **Admin Approvals** — admin reviews pending transactions and approves/posts them

## Site Links (5 web apps)

From the top navigation, click any site code to open that site's dashboard:
- SITE-001 — Head Office - New York
- SITE-002 — London Branch
- SITE-003 — Tokyo Branch
- SITE-004 — Berlin Branch
- SITE-005 — Sydney Branch

Each site dashboard reflects only approved transactions for that site.

## CLI Menu

Run `python cli.py` for an interactive text menu:
- List sites, accounts, currencies
- Create / submit / approve / void transactions
- Record expense / record deposit
- View site balances, all balances, trial balance, transaction history

## Running the Demo

```powershell
python demo.py
```

Recreates `transactions.db` from schema + seed, then demonstrates the full submit → approve workflow.

## Key Guarantees

- **Double-entry enforcement**: debits must equal credits in base currency
- **Multi-currency**: each line stores original currency, exchange rate, and base-currency equivalent
- **Multi-site**: every line and transaction is tagged to a site
- **Admin approval**: transactions only post after admin approval
- **Audit trail**: all submit/approve/void actions recorded with user and timestamp
- **Trial balance**: verifies debits == credits across all posted transactions
