#!/usr/bin/env bash
# Create an env file for the deployment with fresh random secrets (never committed: .env.* is
# gitignored). Starts from .env.example and replaces every secret.
#
#   bash scripts/gen-env.sh            # writes .env.prod (refuses to overwrite)
#   bash scripts/gen-env.sh .env.ci    # e.g. the CI staging deployment
#
# Login stays AUTH_MODE=mock (deploy with DEPLOY_ENVIRONMENT=staging). For production, edit the
# file: AUTH_MODE=google plus GOOGLE_CLIENT_ID / AUTH_GOOGLE_ID / AUTH_GOOGLE_SECRET.
set -euo pipefail
cd "$(dirname "$0")/.."

out="${1:-.env.prod}"
[[ -e "$out" ]] && { echo "gen-env: $out already exists, not overwriting" >&2; exit 1; }

rand() { openssl rand -hex "${1:-32}" | tr -dc '0-9a-f'; } # keep hex only (Windows adds CR)
db_password="$(rand 24)"

sed \
  -e "s|^JWT_SECRET=.*|JWT_SECRET=$(rand)|" \
  -e "s|^AUTH_SECRET=.*|AUTH_SECRET=$(rand)|" \
  -e "s|^MOCK_GOOGLE_SECRET=.*|MOCK_GOOGLE_SECRET=$(rand)|" \
  -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$db_password|" \
  -e "s|^DATABASE_URL=.*|DATABASE_URL=postgresql+psycopg://problemhub:$db_password@db:5432/problemhub|" \
  -e "s|^AUTH_MODE=.*|AUTH_MODE=mock|" \
  -e "s|^AI_MODE=.*|AI_MODE=mock|" \
  -e "s|^EMAIL_MODE=.*|EMAIL_MODE=console|" \
  -e "s|^GRAFANA_ADMIN_PASSWORD=.*|GRAFANA_ADMIN_PASSWORD=$(rand 16)|" \
  .env.example > "$out"
chmod 600 "$out"
echo "gen-env: wrote $out (secrets are random; keep this file private)"
