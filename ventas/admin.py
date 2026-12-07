from django.contrib import admin
from .models import Venta, DetalleVenta


class DetalleVentaInline(admin.TabularInline):
    model = DetalleVenta
    extra = 0
    readonly_fields = ('producto', 'cantidad_piezas', 'precio_unitario', 'costo_unitario')


@admin.register(Venta)
class VentaAdmin(admin.ModelAdmin):
    list_display = ('id', 'cliente_nombre', 'metodo_pago', 'estatus_pago', 'total', 'fecha')
    list_filter = ('metodo_pago', 'estatus_pago')
    inlines = [DetalleVentaInline]
