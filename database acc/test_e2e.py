"""End-to-end workflow test for the Multi-Site Accounting System."""
from app import app

print("=" * 60)
print("END-TO-END WORKFLOW TEST")
print("=" * 60)

# Step 1-3: Accountant creates and submits transaction
print("\n1-3. Accountant creates and submits expense transaction...")
client = app.test_client()
r = client.post('/login', data={'username': 'accountant1', 'password': 'accountant1'}, follow_redirects=True)
assert r.status_code == 200, f"Login failed: {r.status_code}"
print("   OK - Logged in as accountant1")

r = client.post('/expense/new', data={
    'reference': 'EXP-E2E-001',
    'transaction_date': '2026-12-07',
    'site_code': 'SITE-TG',
    'currency_code': 'XOF',
    'expense_account': '5400',
    'cash_account': '1120',
    'amount': '100000',
    'rate': '0.0016',
    'description': 'Office supplies - E2E test',
}, follow_redirects=False)
assert r.status_code in (200, 302), f"Create expense failed: {r.status_code}"
print("   OK - Expense created")

r = client.post('/transaction/EXP-E2E-001/submit', data={}, follow_redirects=False)
assert r.status_code in (200, 302), f"Submit failed: {r.status_code}"
print("   OK - Submitted for approval")

# Step 4-9: Admin approves and verifies
print("\n4-9. Admin approves and verifies...")
client2 = app.test_client()  # Fresh client for admin session
r = client2.post('/login', data={'username': 'admin1', 'password': 'admin1'}, follow_redirects=True)
assert r.status_code == 200, f"Admin login failed: {r.status_code}"
print("   OK - Logged in as admin1")

r = client2.get('/admin/approvals')
assert r.status_code == 200, f"Pending approvals failed: {r.status_code}"
assert b'EXP-E2E-001' in r.data, "Transaction not found in pending approvals"
print("   OK - Transaction found in pending approvals")

r = client2.post('/transaction/EXP-E2E-001/approve', data={'comments': 'Approved for E2E test'}, follow_redirects=False)
assert r.status_code in (200, 302), f"Approve failed: {r.status_code}"
print("   OK - Transaction approved and posted")

r = client2.get('/site/SITE-TG')
assert r.status_code == 200
assert b'EXP-E2E-001' in r.data, "Transaction not found on site dashboard"
print("   OK - Transaction appears on SITE-TG dashboard")

r = client2.post('/transaction/EXP-E2E-001/void', data={'comments': 'E2E test void'}, follow_redirects=False)
assert r.status_code in (200, 302), f"Void failed: {r.status_code}"
print("   OK - Transaction voided, reversing entry created")

r = client2.get('/reversing')
assert r.status_code == 200
assert b'REV-EXP-E2E-001' in r.data, "Reversing entry not found"
print("   OK - Reversing entry found")

r = client2.get('/trial-balance')
assert r.status_code == 200
print("   OK - Trial balance page loads")

print("\n" + "=" * 60)
print("ALL E2E TESTS PASSED!")
print("=" * 60)
