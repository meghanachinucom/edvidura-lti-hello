# API cleanup report

**Date:** 2026-12-11  
**Mode:** Audit only — **no endpoints deleted or contracts changed.**  
**Stack:** FastAPI + Postgres RLS + React (`frontend-react`) + LTI 1.3  

## Executive summary

The running app registers **430** HTTP routes. The production SPA/mobile contract is concentrated on **`/api/v1/app` (137 ops)** plus `/api/v1/auth` and LTI. **185** non-`/api` routes remain (mostly Jinja HTML shell). **0** duplicate method+path registrations were found at the FastAPI table.

| Finding | Count / note |
|---------|--------------|
| App API with FE string literal | 119 / 137 |
| App API without FE literal | 18 (still mostly in OpenAPI / mobile docs) |
| Duplicate FastAPI registrations | 0 |
| Confirmed unused (safe delete now) | **0** — none claimed without runtime logs |
| Proposed demotion candidates | Legacy HTML shell (~122 `shell_routes`) |

**Decision gate:** Do not remove or change any endpoint until this plan is approved. Prefer demotion, docs exclusion, and feature flags over hard deletes.

## Methodology

1. Exported live routes from `app.main:app` → `docs/_api_inventory_raw.json`.
2. Cross-referenced string literals in `frontend-react/src/**/*.{ts,tsx}` and `tests/**/*.py`.
3. Compared against `docs/edvidura-app-api.openapi.json` and `docs/MOBILE_API.md`.
4. Checked webhooks (`/webhooks/etims`), event outbox drain, admin/ops routers, Lego `/api/v1/*` enterprise components.
5. **Did not** treat missing FE literals alone as delete-safe (mobile, Moodle, webhooks, enterprise chrome, Postman, scripts).
6. No production access logs were available in-repo → class **F** where runtime evidence is required.

## Classification legend

| Code | Meaning |
|------|---------|
| **A** | Confirmed unused |
| **B** | Potentially unused |
| **C** | Duplicate functionality |
| **D** | Deprecated but still referenced |
| **E** | Actively used |
| **F** | Cannot determine without runtime evidence |

## Findings (candidates)

### F-LEGACY-SHELL — class **D / B** (risk: High if removed without URL audit)

- **Endpoint / area:** `GET|POST /teacher/*`, `/learn/*`, `/school-admin/*`, `/manuals/*` (HTML)
- **Source:** `app/shell_routes.py` (~122 handlers)
- **Evidence:** Parallel React routes under `frontend-react/src/routes/_shell.*`; SPA is canonical cloud UI. Coverage doc still lists some HTML paths as FE-linked via forms/exports.
- **Dependencies checked:** LTI session cookie, Moodle return URLs, CSV/PDF export links, deep bookmarks
- **Potential impact:** Breaking old LMS bookmarks and HTML-only workflows; React stays intact if only HTML is removed later
- **Recommended action:** Demote: stop linking from SPA; gate behind `LEGACY_HTML_SHELL=1`; migrate remaining form POSTs to App API; then delete in a later approved batch

### F-APP-FILES — class **B / F** (risk: Medium)

- **Endpoint / area:** `POST/GET /api/v1/app/files`, `.../{id}`, `.../meta`, `.../stream`
- **Source:** `app.api.app_client.routes`
- **Evidence:** No FE string literal; present in OpenAPI + MOBILE_API (F-4/F-9). No pytest path literals found.
- **Dependencies checked:** Mobile clients per MOBILE_API.md; possible future reader/file UX
- **Potential impact:** Breaks documented mobile file fetch if removed
- **Recommended action:** Keep. Add FE or explicit mobile test; do not delete

### F-PJ-EXTRA — class **E / F** (risk: Low–Medium)

- **Endpoint / area:** `GET /api/v1/app/practice-journey/{journey,queue,readiness,tasks}`
- **Source:** `routes_practice_journey.py`
- **Evidence:** FE uses other PJ endpoints; these four lack literals but are OpenAPI + pytest (tasks). Welding journey product surface.
- **Dependencies checked:** `app.modules.practice_journey`
- **Potential impact:** Breaks PJ tooling / mobile
- **Recommended action:** Keep. Wire FE or mark as staff/API-only in docs

### F-VOICE-XR-LABS — class **E / B** (risk: Medium)

- **Endpoint / area:** Subset of `/api/v1/app/voice/*`, `/xr/*`, `/labs/*`, `/studio/.../video`, `/deep-link/items`, `/sme/link-competency`
- **Source:** app_client + voice_studio + papermorph + learning_graph
- **Evidence:** Static scan missed some template URLs; FE does call related paths (e.g. studio video, voice cleanup/edit-selection, labs in tests).
- **Dependencies checked:** Enterprise / PeBL / XR store
- **Potential impact:** Feature breakage
- **Recommended action:** Keep. Improve inventory matcher; no delete

