#!/usr/bin/env bash
# Usage: docker compose up -d   (with AUTH_MODE=mock)   then   bash scripts/e2e_auth.sh
# End-to-end Phase 1 auth check against the running compose stack (mock mode).
B=${E2E_BASE_URL:-http://localhost:3000}
DC=${E2E_COMPOSE:-docker compose}  # staging: see scripts/e2e_staging.sh
if [[ $B == https://* ]]; then curl() { command curl -k "$@"; }; fi  # Caddy local CA
J=$(mktemp); J2=$(mktemp)
pass=0; fail=0
ok()   { echo "  PASS  $1"; pass=$((pass+1)); }
bad()  { echo "  FAIL  $1  ($2)"; fail=$((fail+1)); }
check(){ if [ "$2" = "$3" ]; then ok "$1"; else bad "$1" "got '$2' want '$3'"; fi; }
has()  { if printf '%s' "$2" | grep -q -- "$3"; then ok "$1"; else bad "$1" "missing '$3'"; fi; }
hasnt(){ if printf '%s' "$2" | grep -q -- "$3"; then bad "$1" "found '$3'"; else ok "$1"; fi; }
loc()  { curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "$@"; }
csrf() { curl -s -c "$1" -b "$1" $B/api/auth/csrf | sed -E 's/.*"csrfToken":"([^"]+)".*/\1/'; }
# Server action id of the <form> that contains a field named $1 (pages can have several forms,
# e.g. the navbar's sign-out form).
aidfor(){ perl -0ne 'while (/<form\b.*?<\/form>/gs) { my $f=$&; if ($f =~ /name="\Q'"$1"'\E"/ && $f =~ /name="(\$ACTION_ID_[^"]+)"/) { print $1; exit } }'; }
aid()  { aidfor callbackUrl; }
login(){ # jar email name callbackUrl  -- submits the real /login form (server action), like a browser
  local a; a=$(curl -s -b "$1" "$B/login" | aid)
  curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -c "$1" -b "$1" -H "Origin: $B" -X POST "$B/login" \
    -F "$a=" -F "email=$2" -F "name=$3" -F "callbackUrl=$4"
}

echo "== Anonymous access"
check "protected /dashboard -> /login"      "$(loc $B/dashboard)"       "307 $B/login?callbackUrl=%2Fdashboard"
check "protected /onboarding -> /login"     "$(loc $B/onboarding)"      "307 $B/login?callbackUrl=%2Fonboarding"
check "protected /problems/new -> /login"   "$(loc $B/problems/new)"    "307 $B/login?callbackUrl=%2Fproblems%2Fnew"
check "public / is open"                    "$(loc $B/)"                "200 "
html=$(curl -s $B/login)
has   "login page shows mock form"          "$html" "Continue with mock Google"
check "session endpoint anonymous = null"   "$(curl -s $B/api/auth/session)" "null"

echo "== Invalid login"
r=$(login "$J2" "not-an-email" "X" "/dashboard")
has   "bad email -> CredentialsSignin error" "$r" "error=CredentialsSignin"
check "no session after bad login"          "$(curl -s -b "$J2" $B/api/auth/session)" "null"

echo "== Mock Google login (new user)"
EMAIL="e2e-$(date +%s)@example.com"
r=$(login "$J" "$EMAIL" "E2E Student" "/dashboard")
check "login redirects to callbackUrl"      "$r" "303 $B/dashboard"
grep -q "authjs.session-token" "$J" && ok "session cookie set" || bad "session cookie set" "no cookie"
grep "authjs.session-token" "$J" | grep -q "#HttpOnly_" && ok "session cookie is HttpOnly" || bad "HttpOnly" "flag missing"
s=$(curl -s -b "$J" $B/api/auth/session)
has   "session has user name"               "$s" '"name":"E2E Student"'
has   "session role is null"                "$s" '"role":null'
hasnt "session does NOT expose app JWT"     "$s" "eyJ"
hasnt "session does NOT expose accessToken" "$s" "accessToken"
hasnt "session does NOT expose email"       "$s" "$EMAIL"

echo "== Onboarding gate"
check "no role: /dashboard -> /onboarding"  "$(loc -b "$J" $B/dashboard)" "307 $B/onboarding"
check "no role: / -> /onboarding"           "$(loc -b "$J" $B/)"          "307 $B/onboarding"
ob=$(curl -s -b "$J" $B/onboarding)
has   "onboarding greets user"              "$ob" "E2E Student"
AID=$(printf '%s' "$ob" | aidfor role)
[ -n "$AID" ] && ok "found server action id" || bad "found server action id" "none"

echo "== Server action CSRF protection"
c=$(curl -s -o /dev/null -w '%{http_code}' -c "$J" -b "$J" -H "Origin: https://evil.example.com" -X POST "$B/onboarding" -F "$AID=" -F "role=submitter")
echo "        (cross-site action HTTP status: $c)"
has   "cross-site server action rejected (role still null)" "$(curl -s -b "$J" $B/api/auth/session)" '"role":null'

echo "== Choose role = student (server action)"
r=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -c "$J" -b "$J" -H "Origin: $B" -X POST "$B/onboarding" -F "$AID=" -F "role=student")
has   "student role redirects to profile setup" "$r" "/settings?welcome=1"
s=$(curl -s -b "$J" $B/api/auth/session)
has   "session role updated to student"     "$s" '"role":"student"'
d=$(curl -s -b "$J" $B/dashboard)
has   "dashboard shows Student (from backend /me)" "$d" "Student</strong>"
check "role set: /onboarding -> /dashboard" "$(loc -b "$J" $B/onboarding)" "307 $B/dashboard"
check "role set: /login -> /dashboard"      "$(loc -b "$J" $B/login)"      "307 $B/dashboard"

echo "== Choosing a role again is ignored (role is set once)"
curl -s -o /dev/null -c "$J" -b "$J" -H "Origin: $B" -X POST "$B/onboarding" -F "$AID=" -F "role=submitter"
has   "role still student"                  "$(curl -s -b "$J" $B/api/auth/session)" '"role":"student"'

echo "== Returning user"
J3=$(mktemp)
login "$J3" "$EMAIL" "Other Name" "/dashboard" >/dev/null
has   "same account, role kept"             "$(curl -s -b "$J3" $B/api/auth/session)" '"role":"student"'

echo "== Security"
J4=$(mktemp); r=$(login "$J4" "redirect-$(date +%s)@example.com" "R" "https://evil.example.com/steal")
hasnt "open redirect blocked"               "$r" "evil.example.com"
J5=$(mktemp); cp "$J" "$J5"; sed -i -E 's/(authjs\.session-token\t)(.{10})/\1XXXXXXXXXX/' "$J5"
check "tampered cookie -> treated as anonymous" "$(curl -s -b "$J5" $B/api/auth/session)" "null"
check "tampered cookie: /dashboard -> /login" "$(loc -b "$J5" $B/dashboard)" "307 $B/login?callbackUrl=%2Fdashboard"
check "backend /me without token = 401"     "$(curl -s -o /dev/null -w '%{http_code}' ${E2E_API_URL:-http://localhost:8000}/api/v1/me)" "401"
check "backend rejects forged id_token"     "$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{"id_token":"eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ4In0.forgedsignatureforged"}' ${E2E_API_URL:-http://localhost:8000}/api/v1/auth/google)" "401"  # gitleaks:allow (fake forged JWT for a negative test)

echo "== Sign out"
t=$(csrf "$J")
curl -s -o /dev/null -c "$J" -b "$J" -X POST $B/api/auth/signout --data-urlencode "csrfToken=$t"
check "session gone after sign-out"         "$(curl -s -b "$J" $B/api/auth/session)" "null"
check "dashboard protected again"           "$(loc -b "$J" $B/dashboard)" "307 $B/login?callbackUrl=%2Fdashboard"

rm -f "$J" "$J2" "$J3" "$J4" "$J5"
echo; echo "RESULT: $pass passed, $fail failed"
[ $fail -eq 0 ]
