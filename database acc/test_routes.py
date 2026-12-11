from app import app

client = app.test_client()

# Login first
r = client.post('/login', data={'username': 'admin1', 'password': 'admin1'}, follow_redirects=True)
print('Login admin1:', r.status_code)

# Now test all pages with the same client (cookies should persist)
print('Dashboard:', client.get('/').status_code)

for site in ['SITE-TG', 'SITE-GH', 'SITE-LN', 'SITE-CA', 'SITE-UK']:
    print(f'Site {site}:', client.get(f'/site/{site}').status_code)

print('Admin approvals:', client.get('/admin/approvals').status_code)
print('Expense page:', client.get('/expense/new').status_code)
print('Deposit page:', client.get('/deposit/new').status_code)
print('Trial balance:', client.get('/trial-balance').status_code)
print('Webhook logs:', client.get('/webhooks').status_code)
print('Transactions list:', client.get('/transactions').status_code)
print('New transaction page:', client.get('/transaction/new').status_code)
print('Reversing entries:', client.get('/reversing').status_code)
print('Audit trail:', client.get('/audit').status_code)
print('Balances:', client.get('/balances').status_code)
print('Sites list:', client.get('/sites').status_code)
print('Accounts list:', client.get('/accounts').status_code)
print('Currencies list:', client.get('/currencies').status_code)

# Test API webhook endpoint
payload = '{"id":"evt_test2","type":"payment.success","data":{"object":{"amount":100000,"fee":3000,"net":97000,"currency":"gbp","reference":"test_ref2"}}}'
r = client.post('/api/webhook/stripe', 
    data=payload,
    content_type='application/json',
    headers={'X-Signature': 'test'})
print('Webhook API:', r.status_code, r.get_json())

print()
print('All route tests completed!')
