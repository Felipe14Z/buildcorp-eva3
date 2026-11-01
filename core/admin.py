"""
DJANGO ADMIN PERSONALIZADO.
CRITERIO 2 (Rúbrica): TODOS los modelos registrados, con filtros, búsquedas,
campos visuales (insignias de color, vista previa de firmas), acciones masivas
y plantillas (templates) personalizadas en /templates/admin/.
"""
from django.contrib import admin, messages
from django.utils.html import format_html

from . import services
from .models import (
    Activo, Alerta, Categoria, Contratista, Mantenimiento, MovimientoActivo,
    Obra, PlanMantenimiento, Prestamo,
)

# Personalización de los títulos del panel
admin.site.site_header = "BuildCorp · Administración de Activos"
admin.site.site_title = "BuildCorp Admin"
admin.site.index_title = "Panel de control de herramientas y maquinaria"

COLORES = {
    "DISPONIBLE": "#198754", "EN_USO": "#0d6efd", "MANTENIMIENTO": "#fd7e14", "BAJA": "#6c757d",
    "VIGENTE": "#0d6efd", "MOROSO": "#dc3545", "DEVUELTO": "#198754",
    "PROGRAMADO": "#fd7e14", "COMPLETADO": "#198754", "CANCELADO": "#6c757d",
}


def insignia(texto, clave):
    """Devuelve una etiqueta HTML de color para mostrar estados en las listas."""
    return format_html(
        '<span style="background:{};color:#fff;padding:3px 10px;border-radius:12px;'
        'font-weight:600;font-size:11px;">{}</span>', COLORES.get(clave, "#6c757d"), texto)


def vista_firma(data_url):
    """Muestra la firma digital (imagen) dentro del admin."""
    if not data_url:
        return "— sin firma —"
    return format_html('<img src="{}" style="max-width:320px;border:1px solid #ccc;background:#fff;">', data_url)


# ------------------------------------------------------------------ Inlines
class PlanMantenimientoInline(admin.TabularInline):
    model = PlanMantenimiento
    extra = 0


class MovimientoInline(admin.TabularInline):
    model = MovimientoActivo
    extra = 0
    can_delete = False
    readonly_fields = ("tipo", "obra_origen", "obra_destino", "usuario", "fecha", "detalle")

    def has_add_permission(self, request, obj=None):
        return False


# ------------------------------------------------------------------ Obra
@admin.register(Obra)
class ObraAdmin(admin.ModelAdmin):
    list_display = ("nombre", "direccion", "responsable", "activa", "cantidad_activos")
    list_filter = ("activa",)
    search_fields = ("nombre", "direccion", "responsable__username")

    @admin.display(description="Activos en bodega")
    def cantidad_activos(self, obj):
        return obj.activos.count()


# ------------------------------------------------------------------ Contratista
@admin.register(Contratista)
class ContratistaAdmin(admin.ModelAdmin):
    list_display = ("razon_social", "rut", "nombre_contacto", "telefono", "estado_bloqueo")
    list_filter = ("bloqueado", "bloqueo_automatico")
    search_fields = ("razon_social", "rut", "nombre_contacto", "email")
    actions = ["desbloquear"]

    @admin.display(description="Estado", ordering="bloqueado")
    def estado_bloqueo(self, obj):
        return insignia("BLOQUEADO", "MOROSO") if obj.bloqueado else insignia("HABILITADO", "DISPONIBLE")

    @admin.action(description="Desbloquear contratistas seleccionados")
    def desbloquear(self, request, queryset):
        for c in queryset:
            services.desbloquear_contratista(c)
        self.message_user(request, f"{queryset.count()} contratista(s) desbloqueado(s).", messages.SUCCESS)


# ------------------------------------------------------------------ Categoria
@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "descripcion")
    search_fields = ("nombre",)


