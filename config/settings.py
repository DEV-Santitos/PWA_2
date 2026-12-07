"""
Configuración del proyecto - Sistema de Gestión de Venta de Dulces
"""
import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    'SECRET_KEY',
    'django-insecure-CAMBIAR-ESTA-KEY-EN-PRODUCCION-usa-una-variable-de-entorno'
)

DEBUG = os.environ.get('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
# Render agrega su propio dominio automáticamente
RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

# Un host que empieza con "." (p. ej. ".onrender.com") se declara como comodín: https://*.onrender.com
CSRF_TRUSTED_ORIGINS = [
    (f'https://*{h}' if h.startswith('.') else f'https://{h}')
    for h in ALLOWED_HOSTS if h not in ('localhost', '127.0.0.1')
]

if not DEBUG:
    # Detrás del proxy de Render el tráfico llega como HTTP; este encabezado indica que el original era HTTPS.
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',

    # Apps del proyecto
    'usuarios',
    'productos',
    'inventario',
    'ventas',
    'dashboard',
    'core',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.carrito_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Con DATABASE_URL (Render Postgres) se usa esa base; sin ella, SQLite local.
DATABASES = {
    'default': dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'es-mx'
TIME_ZONE = 'America/Mexico_City'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
# (STATICFILES_STORAGE se eliminó en Django 5.1: ahora va en STORAGES.)
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
}

MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# --- PWA ---
# Súbelo (o cámbialo por variable de entorno) cuando cambies archivos estáticos
# cacheados por el service worker, para que los navegadores renueven su caché.
PWA_VERSION = os.environ.get('PWA_VERSION', '2')

# Notificaciones push (Web Push / VAPID). Genera las claves con:
#   python manage.py generar_vapid
# Sin claves el push queda desactivado y el resto de la app funciona igual.
VAPID_PUBLIC_KEY = os.environ.get('VAPID_PUBLIC_KEY', '')
VAPID_PRIVATE_KEY = os.environ.get('VAPID_PRIVATE_KEY', '')
VAPID_CONTACT = os.environ.get('VAPID_CONTACT', 'mailto:admin@example.com')

# --- Config del negocio ---
# Umbral (%) bajo el cual se sugiere reponer un producto (Módulo "Sugerido")
UMBRAL_SUGERIDO_COMPRA = int(os.environ.get('UMBRAL_SUGERIDO_COMPRA', 20))

LOGIN_URL = 'usuarios:login_propietario'
LOGIN_REDIRECT_URL = 'dashboard:index'
LOGOUT_REDIRECT_URL = 'productos:catalogo'
