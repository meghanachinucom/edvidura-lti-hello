# API documentation workflow

EdVidura’s **App API** (`/api/v1/app`, `/api/v1/auth`, `/health`) is documented
from FastAPI’s native OpenAPI. Interactive Swagger stays in sync with route
code; the published contract and Postman collection are regenerated from that
same source.

## Current architecture

| Layer | Location | Notes |
|-------|----------|--------|
| Framework | FastAPI | `/docs`, `/redoc`, `/openapi.json` when docs are enabled |
| Enrichment | `app/openapi_docs.py` | Tags, BearerAuth, envelope schemas |
| Public contract | `docs/edvidura-app-api.openapi.json` | App/Auth/health only (~130 ops) |
| Postman v3 tree | `postman/collections/EdVidura App API/` | Existing structured collection |
| Postman generated | `postman/generated/LMS-Backend-API.postman_collection.json` (mirrored as `EdVidura-App-API.postman_collection.json`) | LMS folders 01–14; Collection v2.1 |
| Environments | `postman/environments/*.postman_environment.json` | local / staging / production (+ role envs); `access_token` |
| Domain modules | `app/modules/` | Business logic (not routes) |
| App routes | `app/api/app_client/` | Thin handlers + `{ok,data,error}` envelope |
| DB | PostgreSQL + RLS via `app/db.py` | No ORM; psycopg3 |

**Response envelope (do not break):**

```json
{"ok": true, "data": {}, "error": null, "meta": null}
```

```json
{"ok": false, "data": null, "error": {"code": "…", "message": "…", "details": null}}
```

A `{success, message, error_code}` wrapper was **not** adopted — React already
depends on `ok` / `error.code`.

## Docs URLs

| Environment | `/docs` `/redoc` `/openapi.json` |
|-------------|----------------------------------|
| `ENVIRONMENT=development` | On |
| staging / production | Off unless `OPENAPI_DOCS_ENABLED=1` |

## Developer loop

1. Add or change a route under the correct router (`app/api/app_client`, auth, …).
2. Use Pydantic models / typed params so OpenAPI captures request/response shapes.
3. Return `envelope.ok` / `envelope.fail` for App API consistency.
4. Run:

```bash
python scripts/sync_api_docs.py --live
```

5. Commit updated `docs/edvidura-app-api.openapi.json` and
   `postman/generated/EdVidura-App-API.postman_collection.json` when the public
   surface changes.
6. Import the generated collection (or use the v3 tree) + an environment file.
7. Set `bearerToken` from Auth exchange / demo-launch — **never commit real tokens**.

### Individual scripts

```bash
python scripts/export_app_openapi.py    # → docs/edvidura-app-api.openapi.json
python scripts/generate_postman.py      # → postman/generated/…
python scripts/validate_openapi.py      # contract quality gates
python scripts/validate_openapi.py --live
```

## Auth + role testing (Postman / Swagger)

The generated collection uses a **clean role layout** (no duplicated shared routes):

| Folder | Contents |
|--------|----------|
| **Auth** | Tokens (Student / Teacher / Admin), Logout, Health |
| **Common** | Any signed-in role — module subfolders |
| **Teacher** | Staff-only (instructor or school admin) |
| **Admin** | School-admin only |

Environments: `postman/environments/{student,teacher,admin}.postman_environment.json`.

1. Select the role environment (or use collection `bearerToken`).
2. Run **Auth → Tokens → Get … token** (dev only; captures redirect `token=`).
3. Students use **Common** only; teachers use **Common + Teacher**; admins use all.
4. Expect **403** when a student token hits **Teacher** / **Admin** routes.

Swagger: `/docs` → each operation lists **Roles** via `x-edvidura-roles`.  
Authorize with the Bearer token for the persona under test.

## CI

`.github/workflows/api-contract.yml` regenerates the contract, validates it
(`--live`), and regenerates Postman JSON. It fails if validation fails or the
checked-in OpenAPI/Postman artifacts drift from what the scripts produce.

## Related docs

- `docs/API_STRUCTURE.md` — surfaces and removal policy
- `docs/MOBILE_API.md` — mobile client notes
- `postman/skills/api-engineer/SKILL.md` — API change process
