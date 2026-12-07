"""Script multiplataforma (Windows/Linux) para provisionamento idempotente do banco PostgreSQL do SIGDEI.

Responsabilidades:
1. Conectar como superusuário administrativo local (ex.: 'postgres') no banco 'postgres';
2. Criar ou atualizar a role da aplicação (`DB_USER`, padrão `sigdei_app`) sem usar DROP;
3. Criar de forma idempotente o banco `DB_NAME` (padrão `sigdei`, UTF8) sem usar DROP DATABASE;
4. Configurar permissões do schema `public` para migrations e operação;
5. Validar a conexão final autenticando como `sigdei_app` no banco `sigdei`.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import psycopg
from psycopg import sql

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None


ROOT_DIR = Path(__file__).resolve().parent.parent


def load_env() -> None:
    if load_dotenv is not None:
        env_file = ROOT_DIR / ".env"
        if env_file.is_file():
            load_dotenv(env_file, override=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Provisiona role e banco PostgreSQL do SIGDEI de forma idempotente.")
    parser.add_argument("--admin-user", default=os.getenv("PG_ADMIN_USER", "postgres"))
    parser.add_argument("--admin-password", default=os.getenv("PG_ADMIN_PASSWORD", ""))
    parser.add_argument("--admin-db", default=os.getenv("PG_ADMIN_DB", "postgres"))
    parser.add_argument("--production", action="store_true", help="Não concede CREATEDB à role da aplicação.")
    return parser.parse_args()


def main() -> int:
    load_env()
    args = parse_args()

    db_name = (os.getenv("DB_NAME") or "sigdei").strip()
    db_user = (os.getenv("DB_USER") or "sigdei_app").strip()
    db_password = os.getenv("DB_PASSWORD") or ""
    db_host = (os.getenv("DB_HOST") or "127.0.0.1").strip()
    db_port = int((os.getenv("DB_PORT") or "5432").strip())

    if not db_password.strip():
        print("ERRO: Defina DB_PASSWORD no arquivo .env ou no ambiente antes de executar setup_postgres.py.", file=sys.stderr)
        return 1

    if db_user.lower() == "postgres":
        print("ERRO: Não utilize 'postgres' como DB_USER permanente da aplicação. Use 'sigdei_app'.", file=sys.stderr)
        return 1

    admin_conninfo = {
        "dbname": args.admin_db,
        "user": args.admin_user,
        "host": db_host,
        "port": db_port,
    }
    if args.admin_password:
        admin_conninfo["password"] = args.admin_password

    createdb_clause = sql.SQL("NOCREATEDB") if args.production else sql.SQL("CREATEDB")

    print(f"[1/4] Conectando ao servidor PostgreSQL em {db_host}:{db_port} como '{args.admin_user}'...")
    with psycopg.connect(**admin_conninfo, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            pg_version = cur.fetchone()[0]
            print(f"      PostgreSQL detectado: {pg_version}")

            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s;", (db_user,))
            role_exists = cur.fetchone() is not None
            if not role_exists:
                print(f"[2/4] Criando role '{db_user}'...")
                cur.execute(
                    sql.SQL("CREATE ROLE {role} WITH LOGIN PASSWORD {pwd} {createdb};").format(
                        role=sql.Identifier(db_user),
                        pwd=sql.Literal(db_password),
                        createdb=createdb_clause,
                    )
                )
            else:
                print(f"[2/4] Role '{db_user}' já existe; sincronizando senha e atributos...")
                cur.execute(
                    sql.SQL("ALTER ROLE {role} WITH LOGIN PASSWORD {pwd} {createdb};").format(
                        role=sql.Identifier(db_user),
                        pwd=sql.Literal(db_password),
                        createdb=createdb_clause,
                    )
                )

            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (db_name,))
            db_exists = cur.fetchone() is not None
            if not db_exists:
                print(f"[3/4] Criando banco de dados '{db_name}' (UTF8) pertencente a '{db_user}'...")
                cur.execute(
                    sql.SQL(
                        "CREATE DATABASE {db} WITH OWNER = {role} ENCODING = 'UTF8' TEMPLATE = template0;"
                    ).format(
                        db=sql.Identifier(db_name),
                        role=sql.Identifier(db_user),
                    )
                )
            else:
                print(f"[3/4] Banco de dados '{db_name}' já existe; preservando dados existentes.")
                cur.execute(
                    sql.SQL("GRANT CONNECT, TEMPORARY ON DATABASE {db} TO {role};").format(
                        db=sql.Identifier(db_name),
                        role=sql.Identifier(db_user),
                    )
                )

    target_admin = dict(admin_conninfo, dbname=db_name)
    with psycopg.connect(**target_admin, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {role};").format(
                    role=sql.Identifier(db_user)
                )
            )
            cur.execute(
                sql.SQL(
                    "GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER "
                    "ON ALL TABLES IN SCHEMA public TO {role};"
                ).format(role=sql.Identifier(db_user))
            )
            cur.execute(
                sql.SQL("GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {role};").format(
                    role=sql.Identifier(db_user)
                )
            )
            cur.execute(
                sql.SQL("ALTER ROLE {role} IN DATABASE {db} SET timezone TO 'America/Sao_Paulo';").format(
                    role=sql.Identifier(db_user),
                    db=sql.Identifier(db_name),
                )
            )

    print(f"[4/4] Validando conexão direta da aplicação ({db_user}@{db_host}:{db_port}/{db_name})...")
    with psycopg.connect(
        dbname=db_name,
        user=db_user,
        password=db_password,
        host=db_host,
        port=db_port,
    ) as app_conn:
        with app_conn.cursor() as cur:
            cur.execute("SELECT current_database(), current_user, current_setting('TimeZone');")
            cur_db, cur_usr, cur_tz = cur.fetchone()
            print(f"      Conexão validada com sucesso! banco={cur_db}, usuario={cur_usr}, fuso={cur_tz}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
