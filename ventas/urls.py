from django.urls import path
from . import views

app_name = 'ventas'

urlpatterns = [
    # Cliente
    path('carrito/agregar/<int:producto_id>/', views.agregar_al_carrito, name='agregar_al_carrito'),
    path('carrito/quitar/<int:producto_id>/', views.quitar_del_carrito, name='quitar_del_carrito'),
    path('carrito/', views.ver_carrito, name='ver_carrito'),
    path('carrito/confirmar/', views.confirmar_compra, name='confirmar_compra'),
    path('carrito/sincronizar/', views.sincronizar_pedido, name='sincronizar_pedido'),
    path('carrito/gracias/<int:venta_id>/', views.gracias, name='gracias'),

    # Propietario
    path('propietario/ventas/', views.lista_ventas, name='lista_ventas'),
    path('propietario/ventas/<int:venta_id>/marcar-pagada/', views.marcar_pagada, name='marcar_pagada'),
]
