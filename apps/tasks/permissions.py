from django.db.models import Q

from apps.employees.models import EmployeeProfile


def is_hr_approver(user):
    if not getattr(user, "is_authenticated", False):
        return False
    return (
        EmployeeProfile.objects.filter(user_id=user.pk, is_active=True)
        .filter(
            Q(department__name__iexact="Human Resource")
            | Q(additional_departments__name__iexact="Human Resource")
        )
        .exists()
    )


def can_approve_task(user):
    role = getattr(user, "role", None)
    return bool(
        getattr(user, "is_authenticated", False)
        and (
            user.is_superuser
            or (role and role.name.casefold() == "ceo")
            or is_hr_approver(user)
        )
    )


def can_view_all_tasks(user):
    role = getattr(user, "role", None)
    return bool(
        getattr(user, "is_authenticated", False)
        and (user.is_superuser or (role and role.is_privileged))
    )
