from django.core.management.base import BaseCommand, CommandError

from core.models import PushSuscripcion
from core.push import enviar, push_configurado


class Command(BaseCommand):
    help = 'Envía una notificación push a los clientes suscritos (o al personal con --staff).'

    def add_arguments(self, parser):
        parser.add_argument('titulo')
        parser.add_argument('cuerpo')
        parser.add_argument('--url', default='/')
        parser.add_argument('--staff', action='store_true', help='Enviar al personal en lugar de a clientes')

    def handle(self, *args, **o):
        if not push_configurado():
            raise CommandError('Faltan VAPID_PUBLIC_KEY / VAPID_PRIVATE_KEY (usa generar_vapid).')
        subs = PushSuscripcion.objects.filter(es_staff=o['staff'])
        n = enviar(subs, o['titulo'], o['cuerpo'], o['url'])
        self.stdout.write(f'Enviadas {n} de {subs.count()} suscripciones.')
