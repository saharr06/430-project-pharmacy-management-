
from functools import wraps
from django.contrib.auth.decorators import login_required
from django.shortcuts import render


ROLE_NAMES = ("Manager", "Pharmacist", "Receptionist")


def get_role(user):
    """Return the role assigned through a Django Group.

    Superusers are Managers. Username-prefix detection is retained only as a
    backward-compatible fallback for accounts created before group roles.
    """
    if not user.is_authenticated:
        return None

    if user.is_superuser:
        return "Manager"

    group_roles = set(
        user.groups.filter(name__in=ROLE_NAMES).values_list("name", flat=True)
    )

    for role in ROLE_NAMES:
        if role in group_roles:
            return role

    # Backward compatibility with earlier username-based roles.
    username = user.username.lower()

    for role in ROLE_NAMES:
        if username.startswith(role.lower()):
            return role

    return None


def role_required(*allowed_roles):
    def decorator(view_func):

        @login_required
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            if get_role(request.user) in allowed_roles:
                return view_func(request, *args, **kwargs)

            return render(
                request,
                "core/access_denied.html",
                status=403
            )

        return wrapper

    return decorator
