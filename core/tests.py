"""
PRUEBAS AUTOMÁTICAS (python manage.py test).
Demuestran que las reglas del caso funcionan: bloqueo, morosidad, cobro,
mantenimiento preventivo y seguridad de la API.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from . import services
from .models import Activo, Alerta, Categoria, Contratista, Mantenimiento, Obra, PlanMantenimiento, Prestamo
from .permissions import GRUPO_ADMIN, GRUPO_RESPONSABLE

FIRMA = "data:image/png;base64," + "A" * 400


class BaseTest(TestCase):
    def setUp(self):
        self.g_admin = Group.objects.create(name=GRUPO_ADMIN)
        self.g_resp = Group.objects.create(name=GRUPO_RESPONSABLE)
        self.admin = User.objects.create_user("adm", password="x12345678")
        self.admin.groups.add(self.g_admin)
        self.resp = User.objects.create_user("resp", password="x12345678")
        self.resp.groups.add(self.g_resp)
        self.obra = Obra.objects.create(nombre="Obra 1")
        self.bodega = Obra.objects.create(nombre="Bodega")
        self.cat = Categoria.objects.create(nombre="Taladros")
        self.activo = Activo.objects.create(codigo="T-1", nombre="Taladro", categoria=self.cat,
                                            tarifa_diaria=Decimal("5000"), obra_actual=self.bodega)
        self.contratista = Contratista.objects.create(rut="1-9", razon_social="Sur Ltda")

    def entregar(self, activo=None, dias=3):
        return services.entregar_herramienta(
            activo=activo or self.activo, contratista=self.contratista, obra=self.obra, usuario=self.resp,
            fecha_devolucion_estimada=timezone.localdate() + timedelta(days=dias),
            firma=FIRMA, nombre_firmante="Jefe de obra")


class ReglasDeNegocioTest(BaseTest):
    def test_entrega_cambia_estado_y_ubicacion(self):
        p = self.entregar()
        self.activo.refresh_from_db()
        self.assertEqual(self.activo.estado, Activo.Estado.EN_USO)
        self.assertEqual(self.activo.obra_actual, self.obra)
        self.assertEqual(self.activo.movimientos.count(), 1)
        self.assertEqual(p.estado, Prestamo.Estado.VIGENTE)

    def test_no_se_entrega_sin_firma(self):
        with self.assertRaises(services.ReglaNegocioError):
            services.entregar_herramienta(
                activo=self.activo, contratista=self.contratista, obra=self.obra, usuario=self.resp,
                fecha_devolucion_estimada=timezone.localdate() + timedelta(days=2),
                firma="", nombre_firmante="X")

    def test_no_se_entrega_activo_en_uso(self):
        self.entregar()
        with self.assertRaises(services.ReglaNegocioError):
            self.entregar()

    def test_devolucion_calcula_costo_y_horas(self):
        p = self.entregar()
        Prestamo.objects.filter(pk=p.pk).update(fecha_entrega=timezone.now() - timedelta(days=3))
        p.refresh_from_db()
        services.devolver_herramienta(prestamo=p, usuario=self.resp, firma=FIRMA,
                                      nombre_firmante="Jefe", horas_uso=Decimal("12.5"))
        p.refresh_from_db()
        self.activo.refresh_from_db()
        self.assertEqual(p.costo_total, Decimal("15000"))        # 3 días x $5.000
        self.assertEqual(self.activo.horas_uso_total, Decimal("12.5"))
        self.assertEqual(self.activo.estado, Activo.Estado.DISPONIBLE)

    def test_morosidad_bloquea_contratista_y_genera_alerta(self):
        p = self.entregar()
        Prestamo.objects.filter(pk=p.pk).update(fecha_devolucion_estimada=timezone.localdate() - timedelta(days=2))
        services.revisar_morosidad()
        p.refresh_from_db()
        self.contratista.refresh_from_db()
        self.assertEqual(p.estado, Prestamo.Estado.MOROSO)
        self.assertTrue(self.contratista.bloqueado)
        self.assertTrue(Alerta.objects.filter(tipo=Alerta.Tipo.MOROSIDAD).exists())

    def test_contratista_bloqueado_no_recibe_herramientas(self):
        p = self.entregar()
        Prestamo.objects.filter(pk=p.pk).update(fecha_devolucion_estimada=timezone.localdate() - timedelta(days=2))
        otro = Activo.objects.create(codigo="T-2", nombre="Otro", categoria=self.cat)
        with self.assertRaises(services.ReglaNegocioError):
            self.entregar(activo=otro)

    def test_devolver_levanta_bloqueo_automatico(self):
        p = self.entregar()
        Prestamo.objects.filter(pk=p.pk).update(fecha_devolucion_estimada=timezone.localdate() - timedelta(days=2))
        services.revisar_morosidad()
        p.refresh_from_db()
        services.devolver_herramienta(prestamo=p, usuario=self.resp, firma=FIRMA, nombre_firmante="J", horas_uso=1)
        self.contratista.refresh_from_db()
        self.assertFalse(self.contratista.bloqueado)

    def test_mantenimiento_preventivo_por_horas(self):
        PlanMantenimiento.objects.create(activo=self.activo, cada_horas=10)
        p = self.entregar()
        services.devolver_herramienta(prestamo=p, usuario=self.resp, firma=FIRMA, nombre_firmante="J", horas_uso=11)
        self.activo.refresh_from_db()
        self.assertEqual(self.activo.estado, Activo.Estado.MANTENIMIENTO)
        m = Mantenimiento.objects.get(activo=self.activo)
        services.completar_mantenimiento(mantenimiento=m, usuario=self.admin, descripcion="Cambio de carbones", costo=20000)
        self.activo.refresh_from_db()
        self.assertEqual(self.activo.estado, Activo.Estado.DISPONIBLE)
        self.assertEqual(PlanMantenimiento.objects.get().horas_ultimo_mant, Decimal("11.0"))

    def test_mantenimiento_preventivo_por_fecha(self):
        PlanMantenimiento.objects.create(activo=self.activo, cada_dias=30,
                                         fecha_ultimo_mant=timezone.localdate() - timedelta(days=45))
        creados = services.programar_mantenimientos()
        self.assertEqual(len(creados), 1)
        self.activo.refresh_from_db()
        self.assertEqual(self.activo.estado, Activo.Estado.MANTENIMIENTO)

    def test_traslado_entre_bodegas(self):
        services.trasladar_activo(activo=self.activo, obra_destino=self.obra, usuario=self.resp)
        self.activo.refresh_from_db()
        self.assertEqual(self.activo.obra_actual, self.obra)


class SeguridadWebTest(BaseTest):
    def test_dashboard_exige_login(self):
        r = self.client.get(reverse("dashboard"))
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login/", r["Location"])

    def test_responsable_no_puede_crear_activos(self):
        self.client.login(username="resp", password="x12345678")
        r = self.client.get(reverse("activo_crear"))
        self.assertEqual(r.status_code, 302)          # redirigido: sin permiso

    def test_admin_crea_activo_por_web(self):
        self.client.login(username="adm", password="x12345678")
        r = self.client.post(reverse("activo_crear"), {
            "codigo": "N-1", "nombre": "Nuevo", "categoria": self.cat.pk, "estado": "DISPONIBLE",
            "horas_uso_total": "0", "tarifa_diaria": "1000", "valor_reposicion": "5000",
            "fecha_adquisicion": "2025-01-01"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Activo.objects.filter(codigo="N-1").exists())

    def test_paginas_principales_cargan(self):
        self.client.login(username="adm", password="x12345678")
        for nombre in ["dashboard", "activo_lista", "prestamo_lista", "prestamo_entregar",
                       "mantenimiento_lista", "contratista_lista", "obra_lista", "alerta_lista",
                       "categoria_lista", "plan_lista"]:
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 200, nombre)

    def test_admin_django_carga_con_plantillas_personalizadas(self):
        su = User.objects.create_superuser("root", "r@r.cl", "x12345678")
        self.client.force_login(su)
        r = self.client.get("/admin/")
        self.assertContains(r, "Control de Activos")
        self.assertContains(r, "bc-kpis")
        for ruta in ["activo", "prestamo", "contratista", "obra", "categoria", "mantenimiento",
                     "planmantenimiento", "alerta", "movimientoactivo"]:
            self.assertEqual(self.client.get(f"/admin/core/{ruta}/").status_code, 200, ruta)


class ApiTest(BaseTest):
    def test_api_sin_login_rechaza(self):
        self.assertIn(APIClient().get("/api/activos/").status_code, (401, 403))

    def test_responsable_lee_pero_no_escribe(self):
        c = APIClient()
        c.force_authenticate(self.resp)
        self.assertEqual(c.get("/api/activos/").status_code, 200)
        self.assertEqual(c.post("/api/categorias/", {"nombre": "X"}).status_code, 403)

    def test_admin_crud_completo(self):
        c = APIClient()
        c.force_authenticate(self.admin)
        r = c.post("/api/categorias/", {"nombre": "Nueva"}, format="json")
        self.assertEqual(r.status_code, 201)
        pk = r.data["id"]
        self.assertEqual(c.patch(f"/api/categorias/{pk}/", {"descripcion": "d"}, format="json").status_code, 200)
        self.assertEqual(c.delete(f"/api/categorias/{pk}/").status_code, 204)

    def test_api_entregar_y_devolver(self):
        c = APIClient()
        c.force_authenticate(self.resp)
        r = c.post("/api/prestamos/entregar/", {
            "activo": self.activo.pk, "contratista": self.contratista.pk, "obra": self.obra.pk,
            "fecha_devolucion_estimada": str(timezone.localdate() + timedelta(days=2)),
            "nombre_firmante": "Jefe", "firma": FIRMA}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        r2 = c.post(f"/api/prestamos/{r.data['id']}/devolver/",
                    {"horas_uso": "3.5", "nombre_firmante": "Jefe", "firma": FIRMA}, format="json")
        self.assertEqual(r2.status_code, 200, r2.data)
        self.assertEqual(r2.data["estado"], "DEVUELTO")

    def test_api_rechaza_entrega_a_bloqueado(self):
        self.contratista.bloqueado = True
        self.contratista.save()
        c = APIClient()
        c.force_authenticate(self.resp)
        r = c.post("/api/prestamos/entregar/", {
            "activo": self.activo.pk, "contratista": self.contratista.pk, "obra": self.obra.pk,
            "fecha_devolucion_estimada": str(timezone.localdate() + timedelta(days=2)),
            "nombre_firmante": "Jefe", "firma": FIRMA}, format="json")
        self.assertEqual(r.status_code, 400)
