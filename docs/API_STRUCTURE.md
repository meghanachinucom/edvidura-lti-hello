# API structure

EdVidura exposes several HTTP surfaces for different consumers. They are
registered centrally in `app/api/router_registry.py`; domain behavior remains
inside `app/modules/`.

## Supported surfaces

- `/api/v1/app/*` — React and mobile application API. Bearer authentication,
  tenant-scoped, and documented in `docs/edvidura-app-api.openapi.json`.
- `/api/v1/auth/*` — browser/mobile launch exchange and logout.
- `/admin/*`, `/api/v1/ops/*` — platform operations and tenant configuration.
- `/lti/*`, `/.well-known/*` — LMS protocol endpoints. These are not frontend
  APIs and must remain stable.
- `/xapi/*`, `/api/v1/tla/*`, `/api/v1/events/*`, `/api/v1/etims/*` —
  integration and telemetry contracts.
- `/api/v1/<feature>/*` — mounted Lego capability APIs used by dedicated React
  components or the dynamic workspace.
- `/dev/*` — diagnostics guarded by development-only checks.

## Contract source

`scripts/export_app_openapi.py` generates the public web/mobile contract at
`docs/edvidura-app-api.openapi.json`. Enrichment (tags, BearerAuth, envelope
schemas) lives in `app/openapi_docs.py`.

Regenerate + validate + Postman JSON:

```bash
python scripts/sync_api_docs.py --live
```

- Structured Postman v3 tree: `postman/collections/EdVidura App API/`
- Importable Collection v2.1: `postman/generated/EdVidura-App-API.postman_collection.json`
- Environments: `postman/environments/`
- Workflow detail: [`docs/API_DOCS_WORKFLOW.md`](API_DOCS_WORKFLOW.md)

Interactive Swagger (`/docs`, `/redoc`, `/openapi.json`) is on in development
and off in staging/production unless `OPENAPI_DOCS_ENABLED=1`.

The public contract is ~130 operations. The larger FastAPI route count also
includes HTML pages, LMS handshakes, webhooks, operations, diagnostics, and
Lego capability APIs; mobile developers should not map that internal surface.

## Response envelope

App and Auth JSON use `{ok, data, error, meta?}` (`app/api/app_client/envelope.py`).
Do not migrate callers to a `{success, message}` wrapper.

## Cleanup audit

Latest inventory and unused/duplicate analysis (no deletions until approved):

- [`docs/API_INVENTORY.md`](API_INVENTORY.md) — route inventory
- [`docs/API_CLEANUP_REPORT.md`](API_CLEANUP_REPORT.md) — classifications + proposed batches

## Removal policy

An endpoint can be removed only when it has:

1. no React/mobile caller,
2. no protocol or external integration role,
3. no Lego/dynamic-workspace dependency, and
4. no supported compatibility contract.

Prefer one canonical REST operation. Compatibility aliases require a named
consumer and should be excluded from OpenAPI when they must temporarily remain.

## Removed aliases

- `POST /api/v1/app/studio/chapters` — obsolete three-line video generator.
- `POST /api/v1/app/manuals/{manual_id}/bookmarks/{bookmark_id}/delete` —
  duplicate action-style alias; use canonical `DELETE` on the bookmark URL.
- `POST /api/v1/manuals/{manual_id}/bookmarks/{bookmark_id}/delete` and
  `POST /api/v1/manuals/{manual_id}/annotations/{annotation_id}/delete` —
  shell JSON action-style aliases; use `DELETE` on the resource URL.
- `/legacy/ops/dashboard` — unmounted compatibility page; the authenticated
  `/ops/dashboard` now serves the React operator console.

