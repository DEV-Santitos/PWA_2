from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('productos.urls')),
    path('', include('usuarios.urls')),
    path('', include('ventas.urls')),
    path('', include('inventario.urls')),
    path('', include('dashboard.urls')),
    path('', include('core.urls')),
]

# Fotos de productos. Se sirven también con DEBUG=False (tienda pequeña, sin CDN).
# En hospedajes con disco temporal (Render gratis) las fotos subidas se pierden al reiniciar.
urlpatterns += [re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT})]
