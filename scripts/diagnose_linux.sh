#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${REPO_ROOT}/.venv/bin/python"
MANAGE_PY="${REPO_ROOT}/sistema/backend/manage.py"

"${REPO_ROOT}/scripts/status_linux.sh"
echo ""
echo "=== DIAGNÓSTICO DETALHADO ==="
if [ -x "${PYTHON_BIN}" ]; then
  "${PYTHON_BIN}" -m pip check
  "${PYTHON_BIN}" "${MANAGE_PY}" check
  "${PYTHON_BIN}" "${MANAGE_PY}" makemigrations --check --dry-run
fi
df -h "${REPO_ROOT}"
