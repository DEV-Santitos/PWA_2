from django import forms
from .models import Producto


class ProductoForm(forms.ModelForm):
    class Meta:
        model = Producto
        fields = [
            'nombre', 'foto', 'tipo_empaque', 'piezas_por_empaque',
            'cantidad_piezas', 'precio_compra_empaque', 'precio_venta_pieza',
            'estatus',
        ]
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'foto': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'tipo_empaque': forms.Select(attrs={'class': 'form-select'}),
            'piezas_por_empaque': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'cantidad_piezas': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'precio_compra_empaque': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'precio_venta_pieza': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'estatus': forms.Select(attrs={'class': 'form-select'}),
        }
        help_texts = {
            'cantidad_piezas': 'Cantidad TOTAL en piezas individuales (el sistema la convierte a Cajas/Bolsas/Estuches sola).',
        }
