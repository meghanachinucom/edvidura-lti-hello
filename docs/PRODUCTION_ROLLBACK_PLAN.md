# Production Rollback Plan

Scope: the frontend/backend integration change set on `feature/scenario-welding-auto-journey`
(see [PRODUCTION_FRONTEND_BACKEND_INTEGRATION.md](PRODUCTION_FRONTEND_BACKEND_INTEGRATION.md)).

## Why rollback is low-risk

- **No database changes.** No migrations, no seeds, no data writes. Rolling back is code-only.
- **No new environment variables required.** `VITE_API_BASE_URL` stays unset; `EDVIDURA_API_TARGET` is dev-server only.
- **No auth contract change.** Same exchange/bearer/cookie flow; tokens issued before and after are compatible.
- **Same origin, same routes.** UI, branding and navigation are unchanged.

## Pre-requisite (before deploying)

Record the currently live production deployment (Railway dashboard → project `edvidura`
→ service `edvidura-app` → Deployments): deployment ID, commit SHA, timestamp.
Without this the rollback target is unknown.

## Triggers

Roll back immediately if, after deploy, any of these occur:

- `/health` not 200, or a sustained rise in 5xx
- LTI launch or `/api/v1/auth/exchange` failing for real users
- Any cross-tenant data visible, or a learner reaching staff data
- Teacher screens blank/looping to `/` (auth-expired handling misfiring)
- Signed reader links (`/read/manuals/…?sig=…`) not rendering

## Rollback options (fastest first)

1. **Redeploy the previous deployment** — Railway dashboard → `edvidura-app` → Deployments →
   recorded previous deployment → *Redeploy*. Restores the exact prior image. ~1–3 min.
2. **Targeted toggle for the SPA-preference middleware only** — set `LEGACY_HTML_SHELL=1` on
   `edvidura-app` to restore server-rendered `/teacher/*` pages without a code rollback.
   (Changing a production variable requires the same explicit approval as a deploy.)
3. **Code revert** — `git revert` the integration commit on the feature branch and redeploy that
   commit through the normal, approved path. Never force-push or rewrite shared history.

## After rollback

- `GET /health` → 200; unauthenticated `GET /api/v1/app/session` → 401
- One real LTI launch per role succeeds
- Capture Railway logs for the failed window (do not paste secrets) and attach to the incident
- Re-verify on Safe Demo with `python scripts/smoke_safe_demo_integration.py` before re-attempting

## Not part of rollback (never do)

- Do not restore, reset, migrate or reseed the production database.
- Do not copy Safe Demo data into production.
- Do not change production DNS, domains or database credentials.
