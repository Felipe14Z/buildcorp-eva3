"""
Configuración principal del proyecto BuildCorp.
CRITERIO 1 (Rúbrica): conexión a PostgreSQL mediante variables de entorno.
CRITERIO 4 (Rúbrica): sesiones, autenticación y seguridad.
EVA 4: JWT, CORS, hashing de contraseñas, TLS hacia RDS y archivos en S3.
"""
import os
from datetime import timedelta  # EVA4: duración de los tokens JWT
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Carga las variables del archivo .env (si existe)
load_dotenv(BASE_DIR / ".env")


def env_bool(nombre, defecto=False):
    """Convierte una variable de entorno de texto a True/False."""
    return os.environ.get(nombre, str(defecto)).strip().lower() in ("1", "true", "si", "yes")


def env_lista(nombre, defecto=""):
    """Convierte 'a,b,c' en ['a','b','c']."""
    return [x.strip() for x in os.environ.get(nombre, defecto).split(",") if x.strip()]


# ---------------------------------------------------------------- Seguridad base
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "clave-insegura-solo-para-desarrollo")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_lista("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_lista("DJANGO_CSRF_TRUSTED_ORIGINS", "")

# ---------------------------------------------------------------- Aplicaciones
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Terceros
    "rest_framework",
    "rest_framework.authtoken",  # Autenticación por token para la API
    "corsheaders",               # EVA4: permite que el frontend (otra EC2) llame a la API
    "django_filters",
    # Aplicación del dominio (BuildCorp)
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # Sirve archivos estáticos en producción
    "corsheaders.middleware.CorsMiddleware",       # EVA4: debe ir antes de CommonMiddleware
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "mi_proyecto.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Carpeta /templates del proyecto: aquí viven las plantillas web y las del Admin
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                # Entrega a las plantillas los roles del usuario (es_admin, etc.)
                "core.context_processors.roles",
            ],
        },
    },
]

WSGI_APPLICATION = "mi_proyecto.wsgi.application"

# ---------------------------------------------------------------- Base de datos
# CRITERIO 1: PostgreSQL por defecto. Para pruebas rápidas locales
# se puede usar DB_ENGINE=sqlite en el .env
if os.environ.get("DB_ENGINE", "postgresql") == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", "buildcorp_db"),
            "USER": os.environ.get("DB_USER", "buildcorp_user"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
            # EVA4 (Actividad 5): "require" obliga a usar TLS hacia RDS.
            # En tu PC queda en "prefer" (usa TLS si el servidor lo ofrece).
            "OPTIONS": {"sslmode": os.environ.get("DB_SSLMODE", "prefer")},
        }
    }

# ---------------------------------------------------------------- Contraseñas
# EVA4 (Actividad 3): hashers en orden de preferencia. Django usa SIEMPRE el primero
# para guardar contraseñas nuevas (PBKDF2 con SHA-256, salt aleatorio e iteraciones).
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------- Sesiones y login
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

SESSION_COOKIE_AGE = 60 * 30          # La sesión expira a los 30 minutos
SESSION_SAVE_EVERY_REQUEST = True     # ...pero se renueva si el usuario está activo
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True        # JavaScript no puede leer la cookie de sesión
CSRF_COOKIE_HTTPONLY = False
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# ---------------------------------------------------------------- Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        # EVA4: JWT es el mecanismo principal para el frontend
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.TokenAuthentication",
    ],
    # Por defecto TODA la API exige usuario autenticado
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

# ---------------------------------------------------------------- EVA4: JWT
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),   # token de acceso: vida corta
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),      # token de refresco
    "AUTH_HEADER_TYPES": ("Bearer",),                 # Authorization: Bearer <token>
}

# ---------------------------------------------------------------- EVA4: CORS
# Orígenes del frontend autorizados a llamar a la API (separados por coma en el .env)
CORS_ALLOWED_ORIGINS = env_lista("CORS_ALLOWED_ORIGINS", "http://localhost:8080,http://127.0.0.1:8080")

# ---------------------------------------------------------------- Internacionalización
LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------- Archivos estáticos
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"  # destino de "collectstatic" (lo sirve Nginx/Whitenoise)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# ---------------------------------------------------------------- EVA4: archivos en Amazon S3
# Solo se activa si existe AWS_STORAGE_BUCKET_NAME en el .env. Así tu PC sigue
# guardando archivos en disco y el servidor EC2 los guarda en el bucket privado.
# No hay claves en el código: en la EC2 se usa el rol de IAM asociado a la instancia.
AWS_STORAGE_BUCKET_NAME = os.environ.get("AWS_STORAGE_BUCKET_NAME", "")
if AWS_STORAGE_BUCKET_NAME:
    AWS_S3_REGION_NAME = os.environ.get("AWS_S3_REGION_NAME", "us-east-1")
    AWS_S3_SIGNATURE_VERSION = "s3v4"
    AWS_QUERYSTRING_AUTH = True        # las URLs llevan firma temporal (URL prefirmada)
    AWS_QUERYSTRING_EXPIRE = 300       # válidas por 5 minutos
    AWS_S3_FILE_OVERWRITE = False
    STORAGES["default"] = {"BACKEND": "storages.backends.s3.S3Storage"}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------- Reglas de negocio BuildCorp
# Días de gracia después de la fecha comprometida antes de considerar "moroso" un préstamo
DIAS_GRACIA_MOROSIDAD = int(os.environ.get("DIAS_GRACIA_MOROSIDAD", "0"))


