from django import template

register = template.Library()


@register.filter
def attr(obj, name):
    """Return an attribute value from an object by name (for generic tables)."""
    try:
        value = getattr(obj, name)
    except (AttributeError, TypeError):
        return ""
    if callable(value):
        return value()
    return value


@register.filter
def has_privilege(user):
    return bool(
        user.is_authenticated
        and (user.is_superuser or (getattr(user, "role", None) and user.role.is_privileged))
    )