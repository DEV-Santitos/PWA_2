import datetime
from django.conf import settings
from django.http import FileResponse, Http404
from usuarios.decorators import propietario_required


@propietario_required
def exportar_bd(request):
    """Descarga el archivo db.sqlite3 completo (pensado para cuando se migre
    a otra plataforma o se quiera un respaldo)."""
    ruta = settings.DATABASES['default']['NAME']
    if not ruta.exists():
        raise Http404('No se encontró la base de datos.')
    nombre = f"dulces_backup_{datetime.date.today().isoformat()}.sqlite3"
    return FileResponse(open(ruta, 'rb'), as_attachment=True, filename=nombre)


# ---------------------------------------------------------------------------
# PWA: manifest, service worker, página sin conexión y endpoints de apoyo
# ---------------------------------------------------------------------------
from django.http import JsonResponse, HttpResponse
from django.middleware.csrf import get_token
from django.shortcuts import render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import never_cache

from productos.models import Producto


def manifest(request):
    icono = lambda nombre, size, purpose: {
        'src': static(f'pwa/icons/{nombre}'), 'sizes': f'{size}x{size}',
        'type': 'image/png', 'purpose': purpose,
    }
    data = {
        'id': '/',
        'name': 'Dulces',
        'short_name': 'Dulces',
        'description': 'Catálogo y pedidos de dulces. Funciona sin conexión.',
        'lang': 'es-MX',
        'start_url': reverse('productos:catalogo'),
        'scope': '/',
        'display': 'standalone',
        # Window Controls Overlay: la app dibuja su barra de herramientas en la barra de título.
        'display_override': ['window-controls-overlay'],
        # Web Share Target: Dulces aparece en el diálogo de compartir del sistema.
        'share_target': {
            'action': reverse('productos:catalogo'),
            'method': 'GET',
            'params': {'title': 'title', 'text': 'text', 'url': 'url'},
        },
        'background_color': '#f8f9fa',
        'theme_color': '#dc3545',
        'icons': [
            icono('icon192.png', 192, 'any'),
            icono('icon512.png', 512, 'any'),
            icono('icon512-maskable.png', 512, 'maskable'),
        ],
        'shortcuts': [{
            'name': 'Mi carrito', 'url': reverse('ventas:ver_carrito'),
            'icons': [{'src': static('pwa/icons/icon192.png'), 'sizes': '192x192', 'type': 'image/png'}],
        }],
    }
    return JsonResponse(data, content_type='application/manifest+json')


@never_cache
def service_worker(request):
    """El SW se sirve desde la raíz para poder controlar todo el sitio."""
    resp = render(request, 'pwa/sw.js', {'version': settings.PWA_VERSION},
                  content_type='application/javascript; charset=utf-8')
    resp['Service-Worker-Allowed'] = '/'
    return resp


def offline(request):
    return render(request, 'pwa/offline.html')


@never_cache
def csrf(request):
    """Token CSRF fresco para que el service worker pueda enviar pedidos en
    segundo plano (no puede leer cookies ni el formulario de la página)."""
    return JsonResponse({'token': get_token(request)})


def api_catalogo(request):
    """Catálogo público en JSON: lo usan Periodic Sync y Background Fetch."""
    productos = Producto.objects.exclude(estatus=Producto.Estatus.DESCONTINUADO)
    return JsonResponse({'productos': [{
        'id': p.id, 'nombre': p.nombre, 'precio': str(p.precio_venta_pieza),
        'piezas': p.cantidad_piezas, 'estatus': p.estatus,
        'foto': p.foto.url if p.foto else None,
    } for p in productos]})


# ---------------------------------------------------------------------------
# Web Push: clave pública y alta/baja de suscripciones
# ---------------------------------------------------------------------------
import json as _json

from django.views.decorators.http import require_POST

from core.models import PushSuscripcion
from core.push import push_configurado


def push_clave(request):
    """Clave pública VAPID (applicationServerKey). 404 si el push no está configurado."""
    if not push_configurado():
        return JsonResponse({'ok': False, 'error': 'Push no configurado.'}, status=404)
    return JsonResponse({'ok': True, 'clave': settings.VAPID_PUBLIC_KEY})


def _leer_suscripcion(request):
    try:
        data = _json.loads(request.body or b'{}')
        endpoint = data['endpoint']
        keys = data.get('keys') or {}
        p256dh, auth = keys['p256dh'], keys['auth']
    except (ValueError, KeyError, TypeError):
        return None
    if not (isinstance(endpoint, str) and endpoint.startswith('https://')):
        return None
    return endpoint, str(p256dh)[:200], str(auth)[:100]


@require_POST
def push_suscribir(request):
    datos = _leer_suscripcion(request)
    if not datos:
        return JsonResponse({'ok': False, 'error': 'Suscripción inválida.'}, status=400)
    endpoint, p256dh, auth = datos
    es_staff = bool(request.user.is_authenticated and request.user.is_staff)
    PushSuscripcion.objects.update_or_create(
        endpoint=endpoint, defaults={'p256dh': p256dh, 'auth': auth, 'es_staff': es_staff})
    return JsonResponse({'ok': True})


@require_POST
def push_cancelar(request):
    try:
        endpoint = _json.loads(request.body or b'{}').get('endpoint')
    except ValueError:
        endpoint = None
    if endpoint:
        PushSuscripcion.objects.filter(endpoint=endpoint).delete()
    return JsonResponse({'ok': True})
