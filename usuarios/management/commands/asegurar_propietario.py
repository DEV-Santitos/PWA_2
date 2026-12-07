import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        'Crea el propietario a partir de ADMIN_USERNAME y ADMIN_PASSWORD si todavía no hay ninguno. '
        'Pensado para hospedajes sin terminal (Render gratis). Nunca cambia contraseñas existentes.'
    )

    def handle(self, *args, **options):
        username = os.environ.get('ADMIN_USERNAME', '').strip()
        password = os.environ.get('ADMIN_PASSWORD', '')
        if not username or not password:
            self.stdout.write('ADMIN_USERNAME / ADMIN_PASSWORD no definidos: no se crea propietario.')
            return
        if User.objects.filter(is_staff=True).exists():
            self.stdout.write('Ya existe un propietario: no se hace nada.')
            return
        User.objects.create_superuser(username=username, password=password)
        self.stdout.write(self.style.SUCCESS(f'Propietario "{username}" creado.'))
