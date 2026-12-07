from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError
from productos.models import Producto
from .models import Venta, DetalleVenta


@transaction.atomic
def confirmar_venta(cliente_nombre: str, metodo_pago: str, metodo_pago_otro: str, items: list[dict], client_uuid=None):
    """
    items: [{'producto_id': int, 'cantidad_piezas': int}, ...]
    Crea la Venta + sus DetalleVenta, descuenta el stock y calcula el total.
    Lanza ValidationError si no hay suficiente stock.

    client_uuid (opcional): si ya existe una venta con ese identificador se
    devuelve tal cual, sin duplicarla ni volver a descontar stock.
    """
    if client_uuid:
        existente = Venta.objects.filter(client_uuid=client_uuid).first()
        if existente:
            return existente
    if not items:
        raise ValidationError("El carrito está vacío.")

    estatus_pago = (
        Venta.EstatusPago.PAGADO if metodo_pago == Venta.MetodoPago.EFECTIVO
        else Venta.EstatusPago.SIN_PAGAR
    )

    venta = Venta.objects.create(
        cliente_nombre=cliente_nombre,
        metodo_pago=metodo_pago,
        metodo_pago_otro=metodo_pago_otro if metodo_pago == Venta.MetodoPago.OTRO else '',
        estatus_pago=estatus_pago,
        client_uuid=client_uuid,
    )

    total = Decimal('0.00')
    for item in items:
        producto = Producto.objects.select_for_update().get(pk=item['producto_id'])
        cantidad = int(item['cantidad_piezas'])

        if producto.estatus == Producto.Estatus.DESCONTINUADO:
            raise ValidationError(f"{producto.nombre} ya no está disponible.")
        if cantidad > producto.cantidad_piezas:
            raise ValidationError(f"No hay suficiente existencia de {producto.nombre}.")

        DetalleVenta.objects.create(
            venta=venta,
            producto=producto,
            cantidad_piezas=cantidad,
            precio_unitario=producto.precio_venta_pieza,
            costo_unitario=producto.costo_unitario_pieza,
        )

        producto.cantidad_piezas -= cantidad
        producto.save()

        total += producto.precio_venta_pieza * cantidad

    venta.total = total
    venta.save()
    return venta


def marcar_transferencia_pagada(venta_id: int):
    venta = Venta.objects.get(pk=venta_id, metodo_pago=Venta.MetodoPago.TRANSFERENCIA)
    venta.estatus_pago = Venta.EstatusPago.PAGADO
    venta.save()
    return venta
