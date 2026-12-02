from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from apps.accounts.models import Role
from apps.departments.models import Department
from apps.employees.models import EmployeeProfile

User = get_user_model()


class Command(BaseCommand):
    help = "Seed initial roles, an admin account, a department and the first employee."

    def handle(self, *args, **options):
        # Roles
        roles = {}
        for name, privileged in [("Admin", True), ("Manager", True), ("Staff", False)]:
            role, _ = Role.objects.get_or_create(
                name=name, defaults={"is_privileged": privileged}
            )
            roles[name] = role

        # Admin superuser
        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser(
                "admin", "admin@cybaltec.com", "admin123", role=roles["Admin"]
            )
            self.stdout.write(self.style.SUCCESS("Created superuser admin / admin123"))

        # Department
        dept, _ = Department.objects.get_or_create(
            code="ENG", defaults={"name": "Engineering"}
        )

        # Employee: Azaglo Gracelove
        email = "azaglogracelove@gmail.com"
        user, created = User.objects.get_or_create(
            username="azaglo",
            defaults={
                "email": email,
                "first_name": "Azaglo",
                "last_name": "Gracelove",
                "role": roles["Staff"],
                "is_staff_member": True,
            },
        )
        if created:
            user.set_password("Mummyakosua1@")
            user.save()
            self.stdout.write(self.style.SUCCESS("Created staff user azaglo"))
        else:
            self.stdout.write("Staff user azaglo already exists")

        EmployeeProfile.objects.get_or_create(
            employee_id="CB0002671",
            defaults={
                "user": user,
                "department": dept,
                "job_title": "Staff Member",
                "employment_type": "full_time",
            },
        )
        self.stdout.write(self.style.SUCCESS("Seed complete: CB0002671 — Azaglo Gracelove"))