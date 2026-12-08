#!/usr/bin/env bash
# Phase 3 end-to-end checks: problems CRUD through the real UI (server actions) + public pages.
# Usage: docker compose up -d   (AUTH_MODE=mock)   then   bash scripts/e2e_problems.sh
set -u
cd "$(dirname "$0")/.."
B=${E2E_BASE_URL:-http://localhost:3000}
DC=${E2E_COMPOSE:-docker compose}  # staging: see scripts/e2e_staging.sh
if [[ $B == https://* ]]; then curl() { command curl -k "$@"; }; fi  # Caddy local CA
API=${E2E_API_URL:-http://localhost:8000}/api/v1
pass=0; fail=0
ok()   { echo "  PASS  $1"; pass=$((pass+1)); }
bad()  { echo "  FAIL  $1  ($2)"; fail=$((fail+1)); }
check(){ if [ "$2" = "$3" ]; then ok "$1"; else bad "$1" "got '$2' want '$3'"; fi; }
has()  { if printf '%s' "$2" | grep -q -- "$3"; then ok "$1"; else bad "$1" "missing '$3'"; fi; }
hasnt(){ if printf '%s' "$2" | grep -q -- "$3"; then bad "$1" "found '$3'"; else ok "$1"; fi; }
lc() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }  # header names: case-insensitive (HTTP)
code() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
form_aid() { perl -0ne 'while (/<form\b.*?<\/form>/gs) { my $f=$&; if ($f =~ /name="\Q'"$1"'\E"/ && $f =~ /name="(\$ACTION_ID_[^"]+)"/) { print $1; exit } }'; }
action_id() { $DC exec -T frontend node -e "const m=require('/app/.next/server/server-reference-manifest.json').node; for (const [id,v] of Object.entries(m)) if (v.exportedName==='$1') console.log(id)"; }
signup() { # jar email name role
  local a; a=$(curl -s "$B/login" | form_aid callbackUrl)
  curl -s -o /dev/null -c "$1" -b "$1" -H "Origin: $B" -X POST "$B/login" -F "$a=" -F "email=$2" -F "name=$3" -F "callbackUrl=/dashboard"
  a=$(curl -s -b "$1" "$B/onboarding" | form_aid role)
  curl -s -o /dev/null -c "$1" -b "$1" -H "Origin: $B" -X POST "$B/onboarding" -F "$a=" -F "role=$4"
}
act() { # jar page actionId jsonArgs -> prints response headers+body
  curl -s -i -c "$1" -b "$1" -X POST "$B$2" -H "Origin: $B" -H "Next-Action: $3" \
    -H "Accept: text/x-component" -H "Content-Type: text/plain;charset=UTF-8" --data "$4"
}

TS=$(date +%s)
OWNER=$(mktemp); OTHER=$(mktemp); STUDENT=$(mktemp)
signup "$OWNER"   "owner-$TS@example.com"   "Nadia Owner"   submitter
signup "$OTHER"   "other-$TS@example.com"   "Omar Other"    submitter
signup "$STUDENT" "stud-$TS@example.com"    "Sami Student"  student
CREATE=$(action_id createProblem); UPDATE=$(action_id updateProblem); DELETE=$(action_id deleteProblem)
TITLE="Clinic queue management $TS"
DESC='Patients wait for hours at our small clinic. <script>alert("xss")</script> We need a simple token system.'
PROBLEM=$(printf '{"title":"%s","description":"%s","category":"healthcare-wellbeing","wants_to_buy":true,"estimated_budget":"300","budget_currency":"PKR"}' "$TITLE" "${DESC//\"/\\\"}")

echo "== Submit page"
has   "submitter sees the form" "$(curl -s -b "$OWNER" "$B/problems/new")" "Submit problem"
has   "student can open the submit form too" "$(curl -s -b "$STUDENT" "$B/problems/new")" "Submit problem"
check "anonymous -> login" "$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "$B/problems/new")" "307 $B/login?callbackUrl=%2Fproblems%2Fnew"

echo "== Create via server action"
r=$(act "$OWNER" /problems/new "$CREATE" "[$PROBLEM]")
SLUG=$(printf '%s' "$r" | grep -i '^x-action-redirect:' | sed -E 's#.*/problems/([a-z0-9-]+).*#\1#' | tr -d '\r')
has   "redirects to the new problem page" "$(lc "$r")" "x-action-redirect: /problems/$SLUG?created=1"
[[ "$SLUG" =~ ^clinic-queue-management-$TS-[a-z0-9]{6}$ ]] && ok "SEO slug: $SLUG" || bad "slug format" "$SLUG"
r=$(act "$STUDENT" /problems/new "$CREATE" "[${PROBLEM/Clinic queue management/Hostel mess queue}]")
SSLUG=$(printf '%s' "$r" | grep -i '^x-action-redirect:' | sed -E 's#.*/problems/([a-z0-9-]+).*#\1#' | tr -d '\r')
has   "student can post a problem" "$(lc "$r")" "x-action-redirect: /problems/hostel-mess-queue"
SP=$(curl -s -b "$STUDENT" "$B/problems/$SSLUG")
has   "student owner sees Edit on own problem" "$SP" "/problems/$SSLUG/edit"
hasnt "no Showcase button on own problem" "$SP" "Showcase Your Project"
has   "showcase page blocks own problem" "$(curl -s -b "$STUDENT" "$B/problems/$SSLUG/showcase")" "This is your own problem"
has   "student dashboard lists own problems" "$(curl -s -b "$STUDENT" "$B/dashboard")" "My problems"
# Exactly what the browser form sends when "interested in buying" is NOT ticked (budget -> null).
r=$(act "$OWNER" /problems/new "$CREATE" '[{"title":"Not buying, just sharing '"$TS"'","description":"A problem posted without any interest in buying a solution.","category":"other","wants_to_buy":false,"estimated_budget":null,"budget_currency":"USD"}]')
has   "submit without buying interest works (regression)" "$(lc "$r")" "x-action-redirect: /problems/"
r=$(act "$OWNER" /problems/new "$CREATE" '[{"title":"short","description":"too short","category":"x","wants_to_buy":false,"estimated_budget":"","budget_currency":"USD"}]')
has   "invalid input refused by server action" "$r" '"ok":false'

echo "== Public problem page (anonymous, server-rendered)"
P=$(curl -s "$B/problems/$SLUG")
check "200 without login" "$(code "$B/problems/$SLUG")" "200"
has   "title" "$P" "$TITLE"
has   "original problem block" "$P" "Submitted by the community"
has   "AI analysis block, separate" "$P" "AI-generated analysis"
has   "analysis pending or done (mock AI is instant)" "$P" 'Analysis in progress\|AI is analysing\|Possible solutions'
has   "category" "$P" "Healthcare and Wellbeing"
has   "submitter display name" "$P" "Nadia Owner"
has   "buying interest + budget" "$P" "Interested in buying a solution"
has   "empty projects state" "$P" "No solutions yet"
has   "anon CTA" "$P" "Sign in to showcase"
hasnt "no email in HTML" "$P" "owner-$TS@example.com"
hasnt "script tag NOT rendered as HTML" "$P" '<script>alert("xss")</script>'
has   "script shown as escaped text" "$P" '&lt;script&gt;'
has   "<title>" "$P" "<title>$TITLE | ProblemHub</title>"
has   "canonical" "$P" "rel=\"canonical\" href=\"$B/problems/$SLUG\""

echo "== Viewer-specific actions"
has   "owner sees Edit" "$(curl -s -b "$OWNER" "$B/problems/$SLUG")" "/problems/$SLUG/edit"
hasnt "other submitter has no Edit" "$(curl -s -b "$OTHER" "$B/problems/$SLUG")" "/problems/$SLUG/edit"
has   "student sees Showcase CTA" "$(curl -s -b "$STUDENT" "$B/problems/$SLUG")" "Showcase Your Project"

echo "== Edit"
has   "owner gets prefilled edit form" "$(curl -s -b "$OWNER" "$B/problems/$SLUG/edit")" "Save changes"
has   "non-owner cannot edit (page)" "$(curl -s -b "$OTHER" "$B/problems/$SLUG/edit")" "can&#x27;t edit this problem"
NEWTITLE="Clinic token queue system $TS"
UPD=$(printf '{"title":"%s","description":"%s","category":"healthcare-wellbeing","wants_to_buy":false,"estimated_budget":"","budget_currency":"USD"}' "$NEWTITLE" "Patients wait for hours; we need SMS token notifications for the queue.")
r=$(act "$OTHER" "/problems/$SLUG/edit" "$UPDATE" "[\"$SLUG\",$UPD]")
has   "non-owner update refused (403)" "$r" "not allowed"
sleep 1
r=$(act "$OWNER" "/problems/$SLUG/edit" "$UPDATE" "[\"$SLUG\",$UPD]")
has   "owner update redirects back" "$(lc "$r")" "x-action-redirect: /problems/$SLUG?updated=1"
P=$(curl -s "$B/problems/$SLUG")
has   "new title visible at once" "$P" "$NEWTITLE"
has   "slug unchanged" "$(code "$B/problems/$SLUG")" "200"
hasnt "budget removed when not buying" "$P" "Interested in buying"

echo "== Browse + dashboard"
L=$(curl -s "$B/problems")
has   "listed on /problems" "$L" "$NEWTITLE"
has   "listed in its category" "$(curl -s "$B/problems?category=healthcare-wellbeing")" "$NEWTITLE"
hasnt "not in other category" "$(curl -s "$B/problems?category=education-learning")" "$NEWTITLE"
check "garbage page param is safe" "$(code "$B/problems?page=-5&category=%3Cscript%3E")" "200"
D=$(curl -s -b "$OWNER" "$B/dashboard")
has   "owner dashboard lists it" "$D" "$NEWTITLE"
has   "dashboard shows analysis status" "$D" 'Analysis queued\|Analysing\|Analysis ready'
hasnt "other submitter's dashboard doesn't" "$(curl -s -b "$OTHER" "$B/dashboard")" "$NEWTITLE"

echo "== API"
has   "categories API" "$(curl -s "$API/categories")" "healthcare-wellbeing"
hasnt "API detail has no email" "$(curl -s "$API/problems/$SLUG")" "@example.com"

echo "== Delete"
r=$(act "$OTHER" "/problems/$SLUG" "$DELETE" "[\"$SLUG\"]")
has   "non-owner delete refused" "$r" "not allowed"
check "still there" "$(code "$API/problems/$SLUG")" "200"
r=$(act "$OWNER" "/problems/$SLUG" "$DELETE" "[\"$SLUG\"]")
has   "owner delete -> dashboard" "$(lc "$r")" "x-action-redirect: /dashboard?deleted=1"
check "gone from API" "$(code "$API/problems/$SLUG")" "404"
has   "page shows not-found" "$(curl -s "$B/problems/$SLUG")" "Page not found"
hasnt "gone from list" "$(curl -s "$B/problems")" "$NEWTITLE"

rm -f "$OWNER" "$OTHER" "$STUDENT"
echo; echo "RESULT: $pass passed, $fail failed"
[ $fail -eq 0 ]
