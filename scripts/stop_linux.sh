#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_FILE="${REPO_ROOT}/.sigdei_backend.pid"

if [ ! -f "${PID_FILE}" ]; then
  echo "Nenhum PID registrado em ${PID_FILE}."
  exit 0
fi

PID="$(cat "${PID_FILE}")"
if kill -0 "${PID}" 2>/dev/null; then
  kill -TERM "${PID}"
  echo "SIGDEI (PID ${PID}) encerrado. PostgreSQL e Ollama preservados."
fi
rm -f "${PID_FILE}"
