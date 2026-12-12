# Cybaltec — Software Development, Programming & Unmanned Vehicles

A single Django project and deployment serves two separate hostnames:

1. **Main website** (`cybaltec.com`): Home, About, Services, Our Profile,
   Contact, Founder & Executive Corner, and public project inquiries.
2. **Staff portal** (`staff.cybaltec.com`): login, dashboard, check-in,
   management pages, and Django admin. Staff URLs are not served on the main
   website. Both hostnames use the same Django service and database.

The staff portal manages employees, departments, attendance, tasks,
communication (messages), file sharing (documents), announcements, meetings,
leave, notifications, reports, and an Accounts-only portfolio tracker.

Backend: Python + Django 5.2. Database: PostgreSQL (SQLite automatically used
for local development when `POSTGRES_DB` is not set).

## Project layout

```
Cybaltec/
  manage.py
  config/            # Django project (settings, urls, wsgi, asgi)
  apps/
    core/            # public website + staff dashboard
    accounts/        # custom User, Role, auth
    departments/     # Department
    employees/       # EmployeeProfile
    attendance/      # Attendance
    tasks/           # Task
    communication/   # Message
    files/           # Document
    announcements/   # Announcement
    meetings/        # Meeting
    leave/           # LeaveRequest
    notifications/   # Notification
    reports/         # Report
    management/      # internal portal hub
  templates/         # public and staff portal templates
  static/            # css, js
  media/             # user uploads (documents, reports)
```

## Getting started (local, SQLite)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python manage.py makemigrations
python manage.py migrate
python manage.py seed_data        # roles, departments, and staff profiles
python manage.py createsuperuser  # optional extra admin

python manage.py runserver
```

- Website: http://127.0.0.1:8000/
- Staff portal: http://staff.localhost:8000/login/
- Admin: http://staff.localhost:8000/admin/ (seeded accounts have no default password)

## PostgreSQL

Copy `.env.example` to `.env`, set `POSTGRES_*` values, then run the same
migrate/seed steps. The project reads `POSTGRES_DB` to switch engines.

## Staff account passwords

Seeded accounts do not receive a shared or hardcoded password. Configure the
SMTP environment variables below, make sure every active account has a valid
email address, and run `python manage.py issue_temporary_passwords`. Each
account receives its own temporary password and must change it at first sign-in.
The command refuses to use the development console email backend.

## Installable staff portal

The staff portal can be installed as a standalone mobile web app from
`https://staff.cybaltec.com`. Android browsers offer **Install app**; on iPhone
or iPad, use **Share → Add to Home Screen**. Mobile apps stay visible only
while open and require an internet connection.

For an always-on-top desktop window, use the Electron app in `desktop/`. It
supports Windows, macOS, and Linux, and can be packaged on each target OS. See
[desktop/README.md](./desktop/README.md) for run and packaging instructions.

## Deploy to Render

This repo ships a `render.yaml` blueprint (web service + free PostgreSQL):

1. Push the repo to GitHub.
2. In Render, choose **New → Blueprint** and select this repository.
3. Render provisions the `cybaltec` web service, then runs:
   `collectstatic` → `migrate` → `seed_data` on build, and serves with
   `gunicorn config.wsgi:application`.
4. Set `DATABASE_URL` in the service **Environment** to your existing Render
   Postgres **Internal Database URL** (the blueprint leaves it as `sync: false`
   so it does NOT create a new database).
5. Add both `cybaltec.com` and `staff.cybaltec.com` as custom domains on the
   same Render web service and configure their DNS records as Render instructs.
   Set `CYB_STAFF_PORTAL_URL=https://staff.cybaltec.com`.

Environment:
- `CYB_SECRET_KEY` — generated.
- `CYB_DEBUG=0`, `CYB_ALLOWED_HOSTS=.onrender.com,.cybaltec.com,localhost,127.0.0.1`.
- `CYB_STAFF_PORTAL_URL` — public URL of the staff portal.
- `DATABASE_URL` — set manually to the existing database connection string.
- `CYB_EMAIL_HOST`, `CYB_EMAIL_PORT`, `CYB_EMAIL_TLS`, `CYB_EMAIL_USER`,
  `CYB_EMAIL_PASSWORD`, `CYB_EMAIL_FROM` — SMTP delivery for account passwords
  and staff activity emails.

Static files are served by WhiteNoise. Note: uploaded media (documents/reports)
lives on Render's ephemeral disk and resets on redeploy — attach a persistent
disk or object storage for long-term storage.

## Next steps

- Build CRUD pages (create/edit/delete) for each management app.
- Add role-based permissions and view mixins.
- Wire notifications on task/leave/announcement events.
- Add reporting views (charts) and CSV/PDF export.

## Management system (built)

A unified internal UI at `/management/` provides role-based management pages.
Task assignments follow this approval flow:

- New or materially edited tasks are held for approval and are not visible to
  their assignees.
- Active users in the Human Resource department and the CEO are notified.
- Either an HR approver or the CEO can approve a task. Approval notifies the
  assignee and makes the task visible in their task workspace.
- Non-privileged staff accounts are limited to approved tasks assigned to
  them; HR approvers can also review the pending approval queue.
- Privileged Admin/Manager accounts can manage tasks, but only HR or the CEO
  can approve them.

## Accounts portfolio

The staff portal's `/accounts/portfolio/` workspace is available to staff
assigned to the Accounting department, users with an Accounts/Accounting role,
and superusers. It supports manually maintained stock prices, recorded buy/sell
entries, and monthly portfolio snapshots entered in GBP. Transaction entries
are for tracking only and do not place trades. There is no live market feed or
currency conversion; only figures confirmed by Accounts should be entered.