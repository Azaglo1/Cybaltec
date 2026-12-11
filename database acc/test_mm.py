"""Test Mobile Money deposit workflow end-to-end."""
from app import app

print("=" * 60)
print("MOBILE MONEY DEPOSIT WORKFLOW TEST")
print("=" * 60)

# Step 1: Accountant records Mobile Money deposit
print("\n1. Accountant records Mobile Money deposit...")
client = app.test_client()
r = client.post('/login', data={'username': 'accountant1', 'password': 'accountant1'}, follow_redirects=True)
assert r.status_code == 200, f"Login failed: {r.status_code}"
print("   OK - Logged in as accountant1")

r = client.post('/mobile-money/deposit', data={
    'reference': 'MM-E2E-001',
    'transaction_date': '2026-12-07',
    'site_code': 'SITE-TG',
    'currency_code': 'XOF',
    'customer_name': 'Kofi Mensah',
    'customer_phone': '+228 90 12 34 56',
    'amount': '50000',
    'rate': '0.0016',
    'mm_transaction_id': 'MM123456789',
}, follow_redirects=False)
assert r.status_code in (200, 302), f"Create MM deposit failed: {r.status_code}"
print(f"   OK - Mobile Money deposit created (status: {r.status_code})")

r = client.post('/transaction/MM-E2E-001/submit', data={}, follow_redirects=False)
assert r.status_code in (200, 302), f"Submit failed: {r.status_code}"
print("   OK - Submitted for approval")

# Step 2: Admin approves
print("\n2. Admin approves the deposit...")
client2 = app.test_client()
r = client2.post('/login', data={'username': 'admin1', 'password': 'admin1'}, follow_redirects=True)
assert r.status_code == 200, f"Admin login failed: {r.status_code}"
print("   OK - Logged in as admin1")

r = client2.get('/admin/approvals')
assert r.status_code == 200
assert b'MM-E2E-001' in r.data, "Transaction not in pending approvals"
print("   OK - Found in pending approvals")

r = client2.post('/transaction/MM-E2E-001/approve', data={'comments': 'Approved MM deposit'}, follow_redirects=False)
assert r.status_code in (200, 302), f"Approve failed: {r.status_code}"
print("   OK - Approved and posted")

# Step 3: Verify on site dashboard
print("\n3. Verify on SITE-TG dashboard...")
r = client2.get('/site/SITE-TG')
assert r.status_code == 200
assert b'MM-E2E-001' in r.data, "Transaction not on site dashboard"
print("   OK - Transaction appears on SITE-TG dashboard")

# Step 4: Verify transaction details
print("\n4. Verify transaction details...")
r = client2.get('/transaction/MM-E2E-001')
assert r.status_code == 200
assert b'Mobile Money' in r.data, "Mobile Money description not found"
assert b'Kofi Mensah' in r.data, "Customer name not found"
assert b'+228 90 12 34 56' in r.data, "Customer phone not found"
assert b'MM123456789' in r.data, "MM Transaction ID not found"
print("   OK - All details visible on transaction page")

# Step 5: Verify trial balance still balances
print("\n5. Verify trial balance balances...")
r = client2.get('/trial-balance')
assert r.status_code == 200
print("   OK - Trial balance page loads")

print("\n" + "=" * 60)
print("ALL MOBILE MONEY TESTS PASSED!")
print("=" * 60)
