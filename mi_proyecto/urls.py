"""URLs raíz del proyecto: admin, web (templates) y API REST."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),          # Panel de Django Admin
    path("api/", include("core.api_urls")),  # API REST (DRF)
    path("", include("core.urls")),     # Interfaz web (templates)
]
