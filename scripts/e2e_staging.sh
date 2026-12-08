#!/usr/bin/env bash
# Run all e2e suites against the DEPLOYED stack (docker-compose.prod.yml behind Caddy/HTTPS)
# instead of the dev stack. Deploy first:
#   DEPLOY_ENVIRONMENT=staging bash scripts/deploy.sh
#   bash scripts/e2e_staging.sh
set -euo pipefail
cd "$(dirname "$0")/.."

export COMPOSE_FILE="docker-compose.prod.yml:docker-compose.e2e.yml"
export COMPOSE_PATH_SEPARATOR=":"
export COMPOSE_ENV_FILES="${ENV_FILE:-.env.prod}"
export ENV_FILE="${ENV_FILE:-.env.prod}"
export E2E_BASE_URL="${SITE_URL:-https://localhost:8443}"
export E2E_API_URL="http://localhost:8000"
export SITE_URL="$E2E_BASE_URL"
export DEPLOY_ENVIRONMENT=staging  # the suites log in with mock auth (refused in production)

# Apply the test-only port mapping to the backend (no rebuild).
docker compose up -d --no-build --wait backend >/dev/null
trap 'docker compose -f docker-compose.prod.yml --env-file "$ENV_FILE" up -d --no-build backend >/dev/null' EXIT

bash scripts/e2e_all.sh
