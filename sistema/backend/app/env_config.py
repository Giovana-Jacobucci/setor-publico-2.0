"""Carregamento e validação explícita das variáveis de ambiente do SIGDEI.

Garante:
- Ausência de fallback silencioso para SQLite;
- Validação de parâmetros obrigatórios do PostgreSQL;
- Validação de DJANGO_SECRET_KEY, DEBUG, ALLOWED_HOSTS e CORS em modo não-debug;
- Parametrização de JWT, recuperação de senha, rate limiting e HTTPS;
- Leitura padronizada das variáveis preparatórias do Ollama (Parte 7).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from django.core.exceptions import ImproperlyConfigured

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


INSECURE_DEV_SECRET_KEY = "django-insecure-sigdei-local-dev-only"
OFFICIAL_POSTGRES_ENGINE = "django.db.backends.postgresql"


@dataclass(frozen=True)
class SecuritySessionConfig:
    jwt_access_minutes: int
    jwt_refresh_hours: int
    password_reset_minutes: int
    login_max_attempts: int
    login_attempt_window_seconds: int
    security_lockout_seconds: int
    secure_ssl_redirect: bool
    secure_hsts_seconds: int


@dataclass(frozen=True)
class OllamaPreparedConfig:
    base_url: str
    router_model: str
    response_model: str
    timeout_seconds: int
    max_tool_calls: int


@dataclass(frozen=True)
class SigdeiEnvSettings:
    secret_key: str
    debug: bool
    allowed_hosts: list[str]
    cors_allowed_origins: list[str]
    db_config: dict[str, object]
    security: SecuritySessionConfig
    ollama: OllamaPreparedConfig


def load_project_dotenv(base_dir: Path) -> None:
    """Carrega .env da raiz do workspace ou de backend/ sem sobrescrever variáveis já definidas."""
    if load_dotenv is None:
        return
    candidates = [
        base_dir / ".env",
        base_dir.parent / ".env",
        base_dir.parent.parent / ".env",
    ]
    for env_file in candidates:
        if env_file.is_file():
            load_dotenv(dotenv_path=env_file, override=False)


def _parse_bool(raw: str | None, *, default: bool, var_name: str) -> bool:
    if raw is None or raw.strip() == "":
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ImproperlyConfigured(
        f"Valor inválido para {var_name}={raw!r}. Use 1/0 ou true/false."
    )


def _parse_csv(raw: str | None, *, default: list[str]) -> list[str]:
    if raw is None or not raw.strip():
        return list(default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def _parse_positive_int(raw: str | None, *, default: int, var_name: str, allow_zero: bool = False) -> int:
    if raw is None or not raw.strip():
        return default
    try:
        parsed = int(raw.strip())
    except ValueError as exc:
        raise ImproperlyConfigured(
            f"{var_name} deve ser um número inteiro válido (recebido: {raw!r})."
        ) from exc
    if parsed < 0 or (parsed == 0 and not allow_zero):
        comparator = "maior ou igual a zero" if allow_zero else "maior que zero"
        raise ImproperlyConfigured(
            f"{var_name} deve ser {comparator} (recebido: {parsed})."
        )
    return parsed


def build_sigdei_settings(environ: Mapping[str, str] | None = None) -> SigdeiEnvSettings:
    """Constrói e valida todas as configurações críticas a partir de um dicionário de ambiente."""
    env = os.environ if environ is None else environ

    debug = _parse_bool(env.get("DJANGO_DEBUG"), default=False, var_name="DJANGO_DEBUG")

    raw_secret = (env.get("DJANGO_SECRET_KEY") or "").strip()
    if not debug:
        if not raw_secret or raw_secret == INSECURE_DEV_SECRET_KEY or raw_secret.startswith("django-insecure"):
            raise ImproperlyConfigured(
                "DJANGO_SECRET_KEY segura e não vazia é obrigatória quando DJANGO_DEBUG=0."
            )
        secret_key = raw_secret
    else:
        secret_key = raw_secret or INSECURE_DEV_SECRET_KEY

    allowed_hosts = _parse_csv(
        env.get("DJANGO_ALLOWED_HOSTS"),
        default=["localhost", "127.0.0.1"],
    )
    if not allowed_hosts:
        raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS não pode resultar em lista vazia.")
    if not debug and "*" in allowed_hosts:
        raise ImproperlyConfigured(
            "DJANGO_ALLOWED_HOSTS não permite curinga '*' em produção (DJANGO_DEBUG=0)."
        )

    cors_origins = _parse_csv(
        env.get("DJANGO_CORS_ALLOWED_ORIGINS"),
        default=["http://127.0.0.1:5500", "http://localhost:5500"],
    )
    if any(origin == "*" for origin in cors_origins):
        raise ImproperlyConfigured(
            "DJANGO_CORS_ALLOWED_ORIGINS não aceita '*'. Informe origens explícitas (ex.: https://sigdei.local)."
        )

    db_engine = (env.get("DB_ENGINE") or OFFICIAL_POSTGRES_ENGINE).strip()
    if db_engine != OFFICIAL_POSTGRES_ENGINE:
        raise ImproperlyConfigured(
            f"O SIGDEI exige PostgreSQL oficial ({OFFICIAL_POSTGRES_ENGINE}). "
            f"Motor configurado inválido ou proibido: {db_engine!r}. "
            "Fallback para SQLite não é permitido."
        )

    db_name = (env.get("DB_NAME") or "").strip()
    db_user = (env.get("DB_USER") or "").strip()
    db_password = env.get("DB_PASSWORD")
    db_host = (env.get("DB_HOST") or "127.0.0.1").strip()
    db_port = _parse_positive_int(env.get("DB_PORT"), default=5432, var_name="DB_PORT")

    missing_db = [
        name
        for name, val in (
            ("DB_NAME", db_name),
            ("DB_USER", db_user),
            ("DB_PASSWORD", db_password if db_password and db_password.strip() else ""),
            ("DB_HOST", db_host),
        )
        if not val
    ]
    if missing_db:
        joined = ", ".join(missing_db)
        raise ImproperlyConfigured(
            f"Configuração do PostgreSQL incompleta. Defina no arquivo .env: {joined}. "
            "Consulte docs/CONFIGURACAO_POSTGRESQL.md."
        )

    if not debug and db_user.lower() == "postgres":
        raise ImproperlyConfigured(
            "Em produção (DJANGO_DEBUG=0), não utilize a superconta 'postgres' como DB_USER da aplicação. "
            "Utilize 'sigdei_app' ou role dedicada."
        )

    conn_max_age = _parse_positive_int(
        env.get("DB_CONN_MAX_AGE"), default=60, var_name="DB_CONN_MAX_AGE", allow_zero=True
    ) if (env.get("DB_CONN_MAX_AGE") or "").strip() else 0

    db_config: dict[str, object] = {
        "ENGINE": OFFICIAL_POSTGRES_ENGINE,
        "NAME": db_name,
        "USER": db_user,
        "PASSWORD": db_password,
        "HOST": db_host,
        "PORT": str(db_port),
        "CONN_MAX_AGE": conn_max_age,
        "OPTIONS": {
            "connect_timeout": 10,
        },
    }

    security = SecuritySessionConfig(
        jwt_access_minutes=_parse_positive_int(
            env.get("JWT_ACCESS_TOKEN_MINUTES"), default=30, var_name="JWT_ACCESS_TOKEN_MINUTES"
        ),
        jwt_refresh_hours=_parse_positive_int(
            env.get("JWT_REFRESH_TOKEN_HOURS"), default=12, var_name="JWT_REFRESH_TOKEN_HOURS"
        ),
        password_reset_minutes=_parse_positive_int(
            env.get("PASSWORD_RESET_TOKEN_MINUTES"), default=5, var_name="PASSWORD_RESET_TOKEN_MINUTES"
        ),
        login_max_attempts=_parse_positive_int(
            env.get("LOGIN_MAX_ATTEMPTS"), default=5, var_name="LOGIN_MAX_ATTEMPTS"
        ),
        login_attempt_window_seconds=_parse_positive_int(
            env.get("LOGIN_ATTEMPT_WINDOW_SECONDS"), default=300, var_name="LOGIN_ATTEMPT_WINDOW_SECONDS"
        ),
        security_lockout_seconds=_parse_positive_int(
            env.get("SECURITY_LOCKOUT_SECONDS"), default=300, var_name="SECURITY_LOCKOUT_SECONDS"
        ),
        secure_ssl_redirect=_parse_bool(
            env.get("DJANGO_SECURE_SSL_REDIRECT"), default=False, var_name="DJANGO_SECURE_SSL_REDIRECT"
        ),
        secure_hsts_seconds=_parse_positive_int(
            env.get("DJANGO_SECURE_HSTS_SECONDS"), default=0, var_name="DJANGO_SECURE_HSTS_SECONDS", allow_zero=True
        ),
    )

    ollama = OllamaPreparedConfig(
        base_url=(env.get("OLLAMA_URL") or "http://127.0.0.1:11434").strip().rstrip("/"),
        router_model=(env.get("OLLAMA_ROUTER_MODEL") or "qwen2.5:1.5b").strip(),
        response_model=(env.get("OLLAMA_RESPONSE_MODEL") or "llama3.2:3b").strip(),
        timeout_seconds=_parse_positive_int(
            env.get("OLLAMA_TIMEOUT_SECONDS"),
            default=60,
            var_name="OLLAMA_TIMEOUT_SECONDS",
        ),
        max_tool_calls=_parse_positive_int(
            env.get("OLLAMA_MAX_TOOL_CALLS"),
            default=3,
            var_name="OLLAMA_MAX_TOOL_CALLS",
        ),
    )

    return SigdeiEnvSettings(
        secret_key=secret_key,
        debug=debug,
        allowed_hosts=allowed_hosts,
        cors_allowed_origins=cors_origins,
        db_config=db_config,
        security=security,
        ollama=ollama,
    )
