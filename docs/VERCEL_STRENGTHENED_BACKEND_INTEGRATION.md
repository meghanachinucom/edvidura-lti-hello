# Vercel Frontend ↔ Strengthened Railway Backend

Status: **prepared and locally verified; not deployed.** Branch
`feature/scenario-welding-auto-journey`, uncommitted. No Vercel project, Railway
production project, database or DNS was changed.

Companion docs: [environment configuration](VERCEL_ENVIRONMENT_CONFIGURATION.md) ·
[deployment checklist](VERCEL_DEPLOYMENT_CHECKLIST.md) · [rollback plan](VERCEL_ROLLBACK_PLAN.md).

---

## 1. Current configuration (Phase 1 findings)

### Why Vercel sends `/api/*` to a separate serverless backend

`vercel.json` (before this change) rewrote `/api/(.*)`, `/lti/(.*)`, `/health` and
`/read/content/(.*)` to `/api/index.py`. That file is:

```python
from app.main import app
handler = app
```

So the "old serverless backend" is **this repository's whole FastAPI app packaged as a
Vercel Python function**, frozen at whatever commit Vercel last built, running with the
**Vercel project's** environment variables and database URL. Vercel also auto-detects
any `api/` directory as functions, so the function was deployed even without the rewrite.
Its database, DB role and RLS posture are unknown (no Vercel access) and are not covered by
the Railway hardening (restricted `edvidura_app` role, FORCE RLS, demo-launch gating, etc.).

### Stale / risky references

| Where | Problem | Action |
|---|---|---|
| `deploy/vercel/vercel.json` | Catch-all rewrite to dead `were-older-display-clusters.trycloudflare.com` | **Deleted** (with its redirect stub `index.html`) |
| `vercel.json` `/read/content/(.*)` | Route no longer exists in FastAPI | Removed |
| `vercel.json` `/api/index.py` rewrites | Legacy serverless backend | Replaced by Railway rewrites; `api` added to `.vercelignore`; CI asserts no functions in build output |
| `.github/workflows/vercel-sync.yml` | Node 20 (Vite 8/rolldown needs Node 22-class `util.styleText`); `cache: npm` with non-existent `package-lock.json` (repo uses `pnpm-lock.yaml`); `npm install` instead of pnpm; `continue-on-error: true` on the deploy step (silent failures); auto-**production** deploy on push to three branches | Rewritten (§4) |
| `.vercelignore` | Did not exclude `keys/` — a local CLI deploy would upload `keys/private.key` and `keys/railway-bootstrap.env` | Added `keys`, `*.key`, `*.pem`, `*.env`, `api`; CI now uploads only prebuilt static output |
| Frontend | Hardcoded `edvidura-deployment.vercel.app` in two components | Fixed earlier (origin-relative) |
| `app/auth_routes.py` | Ignores `MOODLE_PUBLIC_URL` containing `trycloudflare` | Defensive guard; left as is |
| `scripts/live_chrome_cdp_audit.py`, Moodle seed scripts | Hardcoded hosts | Tooling only, not runtime; left as is |

---

## 2. Target architecture and routing decision (Phase 2)

```mermaid
flowchart LR
  B((Browser)) -->|"https://<vercel host>/…"| V["Vercel CDN<br/>static SPA (frontend-react/dist)"]
  V -->|"/api/*, /lti/*, /.well-known/*, /health, /ready,<br/>/static/*, quiz/teacher/school-admin exports,<br/>signed /read/manuals/*  (external rewrite)"| R["Railway FastAPI<br/>(strengthened)"]
  R --> P[("Railway Postgres<br/>edvidura_app · FORCE RLS")]
  V -.->|"everything else"| I["/index.html (SPA)"]
  X["api/index.py serverless"]:::dead
  classDef dead fill:#eee,stroke:#bbb,color:#999,stroke-dasharray:4
```

### Option comparison

