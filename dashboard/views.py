import datetime
from django.shortcuts import render
from django.http import JsonResponse
from usuarios.decorators import propietario_required
from productos.models import Producto
from inventario import services as inventario_services


@propietario_required
def index(request):
    total_productos = Producto.objects.exclude(estatus=Producto.Estatus.DESCONTINUADO).count()
    agotados = Producto.objects.filter(estatus=Producto.Estatus.AGOTADO).count()
    hoy = datetime.date.today()
    hace_30 = hoy - datetime.timedelta(days=30)
    sugeridos = inventario_services.sugeridos_de_compra(hace_30, hoy)
    return render(request, 'dashboard/index.html', {
        'total_productos': total_productos,
        'agotados': agotados,
        'sugeridos': sugeridos[:5],
    })


@propietario_required
def grafica_data(request):
    hoy = datetime.date.today()
    hace_30 = hoy - datetime.timedelta(days=30)
    fecha_inicio = request.GET.get('fecha_inicio', hace_30)
    fecha_fin = request.GET.get('fecha_fin', hoy)
    data = inventario_services.ventas_para_grafica(fecha_inicio, fecha_fin)
    return JsonResponse(data)
