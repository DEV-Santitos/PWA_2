"""Revisa que los íconos del manifiesto sean válidos para PWABuilder / Microsoft Store."""
import json
import os
import struct

from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.management.base import BaseCommand, CommandError
from django.test import RequestFactory

from core.views import manifest

PNG = b'\x89PNG\r\n\x1a\n'
JPEG = b'\xff\xd8\xff'


def tipo_real(cabecera):
    if cabecera.startswith(PNG):
        return 'image/png'
    if cabecera.startswith(JPEG):
        return 'image/jpeg'
    if cabecera[:4] == b'RIFF' and cabecera[8:12] == b'WEBP':
        return 'image/webp'
    return 'desconocido'


def medidas_png(ruta):
    with open(ruta, 'rb') as f:
        f.seek(16)
        return struct.unpack('>II', f.read(8))


class Command(BaseCommand):
    help = 'Valida los íconos del manifiesto (existencia, formato real, medidas y tipo declarado).'

    def handle(self, *args, **opts):
        datos = json.loads(manifest(RequestFactory().get('/manifest.webmanifest')).content)
        errores = 0

        def revisar(origen, icono):
            nonlocal errores
            src, sizes, tipo = icono.get('src', ''), icono.get('sizes', ''), icono.get('type')
            problemas = []
            if src.startswith('http'):
                problemas.append('apunta a OTRO servidor: usa un ícono del mismo sitio (/static/...)')
            else:
                rel = src[len(settings.STATIC_URL):] if src.startswith(settings.STATIC_URL) else None
                origen_ruta = finders.find(rel) if rel else None
                servida = os.path.join(settings.STATIC_ROOT, rel) if rel and settings.STATIC_ROOT else None
                if servida and not os.path.exists(servida):
                    servida = None
                # En producción (PythonAnywhere) se sirve la copia de STATIC_ROOT, no la de static/.
                ruta = servida or origen_ruta
                if not ruta or not os.path.exists(ruta):
                    problemas.append('el archivo NO existe (¿falta collectstatic?)')
                else:
                    if servida and origen_ruta and os.path.exists(origen_ruta) and \
                            open(servida, 'rb').read() != open(origen_ruta, 'rb').read():
                        problemas.append('la copia SERVIDA (staticfiles) es distinta a la de static/: '
                                         'ejecuta  python manage.py collectstatic --noinput  y recarga la web')
                    with open(ruta, 'rb') as f:
                        real = tipo_real(f.read(16))
                    if not tipo:
                        problemas.append("falta 'type'")
                    elif real != tipo:
                        problemas.append(f"declara {tipo} pero el archivo es {real}")
                    if real == 'image/png':
                        ancho, alto = medidas_png(ruta)
                        if ancho != alto:
                            problemas.append(f'no es cuadrado ({ancho}x{alto})')
                        elif sizes and sizes != f'{ancho}x{alto}':
                            problemas.append(f"declara {sizes} pero mide {ancho}x{alto}")
                        elif ancho < 512 and 'icon512' in src:
                            problemas.append(f'debe medir al menos 512x512 y mide {ancho}x{alto}')
            marca = '❌' if problemas else '✅'
            self.stdout.write(f"{marca} {origen}: {src} ({sizes}, {tipo})" + (' → ' + '; '.join(problemas) if problemas else ''))
            errores += bool(problemas)

        for ic in datos.get('icons', []):
            revisar('icons', ic)
        for sc in datos.get('shortcuts', []):
            for ic in sc.get('icons', []):
                revisar('shortcuts', ic)

        anys = {i.get('sizes') for i in datos.get('icons', []) if i.get('purpose', 'any') == 'any'}
        for requerido in ('192x192', '512x512'):
            if requerido not in anys:
                self.stdout.write(f"❌ falta un ícono {requerido} con purpose 'any'")
                errores += 1
        if errores:
            raise CommandError(f'{errores} problema(s) en los íconos.')
        self.stdout.write(self.style.SUCCESS('Íconos OK: ya puedes volver a PWABuilder.'))
