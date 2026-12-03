from io import StringIO

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

User = get_user_model()


class StaffPasswordChangeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            username="password-flow",
            email="password-flow@example.com",
            password="Previous-Password-948!",
            must_change_password=True,
        )

    def test_temporary_password_login_redirects_to_password_change(self):
        response = self.client.post(
            "/login/",
            {"username": self.user.username, "password": "Previous-Password-948!"},
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertRedirects(
            response,
            "/accounts/password-change/",
            fetch_redirect_response=False,
        )

    def test_temporary_password_cannot_open_other_staff_pages(self):
        self.client.force_login(self.user)

        response = self.client.get(
            "/dashboard/", HTTP_HOST="staff.localhost:8000"
        )

        self.assertRedirects(
            response,
            "/accounts/password-change/",
            fetch_redirect_response=False,
        )

    def test_password_change_clears_flag_and_returns_to_check_in(self):
        self.client.force_login(self.user)

        response = self.client.post(
            "/accounts/password-change/",
            {
                "old_password": "Previous-Password-948!",
                "new_password1": "New-Unique-Password-573!",
                "new_password2": "New-Unique-Password-573!",
            },
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertRedirects(response, "/check-in/", fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertFalse(self.user.must_change_password)
        self.assertTrue(self.user.check_password("New-Unique-Password-573!"))

    def test_forced_change_does_not_affect_public_site(self):
        self.client.force_login(self.user)

        response = self.client.get("/", HTTP_HOST="localhost:8000")

        self.assertEqual(response.status_code, 200)


class IssueTemporaryPasswordsTests(TestCase):
    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
    )
    def test_sends_distinct_passwords_and_skips_accounts_already_issued(self):
        User.objects.update(temporary_password_issued=True)
        first = User.objects.create_user(
            username="staff-one",
            email="shared@example.com",
            password="Old-Password-111!",
        )
        second = User.objects.create_user(
            username="staff-two",
            email="shared@example.com",
            password="Old-Password-222!",
        )
        output = StringIO()

        call_command("issue_temporary_passwords", stdout=output)

        self.assertEqual(len(mail.outbox), 2)
        passwords = [
            message.body.split("Temporary password: ", 1)[1].splitlines()[0]
            for message in mail.outbox
        ]
        self.assertNotEqual(passwords[0], passwords[1])
        self.assertNotIn("Temporary password:", output.getvalue())

        for user, password in zip((first, second), passwords):
            user.refresh_from_db()
            self.assertTrue(user.check_password(password))
            self.assertTrue(user.must_change_password)
            self.assertTrue(user.temporary_password_issued)

        call_command("issue_temporary_passwords", stdout=StringIO())
        self.assertEqual(len(mail.outbox), 2)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
    )
    def test_missing_email_aborts_before_modifying_any_account(self):
        first = User.objects.create_user(
            username="staff-with-email",
            email="staff@example.com",
            password="Existing-Password-384!",
        )
        User.objects.create_user(
            username="staff-without-email",
            email="",
            password="Existing-Password-485!",
        )

        with self.assertRaises(CommandError):
            call_command("issue_temporary_passwords", stdout=StringIO())

        first.refresh_from_db()
        self.assertTrue(first.check_password("Existing-Password-384!"))
        self.assertFalse(first.temporary_password_issued)
        self.assertEqual(mail.outbox, [])

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend"
    )
    def test_refuses_to_send_passwords_to_console_backend(self):
        user = User.objects.create_user(
            username="console-user",
            email="console@example.com",
            password="Existing-Password-384!",
        )

        with self.assertRaises(CommandError):
            call_command("issue_temporary_passwords", stdout=StringIO())

        user.refresh_from_db()
        self.assertTrue(user.check_password("Existing-Password-384!"))
        self.assertFalse(user.temporary_password_issued)
