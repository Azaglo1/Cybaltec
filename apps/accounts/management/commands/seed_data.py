from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from apps.accounts.models import Role
from apps.departments.models import Department
from apps.employees.models import EmployeeProfile

User = get_user_model()


class Command(BaseCommand):
    help = "Seed initial roles, departments, an admin account and the first employee."

    DEPARTMENTS = (
        ("Human Resource", "HR"),
        ("Accounting", "ACC"),
        ("Data Analytics", "DATA"),
        ("Civil Engineering", "CIV"),
        ("Electrical Engineering", "ELEC"),
        ("Plant Engineering", "PLANT"),
        ("Automobile Engineering", "AUTO"),
        ("Drivers", "DRV"),
        ("Software", "SOFT"),
    )

    def handle(self, *args, **options):
        # Roles
        roles = {}
        for name, privileged in [("Admin", True), ("Manager", True), ("Staff", False)]:
            role, _ = Role.objects.get_or_create(
                name=name, defaults={"is_privileged": privileged}
            )
            roles[name] = role

        User.objects.filter(role=roles["Manager"]).update(role=roles["Admin"])

        # Admin superuser
        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser(
                "admin", "admin@cybaltec.com", None, role=roles["Admin"]
            )
            self.stdout.write(
                self.style.SUCCESS("Created superuser admin without a password")
            )

        # Add the organisation's departments without changing existing
        # departments or their employee assignments.
        for name, code in self.DEPARTMENTS:
            Department.objects.get_or_create(
                name=name, defaults={"code": code}
            )

        software_department = Department.objects.get(name="Software")

        # Keep the original generic engineering department for existing links
        # and service requests.
        Department.objects.get_or_create(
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
            user.set_unusable_password()
            self.stdout.write(self.style.SUCCESS("Created staff user azaglo"))
        else:
            self.stdout.write("Staff user azaglo already exists")

        user.role = roles["Staff"]
        user.is_staff_member = True
        user.is_staff = False
        user.is_superuser = False
        user.save(
            update_fields=[
                "password",
                "role",
                "is_staff_member",
                "is_staff",
                "is_superuser",
            ]
        )

        azaglo_profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id="CB0002671",
            defaults={
                "user": user,
                "department": software_department,
                "job_title": "Staff Member",
                "employment_type": "full_time",
            },
        )
        if not profile_created:
            if azaglo_profile.user_id != user.id:
                raise ValueError("Employee ID CB0002671 is assigned to another user.")
            azaglo_profile.department = software_department
            azaglo_profile.job_title = "Staff Member"
            azaglo_profile.employment_type = "full_time"
            azaglo_profile.save(
                update_fields=["department", "job_title", "employment_type"]
            )
        azaglo_profile.additional_departments.clear()
        self.stdout.write(self.style.SUCCESS("Seed complete: CB0002671 — Azaglo Gracelove"))

        ryan = User.objects.get(username="CB000000")
        ryan_profile, ryan_profile_created = EmployeeProfile.objects.get_or_create(
            employee_id="CB000000",
            defaults={
                "user": ryan,
                "job_title": "CEO/Founder & Principal Software Engineer",
                "profile_photo": "employee_photos/ryan-howard.png",
            },
        )
        if not ryan_profile_created:
            if ryan_profile.user_id != ryan.id:
                raise ValueError("Employee ID CB000000 is assigned to another user.")
            ryan_profile.job_title = "CEO/Founder & Principal Software Engineer"
            ryan_profile.profile_photo = "employee_photos/ryan-howard.png"
            ryan_profile.save(update_fields=["job_title", "profile_photo"])
        self.stdout.write(self.style.SUCCESS("Updated CB000000 — Ryan Howard"))

        data_department = Department.objects.get(name="Data Analytics")
        edmond, created = User.objects.get_or_create(
            username="CBDB00004099",
            defaults={
                "first_name": "Edmond",
                "last_name": "Thomas",
                "role": roles["Admin"],
                "is_staff_member": True,
            },
        )
        if created:
            edmond.set_unusable_password()
            edmond.save()
        else:
            edmond.first_name = "Edmond"
            edmond.last_name = "Thomas"
            edmond.role = roles["Admin"]
            edmond.is_staff_member = True
            edmond.save(update_fields=["first_name", "last_name", "role", "is_staff_member"])

        profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id="CBDB00004099",
            defaults={
                "user": edmond,
                "department": data_department,
                "job_title": "Database Manager",
                "profile_photo": "employee_photos/edmond-thomas.jpeg",
            },
        )
        if not profile_created:
            if profile.user_id != edmond.id:
                raise ValueError(
                    "Employee ID CBDB00004099 is already assigned to another user."
                )
            profile.department = data_department
            profile.job_title = "Database Manager"
            if not profile.profile_photo:
                profile.profile_photo = "employee_photos/edmond-thomas.jpeg"
            profile.save(update_fields=["department", "job_title", "profile_photo"])
        self.stdout.write(self.style.SUCCESS("Seeded CBDB00004099 — Edmond Thomas"))

        drivers_department = Department.objects.get(name="Drivers")
        eddie, created = User.objects.get_or_create(
            username="CBHR00001901",
            defaults={
                "first_name": "Eddie",
                "last_name": "Jones",
                "email": "eddiejonesd21@gmail.com",
                "role": roles["Admin"],
                "is_staff_member": True,
            },
        )
        if created:
            eddie.set_unusable_password()
            eddie.save()
        else:
            eddie.first_name = "Eddie"
            eddie.last_name = "Jones"
            eddie.email = "eddiejonesd21@gmail.com"
            eddie.role = roles["Admin"]
            eddie.is_staff_member = True
            eddie.save(
                update_fields=[
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "is_staff_member",
                ]
            )

        profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id="CBHR00001901",
            defaults={
                "user": eddie,
                "department": drivers_department,
                "job_title": "Chief Logistics (UK)",
                "profile_photo": "employee_photos/eddie-jones.jpeg",
            },
        )
        if not profile_created:
            if profile.user_id != eddie.id:
                raise ValueError(
                    "Employee ID CBHR00001901 is already assigned to another user."
                )
            profile.department = drivers_department
            profile.job_title = "Chief Logistics (UK)"
            profile.profile_photo = "employee_photos/eddie-jones.jpeg"
            profile.save(
                update_fields=["department", "job_title", "profile_photo"]
            )
        self.stdout.write(self.style.SUCCESS("Seeded CBHR00001901 — Eddie Jones"))

        electrical_department = Department.objects.get(name="Electrical Engineering")
        owen, created = User.objects.get_or_create(
            username="CBENG0000111",
            defaults={
                "first_name": "Owen",
                "last_name": "Wills",
                "email": "owenwills9@gmail.com",
                "role": roles["Admin"],
                "is_staff_member": True,
            },
        )
        if created:
            owen.set_unusable_password()
            owen.save()
        else:
            owen.first_name = "Owen"
            owen.last_name = "Wills"
            owen.email = "owenwills9@gmail.com"
            owen.role = roles["Admin"]
            owen.is_staff_member = True
            owen.save(
                update_fields=[
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "is_staff_member",
                ]
            )

        profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id="CBENG0000111",
            defaults={
                "user": owen,
                "department": electrical_department,
                "job_title": "Chief IT Engineer",
                "address": "Accra",
                "profile_photo": "employee_photos/owen-wills.png",
            },
        )
        if not profile_created:
            if profile.user_id != owen.id:
                raise ValueError(
                    "Employee ID CBENG0000111 is already assigned to another user."
                )
            profile.department = electrical_department
            profile.job_title = "Chief IT Engineer"
            profile.address = "Accra"
            profile.profile_photo = "employee_photos/owen-wills.png"
            profile.save(
                update_fields=[
                    "department",
                    "job_title",
                    "address",
                    "profile_photo",
                ]
            )
        self.stdout.write(self.style.SUCCESS("Seeded CBENG0000111 — Owen Wills"))

        civil_department = Department.objects.get(name="Civil Engineering")
        oliver, created = User.objects.get_or_create(
            username="CBHR0000119",
            defaults={
                "first_name": "Oliver",
                "last_name": "Rockson",
                "email": "oliverkeyli07@gmail.com",
                "role": roles["Admin"],
                "is_staff_member": True,
            },
        )
        if created:
            oliver.set_unusable_password()
            oliver.save()
        else:
            oliver.first_name = "Oliver"
            oliver.last_name = "Rockson"
            oliver.email = "oliverkeyli07@gmail.com"
            oliver.role = roles["Admin"]
            oliver.is_staff_member = True
            oliver.save(
                update_fields=[
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "is_staff_member",
                ]
            )

        profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id="CBHR0000119",
            defaults={
                "user": oliver,
                "department": civil_department,
                "job_title": "Field Manager (UK)",
                "profile_photo": "employee_photos/oliver-rockson.png",
            },
        )
        if not profile_created:
            if profile.user_id != oliver.id:
                raise ValueError(
                    "Employee ID CBHR0000119 is already assigned to another user."
                )
            profile.department = civil_department
            profile.job_title = "Field Manager (UK)"
            profile.profile_photo = "employee_photos/oliver-rockson.png"
            profile.save(
                update_fields=["department", "job_title", "profile_photo"]
            )
        self.stdout.write(self.style.SUCCESS("Seeded CBHR0000119 — Oliver Rockson"))

        hr_department = Department.objects.get(name="Human Resource")
        mason, created = User.objects.get_or_create(
            username="CBHR0000131",
            defaults={
                "first_name": "Mason",
                "last_name": "David",
                "email": "mawuyonderic21@gmail.com",
                "role": roles["Staff"],
                "is_staff_member": True,
            },
        )
        if created:
            mason.set_unusable_password()
            mason.save()
        else:
            mason.first_name = "Mason"
            mason.last_name = "David"
            mason.email = "mawuyonderic21@gmail.com"
            mason.role = roles["Staff"]
            mason.is_staff_member = True
            mason.save(
                update_fields=[
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "is_staff_member",
                ]
            )

        profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id="CBHR0000131",
            defaults={
                "user": mason,
                "department": hr_department,
                "address": "UK",
                "profile_photo": "employee_photos/mason-david.jpeg",
            },
        )
        if not profile_created:
            if profile.user_id != mason.id:
                raise ValueError(
                    "Employee ID CBHR0000131 is already assigned to another user."
                )
            profile.department = hr_department
            profile.address = "UK"
            profile.profile_photo = "employee_photos/mason-david.jpeg"
            profile.save(
                update_fields=["department", "address", "profile_photo"]
            )
        self.stdout.write(self.style.SUCCESS("Seeded CBHR0000131 — Mason David"))

        automobile_department = Department.objects.get(name="Automobile Engineering")
        drivers_department = Department.objects.get(name="Drivers")
        frences, created = User.objects.get_or_create(
            username="CBDS00041212",
            defaults={
                "first_name": "Frences",
                "last_name": "Agyapong",
                "email": "francesagyapong77@gmail.com",
                "role": roles["Admin"],
                "is_staff_member": True,
            },
        )
        if created:
            frences.set_unusable_password()
            frences.save()
        else:
            frences.first_name = "Frences"
            frences.last_name = "Agyapong"
            frences.email = "francesagyapong77@gmail.com"
            frences.role = roles["Admin"]
            frences.is_staff_member = True
            frences.save(
                update_fields=[
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "is_staff_member",
                ]
            )

        profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id="CBDS00041212",
            defaults={
                "user": frences,
                "department": automobile_department,
                "job_title": "Chief Driver & Automobile Supervisor",
                "profile_photo": "employee_photos/frences-agyapong.jpeg",
            },
        )
        if not profile_created:
            if profile.user_id != frences.id:
                raise ValueError(
                    "Employee ID CBDS00041212 is already assigned to another user."
                )
            profile.department = automobile_department
            profile.job_title = "Chief Driver & Automobile Supervisor"
            profile.profile_photo = "employee_photos/frences-agyapong.jpeg"
            profile.save(
                update_fields=["department", "job_title", "profile_photo"]
            )
        profile.additional_departments.set([drivers_department])
        self.stdout.write(self.style.SUCCESS("Seeded CBDS00041212 — Frences Agyapong"))

        mawuyon, created = User.objects.get_or_create(
            username="CBHR0000101",
            defaults={
                "first_name": "Mawuyon",
                "last_name": "Dericsson",
                "email": "mawuyonderic21@gmail.com",
                "role": roles["Staff"],
                "is_staff_member": True,
            },
        )
        if created:
            mawuyon.set_unusable_password()
            mawuyon.save()
        else:
            mawuyon.first_name = "Mawuyon"
            mawuyon.last_name = "Dericsson"
            mawuyon.email = "mawuyonderic21@gmail.com"
            mawuyon.role = roles["Staff"]
            mawuyon.is_staff_member = True
            mawuyon.save(
                update_fields=[
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "is_staff_member",
                ]
            )

        profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id="CBHR0000101",
            defaults={
                "user": mawuyon,
                "department": hr_department,
                "profile_photo": "employee_photos/mawuyon-dericsson.jpeg",
            },
        )
        if not profile_created:
            if profile.user_id != mawuyon.id:
                raise ValueError(
                    "Employee ID CBHR0000101 is already assigned to another user."
                )
            profile.department = hr_department
            profile.profile_photo = "employee_photos/mawuyon-dericsson.jpeg"
            profile.save(update_fields=["department", "profile_photo"])
        self.stdout.write(
            self.style.SUCCESS("Seeded CBHR0000101 — Mawuyon Dericsson")
        )

        accounting_department = Department.objects.get(name="Accounting")
        eric, created = User.objects.get_or_create(
            username="CBACC0000111212",
            defaults={
                "first_name": "Eric",
                "last_name": "Lawrence",
                "email": "ericlawrence00@gmail.com",
                "role": roles["Staff"],
                "is_staff_member": True,
            },
        )
        if created:
            eric.set_unusable_password()
            eric.save()
        else:
            eric.first_name = "Eric"
            eric.last_name = "Lawrence"
            eric.email = "ericlawrence00@gmail.com"
            eric.role = roles["Staff"]
            eric.is_staff_member = True
            eric.save(
                update_fields=[
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "is_staff_member",
                ]
            )

        profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id="CBACC0000111212",
            defaults={
                "user": eric,
                "department": accounting_department,
                "job_title": "Accountant",
                "profile_photo": "employee_photos/eric-lawrence.jpeg",
            },
        )
        if not profile_created:
            if profile.user_id != eric.id:
                raise ValueError(
                    "Employee ID CBACC0000111212 is already assigned to another user."
                )
            profile.department = accounting_department
            profile.job_title = "Accountant"
            profile.profile_photo = "employee_photos/eric-lawrence.jpeg"
            profile.save(
                update_fields=["department", "job_title", "profile_photo"]
            )
        self.stdout.write(
            self.style.SUCCESS("Seeded CBACC0000111212 — Eric Lawrence")
        )