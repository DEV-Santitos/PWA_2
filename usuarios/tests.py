from django.test import TestCase

# Create your tests here.


import os
from io import StringIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase


class AsegurarPropietarioTests(TestCase):
    def correr(self, **env):
        salida = StringIO()
        with mock.patch.dict(os.environ, env, clear=False):
            call_command('asegurar_propietario', stdout=salida)
        return salida.getvalue()

    def test_sin_variables_no_crea_nada(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('ADMIN_USERNAME', None); os.environ.pop('ADMIN_PASSWORD', None)
            salida = StringIO(); call_command('asegurar_propietario', stdout=salida)
        self.assertEqual(User.objects.count(), 0)
        self.assertIn('no se crea', salida.getvalue())

    def test_crea_propietario_una_sola_vez_y_no_pisa_contrasena(self):
        self.correr(ADMIN_USERNAME='dueno', ADMIN_PASSWORD='Clave-Segura-123')
        u = User.objects.get(username='dueno')
        self.assertTrue(u.is_staff and u.is_superuser and u.check_password('Clave-Segura-123'))
        u.set_password('otra-clave-nueva'); u.save()                      # la cambió desde la app
        self.correr(ADMIN_USERNAME='dueno', ADMIN_PASSWORD='Clave-Segura-123')   # nuevo despliegue
        self.assertTrue(User.objects.get(username='dueno').check_password('otra-clave-nueva'))
        self.assertEqual(User.objects.count(), 1)

    def test_no_crea_un_segundo_propietario(self):
        User.objects.create_superuser('existente', password='x12345678')
        self.correr(ADMIN_USERNAME='otro', ADMIN_PASSWORD='Clave-Segura-123')
        self.assertEqual(list(User.objects.values_list('username', flat=True)), ['existente'])
