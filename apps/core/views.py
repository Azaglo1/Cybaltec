from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.utils import timezone
from datetime import timedelta


def home(request):
    return render(request, "core/home.html")


def about(request):
    return render(request, "core/about.html")


def services(request):
    return render(request, "core/services.html")


def profile(request):
    return render(request, "core/profile.html")


def contact(request):
    return render(request, "core/contact.html")


def careers(request):
    return render(request, "core/careers.html")


def founder(request):
    return render(request, "core/founder.html")


def staff(request):
    return render(request, "core/staff.html")


def book(request):
    from apps.tasks.models import Task
    from apps.departments.models import Department
    from apps.notifications.models import Notification
    from django.contrib.auth import get_user_model
    from django.contrib import messages
    from django.shortcuts import redirect

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        service = request.POST.get("service", "").strip()
        details = request.POST.get("details", "").strip()
        if name and email and service:
            dept = Department.objects.filter(code="ENG").first()
            manager = None
            if dept and dept.manager:
                manager = dept.manager
            else:
                manager = (
                    get_user_model()
                    .objects.filter(is_superuser=True)
                    .first()
                )
            task = Task.objects.create(
                title=f"Service request: {service}",
                description=f"From: {name} <{email}>\n\n{details}",
                assigned_to=manager,
                department=dept,
                priority="medium",
                created_by=None,
            )
            if manager:
                Notification.objects.create(
                    user=manager,
                    title="New service request",
                    message=f"{service} — from {name}",
                )
            messages.success(request, "Thanks! Your request has been logged and the team will reach out.")
            return redirect("core:book")
    return render(request, "core/book.html")


@login_required
def dashboard(request):
    from apps.tasks.models import Task
    from apps.attendance.models import Attendance
    from apps.leave.models import LeaveRequest
    from apps.notifications.models import Notification
    from apps.employees.models import EmployeeProfile
    from apps.departments.models import Department

    user = request.user
    employee = getattr(user, "employee", None)
    my_tasks = Task.objects.filter(assigned_to=user)
    status_map = dict(Task.STATUS)
    task_rows = [
        {"key": k, "label": status_map[k], "n": my_tasks.filter(status=k).count()}
        for k, _ in Task.STATUS
    ]
    task_max = max([r["n"] for r in task_rows] + [1])

    # Attendance over the last 30 days
    since = timezone.localdate() - timedelta(days=30)
    att = Attendance.objects.filter(employee=user, date__gte=since)
    att_map = dict(Attendance.STATUS)
    att_rows = [
        {"key": k, "label": att_map[k], "n": att.filter(status=k).count()}
        for k, _ in Attendance.STATUS
    ]
    att_total = sum(r["n"] for r in att_rows)
    present_like = att.filter(status__in=["present", "remote", "late"]).count()
    att_rate = round((present_like / att_total) * 100) if att_total else 0

    leave_map = dict(LeaveRequest.STATUS)
    leave_rows = [
        {"key": k, "label": leave_map[k], "n": LeaveRequest.objects.filter(employee=user, status=k).count()}
        for k, _ in LeaveRequest.STATUS
    ]

    ctx = {
        "employee": employee,
        "task_count": my_tasks.count(),
        "pending_leaves": LeaveRequest.objects.filter(status="pending").count(),
        "unread_notifications": Notification.objects.filter(user=user, is_read=False).count(),
        "recent_tasks": my_tasks[:5],
        "notifications": Notification.objects.filter(user=user)[:5],
        "task_rows": task_rows,
        "task_max": task_max,
        "att_rows": att_rows,
        "att_total": att_total,
        "att_rate": att_rate,
        "leave_rows": leave_rows,
        "emp_count": EmployeeProfile.objects.count(),
        "dept_count": Department.objects.count(),
    }
    return render(request, "management/dashboard.html", ctx)