from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import AccessMixin
from django.apps import apps


class PermissionRequiredMixin(AccessMixin):
    """Check granular role-based permissions."""
    permission_required = None  # e.g. "tasks.change_task" or ["tasks.view_task", "tasks.add_task"]

    def get_permission_required(self):
        if self.permission_required is None:
            raise ImproperlyConfigured(
                f"{self.__class__.__name__} requires permission_required attribute"
            )
        if isinstance(self.permission_required, str):
            return [self.permission_required]
        return self.permission_required

    def has_permission(self):
        perms = self.get_permission_required()
        user = self.request.user
        if not user.is_authenticated:
            return False

        # Superusers have all permissions
        if user.is_superuser:
            return True

        # Check user's role permissions
        role = getattr(user, "role", None)
        if not role:
            return False

        for perm in perms:
            if not role.has_permission(perm.split(".")[-1], perm.split(".")[0]):
                return False
        return True

    def dispatch(self, request, *args, **kwargs):
        if not self.has_permission():
            return self.handle_no_permission()
        return super().dispatch(request, *args, **kwargs)


class RoleRequiredMixin(AccessMixin):
    """Require specific role(s)."""
    allowed_roles = None  # e.g. ["hr_manager", "ceo"] or "hr_manager"

    def get_allowed_roles(self):
        if self.allowed_roles is None:
            return []
        if isinstance(self.allowed_roles, str):
            return [self.allowed_roles]
        return self.allowed_roles

    def has_permission(self):
        user = self.request.user
        if not user.is_authenticated:
            return False
        if user.is_superuser:
            return True

        role = getattr(user, "role", None)
        if not role:
            return False

        allowed = self.get_allowed_roles()
        return role.name in allowed

    def dispatch(self, request, *args, **kwargs):
        if not self.has_permission():
            return self.handle_no_permission()
        return super().dispatch(request, *args, **kwargs)


def get_user_permissions(user):
    """Get all permissions for a user based on their role."""
    if not user.is_authenticated:
        return set()
    if user.is_superuser:
        return {"*"}

    role = getattr(user, "role", None)
    if not role:
        return set()

    perms = set()
    for rp in role.permissions.select_related("permission", "permission__content_type").all():
        perms.add(f"{rp.permission.content_type.app_label}.{rp.permission.codename}")
    return perms


def user_has_perm(user, perm_string):
    """Check if user has a specific permission."""
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True

    perms = get_user_permissions(user)
    if "*" in perms:
        return True
    return perm_string in perms


def user_has_any_perm(user, perm_list):
    """Check if user has any of the given permissions."""
    return any(user_has_perm(user, p) for p in perm_list)


def user_has_all_perms(user, perm_list):
    """Check if user has all of the given permissions."""
    return all(user_has_perm(user, p) for p in perm_list)