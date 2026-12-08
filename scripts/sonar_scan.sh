#!/usr/bin/env bash
# Don't run with bash -x: it prints credentials.
# SonarQube (self-hosted Community Build, free) code quality + security analysis with a strict
# quality gate. Same script locally and in CI. Everything runs in Docker.
#
#   bash scripts/sonar_scan.sh                # start server if needed (reused), test, scan
#   STOP_SONAR=1 bash scripts/sonar_scan.sh   # remove the server afterwards (CI)
#
# The server keeps running by default so later runs start fast and you can browse the results.
# UI: http://127.0.0.1:9000 (user admin, password in .env.sonar - gitignored).
# Quality gate "ProblemHub" (overall code): coverage >= 70%, security/reliability/maintainability
# rating A, 0 vulnerabilities, 0 bugs. The scan fails if any condition fails.
#
# Note: never "curl | grep -q" here. Under pipefail, grep -q exiting early can SIGPIPE curl and
# turn a match into a failure. Output is captured into a variable first, then matched.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd -W 2>/dev/null || pwd)"
export MSYS_NO_PATHCONV=1

SONAR_IMAGE="sonarqube:26.11.0.134175-community"
SCANNER_IMAGE="sonarsource/sonar-scanner-cli:11.5"
NET="problemhub-sonar"
URL="http://127.0.0.1:9000"
GATE="ProblemHub"
CONTAINER="problemhub-sonarqube"

# ---- admin password (generated once, kept in a gitignored file) ----
[[ -f .env.sonar ]] || echo "SONAR_ADMIN_PASSWORD=Sq-$(openssl rand -hex 16 | tr -dc '0-9a-f')" > .env.sonar
ADMIN_PW="$(grep '^SONAR_ADMIN_PASSWORD=' .env.sonar | cut -d= -f2-)"

# ---- 1. server ----
networks="$(docker network ls --format '{{.Name}}' || true)"
[[ $'\n'"$networks"$'\n' == *$'\n'"$NET"$'\n'* ]] || docker network create "$NET" >/dev/null
running="$(docker ps --format '{{.Names}}' || true)"
if [[ $'\n'"$running"$'\n' == *$'\n'"$CONTAINER"$'\n'* ]]; then
  echo "sonar: reusing running server"
else
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
  # Bootstrap checks off: the embedded Elasticsearch would otherwise require host sysctl
  # changes (vm.max_map_count). Acceptable for a local/CI analysis server.
  docker run -d --name "$CONTAINER" --network "$NET" -p 127.0.0.1:9000:9000 \
    -e SONAR_ES_BOOTSTRAP_CHECKS_DISABLE=true -v problemhub_sonar_data:/opt/sonarqube/data \
    --security-opt no-new-privileges:true "$SONAR_IMAGE" >/dev/null
fi

echo "sonar: waiting for server (max 5 min)..."
status_json=""
for i in $(seq 1 60); do
  status_json="$(curl -s "$URL/api/system/status" || true)"
  [[ "$status_json" == *'"status":"UP"'* ]] && break
  if [[ "$status_json" == *'"status":"DOWN"'* || "$status_json" == *'"status":"DB_MIGRATION_NEEDED"'* ]]; then
    echo "sonar: server reports a fatal state: $status_json" >&2
    echo "sonar: check: docker logs $CONTAINER" >&2
    exit 1
  fi
  (( i % 6 == 0 )) && echo "sonar: still starting after $((i * 5))s (${status_json:-no response})"
  sleep 5
done
if [[ "$status_json" != *'"status":"UP"'* ]]; then
  echo "sonar: server not up after 5 min: ${status_json:-no response}" >&2
  echo "sonar: check: docker logs $CONTAINER" >&2
  exit 1
fi

# ---- admin login ----
login_ok() { local r; r="$(curl -s -u "admin:$1" "$URL/api/authentication/validate" || true)"; [[ "$r" == *'"valid":true'* ]]; }  # gitleaks:allow (password is a variable, not a literal)
if login_ok "$ADMIN_PW"; then
  :
elif login_ok admin; then
  echo "sonar: first start, replacing the default admin password"
  resp="$(curl -s -w $'\n%{http_code}' -u admin:admin -X POST "$URL/api/users/change_password" \
    --data-urlencode login=admin --data-urlencode previousPassword=admin \
    --data-urlencode "password=$ADMIN_PW" || true)"
  code="${resp##*$'\n'}"
  body="${resp%$'\n'*}"
  if [[ "$code" != "204" && "$code" != "200" ]]; then
    echo "sonar: password change failed: HTTP $code $body" >&2
    exit 1
  fi
  login_ok "$ADMIN_PW" || { echo "sonar: new admin password does not work after change" >&2; exit 1; }
