#!/usr/bin/env python3
"""Generate password hashes using pbkdf2 (more compatible)."""

from werkzeug.security import generate_password_hash

users = [
    ('accountant1', 'John Accountant', 'john@company.com', 'accountant'),
    ('manager1', 'Alice Manager', 'alice@company.com', 'manager'),
    ('admin1', 'Admin User', 'admin@company.com', 'admin'),
    ('auditor1', 'Bob Auditor', 'bob@company.com', 'auditor'),
    ('viewer1', 'Rachel Viewer', 'rachel@company.com', 'viewer'),
]

print("-- Users with pbkdf2 password hashes (password = username)")
for username, full_name, email, role in users:
    pw_hash = generate_password_hash(username, method='pbkdf2:sha256')
    print(f"('{username}', '{pw_hash}', '{full_name}', '{email}', '{role}'),")
