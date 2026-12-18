# Production Integration Checklist

Status: **NO-GO until every box in sections A–C is ticked and the owner approves.**
Nothing in sections C–E has been executed. Commands are listed for the approver to run
(or to authorise), not as a record of work done.

## A. Already verified (this branch, Safe Demo)

- [x] Frontend type-check (`tsc --noEmit`) exit 0
- [x] Vitest 149/149 (Node 22)
- [x] Production build succeeds with `VITE_SEED_FALLBACKS=false`, `VITE_ENTERPRISE_CHROME=false`
- [x] Built bundle contains no secrets or hardcoded backend hosts
- [x] FE↔BE path audit: no real mismatches remaining
- [x] Safe Demo runtime role `edvidura_app`: NOSUPERUSER, NOBYPASSRLS, NOINHERIT, NOCREATEROLE, NOCREATEDB, no memberships; FORCE RLS on all RLS tables; `edvidura_bi` NOLOGIN
- [x] Safe Demo smoke 32/33 (direct and through local frontend); only failure fixed locally
- [x] Browser: instructor UI, sign-out, learner role guard

## B. Required before production (Safe Demo first)

- [ ] Owner approves a commit on `feature/scenario-welding-auto-journey` (exclude `.cursor/settings.json`, `frontend-react/public/cyclones/`)
- [ ] Owner approves deploying the branch to **Safe Demo only**. Before running, confirm the linked project:
  ```powershell
  railway status --json   # must show d63cdb4c-5cf3-4ca1-9301-fe646fd98f48 / env 45088015-1f3d-4705-bfee-40ee89d1c2c8
  railway up -s edvidura-demo-app --detach
  ```
- [ ] Re-run `python scripts/smoke_safe_demo_integration.py` → expect **33/33**
- [ ] Manually open a signed standalone reader link (`/read/manuals/<id>?tid=…&sig=…`) on Safe Demo → server reader renders (not the SPA)
- [ ] Decide on stale test `test_environment_parsing_fails_closed[demo-development]` (update expectation)

## C. Production pre-flight (owner-run; read-only)

- [ ] Record the current production deployment ID and commit (Railway dashboard → `edvidura-app` → Deployments) — needed for rollback
- [ ] Verify production runtime role, read-only, **from the production owner's session** (agent must not link to production):
  ```sql
  select current_user, rolsuper, rolbypassrls, rolinherit, rolcreaterole, rolcreatedb
  from pg_roles where rolname = current_user;          -- expect edvidura_app, f, f, f, f, f
  select rolname, rolcanlogin from pg_roles where rolname = 'edvidura_bi';  -- expect f
  select count(*) from pg_class k join pg_namespace n on n.oid = k.relnamespace
  where n.nspname='public' and k.relkind='r' and k.relrowsecurity and not k.relforcerowsecurity;  -- expect 0
  ```
- [ ] Confirm production env: `ENVIRONMENT=production`, `DEMO_LAUNCH_ENABLED` unset/0, `LEGACY_HTML_SHELL` unset, `VITE_API_BASE_URL` **unset**, `ADMIN_API_KEY` set (do not print)
- [ ] Confirm **no migrations** are required: this change set contains no schema changes
- [ ] If the Vercel shape remains in use: inspect Vercel project env for `api/index.py` (DB URL host/role, `ENVIRONMENT`) and fix `vercel-sync.yml` (Node 22 + pnpm lockfile) — see finding F3/F4
- [ ] Delete or archive stale `deploy/vercel/vercel.json` (trycloudflare rewrite)

## D. Production deployment (only after explicit approval)

```powershell
railway status --json                      # confirm you are on the PRODUCTION project intentionally
railway up -s edvidura-app --detach
```

## E. Post-deploy verification (production, read-only)

- [ ] `GET https://edvidura-app-production.up.railway.app/health` → 200 JSON
- [ ] `GET /api/v1/app/session` unauthenticated → 401
- [ ] `GET /api/v1/auth/demo-launch?persona=learner` → 404 (demo launch disabled in prod)
- [ ] `GET /admin/tenants` without key → 401
- [ ] Real Moodle LTI launch as instructor → React `/teacher/attempts`; as learner → `/home`
- [ ] Learner opening `/teacher/analytics` → access page
- [ ] Sign out → session 401 afterwards
- [ ] Signed reader link renders server reader
- [ ] Error rate / 5xx in Railway logs unchanged for 30 minutes
- [ ] If anything fails → [PRODUCTION_ROLLBACK_PLAN.md](PRODUCTION_ROLLBACK_PLAN.md)
