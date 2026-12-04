import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()
from django.db import connection

with connection.cursor() as cursor:
    cursor.execute("DELETE FROM django_migrations WHERE app='accounts' AND name NOT IN ('0001_initial', '0002_staffsession_staffactivity', '0003_staffsession_checked_in', '0004_create_ceo_user', '0005_update_ceo_password', '0006_user_must_change_password_and_more', '0007_create_staff_user', '0008_set_admin_password')")
    cursor.execute("DELETE FROM django_migrations WHERE app='core' AND name='0002_rolepermission'")
    print("Deleted accounts 0009-0015 and core.0002 from django_migrations")