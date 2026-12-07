import json
import uuid

from django.test import TestCase, Client
from django.urls import reverse

from productos.models import Producto
from ventas.models import Venta


class SincronizarPedidoTests(TestCase):
    def setUp(self):
        self.p = Producto.objects.create(
            nombre='Paleta', tipo_empaque='CAJA', piezas_por_empaque=10, cantidad_piezas=10,
            precio_compra_empaque=50, precio_venta_pieza=8,
        )
        self.url = reverse('ventas:sincronizar_pedido')

    def _post(self, cliente=None, **extra):
        datos = {
            'client_uuid': str(uuid.uuid4()), 'nombre': 'Ana', 'metodo_pago': 'EFECTIVO',
            'metodo_pago_otro': '', 'items': [{'producto_id': self.p.id, 'cantidad_piezas': 3}],
        }
        datos.update(extra)
        return (cliente or self.client).post(self.url, json.dumps(datos), content_type='application/json')

    def test_crea_venta_y_descuenta_stock(self):
        r = self._post()
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['ok'])
        self.p.refresh_from_db()
        self.assertEqual(self.p.cantidad_piezas, 7)
        self.assertEqual(Venta.objects.get().total, 24)

    def test_reintento_con_mismo_uuid_no_duplica(self):
        u = str(uuid.uuid4())
        a = self._post(client_uuid=u).json()
        b = self._post(client_uuid=u).json()
        self.assertEqual(a['venta_id'], b['venta_id'])
        self.assertEqual(Venta.objects.count(), 1)
        self.p.refresh_from_db()
        self.assertEqual(self.p.cantidad_piezas, 7)   # se descontó una sola vez

    def test_sin_existencia_se_rechaza_con_422_y_no_deja_venta(self):
        r = self._post(items=[{'producto_id': self.p.id, 'cantidad_piezas': 99}])
        self.assertEqual(r.status_code, 422)
        self.assertFalse(r.json()['ok'])
        self.assertEqual(Venta.objects.count(), 0)

    def test_validaciones(self):
        self.assertEqual(self._post(nombre='  ').status_code, 422)
        self.assertEqual(self._post(metodo_pago='BITCOIN').status_code, 422)
        self.assertEqual(self._post(items=[]).status_code, 422)
        self.assertEqual(self._post(client_uuid='no-es-uuid').status_code, 400)
        self.assertEqual(self._post(items=[{'producto_id': self.p.id, 'cantidad_piezas': 0}]).status_code, 400)
        self.assertEqual(self._post(items=[{'producto_id': 9999, 'cantidad_piezas': 1}]).status_code, 422)
        self.assertEqual(Venta.objects.count(), 0)

    def test_solo_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_exige_csrf(self):
        c = Client(enforce_csrf_checks=True)
        self.assertEqual(self._post(cliente=c).status_code, 403)
        token = c.get(reverse('core:csrf')).json()['token']
        datos = {'client_uuid': str(uuid.uuid4()), 'nombre': 'Ana', 'metodo_pago': 'EFECTIVO',
                 'items': [{'producto_id': self.p.id, 'cantidad_piezas': 1}]}
        r = c.post(self.url, json.dumps(datos), content_type='application/json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(r.status_code, 200)

    def test_descuenta_solo_lo_comprado_del_carrito(self):
        s = self.client.session
        s['carrito'] = {str(self.p.id): 5}
        s.save()
        self._post()   # compra 3 de 5
        self.assertEqual(self.client.session['carrito'], {str(self.p.id): 2})

    def test_carrito_expone_items_para_uso_offline(self):
        s = self.client.session
        s['carrito'] = {str(self.p.id): 2}
        s.save()
        r = self.client.get(reverse('ventas:ver_carrito'))
        self.assertEqual(r.context['items_json'], [{'producto_id': self.p.id, 'cantidad_piezas': 2}])
        self.assertContains(r, 'id="carrito-items"')

    def test_confirmar_compra_tradicional_sigue_funcionando(self):
        s = self.client.session
        s['carrito'] = {str(self.p.id): 2}
        s.save()
        r = self.client.post(reverse('ventas:confirmar_compra'), {'nombre': 'Luis', 'metodo_pago': 'EFECTIVO'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Venta.objects.get().client_uuid, None)
