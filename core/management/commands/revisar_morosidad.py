"""
Comando: python manage.py revisar_morosidad
Marca préstamos vencidos como MOROSOS, crea alertas y bloquea contratistas.
Se puede automatizar con cron en el servidor (ver GUIA).
"""
from django.core.management.base import BaseCommand

from core import services


class Command(BaseCommand):
    help = "Revisa préstamos vencidos, genera alertas y bloquea contratistas morosos."

    def handle(self, *args, **opciones):
        n = services.revisar_morosidad()
        self.stdout.write(self.style.SUCCESS(f"Revisión terminada. Nuevos morosos: {n}"))
