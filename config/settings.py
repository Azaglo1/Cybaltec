"""
Django settings for the Cybaltec project.

PostgreSQL is used when POSTGRES_DB is present in the environment
(production / docker). Otherwise a local SQLite database is used so the
project runs out-of-the-box for development.
"""
from pathlib import Path
import os

# Load .env file if present
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import dj_database_url
except ImportError:  # optional: only needed when DATABASE_URL is set
    dj_database_url = None

BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY: keep the production key out of source control.
SECRET_KEY = os.environ.get(
    "CYB_SECRET_KEY",
    "dev-insecure-key-change-me-in-production-0123456789abcdef",
)

DEBUG = os.environ.get("CYB_DEBUG", "1") == "1"

ALLOWED_HOSTS = os.environ.get(
    "CYB_ALLOWED_HOSTS", "localhost,127.0.0.1,staff.localhost,portal.localhost,internal.localhost"
).split(",")
CSRF_TRUSTED_ORIGINS = [
    f"https://{host.strip()}"
    for host in os.environ.get(
        "CYB_ALLOWED_HOSTS", "localhost,127.0.0.1,staff.localhost,portal.localhost,internal.localhost"
    ).split(",")
    if host.strip()
]
CYB_STAFF_PORTAL_URL = os.environ.get(
    "CYB_STAFF_PORTAL_URL",
    "http://staff.localhost:8000" if DEBUG else "https://staff.cybaltec.com",
).rstrip("/")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Third-party
    "channels",
    # Local apps
    "apps.core",
    "apps.accounts",
    "apps.departments",
    "apps.employees",
    "apps.attendance",
    "apps.tasks",
    "apps.communication",
    "apps.files",
    "apps.announcements",
    "apps.meetings",
    "apps.leave",
    "apps.notifications",
    "apps.reports",
    "apps.management",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.accounts.middleware.StaffActivityMiddleware",
    "config.middleware.StaffDomainMiddleware",
    "apps.accounts.middleware.RequirePasswordChangeMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = os.environ.get("ROOT_URLCONF", "config.urls")

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Database: DATABASE_URL (Render/managed) > individual POSTGRES_* > SQLite.
if os.environ.get("DATABASE_URL") and dj_database_url:
    DATABASES = {
        "default": dj_database_url.parse(
            os.environ["DATABASE_URL"], conn_max_age=600, conn_health_checks=True
        )
    }
elif os.environ.get("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ.get("POSTGRES_USER", "postgres"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# Transaction Ledger Database (from database acc Flask app)
LEDGER_DB_PATH = BASE_DIR.parent / "database acc" / "transactions.db"
DATABASES["ledger"] = {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": LEDGER_DB_PATH,
}

# Database routers
DATABASE_ROUTERS = ["apps.accounts.routers.LedgerRouter"]

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Accra"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTHENTICATION_BACKENDS = [
    "apps.accounts.backends.EmployeeIdBackend",
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "checkin"
LOGOUT_REDIRECT_URL = "login"

# Email: console backend in development, SMTP in production. Configure the
# SMTP credentials via environment variables. Staff activity digests are sent
# to STAFF_AUDIT_EMAIL on logout.
if DEBUG:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.environ.get("CYB_EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("CYB_EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("CYB_EMAIL_TLS", "1") == "1"
EMAIL_HOST_USER = os.environ.get("CYB_EMAIL_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("CYB_EMAIL_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.environ.get("CYB_EMAIL_FROM", "app.cybaltec@gmail.com")
STAFF_AUDIT_EMAIL = os.environ.get("CYB_STAFF_AUDIT_EMAIL", "moneyrhyno@gmail.com")
MOMO_NUMBER = os.environ.get("CYB_MOMO_NUMBER", "059 253 2960")

# Read-only main-site API key for external portals (header X-API-Key or
# Authorization: Bearer). Empty disables the /api/ endpoints on the public
# site. This is not a staff account credential and grants no staff access.
CYB_MAIN_API_KEY = os.environ.get("CYB_MAIN_API_KEY", "")

# Static files: WhiteNoise compressed + manifest storage in production.
if not DEBUG:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        },
    }

    # Security hardening behind Render's HTTPS proxy.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True

# Channels configuration
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}