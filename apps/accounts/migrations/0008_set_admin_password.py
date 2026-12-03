from django.db import migrations
from django.contrib.auth import get_user_model


def set_admin_password(apps, schema_editor):
    User = get_user_model()
    try:
        user = User.objects.get(username="admin")
        user.set_password("Cybaltec2026!")
        user.is_superuser = True
        user.is_staff = True
        user.is_staff_member = True
        user.save()
    except User.DoesNotExist:
        pass


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0007_create_staff_user"),
    ]

    operations = [
        migrations.RunPython(set_admin_password, migrations.RunPython.noop),
    ]
