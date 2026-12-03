"""
WSGI config for Cybaltec staff portal.

For Render web service: cybaltec-staff
"""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("ROOT_URLCONF", "config.staff_urls")

application = get_wsgi_application()
