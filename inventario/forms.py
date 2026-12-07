from django import forms


class RangoFechasForm(forms.Form):
    fecha_inicio = forms.DateField(widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))
    fecha_fin = forms.DateField(widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))


class EntradaInventarioForm(forms.ModelForm):
    class Meta:
        from .models import EntradaInventario
        model = EntradaInventario
        fields = ['producto', 'cantidad_empaques', 'costo_total', 'notas']
        widgets = {
            'producto': forms.Select(attrs={'class': 'form-select'}),
            'cantidad_empaques': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'costo_total': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'notas': forms.TextInput(attrs={'class': 'form-control'}),
        }
