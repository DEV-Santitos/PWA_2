from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import render, redirect


def login_propietario(request):
    """Login exclusivo del propietario. No hay enlace visible a esta URL
    desde el módulo del cliente."""
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('dashboard:index')

    form = AuthenticationForm(request, data=request.POST or None)
    form.fields['username'].widget.attrs.update({'class': 'form-control'})
    form.fields['password'].widget.attrs.update({'class': 'form-control'})
    if request.method == 'POST' and form.is_valid():
        usuario = form.get_user()
        if usuario.is_staff:
            login(request, usuario)
            return redirect('dashboard:index')
        form.add_error(None, 'Este usuario no tiene permisos de propietario.')

    return render(request, 'usuarios/login_propietario.html', {'form': form})
