from django.urls import path
from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("about-us/", views.about, name="about"),
    path("services/", views.services, name="services"),
    path("our-profile/", views.profile, name="profile"),
    path("contact/", views.contact, name="contact"),
    path("careers/", views.careers, name="careers"),
    path("founder-and-executive-corner/", views.founder, name="founder"),
    path("staff-login/", views.staff, name="staff"),
    path("book/", views.book, name="book"),
    path("dashboard/", views.dashboard, name="dashboard"),
]