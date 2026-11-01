"""Punto de entrada ASGI (no se usa en este proyecto, pero Django lo incluye)."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mi_proyecto.settings")
application = get_asgi_application()
