from decimal import Decimal
from django.conf import settings
from django.db.models import Sum, F, DecimalField, ExpressionWrapper
from ventas.models import Venta, DetalleVenta
from productos.models import Producto


def corte_de_caja(fecha_inicio, fecha_fin):
    """
    Calcula, para un periodo [fecha_inicio, fecha_fin]:
    - Ganancia total y Reinversión total (separadas, como pide el negocio)
    - Total en efectivo vs transferencia
    - Total que debe haber físicamente en caja
    - Desglose por producto
    """
    detalles = DetalleVenta.objects.filter(
        venta__fecha__date__gte=fecha_inicio,
        venta__fecha__date__lte=fecha_fin,
    ).select_related('venta', 'producto')

    ganancia_total = Decimal('0.00')
    reinversion_total = Decimal('0.00')
    efectivo_total = Decimal('0.00')
    transferencia_pagada_total = Decimal('0.00')
    transferencia_pendiente_total = Decimal('0.00')

    por_producto = {}

    for d in detalles:
        ganancia_total += d.ganancia
        reinversion_total += d.reinversion

        clave = d.producto_id
        if clave not in por_producto:
            por_producto[clave] = {
                'producto': d.producto,
                'piezas_vendidas': 0,
                'ganancia': Decimal('0.00'),
                'reinversion': Decimal('0.00'),
            }
        por_producto[clave]['piezas_vendidas'] += d.cantidad_piezas
        por_producto[clave]['ganancia'] += d.ganancia
        por_producto[clave]['reinversion'] += d.reinversion

        if d.venta.metodo_pago == Venta.MetodoPago.EFECTIVO:
            efectivo_total += d.subtotal
        elif d.venta.metodo_pago == Venta.MetodoPago.TRANSFERENCIA:
            if d.venta.estatus_pago == Venta.EstatusPago.PAGADO:
                transferencia_pagada_total += d.subtotal
            else:
                transferencia_pendiente_total += d.subtotal

    return {
        'ganancia_total': ganancia_total,
        'reinversion_total': reinversion_total,
        'efectivo_total': efectivo_total,
        'transferencia_pagada_total': transferencia_pagada_total,
        'transferencia_pendiente_total': transferencia_pendiente_total,
        'total_en_caja': efectivo_total + transferencia_pagada_total,
        'por_producto': list(por_producto.values()),
    }


def sugeridos_de_compra(fecha_inicio, fecha_fin, umbral=None):
    """
    Para cada producto activo, calcula:
        % restante = (piezas_actuales / piezas_vendidas_en_el_periodo) * 100
    Si ese % es menor al umbral -> se sugiere comprar más.
    Si no hubo ventas en el periodo, no se puede calcular (se omite).
    """
    umbral = umbral or settings.UMBRAL_SUGERIDO_COMPRA
    ventas_por_producto = (
        DetalleVenta.objects.filter(
            venta__fecha__date__gte=fecha_inicio,
            venta__fecha__date__lte=fecha_fin,
        )
        .values('producto')
        .annotate(vendidas=Sum('cantidad_piezas'))
    )
    vendidas_map = {v['producto']: v['vendidas'] for v in ventas_por_producto}

    sugerencias = []
    productos = Producto.objects.exclude(estatus=Producto.Estatus.DESCONTINUADO)
    for producto in productos:
        vendidas = vendidas_map.get(producto.id)
        if not vendidas:
            continue
        porcentaje_restante = (producto.cantidad_piezas / vendidas) * 100
        if porcentaje_restante < umbral:
            sugerencias.append({
                'producto': producto,
                'piezas_vendidas_periodo': vendidas,
                'piezas_restantes': producto.cantidad_piezas,
                'porcentaje_restante': round(porcentaje_restante, 1),
            })
    sugerencias.sort(key=lambda s: s['porcentaje_restante'])
    return sugerencias


def ventas_para_grafica(fecha_inicio, fecha_fin):
    """Piezas vendidas por producto en el periodo, listo para Chart.js."""
    datos = (
        DetalleVenta.objects.filter(
            venta__fecha__date__gte=fecha_inicio,
            venta__fecha__date__lte=fecha_fin,
        )
        .values('producto__nombre')
        .annotate(piezas=Sum('cantidad_piezas'))
        .order_by('-piezas')
    )
    return {
        'labels': [d['producto__nombre'] for d in datos],
        'valores': [d['piezas'] for d in datos],
    }
