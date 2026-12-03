from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Role, User, StaffSession, StaffActivity


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "is_privileged")
    search_fields = ("name",)


@admin.register(User)
class CybaltecUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        (
            "Cybaltec",
            {
                "fields": (
                    "role",
                    "phone",
                    "is_staff_member",
                    "must_change_password",
                    "temporary_password_issued",
                )
            },
        ),
    )
    list_display = (
        "username",
        "email",
        "role",
        "is_staff_member",
        "must_change_password",
        "is_active",
    )


class StaffActivityInline(admin.TabularInline):
    model = StaffActivity
    extra = 0
    readonly_fields = ("timestamp", "method", "path", "status_code", "note")
    can_delete = False
    ordering = ("timestamp",)


@admin.register(StaffSession)
class StaffSessionAdmin(admin.ModelAdmin):
    list_display = ("user", "started_at", "ended_at", "ip_address", "consent")
    list_filter = ("consent", "started_at")
    search_fields = ("user__username", "ip_address")
    readonly_fields = ("started_at", "ended_at", "ip_address", "user_agent")
    inlines = [StaffActivityInline]


@admin.register(StaffActivity)
class StaffActivityAdmin(admin.ModelAdmin):
    list_display = ("session", "timestamp", "method", "path", "status_code")
    list_filter = ("method", "status_code")
    search_fields = ("path", "session__user__username")