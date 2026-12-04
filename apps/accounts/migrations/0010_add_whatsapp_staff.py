from django.db import migrations
from django.contrib.auth.hashers import make_password


def add_whatsapp_staff(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    User = apps.get_model("accounts", "User")
    EmployeeProfile = apps.get_model("employees", "EmployeeProfile")
    Department = apps.get_model("departments", "Department")

    staff_role, _ = Role.objects.get_or_create(
        name="Staff",
        defaults={"description": "Regular staff member.", "is_privileged": False},
    )

    engineering_dept, _ = Department.objects.get_or_create(
        name="Engineering",
        defaults={"code": "ENG"},
    )
    drivers_dept, _ = Department.objects.get_or_create(
        name="Drivers",
        defaults={"code": "DRV"},
    )
    software_dept, _ = Department.objects.get_or_create(
        name="Software",
        defaults={"code": "SOFT"},
    )

    staff_members = [
        # From WhatsApp — new staff not already in system
        {"username": "CBENG00076523", "first_name": "Tery", "last_name": "Hamrel", "email": "teryhamrel@gmail.com", "employee_id": "CBENG00076523", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG00076009", "first_name": "Jacob", "last_name": "Luis", "email": "jacobluis@gmail.com", "employee_id": "CBENG00076009", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG00076500", "first_name": "Frank", "last_name": "Asari", "email": "frankasari@gmail.com", "employee_id": "CBENG00076500", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG00076541", "first_name": "Harris", "last_name": "Achmpong", "email": "harrisachmpong@gmail.com", "employee_id": "CBENG00076541", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG000709123", "first_name": "Harris", "last_name": "Achmpong", "email": "harrisachmpong2@gmail.com", "employee_id": "CBENG000709123", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG00076994", "first_name": "Lorence", "last_name": "Jason", "email": "lorencejason@gmail.com", "employee_id": "CBENG00076994", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG00076992", "first_name": "Kofi", "last_name": "Aguman", "email": "kofiaguman@gmail.com", "employee_id": "CBENG00076992", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBCD00076991", "first_name": "James", "last_name": "Offori", "email": "jamesoffori@gmail.com", "employee_id": "CBCD00076991", "job_title": "Coder", "department": software_dept, "role": staff_role},
        {"username": "CBCD00076907", "first_name": "Daneil", "last_name": "Walter", "email": "daniwalter@gmail.com", "employee_id": "CBCD00076907", "job_title": "Staff Member", "department": software_dept, "role": staff_role},
        {"username": "CBCD00076954", "first_name": "Brayan", "last_name": "Genter", "email": "brayangenter@gmail.com", "employee_id": "CBCD00076954", "job_title": "Staff Member", "department": software_dept, "role": staff_role},
        {"username": "CBCD00076102", "first_name": "Jason", "last_name": "Owusu", "email": "jasonowusu2@gmail.com", "employee_id": "CBCD00076102", "job_title": "Staff Member", "department": software_dept, "role": staff_role},
        {"username": "CBCD000709549", "first_name": "Garry", "last_name": "Thomas", "email": "garrysthomas@gmail.com", "employee_id": "CBCD000709549", "job_title": "Staff Member", "department": software_dept, "role": staff_role},
        {"username": "CBENG00010912", "first_name": "Harry", "last_name": "Brase", "email": "harrybrase@gmail.com", "employee_id": "CBENG00010912", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG00010983", "first_name": "Alfred", "last_name": "Iyon", "email": "alfrediyon@gmail.com", "employee_id": "CBENG00010983", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG00010981", "first_name": "Kenny", "last_name": "Morgan", "email": "kennymorgan@gmail.com", "employee_id": "CBENG00010981", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG00010982", "first_name": "Willson", "last_name": "Morgan", "email": "willsonmorgan@gmail.com", "employee_id": "CBENG00010982", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG00010986", "first_name": "Micheal", "last_name": "Harris", "email": "michealharris@gmail.com", "employee_id": "CBENG00010986", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
        {"username": "CBENG00010984", "first_name": "Owen", "last_name": "Williams", "email": "owenwilliams@gmail.com", "employee_id": "CBENG00010984", "job_title": "Staff Member", "department": engineering_dept, "role": staff_role},
    ]

    for sm in staff_members:
        user, created = User.objects.get_or_create(
            username=sm["username"],
            defaults={
                "first_name": sm["first_name"],
                "last_name": sm["last_name"],
                "email": sm["email"],
                "role": sm["role"],
                "is_staff_member": True,
            },
        )
        if not created:
            user.first_name = sm["first_name"]
            user.last_name = sm["last_name"]
            user.email = sm["email"]
            user.role = sm["role"]
            user.is_staff_member = True
        user.password = make_password("Mybusiness")
        user.save()

        profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id=sm["employee_id"],
            defaults={
                "user": user,
                "department": sm["department"],
                "job_title": sm["job_title"],
                "employment_type": "full_time",
            },
        )
        if not profile_created:
            profile.user = user
            profile.department = sm["department"]
            profile.job_title = sm["job_title"]
            profile.employment_type = "full_time"
            profile.save()


def reverse_setup(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0009_setup_roles_and_passwords"),
        ("employees", "0001_initial"),
        ("departments", "__latest__"),
    ]

    operations = [
        migrations.RunPython(add_whatsapp_staff, reverse_setup),
    ]
