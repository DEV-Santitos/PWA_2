from django.contrib import admin
from .models import Producto


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'tipo_empaque', 'stock_legible', 'precio_venta_pieza', 'estatus')
    list_filter = ('tipo_empaque', 'estatus')
    search_fields = ('nombre',)
