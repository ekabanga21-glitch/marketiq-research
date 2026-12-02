#!/usr/bin/env bash
set -euo pipefail
ARCHIVE="${1:?Usage: restore.sh <archive.gz>}"
cd /app/backend
MONGO_URL=$(python3 -c "from dotenv import dotenv_values; print(dotenv_values('.env')['MONGO_URL'])")
DB_NAME=$(python3 -c "from dotenv import dotenv_values; print(dotenv_values('.env')['DB_NAME'])")
read -r -p "Restore $ARCHIVE into database '$DB_NAME' (existing collections replaced)? [y/N] " ok
[[ "$ok" == "y" ]] || { echo "Aborted"; exit 1; }
mongorestore --uri="$MONGO_URL" --archive="$ARCHIVE" --gzip --drop --nsInclude="$DB_NAME.*" --quiet
echo "Restore complete"
