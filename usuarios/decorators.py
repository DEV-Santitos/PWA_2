from functools import wraps
from django.contrib.auth.views import redirect_to_login


def propietario_required(view_func):
    """Solo usuarios staff (el Propietario) pueden entrar. El cliente jamás
    ve estas vistas ni tiene forma de loguearse a ellas."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if request.user.is_authenticated and request.user.is_staff:
            return view_func(request, *args, **kwargs)
        return redirect_to_login(request.get_full_path(), login_url='usuarios:login_propietario')
    return _wrapped
