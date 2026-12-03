from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.accounts.models import Role, User
from apps.departments.models import Department
from apps.employees.models import EmployeeProfile


class SeedDepartmentsTests(TestCase):
    def test_seed_data_adds_departments_without_reassigning_existing_employees(self):
        manager_role = Role.objects.create(name="Manager", is_privileged=True)
        manager = User.objects.create_user(
            username="department-manager", password="old-pass", role=manager_role
        )

        call_command("seed_data", stdout=StringIO())
        employee = EmployeeProfile.objects.get(employee_id="CB0002671")
        employee.department = Department.objects.get(code="ENG")
        employee.save(update_fields=["department"])
        employee.user.role = Role.objects.get(name="Admin")
        employee.user.is_staff = True
        employee.user.is_superuser = True
        employee.user.save(update_fields=["role", "is_staff", "is_superuser"])

        call_command("seed_data", stdout=StringIO())

        expected_names = {
            "Human Resource",
            "Accounting",
            "Data Analytics",
            "Civil Engineering",
            "Electrical Engineering",
            "Plant Engineering",
            "Automobile Engineering",
            "Drivers",
            "Software",
        }
        self.assertTrue(
            expected_names.issubset(set(Department.objects.values_list("name", flat=True)))
        )
        self.assertEqual(
            Department.objects.filter(name__in=expected_names).count(),
            len(expected_names),
        )
        employee.refresh_from_db()
        self.assertEqual(employee.department.name, "Software")
        self.assertEqual(employee.additional_departments.count(), 0)
        self.assertEqual(employee.user.role.name, "Staff")
        self.assertFalse(employee.user.role.is_privileged)
        self.assertFalse(employee.user.is_staff)
        self.assertFalse(employee.user.is_superuser)
        self.assertTrue(employee.user.is_staff_member)

        manager.refresh_from_db()
        self.assertEqual(manager.role.name, "Admin")
        self.assertTrue(manager.check_password("old-pass"))

        edmond = User.objects.get(username="CBDB00004099")
        self.assertEqual(edmond.get_full_name(), "Edmond Thomas")
        self.assertEqual(edmond.role.name, "Admin")
        self.assertTrue(edmond.is_staff_member)
        self.assertFalse(edmond.has_usable_password())
        edmond_profile = edmond.employee
        self.assertEqual(edmond_profile.employee_id, "CBDB00004099")
        self.assertEqual(edmond_profile.department.name, "Data Analytics")
        self.assertEqual(edmond_profile.job_title, "Database Manager")
        self.assertEqual(edmond_profile.profile_photo.name, "employee_photos/edmond-thomas.jpeg")

        ryan = User.objects.get(username="CB000000")
        self.assertEqual(ryan.role.name, "CEO")
        self.assertTrue(ryan.is_superuser)
        self.assertEqual(
            ryan.employee.job_title,
            "CEO/Founder & Principal Software Engineer",
        )
        self.assertEqual(
            ryan.employee.profile_photo.name,
            "employee_photos/ryan-howard.png",
        )

        eddie = User.objects.get(username="CBHR00001901")
        self.assertEqual(eddie.email, "eddiejonesd21@gmail.com")
        self.assertEqual(eddie.role.name, "Admin")
        self.assertTrue(eddie.is_staff_member)
        self.assertFalse(eddie.has_usable_password())
        self.assertEqual(eddie.employee.department.name, "Drivers")
        self.assertEqual(eddie.employee.job_title, "Chief Logistics (UK)")
        self.assertEqual(
            eddie.employee.profile_photo.name,
            "employee_photos/eddie-jones.jpeg",
        )

        owen = User.objects.get(username="CBENG0000111")
        self.assertEqual(owen.email, "owenwills9@gmail.com")
        self.assertEqual(owen.role.name, "Admin")
        self.assertTrue(owen.is_staff_member)
        self.assertFalse(owen.has_usable_password())
        self.assertEqual(owen.employee.department.name, "Electrical Engineering")
        self.assertEqual(owen.employee.job_title, "Chief IT Engineer")
        self.assertEqual(owen.employee.address, "Accra")
        self.assertEqual(
            owen.employee.profile_photo.name,
            "employee_photos/owen-wills.png",
        )

        oliver = User.objects.get(username="CBHR0000119")
        self.assertEqual(oliver.email, "oliverkeyli07@gmail.com")
        self.assertEqual(oliver.role.name, "Admin")
        self.assertTrue(oliver.is_staff_member)
        self.assertFalse(oliver.has_usable_password())
        self.assertEqual(oliver.employee.department.name, "Civil Engineering")
        self.assertEqual(oliver.employee.job_title, "Field Manager (UK)")
        self.assertEqual(
            oliver.employee.profile_photo.name,
            "employee_photos/oliver-rockson.png",
        )

        mason = User.objects.get(username="CBHR0000131")
        self.assertEqual(mason.email, "mawuyonderic21@gmail.com")
        self.assertEqual(mason.role.name, "Staff")
        self.assertTrue(mason.is_staff_member)
        self.assertFalse(mason.has_usable_password())
        self.assertEqual(mason.employee.department.name, "Human Resource")
        self.assertEqual(mason.employee.address, "UK")
        self.assertEqual(
            mason.employee.profile_photo.name,
            "employee_photos/mason-david.jpeg",
        )

        mawuyon = User.objects.get(username="CBHR0000101")
        self.assertEqual(mawuyon.get_full_name(), "Mawuyon Dericsson")
        self.assertEqual(mawuyon.email, "mawuyonderic21@gmail.com")
        self.assertEqual(mawuyon.role.name, "Staff")
        self.assertFalse(mawuyon.has_usable_password())
        self.assertEqual(mawuyon.employee.department.name, "Human Resource")
        self.assertEqual(
            mawuyon.employee.profile_photo.name,
            "employee_photos/mawuyon-dericsson.jpeg",
        )
        self.assertEqual(
            User.objects.filter(email__iexact="mawuyonderic21@gmail.com").count(),
            2,
        )

        eric = User.objects.get(username="CBACC0000111212")
        self.assertEqual(eric.email, "ericlawrence00@gmail.com")
        self.assertEqual(eric.role.name, "Staff")
        self.assertTrue(eric.is_staff_member)
        self.assertFalse(eric.has_usable_password())
        self.assertEqual(eric.employee.department.name, "Accounting")
        self.assertEqual(eric.employee.job_title, "Accountant")
        self.assertEqual(
            eric.employee.profile_photo.name,
            "employee_photos/eric-lawrence.jpeg",
        )

        frences = User.objects.get(username="CBDS00041212")
        self.assertEqual(frences.email, "francesagyapong77@gmail.com")
        self.assertEqual(frences.role.name, "Admin")
        self.assertTrue(frences.is_staff_member)
        self.assertFalse(frences.has_usable_password())
        self.assertEqual(
            frences.employee.department.name, "Automobile Engineering"
        )
        self.assertEqual(
            list(
                frences.employee.additional_departments.values_list(
                    "name", flat=True
                )
            ),
            ["Drivers"],
        )
        self.assertEqual(
            frences.employee.department_display,
            "Automobile Engineering, Drivers",
        )
        self.assertEqual(
            frences.employee.job_title,
            "Chief Driver & Automobile Supervisor",
        )
        self.assertEqual(
            frences.employee.profile_photo.name,
            "employee_photos/frences-agyapong.jpeg",
        )
