from io import BytesIO
import tempfile
from datetime import datetime
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image


def checkin_image(name="checkin.jpg", content_type="image/jpeg"):
    image = Image.new("RGB", (2, 2), color=(20, 40, 60))
    content = BytesIO()
    image.save(content, format="JPEG" if content_type == "image/jpeg" else "PNG")
    return SimpleUploadedFile(
        name,
        content.getvalue(),
        content_type=content_type,
    )


class HostSeparatedPortalTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=self.media_dir.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(self.media_dir.cleanup)

    def test_public_homepage_and_service_booking_remain_available(self):
        homepage = self.client.get("/", HTTP_HOST="localhost:8000")
        booking = self.client.get("/book/", HTTP_HOST="localhost:8000")

        self.assertEqual(homepage.status_code, 200)
        self.assertContains(homepage, "data-slideshow")
        self.assertContains(homepage, "slide-1.jpeg")
        self.assertContains(homepage, "slide-2.jpeg")
        self.assertContains(homepage, "slide-3.mp4")
        self.assertEqual(booking.status_code, 200)

    def test_product_pages_show_drone_and_robot_images(self):
        products = self.client.get(
            "/products-and-solutions/", HTTP_HOST="localhost:8000"
        )
        robotics = self.client.get(
            "/products-and-solutions/1d38/", HTTP_HOST="localhost:8000"
        )

        self.assertContains(products, "robotics-production-1.jpeg")
        self.assertContains(products, "robotics-production-2.jpeg")
        self.assertContains(robotics, "robotics-production-1.jpeg")

    def test_staff_routes_are_not_available_on_the_public_host(self):
        for path in ("/login/", "/dashboard/", "/management/", "/admin/"):
            with self.subTest(path=path):
                response = self.client.get(path, HTTP_HOST="localhost:8000")
                self.assertEqual(response.status_code, 404)

    def test_staff_host_serves_login_and_protects_dashboard(self):
        login = self.client.get("/login/", HTTP_HOST="staff.localhost:8000")
        dashboard = self.client.get("/dashboard/", HTTP_HOST="staff.localhost:8000")

        self.assertEqual(login.status_code, 200)
        self.assertContains(login, 'rel="manifest"')
        self.assertContains(login, "Install app")
        self.assertContains(login, "Announcements")
        self.assertContains(login, "Leadership")
        self.assertContains(login, "Year-end maintenance window")
        self.assertEqual(dashboard.status_code, 302)
        self.assertEqual(dashboard["Location"], "/login/?next=/dashboard/")

    def test_staff_service_worker_allows_portal_scope_without_caching(self):
        response = self.client.get(
            "/service-worker.js", HTTP_HOST="staff.localhost:8000"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Service-Worker-Allowed"], "/")
        self.assertEqual(response["Cache-Control"], "no-cache")
        self.assertContains(response, "fetch(event.request)")

    def test_authenticated_staff_dashboard_renders_on_staff_host(self):
        user = get_user_model().objects.create_superuser(
            username="portal-test", email="portal-test@example.com", password="test-pass"
        )
        self.client.force_login(user)

        dashboard_redirect = self.client.get(
            "/dashboard/", HTTP_HOST="staff.localhost:8000"
        )
        self.assertRedirects(
            dashboard_redirect, "/check-in/", fetch_redirect_response=False
        )

        checkin_page = self.client.get(
            "/check-in/", HTTP_HOST="staff.localhost:8000"
        )
        self.assertContains(checkin_page, "Where are you working today?")
        self.assertContains(checkin_page, 'value="office"')
        self.assertContains(checkin_page, 'value="remote"')

        checkin = self.client.post(
            "/accounts/checkin/",
            {"consent": "off"},
            HTTP_HOST="staff.localhost:8000",
        )
        self.assertEqual(checkin.status_code, 400)
        self.assertEqual(checkin.json()["error"], "consent_required")

        no_photo = self.client.post(
            "/accounts/checkin/",
            {"consent": "on"},
            HTTP_HOST="staff.localhost:8000",
        )
        self.assertEqual(no_photo.status_code, 400)
        self.assertEqual(no_photo.json()["error"], "photo_required")

        dashboard_still_blocked = self.client.get(
            "/dashboard/", HTTP_HOST="staff.localhost:8000"
        )
        self.assertRedirects(
            dashboard_still_blocked, "/check-in/", fetch_redirect_response=False
        )

        invalid_photo = SimpleUploadedFile(
            "not-a-photo.jpg",
            b"not an image",
            content_type="image/jpeg",
        )
        invalid_checkin = self.client.post(
            "/accounts/checkin/",
            {"consent": "on", "photo": invalid_photo},
            HTTP_HOST="staff.localhost:8000",
        )
        self.assertEqual(invalid_checkin.status_code, 400)
        self.assertEqual(invalid_checkin.json()["error"], "invalid_photo")

        missing_location = self.client.post(
            "/accounts/checkin/",
            {"consent": "on", "photo": checkin_image()},
            HTTP_HOST="staff.localhost:8000",
        )
        self.assertEqual(missing_location.status_code, 400)
        self.assertEqual(
            missing_location.json()["error"], "work_location_required"
        )

        checkin = self.client.post(
            "/accounts/checkin/",
            {
                "consent": "on",
                "work_location": "remote",
                "photo": checkin_image(),
            },
            HTTP_HOST="staff.localhost:8000",
        )
        self.assertEqual(checkin.status_code, 200)
        self.assertTrue(checkin.json()["ok"])
        self.assertTrue(checkin.json()["photo"])

        from apps.accounts.models import StaffSession

        staff_session = StaffSession.objects.get(
            user=user,
            session_key=self.client.session.session_key,
        )
        self.addCleanup(staff_session.checkin_photo.delete, save=False)
        self.assertTrue(staff_session.checked_in)
        self.assertTrue(staff_session.checkin_photo)

        from apps.attendance.models import Attendance

        attendance = Attendance.objects.get(employee=user, date=timezone.localdate())
        self.assertEqual(attendance.work_location, "remote")

        dashboard = self.client.get(
            "/dashboard/", HTTP_HOST="staff.localhost:8000"
        )
        self.assertEqual(dashboard.status_code, 200)
        self.assertNotContains(dashboard, "Attendance (30d)")
        self.assertContains(dashboard, "Attendance (last 30 days)")
        self.assertContains(dashboard, "Remote work days: 1")
        self.assertEqual(dashboard.context["remote_days"], 1)

    def test_staff_attendance_list_only_shows_their_own_records(self):
        from apps.accounts.models import Role
        from apps.attendance.models import Attendance

        privileged_role = Role.objects.create(name="HR", is_privileged=True)
        employee = get_user_model().objects.create_user(
            username="attendance-owner",
            password="test-pass",
            is_staff_member=True,
            role=privileged_role,
        )
        other_employee = get_user_model().objects.create_user(
            username="other-attendance-owner",
            password="test-pass",
            is_staff_member=True,
        )
        today = timezone.localdate()
        Attendance.objects.create(employee=employee, date=today)
        Attendance.objects.create(employee=other_employee, date=today)
        self.client.force_login(employee)

        response = self.client.get(
            "/management/attendance/", HTTP_HOST="staff.localhost:8000"
        )

        self.assertContains(response, employee.username)
        self.assertContains(response, other_employee.username)
        self.assertEqual(len(response.context["object_list"]), 2)

    def test_privileged_user_can_see_all_attendance_records(self):
        from apps.accounts.models import Role
        from apps.attendance.models import Attendance

        privileged_role = Role.objects.create(name="Attendance Admin", is_privileged=True)
        admin = get_user_model().objects.create_user(
            username="attendance-admin",
            password="test-pass",
            role=privileged_role,
            is_staff_member=True,
        )
        employee = get_user_model().objects.create_user(
            username="attendance-visible",
            password="test-pass",
            is_staff_member=True,
        )
        Attendance.objects.create(employee=employee, date=timezone.localdate())
        self.client.force_login(admin)

        response = self.client.get(
            "/management/attendance/", HTTP_HOST="staff.localhost:8000"
        )

        self.assertContains(response, employee.username)
        self.assertEqual(
            {record.employee_id for record in response.context["object_list"]},
            {admin.pk, employee.pk},
        )

    @patch(
        "apps.accounts.signals.timezone.localtime",
        return_value=datetime(2026, 12, 3, 9, 0),
    )
    def test_login_at_nine_is_not_late(self, _localtime):
        from apps.attendance.models import Attendance

        user = get_user_model().objects.create_user(
            username="on-time-attendance",
            password="test-pass",
            is_staff_member=True,
        )
        self.client.force_login(user)

        attendance = Attendance.objects.get(
            employee=user, date=datetime(2026, 12, 3).date()
        )
        self.assertEqual(attendance.status, "present")
        self.assertFalse(attendance.is_late)

    @patch(
        "apps.accounts.signals.timezone.localtime",
        return_value=datetime(2026, 12, 3, 9, 1),
    )
    def test_login_after_nine_is_recorded_late_once_per_day(self, _localtime):
        from apps.attendance.models import Attendance

        user = get_user_model().objects.create_user(
            username="late-attendance",
            password="test-pass",
            is_staff_member=True,
        )
        self.client.force_login(user)
        self.client.force_login(user)

        attendance = Attendance.objects.get(
            employee=user, date=datetime(2026, 12, 3).date()
        )
        self.assertEqual(attendance.status, "late")
        self.assertTrue(attendance.is_late)
        self.assertEqual(
            Attendance.objects.filter(employee=user, date=attendance.date).count(),
            1,
        )

    @patch(
        "apps.accounts.views.timezone.localtime",
        return_value=datetime(2026, 12, 3, 16, 59),
    )
    def test_logout_before_five_records_half_day_and_retains_late_arrival(
        self, _localtime
    ):
        from apps.attendance.models import Attendance

        user = get_user_model().objects.create_user(
            username="early-logout",
            password="test-pass",
            is_staff_member=True,
        )
        with patch(
            "apps.accounts.signals.timezone.localtime",
            return_value=datetime(2026, 12, 3, 9, 1),
        ):
            self.client.force_login(user)

        response = self.client.post(
            "/logout/", HTTP_HOST="staff.localhost:8000"
        )

        attendance = Attendance.objects.get(
            employee=user, date=datetime(2026, 12, 3).date()
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(attendance.status, "half_day")
        self.assertTrue(attendance.is_late)
        self.assertEqual(attendance.check_out.strftime("%H:%M"), "16:59")

    def test_previously_checked_in_session_without_photo_is_redirected(self):
        user = get_user_model().objects.create_superuser(
            username="no-photo-session",
            email="no-photo-session@example.com",
            password="test-pass",
        )
        self.client.force_login(user)

        initial = self.client.get(
            "/dashboard/", HTTP_HOST="staff.localhost:8000"
        )
        self.assertRedirects(initial, "/check-in/", fetch_redirect_response=False)

        from apps.accounts.models import StaffSession

        staff_session = StaffSession.objects.get(
            user=user,
            session_key=self.client.session.session_key,
        )
        staff_session.checked_in = True
        staff_session.save(update_fields=["checked_in"])

        response = self.client.get(
            "/dashboard/", HTTP_HOST="staff.localhost:8000"
        )

        self.assertRedirects(response, "/check-in/", fetch_redirect_response=False)

    def test_staff_login_redirects_to_the_staff_dashboard(self):
        get_user_model().objects.create_superuser(
            username="portal-login", email="portal-login@example.com", password="test-pass"
        )

        response = self.client.post(
            "/login/",
            {"username": "portal-login", "password": "test-pass", "next": "/check-in/"},
            HTTP_HOST="staff.localhost:8000",
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/check-in/")

    def test_staff_login_persists_session_for_eight_hours_when_selected(self):
        get_user_model().objects.create_superuser(
            username="persistent-portal-login",
            email="persistent-portal-login@example.com",
            password="test-pass",
        )

        response = self.client.post(
            "/login/",
            {
                "username": "persistent-portal-login",
                "password": "test-pass",
                "keep_signed_in": "on",
            },
            HTTP_HOST="staff.localhost:8000",
        )

        session_cookie = response.cookies["sessionid"]
        self.assertTrue(session_cookie["expires"])
        self.assertGreater(int(session_cookie["max-age"]), 0)

    def test_staff_login_uses_browser_session_when_persistence_is_unchecked(self):
        get_user_model().objects.create_superuser(
            username="browser-session-login",
            email="browser-session-login@example.com",
            password="test-pass",
        )

        response = self.client.post(
            "/login/",
            {
                "username": "browser-session-login",
                "password": "test-pass",
            },
            HTTP_HOST="staff.localhost:8000",
        )

        session_cookie = response.cookies["sessionid"]
        self.assertFalse(session_cookie["expires"])
        self.assertFalse(session_cookie["max-age"])

    @override_settings(CYB_STAFF_PORTAL_URL="https://staff.cybaltec.com")
    def test_public_staff_login_link_redirects_to_the_portal_domain(self):
        response = self.client.get("/staff-login/", HTTP_HOST="localhost:8000")

        self.assertRedirects(
            response,
            "https://staff.cybaltec.com/login/",
            fetch_redirect_response=False,
        )

    @override_settings(ALLOWED_HOSTS=[".localhost", "localhost"])
    def test_similarly_named_non_staff_host_uses_public_routes(self):
        response = self.client.get("/login/", HTTP_HOST="staffing.localhost:8000")

        self.assertEqual(response.status_code, 404)
