"""
VISTAS WEB (interfaz con templates HTML).
CRITERIO 3 (CRUD) y 4 (seguridad): todas las vistas exigen login y rol.
"""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import (
    CreateView, DeleteView, DetailView, FormView, ListView, TemplateView, UpdateView, View,
)

from . import services
from .forms import (
    ActivoForm, CategoriaForm, CompletarMantenimientoForm, ContratistaForm, DevolucionForm,
    EntregaForm, MantenimientoForm, ObraForm, PlanMantenimientoForm, TrasladoForm,
)
from .models import (
    Activo, Alerta, Categoria, Contratista, Mantenimiento, Obra, PlanMantenimiento, Prestamo,
)
from .permissions import es_admin, puede_operar


# ------------------------------------------------------------------ Control de acceso por rol
class OperadorMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Admin o Responsable de Obra."""

    def test_func(self):
        return puede_operar(self.request.user)

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            messages.error(self.request, "No tiene permisos para acceder a esa sección.")
            return redirect("dashboard")
        return super().handle_no_permission()


class AdminMixin(OperadorMixin):
    """Solo Administrador."""

    def test_func(self):
        return es_admin(self.request.user)


# ------------------------------------------------------------------ Dashboard
class DashboardView(OperadorMixin, TemplateView):
    template_name = "core/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        services.revisar_morosidad()      # mantiene al día morosidad, alertas y bloqueos
        ctx["estados"] = [(e.label, Activo.objects.filter(estado=e.value).count(), e.value)
                          for e in Activo.Estado]
        ctx["total_activos"] = Activo.objects.count()
        ctx["vigentes"] = Prestamo.objects.filter(estado=Prestamo.Estado.VIGENTE).count()
        ctx["morosos"] = Prestamo.objects.filter(estado=Prestamo.Estado.MOROSO).select_related("activo", "contratista")
        ctx["bloqueados"] = Contratista.objects.filter(bloqueado=True)
        ctx["mantenciones"] = Mantenimiento.objects.filter(
            estado=Mantenimiento.Estado.PROGRAMADO).select_related("activo")[:8]
        ctx["alertas"] = Alerta.objects.filter(leida=False)[:6]
        return ctx


# ------------------------------------------------------------------ CRUD genérico
class CrudBase:
    """Datos comunes que usan las plantillas genéricas de lista/formulario/eliminar."""
    model = None
    titulo = ""
    url_base = ""
    columnas = []          # [(etiqueta, nombre_campo), ...]
    buscar = []            # campos donde busca el cuadro de búsqueda
    select_related = []

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(titulo=self.titulo, url_base=self.url_base, columnas=self.columnas)
        return ctx


class ListaGenerica(CrudBase, OperadorMixin, ListView):
    template_name = "core/crud_lista.html"
    paginate_by = 15
    filtro_estado = False

    def get_queryset(self):
        qs = self.model.objects.all()
        if self.select_related:
            qs = qs.select_related(*self.select_related)
        q = self.request.GET.get("q", "").strip()
        if q and self.buscar:
            cond = Q()
            for campo in self.buscar:
                cond |= Q(**{f"{campo}__icontains": q})
            qs = qs.filter(cond)
        estado = self.request.GET.get("estado", "")
        if estado and self.filtro_estado:
            qs = qs.filter(estado=estado)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["q"] = self.request.GET.get("q", "")
        ctx["estado_sel"] = self.request.GET.get("estado", "")
        if self.filtro_estado:
            ctx["opciones_estado"] = self.model._meta.get_field("estado").choices
        ctx["tiene_detalle"] = hasattr(self, "detalle_url")
        return ctx


class CrearGenerica(CrudBase, AdminMixin, SuccessMessageMixin, CreateView):
    template_name = "core/crud_form.html"
    success_message = "Registro creado correctamente."

    def get_success_url(self):
        return reverse(f"{self.url_base}_lista")


class EditarGenerica(CrudBase, AdminMixin, SuccessMessageMixin, UpdateView):
    template_name = "core/crud_form.html"
    success_message = "Registro actualizado correctamente."

    def get_success_url(self):
        return reverse(f"{self.url_base}_lista")


class EliminarGenerica(CrudBase, AdminMixin, DeleteView):
    template_name = "core/crud_confirmar_eliminar.html"

    def get_success_url(self):
        return reverse(f"{self.url_base}_lista")

    def form_valid(self, form):
        try:
            resp = super().form_valid(form)
            messages.success(self.request, "Registro eliminado.")
            return resp
        except ProtectedError:
            messages.error(self.request, "No se puede eliminar: el registro tiene datos asociados.")
            return redirect(self.get_success_url())


def crear_crud(model, form, titulo, url_base, columnas, buscar=(), select_related=(), filtro_estado=False):
    """Fabrica las 4 vistas (listar, crear, editar, eliminar) de un modelo."""
    base = dict(model=model, titulo=titulo, url_base=url_base, columnas=columnas,
                select_related=list(select_related))
    return {
        "lista": type(f"Lista{model.__name__}", (ListaGenerica,),
                      {**base, "buscar": list(buscar), "filtro_estado": filtro_estado}),
        "crear": type(f"Crear{model.__name__}", (CrearGenerica,), {**base, "form_class": form}),
        "editar": type(f"Editar{model.__name__}", (EditarGenerica,), {**base, "form_class": form}),
        "eliminar": type(f"Eliminar{model.__name__}", (EliminarGenerica,), base),
    }


# Un CRUD completo por cada entidad del caso
CRUDS = {
    "obra": crear_crud(Obra, ObraForm, "Obras / Bodegas", "obra",
                       [("Nombre", "nombre"), ("Dirección", "direccion"), ("Responsable", "responsable"), ("Activa", "activa")],
                       buscar=["nombre", "direccion"], select_related=["responsable"]),
    "categoria": crear_crud(Categoria, CategoriaForm, "Categorías", "categoria",
                            [("Nombre", "nombre"), ("Descripción", "descripcion")], buscar=["nombre"]),
    "contratista": crear_crud(Contratista, ContratistaForm, "Contratistas", "contratista",
                              [("RUT", "rut"), ("Razón social", "razon_social"), ("Contacto", "nombre_contacto"),
                               ("Teléfono", "telefono"), ("Bloqueado", "bloqueado")],
                              buscar=["rut", "razon_social", "nombre_contacto"]),
    "activo": crear_crud(Activo, ActivoForm, "Catálogo de activos", "activo",
                         [("Código", "codigo"), ("Nombre", "nombre"), ("Categoría", "categoria"),
                          ("Estado", "estado"), ("Bodega/Obra", "obra_actual"), ("Horas uso", "horas_uso_total")],
                         buscar=["codigo", "nombre", "marca", "modelo", "numero_serie"],
                         select_related=["categoria", "obra_actual"], filtro_estado=True),
    "plan": crear_crud(PlanMantenimiento, PlanMantenimientoForm, "Planes de mantenimiento preventivo", "plan",
                       [("Activo", "activo"), ("Plan", "nombre"), ("Cada (horas)", "cada_horas"),
                        ("Cada (días)", "cada_dias"), ("Vigente", "activo_plan")],
                       buscar=["activo__codigo", "activo__nombre", "nombre"], select_related=["activo"]),
}
# El catálogo de activos tiene página de detalle (hoja de vida)
CRUDS["activo"]["lista"].detalle_url = True


# ------------------------------------------------------------------ Hoja de vida del activo
class ActivoDetalleView(OperadorMixin, DetailView):
    model = Activo
    template_name = "core/activo_detalle.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        a = self.object
        ctx["movimientos"] = a.movimientos.select_related("obra_origen", "obra_destino", "usuario")[:30]
        ctx["prestamos"] = a.prestamos.select_related("contratista", "obra")[:15]
        ctx["mantenimientos"] = a.mantenimientos.all()[:15]
        ctx["planes"] = a.planes.all()
        return ctx


class TrasladoView(OperadorMixin, FormView):
    template_name = "core/traslado.html"
    form_class = TrasladoForm

    def dispatch(self, request, *args, **kwargs):
        self.activo = get_object_or_404(Activo, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["activo"] = self.activo
        return ctx

    def form_valid(self, form):
        try:
            services.trasladar_activo(activo=self.activo, obra_destino=form.cleaned_data["obra_destino"],
                                      usuario=self.request.user, detalle=form.cleaned_data["detalle"])
        except services.ReglaNegocioError as e:
            form.add_error(None, str(e))
            return self.form_invalid(form)
        messages.success(self.request, "Activo trasladado correctamente.")
        return redirect("activo_detalle", pk=self.activo.pk)


# ------------------------------------------------------------------ Préstamos
class PrestamoListaView(OperadorMixin, ListView):
    model = Prestamo
    template_name = "core/prestamo_lista.html"
    paginate_by = 15

    def get_queryset(self):
        services.revisar_morosidad()
        qs = Prestamo.objects.select_related("activo", "contratista", "obra")
        estado = self.request.GET.get("estado", "")
        q = self.request.GET.get("q", "").strip()
        if estado:
            qs = qs.filter(estado=estado)
        if q:
            qs = qs.filter(Q(activo__codigo__icontains=q) | Q(activo__nombre__icontains=q)
                           | Q(contratista__razon_social__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(q=self.request.GET.get("q", ""), estado_sel=self.request.GET.get("estado", ""),
                   opciones_estado=Prestamo.Estado.choices)
        return ctx


class PrestamoDetalleView(OperadorMixin, DetailView):
    model = Prestamo
    template_name = "core/prestamo_detalle.html"


class EntregarView(OperadorMixin, FormView):
    """Entrega de herramienta con firma digital."""
    template_name = "core/prestamo_entregar.html"
    form_class = EntregaForm

    def get_initial(self):
        return {"activo": self.request.GET.get("activo")}

    def form_valid(self, form):
        d = form.cleaned_data
        try:
            prestamo = services.entregar_herramienta(
                activo=d["activo"], contratista=d["contratista"], obra=d["obra"],
                usuario=self.request.user, fecha_devolucion_estimada=d["fecha_devolucion_estimada"],
                firma=d["firma"], nombre_firmante=d["nombre_firmante"], observaciones=d["observaciones"])
        except services.ReglaNegocioError as e:
            form.add_error(None, str(e))
            return self.form_invalid(form)
        messages.success(self.request, "Herramienta entregada y firmada correctamente.")
        return redirect("prestamo_detalle", pk=prestamo.pk)


class DevolverView(OperadorMixin, FormView):
    """Devolución de herramienta con firma digital."""
    template_name = "core/prestamo_devolver.html"
    form_class = DevolucionForm

    def dispatch(self, request, *args, **kwargs):
        self.prestamo = get_object_or_404(Prestamo, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["prestamo"] = self.prestamo
        return ctx

    def form_valid(self, form):
        d = form.cleaned_data
        try:
            services.devolver_herramienta(
                prestamo=self.prestamo, usuario=self.request.user, firma=d["firma"],
                nombre_firmante=d["nombre_firmante"], horas_uso=d["horas_uso"],
                observaciones=d["observaciones"])
        except services.ReglaNegocioError as e:
            form.add_error(None, str(e))
            return self.form_invalid(form)
        messages.success(self.request, "Devolución registrada. Costo calculado automáticamente.")
        return redirect("prestamo_detalle", pk=self.prestamo.pk)


# ------------------------------------------------------------------ Contratistas: desbloqueo manual
class DesbloquearContratistaView(AdminMixin, View):
    def post(self, request, pk):
        c = get_object_or_404(Contratista, pk=pk)
        services.desbloquear_contratista(c)
        messages.success(request, f"{c.razon_social} fue desbloqueado.")
        return redirect("contratista_lista")


# ------------------------------------------------------------------ Mantenimientos
class MantenimientoListaView(OperadorMixin, ListView):
    model = Mantenimiento
    template_name = "core/mantenimiento_lista.html"
    paginate_by = 15

    def get_queryset(self):
        qs = Mantenimiento.objects.select_related("activo")
        estado = self.request.GET.get("estado", "")
        return qs.filter(estado=estado) if estado else qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(estado_sel=self.request.GET.get("estado", ""), opciones_estado=Mantenimiento.Estado.choices)
        return ctx


class MantenimientoCrearView(OperadorMixin, SuccessMessageMixin, CreateView):
    model = Mantenimiento
    form_class = MantenimientoForm
    template_name = "core/crud_form.html"
    success_url = reverse_lazy("mantenimiento_lista")
    success_message = "Mantenimiento programado."

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(titulo="Programar mantenimiento", url_base="mantenimiento")
        return ctx


class MantenimientoCompletarView(OperadorMixin, FormView):
    template_name = "core/mantenimiento_completar.html"
    form_class = CompletarMantenimientoForm

    def dispatch(self, request, *args, **kwargs):
        self.mant = get_object_or_404(Mantenimiento, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["mant"] = self.mant
        return ctx

    def form_valid(self, form):
        try:
            services.completar_mantenimiento(mantenimiento=self.mant, usuario=self.request.user,
                                             **form.cleaned_data)
        except services.ReglaNegocioError as e:
            form.add_error(None, str(e))
            return self.form_invalid(form)
        messages.success(self.request, "Mantenimiento completado. El activo vuelve a estar disponible.")
        return redirect("mantenimiento_lista")


class RevisarMantenimientosView(OperadorMixin, View):
    """Botón 'Revisar planes ahora': aplica la regla de horas de uso / fecha límite."""

    def post(self, request):
        creados = services.programar_mantenimientos()
        messages.info(request, f"Revisión finalizada: {len(creados)} mantenimiento(s) nuevo(s) programado(s).")
        return redirect("mantenimiento_lista")


# ------------------------------------------------------------------ Alertas
class AlertaListaView(OperadorMixin, ListView):
    model = Alerta
    template_name = "core/alertas.html"
    paginate_by = 20

    def get_queryset(self):
        services.revisar_morosidad()
        return Alerta.objects.select_related("contratista", "activo")


class AlertaLeerView(OperadorMixin, View):
    def post(self, request, pk=None):
        if pk:
            Alerta.objects.filter(pk=pk).update(leida=True)
        else:
            Alerta.objects.filter(leida=False).update(leida=True)
        return redirect("alerta_lista")
