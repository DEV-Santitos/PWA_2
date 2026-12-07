from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from usuarios.decorators import propietario_required
from .models import Producto
from .forms import ProductoForm


def catalogo(request):
    """Página principal del CLIENTE: todos los productos con foto, nombre,
    precio, existencia y estatus."""
    productos = Producto.objects.exclude(estatus=Producto.Estatus.DESCONTINUADO)
    return render(request, 'productos/catalogo.html', {'productos': productos})


@propietario_required
def lista_productos(request):
    productos = Producto.objects.all()
    return render(request, 'productos/lista_productos.html', {'productos': productos})


@propietario_required
def crear_producto(request):
    form = ProductoForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Producto registrado correctamente.')
        return redirect('productos:lista')
    return render(request, 'productos/form_producto.html', {'form': form, 'titulo': 'Nuevo producto'})


@propietario_required
def editar_producto(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    form = ProductoForm(request.POST or None, request.FILES or None, instance=producto)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Producto actualizado.')
        return redirect('productos:lista')
    return render(request, 'productos/form_producto.html', {'form': form, 'titulo': f'Editar {producto.nombre}'})


@propietario_required
def eliminar_producto(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    if request.method == 'POST':
        producto.delete()
        messages.success(request, 'Producto eliminado.')
        return redirect('productos:lista')
    return render(request, 'productos/confirmar_eliminar.html', {'producto': producto})
