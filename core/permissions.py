"""
ROLES Y PERMISOS.
CRITERIO 4 (Rúbrica): seguridad adecuada a los roles del caso.

Roles (Grupos de Django):
  - Administrador ........ puede todo (crear, editar, eliminar, desbloquear).
  - Responsable de Obra .. puede consultar y operar (entregas, devoluciones, mantenciones).
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission

GRUPO_ADMIN = "Administrador"
GRUPO_RESPONSABLE = "Responsable de Obra"


def es_admin(user):
    return bool(user and user.is_authenticated and (
        user.is_superuser or user.groups.filter(name=GRUPO_ADMIN).exists()))


def es_responsable(user):
    return bool(user and user.is_authenticated and user.groups.filter(name=GRUPO_RESPONSABLE).exists())


def puede_operar(user):
    """Admin o Responsable de obra."""
    return es_admin(user) or es_responsable(user)


# ---------------------------- Permisos para la API REST (DRF)
class AdminEscrituraOperadorLectura(BasePermission):
    """Lectura: admin y responsables. Escritura (POST/PUT/DELETE): solo administradores."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return puede_operar(request.user)
        return es_admin(request.user)


class SoloOperadores(BasePermission):
    """Admin o responsable de obra (para entregar, devolver, completar mantención)."""

    def has_permission(self, request, view):
        return puede_operar(request.user)
