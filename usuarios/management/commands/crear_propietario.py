from django.core.management.base import BaseCommand
from django.contrib.auth.models import User


class Command(BaseCommand):
    help = "Crea (o actualiza) el usuario único del PROPIETARIO."

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True)
        parser.add_argument('--password', required=True)

    def handle(self, *args, **options):
        username = options['username']
        password = options['password']
        usuario, creado = User.objects.get_or_create(
            username=username, defaults={'is_staff': True, 'is_superuser': True}
        )
        usuario.set_password(password)
        usuario.is_staff = True
        usuario.is_superuser = True
        usuario.save()
        accion = 'creado' if creado else 'actualizado'
        self.stdout.write(self.style.SUCCESS(f'Usuario propietario "{username}" {accion} correctamente.'))
