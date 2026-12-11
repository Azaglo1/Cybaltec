-- Multi-Site Monetary Transaction Tracking System
-- Production-ready schema with RBAC, webhook processing, reversing entries

PRAGMA foreign_keys = ON;

-- ============================================================================
-- SITES (5 sites: Togo, Ghana, London, Canada, UK)
-- ============================================================================
CREATE TABLE IF NOT EXISTS sites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    address TEXT,
    city TEXT,
    country TEXT,
    currency_code TEXT NOT NULL DEFAULT 'USD',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================================
-- CHART OF ACCOUNTS (hierarchical)
-- ============================================================================
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('asset','liability','equity','revenue','expense')),
    parent_id INTEGER,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (parent_id) REFERENCES accounts(id)
);

-- ============================================================================
-- CURRENCIES
-- ============================================================================
CREATE TABLE IF NOT EXISTS currencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    symbol TEXT NOT NULL,
    is_base INTEGER NOT NULL DEFAULT 0,
    exchange_rate_to_base REAL NOT NULL DEFAULT 1.0,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================================
-- USERS (RBAC: accountant, manager, admin, auditor, viewer)
-- ============================================================================
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT,
    role TEXT NOT NULL CHECK (role IN ('accountant','manager','admin','auditor','viewer')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================================
-- TRANSACTIONS (header)
-- Status lifecycle: draft -> pending -> posted -> voided
-- No DELETE allowed; use reversing entries instead
-- ============================================================================
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,
    transaction_date TEXT NOT NULL,
    site_id INTEGER NOT NULL,
    currency_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','pending','posted','voided')),
    source TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('manual','webhook','api','reverse')),
    description TEXT,
    external_reference TEXT,  -- payment gateway reference
    created_by INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    submitted_at TEXT,
    submitted_by INTEGER,
    posted_at TEXT,
    posted_by INTEGER,
    voided_at TEXT,
    voided_by INTEGER,
    reversing_entry_id INTEGER,  -- links to the reversing transaction
    FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE RESTRICT,
    FOREIGN KEY (currency_id) REFERENCES currencies(id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (submitted_by) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (posted_by) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (voided_by) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (reversing_entry_id) REFERENCES transactions(id) ON DELETE RESTRICT
);

-- ============================================================================
-- TRANSACTION LINES (double-entry legs)
-- Each transaction must balance: sum(debit_base) = sum(credit_base)
-- ============================================================================
CREATE TABLE IF NOT EXISTS transaction_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL,
    line_number INTEGER NOT NULL,
    site_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,
    debit_amount REAL NOT NULL DEFAULT 0,
    credit_amount REAL NOT NULL DEFAULT 0,
    currency_id INTEGER NOT NULL,
    exchange_rate_to_base REAL NOT NULL DEFAULT 1.0,
    debit_amount_base REAL NOT NULL DEFAULT 0,
    credit_amount_base REAL NOT NULL DEFAULT 0,
    description TEXT,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id) ON DELETE RESTRICT,
    FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE RESTRICT,
    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE RESTRICT,
    FOREIGN KEY (currency_id) REFERENCES currencies(id) ON DELETE RESTRICT
);

-- ============================================================================
-- AUDIT TRAIL (immutable log of all state changes)
-- ============================================================================
CREATE TABLE IF NOT EXISTS transaction_approvals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('create','submit','approve','reject','void','reverse')),
    comments TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (transaction_id) REFERENCES transactions(id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
);

-- ============================================================================
-- PAYMENT WEBHOOKS (incoming from payment gateways)
-- Logs all webhook payloads for audit and idempotency
-- ============================================================================
CREATE TABLE IF NOT EXISTS payment_webhooks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    gateway TEXT NOT NULL,  -- e.g., 'stripe', 'flutterwave', 'paystack'
    event_type TEXT NOT NULL,  -- e.g., 'payment.success', 'payment.failed'
    payload TEXT NOT NULL,  -- raw JSON payload
    signature TEXT,  -- webhook signature for verification
    is_processed INTEGER NOT NULL DEFAULT 0,
    processed_at TEXT,
    processed_by INTEGER,
    transaction_id INTEGER,  -- links to created transaction
    received_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (processed_by) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id) ON DELETE RESTRICT
);

