from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator
from productos.models import Producto


class Venta(models.Model):
    """Una venta = un carrito ya confirmado por el cliente."""

    class MetodoPago(models.TextChoices):
        EFECTIVO = 'EFECTIVO', 'Efectivo'
        TRANSFERENCIA = 'TRANSFERENCIA', 'Transferencia'
        OTRO = 'OTRO', 'Otro'

    class EstatusPago(models.TextChoices):
        PAGADO = 'PAGADO', 'Pagado'
        SIN_PAGAR = 'SIN_PAGAR', 'Sin pagar'

    cliente_nombre = models.CharField(max_length=120)
    fecha = models.DateTimeField(auto_now_add=True)

    metodo_pago = models.CharField(max_length=20, choices=MetodoPago.choices)
    metodo_pago_otro = models.CharField(
        max_length=100, blank=True,
        help_text="Se llena solo si metodo_pago = OTRO."
    )

    # Efectivo se marca PAGADO automáticamente. Transferencia entra como
    # SIN_PAGAR hasta que el propietario la confirme (ver services.py).
    estatus_pago = models.CharField(
        max_length=20, choices=EstatusPago.choices, default=EstatusPago.SIN_PAGAR
    )

    total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))

    # Identificador generado por el navegador cuando el pedido se confirma sin
    # conexión (Background Sync). Evita ventas duplicadas si el envío se reintenta.
    client_uuid = models.UUIDField(null=True, blank=True, unique=True, editable=False)

    class Meta:
        ordering = ['-fecha']

    def __str__(self):
        return f"Venta #{self.pk} - {self.cliente_nombre} ({self.get_metodo_pago_display()})"

    @property
    def cuenta_para_caja(self) -> bool:
        """Solo el efectivo y las transferencias YA marcadas como pagadas
        cuentan dentro del total de caja."""
        return self.metodo_pago == self.MetodoPago.EFECTIVO or self.estatus_pago == self.EstatusPago.PAGADO


class DetalleVenta(models.Model):
    venta = models.ForeignKey(Venta, related_name='detalles', on_delete=models.CASCADE)
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    cantidad_piezas = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    # Snapshot del precio al momento de la venta (por si el precio cambia después).
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    costo_unitario = models.DecimalField(max_digits=10, decimal_places=2)

    @property
    def subtotal(self) -> Decimal:
        return self.precio_unitario * self.cantidad_piezas

    @property
    def ganancia(self) -> Decimal:
        return (self.precio_unitario - self.costo_unitario) * self.cantidad_piezas

    @property
    def reinversion(self) -> Decimal:
        return self.costo_unitario * self.cantidad_piezas

    def __str__(self):
        return f"{self.cantidad_piezas} x {self.producto.nombre}"
