# Integration Test Report — 2026-12-18

Branch: `feature/frontend-integration-live-mode` (local) = `ce64da4` + Live Mode frontend.
Safe Demo backend: `https://edvidura-demo-app-production.up.railway.app` (serves `ce64da4`; `/ready` → `{"ok":true,"db_ok":true}`).
Only synthetic Safe Demo personas and data were used. No production data was touched.

## 1. Frontend build and unit tests (Node 22)

| Check | Command | Result |
|---|---|---|
| TypeScript | `tsc --noEmit -p tsconfig.json` | **PASS** (exit 0) |
| Vitest | `vitest run` | **PASS**: 18 files, 153 tests (includes `liveMode.test.tsx`). The jsdom "HTMLMediaElement.play not implemented" lines are log noise, not failures |
| Production build | `vite build` | **PASS** (exit 0; chunk-size warning only) |

## 2. Backend tests (relevant, no DB)

`pytest tests/test_vercel_config.py tests/test_phase8_teacher_contracts.py tests/test_spa_prefers_over_legacy_html.py tests/test_backend_basics.py::test_openapi_has_unique_operations_and_no_removed_aliases tests/test_security_boot.py`
→ **55 passed**.

The DB-backed tenant-isolation suite needs Postgres (CI service). It was not run locally. Tenant isolation was instead proven against Safe Demo over HTTP (below) and, on 2026-12-18, directly on the production DB under `edvidura_app`: 0 cross-tenant rows across 88 RLS tables, forged insert rejected. GitHub "Tenant isolation" / "API contract" workflows have been failing on this branch since `190c950` (2026-12-15), before `ce64da4`.

## 3. API path audit

`python scripts/audit_frontend_api_paths.py` → 141 paths, 139 real matches, 2 missing (`/app/live/config`, `/app/live/session`). See `API_COMPATIBILITY_REPORT.md`.

## 4. Safe Demo HTTP integration

`python scripts/smoke_safe_demo_integration.py --with-writes` → **50 / 52 passed**.

| Area | Checks | Result |
|---|---|---|
| Health | `/health` 200 | PASS |
| Unauthorized access | session/home without auth → 401; bad exchange code → 401; `/admin/tenants` without key → 401; privileged demo personas → 404; foreign-origin CORS not allowed | PASS |
| LTI-style launch exchange | demo-launch → `?code=` → `POST /auth/exchange` → bearer; code single-use (replay → 401) | PASS (learner and instructor) |
| Student auth / roles | session 200 via bearer; `is_instructor=false` | PASS |
| Instructor auth / roles | session 200; `is_instructor=true`; not school admin | PASS |
| Student authorization | `/app/analytics`, `/app/classes`, `/app/teacher/dashboard` → 403 | PASS |
| Teacher dashboard | `/app/teacher/dashboard`, `/app/analytics`, `/app/classes` → 200 | PASS |
| Tenant isolation | spoofed `X-Tenant-ID` / `tenant_id` ignored; foreign class id → 403; learner and instructor bound to the same synthetic tenant | PASS |
| Quiz | practice quiz 200 (6 questions, no answer keys); submit graded server-side (201, `score 0/4`); attempt visible in `/app/attempts` | PASS |
| Manual reader | `/app/manuals` 200; unknown manual id → 403/404; standalone EPUB reader with forged signature → 403 | PASS (see limitation) |
| Coach (Live Mode fallback path) | `POST /app/coach` 200 | PASS |
| Live Mode backend | `/app/live/config` → 404 on ce64da4 (expected; triggers fallback) | PASS |
| Logout | `POST /auth/logout` 200 | PASS |
| Logout revocation | same bearer after logout → expected 401, got **200** | **FAIL** (2 checks) |

## 5. Browser verification (local Vite → Safe Demo proxy)

| Step | Observed |
|---|---|
| Launch as learner | `/home` shows Alice Nguyen with real progress (0/4 lessons, latest quiz from the smoke run) |
| Ask Vidura → Live Mode | Panel opens and shows "Using browser voice mode" after `/app/live/config` 404 |
| Live Mode typed question | `POST /app/coach` 200; the backend's grounded reply is recorded in the chat history (no canned answer) |
| Sign out | Local and session token removed, `edvidura_signed_out=true`, `/home` → `/review` |
| Launch as instructor | `/teacher/attempts` loads real attempts (1 learner, 2 graded); `/teacher/analytics` 200 |

## 6. Failures and limitations

1. **Bearer not revoked on logout (backend, ce64da4).** `POST /api/v1/auth/logout` clears the cookie session only. The bearer row in `quiz_session_tokens` stays valid until its TTL (default 3600 s). The frontend discards its token correctly. Fixed locally (uncommitted, not deployed): see [`LOGOUT_TOKEN_REVOCATION_SECURITY.md`](LOGOUT_TOKEN_REVOCATION_SECURITY.md). The Safe Demo result above stays FAIL until that fix is deployed.
2. **Manual reader content not exercised.** Both Safe Demo personas have 0 class-assigned manuals, so the reader rendered no book. Routing, authz and signature rejection were verified; rendering with content was not.
3. **Live Mode realtime** (`/live/config`, `/live/session`, WebSocket) does not exist on ce64da4. Only the browser-voice fallback was verified, and microphone capture was blocked in the automation browser.
4. **Real Moodle LTI 1.3 launch** was not run (no Moodle in this environment). The exchange half of the flow was verified via demo-launch.
