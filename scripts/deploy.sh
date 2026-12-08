#!/usr/bin/env bash
# Local "production" deployment (laptop or VirtualBox VM) with docker-compose.prod.yml.
#
#   bash scripts/deploy.sh                              # production (needs real Google login)
#   DEPLOY_ENVIRONMENT=staging bash scripts/deploy.sh   # prod hardening + mock login (demo, CI)
#   MONITORING=1 bash scripts/deploy.sh                 # also start Prometheus + Grafana
#   bash scripts/deploy.sh down                         # stop (data volume is kept)
#
# Secrets come from ENV_FILE (default .env.prod; create it with: bash scripts/gen-env.sh).
# Fails (and deploys nothing) if that file is missing or still holds placeholder secrets.
set -euo pipefail
cd "$(dirname "$0")/.."

ENV_FILE="${ENV_FILE:-.env.prod}"
export ENV_FILE
COMPOSE=(docker compose -f docker-compose.prod.yml --env-file "$ENV_FILE")
[[ "${MONITORING:-0}" == "1" ]] && COMPOSE+=(--profile monitoring)
SITE_URL="${SITE_URL:-https://localhost:${HTTPS_PORT:-8443}}"
export SITE_URL

if [[ "${1:-}" == "down" ]]; then
  "${COMPOSE[@]}" --profile monitoring down
  exit 0
fi

fail() { echo "deploy: $*" >&2; exit 1; }

# ---- pre-flight: configuration must be safe before anything starts ----
[[ -f "$ENV_FILE" ]] || fail "$ENV_FILE not found (create it: bash scripts/gen-env.sh $ENV_FILE)"
env_value() { grep -E "^$1=" "$ENV_FILE" | tail -n1 | cut -d= -f2-; }
for var in JWT_SECRET AUTH_SECRET POSTGRES_PASSWORD; do
  value="$(env_value "$var")"
  [[ -n "$value" && "$value" != change_me* && ${#value} -ge 16 ]] \
    || fail "$var in $ENV_FILE is missing, a placeholder or too short"
done
if [[ "${DEPLOY_ENVIRONMENT:-production}" == "production" && "$(env_value AUTH_MODE)" == "mock" ]]; then
  fail "AUTH_MODE=mock is not allowed in production (use DEPLOY_ENVIRONMENT=staging for demos)"
fi
if [[ "${MONITORING:-0}" == "1" ]]; then
  grafana_pw="${GRAFANA_ADMIN_PASSWORD:-$(env_value GRAFANA_ADMIN_PASSWORD)}"
  [[ ${#grafana_pw} -ge 12 ]] || fail "set GRAFANA_ADMIN_PASSWORD (>= 12 chars) in $ENV_FILE for monitoring"
  export GRAFANA_ADMIN_PASSWORD="$grafana_pw"
fi

echo "deploy: building and starting (${DEPLOY_ENVIRONMENT:-production}) at $SITE_URL"
"${COMPOSE[@]}" up -d --build --wait --wait-timeout 300

# ---- smoke test through the reverse proxy (self-signed local CA -> -k) ----
for path in / /problems /robots.txt /sitemap.xml; do
  code="$(curl -ks -o /dev/null -w '%{http_code}' "$SITE_URL$path" || true)"
  [[ "$code" == "200" ]] || fail "smoke test $path returned $code"
done
headers="$(curl -ksI "$SITE_URL/" || true)"
grep -qi '^strict-transport-security:' <<<"$headers" || fail "HSTS header missing"
grep -qi '^content-security-policy:' <<<"$headers" || fail "CSP header missing"
code="$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:${HTTP_PORT:-8080}/" || true)"
[[ "$code" == "308" || "$code" == "301" ]] || fail "http did not redirect to https ($code)"

echo "deploy: OK -> $SITE_URL"
[[ "${MONITORING:-0}" == "1" ]] && echo "deploy: Grafana -> http://127.0.0.1:3001 (user admin)"
exit 0
