"""
MODELOS (tablas de la base de datos PostgreSQL).
CRITERIO 1 y 3 (Rúbrica): modelo relacional + base de las operaciones CRUD.

Requerimientos del Proyecto 4 que cubre cada modelo:
  - Catálogo de activos con estado ........ Categoria, Activo
  - Trazabilidad entre bodegas de obra .... Obra, MovimientoActivo
  - Entrega/devolución con firma digital .. Prestamo (campos firma_*)
  - Mantenimiento preventivo (uso/fechas) . PlanMantenimiento, Mantenimiento
  - Alertas y bloqueo de morosos .......... Contratista (bloqueado), Alerta
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


# ------------------------------------------------------------------ OBRA (bodega)
class Obra(models.Model):
    """Una obra de construcción. Cada obra funciona como una bodega de herramientas."""

    nombre = models.CharField("Nombre de la obra", max_length=120, unique=True)
    direccion = models.CharField("Dirección", max_length=200, blank=True)
    responsable = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Responsable de obra",
        on_delete=models.SET_NULL, null=True, blank=True, related_name="obras_a_cargo",
    )
    activa = models.BooleanField("Obra activa", default=True)

    class Meta:
        verbose_name = "Obra / Bodega"
        verbose_name_plural = "Obras / Bodegas"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


# ------------------------------------------------------------------ CONTRATISTA
class Contratista(models.Model):
    """Subcontratista que recibe herramientas en préstamo."""

    rut = models.CharField("RUT", max_length=12, unique=True)
    razon_social = models.CharField("Razón social", max_length=150)
    nombre_contacto = models.CharField("Persona de contacto", max_length=120, blank=True)
    email = models.EmailField("Correo", blank=True)
    telefono = models.CharField("Teléfono", max_length=20, blank=True)
    # --- Bloqueo por morosidad (regla de negocio)
    bloqueado = models.BooleanField("Bloqueado", default=False)
    bloqueo_automatico = models.BooleanField(
        "Bloqueo automático por morosidad", default=False,
        help_text="Si es automático, se levanta solo al devolver todo lo vencido.",
    )
    motivo_bloqueo = models.CharField("Motivo del bloqueo", max_length=250, blank=True)
    fecha_bloqueo = models.DateTimeField("Fecha de bloqueo", null=True, blank=True)

    class Meta:
        verbose_name = "Contratista"
        verbose_name_plural = "Contratistas"
        ordering = ["razon_social"]

    def __str__(self):
        return f"{self.razon_social} ({self.rut})"


# ------------------------------------------------------------------ CATEGORIA
class Categoria(models.Model):
    """Tipo de herramienta o maquinaria (taladros, compactadoras, etc.)."""

    nombre = models.CharField(max_length=80, unique=True)
    descripcion = models.CharField("Descripción", max_length=200, blank=True)

    class Meta:
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


# ------------------------------------------------------------------ ACTIVO
class Activo(models.Model):
    """Herramienta o maquinaria ligera. Su 'hoja de vida' son sus relaciones (préstamos, mantenciones, movimientos)."""

    class Estado(models.TextChoices):
        DISPONIBLE = "DISPONIBLE", "Disponible"
        EN_USO = "EN_USO", "En Uso"
        MANTENIMIENTO = "MANTENIMIENTO", "Mantenimiento"
        BAJA = "BAJA", "Dado de Baja"

    codigo = models.CharField("Código interno", max_length=30, unique=True)
    nombre = models.CharField(max_length=120)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="activos")
    marca = models.CharField(max_length=60, blank=True)
    modelo = models.CharField(max_length=60, blank=True)
    numero_serie = models.CharField("N° de serie", max_length=60, blank=True)
    estado = models.CharField(max_length=15, choices=Estado.choices, default=Estado.DISPONIBLE)
    obra_actual = models.ForeignKey(
        Obra, verbose_name="Bodega / obra actual", on_delete=models.PROTECT,
        null=True, blank=True, related_name="activos",
    )
    horas_uso_total = models.DecimalField(
        "Horas de uso acumuladas", max_digits=10, decimal_places=1, default=0,
        validators=[MinValueValidator(0)],
    )
    tarifa_diaria = models.DecimalField(
        "Tarifa diaria de arriendo ($)", max_digits=10, decimal_places=0, default=0,
        validators=[MinValueValidator(0)],
    )
    valor_reposicion = models.DecimalField(
        "Valor de reposición ($)", max_digits=12, decimal_places=0, default=0,
        validators=[MinValueValidator(0)],
    )
    fecha_adquisicion = models.DateField("Fecha de adquisición", default=timezone.localdate)
    observaciones = models.TextField(blank=True)
    fecha_baja = models.DateField("Fecha de baja", null=True, blank=True)
    motivo_baja = models.CharField("Motivo de baja", max_length=200, blank=True)

    class Meta:
        verbose_name = "Activo / Herramienta"
        verbose_name_plural = "Activos / Herramientas"
        ordering = ["codigo"]

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"

    def clean(self):
        """Validación: un activo dado de baja debe indicar el motivo."""
        from django.core.exceptions import ValidationError
        if self.estado == self.Estado.BAJA and not self.motivo_baja:
            raise ValidationError({"motivo_baja": "Debe indicar el motivo de la baja."})

    def save(self, *args, **kwargs):
        # Registra automáticamente la fecha de baja
        if self.estado == self.Estado.BAJA and not self.fecha_baja:
            self.fecha_baja = timezone.localdate()
        super().save(*args, **kwargs)


# ------------------------------------------------------------------ PRESTAMO
class Prestamo(models.Model):
    """Entrega de un activo a un contratista, con firma digital del responsable de obra."""

    class Estado(models.TextChoices):
        VIGENTE = "VIGENTE", "Vigente"
        MOROSO = "MOROSO", "Moroso"
        DEVUELTO = "DEVUELTO", "Devuelto"

    activo = models.ForeignKey(Activo, on_delete=models.PROTECT, related_name="prestamos")
    contratista = models.ForeignKey(Contratista, on_delete=models.PROTECT, related_name="prestamos")
    obra = models.ForeignKey(Obra, verbose_name="Obra de destino", on_delete=models.PROTECT, related_name="prestamos")
    entregado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="entregas_realizadas",
        verbose_name="Entregado por",
    )
    recibido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="devoluciones_recibidas", verbose_name="Recibido por",
    )
    fecha_entrega = models.DateTimeField("Fecha de entrega", default=timezone.now)
    fecha_devolucion_estimada = models.DateField("Devolución comprometida")
    fecha_devolucion_real = models.DateTimeField("Devolución real", null=True, blank=True)
    # --- Firma digital: imagen PNG codificada en base64 (data URL) generada en un <canvas>
    firma_entrega = models.TextField("Firma de entrega", blank=True)
    nombre_firmante_entrega = models.CharField("Responsable que firma (entrega)", max_length=120, blank=True)
    firma_devolucion = models.TextField("Firma de devolución", blank=True)
    nombre_firmante_devolucion = models.CharField("Responsable que firma (devolución)", max_length=120, blank=True)
    horas_uso = models.DecimalField("Horas de uso del préstamo", max_digits=8, decimal_places=1, default=0)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.VIGENTE)
    costo_total = models.DecimalField("Costo total ($)", max_digits=12, decimal_places=0, default=0)
    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = "Préstamo"
        verbose_name_plural = "Préstamos"
        ordering = ["-fecha_entrega"]

    def __str__(self):
        return f"Préstamo #{self.pk} - {self.activo.codigo} a {self.contratista.razon_social}"

    @property
    def dias_atraso(self):
        """Días de atraso respecto de la fecha comprometida (0 si va a tiempo)."""
        referencia = (
            timezone.localtime(self.fecha_devolucion_real).date()
            if self.fecha_devolucion_real else timezone.localdate()
        )
        return max(0, (referencia - self.fecha_devolucion_estimada).days)

    @property
    def dias_prestamo(self):
        """Días de arriendo cobrables (mínimo 1)."""
        fin = (
            timezone.localtime(self.fecha_devolucion_real).date()
            if self.fecha_devolucion_real else timezone.localdate()
        )
        inicio = timezone.localtime(self.fecha_entrega).date()
        return max(1, (fin - inicio).days)


# ------------------------------------------------------------------ MOVIMIENTO (trazabilidad)
class MovimientoActivo(models.Model):
    """Bitácora de todo lo que le pasa a un activo (trazabilidad entre bodegas)."""

    class Tipo(models.TextChoices):
        ALTA = "ALTA", "Ingreso al core"
        ENTREGA = "ENTREGA", "Entrega a contratista"
        DEVOLUCION = "DEVOLUCION", "Devolución"
        TRASLADO = "TRASLADO", "Traslado entre bodegas"
        MANTENIMIENTO = "MANTENIMIENTO", "Mantenimiento"
        BAJA = "BAJA", "Baja"

    activo = models.ForeignKey(Activo, on_delete=models.CASCADE, related_name="movimientos")
    tipo = models.CharField(max_length=15, choices=Tipo.choices)
    obra_origen = models.ForeignKey(Obra, on_delete=models.SET_NULL, null=True, blank=True, related_name="salidas")
    obra_destino = models.ForeignKey(Obra, on_delete=models.SET_NULL, null=True, blank=True, related_name="entradas")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    fecha = models.DateTimeField(default=timezone.now)
    detalle = models.CharField(max_length=250, blank=True)

    class Meta:
        verbose_name = "Movimiento de activo"
        verbose_name_plural = "Movimientos de activos (trazabilidad)"
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.activo.codigo}"


# ------------------------------------------------------------------ PLAN DE MANTENIMIENTO
class PlanMantenimiento(models.Model):
    """Regla de mantenimiento preventivo: cada X horas de uso y/o cada X días."""

    activo = models.ForeignKey(Activo, on_delete=models.CASCADE, related_name="planes")
    nombre = models.CharField("Nombre del plan", max_length=100, default="Mantenimiento preventivo")
    cada_horas = models.PositiveIntegerField("Cada X horas de uso", null=True, blank=True)
    cada_dias = models.PositiveIntegerField("Cada X días (fecha límite)", null=True, blank=True)
    horas_ultimo_mant = models.DecimalField(
        "Horas de uso en la última mantención", max_digits=10, decimal_places=1, default=0,
    )
    fecha_ultimo_mant = models.DateField("Fecha de la última mantención", default=timezone.localdate)
    activo_plan = models.BooleanField("Plan vigente", default=True)

    class Meta:
        verbose_name = "Plan de mantenimiento"
        verbose_name_plural = "Planes de mantenimiento"
        ordering = ["activo__codigo"]

    def __str__(self):
        return f"{self.nombre} - {self.activo.codigo}"

    def clean(self):
        from django.core.exceptions import ValidationError
        if not self.cada_horas and not self.cada_dias:
            raise ValidationError("Debe definir al menos 'cada X horas' o 'cada X días'.")

    @property
    def horas_desde_ultimo(self):
        return self.activo.horas_uso_total - self.horas_ultimo_mant

    @property
    def proxima_fecha(self):
        if self.cada_dias:
            return self.fecha_ultimo_mant + timedelta(days=self.cada_dias)
        return None

    def motivo_vencimiento(self):
        """Devuelve el motivo si el plan está vencido, o None si aún no corresponde."""
        if not self.activo_plan:
            return None
        if self.cada_horas and self.horas_desde_ultimo >= Decimal(self.cada_horas):
            return f"Alcanzó {self.horas_desde_ultimo} h de uso desde la última mantención (límite {self.cada_horas} h)."
        if self.proxima_fecha and timezone.localdate() >= self.proxima_fecha:
            return f"Venció la fecha límite de mantención ({self.proxima_fecha:%d-%m-%Y})."
        return None


# ------------------------------------------------------------------ MANTENIMIENTO
class Mantenimiento(models.Model):
    """Orden de mantención de un activo (preventiva o correctiva)."""

    class Tipo(models.TextChoices):
        PREVENTIVO = "PREVENTIVO", "Preventivo"
        CORRECTIVO = "CORRECTIVO", "Correctivo"

    class Estado(models.TextChoices):
        PROGRAMADO = "PROGRAMADO", "Programado"
        COMPLETADO = "COMPLETADO", "Completado"
        CANCELADO = "CANCELADO", "Cancelado"

    activo = models.ForeignKey(Activo, on_delete=models.CASCADE, related_name="mantenimientos")
    plan = models.ForeignKey(PlanMantenimiento, on_delete=models.SET_NULL, null=True, blank=True, related_name="ordenes")
    tipo = models.CharField(max_length=12, choices=Tipo.choices, default=Tipo.PREVENTIVO)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PROGRAMADO)
    fecha_programada = models.DateField("Fecha programada", default=timezone.localdate)
    fecha_realizada = models.DateField("Fecha realizada", null=True, blank=True)
    descripcion = models.TextField("Descripción / trabajo realizado", blank=True)
    tecnico = models.CharField("Técnico / taller", max_length=100, blank=True)
    costo = models.DecimalField("Costo ($)", max_digits=12, decimal_places=0, default=0)

    class Meta:
        verbose_name = "Mantenimiento"
        verbose_name_plural = "Mantenimientos"
        ordering = ["-fecha_programada"]

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.activo.codigo} ({self.fecha_programada})"


# ------------------------------------------------------------------ ALERTA
class Alerta(models.Model):
    """Avisos del sistema: morosidad, bloqueos y mantenciones pendientes."""

    class Tipo(models.TextChoices):
        MOROSIDAD = "MOROSIDAD", "Morosidad en devolución"
        BLOQUEO = "BLOQUEO", "Bloqueo de contratista"
        MANTENIMIENTO = "MANTENIMIENTO", "Mantenimiento requerido"

    tipo = models.CharField(max_length=15, choices=Tipo.choices)
    mensaje = models.CharField(max_length=300)
    contratista = models.ForeignKey(Contratista, on_delete=models.CASCADE, null=True, blank=True, related_name="alertas")
    prestamo = models.ForeignKey(Prestamo, on_delete=models.CASCADE, null=True, blank=True, related_name="alertas")
    activo = models.ForeignKey(Activo, on_delete=models.CASCADE, null=True, blank=True, related_name="alertas")
    creada = models.DateTimeField(default=timezone.now)
    leida = models.BooleanField("Leída", default=False)

    class Meta:
        verbose_name = "Alerta"
        verbose_name_plural = "Alertas"
        ordering = ["-creada"]

    def __str__(self):
        return f"[{self.get_tipo_display()}] {self.mensaje[:60]}"
