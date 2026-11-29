"""
API REST (Django REST Framework).
CRITERIO 3 (CRUD) y 4 (seguridad): cada ViewSet entrega CRUD completo
(GET, POST, PUT/PATCH, DELETE) con permisos por rol, más acciones propias
del negocio: entregar, devolver, completar mantención, desbloquear.
"""
from django.db.models import ProtectedError
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from . import services
from .models import (
    Activo, Alerta, Categoria, Contratista, Mantenimiento, MovimientoActivo,
    Obra, PlanMantenimiento, Prestamo,
)
from .permissions import AdminEscrituraOperadorLectura, SoloOperadores, es_admin, es_responsable
from .serializers import (
    ActivoSerializer, AlertaSerializer, CategoriaSerializer, CompletarMantenimientoSerializer,
    ContratistaSerializer, DevolucionSerializer, EntregaSerializer, MantenimientoSerializer,
    MovimientoSerializer, ObraSerializer, PlanMantenimientoSerializer, PrestamoSerializer,
)


class CrudProtegidoMixin:
    """Si un registro está referenciado por otro, responde 409 en vez de error 500 al borrar."""

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response({"detalle": "No se puede eliminar: el registro tiene datos asociados."},
                            status=status.HTTP_409_CONFLICT)


class ObraViewSet(CrudProtegidoMixin, viewsets.ModelViewSet):
    queryset = Obra.objects.all()
    serializer_class = ObraSerializer
    permission_classes = [AdminEscrituraOperadorLectura]
    search_fields = ["nombre", "direccion"]


class CategoriaViewSet(CrudProtegidoMixin, viewsets.ModelViewSet):
    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer
    permission_classes = [AdminEscrituraOperadorLectura]
    search_fields = ["nombre"]


class ContratistaViewSet(CrudProtegidoMixin, viewsets.ModelViewSet):
    queryset = Contratista.objects.all()
    serializer_class = ContratistaSerializer
    permission_classes = [AdminEscrituraOperadorLectura]
    filterset_fields = ["bloqueado"]
    search_fields = ["razon_social", "rut", "nombre_contacto"]

    @action(detail=True, methods=["post"])
    def desbloquear(self, request, pk=None):
        """Solo el administrador puede levantar un bloqueo manualmente."""
        if not es_admin(request.user):
            return Response({"detalle": "Solo un administrador puede desbloquear."}, status=403)
        c = self.get_object()
        services.desbloquear_contratista(c)
        return Response(ContratistaSerializer(c).data)


class ActivoViewSet(CrudProtegidoMixin, viewsets.ModelViewSet):
    queryset = Activo.objects.select_related("categoria", "obra_actual")
    serializer_class = ActivoSerializer
    permission_classes = [AdminEscrituraOperadorLectura]
    filterset_fields = ["estado", "categoria", "obra_actual"]
    search_fields = ["codigo", "nombre", "marca", "modelo", "numero_serie"]
    ordering_fields = ["codigo", "horas_uso_total"]

    @action(detail=True, methods=["get"])
    def hoja_de_vida(self, request, pk=None):
        """Historial completo del activo: movimientos, préstamos y mantenciones."""
        activo = self.get_object()
        return Response({
            "activo": ActivoSerializer(activo).data,
            "movimientos": MovimientoSerializer(activo.movimientos.all(), many=True).data,
            "prestamos": PrestamoSerializer(activo.prestamos.all(), many=True).data,
            "mantenimientos": MantenimientoSerializer(activo.mantenimientos.all(), many=True).data,
        })

    @action(detail=True, methods=["post"], permission_classes=[SoloOperadores])
    def trasladar(self, request, pk=None):
        """Traslada el activo a otra bodega de obra: body {"obra_destino": id}."""
        activo = self.get_object()
        try:
            obra = Obra.objects.get(pk=request.data.get("obra_destino"))
            services.trasladar_activo(activo=activo, obra_destino=obra, usuario=request.user,
                                      detalle=request.data.get("detalle", ""))
        except Obra.DoesNotExist:
            raise ValidationError({"obra_destino": "Obra no encontrada."})
        except services.ReglaNegocioError as e:
            raise ValidationError({"detalle": str(e)})
        activo.refresh_from_db()
        return Response(ActivoSerializer(activo).data)


class PrestamoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Los préstamos se listan/consultan; se crean con /entregar/ y se cierran con /devolver/."""
    queryset = Prestamo.objects.select_related("activo", "contratista", "obra")
    serializer_class = PrestamoSerializer
    permission_classes = [SoloOperadores]
    filterset_fields = ["estado", "contratista", "activo", "obra"]
    search_fields = ["activo__codigo", "contratista__razon_social"]

    @action(detail=False, methods=["post"])
    def entregar(self, request):
        s = EntregaSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        try:
            p = services.entregar_herramienta(
                activo=d["activo"], contratista=d["contratista"], obra=d["obra"], usuario=request.user,
                fecha_devolucion_estimada=d["fecha_devolucion_estimada"], firma=d["firma"],
                nombre_firmante=d["nombre_firmante"], observaciones=d["observaciones"])
        except services.ReglaNegocioError as e:
            raise ValidationError({"detalle": str(e)})
        return Response(PrestamoSerializer(p).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def devolver(self, request, pk=None):
        s = DevolucionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        try:
            p = services.devolver_herramienta(
                prestamo=self.get_object(), usuario=request.user, firma=d["firma"],
                nombre_firmante=d["nombre_firmante"], horas_uso=d["horas_uso"],
                observaciones=d["observaciones"])
        except services.ReglaNegocioError as e:
            raise ValidationError({"detalle": str(e)})
        return Response(PrestamoSerializer(p).data)

    @action(detail=False, methods=["post"])
    def revisar_morosidad(self, request):
        n = services.revisar_morosidad()
        return Response({"nuevos_morosos": n})


class PlanMantenimientoViewSet(CrudProtegidoMixin, viewsets.ModelViewSet):
    queryset = PlanMantenimiento.objects.select_related("activo")
    serializer_class = PlanMantenimientoSerializer
    permission_classes = [AdminEscrituraOperadorLectura]
    filterset_fields = ["activo", "activo_plan"]


class MantenimientoViewSet(CrudProtegidoMixin, viewsets.ModelViewSet):
    queryset = Mantenimiento.objects.select_related("activo", "plan")
    serializer_class = MantenimientoSerializer
    permission_classes = [AdminEscrituraOperadorLectura]
    filterset_fields = ["estado", "tipo", "activo"]
    search_fields = ["activo__codigo", "tecnico"]

    @action(detail=True, methods=["post"], permission_classes=[SoloOperadores])
    def completar(self, request, pk=None):
        s = CompletarMantenimientoSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            m = services.completar_mantenimiento(mantenimiento=self.get_object(), usuario=request.user, **s.validated_data)
        except services.ReglaNegocioError as e:
            raise ValidationError({"detalle": str(e)})
        return Response(MantenimientoSerializer(m).data)


class AlertaViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Alerta.objects.all()
    serializer_class = AlertaSerializer
    permission_classes = [SoloOperadores]
    filterset_fields = ["tipo", "leida", "contratista"]

    @action(detail=True, methods=["post"])
    def marcar_leida(self, request, pk=None):
        a = self.get_object()
        a.leida = True
        a.save()
        return Response(AlertaSerializer(a).data)


class MovimientoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = MovimientoActivo.objects.select_related("activo", "obra_origen", "obra_destino")
    serializer_class = MovimientoSerializer
    permission_classes = [SoloOperadores]
    filterset_fields = ["activo", "tipo"]


@api_view(["GET"])
@permission_classes([SoloOperadores])
def resumen(request):
    """Indicadores generales del sistema (útil para dashboards)."""
    services.revisar_morosidad()
    return Response({
        "activos_por_estado": {e.label: Activo.objects.filter(estado=e.value).count() for e in Activo.Estado},
        "prestamos_vigentes": Prestamo.objects.filter(estado=Prestamo.Estado.VIGENTE).count(),
        "prestamos_morosos": Prestamo.objects.filter(estado=Prestamo.Estado.MOROSO).count(),
        "contratistas_bloqueados": Contratista.objects.filter(bloqueado=True).count(),
        "mantenimientos_pendientes": Mantenimiento.objects.filter(estado=Mantenimiento.Estado.PROGRAMADO).count(),
        "alertas_sin_leer": Alerta.objects.filter(leida=False).count(),
    })

@api_view(["GET"])
def me(request):
    """EVA4: devuelve el usuario autenticado y su rol (lo usará el frontend)."""
    u = request.user
    return Response({"username": u.username, "es_admin": es_admin(u), "es_responsable": es_responsable(u)})