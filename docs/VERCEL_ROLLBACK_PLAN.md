# Vercel Frontend Switch — Rollback Plan

Scope: switching the Vercel frontend from the legacy `api/index.py` serverless backend to the
strengthened Railway FastAPI backend.

## Why rollback is fast

- The change is **frontend routing only** (`vercel.json` rewrites + build pipeline). No
  database migration, no data copy, no DNS change.
- The current production deployment (serverless-backed) stays in Vercel's deployment
  history and can be re-promoted instantly.
- Legacy Vercel environment variables are intentionally **kept** until the rollback window
  closes, so the old deployment still works if re-promoted.

## Before the switch (required)

1. Record the current production deployment URL / ID (Vercel dashboard → Deployments →
   current Production), and the time of the switch.
2. Confirm that deployment loads and `/health` is 200.

## Triggers

- `/health` or `/ready` not 200 on the production domain, or responses lack `x-railway-request-id`
- Login/LTI exchange failing (e.g. 403 `csrf_origin` → `CSRF_TRUSTED_ORIGINS` wrong)
- Widespread 429s (proxy client-IP risk R1)
- Uploads failing (proxy limit risk R2)
- Any cross-tenant data exposure or learner reaching staff data
- Blank screens / redirect loops

## Rollback options (fastest first)

1. **Instant Rollback** — Vercel dashboard → Deployments → the recorded previous production
   deployment → *Instant Rollback* (or `npx vercel@69.5.0 rollback <deployment-url>` with an
   authorised token). Restores the previous routing immediately; no rebuild.
2. **Fix forward on config only** — if the cause is `CSRF_TRUSTED_ORIGINS`, correct that
   Railway variable (approval required) and redeploy the Railway service; no frontend change.
3. **Code revert** — `git revert` the integration commit on the feature branch and run the
   workflow again. Never force-push.

## After rollback

- Production domain `/health` → 200; one real login per role
- Note that during the switch window users read/wrote the Railway production database;
  after rollback they are back on the serverless backend's database (R4) — capture any
  records created in the window before deciding the next attempt
- Re-verify on the Safe Demo preview before retrying

## Never do as part of rollback

- Do not reset, migrate, reseed or copy any database
- Do not change DNS, domains or database credentials
- Do not re-enable `continue-on-error` or Git auto-deploys to "get a deploy through"
