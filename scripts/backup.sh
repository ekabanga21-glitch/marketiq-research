#!/usr/bin/env bash
set -euo pipefail
cd /app/backend
MONGO_URL=$(python3 -c "from dotenv import dotenv_values; print(dotenv_values('.env')['MONGO_URL'])")
DB_NAME=$(python3 -c "from dotenv import dotenv_values; print(dotenv_values('.env')['DB_NAME'])")
mkdir -p /app/backups
OUT="/app/backups/marketiq-$(date -u +%Y%m%dT%H%M%SZ).archive.gz"
mongodump --uri="$MONGO_URL" --db="$DB_NAME" --archive="$OUT" --gzip --quiet
echo "Backup written to $OUT"
