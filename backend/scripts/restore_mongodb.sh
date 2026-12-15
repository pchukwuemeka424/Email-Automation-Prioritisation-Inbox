#!/usr/bin/env bash
# Restore MongoDB from a mongodump tar.gz created by backup_mongodb.sh
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <backup.tar.gz>"
  exit 1
fi

ARCHIVE="$1"
MONGODB_URI="${MONGODB_URI:-mongodb://mongodb:27017}"
MONGODB_DB="${MONGODB_DB:-inbox_sentinel}"
TMP=$(mktemp -d)

trap 'rm -rf "${TMP}"' EXIT

tar -xzf "${ARCHIVE}" -C "${TMP}"
DUMP_DIR=$(find "${TMP}" -type d -name "${MONGODB_DB}" | head -n1)
if [[ -z "${DUMP_DIR}" ]]; then
  echo "Could not find dump directory for ${MONGODB_DB}"
  exit 1
fi

echo "Restoring ${DUMP_DIR} → ${MONGODB_DB}"
mongorestore --uri="${MONGODB_URI}" --db="${MONGODB_DB}" --drop "${DUMP_DIR}"
echo "Restore complete. Run application health checks."
