#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(tr -d '[:space:]' < "${REPO_ROOT}/VERSION")"
OUT_DIR="${REPO_ROOT}/releases"
mkdir -p "${OUT_DIR}"
ARCHIVE="${OUT_DIR}/sigdei-${VERSION}.tar.gz"

tar -czf "${ARCHIVE}" -C "${REPO_ROOT}" \
  --exclude="__pycache__" --exclude=".venv" --exclude="*.pyc" \
  --exclude=".env" --exclude="*.sqlite3" --exclude="*.dump" --exclude="staticfiles" \
  sistema docs scripts deployment deploy .env.example .gitignore AGENTS.md README.md VERSION CHANGELOG.md

sha256sum "${ARCHIVE}" > "${ARCHIVE}.sha256"
echo "PACKAGE_OK: ${ARCHIVE}"
