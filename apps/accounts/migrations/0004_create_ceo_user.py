from django.contrib.auth.hashers import make_password
from django.db import migrations


def create_ceo_user(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    User = apps.get_model("accounts", "User")
    EmployeeProfile = apps.get_model("employees", "EmployeeProfile")

    ceo_role, _ = Role.objects.get_or_create(
        name="CEO",
        defaults={
            "description": "Chief Executive Officer — full portal access.",
            "is_privileged": True,
        },
    )

    ceo_user, created = User.objects.get_or_create(
        username="CB000000",
        defaults={
            "first_name": "Ryan",
            "last_name": "Howard",
            "email": "moneyrhyno@gmail.com",
            "is_superuser": True,
            "is_staff": True,
            "is_staff_member": True,
            "role": ceo_role,
            "password": make_password(None),
        },
    )
    if created:
        EmployeeProfile.objects.create(
            user=ceo_user,
            employee_id="CB000000",
            job_title="Chief Executive Officer",
            department=None,
        )


def remove_ceo_user(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    Role = apps.get_model("accounts", "Role")
    User.objects.filter(username="CB000000").delete()
    Role.objects.filter(name="CEO", is_privileged=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_staffsession_checked_in"),
        ("employees", "0001_initial"),
        ("departments", "__latest__"),
    ]

    operations = [
        migrations.RunPython(create_ceo_user, remove_ceo_user),
    ]
