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
        "slug": "vulcan-one",
        "name": "Vulcan One",
        "set": "Vulcan Series",
        "category": "Drones",
        "tagline": "Agile reconnaissance drone",
        "description": "A lightweight, fast-deploying reconnaissance platform built for rapid aerial surveys, mapping and situational awareness in demanding environments.",
        "specs": [("Max altitude", "3,700 ft"), ("Role", "Reconnaissance"), ("Flight time", "Up to 45 min")],
        "features": ["Quick-deploy airframe", "Stabilised imaging payload", "Rugged field-ready build"],
    },
    {
        "slug": "vulcan-three",
        "name": "Vulcan Three",
        "set": "Vulcan Series",
        "category": "Drones",
        "tagline": "Precision mapping and survey",
        "description": "A survey-grade drone engineered for high-accuracy mapping, terrain modelling and infrastructure inspection with repeatable, automated flight paths.",
        "specs": [("Max altitude", "3,700 ft"), ("Role", "Mapping & survey"), ("Positioning", "Centimetre-level")],
        "features": ["Automated waypoint missions", "High-resolution mapping payload", "All-weather resilience"],
    },
    {
        "slug": "vulcan-z",
        "name": "Vulcan Z",
        "set": "Vulcan Series",
        "category": "Drones",
        "tagline": "The most powerful in the Vulcan line",
        "description": "The flagship of the Vulcan Series and the most powerful platform we build — extended endurance, heavy payloads and long-range telemetry for the toughest missions.",
        "specs": [("Max altitude", "3,700 ft"), ("Role", "Heavy / endurance"), ("Class", "Most powerful")],
        "features": ["Extended endurance", "Long-range telemetry", "Modular payload bays", "Precision landing"],
    },
    {
        "slug": "vulcan-seven",
        "name": "Vulcan Seven",
        "set": "Vulcan Series",
        "category": "Drones",
        "tagline": "Heavy-lift multirotor",
        "description": "A powerful heavy-lift platform for carrying substantial payloads — delivery, spraying and specialist sensor packages — without sacrificing stability.",
        "specs": [("Max altitude", "3,700 ft"), ("Role", "Heavy-lift"), ("Payload", "High capacity")],
        "features": ["Redundant propulsion", "Adaptive flight control", "Tool-free payload swaps"],
    },
    {
        "slug": "eagle-one",
        "name": "Eagle One",
        "set": "Eagle Series",
        "category": "Drones",
        "tagline": "High-altitude reconnaissance",
        "description": "A high-altitude reconnaissance drone built to observe and map from above the weather, delivering clear situational awareness over wide areas.",
        "specs": [("Max altitude", "5,300 ft"), ("Role", "Reconnaissance"), ("Coverage", "Wide-area")],
        "features": ["High-altitude optics", "Real-time downlink", "Long endurance"],
    },
    {
        "slug": "eagle-eye",
        "name": "Eagle Eye",
        "set": "Eagle Series",
        "category": "Drones",
        "tagline": "Surveillance (combat) drone",
        "description": "A stabilised surveillance and combat drone delivering persistent, high-altitude aerial coverage for defence and security operations.",
        "specs": [("Max altitude", "52,000 ft"), ("Role", "Surveillance (combat)"), ("Coverage", "Persistent")],
        "features": ["Optical and thermal options", "Real-time video downlink", "Geofenced autonomy"],
    },
    {
        "slug": "black-hawk",
        "name": "Black Hawk",
        "set": "Black Hawk",
        "category": "Drones",
        "tagline": "Rugged all-terrain workhorse",
        "description": "Our most robust airframe, engineered to operate in harsh conditions — strong winds, dust and temperature extremes — for critical missions.",
        "specs": [("Max altitude", "5,100 ft per load"), ("Payload", "50 kg"), ("Payload", "18–82 missiles")],
        "features": ["All-terrain durability", "Advanced stabilisation", "Mission-critical reliability", "Field-serviceable design"],
    },
    {
        "slug": "1d38",
        "name": "1D38",
        "set": "Robotics",
        "category": "Robotics",
        "image": "images/products/robotics-production-1.jpeg",
        "gallery": [
            "images/products/robotics-production-1.jpeg",
            "images/products/robotics-production-2.jpeg",
        ],
        "tagline": "Adaptive robot platform",
        "description": "A versatile robot that combines precision engineering and intelligent software to automate repetitive, complex tasks on the factory floor and beyond.",
        "specs": [("Class", "Robot"), ("Role", "Automation"), ("Integration", "Open API")],
        "features": ["Adaptive end-effectors", "Intelligent task planning", "Collaborative safety", "Open integration API"],
    },
    {
        "slug": "adinkra-calabash-stamps",
        "name": "Adinkra Calabash Stamps",
        "set": "Export Ghana",
        "category": "Authentic Ghanaian Products",
        "tagline": "Traditional Adinkra symbols carved on calabash",
        "description": "Hand-carved calabash stamps featuring authentic Adinkra symbols from Ghanaian artisans. Perfect for textile printing and traditional crafts.",
        "specs": [("Price", "GHS 85.00"), ("Category", "Arts & Crafts"), ("Origin", "Upper East Region, Ghana")],
        "features": ["Hand-carved calabash", "Traditional Adinkra symbols", "Artisan-made in Ghana"],
    },
    {
        "slug": "handwoven-kente-bags",
        "name": "Handwoven Kente Bags",
        "set": "Export Ghana",
        "category": "Authentic Ghanaian Products",
        "tagline": "Woven Kente bags in bold Ghanaian patterns",
        "description": "Handwoven bags crafted from authentic Kente cloth, showcasing vibrant patterns from Ghana's master weavers.",
        "specs": [("Price", "GHS 220.00"), ("Category", "Jewelry & Accessories"), ("Origin", "Ashanti Region, Ghana")],
        "features": ["Handwoven Kente cloth", "Bold traditional patterns", "Durable craftsmanship"],
    },
    {
        "slug": "white-kaolin-bentonite-clay",
        "name": "White Kaolin & Bentonite Clay",
        "set": "Export Ghana",
        "category": "Authentic Ghanaian Products",
        "tagline": "Natural Hyire or Ayilo clay for skincare",
        "description": "Pure white kaolin and bentonite clay (Hyire or Ayilo) sourced from Ghana, ideal for natural beauty and personal care routines.",
        "specs": [("Price", "GHS 40.00"), ("Category", "Beauty & Personal Care"), ("Origin", "Ghana")],
        "features": ["100% natural clay", "Traditional Ghanaian skincare", "Suitable for face and body"],
    },
    {
        "slug": "ahenema-royal-sandals",
        "name": "Ahenema Traditional Royal Sandals",
        "set": "Export Ghana",
        "category": "Authentic Ghanaian Products",
        "tagline": "Handcrafted leather sandals fit for royalty",
        "description": "Elegant Ahenema traditional royal sandals, handcrafted from premium leather by skilled Ghanaian artisans.",
        "specs": [("Price", "GHS 220.00"), ("Category", "Beauty & Personal Care"), ("Origin", "Ashanti Region, Ghana")],
        "features": ["Premium leather", "Handcrafted by artisans", "Traditional royal design"],
    },
    {
        "slug": "ewe-kente",
        "name": "Ewe Kente (Agbozume & Volta Region)",
        "set": "Export Ghana",
        "category": "Authentic Ghanaian Products",
        "tagline": "Vibrant Ewe Kente cloth from the Volta Region",
        "description": "Authentic Ewe Kente fabric woven in Agbozume and the Volta Region, featuring bold colors and intricate patterns.",
        "specs": [("Price", "GHS 750.00"), ("Category", "Textiles & Fabrics"), ("Origin", "Volta Region, Ghana")],
        "features": ["Handwoven Kente cloth", "Ewe traditional patterns", "Volta Region craftsmanship"],
    },
    {
        "slug": "fresh-palm-wine",
        "name": "Fresh Palm Wine (Nsafufuo)",
        "set": "Export Ghana",
        "category": "Authentic Ghanaian Products",
        "tagline": "Freshly tapped palm wine from Ghana",
        "description": "Fresh palm wine (Nsafufuo) tapped from palm trees, a traditional Ghanaian beverage enjoyed across the country.",
        "specs": [("Price", "GHS 40.00"), ("Category", "Food & Beverages"), ("Origin", "Ghana")],
        "features": ["Freshly tapped", "Traditional Ghanaian beverage", "Natural and authentic"],
    },
    {
        "slug": "on-demand-home-repairs",
        "name": "On-Demand Home Repairs",
        "set": "Apprhyno Services",
        "category": "Home Maintenance",
        "tagline": "General handyman fixes from GH₵200",
        "description": "On-demand home repair services including furniture assembly, door & lock repairs, and fixture installation.",
        "specs": [("Price", "From GH₵200"), ("Category", "Home Maintenance"), ("Provider", "Apprhyno")],
        "features": ["General handyman fixes", "Furniture assembly", "Door & lock repairs", "Fixture installation"],
    },
    {
        "slug": "plumbing-electrical",
        "name": "Plumbing & Electrical",
        "set": "Apprhyno Services",
        "category": "Home Maintenance",
        "tagline": "Leak detection, wiring & emergency call-outs from GH₵300",
        "description": "Professional plumbing and electrical services including leak detection, wiring, rewiring, and emergency call-outs.",
        "specs": [("Price", "From GH₵300"), ("Category", "Home Maintenance"), ("Provider", "Apprhyno")],
        "features": ["Leak detection & repair", "Wiring & rewiring", "Socket & switch installs", "Emergency call-outs"],
    },
    {
        "slug": "cleaning-carpentry",
        "name": "Cleaning & Carpentry",
        "set": "Apprhyno Services",
        "category": "Home Maintenance",
        "tagline": "Deep cleaning & custom woodwork from GH₵100",
        "description": "Cleaning and carpentry services including deep cleaning, move-in/move-out cleans, furniture repairs, and custom woodwork.",
        "specs": [("Price", "From GH₵100"), ("Category", "Home Maintenance"), ("Provider", "Apprhyno")],
        "features": ["Deep & routine cleaning", "Move-in/move-out cleans", "Furniture repairs", "Custom woodwork"],
    },
    {
        "slug": "automotive-transportation",
        "name": "Automotive & Transportation",
        "set": "Apprhyno Services",
        "category": "Automotive",
        "tagline": "Car rental, wash & delivery from GH₵600",
        "description": "Automotive and transportation services including car rental, car wash & detailing, moving & relocation, and goods delivery.",
        "specs": [("Price", "From GH₵600"), ("Category", "Automotive"), ("Provider", "Apprhyno")],
        "features": ["Car rental", "Car wash & detailing", "Moving & relocation", "Goods delivery"],
    },
    {
        "slug": "technology-digital",
        "name": "Technology & Digital",
        "set": "Apprhyno Services",
        "category": "Technology",
        "tagline": "Software, web design & cybersecurity — request a quote",
        "description": "Technology and digital services including software development, website design, data analysis, and cybersecurity.",
        "specs": [("Price", "Request a Quote"), ("Category", "Technology"), ("Provider", "Apprhyno")],
        "features": ["Software development", "Website design", "Data analysis", "Cybersecurity"],
    },
    {
        "slug": "travel-immigration",
        "name": "Travel & Immigration",
        "set": "Apprhyno Services",
        "category": "Travel",
        "tagline": "Flights, visas & guided tours — request a quote",
        "description": "Travel and immigration services including flight booking, private jet charter, visa assistance, and guided tours.",
        "specs": [("Price", "Request a Quote"), ("Category", "Travel"), ("Provider", "Apprhyno")],
        "features": ["Flight booking", "Private jet charter", "Visa assistance", "Guided tours"],
    },
    {
        "slug": "medical-emergency",
        "name": "Medical & Emergency",
        "set": "Apprhyno Services",
        "category": "Medical",
        "tagline": "Medical services & ambulance — request a quote",
        "description": "Medical and emergency services including medical care, ambulance services, emergency transport, and care coordination.",
        "specs": [("Price", "Request a Quote"), ("Category", "Medical"), ("Provider", "Apprhyno")],
        "features": ["Medical services", "Ambulance services", "Emergency transport", "Care coordination"],
    },
    {
        "slug": "events-entertainment",
        "name": "Events & Entertainment",
        "set": "Apprhyno Services",
        "category": "Events",
        "tagline": "DJ, sound & event venues — request a quote",
        "description": "Events and entertainment services including DJ services, sound & lighting rental, event venues, and party equipment.",
        "specs": [("Price", "Request a Quote"), ("Category", "Events"), ("Provider", "Apprhyno")],
        "features": ["DJ services", "Sound & lighting rental", "Event venues", "Party equipment"],
    },
    {
        "slug": "business-financial",
        "name": "Business & Financial",
        "set": "Apprhyno Services",
        "category": "Business",
        "tagline": "Forex, advisory & business solutions — request a quote",
        "description": "Business and financial services including forex exchange, business solutions, advisory support, and custom requests.",
        "specs": [("Price", "Request a Quote"), ("Category", "Business"), ("Provider", "Apprhyno")],
        "features": ["Forex exchange", "Business solutions", "Advisory support", "Custom requests"],
    },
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
        "slug": "express-ghana",
        "name": "Express Ghana",
        "set": "Express Ghana",
        "category": "E-Commerce",
        "tagline": "Ghana's premier delivery and logistics platform",
        "description": "Express Ghana connects businesses and customers with fast, reliable delivery services across Ghana. Track shipments, manage orders, and scale your logistics.",
        "specs": [("Platform", "Web & Mobile"), ("Coverage", "Nationwide Ghana"), ("Type", "Logistics & Delivery")],
        "features": ["Real-time tracking", "Instant booking", "Business dashboard", "Nationwide network"],
        "external_url": "https://express-ghana-client-4spd.onrender.com/",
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
        "slug": "apprhyno-com",
        "name": "Apprhyno.com",
        "set": "Apprhyno Services",
        "category": "Technology",
        "tagline": "Apprhyno digital services portal",
        "description": "Apprhyno.com — home services booking and management platform.",
        "specs": [("Platform", "Web"), ("Type", "Service Portal"), ("Coverage", "Ghana")],
        "features": ["Home repairs", "Booking dashboard", "Service tracking", "Payments"],
        "external_url": "https://apprhyno.com/",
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
]

