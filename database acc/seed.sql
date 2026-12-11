-- Seed data for Multi-Site Monetary Transaction Tracking System
-- 5 Sites: Togo, Ghana, London, Canada, UK

-- Currencies (USD is base)
INSERT OR IGNORE INTO currencies (code, name, symbol, is_base, exchange_rate_to_base) VALUES
('USD', 'US Dollar', '$', 1, 1.0),
('XOF', 'West African CFA Franc', 'FCFA', 0, 0.0016),
('GHS', 'Ghanaian Cedi', 'GH₵', 0, 0.065),
('GBP', 'British Pound', '£', 0, 1.27),
('CAD', 'Canadian Dollar', 'C$', 0, 0.74);

-- Sites (5 sites as requested)
INSERT OR IGNORE INTO sites (code, name, address, city, country, currency_code) VALUES
('SITE-TG', 'Togo Branch', 'Avenue de l Independente', 'Lome', 'Togo', 'XOF'),
('SITE-GH', 'Ghana Branch', 'Ring Road Central', 'Accra', 'Ghana', 'GHS'),
('SITE-LN', 'London Branch', '45 Oxford Street', 'London', 'UK', 'GBP'),
('SITE-CA', 'Canada Branch', '100 Queen Street West', 'Toronto', 'Canada', 'CAD'),
('SITE-UK', 'UK Head Office', '10 Downing Street', 'London', 'United Kingdom', 'GBP');

-- Users with RBAC (password = username for demo)
INSERT OR IGNORE INTO users (username, password_hash, full_name, email, role) VALUES
('accountant1', 'pbkdf2:sha256:1000000$ZfudgsTNLTcWFG3r$c912146c16684b1175df30f720b60980cf56e0a3e0219ad4918d8ab59f1e3e45', 'John Accountant', 'john@company.com', 'accountant'),
('manager1', 'pbkdf2:sha256:1000000$cNWkrLOEBcloDQJL$e9d87e2842a0249b052f0025091b73f646c66ae270e5e9bfe55d39f42ce8eac5', 'Alice Manager', 'alice@company.com', 'manager'),
('admin1', 'pbkdf2:sha256:1000000$77ivtQ16DcX0UE0T$bf0303ab07e1ee6345c76362f9f3d6d49340f0c5aff3c5de8ea1cedf4b90e780', 'Admin User', 'admin@company.com', 'admin'),
('auditor1', 'pbkdf2:sha256:1000000$Nm69GFztpCDTJt6c$e4e01a5175db73ef8a866a83a81d735398d1b224d4fcb358a66b20ef79b10b0c', 'Bob Auditor', 'bob@company.com', 'auditor'),
('viewer1', 'pbkdf2:sha256:1000000$3vdXA1BQfJGVNK7O$2fb8142f8c599a1a2918e8aa87e6fb5a51aa88af28fb5be2a424646cd57c5977', 'Rachel Viewer', 'rachel@company.com', 'viewer');

-- Payment Gateway Configuration
INSERT OR IGNORE INTO payment_gateways (name, webhook_url, secret_key, is_active) VALUES
('stripe', 'https://api.company.com/webhooks/stripe', 'sk_live_stripe_secret', 1),
('flutterwave', 'https://api.company.com/webhooks/flutterwave', 'flw_secret_key', 1),
('paystack', 'https://api.company.com/webhooks/paystack', 'sk_live_paystack_secret', 1);

