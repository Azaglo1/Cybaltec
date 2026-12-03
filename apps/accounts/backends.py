from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model


class EmployeeIdBackend(ModelBackend):
    """Authenticate with either a username or an employee (staff) ID.

    The login form accepts "Username or Staff ID". If the value is not a
    username we resolve it against ``EmployeeProfile.employee_id`` so staff
    can sign in with the ID printed on their staff card (e.g. CB0002671).
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        User = get_user_model()
        if username is None:
            username = kwargs.get(User.USERNAME_FIELD)
        if username is None or password is None:
            return None

        user = None
        try:
            user = User.objects.get_by_natural_key(username)
        except User.DoesNotExist:
            from apps.employees.models import EmployeeProfile

            emp = (
                EmployeeProfile.objects.filter(employee_id__iexact=username)
                .select_related("user")
                .first()
            )
            if emp is not None:
                user = emp.user

        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

    def user_can_authenticate(self, user):
        """Allow active staff accounts to access their staff portal workspace."""
        if not super().user_can_authenticate(user):
            return False
        return bool(
            user.is_superuser
            or getattr(user, "is_staff_member", False)
            or (getattr(user, "role", None) is not None and user.role.is_privileged)
        )