# The hub groups products into sets; each set is shown as one card with a
# "Read more" popup. Order here controls the order on the page.
PRODUCT_SETS = ["Vulcan Series", "Eagle Series", "Black Hawk", "Robotics", "Gaming", "Digital Platforms", "Export Ghana", "Apprhyno Services", "Express Ghana"]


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
                "Thanks! Your enquiry has been sent and an engineer will reach out soon.",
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
    from django.templatetags.static import static

    # Map user's requested team to actual employee records
    employee_ids = [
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
        "CBACC0000111212": "images/team/eric-lawrence.jpeg",
        "CBHR0000101": "images/team/mawuyon-dericsson.jpeg",
        "CBENG0000111": "images/team/owen-wills.png",
        "CBHR0000131": "images/team/mason-david.jpeg",
        "CBHR0000119": "images/team/oliver-rockson.png",
        "CBHR00001901": "images/team/eddie-jones.jpeg",
        "CBDS00041212": "images/team/frences-agyapong.jpeg",
        "CBDB00004099": "images/team/edmond-thomas.jpeg",
    }

    employees = EmployeeProfile.objects.filter(
        employee_id__in=employee_ids, is_active=True
    ).select_related("user", "department")

    team_members = []
    for emp in employees:
        photo_rel = TEAM_PHOTOS.get(emp.employee_id)
        photo_url = static(photo_rel) if photo_rel else None
        team_members.append({
            "name": emp.user.get_full_name(),
            "role": emp.job_title or "Staff Member",
            "location": emp.department.name if emp.department else "Ghana",
            "initials": "".join([n[0] for n in emp.user.get_full_name().split()[:2]]).upper(),
            "photo_url": photo_url,
        })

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
    from .models import Trophy

    trophies = Trophy.objects.filter(is_published=True)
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