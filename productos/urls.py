from django.urls import path
from . import views

app_name = 'productos'

urlpatterns = [
    # Cliente
    path('', views.catalogo, name='catalogo'),
    # Propietario
    path('propietario/productos/', views.lista_productos, name='lista'),
    path('propietario/productos/nuevo/', views.crear_producto, name='crear'),
    path('propietario/productos/<int:pk>/editar/', views.editar_producto, name='editar'),
    path('propietario/productos/<int:pk>/eliminar/', views.eliminar_producto, name='eliminar'),
]
