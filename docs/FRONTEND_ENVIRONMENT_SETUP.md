# Frontend Environment Setup

No secrets ever go into the frontend. `VITE_*` values are compiled into public JavaScript. `ADMIN_API_KEY`, `DEMO_ACCESS_CODE`, `SESSION_SECRET`, database URLs, LTI private keys and AI keys live **only** on the Railway backend.

Node 22 is required (Vite 8 / rolldown). Package manager: pnpm 10.15.1.

## Variables

| Variable | Where | Purpose | Local | Safe Demo | Production |
|---|---|---|---|---|---|
| `EDVIDURA_API_TARGET` | Vite dev server (Node-side, never bundled) | Dev proxy target | `http://127.0.0.1:8000` (default) | `https://edvidura-demo-app-production.up.railway.app` | not used |
| `VITE_API_BASE_URL` | Build | Absolute API origin if not same-origin | empty | empty | **empty** (same-origin through Vercel rewrites; CI rejects a non-empty value) |
| `VITE_SEED_FALLBACKS` | Build | Allow bundled sample data when the API fails | optional `true` for offline review | `false` | `false` (forced off in production builds regardless) |
| `VITE_ENTERPRISE_CHROME` | Build | Show enterprise suite panels | optional | `false` | `false` |
| `EDVIDURA_BACKEND_ORIGIN` | CI / `scripts/render_vercel_config.py` | Backend origin written into `vercel.json` rewrites | n/a | demo origin | `https://edvidura-app-production.up.railway.app` |

## Local (frontend + local backend)

```powershell
cd frontend-react
pnpm install --frozen-lockfile
pnpm run dev            # proxies /api, /lti, /health, /ready, /admin → 127.0.0.1:8000
```

## Local frontend against Safe Demo backend

```powershell
cd frontend-react
$env:EDVIDURA_API_TARGET = "https://edvidura-demo-app-production.up.railway.app"
pnpm run dev -- --port 5179
# open http://localhost:5179/review → "Launch as Learner" / "Launch as Instructor"
```

The demo-launch, exchange and API calls all go through the proxy, so the browser stays same-origin.

## Vercel (preview / production)

`vercel.json` ships with the fail-closed placeholder `https://edvidura-backend.invalid`. The deploy job renders the real origin:

```bash
python scripts/render_vercel_config.py --backend-origin "$EDVIDURA_BACKEND_ORIGIN" --target production
python scripts/render_vercel_config.py --check   # validates rewrites, SPA fallback, no functions
```

`--target production` refuses origins containing `demo`. Vercel project settings:

- Framework: Other. Install: `pnpm --dir frontend-react install --frozen-lockfile`. Build: `pnpm --dir frontend-react run build`. Output: `frontend-react/dist`.
- Node.js version: **22.x**.
- Git auto-deploy disabled (`git.deploymentEnabled: false`); deploys go through `.github/workflows/vercel-sync.yml`.
- GitHub secrets/vars for the workflow: `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID`, `EDVIDURA_BACKEND_ORIGIN`.

## Backend settings the frontend depends on (Railway, `edvidura-app`)

| Variable | Production value | Why |
|---|---|---|
| `CSRF_TRUSTED_ORIGINS` | `https://edvidura-deployment.vercel.app` | Cookie-only POSTs from the Vercel origin pass the CSRF guard (already set) |
| `DEMO_LAUNCH_ENABLED` | `0` | No public persona login on production (already set) |
| `APP_BASE_URL` | `https://edvidura-app-production.up.railway.app` | LTI redirect base |
| CORS | none | Not needed (same-origin rewrites); intentionally off when production-like |

LTI note: Moodle launches hit the Railway host directly, and the SPA then loads from there. To land users on the Vercel host instead, `APP_BASE_URL` and the Moodle tool URLs would have to move to the Vercel origin. That is a separate, approved change.
