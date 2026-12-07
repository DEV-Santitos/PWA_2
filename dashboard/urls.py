from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('propietario/dashboard/', views.index, name='index'),
    path('propietario/dashboard/data/', views.grafica_data, name='grafica_data'),
]
