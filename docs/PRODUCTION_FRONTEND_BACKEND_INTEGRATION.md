# Production Frontend ↔ Backend Integration

Branch: `feature/scenario-welding-auto-journey` (uncommitted, not pushed, not deployed).
Integration target used for verification: **Safe Demo** (`edvidura-safe-demo`, project
`d63cdb4c-5cf3-4ca1-9301-fe646fd98f48`, env `45088015-1f3d-4705-bfee-40ee89d1c2c8`).
Production (`edvidura`, project `c4057ef1-…`, service `edvidura-app`) was **not touched**
beyond an unauthenticated `GET /health`.

Companion docs: [compatibility audit](FRONTEND_BACKEND_COMPATIBILITY.md) ·
[checklist](PRODUCTION_INTEGRATION_CHECKLIST.md) · [rollback](PRODUCTION_ROLLBACK_PLAN.md).

---

## 1. Architecture (as discovered)

The React SPA (`frontend-react/`, React 19 + Vite 8 + TanStack Router) has **no external
backend URL**. Every call is a same-origin relative path (`/api/v1/...`, `/lti/...`).
There are two hosting shapes, both same-origin:

```mermaid
flowchart LR
  subgraph Railway["Railway (Docker, non-root UID 10001)"]
    SPA1["frontend-react/dist<br/>(built in node:22 stage)"]
    API1["FastAPI app.main"]
    SPA1 --- API1
  end
  subgraph Vercel["Vercel (edvidura-deployment.vercel.app)"]
    SPA2["Static SPA<br/>frontend-react/dist"]
    API2["api/index.py<br/>(FastAPI serverless)"]
  end
  Browser((Browser)) -->|"/, /teacher/*, /api/*, /lti/*"| Railway
  Browser -->|"/review, SPA routes"| SPA2
  Browser -->|"/api/*, /lti/*, /health, /read/content/*<br/>vercel.json rewrites"| API2
  API1 --> PG1[("Postgres<br/>RLS + FORCE RLS<br/>role edvidura_app")]
  API2 --> PG2[("Postgres — UNVERIFIED<br/>(see blockers)")]
```

### Auth flow (unchanged; verified on Safe Demo)

```mermaid
sequenceDiagram
  participant M as Moodle LTI / demo-launch
  participant B as Browser (SPA)
  participant F as FastAPI
  M->>F: LTI 1.3 launch (or GET /api/v1/auth/demo-launch?persona=learner|instructor)
  F-->>B: 302 /home?code=<one-time, 300s>
  B->>F: POST /api/v1/auth/exchange {code}
  F-->>B: {ok, data:{token, tenant_id, is_instructor, is_school_admin, …}}
  Note over B: token kept in memory only (never localStorage / logs)
  B->>F: GET /api/v1/app/* Authorization: Bearer <token>
  F-->>B: envelope {ok, data, error, meta}
  B->>F: 401 → token cleared + edvidura:auth-expired → session reset → redirect "/"
```

Tenant is derived **only** from the server-side launch context. Client-supplied
`tenant_id` query/headers are ignored (verified).

---

## 2. Backend security review (Phase 2)

| Control | Evidence | Result |
|---|---|---|
| Runtime DB role | Safe Demo `DATABASE_URL` user = `edvidura_app`, internal `*.railway.internal` host | PASS |
| Role attributes | `pg_roles`: `rolsuper=f, rolbypassrls=f, rolinherit=f, rolcreaterole=f, rolcreatedb=f`, no role memberships | PASS |
| FORCE RLS | 0 public tables with RLS enabled but FORCE disabled | PASS |
| BI role | `edvidura_bi` `rolcanlogin=f` (NOLOGIN) | PASS |
| CORS | Disabled on production-like envs; foreign `Origin` gets no `Access-Control-Allow-Origin` | PASS |
| CSRF | Origin guard on cookie-only unsafe requests; bearer/admin-key requests exempt | PASS |
| Rate limits | exchange 20/60s, demo-launch 20/60s, `/api/v1/app/` 120/60s | Present (not load-tested) |
| Privileged demo persona | `GET persona=admin` → 404; `POST` admin without `DEMO_ACCESS_CODE` → 404 | PASS |
| Admin API | `/admin/tenants` → 401 without key, 401 with instructor bearer | PASS |
| Production DB role | **Not verified** — would require linking the CLI to production (forbidden) | BLOCKER |

