# Cybaltec — Corporate Website + Internal Management System

A single Django project that contains:

1. **Corporate website** (public): Home, About, Services, Our Profile, Contact,
   Founder & Executive Corner (membership tiers + member auth), Staff Login.
2. **Internal management system** (staff only): employees, departments,
   attendance, tasks, communication (messages), file sharing (documents),
   announcements, meetings, leave, notifications and reports.

Backend: Python + Django 5.2. Database: PostgreSQL (SQLite automatically used
for local development when `POSTGRES_DB` is not set).

## Project layout

```
Cybaltec/
  manage.py
  config/            # Django project (settings, urls, wsgi, asgi)
  apps/
    core/            # public website + dashboard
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
  templates/         # base + core/management/accounts templates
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
python manage.py seed_data        # roles, admin, Azaglo Gracelove (CB0002671)
python manage.py createsuperuser  # optional extra admin

python manage.py runserver
```

- Website: http://127.0.0.1:8000/
- Admin:   http://127.0.0.1:8000/admin/  (admin / admin123 from seed)
- Internal login: http://127.0.0.1:8000/accounts/login/

## PostgreSQL

Copy `.env.example` to `.env`, set `POSTGRES_*` values, then run the same
migrate/seed steps. The project reads `POSTGRES_DB` to switch engines.

## Seeded accounts

| Username | Password        | Role  | Notes                         |
|----------|-----------------|-------|-------------------------------|
| admin    | admin123        | Admin | Superuser                     |
| azaglo   | Mummyakosua1@   | Staff | Azaglo Gracelove, CB0002671   |

> The Staff Login page also has a front-end demo credential check for
> azaglogracelove@gmail.com / Mummyakosua1@. This is NOT secure — replace with
> the real Django auth (`/accounts/login/`) for production.

## Next steps

- Build CRUD pages (create/edit/delete) for each management app.
- Add role-based permissions and view mixins.
- Wire notifications on task/leave/announcement events.
- Add reporting views (charts) and CSV/PDF export.

## Management system (built)

A unified internal UI at `/management/` with a sidebar and role-based CRUD for
every entity: Tasks, Attendance, Leave, Announcements, Documents, Messages,
Meetings, Employees, Departments, Notifications and Reports.

- **Staff** (e.g. `azaglo`) can view lists and the dashboard.
- **Privileged** roles (Admin/Manager) can create, edit and delete.
- Creating a task assigned to someone, or sending a message, automatically
  creates a **Notification** for the recipient.
- Anonymous users are redirected to `/accounts/login/`.

Access the dashboard at `/dashboard/` (or `/management/`) after signing in.