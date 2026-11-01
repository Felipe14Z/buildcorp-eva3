#!/usr/bin/env python
"""Utilidad de línea de comandos de Django (runserver, migrate, etc.)."""
import os
import sys


def main():
    # Indica qué archivo de configuración usa el proyecto
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mi_proyecto.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "No se pudo importar Django. ¿Activaste el entorno virtual?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
