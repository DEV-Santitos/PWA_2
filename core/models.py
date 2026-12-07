from django.db import models


class PushSuscripcion(models.Model):
    """Navegador/dispositivo suscrito a notificaciones push (Web Push)."""
    endpoint = models.TextField(unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=100)
    es_staff = models.BooleanField(
        default=False,
        help_text='Suscripción hecha por el propietario/personal: recibe avisos de ventas.',
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'suscripción push'
        verbose_name_plural = 'suscripciones push'

    def __str__(self):
        return f"{'staff' if self.es_staff else 'cliente'} · {self.endpoint[:50]}…"

    def como_dict(self):
        return {'endpoint': self.endpoint, 'keys': {'p256dh': self.p256dh, 'auth': self.auth}}
