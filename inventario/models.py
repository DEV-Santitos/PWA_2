from django.db import models
from productos.models import Producto


class EntradaInventario(models.Model):
    """Registro de una reposición/compra de stock (no es una venta)."""
    producto = models.ForeignKey(Producto, related_name='entradas', on_delete=models.CASCADE)
    cantidad_empaques = models.PositiveIntegerField(help_text="Cuántas Cajas/Bolsas/Estuches se compraron.")
    cantidad_piezas = models.PositiveIntegerField(editable=False, default=0)
    costo_total = models.DecimalField(max_digits=10, decimal_places=2)
    fecha = models.DateTimeField(auto_now_add=True)
    notas = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['-fecha']

    def save(self, *args, **kwargs):
        self.cantidad_piezas = self.cantidad_empaques * self.producto.piezas_por_empaque
        super().save(*args, **kwargs)
        # Suma el stock al producto.
        self.producto.cantidad_piezas += self.cantidad_piezas
        self.producto.save()

    def __str__(self):
        return f"+{self.cantidad_empaques} {self.producto.get_tipo_empaque_display()}(s) de {self.producto.nombre}"
