from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = 'usuarios'

urlpatterns = [
    path('propietario/login/', views.login_propietario, name='login_propietario'),
    path('propietario/logout/', auth_views.LogoutView.as_view(), name='logout_propietario'),
]
