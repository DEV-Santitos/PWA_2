from django.urls import path
from . import views

app_name = 'inventario'

urlpatterns = [
    path('propietario/inventario/', views.corte_de_caja_view, name='corte_de_caja'),
    path('propietario/inventario/entrada/', views.registrar_entrada, name='registrar_entrada'),
]
