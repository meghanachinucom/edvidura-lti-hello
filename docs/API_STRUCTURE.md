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
`docs/edvidura-app-api.openapi.json`. The Postman collection under
`postman/collections/EdVidura App API/` is generated from that contract.

The public contract contains 130 operations. The larger FastAPI route count
also includes HTML pages, LMS handshakes, webhooks, operations, diagnostics,
and Lego capability APIs; mobile developers should not map that internal
surface.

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
- `/legacy/ops/dashboard` — unmounted compatibility page; the authenticated
  `/ops/dashboard` now serves the React operator console.

