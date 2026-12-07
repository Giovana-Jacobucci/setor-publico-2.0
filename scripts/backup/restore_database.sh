#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Uso: $0 <arquivo.dump> [banco_destino] [--confirm-production]" >&2
  exit 1
fi

BACKUP_FILE="$1"
TARGET_DB="${2:-sigdei_restore_test}"
CONFIRM_PROD="${3:-}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
[ -f "${REPO_ROOT}/.env" ] && set -a && source "${REPO_ROOT}/.env" && set +a

[ -f "${BACKUP_FILE}" ] || { echo "Arquivo não encontrado: ${BACKUP_FILE}" >&2; exit 1; }
if [ -f "${BACKUP_FILE}.sha256" ]; then
  sha256sum -c "${BACKUP_FILE}.sha256"
fi

PROD_DB="${DB_NAME:-sigdei}"
if [ "${TARGET_DB}" = "${PROD_DB}" ] && [ "${CONFIRM_PROD}" != "--confirm-production" ]; then
  echo "ERRO: Restauração no banco operacional '${PROD_DB}' exige --confirm-production." >&2
  exit 1
fi

export PGPASSWORD="${DB_PASSWORD:-}"
pg_restore -h "${DB_HOST:-127.0.0.1}" -p "${DB_PORT:-5432}" -U "${DB_USER:-sigdei_app}" -d "${TARGET_DB}" --clean --if-exists --no-owner "${BACKUP_FILE}"
unset PGPASSWORD
echo "RESTORE_OK em ${TARGET_DB}."
