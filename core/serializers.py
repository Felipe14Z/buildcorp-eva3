"""
SERIALIZADORES (convierten modelos <-> JSON para la API REST).
CRITERIO 3 y 4: validación de datos de entrada en la API.
"""
from rest_framework import serializers

from .models import (
    Activo, Alerta, Categoria, Contratista, Mantenimiento, MovimientoActivo,
    Obra, PlanMantenimiento, Prestamo,
)


class ObraSerializer(serializers.ModelSerializer):
    class Meta:
        model = Obra
        fields = "__all__"


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = "__all__"


class ContratistaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contratista
        fields = "__all__"
        # El bloqueo solo lo controlan las reglas del sistema o el administrador (acción desbloquear)
        read_only_fields = ("bloqueado", "bloqueo_automatico", "motivo_bloqueo", "fecha_bloqueo")


class ActivoSerializer(serializers.ModelSerializer):
    estado_display = serializers.CharField(source="get_estado_display", read_only=True)
    categoria_nombre = serializers.CharField(source="categoria.nombre", read_only=True)

    class Meta:
        model = Activo
        fields = "__all__"

    def validate(self, datos):
        # Misma regla del modelo: una baja exige motivo
        estado = datos.get("estado", getattr(self.instance, "estado", None))
        motivo = datos.get("motivo_baja", getattr(self.instance, "motivo_baja", ""))
        if estado == Activo.Estado.BAJA and not motivo:
            raise serializers.ValidationError({"motivo_baja": "Debe indicar el motivo de la baja."})
        return datos


class PrestamoSerializer(serializers.ModelSerializer):
    """Solo lectura: los préstamos se crean con /entregar/ y se cierran con /devolver/."""
    dias_atraso = serializers.IntegerField(read_only=True)
    activo_codigo = serializers.CharField(source="activo.codigo", read_only=True)
    contratista_nombre = serializers.CharField(source="contratista.razon_social", read_only=True)

    class Meta:
        model = Prestamo
        exclude = ("firma_entrega", "firma_devolucion")   # base64 pesado; se ve en el detalle web/admin
        read_only_fields = [f.name for f in Prestamo._meta.fields]


class EntregaSerializer(serializers.Serializer):
    """Datos de entrada para entregar una herramienta."""
    activo = serializers.PrimaryKeyRelatedField(queryset=Activo.objects.all())
    contratista = serializers.PrimaryKeyRelatedField(queryset=Contratista.objects.all())
    obra = serializers.PrimaryKeyRelatedField(queryset=Obra.objects.all())
    fecha_devolucion_estimada = serializers.DateField()
    nombre_firmante = serializers.CharField(max_length=120)
    firma = serializers.CharField(help_text="Imagen PNG en base64: data:image/png;base64,....")
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")


class DevolucionSerializer(serializers.Serializer):
    """Datos de entrada para registrar la devolución."""
    horas_uso = serializers.DecimalField(max_digits=8, decimal_places=1, min_value=0)
    nombre_firmante = serializers.CharField(max_length=120)
    firma = serializers.CharField()
    observaciones = serializers.CharField(required=False, allow_blank=True, default="")


class MovimientoSerializer(serializers.ModelSerializer):
    class Meta:
        model = MovimientoActivo
        fields = "__all__"


class PlanMantenimientoSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanMantenimiento
        fields = "__all__"

    def validate(self, datos):
        horas = datos.get("cada_horas", getattr(self.instance, "cada_horas", None))
        dias = datos.get("cada_dias", getattr(self.instance, "cada_dias", None))
        if not horas and not dias:
            raise serializers.ValidationError("Debe definir 'cada_horas' o 'cada_dias'.")
        return datos


class MantenimientoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Mantenimiento
        fields = "__all__"


class CompletarMantenimientoSerializer(serializers.Serializer):
    descripcion = serializers.CharField(required=False, allow_blank=True, default="")
    costo = serializers.DecimalField(max_digits=12, decimal_places=0, min_value=0, default=0)
    tecnico = serializers.CharField(required=False, allow_blank=True, default="")


class AlertaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Alerta
        fields = "__all__"