else
  echo "sonar: cannot log in as admin with the password in .env.sonar nor with admin/admin." >&2
  echo "sonar: the data volume probably has an older password. Restore it in .env.sonar, or reset:" >&2
  echo "sonar:   docker rm -f $CONTAINER && docker volume rm problemhub_sonar_data" >&2
  exit 1
fi
api() { curl -s --fail-with-body -u "admin:$ADMIN_PW" -X POST "$URL/api/$1" "${@:2}"; }

# ---- 2. quality gate (idempotent) ----
gate_json="$(curl -s -u "admin:$ADMIN_PW" "$URL/api/qualitygates/show?name=$GATE" || true)"
if [[ "$gate_json" != *'"name"'* ]]; then
  api qualitygates/create --data-urlencode "name=$GATE" >/dev/null
  # metric op threshold: fail when "metric op threshold" is true (ratings: 1=A ... 5=E)
  for cond in "coverage LT 70" "security_rating GT 1" "reliability_rating GT 1" \
    "sqale_rating GT 1" "vulnerabilities GT 0" "bugs GT 0"; do
    read -r metric op error <<<"$cond"
    api qualitygates/create_condition --data-urlencode "gateName=$GATE" \
      --data-urlencode "metric=$metric" --data-urlencode "op=$op" --data-urlencode "error=$error" >/dev/null
  done
fi
api qualitygates/set_as_default --data-urlencode "name=$GATE" >/dev/null

# ---- 3. unit tests with coverage (inputs for the scan) ----
mkdir -p reports/coverage
docker compose --profile test run --rm --user root -v "$ROOT/backend:/app" -v "$ROOT/reports/coverage:/out" \
  backend-test sh -c "pytest -q --cov=app --cov-report=xml:/out/backend-coverage.xml >/dev/null && echo 'sonar: backend tests ok'"
# Coverage paths are relative to /app inside the container; Sonar needs them relative to repo root.
sed -i 's#<source>/app/app</source>#<source>backend/app</source>#' reports/coverage/backend-coverage.xml
docker run --rm -v "$ROOT/frontend:/w" -v problemhub_fe_nm:/w/node_modules -w /w node:24.23.0-alpine \
  sh -c "{ [ -x node_modules/.bin/vitest ] || npm ci --no-audit --no-fund >/dev/null; } &&
    npx vitest run --coverage --coverage.reporter=lcov >/dev/null &&
    sed -i 's#^SF:/w/#SF:frontend/#' coverage/lcov.info && echo 'sonar: frontend tests ok'"
# (npm ci fills an empty node_modules volume, e.g. in CI. The sed runs inside the container
# because coverage/ is created there and may not be writable by the host user.)

# ---- 4. scan (fails if the quality gate fails) ----
TOKEN_NAME="scan-$(date +%s)"
TOKEN="$(api user_tokens/generate --data-urlencode "name=$TOKEN_NAME" | sed -nE 's/.*"token":"([^"]+)".*/\1/p')"
[[ -n "$TOKEN" ]] || { echo "sonar: could not generate an analysis token" >&2; exit 1; }

scan_out="$(docker run --rm --network "$NET" -v "$ROOT:/usr/src" \
  -e SONAR_HOST_URL="http://$CONTAINER:9000" -e SONAR_TOKEN="$TOKEN" \
  "$SCANNER_IMAGE" -Dsonar.working.directory=/tmp/.scannerwork 2>&1 || true)"
api user_tokens/revoke --data-urlencode "name=$TOKEN_NAME" >/dev/null
printf '%s\n' "$scan_out" | grep -E "QUALITY GATE|ANALYSIS SUCCESSFUL|ERROR|EXECUTION" || true

status=0
gate_status="$(curl -s -u "admin:$ADMIN_PW" "$URL/api/qualitygates/project_status?projectKey=problemhub" || true)"
printf '%s\n' "$gate_status" > reports/sonar-gate.json
[[ "$gate_status" == *'"projectStatus":{"status":"OK"'* ]] || status=1
curl -s -u "admin:$ADMIN_PW" \
  "$URL/api/measures/component?component=problemhub&metricKeys=coverage,bugs,vulnerabilities,security_hotspots,code_smells,security_rating,reliability_rating,sqale_rating,duplicated_lines_density,ncloc" \
  > reports/sonar-measures.json
echo "sonar: measures -> reports/sonar-measures.json, gate -> reports/sonar-gate.json"
echo "sonar: quality gate $( ((status == 0)) && echo PASSED || echo FAILED )"

if [[ "${STOP_SONAR:-0}" == "1" ]]; then
  docker rm -f "$CONTAINER" >/dev/null
fi
exit "$status"