| Concern | **A. Vercel rewrites → Railway** (chosen) | B. SPA calls Railway directly (`VITE_API_BASE_URL`) |
|---|---|---|
| CORS | None needed — browser sees one origin; no preflights | Backend must enable CORS on production-like envs. Today CORS is **deliberately disabled** there → code change + new attack surface |
| Session cookie | First-party on the Vercel host | Third-party (`*.vercel.app` ↔ `*.up.railway.app` are different sites) → blocked by Safari and by Chrome third-party-cookie restrictions |
| Relative links to backend pages | Work: `/read/manuals/…`, `/static/…`, `/quiz/result/…/receipt.json`, export downloads | Break: dozens of `href`/`api.get` relative paths would hit Vercel, not Railway |
| CSRF guard | Needs the exact Vercel origin in `CSRF_TRUSTED_ORIGINS` (verified, below) | Same requirement plus CORS |
| Per-environment backend | Rendered at deploy time from a GitHub Environment variable | Build-time Vite variable |
| Client IP for rate limiting | **Risk**: backend may see Vercel egress IPs (to be measured, §6) | Real client IP |
| Upload size / duration | **Risk**: subject to Vercel proxy limits (to be measured) | Direct to Railway |

**Recommendation: Option A.** It needs no CORS, keeps cookies first-party and keeps every
existing relative link working. Its two risks (proxy client IP, proxy limits) are measurable
on a preview before production; Option B's problems are structural.

### Evidence gathered (Safe Demo, real requests)

| Test | Result |
|---|---|
| Cookie-carrying `POST /api/v1/auth/exchange` with `Origin: https://edvidura-deployment.vercel.app` (simulates proxied request; backend `Host` = Railway) | **403 `csrf_origin`** |
| Same request with the Railway origin | 200 |
| `OPTIONS` preflight from a foreign origin | no `Access-Control-Allow-Origin` (CORS off) |
| Railway responses carry `x-railway-request-id` / `Server: railway-hikari` | Used by CI to prove requests reached Railway, not a Vercel function |

Conclusion: login through a Vercel rewrite will fail **unless** the backend explicitly trusts
the Vercel origin via `CSRF_TRUSTED_ORIGINS`. That is a narrow, explicit allowlist entry —
not a weakening.

---

## 3. Changes made

| File | Change |
|---|---|
| `vercel.json` | Explicit `framework: null`, pnpm `installCommand`/`buildCommand`, `git.deploymentEnabled: false` (deploys only via CI). 11 backend rewrites to the fail-closed placeholder `https://edvidura-backend.invalid`; signed reader only when `?sig=` is present; SPA fallback last. `/admin/*` is **not** proxied |
| `scripts/render_vercel_config.py` (new) | Replaces the placeholder with a validated `https://host` origin per target; refuses `http`, paths, the placeholder, and **any demo host for production**; `--check` validates the template |
| `.vercelignore` | Excludes `api`, `keys`, `*.key`, `*.pem`, `*.env` |
| `deploy/vercel/` | Deleted (dead trycloudflare proxy) |
| `.github/workflows/vercel-sync.yml` | Rewritten (§4) |
| `app/main.py` | New `GET /ready` → 200 when DB answers, 503 otherwise (no error detail) |
| `tests/test_vercel_config.py` (new) | Template is fail-closed; render validation; backend paths proxied; SPA paths stay on Vercel; `/ready` 200/503 |

Frontend code is unchanged by this phase (centralised `apiUrl()`, auth-expiry handling and
bearer logout were added in the previous integration phase). `VITE_API_BASE_URL` stays
**unset** on Vercel.

### Routing table (verified with `@vercel/routing-utils`)

| Path | Goes to |
|---|---|
| `/api/*`, `/lti/*`, `/.well-known/*`, `/health`, `/ready` | Railway |
| `/static/*` (server reader CSS) | Railway |
| `/quiz/result/:id/ags.json`, `/quiz/result/:id/receipt.json` | Railway (previously fell through to `index.html` on Vercel — existing bug fixed) |
| `/teacher/{analytics.csv,analytics.json,attempts.csv,time-capsule.json}`, `/school-admin/analytics/live.json` | Railway |
| `/read/manuals/:id?sig=…`, `/read/manuals/:id/epub-files/*` | Railway (signed, session-less reader) |
| `/read/manuals/:id` (no `sig`), `/manuals/:id`, `/quiz/result/:id`, `/receipts/verify`, `/teacher/*`, `/review`, `/admin/*`, everything else | SPA `index.html` |