Secrets were never printed: only the username was parsed out of `DATABASE_URL`, and only
presence (`bool`) of `ADMIN_API_KEY` / `FRONTEND_ORIGIN` was read.

---

## 3. Changes made (Phase 4 — minimal, surgical)

### Frontend

| File | Change | Why |
|---|---|---|
| `frontend-react/src/lib/api.ts` | `API_BASE_URL` (from `VITE_API_BASE_URL`, default `""` = same-origin), `apiUrl()`, `AUTH_EXPIRED_EVENT`; 401 with a held token dispatches the event | Single place to resolve backend URLs; expired-session signal |
| `frontend-react/src/components/shell/RoleContext.tsx` | exchange/session/logout use `apiUrl()`; logout sends `Authorization: Bearer`; listens for `AUTH_EXPIRED_EVENT` → clears session caches + React Query → `AppShell` redirects to `/` | Expired tokens no longer leave a half-authenticated UI; logout not blocked by CSRF guard |
| `frontend-react/src/components/shared/DynamicBlockCatalog.tsx` | Fallback `/api/v1/blocks` → `/api/v1/app/blocks` | `/api/v1/blocks` does not exist (audit finding) |
| `frontend-react/src/components/enterprise/VerifiableCredentialCard.tsx` | Hardcoded `https://edvidura-deployment.vercel.app/receipts/verify` → `window.location.origin` | No hardcoded hosts; works on every environment |
| `frontend-react/src/routes/_shell.teacher.manuals.tsx` | Fallback `jwksUrl` / `iss` use `window.location.origin` | Same |
| `frontend-react/vite.config.ts` | Dev proxy target from `EDVIDURA_API_TARGET` (default `http://127.0.0.1:8000`); added `/health`, `/admin` to proxy | Controlled local FE → any backend (used for Safe Demo verification). Dev-server only; not in builds |
| `frontend-react/src/test/apiClient.test.ts` | +2 tests: same-origin URL resolution; auth-expired fires only when a held token is rejected | Coverage for new behavior |

No UI, branding, routes, navigation or role logic changed. No new API client was added.

### Backend

| File | Change | Why |
|---|---|---|
| `app/api/app_client/routes_school.py` | `GET /api/v1/app/teacher/dashboard` payload wrapped in `json_safe(...)` | **HTTP 500 on Safe Demo**: `TypeError: Object of type UUID is not JSON serializable` (real DB returns `UUID`; mocks used `str`) |
| `app/main.py` | SPA-preference middleware no longer captures `/manuals/<id>` and `/read/manuals/<id>` | Regression from the earlier "teacher old UI" fix: the signed, session-less standalone reader and the sandboxed EPUB wrapper were being replaced by the SPA (which requires a session) |
| `tests/test_phase8_teacher_contracts.py` | +`test_teacher_dashboard_serializes_db_uuids` (fails before fix, passes after) | Regression guard |
| `tests/test_spa_prefers_over_legacy_html.py` | Reader paths stay on backend; `/manuals` index stays SPA | Regression guard |

### Tooling (new, read-only)

- `scripts/audit_frontend_api_paths.py` — static FE path ↔ FastAPI route audit.
- `scripts/smoke_safe_demo_integration.py` — 33 read-only checks; refuses non-Safe-Demo hosts
  unless `--allow-host`; never sends admin key / access code; never prints tokens.

Earlier, separate work also present in the working tree (not part of this integration):
Postman mobile pack, `config.demo.example.env`, `scripts/sync_api_docs.py`,
`scripts/generate_mobile_postman.py`, the SPA-preference middleware itself.

---

## 4. Test results (Phase 7 — only what was actually executed)

