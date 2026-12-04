from django.db import migrations
from django.contrib.auth.hashers import make_password


def setup_roles_and_users(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    User = apps.get_model("accounts", "User")
    EmployeeProfile = apps.get_model("employees", "EmployeeProfile")
    Department = apps.get_model("departments", "Department")

    # --- Roles: only CEO, Manager, HR are privileged ---
    ceo_role, _ = Role.objects.get_or_create(
        name="CEO",
        defaults={"description": "Chief Executive Officer — full portal access.", "is_privileged": True},
    )
    ceo_role.is_privileged = True
    ceo_role.save()

    manager_role, _ = Role.objects.get_or_create(
        name="Manager",
        defaults={"description": "Manager — privileged portal access.", "is_privileged": True},
    )
    manager_role.is_privileged = True
    manager_role.save()

    hr_role, _ = Role.objects.get_or_create(
        name="HR",
        defaults={"description": "Human Resources — privileged portal access.", "is_privileged": True},
    )
    hr_role.is_privileged = True
    hr_role.save()

    staff_role, _ = Role.objects.get_or_create(
        name="Staff",
        defaults={"description": "Regular staff member.", "is_privileged": False},
    )
    staff_role.is_privileged = False
    staff_role.save()

    admin_role, _ = Role.objects.get_or_create(
        name="Admin",
        defaults={"description": "Administrator.", "is_privileged": False},
    )
    admin_role.is_privileged = False
    admin_role.save()

    # --- Set all existing users' passwords to "Mybusiness" ---
    for user in User.objects.all():
        user.password = make_password("Mybusiness")
        user.save()

    # --- Assign HR role to users in HR department ---
    try:
        hr_dept = Department.objects.get(name="Human Resource")
        hr_profiles = EmployeeProfile.objects.filter(department=hr_dept)
        for profile in hr_profiles:
            profile.user.role = hr_role
            profile.user.save(update_fields=["role"])
    except Department.DoesNotExist:
        pass

    # --- Create/update new staff members ---
    staff_members = [
        {
            "username": "CBACC0000111212",
            "first_name": "Eric",
            "last_name": "Lawrence",
            "email": "ericlawrence00@gmail.com",
            "employee_id": "CBACC0000111212",
            "job_title": "Accountant",
            "department": "Accounting",
            "role": staff_role,
        },
        {
            "username": "CBHR0000101",
            "first_name": "Mawuyon",
            "last_name": "Dericsson",
            "email": "mawuyonderic21@gmail.com",
            "employee_id": "CBHR0000101",
            "job_title": "HR Staff",
            "department": "Human Resource",
            "role": hr_role,
        },
        {
            "username": "CBENG0000111",
            "first_name": "Owen",
            "last_name": "Wills",
            "email": "owenwills9@gmail.com",
            "employee_id": "CBENG0000111",
            "job_title": "Chief IT Engineer",
            "department": "Electrical Engineering",
            "role": manager_role,
        },
        {
            "username": "CBDS00041212",
            "first_name": "Frences",
            "last_name": "Agyapong",
            "email": "francesagyapong77@gmail.com",
            "employee_id": "CBDS00041212",
            "job_title": "Chief Driver & Automobile Supervisor",
            "department": "Automobile Engineering",
            "role": manager_role,
        },
        {
            "username": "CBHR0000131",
            "first_name": "Mason",
            "last_name": "David",
            "email": "mawuyonderic21@gmail.com",
            "employee_id": "CBHR0000131",
            "job_title": "HR Staff",
            "department": "Human Resource",
            "role": hr_role,
        },
        {
            "username": "CBENG00076109",
            "first_name": "Jason",
            "last_name": "Owusu",
            "email": "jasonowusuty2@gmail.com",
            "employee_id": "CBENG00076109",
            "job_title": "Staff Member",
            "department": "Electrical Engineering",
            "role": staff_role,
        },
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

        # Create/update employee profile
        try:
            dept = Department.objects.get(name=sm["department"])
        except Department.DoesNotExist:
            continue

        profile, profile_created = EmployeeProfile.objects.get_or_create(
            employee_id=sm["employee_id"],
            defaults={
                "user": user,
                "department": dept,
                "job_title": sm["job_title"],
                "employment_type": "full_time",
            },
        )
        if not profile_created:
            profile.user = user
            profile.department = dept
            profile.job_title = sm["job_title"]
            profile.employment_type = "full_time"
            profile.save()


def reverse_setup(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0008_set_admin_password"),
        ("employees", "0004_alter_employeeprofile_options"),
        ("departments", "__latest__"),
    ]

    operations = [
        migrations.RunPython(setup_roles_and_users, reverse_setup),
    ]