-- Chart of Accounts
INSERT OR IGNORE INTO accounts (code, name, type, parent_id) VALUES
-- Assets
('1000', 'Assets', 'asset', NULL),
('1100', 'Cash on Hand', 'asset', 1),
('1110', 'Cash - USD', 'asset', 2),
('1120', 'Cash - XOF', 'asset', 2),
('1130', 'Cash - GHS', 'asset', 2),
('1140', 'Cash - GBP', 'asset', 2),
('1150', 'Cash - CAD', 'asset', 2),
('1200', 'Accounts Receivable', 'asset', 1),
('1300', 'Bank / Gateway Clearing', 'asset', 1),
('1310', 'Stripe Clearing Account', 'asset', 3),
('1320', 'Flutterwave Clearing Account', 'asset', 3),
('1330', 'Paystack Clearing Account', 'asset', 3),
('1400', 'Inventory', 'asset', 1),
('1500', 'Fixed Assets', 'asset', 1),
-- Liabilities
('2000', 'Liabilities', 'liability', NULL),
('2100', 'Accounts Payable', 'liability', 2),
('2200', 'Tax Payable', 'liability', 2),
('2300', 'Loans Payable', 'liability', 2),
-- Equity
('3000', 'Equity', 'equity', NULL),
('3100', 'Retained Earnings', 'equity', 3),
('3200', 'Share Capital', 'equity', 3),
-- Revenue
('4000', 'Revenue', 'revenue', NULL),
('4100', 'Website Sales Revenue', 'revenue', 4),
('4200', 'Service Revenue', 'revenue', 4),
('4300', 'Mobile Money Revenue', 'revenue', 4),
-- Expenses
('5000', 'Expenses', 'expense', NULL),
('5100', 'Rent Expense', 'expense', 5),
('5200', 'Salaries Expense', 'expense', 5),
('5300', 'Utilities Expense', 'expense', 5),
('5400', 'Office Supplies Expense', 'expense', 5),
('5500', 'Payment Gateway Fees Expense', 'expense', 5),
('5600', 'Bank Charges Expense', 'expense', 5);

-- ============================================================================
-- SAMPLE TRANSACTIONS (all posted via the approval workflow)
-- ============================================================================

-- T-0001: Togo Branch - Office supplies purchase (XOF)
INSERT INTO transactions (reference, transaction_date, site_id, currency_id, status, source, description, created_by, posted_at, posted_by)
VALUES ('T-0001', '2026-12-01', 1, 2, 'posted', 'manual', 'Office supplies purchase - Togo Branch', 1, datetime('now'), 3);
INSERT INTO transaction_approvals (transaction_id, user_id, action, comments) VALUES
((SELECT id FROM transactions WHERE reference = 'T-0001'), 3, 'approve', 'Approved and posted by admin');

INSERT INTO transaction_lines (transaction_id, line_number, site_id, account_id, debit_amount, credit_amount, currency_id, exchange_rate_to_base, debit_amount_base, credit_amount_base, description)
VALUES
((SELECT id FROM transactions WHERE reference = 'T-0001'), 1, 1, (SELECT id FROM accounts WHERE code = '5400'), 50000.00, 0.00, 2, 0.0016, 80.00, 0.00, 'Office supplies FCFA 50,000'),
((SELECT id FROM transactions WHERE reference = 'T-0001'), 2, 1, (SELECT id FROM accounts WHERE code = '1120'), 0.00, 50000.00, 2, 0.0016, 0.00, 80.00, 'Cash payment FCFA 50,000');

-- T-0002: Ghana Branch - Sales revenue (GHS)
INSERT INTO transactions (reference, transaction_date, site_id, currency_id, status, source, description, created_by, posted_at, posted_by)
VALUES ('T-0002', '2026-12-02', 2, 3, 'posted', 'manual', 'Product sales - Ghana Branch', 1, datetime('now'), 3);
INSERT INTO transaction_approvals (transaction_id, user_id, action, comments) VALUES
((SELECT id FROM transactions WHERE reference = 'T-0002'), 3, 'approve', 'Approved and posted by admin');

INSERT INTO transaction_lines (transaction_id, line_number, site_id, account_id, debit_amount, credit_amount, currency_id, exchange_rate_to_base, debit_amount_base, credit_amount_base, description)
VALUES
((SELECT id FROM transactions WHERE reference = 'T-0002'), 1, 2, (SELECT id FROM accounts WHERE code = '1130'), 2000.00, 0.00, 3, 0.065, 130.00, 0.00, 'Cash received GHS 2,000'),
((SELECT id FROM transactions WHERE reference = 'T-0002'), 2, 2, (SELECT id FROM accounts WHERE code = '4100'), 0.00, 2000.00, 3, 0.065, 0.00, 130.00, 'Sales revenue GHS 2,000');

-- T-0003: London Branch - Rent expense (GBP)
INSERT INTO transactions (reference, transaction_date, site_id, currency_id, status, source, description, created_by, posted_at, posted_by)
VALUES ('T-0003', '2026-12-03', 3, 4, 'posted', 'manual', 'Monthly rent - London Branch', 1, datetime('now'), 3);
INSERT INTO transaction_approvals (transaction_id, user_id, action, comments) VALUES
((SELECT id FROM transactions WHERE reference = 'T-0003'), 3, 'approve', 'Approved and posted by admin');

