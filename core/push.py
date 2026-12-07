"""Envío de notificaciones Web Push (VAPID) con pywebpush."""
import base64
import json
import logging
import threading

from django.conf import settings
from django.db import close_old_connections

logger = logging.getLogger(__name__)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def generar_claves():
    """Devuelve (publica, privada) en base64 url-safe, listas para variables de entorno."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    clave = ec.generate_private_key(ec.SECP256R1())
    privada = clave.private_numbers().private_value.to_bytes(32, 'big')
    publica = clave.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return _b64(publica), _b64(privada)


def push_configurado() -> bool:
    return bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)


def enviar(suscripciones, titulo, cuerpo, url='/', tag=None):
    """Envía el aviso a cada suscripción. Borra las que el servicio push ya no reconoce.
    Devuelve cuántos envíos salieron bien."""
    if not push_configurado():
        return 0
    from pywebpush import webpush, WebPushException

    payload = json.dumps({'title': titulo, 'body': cuerpo, 'url': url, 'tag': tag or 'dulces'})
    enviados = 0
    for sub in list(suscripciones):
        try:
            webpush(
                subscription_info=sub.como_dict(), data=payload,
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={'sub': settings.VAPID_CONTACT}, ttl=60 * 60 * 24,
            )
            enviados += 1
        except WebPushException as e:
            estado = getattr(e.response, 'status_code', None)
            if estado in (404, 410):      # suscripción caducada o revocada
                sub.delete()
            else:
                logger.warning('Push falló (%s): %s', estado, e)
        except Exception as e:             # nunca debe romper la petición que lo originó
            logger.warning('Push falló: %s', e)
    return enviados


def enviar_async(consulta_fn, *args, **kwargs):
    """Envía en un hilo para no retrasar la respuesta HTTP. `consulta_fn` devuelve el queryset."""
    if not push_configurado():
        return

    def tarea():
        try:
            enviar(consulta_fn(), *args, **kwargs)
        finally:
            close_old_connections()

    threading.Thread(target=tarea, daemon=True).start()
