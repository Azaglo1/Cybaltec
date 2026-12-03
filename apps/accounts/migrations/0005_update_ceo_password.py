from django.contrib.auth.hashers import make_password
from django.db import migrations


def update_ceo_password(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    try:
        user = User.objects.get(username="CB000000")
        user.password = make_password(None)
        user.save(update_fields=["password"])
    except User.DoesNotExist:
        pass


def reverse_ceo_password(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_create_ceo_user"),
    ]

    operations = [
        migrations.RunPython(update_ceo_password, reverse_ceo_password),
    ]
