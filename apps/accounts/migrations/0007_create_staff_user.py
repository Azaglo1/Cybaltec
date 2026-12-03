from django.db import migrations
from django.contrib.auth import get_user_model


def create_staff_user(apps, schema_editor):
    User = get_user_model()
    user = User.objects.create_superuser(
        username="admin",
        email="admin@cybaltech.com",
        password="Cybaltec2026!",
    )
    user.is_staff_member = True
    user.save()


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
