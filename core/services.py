"""
LÓGICA DE NEGOCIO (reglas del caso BuildCorp).
CRITERIO 3 (Rúbrica): reglas específicas: firma digital, cálculo automático de
cobro, alertas por morosidad, bloqueo automático de contratistas y
mantenimiento preventivo por horas de uso o fecha límite.

Se centraliza aquí para que la interfaz web y la API REST usen EXACTAMENTE
las mismas reglas.
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import (
    Activo, Alerta, Contratista, Mantenimiento, MovimientoActivo,
    PlanMantenimiento, Prestamo,
)

PREFIJO_FIRMA = "data:image/png;base64,"
MAX_FIRMA = 500_000  # caracteres (~375 KB)


class ReglaNegocioError(Exception):
    """Se lanza cuando una operación incumple una regla del negocio."""


# ------------------------------------------------------------------ utilidades
def registrar_movimiento(activo, tipo, usuario=None, origen=None, destino=None, detalle=""):
    """Agrega una línea a la hoja de vida / trazabilidad del activo."""
    return MovimientoActivo.objects.create(
        activo=activo, tipo=tipo, usuario=usuario,
        obra_origen=origen, obra_destino=destino, detalle=detalle,
    )


def validar_firma(firma):
    """La firma debe ser una imagen PNG en base64 (viene del canvas del navegador)."""
    if not firma or not firma.startswith(PREFIJO_FIRMA) or len(firma) < len(PREFIJO_FIRMA) + 200:
        raise ReglaNegocioError("La firma digital es obligatoria.")
    if len(firma) > MAX_FIRMA:
        raise ReglaNegocioError("La firma digital es demasiado grande.")


# ------------------------------------------------------------------ BLOQUEO / MOROSIDAD
def bloquear_contratista(contratista, motivo, automatico=True):
    """Bloquea a un contratista y deja una alerta."""
    if contratista.bloqueado:
        return
    contratista.bloqueado = True
    contratista.bloqueo_automatico = automatico
    contratista.motivo_bloqueo = motivo
    contratista.fecha_bloqueo = timezone.now()
    contratista.save()
    Alerta.objects.create(
        tipo=Alerta.Tipo.BLOQUEO, contratista=contratista,
        mensaje=f"{contratista.razon_social} fue bloqueado: {motivo}",
    )


def desbloquear_contratista(contratista):
    contratista.bloqueado = False
    contratista.bloqueo_automatico = False
    contratista.motivo_bloqueo = ""
    contratista.fecha_bloqueo = None
    contratista.save()


@transaction.atomic
def revisar_morosidad(contratista=None):
    """
    REGLA: si un préstamo no se devuelve después de la fecha comprometida
    (+ días de gracia): pasa a MOROSO, se genera una alerta y el contratista
    queda BLOQUEADO automáticamente (no podrá recibir más herramientas).
    Devuelve la cantidad de préstamos que pasaron a moroso.
    """
    limite = timezone.localdate() - timedelta(days=settings.DIAS_GRACIA_MOROSIDAD)
    vencidos = Prestamo.objects.select_related("activo", "contratista").filter(
        estado__in=[Prestamo.Estado.VIGENTE, Prestamo.Estado.MOROSO],
        fecha_devolucion_estimada__lt=limite,
    )
    if contratista:
        vencidos = vencidos.filter(contratista=contratista)

    nuevos = 0
    for p in vencidos:
        if p.estado == Prestamo.Estado.VIGENTE:
            p.estado = Prestamo.Estado.MOROSO
            p.save(update_fields=["estado"])
            nuevos += 1
        if not Alerta.objects.filter(prestamo=p, tipo=Alerta.Tipo.MOROSIDAD).exists():
            Alerta.objects.create(
                tipo=Alerta.Tipo.MOROSIDAD, prestamo=p, contratista=p.contratista, activo=p.activo,
                mensaje=(f"{p.contratista.razon_social} no devolvió {p.activo.codigo} "
                         f"(comprometido para el {p.fecha_devolucion_estimada:%d-%m-%Y})."),
            )
        bloquear_contratista(
            p.contratista, f"Morosidad en devolución de {p.activo.codigo} (préstamo #{p.pk}).",
            automatico=True,
        )
    return nuevos


# ------------------------------------------------------------------ ENTREGA
@transaction.atomic
def entregar_herramienta(*, activo, contratista, obra, usuario, fecha_devolucion_estimada,
                         firma, nombre_firmante, observaciones=""):
    """
    Entrega una herramienta a un contratista.
    Valida: contratista no bloqueado, activo disponible, fecha válida y firma digital.
    """
    revisar_morosidad(contratista)                     # estado de morosidad al día
    contratista.refresh_from_db()
    activo = Activo.objects.select_for_update().get(pk=activo.pk)

    if contratista.bloqueado:
        raise ReglaNegocioError(
            f"El contratista está BLOQUEADO: {contratista.motivo_bloqueo or 'sin motivo registrado'}."
        )
    if activo.estado != Activo.Estado.DISPONIBLE:
        raise ReglaNegocioError(f"El activo no está disponible (estado actual: {activo.get_estado_display()}).")
    if fecha_devolucion_estimada < timezone.localdate():
        raise ReglaNegocioError("La fecha de devolución comprometida no puede estar en el pasado.")
    if not nombre_firmante.strip():
        raise ReglaNegocioError("Debe indicar el nombre del responsable que firma.")
    validar_firma(firma)

    origen = activo.obra_actual
    prestamo = Prestamo.objects.create(
        activo=activo, contratista=contratista, obra=obra, entregado_por=usuario,
        fecha_devolucion_estimada=fecha_devolucion_estimada,
        firma_entrega=firma, nombre_firmante_entrega=nombre_firmante.strip(),
        observaciones=observaciones,
    )
    activo.estado = Activo.Estado.EN_USO
    activo.obra_actual = obra                          # trazabilidad: la herramienta viaja a la obra
    activo.save()
    registrar_movimiento(
        activo, MovimientoActivo.Tipo.ENTREGA, usuario, origen, obra,
        f"Entregado a {contratista.razon_social} (préstamo #{prestamo.pk}).",
    )
    return prestamo


# ------------------------------------------------------------------ DEVOLUCION
@transaction.atomic
def devolver_herramienta(*, prestamo, usuario, firma, nombre_firmante, horas_uso, observaciones=""):
    """
    Recibe la herramienta. Calcula automáticamente el cobro (días x tarifa),
    suma horas de uso, libera el activo, levanta el bloqueo automático si ya
    no quedan atrasos y revisa si corresponde mantenimiento preventivo.
    """
    prestamo = Prestamo.objects.select_for_update().select_related("activo", "contratista").get(pk=prestamo.pk)
    if prestamo.estado == Prestamo.Estado.DEVUELTO:
        raise ReglaNegocioError("Este préstamo ya fue devuelto.")
    if horas_uso is None or Decimal(horas_uso) < 0:
        raise ReglaNegocioError("Las horas de uso no pueden ser negativas.")
    if not nombre_firmante.strip():
        raise ReglaNegocioError("Debe indicar el nombre del responsable que firma.")
    validar_firma(firma)

    activo = prestamo.activo
    prestamo.fecha_devolucion_real = timezone.now()
    prestamo.recibido_por = usuario
    prestamo.firma_devolucion = firma
    prestamo.nombre_firmante_devolucion = nombre_firmante.strip()
    prestamo.horas_uso = Decimal(horas_uso)
    prestamo.estado = Prestamo.Estado.DEVUELTO
    if observaciones:
        prestamo.observaciones = (prestamo.observaciones + "\n" + observaciones).strip()
    # Cobro exacto: días de arriendo x tarifa diaria
    prestamo.costo_total = Decimal(prestamo.dias_prestamo) * activo.tarifa_diaria
    prestamo.save()

    activo.horas_uso_total += Decimal(horas_uso)
    activo.estado = Activo.Estado.DISPONIBLE
    activo.save()
    registrar_movimiento(
        activo, MovimientoActivo.Tipo.DEVOLUCION, usuario, prestamo.obra, activo.obra_actual,
        f"Devuelto por {prestamo.contratista.razon_social}. Horas de uso: {horas_uso}.",
    )

    # Levantar bloqueo automático si ya no tiene préstamos atrasados
    c = prestamo.contratista
    if c.bloqueado and c.bloqueo_automatico:
        sigue_moroso = c.prestamos.filter(
            estado__in=[Prestamo.Estado.VIGENTE, Prestamo.Estado.MOROSO],
            fecha_devolucion_estimada__lt=timezone.localdate(),
        ).exists()
        if not sigue_moroso:
            desbloquear_contratista(c)

    evaluar_mantenimiento_activo(activo)               # ¿le toca mantención por las nuevas horas?
    return prestamo


# ------------------------------------------------------------------ TRASLADO
@transaction.atomic
def trasladar_activo(*, activo, obra_destino, usuario, detalle=""):
    """Mueve un activo disponible entre bodegas de obra."""
    activo = Activo.objects.select_for_update().get(pk=activo.pk)
    if activo.estado != Activo.Estado.DISPONIBLE:
        raise ReglaNegocioError("Solo se pueden trasladar activos disponibles.")
    origen = activo.obra_actual
    if origen == obra_destino:
        raise ReglaNegocioError("El activo ya está en esa bodega.")
    activo.obra_actual = obra_destino
    activo.save()
    registrar_movimiento(activo, MovimientoActivo.Tipo.TRASLADO, usuario, origen, obra_destino, detalle)
    return activo


# ------------------------------------------------------------------ MANTENIMIENTO PREVENTIVO
@transaction.atomic
def evaluar_mantenimiento_activo(activo):
    """
    REGLA: si algún plan del activo venció (por horas de uso o por fecha límite),
    se programa un mantenimiento preventivo y se genera una alerta.
    Si el activo está disponible pasa a MANTENIMIENTO (no se puede prestar).
    """
    creados = []
    for plan in activo.planes.filter(activo_plan=True):
        motivo = plan.motivo_vencimiento()
        if not motivo:
            continue
        ya_pendiente = Mantenimiento.objects.filter(
            plan=plan, estado=Mantenimiento.Estado.PROGRAMADO).exists()
        if ya_pendiente:
            continue
        m = Mantenimiento.objects.create(
            activo=activo, plan=plan, tipo=Mantenimiento.Tipo.PREVENTIVO,
            fecha_programada=timezone.localdate(), descripcion=motivo,
        )
        Alerta.objects.create(
            tipo=Alerta.Tipo.MANTENIMIENTO, activo=activo,
            mensaje=f"{activo.codigo} requiere mantenimiento: {motivo}",
        )
        creados.append(m)

    if creados and activo.estado == Activo.Estado.DISPONIBLE:
        activo.estado = Activo.Estado.MANTENIMIENTO
        activo.save()
        registrar_movimiento(activo, MovimientoActivo.Tipo.MANTENIMIENTO, None,
                             detalle="Enviado a mantenimiento preventivo automático.")
    return creados


def programar_mantenimientos():
    """Revisa TODOS los activos (se ejecuta con el comando programar_mantenimientos)."""
    total = []
    for activo in Activo.objects.exclude(estado=Activo.Estado.BAJA):
        total += evaluar_mantenimiento_activo(activo)
    return total


@transaction.atomic
def completar_mantenimiento(*, mantenimiento, usuario, descripcion="", costo=0, tecnico=""):
    """Cierra la orden, reinicia el contador del plan y deja el activo disponible."""
    if mantenimiento.estado != Mantenimiento.Estado.PROGRAMADO:
        raise ReglaNegocioError("Solo se pueden completar mantenimientos programados.")
    activo = mantenimiento.activo
    hoy = timezone.localdate()
    mantenimiento.estado = Mantenimiento.Estado.COMPLETADO
    mantenimiento.fecha_realizada = hoy
    mantenimiento.costo = costo or 0
    mantenimiento.tecnico = tecnico
    if descripcion:
        mantenimiento.descripcion = descripcion
    mantenimiento.save()

    if mantenimiento.plan:                              # reinicia contadores del plan
        plan = mantenimiento.plan
        plan.horas_ultimo_mant = activo.horas_uso_total
        plan.fecha_ultimo_mant = hoy
        plan.save()

    if activo.estado == Activo.Estado.MANTENIMIENTO:
        otro_pendiente = activo.mantenimientos.filter(estado=Mantenimiento.Estado.PROGRAMADO).exists()
        if not otro_pendiente:
            activo.estado = Activo.Estado.DISPONIBLE
            activo.save()
    registrar_movimiento(activo, MovimientoActivo.Tipo.MANTENIMIENTO, usuario,
                         detalle=f"Mantenimiento completado ({mantenimiento.get_tipo_display()}).")
    return mantenimiento
