from functools import wraps
from django.core.exceptions import PermissionDenied


def owner_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.profile.is_owner:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper