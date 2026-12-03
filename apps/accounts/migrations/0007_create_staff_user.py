from django.db import migrations
from django.contrib.auth import get_user_model


def create_staff_user(apps, schema_editor):
    User = get_user_model()
    user, created = User.objects.get_or_create(
        username="admin",
        defaults={
            "email": "admin@cybaltech.com",
            "is_superuser": True,
            "is_staff": True,
            "is_staff_member": True,
        },
    )
    if created:
        user.set_password("Cybaltec2026!")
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
