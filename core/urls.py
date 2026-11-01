"""Rutas de la interfaz web."""
from django.contrib.auth import views as auth_views
from django.urls import path

from . import views as v

urlpatterns = [
    # --- Autenticación (login / logout con sesión)
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    path("", v.DashboardView.as_view(), name="dashboard"),

    # --- Activos: hoja de vida y traslados
    path("activos/<int:pk>/", v.ActivoDetalleView.as_view(), name="activo_detalle"),
    path("activos/<int:pk>/trasladar/", v.TrasladoView.as_view(), name="activo_trasladar"),

    # --- Préstamos (entrega / devolución con firma)
    path("prestamos/", v.PrestamoListaView.as_view(), name="prestamo_lista"),
    path("prestamos/entregar/", v.EntregarView.as_view(), name="prestamo_entregar"),
    path("prestamos/<int:pk>/", v.PrestamoDetalleView.as_view(), name="prestamo_detalle"),
    path("prestamos/<int:pk>/devolver/", v.DevolverView.as_view(), name="prestamo_devolver"),

    # --- Contratistas: desbloqueo manual
    path("contratistas/<int:pk>/desbloquear/", v.DesbloquearContratistaView.as_view(), name="contratista_desbloquear"),

    # --- Mantenimientos
    path("mantenimientos/", v.MantenimientoListaView.as_view(), name="mantenimiento_lista"),
    path("mantenimientos/nuevo/", v.MantenimientoCrearView.as_view(), name="mantenimiento_crear"),
    path("mantenimientos/<int:pk>/completar/", v.MantenimientoCompletarView.as_view(), name="mantenimiento_completar"),
    path("mantenimientos/revisar/", v.RevisarMantenimientosView.as_view(), name="mantenimiento_revisar"),

    # --- Alertas
    path("alertas/", v.AlertaListaView.as_view(), name="alerta_lista"),
    path("alertas/leer/", v.AlertaLeerView.as_view(), name="alerta_leer_todas"),
    path("alertas/<int:pk>/leer/", v.AlertaLeerView.as_view(), name="alerta_leer"),
]

# --- CRUD completo (listar / crear / editar / eliminar) de cada entidad
for nombre, vistas in v.CRUDS.items():
    urlpatterns += [
        path(f"{nombre}s/", vistas["lista"].as_view(), name=f"{nombre}_lista"),
        path(f"{nombre}s/nuevo/", vistas["crear"].as_view(), name=f"{nombre}_crear"),
        path(f"{nombre}s/<int:pk>/editar/", vistas["editar"].as_view(), name=f"{nombre}_editar"),
        path(f"{nombre}s/<int:pk>/eliminar/", vistas["eliminar"].as_view(), name=f"{nombre}_eliminar"),
    ]
