# Frontend ↔ Backend Compatibility Audit

Re-run any time:

```powershell
python scripts/audit_frontend_api_paths.py          # summary
python scripts/audit_frontend_api_paths.py --json   # machine-readable
python scripts/audit_frontend_api_paths.py --strict # exit 1 on unmatched (CI)
```

The script statically extracts backend path literals from `frontend-react/src` (excluding
tests and `__prototype`), normalises `${…}` template segments to `{p}`, and matches them
against the live FastAPI route table (`app.main.app.routes`).

## Result

| Metric | Value |
|---|---|
| Distinct backend paths used by the frontend | 139 |
| Matched to a FastAPI route | 138 |
| Unmatched | 1 (false positive) |
| Real mismatches found | 1 (fixed) |

### Mismatches

| Frontend path | File | Verdict |
|---|---|---|
| `/api/v1/blocks` | `components/shared/DynamicBlockCatalog.tsx` | **Real — fixed** to `/api/v1/app/blocks` (staff-only, returns `data.blocks`; shape unchanged after envelope unwrap) |
| `/api/v1/app/cat/proposals/{p}/{p}` | `routes/_shell.teacher.skills.tsx` | **False positive** — call is `` `/cat/proposals/${proposalId}/${action}` `` with `action ∈ {approve, reject}`; both backend routes exist |

### Hardcoded hosts

| Location | Before | After |
|---|---|---|
| `VerifiableCredentialCard.tsx` | `https://edvidura-deployment.vercel.app/receipts/verify?id=…` | `${window.location.origin}/receipts/verify?id=…` |
| `_shell.teacher.manuals.tsx` (preview fallback) | fixed host in `jwksUrl` / `iss` | `window.location.origin` |
| Built bundle | — | 0 occurrences of `*.vercel.app`, `*.up.railway.app`, `trycloudflare` |

## Contract checks (live, Safe Demo)

| Contract | Expected | Observed |
|---|---|---|
| Envelope | `{ok, data, error:{code,message}, meta?}` | ✔ (`api.ts` unwraps `data`, raises `ApiError` on `ok:false`) |
| `POST /api/v1/auth/exchange` | `data.token`, `tenant_id`, role flags; single-use | ✔ token returned; replay → 401 |
| `GET /api/v1/app/session` | 401 unauthenticated; 200 with bearer; role flags | ✔ |
| Role mapping | `is_school_admin → trainingOfficer`, `is_instructor → instructor`, else `learner` | ✔ learner/instructor flags correct |
| Staff endpoints for learner | 403 | ✔ `analytics`, `classes`, `teacher/dashboard` → 403 |
| Staff endpoints for instructor | 200 | ✔ `analytics`, `classes`; ✘ `teacher/dashboard` 500 (fixed locally, see F1) |
| Foreign class id | not readable | ✔ 403 |
| Spoofed tenant (`?tenant_id=`, `X-Tenant-ID`, `X-EdVidura-Tenant`) | ignored | ✔ session tenant unchanged |
| `POST /api/v1/auth/logout` with bearer | 200 | ✔ |

## Auth mechanism compatibility

| Mechanism | Frontend | Backend |
|---|---|---|
| One-time `?code=` → exchange | `RoleContext` | `auth_routes.auth_exchange` |
| Bearer token (memory only) | `api.ts` `_inMemoryBearerToken` | `Authorization: Bearer` / `X-EdVidura-Token` |
| Session cookie | `credentials: "include"` | Starlette session, `SameSite=None; Secure` on https |
| Refresh token / password login | not used | not provided |
| Expired session | 401 → `edvidura:auth-expired` → reset → `/` | 401 `auth_required` |

## Environment matrix

`VITE_API_BASE_URL` empty ⇒ same-origin (the only supported production mode).

| Environment | How the SPA reaches the API | `VITE_API_BASE_URL` |
|---|---|---|
| Local | Vite dev proxy → `EDVIDURA_API_TARGET` (default `http://127.0.0.1:8000`) | unset |
| Safe Demo | Same-origin on `edvidura-demo-app-production.up.railway.app`, or local Vite with `EDVIDURA_API_TARGET=<demo URL>` | unset |
| Staging | Same-origin on its own Railway service (none exists today) | unset |
| Production | Same-origin on `edvidura-app` | unset |

A cross-origin value is not supported: production-like backends disable CORS by design.
