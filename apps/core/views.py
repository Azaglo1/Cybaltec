from django.shortcuts import redirect, render
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_GET
from datetime import timedelta


def home(request):
    return render(request, "core/home.html")


def about(request):
    return render(request, "core/about.html")


def services(request):
    return render(request, "core/services.html")


PRODUCTS = [
    {
        "slug": "arena-breakout",
        "name": "Arena Breakout",
        "set": "Gaming",
        "category": "Video Games",
        "tagline": "Tactical extraction shooter — joint collaboration",
        "description": "A joint collaboration with the creators of Arena Breakout, delivering an intense tactical extraction shooter experience with realistic combat and strategic gameplay.",
        "specs": [("Genre", "Tactical FPS"), ("Platform", "Mobile & PC"), ("Type", "Joint Collaboration")],
        "features": ["Realistic tactical combat", "Extraction-based gameplay", "Multiplayer modes", "Cross-platform support"],
    },
    {
        "slug": "the-lost-hope",
        "name": "The Lost Hope",
        "set": "Gaming",
        "category": "Video Games",
        "tagline": "Survival adventure — joint collaboration",
        "description": "A joint collaboration with the creators of The Lost Hope, an immersive survival adventure game set in a post-apocalyptic world where every decision matters.",
        "specs": [("Genre", "Survival Adventure"), ("Platform", "PC & Console"), ("Type", "Joint Collaboration")],
        "features": ["Open-world exploration", "Survival mechanics", "Story-driven campaign", "Dynamic weather system"],
    },
    {
        "slug": "the-last-survival",
        "name": "The Last Survival",
        "set": "Gaming",
        "category": "Video Games",
        "tagline": "Battle royale survival — joint collaboration",
        "description": "A joint collaboration with the creators of The Last Survival, a battle royale game where players fight to be the last one standing in a shrinking arena.",
        "specs": [("Genre", "Battle Royale"), ("Platform", "Mobile & PC"), ("Type", "Joint Collaboration")],
        "features": ["Battle royale gameplay", "Shrinking arena mechanic", "Squad & solo modes", "Ranked competitive play"],
    },
    {
        "slug": "cybaltec-original-games",
        "name": "Cybaltec Original Games",
        "set": "Gaming",
        "category": "Video Games",
        "tagline": "Original game creation by Cybaltec",
        "description": "Original games created in-house by Cybaltec's game development team, combining innovative gameplay with cutting-edge technology.",
        "specs": [("Genre", "Various"), ("Platform", "Multi-platform"), ("Type", "Original Creation")],
        "features": ["In-house development", "Innovative gameplay", "Cross-platform titles", "Custom engine technology"],
    },
    {
        "slug": "love-island",
        "name": "Love Island",
        "set": "Gaming",
        "category": "Entertainment",
        "tagline": "Reality dating show — streaming project",
        "description": "Love Island project page with streaming access, cast info, and episode guides.",
        "specs": [("Genre", "Reality Dating"), ("Platform", "Web & Mobile"), ("Type", "Streaming Project")],
        "features": ["Live streaming", "Cast profiles", "Episode archive", "Viewer voting"],
        "external_url": "https://loveisland.example.com/",
    },
    {
        "slug": "beemie-com",
        "name": "Beemie.com",
        "set": "Digital Platforms",
        "category": "E-Commerce",
        "tagline": "Ghanaian crafts export marketplace",
        "description": "Beemie.com — export platform for Ghanaian crafts and artisan goods.",
        "specs": [("Platform", "Web"), ("Type", "Export Marketplace"), ("Focus", "Ghanaian Crafts")],
        "features": ["Craft listings", "International shipping", "Artisan onboarding", "Secure checkout"],
        "external_url": "https://beemie.com/",
    },
    {
        "slug": "express-ghana",
        "name": "Express Ghana",
        "set": "Digital Platforms",
        "category": "Logistics & Delivery",
        "tagline": "Ghana's premier delivery and logistics platform",
        "description": "Express Ghana connects businesses and customers with fast, reliable delivery services across Ghana. Track shipments, manage orders, and scale your logistics.",
        "specs": [("Platform", "Web & Mobile"), ("Coverage", "Nationwide Ghana"), ("Type", "Logistics Platform")],
        "features": ["Real-time tracking", "Instant booking", "Business dashboard", "Nationwide network"],
        "external_url": "https://express-ghana-client-4spd.onrender.com/",
    },
    {
        "slug": "export-ghana",
        "name": "Export Ghana",
        "set": "Digital Platforms",
        "category": "E-Commerce",
        "tagline": "Ghanaian crafts export marketplace",
        "description": "Export Ghana — marketplace for Ghanaian crafts and artisan goods to international buyers.",
        "specs": [("Platform", "Web"), ("Type", "Export Marketplace"), ("Focus", "Ghanaian Crafts")],
        "features": ["Craft listings", "International shipping", "Artisan onboarding", "Secure checkout"],
        "external_url": "https://export-ghana-151f.onrender.com/",
    },
]

