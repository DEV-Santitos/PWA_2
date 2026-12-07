from django.test import TestCase
from django.urls import reverse

from productos.models import Producto


class PWATests(TestCase):
    def test_manifest_valido(self):
        r = self.client.get(reverse('core:manifest'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'application/manifest+json')
        m = r.json()
        self.assertEqual(m['display'], 'standalone')
        self.assertEqual(m['start_url'], '/')
        self.assertTrue({'192x192', '512x512'} <= {i['sizes'] for i in m['icons']})
        self.assertTrue(any(i['purpose'] == 'maskable' for i in m['icons']))

    def test_service_worker_en_la_raiz(self):
        r = self.client.get('/sw.js')
        self.assertEqual(r.status_code, 200)
        self.assertIn('javascript', r['Content-Type'])
        self.assertEqual(r['Service-Worker-Allowed'], '/')
        self.assertIn('no-cache', r['Cache-Control'])
        body = r.content.decode()
        for evento in ("'sync'", "'periodicsync'", 'backgroundfetchsuccess', 'notificationclick'):
            self.assertIn(evento, body)
        self.assertNotIn('{%', body)
        self.assertNotIn('{{', body)

    def test_service_worker_no_toca_zona_del_propietario(self):
        body = self.client.get('/sw.js').content.decode()
        self.assertIn("'/propietario/'", body)
        self.assertIn("'/admin/'", body)

    def test_pagina_offline_y_csrf(self):
        self.assertEqual(self.client.get(reverse('core:offline')).status_code, 200)
        r = self.client.get(reverse('core:csrf'))
        self.assertTrue(r.json()['token'])
        self.assertIn('no-store', r['Cache-Control'].replace('no-cache, ', ''))

    def test_api_catalogo_oculta_descontinuados(self):
        base = dict(tipo_empaque='BOLSA', piezas_por_empaque=5, precio_compra_empaque=10, precio_venta_pieza=3)
        Producto.objects.create(nombre='Visible', cantidad_piezas=5, **base)
        Producto.objects.create(nombre='Oculto', cantidad_piezas=5, estatus='DESCONTINUADO', **base)
        nombres = [p['nombre'] for p in self.client.get(reverse('core:api_catalogo')).json()['productos']]
        self.assertEqual(nombres, ['Visible'])

    def test_base_enlaza_manifest_y_scripts(self):
        r = self.client.get(reverse('productos:catalogo'))
        self.assertContains(r, 'rel="manifest"')
        self.assertContains(r, 'pwa/pwa.js')
        self.assertContains(r, 'data-staff="0"')


from unittest import mock
import json

from django.contrib.auth import get_user_model
from django.test import override_settings, TransactionTestCase

from core.models import PushSuscripcion
from core.push import generar_claves, enviar

SUB = {'endpoint': 'https://push.example.com/abc', 'keys': {'p256dh': 'BPk', 'auth': 'aut'}}


class PushEndpointsTests(TestCase):
    def post(self, nombre, datos):
        return self.client.post(reverse(nombre), json.dumps(datos), content_type='application/json')

    def test_clave_404_sin_configurar(self):
        self.assertEqual(self.client.get(reverse('core:push_clave')).status_code, 404)

    def test_clave_publica(self):
        pub, priv = generar_claves()
        with override_settings(VAPID_PUBLIC_KEY=pub, VAPID_PRIVATE_KEY=priv):
            r = self.client.get(reverse('core:push_clave'))
        self.assertEqual(r.json()['clave'], pub)
        self.assertEqual(len(pub), 87)    # 65 bytes en base64 url-safe sin relleno

    def test_suscribir_es_idempotente_y_distingue_staff(self):
        self.assertEqual(self.post('core:push_suscribir', SUB).status_code, 200)
        self.post('core:push_suscribir', SUB)
        self.assertEqual(PushSuscripcion.objects.count(), 1)
        self.assertFalse(PushSuscripcion.objects.get().es_staff)
        u = get_user_model().objects.create_user('dueno', password='x', is_staff=True)
        self.client.force_login(u)
        self.post('core:push_suscribir', SUB)
        self.assertTrue(PushSuscripcion.objects.get().es_staff)

    def test_suscripcion_invalida(self):
        self.assertEqual(self.post('core:push_suscribir', {'endpoint': 'http://inseguro', 'keys': {}}).status_code, 400)
        self.assertEqual(self.post('core:push_suscribir', {'endpoint': SUB['endpoint']}).status_code, 400)

    def test_cancelar(self):
        self.post('core:push_suscribir', SUB)
        self.post('core:push_cancelar', {'endpoint': SUB['endpoint']})
        self.assertEqual(PushSuscripcion.objects.count(), 0)

    def test_service_worker_maneja_push(self):
        body = self.client.get('/sw.js').content.decode()
        self.assertIn("'push'", body)
        self.assertIn('pushsubscriptionchange', body)


class PushEnvioTests(TransactionTestCase):
    def setUp(self):
        self.pub, self.priv = generar_claves()

    def test_sin_claves_no_envia(self):
        PushSuscripcion.objects.create(endpoint='https://x/1', p256dh='a', auth='b')
        with mock.patch('pywebpush.webpush') as w:
            self.assertEqual(enviar(PushSuscripcion.objects.all(), 't', 'c'), 0)
        w.assert_not_called()

    def test_envia_y_borra_suscripciones_caducadas(self):
        from pywebpush import WebPushException
        ok = PushSuscripcion.objects.create(endpoint='https://x/ok', p256dh='a', auth='b')
        muerta = PushSuscripcion.objects.create(endpoint='https://x/muerta', p256dh='a', auth='b')

        def falso(subscription_info, **kw):
            if subscription_info['endpoint'].endswith('muerta'):
                raise WebPushException('gone', response=mock.Mock(status_code=410))
        with override_settings(VAPID_PUBLIC_KEY=self.pub, VAPID_PRIVATE_KEY=self.priv), \
             mock.patch('pywebpush.webpush', side_effect=falso) as w:
            n = enviar(PushSuscripcion.objects.all(), 'Hola', 'Mundo', '/x')
        self.assertEqual(n, 1)
        self.assertEqual([s.endpoint for s in PushSuscripcion.objects.all()], ['https://x/ok'])
        self.assertEqual(json.loads(w.call_args_list[0].kwargs['data'])['title'], 'Hola')

    def test_producto_nuevo_avisa_a_clientes_y_venta_nueva_al_staff(self):
        PushSuscripcion.objects.create(endpoint='https://x/cli', p256dh='a', auth='b', es_staff=False)
        PushSuscripcion.objects.create(endpoint='https://x/dueno', p256dh='a', auth='b', es_staff=True)
        enviados = []
        with override_settings(VAPID_PUBLIC_KEY=self.pub, VAPID_PRIVATE_KEY=self.priv), \
             mock.patch('core.signals.enviar_async', side_effect=lambda f, *a: enviados.append((sorted(s.endpoint for s in f()), a))):
            from productos.models import Producto
            from ventas import services
            p = Producto.objects.create(nombre='Chicle', tipo_empaque='BOLSA', piezas_por_empaque=5,
                                        cantidad_piezas=9, precio_compra_empaque=10, precio_venta_pieza=2)
            services.confirmar_venta('Ana', 'EFECTIVO', '', [{'producto_id': p.id, 'cantidad_piezas': 2}])
        self.assertEqual(enviados[0][0], ['https://x/cli'])
        self.assertIn('Chicle', enviados[0][1][1])
        self.assertEqual(enviados[1][0], ['https://x/dueno'])
        self.assertIn('$4.00', enviados[1][1][1])     # total ya calculado al hacer commit


class BarraYCompartirTests(TestCase):
    def test_manifest_declara_wco_y_share_target(self):
        m = self.client.get(reverse('core:manifest')).json()
        self.assertEqual(m['display_override'], ['window-controls-overlay'])
        st = m['share_target']
        self.assertEqual((st['action'], st['method']), ('/', 'GET'))
        self.assertEqual(set(st['params']), {'title', 'text', 'url'})

    def test_pagina_incluye_barra_tema_y_buscador(self):
        r = self.client.get(reverse('productos:catalogo'))
        self.assertContains(r, 'pwa/toolbar.js')
        self.assertContains(r, 'pwa/toolbar.css')
        self.assertContains(r, 'localStorage.getItem(\'tema\')')   # tema aplicado antes de pintar
        self.assertContains(r, 'id="buscar"')

    def test_sw_precachea_la_barra(self):
        body = self.client.get('/sw.js').content.decode()
        self.assertIn('pwa/toolbar.js', body)

    def test_share_target_no_rompe_el_catalogo(self):
        r = self.client.get(reverse('productos:catalogo'), {'title': 'Hola', 'text': 'paletas', 'url': 'https://x'})
        self.assertEqual(r.status_code, 200)


class DeteccionServiceWorkerTests(TestCase):
    def test_html_declara_el_registro_literal_del_sw(self):
        """PWABuilder busca navigator.serviceWorker.register('...') en el HTML."""
        html = self.client.get(reverse('productos:catalogo')).content.decode()
        self.assertRegex(html, r'navigator\.serviceWorker\.register\("/sw\.js"')


import tempfile
from pathlib import Path

import dj_database_url


class ProduccionTests(TestCase):
    def test_media_se_sirve_con_debug_apagado(self):
        from django.conf import settings
        raiz = Path(settings.MEDIA_ROOT)
        raiz.mkdir(exist_ok=True)
        foto = raiz / '_prueba_foto.png'
        foto.write_bytes(b'\x89PNG\r\n\x1a\n')
        try:
            with override_settings(DEBUG=False):
                self.assertEqual(self.client.get('/media/_prueba_foto.png').status_code, 200)
                self.assertEqual(self.client.get('/media/no-existe.png').status_code, 404)
        finally:
            foto.unlink()

    def test_database_url_de_postgres_se_interpreta(self):
        cfg = dj_database_url.parse('postgresql://usuario:clave@host.render.com:5432/dulces')
        self.assertEqual(cfg['ENGINE'], 'django.db.backends.postgresql')
        self.assertEqual((cfg['NAME'], cfg['HOST']), ('dulces', 'host.render.com'))

    def test_dominio_comodin_de_render_en_csrf(self):
        from django.conf import settings
        for origen in settings.CSRF_TRUSTED_ORIGINS:
            self.assertNotIn('https://.', origen)   # "https://.onrender.com" no sería válido
