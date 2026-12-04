import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType

# Create missing custom permissions
custom_perms = [
    ('tasks', 'task', 'approve_task', 'Can approve task'),
    ('tasks', 'task', 'decline_task', 'Can decline task'),
    ('tasks', 'task', 'change_own_task', 'Can change own task'),
    ('leave', 'leaverequest', 'approve_leaverequest', 'Can approve leave request'),
    ('leave', 'leaverequest', 'view_own_leaverequest', 'Can view own leave request'),
    ('attendance', 'attendance', 'view_own_attendance', 'Can view own attendance'),
    ('employees', 'employeeprofile', 'view_own_profile', 'Can view own profile'),
    ('meetings', 'meeting', 'join_meeting', 'Can join meeting'),
    ('files', 'document', 'add_document', 'Can add document'),
    ('files', 'document', 'view_document', 'Can view document'),
    ('notifications', 'notification', 'mark_read', 'Can mark notification as read'),
]

for app_label, model, codename, name in custom_perms:
    try:
        ct = ContentType.objects.get(app_label=app_label, model=model)
        perm, created = Permission.objects.get_or_create(
            codename=codename,
            content_type=ct,
            defaults={'name': name}
        )
        if created:
            print(f'Created: {app_label}.{codename}')
        else:
            print(f'Exists: {app_label}.{codename}')
    except ContentType.DoesNotExist:
        print(f'ContentType not found: {app_label}.{model}')

print('Done!')