# The hub groups products into sets; each set is shown as one card with a
# "Read more" popup. Order here controls the order on the page.
PRODUCT_SETS = ["Gaming", "Digital Platforms"]


def _product_sets():
    sets = []
    for name in PRODUCT_SETS:
        items = [p for p in PRODUCTS if p["set"] == name]
        if items:
            sets.append((name, items))
    return sets


def products(request):
    ctx = {"product_sets": _product_sets()}
    return render(request, "core/products.html", ctx)


def product_detail(request, slug):
    from django.http import Http404

    product = next((p for p in PRODUCTS if p["slug"] == slug), None)
    if product is None:
        raise Http404("Product not found")
    related = [
        p for p in PRODUCTS
        if p["set"] == product["set"] and p["slug"] != slug
    ]
    ctx = {"product": product, "related": related}
    return render(request, "core/product_detail.html", ctx)


def profile(request):
    return render(request, "core/profile.html")


def contact(request):
    from django.conf import settings
    return render(request, "core/contact.html", {"momo_number": settings.MOMO_NUMBER})


def customer_signup(request):
    from apps.accounts.portfolio_forms import CustomerForm
    from django.contrib import messages
    if request.method == "POST":
        form = CustomerForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Thanks for signing up! We’ll be in touch shortly.")
            return redirect("core:signup")
    else:
        form = CustomerForm()
    return render(request, "core/signup.html", {"form": form})


