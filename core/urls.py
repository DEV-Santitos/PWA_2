from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('propietario/exportar-bd/', views.exportar_bd, name='exportar_bd'),

    # PWA
    path('manifest.webmanifest', views.manifest, name='manifest'),
    path('sw.js', views.service_worker, name='service_worker'),
    path('sin-conexion/', views.offline, name='offline'),
    path('api/csrf/', views.csrf, name='csrf'),
    path('api/catalogo/', views.api_catalogo, name='api_catalogo'),
    path('api/push/clave/', views.push_clave, name='push_clave'),
    path('api/push/suscribir/', views.push_suscribir, name='push_suscribir'),
    path('api/push/cancelar/', views.push_cancelar, name='push_cancelar'),
]
