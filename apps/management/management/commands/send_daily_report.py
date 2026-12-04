from django.core.management.base import BaseCommand
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.db.models import Count, Q
from datetime import date, timedelta

from apps.tasks.models import Task
from apps.attendance.models import Attendance
from apps.leave.models import LeaveRequest
from apps.meetings.models import Meeting
from apps.announcements.models import Announcement
from apps.reports.models import Report
from apps.employees.models import EmployeeProfile


class Command(BaseCommand):
    help = "Generate and send daily report email to administrators"

    def add_arguments(self, parser):
        parser.add_argument(
            "--recipients",
            nargs="+",
            default=["moneyrhyno@gmail.com", "admin.cybotron@gmail.com"],
            help="Email addresses to send report to",
        )
        parser.add_argument(
            "--date",
            type=str,
            help="Date for report (YYYY-MM-DD), defaults to yesterday",
        )

    def handle(self, *args, **options):
        recipients = options["recipients"]
        report_date_str = options["date"]

        if report_date_str:
            try:
                report_date = date.fromisoformat(report_date_str)
            except ValueError:
                self.stderr.write("Invalid date format. Use YYYY-MM-DD")
                return
        else:
            report_date = timezone.localdate() - timedelta(days=1)

        start_of_day = timezone.make_aware(timezone.datetime.combine(report_date, timezone.datetime.min.time()))
        end_of_day = start_of_day + timedelta(days=1)

        self.stdout.write(f"Generating daily report for {report_date}")

        stats = self.collect_stats(start_of_day, end_of_day, report_date)
        html_content = self.render_html(stats, report_date)
        text_content = self.render_text(stats, report_date)

        subject = f"Cybaltec Daily Report - {report_date.strftime('%Y-%m-%d')}"

        try:
            send_mail(
                subject=subject,
                message=text_content,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=recipients,
                html_message=html_content,
                fail_silently=False,
            )
            self.stdout.write(self.style.SUCCESS(f"Report sent to {', '.join(recipients)}"))
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"Failed to send email: {e}"))
            raise

    def collect_stats(self, start_of_day, end_of_day, report_date):
        tasks_created = Task.objects.filter(created_at__gte=start_of_day, created_at__lt=end_of_day).count()
        tasks_completed = Task.objects.filter(
            status="done", created_at__gte=start_of_day, created_at__lt=end_of_day
        ).count()
        tasks_pending_approval = Task.objects.filter(approved=False, declined=False).count()

        attendance_today = Attendance.objects.filter(date=report_date).count()
        attendance_late = Attendance.objects.filter(date=report_date, is_late=True).count()
        attendance_wfh = Attendance.objects.filter(date=report_date, work_location="remote").count()

        leave_pending = LeaveRequest.objects.filter(status="pending").count()
        leave_today = LeaveRequest.objects.filter(
            start_date__lte=report_date, end_date__gte=report_date, status="approved"
        ).count()

        meetings_today = Meeting.objects.filter(
            scheduled_at__gte=start_of_day, scheduled_at__lt=end_of_day
        ).count()

        announcements_today = Announcement.objects.filter(
            created_at__gte=start_of_day, created_at__lt=end_of_day, is_published=True
        ).count()

        new_reports = Report.objects.filter(
            created_at__gte=start_of_day, created_at__lt=end_of_day
        ).count()

        total_employees = EmployeeProfile.objects.filter(is_active=True).count()

        return {
            "date": report_date,
            "tasks_created": tasks_created,
            "tasks_completed": tasks_completed,
            "tasks_pending_approval": tasks_pending_approval,
            "attendance_today": attendance_today,
            "attendance_late": attendance_late,
            "attendance_wfh": attendance_wfh,
            "leave_pending": leave_pending,
            "leave_today": leave_today,
            "meetings_today": meetings_today,
            "announcements_today": announcements_today,
            "new_reports": new_reports,
            "total_employees": total_employees,
        }

    def render_text(self, stats, report_date):
        lines = [
            f"Cybaltec Daily Report - {report_date.strftime('%Y-%m-%d')}",
            "=" * 50,
            "",
            "TASKS",
            f"  Created today: {stats['tasks_created']}",
            f"  Completed today: {stats['tasks_completed']}",
            f"  Pending approval: {stats['tasks_pending_approval']}",
            "",
            "ATTENDANCE",
            f"  Check-ins today: {stats['attendance_today']}",
            f"  Late arrivals: {stats['attendance_late']}",
            f"  Working from home: {stats['attendance_wfh']}",
            "",
            "LEAVE",
            f"  Pending requests: {stats['leave_pending']}",
            f"  On leave today: {stats['leave_today']}",
            "",
            "MEETINGS",
            f"  Scheduled today: {stats['meetings_today']}",
            "",
            "ANNOUNCEMENTS",
            f"  Published today: {stats['announcements_today']}",
            "",
            "REPORTS",
            f"  Generated today: {stats['new_reports']}",
            "",
            "STAFF",
            f"  Active employees: {stats['total_employees']}",
            "",
            "---",
            f"Generated at {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}",
        ]
        return "\n".join(lines)

    def render_html(self, stats, report_date):
        def badge(value, color="var(--a2)"):
            return f'<span style="display:inline-block;padding:4px 10px;border-radius:999px;background:{color};color:#fff;font-size:.75rem;font-weight:600">{value}</span>'

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #1f2937; max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%); color: white; padding: 30px; border-radius: 12px 12px 0 0; text-align: center; }}
        .header h1 {{ margin: 0; font-size: 1.75rem; }}
        .header p {{ margin: 8px 0 0; opacity: 0.9; }}
        .card {{ background: white; border: 1px solid #e5e7eb; border-radius: 0 0 12px 12px; padding: 24px; }}
        .section {{ margin-bottom: 24px; }}
        .section:last-child {{ margin-bottom: 0; }}
        .section-title {{ font-size: .75rem; text-transform: uppercase; letter-spacing: .08em; color: #6b7280; margin-bottom: 12px; font-weight: 600; }}
        .stat-row {{ display: flex; justify-content: space-between; align-items: center; padding: 10px 0; border-bottom: 1px solid #f3f4f6; }}
        .stat-row:last-child {{ border-bottom: none; }}
        .stat-label {{ font-size: .9rem; color: #374151; }}
        .stat-value {{ font-size: .9rem; font-weight: 600; color: #111827; }}
        .footer {{ text-align: center; padding-top: 20px; border-top: 1px solid #e5e7eb; font-size: .75rem; color: #9ca3af; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Cybaltec Daily Report</h1>
        <p>{report_date.strftime('%A, %B %d, %Y')}</p>
    </div>
    <div class="card">
        <div class="section">
            <div class="section-title">Tasks</div>
            <div class="stat-row"><span class="stat-label">Created today</span><span class="stat-value">{badge(stats['tasks_created'])}</span></div>
            <div class="stat-row"><span class="stat-label">Completed today</span><span class="stat-value">{badge(stats['tasks_completed'], '#10b981')}</span></div>
            <div class="stat-row"><span class="stat-label">Pending approval</span><span class="stat-value">{badge(stats['tasks_pending_approval'], '#f59e0b')}</span></div>
        </div>

        <div class="section">
            <div class="section-title">Attendance</div>
            <div class="stat-row"><span class="stat-label">Check-ins today</span><span class="stat-value">{badge(stats['attendance_today'])}</span></div>
            <div class="stat-row"><span class="stat-label">Late arrivals</span><span class="stat-value">{badge(stats['attendance_late'], '#ef4444')}</span></div>
            <div class="stat-row"><span class="stat-label">Working from home</span><span class="stat-value">{badge(stats['attendance_wfh'], '#8b5cf6')}</span></div>
        </div>

        <div class="section">
            <div class="section-title">Leave</div>
            <div class="stat-row"><span class="stat-label">Pending requests</span><span class="stat-value">{badge(stats['leave_pending'], '#f59e0b')}</span></div>
            <div class="stat-row"><span class="stat-label">On leave today</span><span class="stat-value">{badge(stats['leave_today'])}</span></div>
        </div>

        <div class="section">
            <div class="section-title">Meetings</div>
            <div class="stat-row"><span class="stat-label">Scheduled today</span><span class="stat-value">{badge(stats['meetings_today'])}</span></div>
        </div>

        <div class="section">
            <div class="section-title">Announcements</div>
            <div class="stat-row"><span class="stat-label">Published today</span><span class="stat-value">{badge(stats['announcements_today'])}</span></div>
        </div>

        <div class="section">
            <div class="section-title">Reports</div>
            <div class="stat-row"><span class="stat-label">Generated today</span><span class="stat-value">{badge(stats['new_reports'])}</span></div>
        </div>

        <div class="section">
            <div class="section-title">Staff</div>
            <div class="stat-row"><span class="stat-label">Active employees</span><span class="stat-value">{badge(stats['total_employees'])}</span></div>
        </div>
    </div>
    <div class="footer">
        Generated at {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}<br>
        Cybaltec Management System
    </div>
</body>
</html>
"""
        return html