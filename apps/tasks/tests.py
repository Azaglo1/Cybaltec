from django.contrib.auth import authenticate, get_user_model
from django.test import TestCase

from apps.accounts.models import Role
from apps.departments.models import Department
from apps.employees.models import EmployeeProfile
from apps.notifications.models import Notification
from apps.tasks.models import Task

User = get_user_model()


class TaskApprovalFlowTests(TestCase):
    def setUp(self):
        self.hr_department = Department.objects.create(
            name="Human Resource",
            code="HR",
        )
        self.staff_role = Role.objects.create(name="Staff")
        self.admin_role = Role.objects.create(name="Admin", is_privileged=True)
        self.hr_user = User.objects.create_user(
            username="hr-approver",
            password="HR-Password-498!",
            role=self.staff_role,
            is_staff_member=True,
        )
        EmployeeProfile.objects.create(
            user=self.hr_user,
            employee_id="HR-001",
            department=self.hr_department,
        )
        self.employee = User.objects.create_user(
            username="task-recipient",
            password="Staff-Password-583!",
            is_staff_member=True,
        )
        self.ceo = User.objects.create_superuser(
            username="task-ceo",
            email="task-ceo@example.com",
            password="CEO-Password-642!",
        )
        self.task = Task.objects.create(
            title="Pending task",
            assigned_to=self.employee,
            created_by=self.ceo,
        )

    def test_staff_sign_in_and_task_list_hide_unapproved_assignments(self):
        self.assertEqual(
            authenticate(username="task-recipient", password="Staff-Password-583!"),
            self.employee,
        )
        approved_task = Task.objects.create(
            title="Released task",
            assigned_to=self.employee,
            approved=True,
        )
        self.client.force_login(self.employee)

        response = self.client.get(
            "/management/tasks/", HTTP_HOST="staff.localhost:8000"
        )

        self.assertContains(response, approved_task.title)
        self.assertNotContains(response, self.task.title)

    def test_staff_cannot_open_unapproved_task_by_url(self):
        self.client.force_login(self.employee)

        response = self.client.get(
            f"/management/tasks/{self.task.pk}/",
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertEqual(response.status_code, 404)

    def test_hr_can_approve_and_task_becomes_visible_to_assignee(self):
        self.client.force_login(self.hr_user)

        response = self.client.post(
            f"/management/tasks/{self.task.pk}/approve/",
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertEqual(response.status_code, 302)
        self.task.refresh_from_db()
        self.assertTrue(self.task.approved)
        self.assertEqual(self.task.approved_by, self.hr_user)
        self.assertTrue(
            Notification.objects.filter(
                user=self.employee,
                title="New task assigned",
                message=self.task.title,
            ).exists()
        )

        self.client.force_login(self.employee)
        response = self.client.get(
            "/management/tasks/", HTTP_HOST="staff.localhost:8000"
        )
        self.assertContains(response, self.task.title)

    def test_ceo_can_approve_task(self):
        self.client.force_login(self.ceo)

        response = self.client.post(
            f"/management/tasks/{self.task.pk}/approve/",
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertEqual(response.status_code, 302)
        self.task.refresh_from_db()
        self.assertTrue(self.task.approved)
        self.assertEqual(self.task.approved_by, self.ceo)

    def test_non_hr_admin_cannot_approve_task(self):
        admin = User.objects.create_user(
            username="ordinary-admin",
            password="Admin-Password-843!",
            role=self.admin_role,
            is_staff_member=True,
        )
        self.client.force_login(admin)

        response = self.client.post(
            f"/management/tasks/{self.task.pk}/approve/",
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertEqual(response.status_code, 403)
        self.task.refresh_from_db()
        self.assertFalse(self.task.approved)

    def test_manager_cannot_view_pending_task_before_approval(self):
        manager = User.objects.create_user(
            username="task-manager",
            password="Manager-Password-743!",
            role=self.admin_role,
            is_staff_member=True,
        )
        self.client.force_login(manager)

        list_response = self.client.get(
            "/management/tasks/", HTTP_HOST="staff.localhost:8000"
        )
        detail_response = self.client.get(
            f"/management/tasks/{self.task.pk}/",
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertNotContains(list_response, self.task.title)
        self.assertEqual(detail_response.status_code, 404)

    def test_new_task_notifies_approvers_but_not_assignee(self):
        self.client.force_login(self.ceo)

        response = self.client.post(
            "/management/tasks/new/",
            {
                "title": "New request",
                "description": "Work requiring review.",
                "assigned_to": self.employee.pk,
                "department": self.hr_department.pk,
                "status": "todo",
                "priority": "medium",
                "due_date": "",
            },
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertEqual(response.status_code, 302)
        task = Task.objects.get(title="New request")
        self.assertFalse(task.approved)
        self.assertTrue(
            Notification.objects.filter(
                user=self.hr_user,
                title="Task awaiting approval",
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=self.ceo,
                title="Task awaiting approval",
            ).exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                user=self.employee,
                title="New task assigned",
            ).exists()
        )

    def test_editing_approved_task_returns_it_to_approval_queue(self):
        task = Task.objects.create(
            title="Approved task",
            assigned_to=self.employee,
            approved=True,
            approved_by=self.hr_user,
        )
        self.client.force_login(self.ceo)

        response = self.client.post(
            f"/management/tasks/{task.pk}/edit/",
            {
                "title": "Updated task",
                "description": "Revised work.",
                "assigned_to": self.employee.pk,
                "department": self.hr_department.pk,
                "status": "todo",
                "priority": "medium",
                "due_date": "",
            },
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertEqual(response.status_code, 302)
        task.refresh_from_db()
        self.assertFalse(task.approved)
        self.assertIsNone(task.approved_by)
        self.assertTrue(
            Notification.objects.filter(
                user=self.hr_user,
                title="Task awaiting approval",
            ).exists()
        )

    def test_staff_can_open_other_staff_portal_sections(self):
        self.client.force_login(self.employee)

        paths = (
            "/management/meetings/",
            "/management/messages/",
            "/management/leave/",
            "/management/announcements/",
            "/management/documents/",
            "/management/notifications/",
            "/management/reports/",
            "/management/notes/",
        )
        for path in paths:
            with self.subTest(path=path):
                response = self.client.get(
                    path, HTTP_HOST="staff.localhost:8000"
                )
                self.assertEqual(response.status_code, 200)

    def test_staff_navigation_shows_dashboard_and_portal_sections(self):
        self.client.force_login(self.employee)

        response = self.client.get(
            "/management/tasks/",
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertContains(response, "Dashboard")
        self.assertContains(response, "Tasks")
        self.assertContains(response, "Leave")
        self.assertContains(response, "Meetings")
        self.assertContains(response, "Messages")
        self.assertNotContains(response, "Employees")
        self.assertNotContains(response, "Attendance")
        self.assertNotContains(response, "Departments")

    def test_staff_cannot_view_employee_or_attendance_lists(self):
        self.client.force_login(self.employee)

        for path in ("/management/employees/", "/management/attendance/"):
            with self.subTest(path=path):
                response = self.client.get(
                    path, HTTP_HOST="staff.localhost:8000"
                )
                self.assertEqual(response.status_code, 403)

    def test_privileged_user_can_view_employee_and_department_lists(self):
        self.client.force_login(self.ceo)

        for path in ("/management/employees/", "/management/departments/"):
            with self.subTest(path=path):
                response = self.client.get(
                    path, HTTP_HOST="staff.localhost:8000"
                )
                self.assertEqual(response.status_code, 200)
