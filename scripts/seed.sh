#!/usr/bin/env bash
# Load demo data (8 problems, 4 submitters, 3 students with profiles, 4 projects) into the
# RUNNING stack: the prod stack if it is up, otherwise the dev stack. Safe to run again: nothing
# is duplicated, and pending/failed AI analyses are retried.
#
#   bash scripts/seed.sh             # AI analyses with the stack's AI_MODE
#   bash scripts/seed.sh --no-wait   # skip the 70 s gaps between analyses (they're only added
#                                    # for AI_MODE=groq, to stay under the free-tier token limit)
#
# Seed users can sign in with mock login (AUTH_MODE=mock) using their email, e.g.
# ayesha.khan@example.com (submitter) or hamza.raza@example.com (student). See scripts/seed.py.
set -euo pipefail
cd "$(dirname "$0")/.."

running="$(docker ps --format '{{.Names}}' || true)"
if [[ $'\n'"$running"$'\n' == *$'\n'"problemhub-prod-backend-1"$'\n'* ]]; then
  ENV_FILE="${ENV_FILE:-.env.prod}"
  export ENV_FILE
  COMPOSE=(docker compose -f docker-compose.prod.yml --env-file "$ENV_FILE")
  echo "seed: target = prod stack (docker-compose.prod.yml)"
else
  COMPOSE=(docker compose)
  echo "seed: target = dev stack (docker-compose.yml)"
fi

if ! "${COMPOSE[@]}" ps --status running --services 2>/dev/null | grep -qx backend; then
  echo "seed: the backend is not running. Start a stack first:" >&2
  echo "  dev:  docker compose up -d" >&2
  echo "  prod: DEPLOY_ENVIRONMENT=staging bash scripts/deploy.sh" >&2
  exit 1
fi

# The script is piped in over stdin: nothing is copied into the (read-only) container.
"${COMPOSE[@]}" exec -T backend python - "$@" < scripts/seed.py
