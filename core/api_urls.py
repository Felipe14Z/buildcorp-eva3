"""Rutas de la API REST: /api/..."""
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from . import api_views as v

router = DefaultRouter()
router.register("obras", v.ObraViewSet)
router.register("categorias", v.CategoriaViewSet)
router.register("contratistas", v.ContratistaViewSet)
router.register("activos", v.ActivoViewSet)
router.register("prestamos", v.PrestamoViewSet)
router.register("planes-mantenimiento", v.PlanMantenimientoViewSet)
router.register("mantenimientos", v.MantenimientoViewSet)
router.register("alertas", v.AlertaViewSet)
router.register("movimientos", v.MovimientoViewSet)

urlpatterns = [
    path("token/", obtain_auth_token, name="api_token"),  # POST usuario/clave -> token
    path("resumen/", v.resumen, name="api_resumen"),
    path("", include(router.urls)),
]
