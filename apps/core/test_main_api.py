from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from apps.accounts.models import Customer, Invoice, Payment
from apps.tasks.models import Task

from .models import Inquiry

KEY = "test-main-api-key-0123456789abcdef"


@override_settings(CYB_MAIN_API_KEY=KEY)
class MainSiteApiTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="api-tester", password="unused-test-password-1"
        )
        self.customer = Customer.objects.create(
            name="Ama Serwaa", email="ama@example.com", phone="0200000000"
        )
        self.invoice = Invoice.objects.create(
            invoice_number="INV-TEST-1",
            customer=self.customer,
            subtotal=Decimal("100.00"),
            total=Decimal("100.00"),
            due_date=date.today() + timedelta(days=30),
            created_by=self.user,
        )
        self.payment = Payment.objects.create(
            invoice=self.invoice,
            amount=Decimal("40.00"),
            method="mobile_money",
            reference="MM-REF-1",
            recorded_by=self.user,
        )
        self.booking = Task.objects.create(
            title="Service request: Website design",
            description="From: Ama Serwaa <ama@example.com>\n\nNeed a 5-page site",
        )
        self.inquiry = Inquiry.objects.create(
            product_slug="apprhyno",
            name="Kofi Mensah",
            email="kofi@example.com",
            message="Pricing?",
        )

    def test_no_key_rejected(self):
        resp = self.client.get("/api/bookings/")
        self.assertEqual(resp.status_code, 401)

    def test_wrong_key_rejected(self):
        resp = self.client.get("/api/bookings/", HTTP_X_API_KEY="wrong-key")
        self.assertEqual(resp.status_code, 401)

    def test_bookings_with_api_key(self):
        resp = self.client.get("/api/bookings/", HTTP_X_API_KEY=KEY)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["count"], 1)
        row = data["results"][0]
        self.assertEqual(row["service"], "Website design")
        self.assertEqual(row["name"], "Ama Serwaa")
        self.assertEqual(row["email"], "ama@example.com")
        self.assertIn("5-page site", row["details"])

    def test_payments_with_bearer_key(self):
        resp = self.client.get("/api/payments/", HTTP_AUTHORIZATION=f"Bearer {KEY}")
        self.assertEqual(resp.status_code, 200)
        row = resp.json()["results"][0]
        self.assertEqual(row["amount"], "40.00")
        self.assertEqual(row["method"], "mobile_money")
        self.assertEqual(row["invoice_number"], "INV-TEST-1")
        self.assertEqual(row["customer_email"], "ama@example.com")

    def test_invoices_customers_inquiries(self):
        inv = self.client.get("/api/invoices/", HTTP_X_API_KEY=KEY).json()["results"][0]
        self.assertEqual(inv["balance_due"], "60.00")
        cust = self.client.get("/api/customers/", HTTP_X_API_KEY=KEY).json()["results"][0]
        self.assertEqual(cust["email"], "ama@example.com")
        inq = self.client.get("/api/inquiries/", HTTP_X_API_KEY=KEY).json()["results"][0]
        self.assertEqual(inq["product_slug"], "apprhyno")
        self.assertFalse(inq["is_replied"])

    def test_summary(self):
        resp = self.client.get("/api/summary/", HTTP_X_API_KEY=KEY)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["bookings_total"], 1)
        self.assertEqual(data["payments_count_30d"], 1)
        self.assertEqual(data["inquiries_unreplied"], 1)
        self.assertEqual(data["customers_total"], 1)

    def test_post_not_allowed(self):
        resp = self.client.post("/api/bookings/", HTTP_X_API_KEY=KEY)
        self.assertEqual(resp.status_code, 405)

    @override_settings(CYB_MAIN_API_KEY="")
    def test_disabled_when_key_unset(self):
        resp = self.client.get("/api/bookings/", HTTP_X_API_KEY=KEY)
        self.assertEqual(resp.status_code, 503)