| Suite | Command | Result |
|---|---|---|
| TypeScript | `npx tsc --noEmit -p tsconfig.json` | **exit 0** |
| Vitest | `vitest run` under Node 22 | **17 files, 149 tests passed** |
| Production build | `vite build` under Node 22, `VITE_SEED_FALLBACKS=false`, `VITE_ENTERPRISE_CHROME=false` | **success** (chunk-size warning only) |
| Bundle secret scan | grep built bundle for `trycloudflare`, `*.vercel.app`, `*.up.railway.app`, `ADMIN_API_KEY`, `DEMO_ACCESS_CODE`, `X-Admin-Key`, `DATABASE_URL`, `SESSION_SECRET`, private keys | **0 matches** |
| Backend pytest (16 security/authz/SPA/tenant files) | `RATE_LIMIT_ENABLED=0 pytest …` | 206 passed, 24 skipped, **3 failed** (see below) |
| Re-run after fixes | EPUB + SPA + teacher-contract files | **30 passed** |
| FE↔BE path audit | `python scripts/audit_frontend_api_paths.py` | 139 paths, 138 matched, 1 false positive |
| Safe Demo smoke (direct) | `python scripts/smoke_safe_demo_integration.py` | **32/33** — only `teacher/dashboard` 500 (fixed locally, not yet on demo) |
| Safe Demo smoke (through local frontend proxy) | `--base http://127.0.0.1:5173 --allow-host` | **32/33** — same single failure |
| Browser (local FE → Safe Demo) | Instructor demo launch → `/teacher/attempts`; sign out; learner → `/teacher/analytics` | Real React teacher UI with live (empty) data; `?code=` stripped; sign-out → `/review` and session 401; learner redirected to access page |

Pytest failures:

1. `test_epub_security_hardening::test_standard_reader_wrapper_renders_with_uuid_manual_id` — **fixed** (`app/main.py`).
2. `test_epub_security_hardening::test_standalone_reader_wrapper_renders_without_starlette_type_error` — **fixed** (`app/main.py`).
3. `test_phase7_security_hardening::test_environment_parsing_fails_closed[demo-development]` — **pre-existing, not fixed**. `app/settings.py` (unmodified) deliberately treats `ENVIRONMENT=demo` as production-like; the test still expects `demo → development`. Stale test expectation; recommend updating the test in a separate change.

Local environment note: system Node is v21.7.3, on which Vite 8 / rolldown crash at
startup (`util.styleText` array format). All frontend tooling was run under a temporary
Node 22 via `npx -p node@22` (the Dockerfile already uses `node:22`).

---

## 5. Findings

| # | Severity | Finding | Status |
|---|---|---|---|
| F1 | High | `teacher/dashboard` 500 on real DB (UUID serialization) | Fixed locally + test; needs demo deploy to verify live |
| F2 | High | Signed standalone reader / sandboxed EPUB wrapper replaced by SPA (earlier middleware) — **already live on Safe Demo** | Fixed locally + test; needs demo deploy |
| F3 | High | `.github/workflows/vercel-sync.yml` uses Node 20 and `cache-dependency-path: frontend-react/package-lock.json`, but the repo has only `pnpm-lock.yaml`; Vite 8 needs Node ≥ 22-class `styleText`. Step has `continue-on-error: true`, so Vercel production deploys can fail silently | Not changed (production pipeline) |
| F4 | High | Vercel `/api/*` goes to a separate serverless FastAPI (`api/index.py`). Its env vars / `DATABASE_URL` / DB role were not inspected (no Vercel access granted) | Blocker for Vercel shape |
| F5 | Medium | `deploy/vercel/vercel.json` rewrites everything to a dead `trycloudflare.com` URL | Not changed; recommend deleting |
| F6 | Medium | `_shell.teacher.manuals.tsx` fabricates a deep-link preview when the API fails (pre-existing mock-on-failure) | Not changed (would alter UX); recommend replacing with an error state |
| F7 | Medium | Cross-origin `VITE_API_BASE_URL` is unsupported by design: production-like backends disable CORS. Keep it empty (same-origin) | Documented |
| F8 | Low | Stale test `test_environment_parsing_fails_closed[demo-development]` | Pre-existing |
| F9 | Low | Main JS chunk > 500 kB | Pre-existing |
| F10 | Info | Production DB role attributes unverified (CLI must not be linked to production) | Blocker until verified by owner |

---

## 6. Recommended production shape

> **Superseded for the Vercel frontend:** the owner chose to keep Vercel as the frontend host.
> See [VERCEL_STRENGTHENED_BACKEND_INTEGRATION.md](VERCEL_STRENGTHENED_BACKEND_INTEGRATION.md)
> (Vercel rewrites → Railway; findings F3–F5 are addressed there).

**Railway same-origin** (`edvidura-app` serves the SPA and the API from one origin):
no CORS, CSRF origin = host, httpOnly session cookie + in-memory bearer, no new env vars.
`VITE_API_BASE_URL` stays **unset**. This is the same shape verified on Safe Demo.

Exact steps are in [PRODUCTION_INTEGRATION_CHECKLIST.md](PRODUCTION_INTEGRATION_CHECKLIST.md);
nothing there has been executed against production.
