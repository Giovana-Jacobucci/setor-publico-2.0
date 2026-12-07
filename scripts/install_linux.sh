#!/usr/bin/env bash
set -euo pipefail

# Instalador idempotente do SIGDEI para Linux (testado conceitualmente para Ubuntu/Debian).
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="${REPO_ROOT}/.venv"
PYTHON_BIN="${VENV_DIR}/bin/python"
MANAGE_PY="${REPO_ROOT}/sistema/backend/manage.py"
REQ_FILE="${REPO_ROOT}/sistema/backend/requirements.txt"
ENV_EXAMPLE="${REPO_ROOT}/.env.example"
ENV_FILE="${REPO_ROOT}/.env"

echo "[1/8] Verificando Python3..."
if [ ! -x "${PYTHON_BIN}" ]; then
  python3 -m venv "${VENV_DIR}"
fi
"${PYTHON_BIN}" --version

echo "[2/8] Instalando dependências..."
"${PYTHON_BIN}" -m pip install -r "${REQ_FILE}"
"${PYTHON_BIN}" -m pip check

echo "[3/8] Preparando .env (preservando existente)..."
if [ ! -f "${ENV_FILE}" ]; then
  cp "${ENV_EXAMPLE}" "${ENV_FILE}"
  chmod 600 "${ENV_FILE}"
  echo "AVISO: .env criado. Preencha DJANGO_SECRET_KEY e DB_PASSWORD antes da inicialização."
else
  echo ".env existente preservado."
fi

echo "[4/8] Validando Django..."
"${PYTHON_BIN}" "${MANAGE_PY}" check

echo "[5/8] Aplicando migrations..."
"${PYTHON_BIN}" "${MANAGE_PY}" migrate --plan
"${PYTHON_BIN}" "${MANAGE_PY}" migrate

echo "[6/8] Executando seeds idempotentes..."
"${PYTHON_BIN}" "${MANAGE_PY}" seed_initial

echo "[7/8] Coletando estáticos..."
"${PYTHON_BIN}" "${MANAGE_PY}" collectstatic --noinput

echo "[8/8] Verificando Ollama..."
if command -v ollama >/dev/null 2>&1; then
  ollama list || true
else
  echo "AVISO: Ollama não instalado. O Assistente GAFIA operará em contingência determinística."
fi

echo "Instalação Linux concluída."
