#!/usr/bin/env bash
# MongoDB backup script for INBOX SENTINEL AI
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/data/backups}"
MONGODB_URI="${MONGODB_URI:-mongodb://mongodb:27017}"
MONGODB_DB="${MONGODB_DB:-inbox_sentinel}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
STAMP=$(date -u +"%Y%m%dT%H%M%SZ")
OUT="${BACKUP_DIR}/${MONGODB_DB}_${STAMP}"

mkdir -p "${BACKUP_DIR}"
echo "Backing up ${MONGODB_DB} to ${OUT}"
mongodump --uri="${MONGODB_URI}" --db="${MONGODB_DB}" --out="${OUT}"
tar -czf "${OUT}.tar.gz" -C "${BACKUP_DIR}" "$(basename "${OUT}")"
rm -rf "${OUT}"

find "${BACKUP_DIR}" -name "${MONGODB_DB}_*.tar.gz" -mtime +"${RETENTION_DAYS}" -delete
echo "Backup complete: ${OUT}.tar.gz"
