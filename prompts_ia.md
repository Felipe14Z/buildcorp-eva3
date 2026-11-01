# Registro de apoyo de Inteligencia Artificial (prompts_ia.md)

**Asignatura:** Desarrollo Backend · **Evaluación Parcial N°3** · **Proyecto 4: BuildCorp**
**Herramienta de IA utilizada:** Claude (Anthropic)
**Estudiante:** _(escribe tu nombre completo)_

> Este archivo documenta qué se le pidió a la IA, qué entregó y cómo lo revisé/adapté yo.
> Todo el código fue leído, ejecutado, probado y comprendido por mí antes de entregarlo.

| N° | Área | Consulta (prompt) enviada a la IA | Resultado obtenido | Cómo lo validé / adapté |
|----|------|-----------------------------------|--------------------|-------------------------|
| 1 | Análisis | "Lee el enunciado de la EVA 3 y mi Proyecto 4 (BuildCorp) y dime qué debo construir según la rúbrica." | Lista de requerimientos: catálogo de activos, firma digital, mantenimiento preventivo, alertas y bloqueo de morosos, PostgreSQL, Admin, seguridad y AWS EC2. | Contrasté la lista con el documento de la evaluación y la rúbrica. |
| 2 | Modelo de datos | "Diseña los modelos Django para activos con estados, préstamos con firma digital, mantenimientos y contratistas." | `models.py` con Obra, Contratista, Categoria, Activo, Prestamo, MovimientoActivo, PlanMantenimiento, Mantenimiento y Alerta. | Revisé relaciones (ForeignKey/PROTECT) y generé migraciones con `makemigrations`. |
| 3 | Reglas de negocio | "Crea la lógica para entregar/devolver herramientas, calcular el cobro, detectar morosidad y bloquear contratistas automáticamente." | `services.py` centralizando las reglas, usadas por la web y la API. | Escribí pruebas (`tests.py`) y las ejecuté con `python manage.py test`. |
| 4 | Django Admin | "Personaliza el Admin con filtros, búsquedas, insignias de color, vista previa de firmas y templates propios." | `admin.py` y plantillas en `templates/admin/`. | Probé cada modelo desde `/admin/`. |
| 5 | API REST | "Crea una API con DRF con CRUD, permisos por rol y acciones entregar/devolver." | `serializers.py`, `api_views.py`, `api_urls.py`. | Probé los endpoints con el navegador (DRF) y con token. |
| 6 | Frontend | "Genera templates HTML con Bootstrap, responsivos, y un canvas JS para firmar con mouse o dedo." | Carpeta `templates/` y `static/` (firma.js, CSS). | Probé el flujo de entrega/devolución en PC y celular. |
| 7 | Seguridad | "Agrega login, sesiones con expiración y roles Administrador / Responsable de Obra." | `permissions.py`, mixins en `views.py`, configuración de sesiones en `settings.py`. | Verifiqué que un Responsable no puede crear/editar/eliminar. |
| 8 | Despliegue | "Dame el paso a paso para publicar Django + PostgreSQL en una EC2 de AWS Academy con Gunicorn y Nginx." | Archivos de `deploy/` y guía de despliegue. | Ejecuté cada comando en mi instancia y verifiqué el acceso por IP pública. |

## Reflexión personal
_(Escribe 4-5 líneas con tus palabras: qué aprendiste, qué corregiste de lo que sugirió la IA y qué dificultades tuviste.)_
