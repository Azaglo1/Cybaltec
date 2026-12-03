"""
WSGI config for Cybaltec public website.

For Render web service: cybaltec
"""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("ROOT_URLCONF", "config.urls")

application = get_wsgi_application()
