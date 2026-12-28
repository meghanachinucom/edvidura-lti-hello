# Frontend ↔ Strengthened Backend Integration

Status: **Safe Demo verified, production switch NOT performed** (awaiting approval).

## 1. Which frontend, which backend

| Item | Value |
|------|-------|
| Requested frontend | `origin/feature/slice-a-quiz` → `frontend-react/` |
| Approved backend baseline | `ce64da4` (`feature/scenario-welding-auto-journey`) |
| Integration branch (local, not pushed) | `feature/frontend-integration-live-mode` (from `ce64da4`) |

`feature/slice-a-quiz` and `ce64da4` share the fork point `374544d`.

- **slice-a-quiz** adds 6 commits, all "Ask Vidura Live Mode": 3 frontend files plus a new backend module `app/modules/live_session`.
- **ce64da4** adds 17 commits: the strengthened backend plus 132 frontend files (practice journey, studio, brand system, API client/auth-expiry/manual-reader fixes).

Taking slice-a-quiz's `frontend-react/` wholesale would have reverted those 132 files. So the integration branch is `ce64da4` plus Live Mode's frontend:

- `frontend-react/src/components/learner/LiveModePanel.tsx` (from slice-a-quiz)
- `frontend-react/src/test/liveMode.test.tsx` (from slice-a-quiz)
- `frontend-react/src/routes/_shell.learn.coach.tsx` (slice-a-quiz hunks applied by hand: Live Mode toggle and panel)

The slice-a-quiz backend module `live_session` was **not** brought in; it is unapproved code beyond `ce64da4`. Live Mode therefore runs in its browser-voice fallback (see §5).

## 2. Architecture

```
Browser ──► Vercel (static SPA, frontend-react/dist)
              │  external rewrites (same-origin): /api/*, /lti/*, /.well-known/*,
              │  /health, /ready, /static/*, signed reader + EPUB files, CSV/JSON exports
              ▼
           Railway edvidura-app (FastAPI, ce64da4) ──► Postgres (FORCE RLS, role edvidura_app)
```

- The browser only ever talks to the Vercel origin, so **CORS is not needed** and is intentionally disabled on production-like backends (`app/main.py` adds `CORSMiddleware` only when not production-like).
- Cookie-authenticated unsafe requests are checked by `app/csrf_guard.py`. The Vercel origin must be listed in `CSRF_TRUSTED_ORIGINS` on the backend.
- Local dev uses the Vite proxy (`EDVIDURA_API_TARGET`, Node-side only) and has the same same-origin shape.

## 3. API client

`frontend-react/src/lib/api.ts` is the single client:

- `API_BASE_URL` comes from `VITE_API_BASE_URL`. It is empty by default, meaning same-origin through rewrites/proxy. No hardcoded hosts.
- `apiUrl(path)` resolves every backend path.
- It sends `Authorization: Bearer <token>` when a token exists, plus `credentials: "same-origin"`.
- On 401 it dispatches `AUTH_EXPIRED_EVENT` and the shell shows "session expired".
- Errors surface as `ApiError` (status, code, message) from the backend envelope `{ok, data, error}`.

## 4. Authentication (backend's real flow only)

1. Moodle LTI 1.3 launch → backend validates → redirects to the SPA with a one-time `?code=` (60–300 s TTL).
2. SPA: `POST /api/v1/auth/exchange {code}` → `data.token` (bearer) plus a session cookie.
3. The SPA stores the bearer (`RoleContext`) and sends it on every API call.
4. Logout: the SPA clears its local token, in-memory bearer and query cache, then calls `POST /api/v1/auth/logout` with the bearer.

There is no password login, JWT, or refresh token. Safe Demo additionally exposes `GET /api/v1/auth/demo-launch?persona=learner|instructor` (disabled on production: 404). School admin requires a server-side `DEMO_ACCESS_CODE` via POST, which is never in the frontend.

**Known backend gap:** logout clears the cookie session but does **not** delete the bearer row in `quiz_session_tokens`. A copied bearer stays valid until its TTL (default 3600 s). See `INTEGRATION_TEST_REPORT.md`.

## 5. Live Mode on ce64da4

| Live Mode call | ce64da4 | Behaviour |
|---|---|---|
| `GET /api/v1/app/live/config` | 404 | Panel switches to browser voice mode |
| `POST /api/v1/app/live/session` | not called | — |
| `WS /api/v1/app/live/ws/{id}` | not available | Vercel rewrites cannot proxy WebSockets anyway |
| `POST /api/v1/app/coach` | 200 | Used for every Live Mode question in fallback |

The fallback's canned curriculum replies are now gated by `seedFallbackEnabled()`, matching the rest of the coach page. Production builds show "The tutor is unavailable right now" instead of fake answers when the coach API fails.

Enabling full Live Mode later needs both of these:
1. A reviewed and approved `live_session` backend.
2. A WebSocket path that does not go through Vercel rewrites, for example a direct `wss://` backend origin with its own origin/auth checks.

## 6. Related runbooks

- `docs/FRONTEND_ENVIRONMENT_SETUP.md`: env vars per environment
- `docs/API_COMPATIBILITY_REPORT.md`: endpoint-by-endpoint compatibility
- `docs/INTEGRATION_TEST_REPORT.md`: actual results
- `docs/VERCEL_DEPLOYMENT_CHECKLIST.md`, `docs/VERCEL_ROLLBACK_PLAN.md`, `docs/VERCEL_ENVIRONMENT_CONFIGURATION.md`
