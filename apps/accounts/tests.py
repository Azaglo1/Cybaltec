from io import StringIO

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.departments.models import Department
from apps.employees.models import EmployeeProfile
from .models import (
    PortfolioSnapshot,
    PortfolioStock,
    PortfolioTransaction,
    StaffSession,
)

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


class AccountsPortfolioTests(TestCase):
    def setUp(self):
        self.accountant = User.objects.create_user(
            username="accounts-user",
            password="Portfolio-Password-543!",
            is_staff_member=True,
        )
        accounting = Department.objects.create(name="Accounting", code="ACC")
        EmployeeProfile.objects.create(
            user=self.accountant,
            employee_id="ACC-001",
            department=accounting,
            job_title="Accountant",
        )
        self.client.force_login(self.accountant)

    def test_accounting_department_can_access_its_portfolio(self):
        response = self.client.get(
            "/accounts/portfolio/", HTTP_HOST="staff.localhost:8000"
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Investment portfolio")
        self.assertContains(response, "No confirmed monthly change")

    def test_staff_dashboard_routes_checked_in_accounting_users_to_portfolio(self):
        session = self.client.session
        session.save()
        StaffSession.objects.create(
            user=self.accountant,
            session_key=session.session_key,
            checked_in=True,
            checkin_photo="staff_checkin/test-photo.jpg",
        )

        response = self.client.get(
            "/dashboard/", HTTP_HOST="staff.localhost:8000"
        )

        self.assertRedirects(
            response,
            "/accounts/portfolio/",
            fetch_redirect_response=False,
        )

    def test_other_staff_cannot_view_or_change_portfolio(self):
        other_staff = User.objects.create_user(
            username="other-staff",
            password="Staff-Password-765!",
            is_staff_member=True,
        )
        self.client.force_login(other_staff)

        response = self.client.get(
            "/accounts/portfolio/", HTTP_HOST="staff.localhost:8000"
        )

        self.assertEqual(response.status_code, 403)

        response = self.client.post(
            "/accounts/portfolio/snapshots/new/",
            {
                "month": timezone.localdate().replace(day=1).isoformat(),
                "value_gbp": "31000.00",
                "monthly_change_percent": "1.70",
            },
            HTTP_HOST="staff.localhost:8000",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(PortfolioSnapshot.objects.count(), 0)

    def test_transactions_track_holdings_and_reject_overselling(self):
        stock = PortfolioStock.objects.create(
            company_name="Example AI Systems",
            ticker="EXAI",
            currency="USD",
            current_price="100.00",
            price_as_of=timezone.localdate(),
        )
        today = timezone.localdate().isoformat()
        buy_response = self.client.post(
            "/accounts/portfolio/transactions/new/",
            {
                "stock": stock.pk,
                "transaction_type": PortfolioTransaction.BUY,
                "quantity": "5",
                "price_per_share": "100",
                "transaction_date": today,
            },
            HTTP_HOST="staff.localhost:8000",
        )
        self.assertEqual(buy_response.status_code, 302)
        self.assertEqual(PortfolioTransaction.objects.count(), 1)
        dashboard = self.client.get(
            "/accounts/portfolio/", HTTP_HOST="staff.localhost:8000"
        )
        self.assertContains(dashboard, "USD 500.00")

        sell_response = self.client.post(
            "/accounts/portfolio/transactions/new/",
            {
                "stock": stock.pk,
                "transaction_type": PortfolioTransaction.SELL,
                "quantity": "6",
                "price_per_share": "110",
                "transaction_date": today,
            },
            HTTP_HOST="staff.localhost:8000",
        )
        self.assertEqual(sell_response.status_code, 200)
        self.assertEqual(PortfolioTransaction.objects.count(), 1)
        self.assertContains(sell_response, "Only 5 shares are recorded as available to sell.")

    def test_monthly_figures_are_manual_and_use_gbp(self):
        month = timezone.localdate().replace(day=1)
        response = self.client.post(
            "/accounts/portfolio/snapshots/new/",
            {
                "month": month.isoformat(),
                "value_gbp": "31000.00",
                "monthly_change_percent": "1.70",
                "note": "",
            },
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertEqual(response.status_code, 302)
        snapshot = PortfolioSnapshot.objects.get()
        self.assertEqual(snapshot.value_gbp, 31000)
        self.assertEqual(str(snapshot.monthly_change_percent), "1.70")
        self.assertEqual(snapshot.recorded_by, self.accountant)
        dashboard = self.client.get(
            "/accounts/portfolio/", HTTP_HOST="staff.localhost:8000"
        )
        self.assertContains(dashboard, "£31,000.00")
        self.assertContains(dashboard, "1.70%")
