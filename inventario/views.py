import datetime
from django.shortcuts import render, redirect
from django.contrib import messages
from usuarios.decorators import propietario_required
from .forms import RangoFechasForm, EntradaInventarioForm
from . import services


@propietario_required
def corte_de_caja_view(request):
    hoy = datetime.date.today()
    hace_7 = hoy - datetime.timedelta(days=7)
    form = RangoFechasForm(request.GET or {'fecha_inicio': hace_7, 'fecha_fin': hoy})

    resultado = None
    if form.is_valid():
        resultado = services.corte_de_caja(form.cleaned_data['fecha_inicio'], form.cleaned_data['fecha_fin'])
        sugeridos = services.sugeridos_de_compra(form.cleaned_data['fecha_inicio'], form.cleaned_data['fecha_fin'])
    else:
        sugeridos = []

    return render(request, 'inventario/corte_de_caja.html', {
        'form': form, 'resultado': resultado, 'sugeridos': sugeridos,
    })


@propietario_required
def registrar_entrada(request):
    form = EntradaInventarioForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Entrada de inventario registrada, el stock se actualizó.')
        return redirect('inventario:corte_de_caja')
    return render(request, 'inventario/form_entrada.html', {'form': form})
