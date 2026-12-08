#!/usr/bin/env bash
# Phase 2 end-to-end checks: student profile API + server-rendered public profile page.
# Usage: docker compose up -d   (AUTH_MODE=mock)   then   bash scripts/e2e_profile.sh
set -u
cd "$(dirname "$0")/.."
B=${E2E_BASE_URL:-http://localhost:3000}
DC=${E2E_COMPOSE:-docker compose}  # staging: see scripts/e2e_staging.sh
if [[ $B == https://* ]]; then curl() { command curl -k "$@"; }; fi  # Caddy local CA
API=${E2E_API_URL:-http://localhost:8000}/api/v1
SECRET=$(grep '^MOCK_GOOGLE_SECRET=' "${ENV_FILE:-.env}" | cut -d= -f2-)
pass=0; fail=0
ok()   { echo "  PASS  $1"; pass=$((pass+1)); }
bad()  { echo "  FAIL  $1  ($2)"; fail=$((fail+1)); }
check(){ if [ "$2" = "$3" ]; then ok "$1"; else bad "$1" "got '$2' want '$3'"; fi; }
has()  { if printf '%s' "$2" | grep -q -- "$3"; then ok "$1"; else bad "$1" "missing '$3'"; fi; }
hasnt(){ if printf '%s' "$2" | grep -q -- "$3"; then bad "$1" "found '$3'"; else ok "$1"; fi; }
b64url(){ openssl base64 -A | tr '+/' '-_' | tr -d '='; }

# Mint a Google-shaped ID token signed with MOCK_GOOGLE_SECRET (same as the frontend's mock provider).
mock_id_token() { # email name
  local now h p s; now=$(date +%s)
  h=$(printf '{"alg":"HS256","typ":"JWT"}' | b64url)
  p=$(printf '{"iss":"https://mock-google.problemhub.local","aud":"problemhub-mock-client","sub":"e2e-%s","email":"%s","email_verified":true,"name":"%s","iat":%d,"exp":%d}' \
      "$1" "$1" "$2" "$now" "$((now+300))" | b64url)
  s=$(printf '%s.%s' "$h" "$p" | openssl dgst -sha256 -hmac "$SECRET" -binary | b64url)
  printf '%s.%s.%s' "$h" "$p" "$s"
}
api_login() { # email name -> prints app JWT
  curl -s -X POST "$API/auth/google" -H 'Content-Type: application/json' \
    -d "{\"id_token\":\"$(mock_id_token "$1" "$2")\"}" | sed -E 's/.*"access_token":"([^"]+)".*/\1/'
}
code() { curl -s -o /dev/null -w '%{http_code}' "$@"; }

TS=$(date +%s)
EMAIL="student-$TS@example.com"; USER="e2e_$TS"

echo "== Student signs up and creates a profile (API)"
T=$(api_login "$EMAIL" "Sara Ahmed")
[ ${#T} -gt 50 ] && ok "got app JWT from mock Google token" || bad "login" "$T"
check "set role student" "$(code -X POST "$API/me/role" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' -d '{"role":"student"}')" "200"
BODY=$(cat <<EOF
{"name":"Sara Ahmed","username":"${USER^^}","bio":"I build tools for <b>small</b> shops.","university":"NUST",
 "degree":"BS Software Engineering","skills":["Next.js","FastAPI","next.js"],
 "github_url":"https://github.com/sara","portfolio_url":"https://sara.dev"}
EOF
)
r=$(curl -s -X PUT "$API/me/profile" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' -d "$BODY")
has   "profile saved, username lowercased" "$r" "\"username\":\"$USER\""
has   "duplicate skill removed" "$r" '"skills":\["Next.js","FastAPI"\]'

echo "== Validation & authorization"
check "javascript: URL rejected (422)" "$(code -X PUT "$API/me/profile" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' -d '{"name":"X","username":"xyz_ok","portfolio_url":"javascript:alert(1)"}')" "422"
T2=$(api_login "other-$TS@example.com" "Other")
curl -s -o /dev/null -X POST "$API/me/role" -H "Authorization: Bearer $T2" -H 'Content-Type: application/json' -d '{"role":"student"}'
check "duplicate username rejected (409)" "$(code -X PUT "$API/me/profile" -H "Authorization: Bearer $T2" -H 'Content-Type: application/json' -d "{\"name\":\"O\",\"username\":\"$USER\"}")" "409"
T3=$(api_login "sub-$TS@example.com" "Submitter")
curl -s -o /dev/null -X POST "$API/me/role" -H "Authorization: Bearer $T3" -H 'Content-Type: application/json' -d '{"role":"submitter"}'
check "submitter cannot create profile (403)" "$(code -X PUT "$API/me/profile" -H "Authorization: Bearer $T3" -H 'Content-Type: application/json' -d '{"name":"S","username":"sub_user"}')" "403"
check "no token (401)" "$(code -X PUT "$API/me/profile" -H 'Content-Type: application/json' -d '{"name":"S","username":"anon"}')" "401"

echo "== Public API"
p=$(curl -s "$API/students/$USER")
has   "public API returns profile" "$p" '"name":"Sara Ahmed"'
hasnt "public API has no email" "$p" "$EMAIL"
hasnt "public API has no email field" "$p" '"email"'
check "unknown student 404" "$(code "$API/students/nobody_$TS")" "404"

echo "== Public page (server-rendered, works without JavaScript)"
html=$(curl -s "$B/students/$USER")
check "page 200 without login" "$(code "$B/students/$USER")" "200"
has   "name in HTML" "$html" "Sara Ahmed"
has   "username in HTML" "$html" "@$USER"
has   "university in HTML" "$html" "NUST"
has   "skill in HTML" "$html" "FastAPI"
has   "<title> set" "$html" "<title>Sara Ahmed (@$USER) | ProblemHub</title>"
has   "canonical URL" "$html" "rel=\"canonical\" href=\"$B/students/$USER\""
has   "external links are nofollow/noopener" "$html" 'rel="noopener noreferrer nofollow ugc"'
hasnt "no email in HTML" "$html" "$EMAIL"
hasnt "bio HTML is escaped (no raw <b>)" "$html" "<b>small</b>"
has   "bio shown as text" "$html" "&lt;b&gt;small&lt;/b&gt;"
check "case-insensitive URL works" "$(code "$B/students/${USER^^}")" "200"
# Streaming (Cache Components) keeps HTTP 200 for a not-found inside <Suspense>;
# Next.js renders the not-found UI and injects noindex. See docs/DECISIONS.md.
nf=$(curl -s "$B/students/nobody_$TS")
has   "unknown student -> not-found page" "$nf" "Page not found"
has   "unknown student -> noindex" "$nf" '<meta name="robots" content="noindex"/>'
has   "invalid username -> not-found page" "$(curl -s "$B/students/bad-name!")" "Page not found"
hasnt "real profile is indexable" "$html" 'content="noindex"'

echo "== Profile form via the UI (login form -> onboarding -> saveProfile server action)"
J=$(mktemp)
action_id() { $DC exec -T frontend node -e "const m=require('/app/.next/server/server-reference-manifest.json').node; for (const [id,v] of Object.entries(m)) if (v.exportedName==='$1') console.log(id)"; }
form_aid() { perl -0ne 'while (/<form\b.*?<\/form>/gs) { my $f=$&; if ($f =~ /name="\Q'"$1"'\E"/ && $f =~ /name="(\$ACTION_ID_[^"]+)"/) { print $1; exit } }'; }
UEMAIL="ui-$TS@example.com"; UUSER="ui_$TS"
a=$(curl -s "$B/login" | form_aid callbackUrl)
curl -s -o /dev/null -c "$J" -b "$J" -H "Origin: $B" -X POST "$B/login" -F "$a=" -F "email=$UEMAIL" -F "name=Hamza Ali" -F "callbackUrl=/dashboard"
a=$(curl -s -b "$J" "$B/onboarding" | form_aid role)
r=$(curl -s -o /dev/null -w '%{redirect_url}' -c "$J" -b "$J" -H "Origin: $B" -X POST "$B/onboarding" -F "$a=" -F "role=student")
has   "student is sent to profile setup" "$r" "/settings?welcome=1"
s=$(curl -s -b "$J" "$B/settings?welcome=1")
has   "setup page shows form" "$s" "Set up your student profile"
SAVE=$(action_id saveProfile)
save() { # json -> RSC response
  curl -s -c "$J" -b "$J" -X POST "$B/settings" -H "Origin: $B" -H "Next-Action: $SAVE" \
    -H "Accept: text/x-component" -H "Content-Type: text/plain;charset=UTF-8" --data "[$1]"
}
r=$(save "{\"name\":\"Hamza Ali\",\"username\":\"$UUSER\",\"bio\":\"Loves data.\",\"university\":\"LUMS\",\"degree\":\"BSc CS\",\"skills\":[\"Python\",\"SQL\"],\"github_url\":\"\",\"portfolio_url\":\"\"}")
has   "saveProfile returns ok" "$r" '"ok":true'
check "public page live immediately" "$(code "$B/students/$UUSER")" "200"
has   "public page shows saved data" "$(curl -s "$B/students/$UUSER")" "LUMS"
# Next writes the cache entry for that view asynchronously; a save in the same few ms can race it.
# A human never edits that fast, so wait a moment like a real user would. The deployed stack
# (read-only container, cache on tmpfs) needs a few seconds for that write: 1 s was not enough.
sleep 5
r=$(save "{\"name\":\"Hamza A.\",\"username\":\"$UUSER\",\"bio\":\"Updated bio text\",\"university\":\"LUMS\",\"degree\":\"\",\"skills\":[],\"github_url\":\"\",\"portfolio_url\":\"\"}")
has   "update returns ok" "$r" '"ok":true'
has   "edit visible at once (updateTag, no 60s wait)" "$(curl -s "$B/students/$UUSER")" "Updated bio text"
has   "session name refreshed" "$(curl -s -b "$J" "$B/api/auth/session")" '"name":"Hamza A."'
r=$(save "{\"name\":\"Hamza\",\"username\":\"$USER\",\"bio\":\"\",\"university\":\"\",\"degree\":\"\",\"skills\":[],\"github_url\":\"\",\"portfolio_url\":\"\"}")
has   "taken username -> field error" "$r" '"field":"username"'
r=$(save "{\"name\":\"Hamza\",\"username\":\"$UUSER\",\"bio\":\"\",\"university\":\"\",\"degree\":\"\",\"skills\":[],\"github_url\":\"javascript:alert(1)\",\"portfolio_url\":\"\"}")
has   "malicious URL rejected by server action" "$r" '"ok":false'
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -X POST "$B/settings" -H "Origin: $B" -H "Next-Action: $SAVE" \
     -H "Accept: text/x-component" -H "Content-Type: text/plain;charset=UTF-8" \
     --data '[{"name":"X","username":"anon_user","bio":"","university":"","degree":"","skills":[],"github_url":"","portfolio_url":""}]')
check "saveProfile without session -> blocked by proxy" "$r" "307 $B/login?callbackUrl=%2Fsettings"
check "...and nothing was created" "$(code "$API/students/anon_user")" "404"
rm -f "$J"

echo "== Settings page protected"
check "/settings anonymous -> login" "$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "$B/settings")" "307 $B/login?callbackUrl=%2Fsettings"

echo; echo "RESULT: $pass passed, $fail failed"
[ $fail -eq 0 ]
