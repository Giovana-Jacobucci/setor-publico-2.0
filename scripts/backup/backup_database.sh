#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
[ -f "${REPO_ROOT}/.env" ] && set -a && source "${REPO_ROOT}/.env" && set +a

DB_NAME="${DB_NAME:-sigdei}"
DB_USER="${DB_USER:-sigdei_app}"
DB_HOST="${DB_HOST:-127.0.0.1}"
DB_PORT="${DB_PORT:-5432}"
BACKUP_DIR="${BACKUP_DIRECTORY:-${REPO_ROOT}/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"
TS="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="${BACKUP_DIR}/${DB_NAME}_${TS}.dump"

export PGPASSWORD="${DB_PASSWORD:-}"
pg_dump -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -Fc -f "${OUT_FILE}" "${DB_NAME}"
unset PGPASSWORD

if [ ! -s "${OUT_FILE}" ]; then
  echo "ERRO: Arquivo de backup vazio." >&2
  exit 1
fi

sha256sum "${OUT_FILE}" > "${OUT_FILE}.sha256"
find "${BACKUP_DIR}" -name "*.dump" -mtime "+${RETENTION_DAYS}" -exec rm -f {} {}.sha256 \;
echo "BACKUP_OK: ${OUT_FILE}"