def inquiry(request):
    from .forms import InquiryForm
    from django.contrib import messages
    from django.core.mail import send_mail
    from django.conf import settings

    if request.method == "POST":
        form = InquiryForm(request.POST)
        if form.is_valid():
            inquiry = form.save()
            messages.success(
                request,
                "Thanks! Your enquiry has been sent and a developer will reach out soon.",
            )

            # Send email notification to Cybaltec
            try:
                send_mail(
                    subject=f"New Product Inquiry: {inquiry.product_slug}",
                    message=(
                        f"New product inquiry received.\n\n"
                        f"Name: {inquiry.name}\n"
                        f"Email: {inquiry.email}\n"
                        f"Company: {inquiry.company or 'N/A'}\n"
                        f"Phone: {inquiry.phone or 'N/A'}\n"
                        f"Product: {inquiry.product_slug}\n\n"
                        f"Message:\n{inquiry.message}"
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=["admin.cybaltec@gmail.com"],
                    fail_silently=False,
                )
            except Exception:
                pass  # Don't fail the request if email fails

            return redirect("core:inquiry")
    else:
        form = InquiryForm()
        product = request.GET.get("product", "")
        if product:
            form.fields["product_slug"].initial = product

    return render(request, "core/inquiry.html", {"form": form})


def review_create(request):
    """Public testimonial/review submission."""
    from .forms import TestimonialForm
    from django.contrib import messages

    if request.method == "POST":
        form = TestimonialForm(request.POST)
        if form.is_valid():
            # Save with is_published=False for moderation
            testimonial = form.save(commit=False)
            testimonial.is_published = False
            testimonial.save()
            messages.success(
                request,
                "Thank you for your review! It will be published after moderation.",
            )
            return redirect("core:review_create")
    else:
        form = TestimonialForm()

    # Also show existing published testimonials for social proof
    testimonials = Testimonial.objects.filter(is_published=True)[:6]

    return render(
        request,
        "core/review_form.html",
        {"form": form, "testimonials": testimonials},
    )


def faq(request):
    from .models import FAQ

    faqs = FAQ.objects.filter(is_published=True)
    return render(request, "core/faq.html", {"faqs": faqs})


def search(request):
    from django.db.models import Q
    from django.shortcuts import redirect

    from .models import BlogPost, Testimonial
    from apps.tasks.models import Task
    from apps.announcements.models import Announcement
    from apps.leave.models import LeaveRequest

    query = request.GET.get("q", "").strip()

    # Direct keyword → page redirects so common searches go straight there
    QUERY_REDIRECTS = {
        "services": "core:services",
        "service": "core:services",
        "about": "core:about",
        "about us": "core:about",
        "team": "core:team",
        "contact": "core:contact",
        "careers": "core:careers",
        "products": "core:products",
        "product": "core:products",
        "products and solutions": "core:products",
        "product and solutions": "core:products",
        "profile": "core:profile",
        "our profile": "core:profile",
        "trophy": "core:trophy_room",
        "trophy room": "core:trophy_room",
        "news": "core:blog_list",
        "blog": "core:blog_list",
        "faq": "core:faq",
        "chat": "communication:chat_page",
        "live chat": "communication:chat_page",
    }

    key = query.lower()
    if key in QUERY_REDIRECTS:
        return redirect(QUERY_REDIRECTS[key])

    results = []

    if query:
        results = [
            *BlogPost.objects.filter(Q(title__icontains=query) | Q(content__icontains=query), is_published=True),
            *Announcement.objects.filter(Q(title__icontains=query) | Q(body__icontains=query), is_published=True),
        ]

    return render(
        request,
        "core/search.html",
        {"query": query, "results": results},
    )


def careers(request):
    from .forms import CareerApplicationForm
    from django.core.mail import send_mail
    from django.conf import settings
    from django.contrib import messages
    form = CareerApplicationForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        app = form.save()
        send_mail(
            subject=f"New Career Application: {app.name}",
            message=f"Name: {app.name}\nPrevious occupation: {app.previous_occupation}\nAbout: {app.about}\nWhy applying: {app.why_applying}\nInterview: {app.interview_datetime}",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=["admin.cybaltec@gmail.com"],
            fail_silently=True,
        )
        messages.success(request, f"Application received. Interview scheduled for {app.interview_datetime}.")
        return redirect("core:careers")
    return render(request, "core/careers.html", {"form": form})


def founder(request):
    return render(request, "core/founder.html")


def team(request):
    """Public team page showing key team members from staff portal."""
    from apps.employees.models import EmployeeProfile
    from django.contrib.staticfiles import finders
    from django.templatetags.static import static

    def photo_url(rel_path):
        if rel_path and finders.find(rel_path):
            return static(rel_path)
        return None

    def initials_of(name):
        return "".join(n[0] for n in name.split()[:2]).upper() or "?"

    # Map user's requested team to actual employee records (ordered)
    employee_ids = [
        "CB000000",         # Ryan Howard - CEO/Founder
        "CBACC0000111212",  # Eric Lawrence - Accountant
        "CBHR0000101",      # Mawuyon Dericsson - HR Staff
        "CBENG0000111",     # Owen Wills - Chief IT Engineer
        "CBHR0000131",      # Mason David - HR Staff
        "CBHR0000119",      # Oliver Rockson - Field Manager (UK)
        "CBHR00001901",     # Eddie Jones - Chief Logistics (UK)
        "CBDS00041212",     # Frences Agyapong - Chief Driver & Automobile Supervisor
        "CBDB00004099",     # Edmond Thomas - Database Manager
    ]

    # Static photo URLs (served by WhiteNoise in production)
    TEAM_PHOTOS = {
        "CB000000": "images/team/ryan-howard.png",
        "CBACC0000111212": "images/team/eric-lawrence.jpeg",
        "CBHR0000101": "images/team/mawuyon-dericsson.jpeg",
        "CBENG0000111": "images/team/owen-wills.png",
        "CBHR0000131": "images/team/mason-david.jpeg",
        "CBHR0000119": "images/team/oliver-rockson.png",
        "CBHR00001901": "images/team/eddie-jones.jpeg",
        "CBDS00041212": "images/team/frences-agyapong.jpeg",
        "CBDB00004099": "images/team/edmond-thomas.jpeg",
    }

    employees = {
        emp.employee_id: emp
        for emp in EmployeeProfile.objects.filter(
            employee_id__in=employee_ids, is_active=True
        ).select_related("user", "department")
    }

    def db_member(employee_id):
        emp = employees.get(employee_id)
        if not emp:
            return None
        name = emp.user.get_full_name() or emp.user.username
        return {
            "name": name,
            "role": emp.job_title or "Staff Member",
            "location": emp.department.name if emp.department else "Ghana",
            "initials": initials_of(name),
            "photo_url": photo_url(TEAM_PHOTOS.get(employee_id)),
        }

    team_members = []

    # Ryan Howard (CEO) first
    ryan = db_member("CB000000") or {
        "name": "Ryan Howard",
        "role": "CEO",
        "location": "Ghana",
        "initials": "RH",
        "photo_url": photo_url("images/team/ryan-howard.png"),
    }
    if ryan["name"] == "Ryan Howard":
        ryan["location"] = "Ghana"
        ryan["role"] = "CEO/Founder & Principal Software Engineer"
    team_members.append(ryan)

    # Team not in the staff portal yet - shown with initials until a
    # photo is dropped at static/images/team/<slug>.jpeg (auto-detected).
    # Only Ben Usman, George Fredrick and Kane Danny are in the UK;
    # the rest of this list is in Ghana.
    manual_team = [
        ("Oforiwaa", "Coder / Software Developer", "Ghana", "images/team/oforiwaa.jpeg"),
        ("Irine Jones", "Coder / Software Developer", "Ghana", "images/team/irene-jones.jpeg"),
        ("Daniela Owusu", "Receptionist", "Ghana", "images/team/daniela-owusu.jpeg"),
        ("Franka Sapong", "Staff Member", "Ghana", None),
        ("Davers", "Staff Member", "Ghana", None),
        ("Jonas Lamtey", "Staff Member", "Ghana", None),
        ("Nii Shamil", "Staff Member", "Ghana", None),
        ("Akofa Derickson", "Staff Member", "Ghana", None),
        ("Ben Usman", "Staff Member", "UK", None),
        ("George Fredrick", "Staff Member", "UK", None),
        ("Kane Danny", "Staff Member", "UK", None),
    ]
    for name, role, location, photo in manual_team:
        team_members.append({
            "name": name,
            "role": role,
            "location": location,
            "initials": initials_of(name),
            "photo_url": photo_url(photo),
        })

    for employee_id in employee_ids[1:]:
        member = db_member(employee_id)
        if member:
            team_members.append(member)

    # Add Erica (Chief Coder) - not in staff portal yet
    team_members.append({
        "name": "Erica",
        "role": "Chief Coder",
        "location": "Ghana",
        "initials": "EC",
        "photo_url": None,
    })

    return render(request, "core/team.html", {"team_members": team_members})


def trophy_room(request):
    """Public trophy room page showing awards/achievements."""
    from django.templatetags.static import static

    from .models import Trophy

    trophies = list(Trophy.objects.filter(is_published=True))
    for trophy in trophies:
        display_url = None
        if trophy.image:
            try:
                if trophy.image.storage.exists(trophy.image.name):
                    display_url = trophy.image.url
            except Exception:
                display_url = None
        if not display_url and trophy.image and "certificate" in trophy.image.name.lower():
            # Certificate ships in static/ but the DB points at media/trophies/
            # (which may not exist on the server), so fall back to static.
            display_url = static("images/trophies/certificate.jpeg")
        trophy.display_url = display_url
    return render(request, "core/trophy_room.html", {"trophies": trophies})


def staff(request):
    return render(request, "core/staff.html")


@require_GET
def staff_service_worker(request):
    response = HttpResponse(
        'self.addEventListener("fetch", function (event) {'
        'if (event.request.method === "GET") {'
        "event.respondWith(fetch(event.request));"
        "}"
        "});",
        content_type="application/javascript",
    )
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response


def staff_login_redirect(request):
    return redirect(f"{settings.CYB_STAFF_PORTAL_URL}/login/")


@login_required
def checkin(request):
    return render(request, "core/checkin.html")


def book(request):
    from apps.tasks.models import Task
    from apps.tasks.notifications import notify_task_approvers
    from apps.departments.models import Department
    from django.contrib.auth import get_user_model
    from django.contrib import messages
    from django.shortcuts import redirect
    from django.core.mail import send_mail
    from django.conf import settings

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        service = request.POST.get("service", "").strip()
        details = request.POST.get("details", "").strip()
        if name and email and service:
            dept = Department.objects.filter(code="SOFT").first() or Department.objects.first()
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
            if not notify_task_approvers(task):
                messages.error(
                    request,
                    "Your request was recorded, but no active HR or CEO approver is available.",
                )

            # Send email notification to Cybaltec
            try:
                send_mail(
                    subject=f"New Service Request: {service}",
                    message=(
                        f"New service booking request received.\n\n"
                        f"Name: {name}\n"
                        f"Email: {email}\n"
                        f"Service: {service}\n\n"
                        f"Details:\n{details}"
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=["admin.cybaltec@gmail.com"],
                    fail_silently=False,
                )
            except Exception:
                pass  # Don't fail the request if email fails

            messages.success(request, "Thanks! Your request has been logged and the team will reach out.")
            return redirect("core:book")
    return render(request, "core/book.html")


@login_required
def dashboard(request):
    from apps.accounts.activity import get_open_session
    from apps.tasks.models import Task
    from apps.attendance.models import Attendance
    from apps.leave.models import LeaveRequest
    from apps.notifications.models import Notification
    from apps.employees.models import EmployeeProfile
    from apps.departments.models import Department

    user = request.user
    if user.is_staff_member or user.is_superuser:
        staff_session = get_open_session(request, create=True)
        if (
            staff_session is None
            or not staff_session.checked_in
            or not staff_session.checkin_photo
        ):
            return redirect("checkin")

    employee = getattr(user, "employee", None)
    my_tasks = Task.objects.filter(assigned_to=user, approved=True)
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
        if k != "remote"
    ]
    att_total = att.count()
    remote_days = att.filter(
        Q(work_location="remote") | Q(status="remote")
    ).count()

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
        "remote_days": remote_days,
        "leave_rows": leave_rows,
        "emp_count": EmployeeProfile.objects.count(),
        "dept_count": Department.objects.count(),
    }
    return render(request, "management/dashboard.html", ctx)


# ---------------------------------------------------------------------------
# Blog / news
# ---------------------------------------------------------------------------
from .models import BlogPost, Testimonial


def blog_list(request):
    posts = BlogPost.objects.filter(is_published=True)
    testimonials = Testimonial.objects.filter(is_published=True)
    return render(
        request,
        "core/blog_list.html",
        {"posts": posts, "testimonials": testimonials},
    )


def blog_detail(request, slug):
    post = BlogPost.objects.filter(is_published=True, slug=slug).first()
    if post is None:
        from django.http import Http404

        raise Http404("Blog post not found")
    return render(request, "core/blog_detail.html", {"post": post})