"""Configurações centrais do Django para o SIGDEI (Parte 3 — Autenticação e Segurança)."""

from datetime import timedelta
from pathlib import Path

from .env_config import build_sigdei_settings, load_project_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_project_dotenv(BASE_DIR)
ENV_SETTINGS = build_sigdei_settings()

SECRET_KEY = ENV_SETTINGS.secret_key
DEBUG = ENV_SETTINGS.debug
ALLOWED_HOSTS = ENV_SETTINGS.allowed_hosts

INSTALLED_APPS = [
    "corsheaders",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "users",
    "sector",
    "reports",
    "ai_docs",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "app.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "app.wsgi.application"

# Banco de dados oficial: exclusivamente PostgreSQL (sem fallback para SQLite)
DATABASES = {
    "default": ENV_SETTINGS.db_config,
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 6}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "users.authentication.CustomJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
        "users.permissions.IsFirstAccessCompleted",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

# Segurança CORS e CSRF
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = ENV_SETTINGS.cors_allowed_origins
CORS_ALLOWED_ORIGIN_REGEXES = (
    [
        r"^http://10(?:\.\d{1,3}){3}:5500$",
        r"^http://172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}:5500$",
        r"^http://192\.168(?:\.\d{1,3}){2}:5500$",
    ]
    if DEBUG
    else []
)

# Segurança de sessão, cookies e HTTPS (RNF08)
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "SAMEORIGIN"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = ENV_SETTINGS.security.secure_ssl_redirect
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = ENV_SETTINGS.security.secure_hsts_seconds
    SECURE_HSTS_INCLUDE_SUBDOMAINS = ENV_SETTINGS.security.secure_hsts_seconds > 0

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=ENV_SETTINGS.security.jwt_access_minutes),
    "REFRESH_TOKEN_LIFETIME": timedelta(hours=ENV_SETTINGS.security.jwt_refresh_hours),
    "ROTATE_REFRESH_TOKENS": True,
    "UPDATE_LAST_LOGIN": False,
}

SECURITY_POLICY = {
    "PASSWORD_RESET_TOKEN_MINUTES": ENV_SETTINGS.security.password_reset_minutes,
    "LOGIN_MAX_ATTEMPTS": ENV_SETTINGS.security.login_max_attempts,
    "LOGIN_ATTEMPT_WINDOW_SECONDS": ENV_SETTINGS.security.login_attempt_window_seconds,
    "SECURITY_LOCKOUT_SECONDS": ENV_SETTINGS.security.security_lockout_seconds,
}

# Configurações preparatórias para a futura Parte 7 (Assistente GAFIA via Ollama local)
OLLAMA_CONFIG = {
    "URL": ENV_SETTINGS.ollama.base_url,
    "ROUTER_MODEL": ENV_SETTINGS.ollama.router_model,
    "RESPONSE_MODEL": ENV_SETTINGS.ollama.response_model,
    "TIMEOUT_SECONDS": ENV_SETTINGS.ollama.timeout_seconds,
    "MAX_TOOL_CALLS": ENV_SETTINGS.ollama.max_tool_calls,
}
