#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${REPO_ROOT}/.venv/bin/python"
BACKEND_DIR="${REPO_ROOT}/sistema/backend"
PID_FILE="${REPO_ROOT}/.sigdei_backend.pid"

if [ ! -x "${PYTHON_BIN}" ]; then
  echo "ERRO: .venv não encontrada. Execute scripts/install_linux.sh." >&2
  exit 1
fi

if [ -f "${PID_FILE}" ] && kill -0 "$(cat "${PID_FILE}")" 2>/dev/null; then
  echo "SIGDEI já está em execução (PID $(cat "${PID_FILE}"))."
  exit 0
fi

"${PYTHON_BIN}" "${BACKEND_DIR}/manage.py" check

APP_HOST="${APP_HOST:-127.0.0.1}"
APP_PORT="${APP_PORT:-8000}"

cd "${BACKEND_DIR}"
if "${PYTHON_BIN}" -c "import gunicorn" >/dev/null 2>&1; then
  nohup "${PYTHON_BIN}" -m gunicorn app.wsgi:application --bind "${APP_HOST}:${APP_PORT}" --workers 2 --threads 4 --timeout 120 > "${REPO_ROOT}/sigdei_backend.log" 2>&1 &
else
  nohup "${PYTHON_BIN}" manage.py runserver "${APP_HOST}:${APP_PORT}" --noreload > "${REPO_ROOT}/sigdei_backend.log" 2>&1 &
fi
echo $! > "${PID_FILE}"
echo "SIGDEI iniciado (PID $(cat "${PID_FILE}")) em http://${APP_HOST}:${APP_PORT}"
