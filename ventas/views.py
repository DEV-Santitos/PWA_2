import json
import uuid

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_POST
from usuarios.decorators import propietario_required
from productos.models import Producto
from .models import Venta
from . import services

CARRITO_SESSION_KEY = 'carrito'


def _get_carrito(request):
    return request.session.setdefault(CARRITO_SESSION_KEY, {})


def agregar_al_carrito(request, producto_id):
    producto = get_object_or_404(Producto, pk=producto_id)
    cantidad = int(request.POST.get('cantidad', 1))
    carrito = _get_carrito(request)
    actual = carrito.get(str(producto_id), 0)
    nueva_cantidad = actual + cantidad

    if nueva_cantidad > producto.cantidad_piezas:
        messages.error(request, f'Solo hay {producto.cantidad_piezas} piezas disponibles de {producto.nombre}.')
    else:
        carrito[str(producto_id)] = nueva_cantidad
        request.session.modified = True
        messages.success(request, f'{producto.nombre} agregado al carrito.')
    return redirect(request.META.get('HTTP_REFERER', 'productos:catalogo'))


def quitar_del_carrito(request, producto_id):
    carrito = _get_carrito(request)
    carrito.pop(str(producto_id), None)
    request.session.modified = True
    return redirect('ventas:ver_carrito')


def ver_carrito(request):
    carrito = _get_carrito(request)
    items = []
    total = 0
    for producto_id, cantidad in carrito.items():
        producto = Producto.objects.filter(pk=producto_id).first()
        if not producto:
            continue
        subtotal = producto.precio_venta_pieza * cantidad
        total += subtotal
        items.append({'producto': producto, 'cantidad': cantidad, 'subtotal': subtotal})
    # Lo que el navegador necesita para poder confirmar el pedido sin conexión.
    items_json = [{'producto_id': i['producto'].id, 'cantidad_piezas': i['cantidad']} for i in items]
    return render(request, 'ventas/carrito.html', {
        'items': items, 'total': total, 'metodos': Venta.MetodoPago.choices,
        'items_json': items_json,
    })


def confirmar_compra(request):
    if request.method != 'POST':
        return redirect('ventas:ver_carrito')

    carrito = _get_carrito(request)
    nombre_cliente = request.POST.get('nombre', '').strip()
    metodo_pago = request.POST.get('metodo_pago')
    metodo_pago_otro = request.POST.get('metodo_pago_otro', '').strip()

    if not nombre_cliente:
        messages.error(request, 'El nombre es obligatorio.')
        return redirect('ventas:ver_carrito')
    if not carrito:
        messages.error(request, 'Tu carrito está vacío.')
        return redirect('productos:catalogo')

    items = [{'producto_id': int(pid), 'cantidad_piezas': cant} for pid, cant in carrito.items()]

    try:
        venta = services.confirmar_venta(nombre_cliente, metodo_pago, metodo_pago_otro, items)
    except ValidationError as e:
        messages.error(request, str(e.message) if hasattr(e, 'message') else str(e))
        return redirect('ventas:ver_carrito')

    request.session[CARRITO_SESSION_KEY] = {}
    request.session.modified = True
    return redirect('ventas:gracias', venta_id=venta.id)


def _error_json(mensaje, status):
    return JsonResponse({'ok': False, 'error': mensaje}, status=status)


def _descontar_del_carrito(request, items):
    """Quita del carrito de la sesión exactamente lo que ya se compró, sin
    tocar lo que el cliente haya agregado después."""
    carrito = _get_carrito(request)
    for producto_id, cantidad in items.items():
        restante = carrito.get(str(producto_id), 0) - cantidad
        if restante > 0:
            carrito[str(producto_id)] = restante
        else:
            carrito.pop(str(producto_id), None)
    request.session.modified = True


@require_POST
def sincronizar_pedido(request):
    """Recibe en JSON un pedido confirmado por el navegador (en línea o desde la
    cola de Background Sync). Es idempotente gracias a `client_uuid`.

    Respuestas: 200 ok | 400 solicitud inválida | 422 pedido rechazado
    (p. ej. sin existencia). Los 4xx no se reintentan; red/5xx sí.
    """
    try:
        data = json.loads(request.body or b'{}')
        client_uuid = uuid.UUID(str(data.get('client_uuid')))
    except (ValueError, AttributeError, TypeError):
        return _error_json('Solicitud inválida.', 400)

    nombre = str(data.get('nombre', '')).strip()[:120]
    metodo_pago = data.get('metodo_pago')
    metodo_pago_otro = str(data.get('metodo_pago_otro', '')).strip()[:100]
    if not nombre:
        return _error_json('El nombre es obligatorio.', 422)
    if metodo_pago not in Venta.MetodoPago.values:
        return _error_json('Método de pago inválido.', 422)

    items = {}
    for it in data.get('items') or []:
        try:
            pid, cant = int(it['producto_id']), int(it['cantidad_piezas'])
        except (KeyError, TypeError, ValueError):
            return _error_json('Productos inválidos.', 400)
        if cant < 1:
            return _error_json('Cantidad inválida.', 400)
        items[pid] = items.get(pid, 0) + cant
    if not items:
        return _error_json('El pedido está vacío.', 422)

    lista = [{'producto_id': pid, 'cantidad_piezas': c} for pid, c in items.items()]
    try:
        venta = services.confirmar_venta(nombre, metodo_pago, metodo_pago_otro, lista, client_uuid=client_uuid)
    except ValidationError as e:
        return _error_json(' '.join(e.messages), 422)
    except Producto.DoesNotExist:
        return _error_json('Alguno de los productos ya no existe.', 422)
    except IntegrityError:  # dos envíos simultáneos del mismo pedido
        venta = Venta.objects.get(client_uuid=client_uuid)

    _descontar_del_carrito(request, items)
    return JsonResponse({
        'ok': True, 'venta_id': venta.id,
        'url': reverse('ventas:gracias', args=[venta.id]),
    })


def gracias(request, venta_id):
    venta = get_object_or_404(Venta, pk=venta_id)
    return render(request, 'ventas/gracias.html', {'venta': venta})


@propietario_required
def lista_ventas(request):
    ventas = Venta.objects.prefetch_related('detalles').all()
    filtro = request.GET.get('metodo')
    if filtro:
        ventas = ventas.filter(metodo_pago=filtro)
    return render(request, 'ventas/lista_ventas.html', {
        'ventas': ventas, 'metodos': Venta.MetodoPago.choices,
    })


@propietario_required
def marcar_pagada(request, venta_id):
    services.marcar_transferencia_pagada(venta_id)
    messages.success(request, 'Transferencia marcada como pagada.')
    return redirect('ventas:lista_ventas')
