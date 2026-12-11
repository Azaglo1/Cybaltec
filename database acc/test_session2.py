from app import app

client = app.test_client()

# Login
r = client.post('/login', data={'username': 'admin1', 'password': 'admin1'}, follow_redirects=False)
print("Login status:", r.status_code)
print("Set-Cookie header:", r.headers.get('Set-Cookie'))
print("Location header:", r.headers.get('Location'))

# Follow redirect manually
if r.headers.get('Location'):
    r2 = client.get(r.headers['Location'])
    print("Follow redirect status:", r2.status_code)
    print("Set-Cookie header 2:", r2.headers.get('Set-Cookie'))

# Try accessing dashboard directly
r3 = client.get('/')
print("Dashboard status:", r3.status_code)