INSERT INTO transaction_lines (transaction_id, line_number, site_id, account_id, debit_amount, credit_amount, currency_id, exchange_rate_to_base, debit_amount_base, credit_amount_base, description)
VALUES
((SELECT id FROM transactions WHERE reference = 'T-0003'), 1, 3, (SELECT id FROM accounts WHERE code = '5100'), 1500.00, 0.00, 4, 1.27, 1905.00, 0.00, 'Rent GBP 1,500'),
((SELECT id FROM transactions WHERE reference = 'T-0003'), 2, 3, (SELECT id FROM accounts WHERE code = '1140'), 0.00, 1500.00, 4, 1.27, 0.00, 1905.00, 'Cash payment GBP 1,500');

-- T-0004: Canada Branch - Utilities expense (CAD)
INSERT INTO transactions (reference, transaction_date, site_id, currency_id, status, source, description, created_by, posted_at, posted_by)
VALUES ('T-0004', '2026-12-04', 4, 5, 'posted', 'manual', 'Utilities expense - Canada Branch', 1, datetime('now'), 3);
INSERT INTO transaction_approvals (transaction_id, user_id, action, comments) VALUES
((SELECT id FROM transactions WHERE reference = 'T-0004'), 3, 'approve', 'Approved and posted by admin');

INSERT INTO transaction_lines (transaction_id, line_number, site_id, account_id, debit_amount, credit_amount, currency_id, exchange_rate_to_base, debit_amount_base, credit_amount_base, description)
VALUES
((SELECT id FROM transactions WHERE reference = 'T-0004'), 1, 4, (SELECT id FROM accounts WHERE code = '5300'), 800.00, 0.00, 5, 0.74, 592.00, 0.00, 'Utilities CAD 800'),
((SELECT id FROM transactions WHERE reference = 'T-0004'), 2, 4, (SELECT id FROM accounts WHERE code = '1150'), 0.00, 800.00, 5, 0.74, 0.00, 592.00, 'Cash payment CAD 800');

-- T-0005: UK Head Office - Website sales via Stripe webhook (GBP)
-- This simulates the payment gateway webhook flow:
-- Debit Bank/Gateway Clearing (Net Amount)
-- Debit Payment Gateway Fees Expense (Fee)
-- Credit Website Sales Revenue (Gross Amount)
INSERT INTO transactions (reference, transaction_date, site_id, currency_id, status, source, description, external_reference, created_by, posted_at, posted_by)
VALUES ('T-0005', '2026-12-05', 5, 4, 'posted', 'webhook', 'Website sales via Stripe - Gross £1000, Fee £30, Net £970', 'stripe_evt_001', 3, datetime('now'), 3);
INSERT INTO transaction_approvals (transaction_id, user_id, action, comments) VALUES
((SELECT id FROM transactions WHERE reference = 'T-0005'), 3, 'approve', 'Auto-posted from Stripe webhook');

INSERT INTO transaction_lines (transaction_id, line_number, site_id, account_id, debit_amount, credit_amount, currency_id, exchange_rate_to_base, debit_amount_base, credit_amount_base, description)
VALUES
((SELECT id FROM transactions WHERE reference = 'T-0005'), 1, 5, (SELECT id FROM accounts WHERE code = '1310'), 970.00, 0.00, 4, 1.27, 1231.90, 0.00, 'Stripe Clearing - Net Amount GBP 970'),
((SELECT id FROM transactions WHERE reference = 'T-0005'), 2, 5, (SELECT id FROM accounts WHERE code = '5500'), 30.00, 0.00, 4, 1.27, 38.10, 0.00, 'Payment Gateway Fee GBP 30'),
((SELECT id FROM transactions WHERE reference = 'T-0005'), 3, 5, (SELECT id FROM accounts WHERE code = '4100'), 0.00, 1000.00, 4, 1.27, 0.00, 1270.00, 'Website Sales Revenue GBP 1,000');

-- Payment webhook log for T-0005
INSERT INTO payment_webhooks (gateway, event_type, payload, signature, is_processed, processed_at, processed_by, transaction_id)
VALUES ('stripe', 'payment.success', '{"id":"evt_001","type":"payment.success","data":{"object":{"amount":100000,"fee":3000,"net":97000,"currency":"gbp","reference":"stripe_evt_001"}}}', 'sig_stripe_001', 1, datetime('now'), 3, (SELECT id FROM transactions WHERE reference = 'T-0005'));
