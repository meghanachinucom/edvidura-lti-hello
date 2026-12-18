# Vercel Deployment Checklist

Status: **Stage 1 complete. Stage 2 needs approval + Vercel access. Stage 3 not started.**

## Stage 1 — Prepared and verified locally ✅

- [x] `vercel.json` rewrites → Railway (fail-closed placeholder), schema-valid
- [x] Routes compiled with `@vercel/routing-utils`: 23/23 path cases correct
- [x] Legacy `api/index.py` excluded (`.vercelignore`) and asserted absent in CI build output
- [x] Stale `deploy/vercel/` (trycloudflare) removed
- [x] Workflow: Node 22, pnpm 10.15.1, frozen `pnpm-lock.yaml`, no `continue-on-error`, prebuilt deploy, smoke via `x-railway-request-id`; `actionlint` clean
- [x] Frozen install + build pass in a clean copy (Node 22 / pnpm 10.15.1)
- [x] `/ready` readiness probe + tests
- [x] CSRF requirement for proxied logins confirmed against Safe Demo

## Stage 2 — Safe Demo + Vercel preview (requires explicit approval)

Pre-requisites from the owner: Vercel access (CLI login or `VERCEL_TOKEN`), choice of preview alias.

1. [ ] Approve a commit on the feature branch (exclude `.cursor/settings.json`, `frontend-react/public/cyclones/`)
2. [ ] Deploy the branch to **Safe Demo backend** (adds `/ready`, dashboard fix, reader fix). Confirm project first:
   ```powershell
   railway status --json   # d63cdb4c-5cf3-4ca1-9301-fe646fd98f48 / 45088015-1f3d-4705-bfee-40ee89d1c2c8
   railway up -s edvidura-demo-app --detach
   ```
3. [ ] Safe Demo variable: `CSRF_TRUSTED_ORIGINS=https://<preview alias>`
4. [ ] Create the **preview** deployment (CI `preview` environment, or locally):
   ```bash
   python scripts/render_vercel_config.py --target preview --backend-origin https://edvidura-demo-app-production.up.railway.app
   npx vercel@69.5.0 pull --yes --environment=preview
   npx vercel@69.5.0 build
   npx vercel@69.5.0 deploy --prebuilt          # never --prod
   npx vercel@69.5.0 alias set <deployment-url> <preview alias>
   git checkout vercel.json                      # restore the fail-closed template
   ```
5. [ ] Run the Safe Demo test plan against the preview:

| # | Test | How | Pass criteria |
|---|---|---|---|
| 1 | Preview reaches Safe Demo | `curl -I <preview>/health` | 200 + `x-railway-request-id` |
| 2 | Health / readiness | `/health`, `/ready` | 200 / 200 |
| 3 | Launch + exchange | `<preview>/api/v1/auth/demo-launch?persona=learner` in browser | Lands on `/home`, `?code=` stripped, no 403 `csrf_origin` |
| 4 | Student dashboard | learner `/home` | Real data, no seed fallbacks |
| 5 | Teacher dashboard | instructor launch → `/teacher/attempts`; `GET /api/v1/app/teacher/dashboard` | 200 (was 500 before fix) |
| 6 | Admin protected | `<preview>/admin/tenants` | SPA page, never backend; `<railway>/admin/tenants` → 401 |
| 7 | Logout | Sign out | `/api/v1/app/session` → 401 afterwards |
| 8 | Expired token | revoke/expire token, then navigate | redirected to `/`, no loop |
| 9 | Manual reader | SPA `/manuals/<id>`; signed `/read/manuals/<id>?tid&v&sig` | both render; signed reader loads `/static/css/shell.css` + epub files |
| 10 | Cross-tenant | `python scripts/smoke_safe_demo_integration.py --base <preview> --allow-host` | 33/33 incl. spoofed tenant ignored, foreign class 403 |
| 11 | Upload/download | Teacher Studio PDF import (small and ~10 MB); CSV export | Works, or the Vercel proxy limit is recorded |
| 12 | No serverless backend | CI assertion + every API response has `x-railway-request-id`; Vercel dashboard shows no Functions | true |
| 13 | Console clean | DevTools console/network during 3–9 | No CORS or 401/403 noise beyond expected |
| R1 | Proxy client IP | 25 rapid launches from one network, then one from another | Second network not throttled; otherwise apply R1 mitigation before production |

## Stage 3 — Production (do not start without explicit approval)

1. [ ] Production Railway `edvidura-app` already runs the strengthened code (separate approval), DB role verified (`edvidura_app`, no superuser/bypassrls/inherit; FORCE RLS)
2. [ ] Confirm which database the current Vercel serverless backend uses; agree on user-visible data change (R4)
3. [ ] Record the current Vercel production deployment URL/ID (rollback target)
4. [ ] Production Railway: `CSRF_TRUSTED_ORIGINS=https://edvidura-deployment.vercel.app`
5. [ ] GitHub Environment `production` configured with required reviewers and `EDVIDURA_BACKEND_ORIGIN=https://edvidura-app-production.up.railway.app`
6. [ ] Run workflow **Vercel Frontend Deploy** → `target: production`; approve the environment gate
7. [ ] Post-deploy: repeat tests 1–13 on `https://edvidura-deployment.vercel.app` (demo-launch must be 404 in production); watch Railway 5xx for 30 min
8. [ ] On any failure → [VERCEL_ROLLBACK_PLAN.md](VERCEL_ROLLBACK_PLAN.md)
