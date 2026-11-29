"""Rutas de la API REST: /api/..."""
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView  # EVA4: JWT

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
    path("token/", obtain_auth_token, name="api_token"),  # POST usuario/clave -> token simple

    # EVA4: autenticación JWT
    path("auth/login/", TokenObtainPairView.as_view(), name="jwt_login"),   # usuario+clave -> access y refresh
    path("auth/refresh/", TokenRefreshView.as_view(), name="jwt_refresh"),  # refresh -> nuevo access
    path("auth/me/", v.me, name="auth_me"),                                 # quién soy y qué rol tengo

    path("resumen/", v.resumen, name="api_resumen"),
    path("", include(router.urls)),
]