# Google Sign-In — setup & switching from mock to real

ProblemHub supports two auth modes, chosen **only by environment variables** (no code changes):

| `AUTH_MODE` | What happens | Needs |
|---|---|---|
| `mock` (default in `.env.example`) | Login page shows a dev form (email + name). The Next.js server signs a Google-shaped ID token with `MOCK_GOOGLE_SECRET`; the backend verifies it with the same checks as a real one (signature, `exp`, `aud`, `iss`, `email_verified`). | `MOCK_GOOGLE_SECRET` (same value for frontend + backend) |
| `google` | Login page shows **Sign in with Google**. Google issues a real ID token; the backend verifies it with `google-auth` against Google's public keys and our client ID. | Google OAuth client (steps below) |

Safety rails: mock mode **refuses to start** when `ENVIRONMENT=production` (both backend and frontend), and a mock token is rejected as soon as `AUTH_MODE=google`.

---

## 1. Create the Google OAuth client (Google Cloud Console)

1. Open <https://console.cloud.google.com/> and sign in.
2. **Create a project**: top bar → project picker → **New project** → name it `ProblemHub` → **Create**. Make sure it is selected.
3. **Configure the consent screen** ("Google Auth Platform"):
   1. Left menu → **APIs & Services → OAuth consent screen** (or **Google Auth Platform → Branding**). Click **Get started** if asked.
   2. **App name**: `ProblemHub`. **User support email**: your email.
   3. **Audience / User type**: **External**.
   4. **Contact information**: your email. Accept the policy → **Create**.
   5. **Data access / Scopes**: add `openid`, `.../auth/userinfo.email`, `.../auth/userinfo.profile` (these are non-sensitive; no Google review needed).
   6. **Audience → Test users**: add the Gmail addresses of everyone on the team who will log in while the app is in *Testing* status. (Unlisted accounts get "Access blocked".)
4. **Create credentials**:
   1. **APIs & Services → Credentials → + Create credentials → OAuth client ID** (or **Google Auth Platform → Clients → Create client**).
   2. **Application type**: **Web application**. Name: `ProblemHub web`.
   3. **Authorized JavaScript origins**:
      - `http://localhost:3000`
      - (local HTTPS deploy via Caddy, Phase 9) `https://localhost` or your local hostname
   4. **Authorized redirect URIs** (must match exactly — scheme, host, port, path):
      - `http://localhost:3000/api/auth/callback/google`
      - (local HTTPS deploy) `https://localhost/api/auth/callback/google`
   5. **Create**. Copy the **Client ID** and **Client secret** (you can view the ID again later; download the JSON if you want to keep the secret).

## 2. Put the credentials in `.env` (never in code, never in git)

Edit `.env` in the repo root (it is gitignored; `.env.example` only has placeholders):

```dotenv
AUTH_MODE=google

# Frontend (Auth.js)
AUTH_GOOGLE_ID=1234567890-abc123.apps.googleusercontent.com
AUTH_GOOGLE_SECRET=GOCSPX-xxxxxxxxxxxxxxxxxxxx

# Backend — must be the SAME value as AUTH_GOOGLE_ID (token audience check)
GOOGLE_CLIENT_ID=1234567890-abc123.apps.googleusercontent.com

# Must match the URL you open in the browser
AUTH_URL=http://localhost:3000
```

`AUTH_SECRET`, `JWT_SECRET` must be long random strings (`openssl rand -hex 32`). `MOCK_GOOGLE_SECRET` is ignored in google mode.

## 3. Restart

```bash
docker compose up -d --force-recreate backend frontend
```

No rebuild is needed — both services read auth settings at runtime. Open <http://localhost:3000/login>: you should now see **Sign in with Google**.

To go back to mock mode, set `AUTH_MODE=mock` and restart the same way.

## 4. For CI / GitHub

- Tests never call Google: backend tests use mock tokens and patch the Google verifier.
- If a deployed environment ever needs real credentials, store them as **GitHub Actions secrets** (`AUTH_GOOGLE_ID`, `AUTH_GOOGLE_SECRET`, `GOOGLE_CLIENT_ID`) — never in the workflow file. Gitleaks fails the pipeline if a secret is committed.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Error 400: redirect_uri_mismatch` | The redirect URI in Console must exactly equal `<AUTH_URL>/api/auth/callback/google`. |
| "Access blocked: app has not completed verification" | Add the account under **Audience → Test users**, or publish the app. |
| Back on `/login?error=AccessDenied` after choosing an account | Backend rejected the token. Check `GOOGLE_CLIENT_ID` == `AUTH_GOOGLE_ID`, and `docker compose logs backend` for `auth.login_failed reason=...`. |
| `/login?error=Configuration` | Missing `AUTH_SECRET`, or `AUTH_MODE=google` without `AUTH_GOOGLE_ID`/`AUTH_GOOGLE_SECRET`. See `docker compose logs frontend`. |
| Backend container exits on start | Config validation failed (e.g. placeholder `JWT_SECRET`, `AUTH_MODE=mock` with `ENVIRONMENT=production`). The log says which variable. |
