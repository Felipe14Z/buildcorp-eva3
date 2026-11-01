"""
Comando: python manage.py cargar_datos_demo
Crea los ROLES (grupos), usuarios de prueba y datos de ejemplo para la defensa.
Es seguro ejecutarlo más de una vez (no duplica datos).
"""
import base64
import struct
import zlib
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.utils import timezone

from core import services
from core.models import (
    Activo, Categoria, Contratista, Obra, PlanMantenimiento, Prestamo,
)
from core.permissions import GRUPO_ADMIN, GRUPO_RESPONSABLE


def firma_demo():
    """Genera un PNG real (garabato negro sobre blanco) para usarlo como firma de ejemplo."""
    ancho, alto = 220, 70
    filas = []
    for y in range(alto):
        fila = bytearray([0])  # filtro 0 por fila
        for x in range(ancho):
            trazo = abs(y - (35 + int(18 * __import__("math").sin(x / 12)))) < 2 and 20 < x < 200
            fila += bytes([0, 0, 0] if trazo else [255, 255, 255])
        filas.append(bytes(fila))
    crudo = b"".join(filas)

    def chunk(tipo, datos):
        c = struct.pack(">I", len(datos)) + tipo + datos
        return c + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(crudo)) + chunk(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(png).decode()


class Command(BaseCommand):
    help = "Crea roles, usuarios y datos de ejemplo."

    def handle(self, *args, **opciones):
        # ---------------------------------------------------- Roles y usuarios
        g_admin, _ = Group.objects.get_or_create(name=GRUPO_ADMIN)
        g_resp, _ = Group.objects.get_or_create(name=GRUPO_RESPONSABLE)

        if not User.objects.filter(username="admin").exists():
            admin = User.objects.create_superuser("admin", "admin@buildcorp.cl", "Admin12345!")
            admin.groups.add(g_admin)
        admin = User.objects.get(username="admin")

        resp, creado = User.objects.get_or_create(
            username="bodeguero", defaults={"email": "bodega@buildcorp.cl", "is_staff": True,
                                            "first_name": "Carlos", "last_name": "Muñoz"})
        if creado:
            resp.set_password("Bodega12345!")
            resp.save()
        resp.groups.add(g_resp)

        # ---------------------------------------------------- Obras / Categorías
        obra1, _ = Obra.objects.get_or_create(nombre="Edificio Los Aromos", defaults={
            "direccion": "Av. Alemania 1234, Temuco", "responsable": resp})
        obra2, _ = Obra.objects.get_or_create(nombre="Condominio Río Cautín", defaults={
            "direccion": "Ruta 5 Sur km 680, Temuco", "responsable": resp})
        bodega, _ = Obra.objects.get_or_create(nombre="Bodega Central", defaults={
            "direccion": "Parque Industrial, Temuco"})

        cats = {n: Categoria.objects.get_or_create(nombre=n)[0] for n in
                ["Herramientas eléctricas", "Compactación", "Corte y demolición", "Generación eléctrica"]}

        # ---------------------------------------------------- Activos
        datos = [
            ("TAL-001", "Taladro percutor 800W", "Herramientas eléctricas", "Bosch", "GSB 800", 6000, 90000),
            ("TAL-002", "Taladro percutor 800W", "Herramientas eléctricas", "Bosch", "GSB 800", 6000, 90000),
            ("ROT-001", "Rotomartillo SDS-Plus", "Herramientas eléctricas", "Makita", "HR2470", 12000, 250000),
            ("PLA-001", "Placa compactadora", "Compactación", "Wacker", "WP1550", 35000, 1800000),
            ("PIS-001", "Pisón vibratorio", "Compactación", "Weber", "SRV 620", 30000, 1500000),
            ("SIE-001", "Sierra circular 7 1/4", "Corte y demolición", "DeWalt", "DWE575", 7000, 130000),
            ("CORT-001", "Cortadora de concreto", "Corte y demolición", "Stihl", "TS 420", 28000, 1200000),
            ("GEN-001", "Generador 5 kVA", "Generación eléctrica", "Honda", "EG5000", 40000, 1600000),
            ("GEN-002", "Generador 2.5 kVA", "Generación eléctrica", "Honda", "EU2500", 25000, 900000),
            ("ESM-001", "Esmeril angular 9\"", "Herramientas eléctricas", "Makita", "GA9020", 8000, 150000),
        ]
        activos = {}
        for cod, nom, cat, marca, mod, tarifa, repo in datos:
            a, _ = Activo.objects.get_or_create(codigo=cod, defaults=dict(
                nombre=nom, categoria=cats[cat], marca=marca, modelo=mod, tarifa_diaria=Decimal(tarifa),
                valor_reposicion=Decimal(repo), obra_actual=bodega,
                fecha_adquisicion=timezone.localdate() - timedelta(days=200)))
            activos[cod] = a

        # Un activo dado de baja (para mostrar el estado)
        old, c_new = Activo.objects.get_or_create(codigo="ESM-000", defaults=dict(
            nombre="Esmeril angular antiguo", categoria=cats["Herramientas eléctricas"], marca="Black&Decker",
            estado=Activo.Estado.BAJA, motivo_baja="Motor quemado, sin reparación", obra_actual=bodega))

        # ---------------------------------------------------- Planes preventivos
        for cod, horas, dias in [("PLA-001", 50, 90), ("GEN-001", 100, 60), ("CORT-001", 40, 90), ("TAL-001", 200, 180)]:
            PlanMantenimiento.objects.get_or_create(activo=activos[cod], defaults=dict(
                cada_horas=horas, cada_dias=dias, horas_ultimo_mant=0,
                fecha_ultimo_mant=timezone.localdate() - timedelta(days=30)))

        # Un plan ya vencido por fecha, para que se vea la regla funcionando
        p = PlanMantenimiento.objects.get(activo=activos["GEN-001"])
        p.fecha_ultimo_mant = timezone.localdate() - timedelta(days=75)
        p.save()

        # ---------------------------------------------------- Contratistas
        c1, _ = Contratista.objects.get_or_create(rut="76.123.456-7", defaults=dict(
            razon_social="Constructora Sur Ltda.", nombre_contacto="Pedro Soto", telefono="+56 9 1111 1111",
            email="contacto@sur.cl"))
        c2, _ = Contratista.objects.get_or_create(rut="77.654.321-K", defaults=dict(
            razon_social="Electricidad Araucanía SpA", nombre_contacto="María Rojas", telefono="+56 9 2222 2222",
            email="mrojas@elecaraucania.cl"))
        Contratista.objects.get_or_create(rut="78.987.654-3", defaults=dict(
            razon_social="Excavaciones del Valle", nombre_contacto="Juan Pérez", telefono="+56 9 3333 3333"))

        # ---------------------------------------------------- Préstamos de ejemplo
        if not Prestamo.objects.exists():
            firma = firma_demo()
            hoy = timezone.localdate()
            # Préstamo vigente normal
            services.entregar_herramienta(
                activo=activos["TAL-001"], contratista=c2, obra=obra1, usuario=resp,
                fecha_devolucion_estimada=hoy + timedelta(days=5), firma=firma, nombre_firmante="Carlos Muñoz")
            # Préstamo devuelto (con cobro calculado)
            p2 = services.entregar_herramienta(
                activo=activos["SIE-001"], contratista=c2, obra=obra1, usuario=resp,
                fecha_devolucion_estimada=hoy + timedelta(days=3), firma=firma, nombre_firmante="Carlos Muñoz")
            Prestamo.objects.filter(pk=p2.pk).update(fecha_entrega=timezone.now() - timedelta(days=2))
            p2.refresh_from_db()
            services.devolver_herramienta(prestamo=p2, usuario=resp, firma=firma,
                                          nombre_firmante="Carlos Muñoz", horas_uso=Decimal("14.5"))
            # Préstamo MOROSO: se entregó hace 10 días y debía volver hace 4
            p3 = services.entregar_herramienta(
                activo=activos["PLA-001"], contratista=c1, obra=obra2, usuario=resp,
                fecha_devolucion_estimada=hoy + timedelta(days=1), firma=firma, nombre_firmante="Carlos Muñoz")
            Prestamo.objects.filter(pk=p3.pk).update(
                fecha_entrega=timezone.now() - timedelta(days=10),
                fecha_devolucion_estimada=hoy - timedelta(days=4))

        services.revisar_morosidad()          # genera alerta y bloquea a Constructora Sur
        services.programar_mantenimientos()   # genera mantención del generador (plan vencido por fecha)

        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))
        self.stdout.write("Usuarios:  admin / Admin12345!   |   bodeguero / Bodega12345!")
