from django.urls import path, include
from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("about-us/", views.about, name="about"),
    path("services/", views.services, name="services"),
    path("products-and-solutions/", views.products, name="products"),
    path("products-and-solutions/<slug:slug>/", views.product_detail, name="product_detail"),
    path("our-profile/", views.profile, name="profile"),
    path("contact/", views.contact, name="contact"),
    path("careers/", views.careers, name="careers"),
    path("founder-and-executive-corner/", views.founder, name="founder"),
    path("team/", views.team, name="team"),
    path("trophy-room/", views.trophy_room, name="trophy_room"),
    path("book/", views.book, name="book"),
    path("staff-login/", views.staff_login_redirect, name="staff_login"),
    path("news/", views.blog_list, name="blog_list"),
    path("news/<slug:slug>/", views.blog_detail, name="blog_detail"),
    path("inquiry/", views.inquiry, name="inquiry"),
    path("signup/", views.customer_signup, name="signup"),
    path("review/", views.review_create, name="review_create"),
    path("faq/", views.faq, name="faq"),
    path("search/", views.search, name="search"),
    path("chat/", include(("apps.communication.urls", "communication"), namespace="communication")),
]
