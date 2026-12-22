#!/usr/bin/env bash
set -euo pipefail

# Backup harian SQLite yang aman untuk mode WAL (retensi 14 hari).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DB_FILE="${SCRIPT_DIR}/data/money_tracker.db"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/dompet-ai}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"

if [[ ! -f "${DB_FILE}" ]]; then
  echo "Skip: database belum ada di ${DB_FILE}"
  exit 0
fi

mkdir -p "${BACKUP_DIR}"
STAMP="$(date +%F_%H%M%S)"
OUT_FILE="${BACKUP_DIR}/money_tracker_${STAMP}.db"

sqlite3 "${DB_FILE}" ".backup '${OUT_FILE}'"
chmod 600 "${OUT_FILE}"
find "${BACKUP_DIR}" -name 'money_tracker_*.db' -type f -mtime +"${RETENTION_DAYS}" -delete

echo "OK: backup tersimpan di ${OUT_FILE}"
