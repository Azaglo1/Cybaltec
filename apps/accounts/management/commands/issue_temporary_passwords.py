import secrets
from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.mail import BadHeaderError, send_mail
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email


class Command(BaseCommand):
    help = "Email unique temporary passwords to active accounts not yet issued one."

    def handle(self, *args, **options):
        User = get_user_model()
        users = list(
            User.objects.filter(
                is_active=True,
                temporary_password_issued=False,
            ).order_by("pk")
        )
        if not users:
            self.stdout.write("No active accounts need a temporary password.")
            return

        self._validate_delivery_settings()
        self._validate_recipients(users)

        issued = 0
        for user in users:
            previous_values = (
                user.password,
                user.must_change_password,
                user.temporary_password_issued,
            )
            temporary_password = secrets.token_urlsafe(18)
            user.set_password(temporary_password)
            user.must_change_password = True
            user.temporary_password_issued = True
            user.save(
                update_fields=[
                    "password",
                    "must_change_password",
                    "temporary_password_issued",
                ]
            )

            try:
                sent = send_mail(
                    subject="Your Cybaltec staff portal temporary password",
                    message=(
                        f"Hello {user.get_full_name() or user.username},\n\n"
                        "A temporary password has been issued for your staff "
                        f"portal account ({user.username}).\n\n"
                        f"Temporary password: {temporary_password}\n\n"
                        "Sign in at "
                        f"{settings.CYB_STAFF_PORTAL_URL}/login/ and change "
                        "this password when prompted."
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )
            except (BadHeaderError, OSError, SMTPException):
                self._restore_user(user, previous_values)
                raise CommandError(
                    "Email delivery failed. Previously delivered accounts "
                    "remain issued; the failed account was restored. Check "
                    "SMTP configuration and retry."
                ) from None

            if sent != 1:
                self._restore_user(user, previous_values)
                raise CommandError(
                    "Email delivery failed. Previously delivered accounts "
                    "remain issued; the failed account was restored. Check "
                    "SMTP configuration and retry."
                )
            issued += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Temporary passwords emailed to {issued} account(s)."
            )
        )

    @staticmethod
    def _restore_user(user, previous_values):
        (
            user.password,
            user.must_change_password,
            user.temporary_password_issued,
        ) = previous_values
        user.save(
            update_fields=[
                "password",
                "must_change_password",
                "temporary_password_issued",
            ]
        )

    @staticmethod
    def _validate_delivery_settings():
        smtp_backend = "django.core.mail.backends.smtp.EmailBackend"
        test_backend = "django.core.mail.backends.locmem.EmailBackend"
        if settings.EMAIL_BACKEND not in {smtp_backend, test_backend}:
            raise CommandError(
                "Configure the SMTP email backend before issuing passwords; "
                "console email is not safe for credentials."
            )
        if settings.EMAIL_BACKEND == smtp_backend and not all(
            (
                settings.EMAIL_HOST,
                settings.EMAIL_HOST_USER,
                settings.EMAIL_HOST_PASSWORD,
                settings.DEFAULT_FROM_EMAIL,
            )
        ):
            raise CommandError(
                "Configure CYB_EMAIL_HOST, CYB_EMAIL_USER, "
                "CYB_EMAIL_PASSWORD, and CYB_EMAIL_FROM before issuing passwords."
            )

    @staticmethod
    def _validate_recipients(users):
        missing = [user.username for user in users if not user.email.strip()]
        if missing:
            raise CommandError(
                "Add email addresses for these accounts before issuing "
                f"passwords: {', '.join(missing)}."
            )

        invalid = []
        for user in users:
            try:
                validate_email(user.email)
            except ValidationError:
                invalid.append(user.username)
        if invalid:
            raise CommandError(
                "Correct the email addresses for these accounts before "
                f"issuing passwords: {', '.join(invalid)}."
            )
