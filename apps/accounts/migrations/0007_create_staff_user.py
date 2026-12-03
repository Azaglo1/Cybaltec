from django.db import migrations
from django.contrib.auth import get_user_model


def create_staff_user(apps, schema_editor):
    User = get_user_model()
    Role = apps.get_model("accounts", "Role")

    # Create an Admin role if none exists
    admin_role, _ = Role.objects.get_or_create(
        name="Admin",
        defaults={"is_privileged": True, "description": "Administrator with full access"},
    )

    # Create superuser
    User.objects.create_superuser(
        username="admin",
        email="admin@cybaltech.com",
        password="Cybaltec2026!",
        role=admin_role,
        is_staff_member=True,
    )


def reverse_staff_user(apps, schema_editor):
    User = get_user_model()
    User.objects.filter(username="admin").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0006_user_must_change_password_and_more"),
    ]

    operations = [
        migrations.RunPython(create_staff_user, reverse_staff_user),
    ]
