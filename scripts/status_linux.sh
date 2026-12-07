#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${REPO_ROOT}/.venv/bin/python"
ENV_FILE="${REPO_ROOT}/.env"
PID_FILE="${REPO_ROOT}/.sigdei_backend.pid"

echo "=== STATUS SIGDEI ==="
[ -x "${PYTHON_BIN}" ] && echo "Python .venv: OK" || echo "Python .venv: NAO_CONFIGURADO"
[ -f "${ENV_FILE}" ] && echo "Arquivo .env: OK" || echo "Arquivo .env: NAO_CONFIGURADO"

if [ -f "${PID_FILE}" ] && kill -0 "$(cat "${PID_FILE}")" 2>/dev/null; then
  echo "Backend PID:  OK (PID $(cat "${PID_FILE}"))"
else
  echo "Backend PID:  INDISPONIVEL"
fi

if command -v curl >/dev/null 2>&1 && curl -fsS --max-time 3 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "Ollama IA:    OK"
else
  echo "Ollama IA:    INDISPONIVEL (modo contingencia deterministica)"
fi