-- ============================================================================
-- PAYMENT GATEWAY CONFIGURATION
-- ============================================================================
CREATE TABLE IF NOT EXISTS payment_gateways (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    webhook_url TEXT,
    secret_key TEXT,
    public_key TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============================================================================
-- INDEXES FOR PERFORMANCE
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_transactions_site_date ON transactions(site_id, transaction_date);
CREATE INDEX IF NOT EXISTS idx_transactions_status ON transactions(status);
CREATE INDEX IF NOT EXISTS idx_transactions_reference ON transactions(reference);
CREATE INDEX IF NOT EXISTS idx_transactions_source ON transactions(source);
CREATE INDEX IF NOT EXISTS idx_transactions_created_by ON transactions(created_by);
CREATE INDEX IF NOT EXISTS idx_transaction_lines_account ON transaction_lines(account_id);
CREATE INDEX IF NOT EXISTS idx_transaction_lines_txn ON transaction_lines(transaction_id);
CREATE INDEX IF NOT EXISTS idx_transaction_lines_site ON transaction_lines(site_id);
CREATE INDEX IF NOT EXISTS idx_accounts_type ON accounts(type);
CREATE INDEX IF NOT EXISTS idx_accounts_code ON accounts(code);
CREATE INDEX IF NOT EXISTS idx_approvals_txn ON transaction_approvals(transaction_id);
CREATE INDEX IF NOT EXISTS idx_webhooks_gateway ON payment_webhooks(gateway, is_processed);
CREATE INDEX IF NOT EXISTS idx_webhooks_received ON payment_webhooks(received_at);

-- ============================================================================
-- TRIGGERS
-- ============================================================================
CREATE TRIGGER IF NOT EXISTS trg_sites_updated_at
AFTER UPDATE ON sites
BEGIN
    UPDATE sites SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trg_transactions_updated_at
AFTER UPDATE ON transactions
BEGIN
    UPDATE transactions SET updated_at = datetime('now') WHERE id = NEW.id;
END;

-- ============================================================================
-- VIEWS
-- ============================================================================

-- Site balance by account (posted transactions only)
CREATE VIEW IF NOT EXISTS v_site_account_balance AS
SELECT
    s.id AS site_id,
    s.code AS site_code,
    s.name AS site_name,
    a.id AS account_id,
    a.code AS account_code,
    a.name AS account_name,
    a.type AS account_type,
    SUM(tl.debit_amount_base - tl.credit_amount_base) AS balance_base,
    COUNT(DISTINCT tl.transaction_id) AS transaction_count
FROM transaction_lines tl
JOIN transactions t ON tl.transaction_id = t.id
JOIN sites s ON tl.site_id = s.id
JOIN accounts a ON tl.account_id = a.id
WHERE t.status = 'posted'
GROUP BY s.id, a.id;

-- Transaction summary with totals
CREATE VIEW IF NOT EXISTS v_transaction_summary AS
SELECT
    t.id,
    t.reference,
    t.transaction_date,
    s.code AS site_code,
    s.name AS site_name,
    c.code AS currency_code,
    t.status,
    t.source,
    t.description,
    t.external_reference,
    SUM(tl.debit_amount_base) AS total_debit_base,
    SUM(tl.credit_amount_base) AS total_credit_base,
    u.full_name AS created_by,
    p.full_name AS posted_by,
    t.posted_at
FROM transactions t
JOIN sites s ON t.site_id = s.id
JOIN currencies c ON t.currency_id = c.id
JOIN users u ON t.created_by = u.id
LEFT JOIN users p ON t.posted_by = p.id
JOIN transaction_lines tl ON tl.transaction_id = t.id
GROUP BY t.id;

-- Pending transactions for admin approval
CREATE VIEW IF NOT EXISTS v_pending_approvals AS
SELECT
    t.id,
    t.reference,
    t.transaction_date,
    s.code AS site_code,
    s.name AS site_name,
    c.code AS currency_code,
    t.description,
    u.full_name AS submitted_by,
    t.submitted_at,
    SUM(tl.debit_amount_base) AS total_debit_base,
    SUM(tl.credit_amount_base) AS total_credit_base
FROM transactions t
JOIN sites s ON t.site_id = s.id
JOIN currencies c ON t.currency_id = c.id
JOIN users u ON t.submitted_by = u.id
JOIN transaction_lines tl ON tl.transaction_id = t.id
WHERE t.status = 'pending'
GROUP BY t.id
ORDER BY t.submitted_at ASC;

-- Reversing entries linked to original transactions
CREATE VIEW IF NOT EXISTS v_reversing_entries AS
SELECT
    t.id,
    t.reference,
    t.transaction_date,
    s.code AS site_code,
    t.description,
    t.reversing_entry_id,
    orig.reference AS original_reference,
    u.full_name AS voided_by,
    t.voided_at
FROM transactions t
JOIN sites s ON t.site_id = s.id
JOIN users u ON t.created_by = u.id
LEFT JOIN transactions orig ON t.reversing_entry_id = orig.id
WHERE t.reversing_entry_id IS NOT NULL
ORDER BY t.transaction_date DESC;
