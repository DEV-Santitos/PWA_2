from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator


class Producto(models.Model):
    """
    Un producto se compra por 'empaque' (Caja, Bolsa o Estuche) que contiene
    N piezas, pero el stock real se guarda SIEMPRE en piezas individuales
    (cantidad_piezas). Los empaques/piezas sueltas que se muestran al
    PROPIETARIO se calculan con divmod() en tiempo real, nunca se guardan
    duplicados para evitar inconsistencias.
    """

    class TipoEmpaque(models.TextChoices):
        CAJA = 'CAJA', 'Caja'
        BOLSA = 'BOLSA', 'Bolsa'
        ESTUCHE = 'ESTUCHE', 'Estuche'

    class Estatus(models.TextChoices):
        CON_EXISTENCIA = 'CON_EXISTENCIA', 'Con existencia'
        AGOTADO = 'AGOTADO', 'Agotado'
        DESCONTINUADO = 'DESCONTINUADO', 'Descontinuado'

    nombre = models.CharField(max_length=120)
    foto = models.ImageField(upload_to='productos/', blank=True, null=True)

    tipo_empaque = models.CharField(max_length=10, choices=TipoEmpaque.choices)
    piezas_por_empaque = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Cuántas piezas trae 1 Caja/Bolsa/Estuche completo."
    )

    # Stock real, siempre en piezas individuales.
    cantidad_piezas = models.PositiveIntegerField(default=0)

    # Precio de compra del EMPAQUE completo (Caja/Bolsa/Estuche).
    precio_compra_empaque = models.DecimalField(max_digits=10, decimal_places=2)
    # Precio de venta de 1 pieza individual.
    precio_venta_pieza = models.DecimalField(max_digits=10, decimal_places=2)

    estatus = models.CharField(
        max_length=20, choices=Estatus.choices, default=Estatus.CON_EXISTENCIA
    )

    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        # El estatus se recalcula solo, salvo que el propietario lo haya
        # marcado manualmente como Descontinuado (ese nunca se sobreescribe).
        if self.estatus != self.Estatus.DESCONTINUADO:
            self.estatus = (
                self.Estatus.AGOTADO if self.cantidad_piezas == 0
                else self.Estatus.CON_EXISTENCIA
            )
        super().save(*args, **kwargs)

    # --- Conversión piezas <-> empaques ---
    @property
    def empaques_completos(self):
        return self.cantidad_piezas // self.piezas_por_empaque

    @property
    def piezas_sueltas(self):
        return self.cantidad_piezas % self.piezas_por_empaque

    @property
    def stock_legible(self):
        """Ej: '8 Bolsas / 5 Piezas'"""
        etiqueta = self.get_tipo_empaque_display()
        plural = etiqueta if etiqueta.endswith('s') else etiqueta + 's'
        return f"{self.empaques_completos} {plural} / {self.piezas_sueltas} Piezas"

    # --- Costos ---
    @property
    def costo_unitario_pieza(self) -> Decimal:
        """Costo derivado de 1 pieza = precio del empaque / piezas que trae."""
        if self.piezas_por_empaque:
            return (self.precio_compra_empaque / self.piezas_por_empaque).quantize(Decimal('0.01'))
        return Decimal('0.00')

    @property
    def ganancia_unitaria(self) -> Decimal:
        return (self.precio_venta_pieza - self.costo_unitario_pieza).quantize(Decimal('0.01'))

    @property
    def color_estatus(self):
        return {
            self.Estatus.CON_EXISTENCIA: 'success',
            self.Estatus.AGOTADO: 'danger',
            self.Estatus.DESCONTINUADO: 'secondary',
        }[self.estatus]
