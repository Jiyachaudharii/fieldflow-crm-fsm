#!/usr/bin/env bash
# Build (or rebuild) the FieldFlow schema, seed data and run the DB tests
# inside the local Docker Oracle container started by docker-compose.yml.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose up -d
echo "Waiting for Oracle to be healthy..."
until [ "$(docker inspect -f '{{.State.Health.Status}}' fieldflow-oracle)" = "healthy" ]; do sleep 5; done
echo exit | docker exec -i -w /fieldflow/database fieldflow-oracle \
  bash -c 'sqlplus -s -L "$APP_USER/$APP_USER_PASSWORD@FREEPDB1" @run_all.sql' | grep -vE '^(Dropped|1 row created\.)$|^$'
