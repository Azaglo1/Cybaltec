import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType

# Check content types
for ct in ContentType.objects.all():
    perms = Permission.objects.filter(content_type=ct)
    if perms.exists():
        codenames = list(perms.values_list('codename', flat=True))
        print(f'{ct.app_label}.{ct.model}: {codenames}')