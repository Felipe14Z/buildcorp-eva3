"""Filtros y etiquetas propias usadas por las plantillas HTML y el Admin."""
from django import template
from django.utils.html import format_html

from core.models import Activo, Alerta, Contratista, Prestamo

register = template.Library()

COLORES = {
    "DISPONIBLE": "success", "EN_USO": "primary", "MANTENIMIENTO": "warning", "BAJA": "secondary",
    "VIGENTE": "primary", "MOROSO": "danger", "DEVUELTO": "success",
    "PROGRAMADO": "warning", "COMPLETADO": "success", "CANCELADO": "secondary",
}


@register.filter
def celda(objeto, nombre):
    """Obtiene el valor de un campo para mostrarlo en las tablas genéricas (con insignias de color)."""
    valor = getattr(objeto, nombre, "")
    if callable(valor):
        valor = valor()
    if nombre == "estado":
        return format_html('<span class="badge text-bg-{}">{}</span>',
                           COLORES.get(valor, "secondary"), getattr(objeto, "get_estado_display")())
    display = getattr(objeto, f"get_{nombre}_display", None)
    if display:
        return display()
    if isinstance(valor, bool):
        return format_html('<span class="badge text-bg-{}">{}</span>',
                           "danger" if (nombre == "bloqueado" and valor) else ("success" if valor else "secondary"),
                           "Sí" if valor else "No")
    return "" if valor is None else valor


@register.simple_tag
def resumen_inventario():
    """Indicadores que aparecen en la portada del Django Admin."""
    return {
        "disponibles": Activo.objects.filter(estado=Activo.Estado.DISPONIBLE).count(),
        "en_uso": Activo.objects.filter(estado=Activo.Estado.EN_USO).count(),
        "mantenimiento": Activo.objects.filter(estado=Activo.Estado.MANTENIMIENTO).count(),
        "baja": Activo.objects.filter(estado=Activo.Estado.BAJA).count(),
        "morosos": Prestamo.objects.filter(estado=Prestamo.Estado.MOROSO).count(),
        "bloqueados": Contratista.objects.filter(bloqueado=True).count(),
        "alertas": Alerta.objects.filter(leida=False).count(),
    }
