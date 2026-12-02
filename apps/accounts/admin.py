from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Role, User


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "is_privileged")
    search_fields = ("name",)


@admin.register(User)
class CybaltecUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Cybaltec", {"fields": ("role", "phone", "is_staff_member")}),
    )
    list_display = ("username", "email", "role", "is_staff_member", "is_active")