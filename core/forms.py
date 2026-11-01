"""
FORMULARIOS WEB (con validaciones).
CRITERIO 3 (Rúbrica): validación de datos en formularios.
"""
from django import forms
from django.utils import timezone

from .models import (
    Activo, Categoria, Contratista, Mantenimiento, Obra, PlanMantenimiento,
)


class BootstrapMixin:
    """Agrega las clases CSS de Bootstrap a todos los campos y pone calendario en las fechas."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            w = campo.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs["class"] = "form-check-input"
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                w.attrs["class"] = "form-select"
            elif not isinstance(w, forms.HiddenInput):
                w.attrs["class"] = "form-control"
            if isinstance(campo, forms.DateField) and not isinstance(campo, forms.DateTimeField):
                campo.widget = forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d")


class ObraForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Obra
        fields = ["nombre", "direccion", "responsable", "activa"]


class CategoriaForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ["nombre", "descripcion"]


class ContratistaForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Contratista
        fields = ["rut", "razon_social", "nombre_contacto", "email", "telefono"]


class ActivoForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Activo
        fields = ["codigo", "nombre", "categoria", "marca", "modelo", "numero_serie", "estado",
                  "obra_actual", "horas_uso_total", "tarifa_diaria", "valor_reposicion",
                  "fecha_adquisicion", "motivo_baja", "observaciones"]
        widgets = {"observaciones": forms.Textarea(attrs={"rows": 2})}


class PlanMantenimientoForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = PlanMantenimiento
        fields = ["activo", "nombre", "cada_horas", "cada_dias", "horas_ultimo_mant",
                  "fecha_ultimo_mant", "activo_plan"]


class MantenimientoForm(BootstrapMixin, forms.ModelForm):
    """Para programar un mantenimiento (preventivo o correctivo) manualmente."""

    class Meta:
        model = Mantenimiento
        fields = ["activo", "tipo", "fecha_programada", "descripcion", "tecnico"]
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 2})}


class CampoFirmaMixin:
    """Valida que la firma venga del canvas (imagen PNG en base64)."""

    def clean_firma(self):
        firma = self.cleaned_data.get("firma", "")
        if not firma.startswith("data:image/png;base64,") or len(firma) < 300:
            raise forms.ValidationError("Debe dibujar la firma del responsable en el recuadro.")
        return firma


class EntregaForm(CampoFirmaMixin, BootstrapMixin, forms.Form):
    """Formulario de ENTREGA de herramienta con firma digital."""
    activo = forms.ModelChoiceField(
        queryset=Activo.objects.none(), label="Herramienta (solo disponibles)")
    contratista = forms.ModelChoiceField(queryset=Contratista.objects.all(), label="Contratista")
    obra = forms.ModelChoiceField(queryset=Obra.objects.filter(activa=True), label="Obra de destino")
    fecha_devolucion_estimada = forms.DateField(label="Fecha de devolución comprometida")
    nombre_firmante = forms.CharField(label="Nombre del responsable de obra que firma", max_length=120)
    observaciones = forms.CharField(label="Observaciones", required=False,
                                    widget=forms.Textarea(attrs={"rows": 2}))
    firma = forms.CharField(widget=forms.HiddenInput())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["activo"].queryset = Activo.objects.filter(estado=Activo.Estado.DISPONIBLE)

    def clean_fecha_devolucion_estimada(self):
        fecha = self.cleaned_data["fecha_devolucion_estimada"]
        if fecha < timezone.localdate():
            raise forms.ValidationError("La fecha no puede estar en el pasado.")
        return fecha


class DevolucionForm(CampoFirmaMixin, BootstrapMixin, forms.Form):
    """Formulario de DEVOLUCIÓN de herramienta con firma digital."""
    horas_uso = forms.DecimalField(label="Horas de uso durante el préstamo", min_value=0,
                                   max_digits=8, decimal_places=1, initial=0)
    nombre_firmante = forms.CharField(label="Nombre del responsable de obra que firma", max_length=120)
    observaciones = forms.CharField(label="Estado en que se devuelve / observaciones", required=False,
                                    widget=forms.Textarea(attrs={"rows": 2}))
    firma = forms.CharField(widget=forms.HiddenInput())


class CompletarMantenimientoForm(BootstrapMixin, forms.Form):
    descripcion = forms.CharField(label="Trabajo realizado", widget=forms.Textarea(attrs={"rows": 3}))
    tecnico = forms.CharField(label="Técnico / taller", max_length=100, required=False)
    costo = forms.DecimalField(label="Costo ($)", min_value=0, max_digits=12, decimal_places=0, initial=0)


class TrasladoForm(BootstrapMixin, forms.Form):
    obra_destino = forms.ModelChoiceField(queryset=Obra.objects.filter(activa=True), label="Bodega de destino")
    detalle = forms.CharField(label="Motivo del traslado", required=False, max_length=250)
