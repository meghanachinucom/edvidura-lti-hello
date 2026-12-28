# Vercel / Railway Environment Configuration

Nothing in this document has been applied. It is the exact configuration to apply once
approved. Values marked *secret* must never be printed, committed, or placed in a `VITE_*`
variable.

## 1. Vercel project environment variables

The SPA talks to the backend **same-origin** through `vercel.json` rewrites, so the frontend
needs **no backend URL and no secrets**.

| Variable | Production | Preview | Notes |
|---|---|---|---|
| `VITE_API_BASE_URL` | **unset** | **unset** | Must stay empty. A cross-origin value fails: production-like backends have no CORS. CI rejects a non-empty value |
| `VITE_SEED_FALLBACKS` | `false` (from committed `frontend-react/.env.production`) | same | Optional to set explicitly; never `true` |
| `VITE_ENTERPRISE_CHROME` | `false` (from `.env.production`) | same | |

**Forbidden in Vercel (any environment):** `ADMIN_API_KEY`, `DEMO_ACCESS_CODE`, `DATABASE_URL`,
`SESSION_SECRET`, LTI private keys, Metabase/xAPI secrets, or any `VITE_*` variable whose
name contains `ADMIN`, `SECRET`, `PASSWORD`, `PRIVATE`, `DATABASE`, `ACCESS_CODE`, `API_KEY`
or `SESSION` (CI fails the deploy if one exists).

Legacy: any backend variables previously added for the `api/index.py` function (e.g. a
`DATABASE_URL`) become unused once the new config deploys. Remove them **after** a
successful production switch and rollback window — not before (rollback depends on them).

## 2. Vercel project settings

| Setting | Value |
|---|---|
| Git auto-deploy | Disabled by `vercel.json` `git.deploymentEnabled: false` — CI is the only deploy path |
| Build/output | Taken from `vercel.json` (`framework: null`, pnpm install/build, `frontend-react/dist`) |
| Deployment Protection (previews) | Keep on; create a Protection Bypass for Automation secret for CI smoke |
| Production domain | Confirm `edvidura-deployment.vercel.app` is assigned to production deployments (`vercel deploy --prod` assigns project production domains) |

## 3. GitHub Environments (repository settings → Environments)

| Name | Variable / secret | Value |
|---|---|---|
| `preview` | var `EDVIDURA_BACKEND_ORIGIN` | `https://edvidura-demo-app-production.up.railway.app` (Safe Demo) |
| `preview` | var `VERCEL_PREVIEW_ALIAS` (optional) | A stable alias you own, e.g. `<name>.vercel.app` — must match the Safe Demo `CSRF_TRUSTED_ORIGINS` |
| `preview` | secrets `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` | *secret* (existing repo secrets can be reused) |
| `preview` | secret `VERCEL_AUTOMATION_BYPASS_SECRET` (optional) | *secret* |
| `production` | var `EDVIDURA_BACKEND_ORIGIN` | `https://edvidura-app-production.up.railway.app` (render script refuses demo hosts) |
| `production` | secrets `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` | *secret* |
| `production` | Protection rules | **Required reviewers** (owner); deployment branches restricted as you prefer |

## 4. Railway backend variables

Only CSRF needs an addition. **No CORS variables** — the browser never makes cross-origin
API calls in this architecture, so the backend keeps CORS disabled and never needs to answer
cross-origin preflights.

| Service | Variable | Value | Why |
|---|---|---|---|
| Safe Demo `edvidura-demo-app` | `CSRF_TRUSTED_ORIGINS` | `https://<VERCEL_PREVIEW_ALIAS>` | Verified: proxied cookie-carrying POSTs (e.g. code exchange after demo-launch) are rejected with 403 `csrf_origin` otherwise |
| Production `edvidura-app` | `CSRF_TRUSTED_ORIGINS` | `https://edvidura-deployment.vercel.app` (plus any custom production domain) | Same |
| both | `FRONTEND_ORIGIN`, `APP_BASE_URL` | unchanged | `APP_BASE_URL` drives LTI URLs; keep it the Railway origin |

Use exact origins only. Never add wildcards or `*.vercel.app` — every Vercel user can create
`*.vercel.app` hosts.

## 5. Local development

Unchanged: `pnpm --dir frontend-react dev` proxies to `EDVIDURA_API_TARGET`
(default `http://127.0.0.1:8000`). To run the local UI against Safe Demo:

```powershell
$env:EDVIDURA_API_TARGET = 'https://edvidura-demo-app-production.up.railway.app'
pnpm --dir frontend-react dev
```
