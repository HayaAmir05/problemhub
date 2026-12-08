#!/usr/bin/env bash
# Phases 5+6 end-to-end: search & discovery UI, project showcase, email notification.
# Usage: docker compose up -d   (AUTH_MODE=mock, AI_MODE=mock, EMAIL_MODE=console)   then   bash scripts/e2e_showcase.sh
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
code() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
form_aid() { perl -0ne 'while (/<form\b.*?<\/form>/gs) { my $f=$&; if ($f =~ /name="\Q'"$1"'\E"/ && $f =~ /name="(\$ACTION_ID_[^"]+)"/) { print $1; exit } }'; }
action_id() { $DC exec -T frontend node -e "const m=require('/app/.next/server/server-reference-manifest.json').node; for (const [id,v] of Object.entries(m)) if (v.exportedName==='$1') console.log(id)"; }
signup() { local a; a=$(curl -s "$B/login" | form_aid callbackUrl)
  curl -s -o /dev/null -c "$1" -b "$1" -H "Origin: $B" -X POST "$B/login" -F "$a=" -F "email=$2" -F "name=$3" -F "callbackUrl=/dashboard"
  a=$(curl -s -b "$1" "$B/onboarding" | form_aid role)
  curl -s -o /dev/null -c "$1" -b "$1" -H "Origin: $B" -X POST "$B/onboarding" -F "$a=" -F "role=$4"; }
act() { curl -s -i -c "$1" -b "$1" -X POST "$B$2" -H "Origin: $B" -H "Next-Action: $3" \
    -H "Accept: text/x-component" -H "Content-Type: text/plain;charset=UTF-8" --data "$4"; }
redir() { printf '%s' "$1" | grep -i '^x-action-redirect:' | tr -d '\r' | sed -E 's/^[^:]+: //'; }

TS=$(date +%s); OWNER=$(mktemp); STU=$(mktemp); STU2=$(mktemp)
signup "$OWNER" "sc-owner-$TS@example.com" "Hina Owner" submitter
signup "$STU" "sc-stud-$TS@example.com" "Usman Student" student
signup "$STU2" "sc-stud2-$TS@example.com" "Other Student" student
CREATE_P=$(action_id createProblem); SAVE=$(action_id saveProfile)
CREATE=$(action_id createProject); UPDATE=$(action_id updateProject); DELETE=$(action_id deleteProject)

echo "== Phase 5: search & discovery"
r=$(act "$OWNER" /problems/new "$CREATE_P" '[{"title":"Bakery wastage tracker '"$TS"'","description":"Our bakery throws away unsold bread daily; we need to track wastage and predict demand zq'"$TS"'.","category":"business-small-business","wants_to_buy":false,"estimated_budget":null,"budget_currency":"USD"}]')
PSLUG=$(redir "$r" | sed -E 's#/problems/([a-z0-9-]+).*#\1#'); [ -n "$PSLUG" ] && ok "problem posted" || bad "problem" "none"
sleep 2
S=$(curl -s "$B/problems?q=zq$TS" | sed 's/<!-- -->//g')
has   "UI search finds by description keyword" "$S" "Bakery wastage tracker $TS"
has   "result count shown" "$S" "1 problem"
has   "stemming: 'predicting' matches 'predict'" "$(curl -s "$API/problems?q=predicting%20zq$TS")" "\"total\":1"
has   "no-results empty state" "$(curl -s "$B/problems?q=nothingmatches$TS")" "No problems match"
check "hostile query safe" "$(code "$B/problems?q=%27%3B%20DROP%20TABLE%20problems%3B--")" "200"
hasnt "query is escaped in page" "$(curl -s "$B/problems?q=%3Cscript%3Ealert(1)%3C%2Fscript%3E")" "<script>alert(1)</script>"
has   "complexity filter works" "$(curl -s "$B/problems?complexity=medium&q=zq$TS")" "Bakery wastage tracker"
has   "sort by projects offered" "$(curl -s "$B/problems")" "Most projects"
H=$(curl -s "$B/")
has   "home: search box" "$H" 'role="search"'
has   "home: latest problems" "$H" "Latest problems"
has   "home: how it works" "$H" "How it works"

echo "== Phase 6: showcase"
SHOW=$(curl -s -b "$STU" "$B/problems/$PSLUG/showcase")
has   "student without profile is asked to create one" "$SHOW" "Create your profile first"
U="sc_$TS"
act "$STU" /settings "$SAVE" '[{"name":"Usman Student","username":"'"$U"'","bio":"","university":"","degree":"","skills":[],"github_url":"","portfolio_url":""}]' >/dev/null
has   "student sees showcase form" "$(curl -s -b "$STU" "$B/problems/$PSLUG/showcase")" "Showcase project"
has   "submitter cannot showcase" "$(curl -s -b "$OWNER" "$B/problems/$PSLUG/showcase")" "Only students can showcase"