# ------------------------------------------------------------------ Activo
@admin.register(Activo)
class ActivoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "categoria", "estado_color", "obra_actual",
                    "horas_uso_total", "tarifa_diaria")
    list_filter = ("estado", "categoria", "obra_actual")
    search_fields = ("codigo", "nombre", "marca", "modelo", "numero_serie")
    list_per_page = 25
    inlines = [PlanMantenimientoInline, MovimientoInline]
    actions = ["marcar_disponible", "dar_de_baja"]
    fieldsets = (
        ("Identificación", {"fields": ("codigo", "nombre", "categoria", "marca", "modelo", "numero_serie")}),
        ("Estado y ubicación", {"fields": ("estado", "obra_actual", "horas_uso_total")}),
        ("Valores", {"fields": ("tarifa_diaria", "valor_reposicion", "fecha_adquisicion")}),
        ("Baja y observaciones", {"fields": ("fecha_baja", "motivo_baja", "observaciones"), "classes": ("collapse",)}),
    )

    @admin.display(description="Estado", ordering="estado")
    def estado_color(self, obj):
        return insignia(obj.get_estado_display(), obj.estado)

    @admin.action(description="Marcar como Disponible")
    def marcar_disponible(self, request, queryset):
        queryset.exclude(estado=Activo.Estado.BAJA).update(estado=Activo.Estado.DISPONIBLE)

    @admin.action(description="Dar de baja (fuera de servicio)")
    def dar_de_baja(self, request, queryset):
        from django.utils import timezone
        queryset.update(estado=Activo.Estado.BAJA, fecha_baja=timezone.localdate(),
                        motivo_baja="Baja masiva desde el administrador")


# ------------------------------------------------------------------ Prestamo
@admin.register(Prestamo)
class PrestamoAdmin(admin.ModelAdmin):
    list_display = ("id", "activo", "contratista", "obra", "fecha_entrega",
                    "fecha_devolucion_estimada", "estado_color", "atraso", "costo_total")
    list_filter = ("estado", "obra", "fecha_entrega")
    search_fields = ("activo__codigo", "activo__nombre", "contratista__razon_social", "contratista__rut")
    date_hierarchy = "fecha_entrega"
    autocomplete_fields = ()
    exclude = ("firma_entrega", "firma_devolucion")      # el texto base64 es enorme: se muestra como imagen
    readonly_fields = ("firma_entrega_img", "firma_devolucion_img")
    actions = ["ejecutar_revision_morosidad"]

    @admin.display(description="Estado", ordering="estado")
    def estado_color(self, obj):
        return insignia(obj.get_estado_display(), obj.estado)

    @admin.display(description="Días de atraso")
    def atraso(self, obj):
        return obj.dias_atraso or "—"

    @admin.display(description="Firma de entrega")
    def firma_entrega_img(self, obj):
        return vista_firma(obj.firma_entrega)

    @admin.display(description="Firma de devolución")
    def firma_devolucion_img(self, obj):
        return vista_firma(obj.firma_devolucion)

    @admin.action(description="Revisar morosidad (alertas y bloqueos)")
    def ejecutar_revision_morosidad(self, request, queryset):
        n = services.revisar_morosidad()
        self.message_user(request, f"Revisión terminada: {n} préstamo(s) pasaron a moroso.", messages.INFO)


# ------------------------------------------------------------------ Movimiento
@admin.register(MovimientoActivo)
class MovimientoActivoAdmin(admin.ModelAdmin):
    list_display = ("fecha", "activo", "tipo", "obra_origen", "obra_destino", "usuario")
    list_filter = ("tipo", "obra_origen", "obra_destino")
    search_fields = ("activo__codigo", "activo__nombre", "detalle")
    date_hierarchy = "fecha"


# ------------------------------------------------------------------ Plan de mantenimiento
@admin.register(PlanMantenimiento)
class PlanMantenimientoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "activo", "cada_horas", "cada_dias", "horas_ultimo_mant",
                    "fecha_ultimo_mant", "activo_plan")
    list_filter = ("activo_plan",)
    search_fields = ("nombre", "activo__codigo", "activo__nombre")


# ------------------------------------------------------------------ Mantenimiento
@admin.register(Mantenimiento)
class MantenimientoAdmin(admin.ModelAdmin):
    list_display = ("activo", "tipo", "estado_color", "fecha_programada", "fecha_realizada", "tecnico", "costo")
    list_filter = ("estado", "tipo", "fecha_programada")
    search_fields = ("activo__codigo", "activo__nombre", "tecnico", "descripcion")
    date_hierarchy = "fecha_programada"

    @admin.display(description="Estado", ordering="estado")
    def estado_color(self, obj):
        return insignia(obj.get_estado_display(), obj.estado)


# ------------------------------------------------------------------ Alerta
@admin.register(Alerta)
class AlertaAdmin(admin.ModelAdmin):
    list_display = ("creada", "tipo", "mensaje", "contratista", "leida")
    list_filter = ("tipo", "leida")
    search_fields = ("mensaje", "contratista__razon_social")
    list_editable = ("leida",)
    date_hierarchy = "creada"