---

## 4. Build pipeline (Phase 4)

`.github/workflows/vercel-sync.yml`:

1. **verify** — Node 22, pnpm from root `packageManager` (`pnpm@10.15.1`), `pnpm install --frozen-lockfile` against `frontend-react/pnpm-lock.yaml`, `tsc --noEmit`, `vitest run`, `render_vercel_config.py --check`.
2. **deploy** (GitHub Environment `preview` on branch pushes; `production` only via manual `workflow_dispatch`):
   - fail if `VERCEL_TOKEN` / `VERCEL_ORG_ID` / `VERCEL_PROJECT_ID` / `EDVIDURA_BACKEND_ORIGIN` missing;
   - render rewrites for the target (production refuses demo hosts);
   - `vercel pull`, then **reject** any Vercel `VITE_*` variable named like a secret and any non-empty `VITE_API_BASE_URL` (names only are printed, never values);
   - `vercel build` (pinned `vercel@69.5.0`), then assert: no serverless functions, rendered origin present, no placeholder;
   - `vercel deploy --prebuilt` (uploads only build output — no source, no `keys/`);
   - optional stable preview alias;
   - smoke: `/health` 200, `/ready` 200, `/api/v1/app/session` 401 — each must carry `x-railway-request-id`.
   - No `continue-on-error` anywhere.

---

## 5. Verification performed (local; no Vercel access available)

| Check | Result |
|---|---|
| `pnpm@10.15.1 install --frozen-lockfile` on Node 22 in a clean copy | PASS |
| `vercel.json` `buildCommand` in that copy | PASS (`frontend-react/dist/index.html` produced) |
| `vercel.json` template + rendered file vs `https://openapi.vercel.sh/vercel.json` schema | VALID |
| Rewrites compiled by `@vercel/routing-utils`, 23 path cases | 23/23 PASS |
| `actionlint` on the workflow | PASS (shellcheck not installed) |
| `pytest tests/test_vercel_config.py` | 29 passed |
| Safe Demo CSRF behaviour through a simulated proxy | Confirmed (403 without trusted origin) |
| `vercel build` locally | Not representative: fails on Windows (`spawn cmd.exe ENOENT`, CLI env handling); Docker Linux engine unavailable on this machine. CI runs on Ubuntu |

Not yet verifiable without a Vercel preview and approval (see checklist): items 1–13 of the
Safe Demo test plan, including real cookie/bearer behaviour through Vercel, upload limits,
proxy client IP for rate limiting, and absence of CORS/auth console errors.

---

## 6. Open risks

| # | Risk | How it is handled |
|---|---|---|
| R1 | Rate limiter keys on the right-most `X-Forwarded-For` hop; behind Vercel that may be a shared Vercel egress IP → e.g. 20 exchanges/min shared by a whole class | Measure on preview (burst of launches from two networks). If confirmed, add a signed edge header — requires a separate, approved backend change. **Do not** trust client-supplied `X-Forwarded-For`/`X-Real-IP` |
| R2 | Vercel proxy request-size / duration limits vs backend 64 MiB uploads and 180 s PDF import | Measure on preview with a real PDF; document the limit |
| R3 | Production Railway `edvidura-app` may not run the strengthened code yet | Production frontend switch must follow (not precede) an approved production backend deploy |
| R4 | Data visible to users changes: the Vercel serverless backend's database ≠ Railway production database (unverified) | Owner must confirm which DB the serverless function uses before switching |
| R5 | Moodle LTI tool URLs point at Railway; LTI launches land on the Railway-served SPA, not Vercel | Unchanged by design; moving LTI to the Vercel host would require Moodle tool re-registration |
| R6 | Vercel Deployment Protection may block CI smoke on previews | Provide `VERCEL_AUTOMATION_BYPASS_SECRET` |
