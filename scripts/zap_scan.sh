#!/usr/bin/env bash
# DAST: OWASP ZAP baseline scan (passive, safe) against the deployed stack.
# Runs inside the stack's "edge" Docker network and scans https://caddy:8443 (the reverse proxy),
# so it works the same on a laptop and in CI. Fails on any Medium or High alert.
#
#   DEPLOY_ENVIRONMENT=staging bash scripts/deploy.sh && bash scripts/zap_scan.sh
#   Reports: reports/zap/zap-report.{html,json,md}
set -euo pipefail
cd "$(dirname "$0")/.."

ZAP_IMAGE="zaproxy/zap-stable:2.16.1"
TARGET="${ZAP_TARGET:-https://caddy:8443}"
NETWORK="${ZAP_NETWORK:-problemhub-prod_edge}"
OUT="reports/zap"
mkdir -p "$OUT"
chmod 777 "$OUT" 2>/dev/null || true # ZAP runs as uid 1000 inside its container

# -I: don't fail on warnings by exit code; we apply our own threshold below from the JSON.
# -c: rule overrides with justifications (infra/zap/rules.tsv).
MSYS_NO_PATHCONV=1 docker run --rm --network "$NETWORK" \
  -v "$(pwd -W 2>/dev/null || pwd)/$OUT:/zap/wrk:rw" \
  -v "$(pwd -W 2>/dev/null || pwd)/infra/zap/rules.tsv:/zap/wrk/rules.tsv:ro" \
  "$ZAP_IMAGE" zap-baseline.py -t "$TARGET" -m 2 -I -c rules.tsv \
  -r zap-report.html -J zap-report.json -w zap-report.md || true

[[ -s "$OUT/zap-report.json" ]] || { echo "zap: no report produced" >&2; exit 1; }

# Gate: fail on any Medium/High alert unless listed (with reason) in infra/zap/accepted-risks.tsv.
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W 2>/dev/null || pwd):/w" -w /w python:3.12-alpine   python scripts/zap_gate.py "$OUT/zap-report.json" infra/zap/accepted-risks.tsv
