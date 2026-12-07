"""Avisos push automáticos: dulce nuevo → clientes; venta nueva → propietario."""
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse

from core.models import PushSuscripcion
from core.push import enviar_async
from productos.models import Producto
from ventas.models import Venta


@receiver(post_save, sender=Producto)
def aviso_producto_nuevo(sender, instance, created, **kwargs):
    if not created or instance.estatus == Producto.Estatus.DESCONTINUADO:
        return
    nombre, url = instance.nombre, reverse('productos:catalogo')
    transaction.on_commit(lambda: enviar_async(
        lambda: PushSuscripcion.objects.filter(es_staff=False),
        '🍬 Novedad en Dulces', f'Llegó {nombre}. ¡Ven a verlo!', url, 'catalogo-nuevo'))


@receiver(post_save, sender=Venta)
def aviso_venta_nueva(sender, instance, created, **kwargs):
    if not created:
        return

    def avisar():
        # Se evalúa al hacer commit: el total se calcula al final de confirmar_venta.
        enviar_async(
            lambda: PushSuscripcion.objects.filter(es_staff=True),
            '💰 Nueva venta', f'{instance.cliente_nombre} · ${instance.total}',
            reverse('dashboard:index'), 'venta-nueva')

    transaction.on_commit(avisar)
