from django.core.management.base import BaseCommand

from core.push import generar_claves


class Command(BaseCommand):
    help = 'Genera un par de claves VAPID para las notificaciones push.'

    def handle(self, *args, **opts):
        publica, privada = generar_claves()
        self.stdout.write('Agrega esto a tu .env / variables de entorno (la privada NO se comparte ni se sube a git):\n')
        self.stdout.write(f'VAPID_PUBLIC_KEY={publica}')
        self.stdout.write(f'VAPID_PRIVATE_KEY={privada}')
        self.stdout.write('VAPID_CONTACT=mailto:tu-correo@ejemplo.com')