RAW='{"title":"BreadCount <b>app</b>","description":"Tracks daily wastage per item and forecasts tomorrow'\''s demand. <script>alert(1)</script>","technologies":["Next.js","FastAPI"],"github_url":"https://github.com/usman/breadcount","demo_url":"https://breadcount.example.com","other_links":[{"label":"Slides","url":"https://slides.example.com/x"}],"media_text":"https://images.example.com/shot.png"}'
MARK=$(date -u +%Y-%m-%dT%H:%M:%S)
r=$(act "$STU" "/problems/$PSLUG/showcase" "$CREATE" "[\"$PSLUG\",$RAW]")
JSLUG=$(redir "$r" | sed -E 's#/projects/([a-z0-9-]+).*#\1#')
[[ "$JSLUG" =~ ^breadcount-b-app-b-[a-z0-9]{6}$ ]] && ok "project created: $JSLUG" || bad "create project" "$(printf '%s' "$r" | tail -c 300)"
sleep 2
has   "email notification sent (console mode)" "$($DC logs --since="$MARK" backend 2>&1)" "email.project_notification_sent"
hasnt "email address not logged" "$($DC logs --since="$MARK" backend 2>&1)" "sc-owner-$TS@example.com"

P=$(curl -s "$B/projects/$JSLUG")
check "project page public" "$(code "$B/projects/$JSLUG")" "200"
has   "links back to problem" "$P" "/problems/$PSLUG"
has   "student card links to profile" "$P" "/students/$U"
has   "tech badges" "$P" "FastAPI"
has   "demo link nofollow" "$P" 'rel="noopener noreferrer nofollow ugc"'
has   "image has no-referrer" "$P" 'referrerPolicy="no-referrer"\|referrerpolicy="no-referrer"'
hasnt "script not rendered" "$P" "<script>alert(1)</script>"
hasnt "no email on page" "$P" "@example.com\""
has   "problem page lists project" "$(curl -s "$B/problems/$PSLUG")" "BreadCount"
has   "profile lists project" "$(curl -s "$B/students/$U")" "BreadCount"
has   "student dashboard lists project" "$(curl -s -b "$STU" "$B/dashboard")" "BreadCount"
has   "project count in search API" "$(curl -s "$API/problems?q=zq$TS")" '"project_count":1'

echo "== Edit / permissions / delete"
has   "owner sees Edit" "$(curl -s -b "$STU" "$B/projects/$JSLUG")" "/projects/$JSLUG/edit"
hasnt "other student no Edit" "$(curl -s -b "$STU2" "$B/projects/$JSLUG")" "/projects/$JSLUG/edit"
has   "other student edit page refused" "$(curl -s -b "$STU2" "$B/projects/$JSLUG/edit")" "can&#x27;t edit this project"
has   "other student update refused" "$(act "$STU2" "/projects/$JSLUG/edit" "$UPDATE" "[\"$JSLUG\",$RAW]")" "not allowed"
sleep 1
r=$(act "$STU" "/projects/$JSLUG/edit" "$UPDATE" "[\"$JSLUG\",${RAW/BreadCount <b>app<\/b>/BreadCount v2}]")
has   "owner update ok" "$(redir "$r")" "/projects/$JSLUG?updated=1"
has   "update visible at once" "$(curl -s "$B/projects/$JSLUG")" "BreadCount v2"
has   "bad image URL refused" "$(act "$STU" "/projects/$JSLUG/edit" "$UPDATE" "[\"$JSLUG\",${RAW/https:\/\/images/javascript:\/\/images}]")" "fix the highlighted"
has   "other student delete refused" "$(act "$STU2" "/projects/$JSLUG" "$DELETE" "[\"$JSLUG\"]")" "not allowed"
r=$(act "$STU" "/projects/$JSLUG" "$DELETE" "[\"$JSLUG\"]")
has   "owner delete -> dashboard" "$(redir "$r")" "/dashboard?deleted=project"
check "project gone (API)" "$(code "$API/projects/$JSLUG")" "404"
hasnt "gone from problem page" "$(curl -s "$B/problems/$PSLUG")" "BreadCount"

rm -f "$OWNER" "$STU" "$STU2"
echo; echo "RESULT: $pass passed, $fail failed"
[ $fail -eq 0 ]
