#!/usr/bin/env bash
# ==============================================================================
# SIGDEI — Script de Configuração do Ambiente de Desenvolvimento/Servidor (Linux)
# ==============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "=== SIGDEI — Configuração de Ambiente (Linux) ==="

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [ ! -x ".venv/bin/python" ]; then
    echo "[1/5] Criando ambiente virtual .venv..."
    "$PYTHON_BIN" -m venv .venv
fi

echo "[2/5] Instalando/verificando dependências oficiais do backend..."
.venv/bin/python -m pip install -r sistema/backend/requirements.txt

if [ ! -f ".env" ]; then
    echo "ERRO: Arquivo .env não encontrado em $ROOT_DIR/.env." >&2
    echo "Copie .env.example para .env e defina DB_PASSWORD e DJANGO_SECRET_KEY." >&2
    exit 1
fi

echo "[3/5] Provisionando banco 'sigdei' e role 'sigdei_app' no PostgreSQL..."
.venv/bin/python scripts/setup_postgres.py

echo "[4/5] Executando verificações e migrations do Django no PostgreSQL..."
.venv/bin/python sistema/backend/manage.py check
.venv/bin/python sistema/backend/manage.py migrate

echo "[5/5] Populando seeds iniciais idempotentes..."
.venv/bin/python sistema/backend/manage.py seed_initial

echo "Fundação do SIGDEI configurada com sucesso!"
