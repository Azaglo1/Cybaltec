from django.db import models
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.models import Permission

from apps.accounts.models import Role


# Default system roles
SYSTEM_ROLES = {
    "super_admin": {
        "display_name": "Super Administrator",
        "description": "Full system access including user management and system settings",
        "is_privileged": True,
        "is_system": True,
    },
    "ceo": {
        "display_name": "CEO",
        "description": "Executive access - can approve tasks, view all reports, manage organization",
        "is_privileged": True,
        "is_system": True,
    },
    "hr_manager": {
        "display_name": "HR Manager",
        "description": "Human Resources - manage employees, leave, attendance, approvals",
        "is_privileged": True,
        "is_system": True,
    },
    "accounts_manager": {
        "display_name": "Accounts Manager",
        "description": "Finance/Accounting - payroll, billing, invoicing, financial reports",
        "is_privileged": True,
        "is_system": True,
    },
    "department_head": {
        "display_name": "Department Head",
        "description": "Manage department employees, tasks, leave approvals",
        "is_privileged": True,
        "is_system": True,
    },
    "staff": {
        "display_name": "Staff Member",
        "description": "Standard employee - own tasks, leave, attendance, documents",
        "is_privileged": False,
        "is_system": True,
    },
    "viewer": {
        "display_name": "Viewer",
        "description": "Read-only access to assigned areas",
        "is_privileged": False,
        "is_system": True,
    },
}

# Permission matrix: role -> [app_label.permission_codename]
ROLE_PERMISSIONS = {
    "super_admin": ["*"],  # All permissions
    "ceo": [
        "tasks.*", "leave.*", "attendance.*", "employees.*", "departments.*",
        "meetings.*", "files.*", "announcements.*", "reports.*",
        "payroll.*", "billing.*", "notifications.*",
        "communication.*",
    ],
    "hr_manager": [
        "tasks.view_task", "tasks.add_task", "tasks.change_task", "tasks.approve_task",
        "tasks.decline_task", "leave.*", "attendance.*", "employees.*",
        "departments.view_department", "meetings.*", "files.*",
        "announcements.*", "reports.view_report", "notifications.*",
        "communication.*",
    ],
    "accounts_manager": [
        "payroll.*", "billing.*", "reports.*", "employees.view_employeeprofile",
        "employees.view_department", "tasks.view_task", "leave.view_leaverequest",
        "attendance.view_attendance", "files.*", "announcements.view_announcement",
    ],
    "department_head": [
        "tasks.*", "leave.view_leaverequest", "leave.approve_leaverequest",
        "attendance.view_attendance", "attendance.add_attendance",
        "employees.view_employeeprofile", "departments.view_department",
        "meetings.*", "files.*", "announcements.view_announcement",
        "reports.view_report", "notifications.*",
    ],
    "staff": [
        "tasks.view_task", "tasks.add_task", "tasks.change_own_task",
        "leave.add_leaverequest", "leave.view_own_leaverequest",
        "attendance.add_attendance", "attendance.view_own_attendance",
        "employees.view_own_profile", "meetings.view_meeting",
        "meetings.add_meeting", "meetings.join_meeting",
        "files.add_document", "files.view_document",
        "announcements.view_announcement", "notifications.view_notification",
        "notifications.mark_read",
    ],
    "viewer": [
        "tasks.view_task", "leave.view_leaverequest", "attendance.view_attendance",
        "employees.view_employeeprofile", "departments.view_department",
        "meetings.view_meeting", "files.view_document",
        "announcements.view_announcement", "reports.view_report",
    ],
}