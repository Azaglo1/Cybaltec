from app import app

client = app.test_client()

# Check cookie jar before login
print("Cookies before login:", list(client.cookie_jar))

# Login
r = client.post('/login', data={'username': 'admin1', 'password': 'admin1'}, follow_redirects=True)
print("Login response status:", r.status_code)
print("Cookies after login:", list(client.cookie_jar))

# Check if session is set
with client.session_transaction() as sess:
    print("Session _user_id:", sess.get('_user_id'))

# Try accessing dashboard
r = client.get('/')
print("Dashboard status:", r.status_code)
print("Cookies after dashboard:", list(client.cookie_jar))
