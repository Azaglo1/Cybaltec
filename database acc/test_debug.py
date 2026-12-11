"""Debug the e2e test."""
from app import app

client = app.test_client()

# Login as accountant
r = client.post('/login', data={'username': 'accountant1', 'password': 'accountant1'}, follow_redirects=True)
print("Login accountant:", r.status_code)

# Create draft expense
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
print("Create expense:", r.status_code, r.headers.get('Location'))

# Submit for approval
r = client.post('/transaction/EXP-E2E-001/submit', data={}, follow_redirects=False)
print("Submit:", r.status_code, r.headers.get('Location'))

# Login as admin
r = client.post('/login', data={'username': 'admin1', 'password': 'admin1'}, follow_redirects=True)
print("Login admin:", r.status_code)

# Check pending approvals
r = client.get('/admin/approvals')
print("Pending approvals:", r.status_code)
print("Response data length:", len(r.data))
print("Contains EXP-E2E-001:", b'EXP-E2E-001' in r.data)
print("Contains pending:", b'pending' in r.data.lower() or b'Pending' in r.data)
