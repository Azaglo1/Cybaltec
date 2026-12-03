from django.urls import path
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
    path("book/", views.book, name="book"),
    path("staff-login/", views.staff_login_redirect, name="staff_login"),
    path("news/", views.blog_list, name="blog_list"),
    path("news/<slug:slug>/", views.blog_detail, name="blog_detail"),
    path("inquiry/", views.inquiry, name="inquiry"),
    path("faq/", views.faq, name="faq"),
    path("search/", views.search, name="search"),
]