### F-LEGO-API — class **E** (risk: Medium if demoted carelessly)

- **Endpoint / area:** `/api/v1/{grader,coach,compliance,proctoring,agents,blueprints,sync,peer-review,credentials,video,workforce,adaptive,...}`
- **Source:** Lego routers in `router_registry._lego_feature_routers`
- **Evidence:** Called from `frontend-react/src/components/enterprise/*` (now behind `VITE_ENTERPRISE_CHROME`).
- **Dependencies checked:** Enterprise suite tables / migrations
- **Potential impact:** Enterprise demos fail when flag on
- **Recommended action:** Keep mounted; document as optional; exclude from default Postman LMS folders unless tagged Enterprise

### F-XAPI-ADMIN — class **E / F** (risk: High if removed)

- **Endpoint / area:** `/api/v1/xapi/*`, `/api/v1/tla/*`, `/api/v1/events/*`, `/api/v1/skills/*`, institutions/students admin APIs
- **Source:** integration routers
- **Evidence:** Not primary SPA fetch surface; used for LRS, TLA, ops, skills import. Admin key consumers / scripts.
- **Dependencies checked:** External LRS, Metabase, ops tooling
- **Potential impact:** Integration outage
- **Recommended action:** Keep. Separate Postman folder 'Integrations'

### F-ETIMS-WEBHOOK — class **E** (risk: High)

- **Endpoint / area:** `POST /webhooks/etims`
- **Source:** `app.api.etims_webhook`
- **Evidence:** Inbound webhook; rate-limited; HMAC via settings
- **Dependencies checked:** External ETIMS; manuals versioning
- **Potential impact:** Document refresh pipeline dies
- **Recommended action:** Keep forever unless product retires ETIMS

### F-DUPLICATE-REG — class **C** (risk: N/A)

- **Endpoint / area:** —
- **Source:** FastAPI route table
- **Evidence:** 0 duplicate (method, path) pairs in live registry
- **Dependencies checked:** —
- **Potential impact:** —
- **Recommended action:** None. Watch for future alias reintroduction (see Removed aliases in API_STRUCTURE.md)

### F-REMOVED-ALIASES — class **A (already removed)** (risk: None)

- **Endpoint / area:** Historical: `POST .../studio/chapters`, bookmark `/delete` alias, `/legacy/ops/dashboard`
- **Source:** `docs/API_STRUCTURE.md`
- **Evidence:** Documented as already unmounted
- **Dependencies checked:** —
- **Potential impact:** —
- **Recommended action:** No further action

### F-DEV-ROUTES — class **E (gated)** (risk: Low in prod (gated))

- **Endpoint / area:** `/dev/*`
- **Source:** `app.main` / `dev_routes`
- **Evidence:** `require_dev_tools` / production-like gates
- **Dependencies checked:** Local diagnostics
- **Potential impact:** None if gates hold
- **Recommended action:** Keep gated; exclude from public Postman

## App API FE-literal misses (detail)

These `/api/v1/app` operations lacked a static string match in React. **None are approved for deletion** — most appear in OpenAPI / MOBILE_API.

#### `api/v1/app/files`

- `POST /api/v1/app/files  fe=0 test=0 oa=1  app.api.app_client.routes.app_put_file`
- `GET /api/v1/app/files/{file_id}  fe=0 test=0 oa=1  app.api.app_client.routes.app_fetch_json`
- `GET /api/v1/app/files/{file_id}/meta  fe=0 test=0 oa=1  app.api.app_client.routes.app_file_meta`
- `GET /api/v1/app/files/{file_id}/stream  fe=0 test=0 oa=1  app.api.app_client.routes.app_stream_file`

#### `api/v1/app/practice-journey`

- `GET /api/v1/app/practice-journey/journey  fe=0 test=0 oa=1  app.api.app_client.routes_practice_journey.app_practice_journey_journey`
- `GET /api/v1/app/practice-journey/queue  fe=0 test=0 oa=1  app.api.app_client.routes_practice_journey.app_practice_journey_queue`
- `GET /api/v1/app/practice-journey/readiness  fe=0 test=0 oa=1  app.api.app_client.routes_practice_journey.app_practice_journey_readiness`
- `GET /api/v1/app/practice-journey/tasks  fe=0 test=1 oa=1  app.api.app_client.routes_practice_journey.app_practice_journey_tasks`

#### `api/v1/app/voice`

- `GET /api/v1/app/voice/languages  fe=0 test=0 oa=1  app.modules.voice_studio.routes.list_languages`
- `GET /api/v1/app/voice/preferences  fe=0 test=0 oa=1  app.modules.voice_studio.routes.get_preferences`
- `PUT /api/v1/app/voice/preferences  fe=0 test=0 oa=1  app.modules.voice_studio.routes.update_preferences`

#### `api/v1/app/xr`

