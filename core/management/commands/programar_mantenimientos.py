"""
Comando: python manage.py programar_mantenimientos
Revisa los planes preventivos (horas de uso / fecha límite) y programa mantenciones.
"""
from django.core.management.base import BaseCommand

from core import services


class Command(BaseCommand):
    help = "Programa mantenimientos preventivos según horas de uso o fecha límite."

    def handle(self, *args, **opciones):
        creados = services.programar_mantenimientos()
        self.stdout.write(self.style.SUCCESS(f"Mantenimientos programados: {len(creados)}"))