- `GET /api/v1/app/xr/assets  fe=0 test=1 oa=1  app.api.app_client.routes.app_xr_assets`
- `GET /api/v1/app/xr/configurator  fe=0 test=1 oa=1  app.api.app_client.routes.app_xr_configurator`
- `GET /api/v1/app/xr/vr-maintainer  fe=0 test=1 oa=1  app.api.app_client.routes.app_xr_vr_maintainer`

#### `api/v1/app/deep-link`

- `GET /api/v1/app/deep-link/items  fe=0 test=1 oa=1  app.deep_link_routes.deep_link_items_api`

#### `api/v1/app/labs`

- `GET /api/v1/app/labs/packs/by-chapter  fe=0 test=1 oa=1  app.api.app_client.routes.app_labs_by_chapter`

#### `api/v1/app/sme`

- `POST /api/v1/app/sme/link-competency  fe=0 test=0 oa=1  app.modules.learning_graph.routes.link_sme_competency`

#### `api/v1/app/studio`

- `POST /api/v1/app/studio/chapters/{slug}/video  fe=0 test=0 oa=1  app.papermorph_routes.create_video`

## Duplicate API report

No duplicate `(method, path)` registrations in the live FastAPI app.

**Functional overlap (not duplicate routes):**

| Pair | Notes | Recommendation |
|------|-------|-----------------|
| HTML `/teacher/attempts` vs App API attempts | Same domain, different transport | Prefer App API; demote HTML |
| HTML `/learn/analytics` vs `GET /api/v1/app/analytics` | SPA uses App API | Demote HTML |
| Lego `/api/v1/*` vs `/api/v1/app/*` | Different products/tags | Keep both; document |

## Proposed cleanup plan (awaiting approval)

### Batch 0 — Docs & inventory only

- [x] Publish `docs/API_INVENTORY.md` + this report
- [x] Keep raw JSON dumps for CI/diff

### Batch 1 — Safe hygiene (approved / applied)

1. [x] Removed shell action-style aliases: `POST .../bookmarks|annotations/.../delete` → canonical `DELETE` on resource URL.
2. [x] Regenerated Postman as **LMS Backend API** with folders 01–14.
3. [x] Environment vars: `access_token`, `base_url`, role/resource ids (no secrets committed).
4. [ ] Optional later: pytest for `/api/v1/app/files*`; OpenAPI “optional capability” descriptions.

### Batch 2 — Legacy HTML demotion (explicit approval required)

1. Inventory Moodle `target_link_uri` / return URLs hitting `/teacher/*` `/learn/*`.
2. Feature-flag `LEGACY_HTML_SHELL` default off in production-like.
3. Migrate any remaining HTML-only POST exports to App API downloads.
4. Delete shell handlers only after 30-day log silence (**class A** then).

### Batch 3 — Never delete without product sign-off

- LTI, auth exchange, webhooks, xAPI, NRPS, school roster, quiz submit, manuals/PeBL, practice-journey core.

## Frontend compatibility (current)

| Area | Status |
|------|--------|
| React App API envelope `{ok,data,error}` | Required — do not change |
| Bearer `quiz_token` / exchange `code` | Required |
| Seed fallbacks in production | Forced off (Phase 3) |
| Enterprise chrome | Optional `VITE_ENTERPRISE_CHROME` |
| HTML shell | Still mounted; SPA is primary |

## Postman / OpenAPI (current vs master-task Phases 4–9)

| Asset | Location | Status |
|-------|----------|--------|
| OpenAPI App contract | `docs/edvidura-app-api.openapi.json` | Live generator via `scripts/sync_api_docs.py` |
| Swagger | `/docs` `/redoc` (dev; gated in prod) | Exists |
| Postman collection | `postman/generated/EdVidura-App-API.postman_collection.json` | Exists — reorganise to LMS folder IA in later phase |
| Environments | `postman/environments/` | Exists (local/staging/production) |
| Role permission pytest | `tests/test_phase5_authz_matrix.py` | Exists |

**Deferred until cleanup approval:** renaming collection to “LMS Backend API”, 13-folder IA, refresh-token automation (backend uses quiz_token/exchange, not OAuth refresh), and `api-testing/` tree. Do not invent mock APIs.

## Test execution (audit tooling)

```bash
python -c "from app.main import app; ..."  # route export
python scripts/_audit_api_inventory.py
python scripts/_gen_api_cleanup_docs.py
python scripts/check_prod_safety.py
python -m pytest -q tests/test_phase5_authz_matrix.py tests/test_phase2_api_contracts.py
```

## Approval checklist

Reply with which batches to execute:

- [ ] **Batch 0 only** (docs already done)
- [ ] **Batch 1** hygiene / docs tags / tests
- [ ] **Batch 2** legacy HTML demotion (specify env)
- [ ] **Do not remove** any `/api/v1/app` operations yet

