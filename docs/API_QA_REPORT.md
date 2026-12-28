# API QA Report (Phase 10)

Date: 2026-12-14. Scope: final QA after the API audit, Batch 1 cleanup and the Postman reorganisation. No APIs were deleted or changed in this phase.

## 1. Test execution report

| Check | Command | Result |
|---|---|---|
| Backend suite | `python -m pytest tests/` | 569 collected; exit code 0, 0 failures. About 33 tests skipped (they need a live DB or external service). |
| OpenAPI contract | `python scripts/validate_openapi.py --live` (with `PYTHONPATH=.`) | OK: 141 operations, 125 paths. Live coverage matches the app. |
| Postman collection | JSON parse of `postman/generated/LMS-Backend-API.postman_collection.json` | Valid v2.1.0. Name "LMS Backend API", 142 requests. |
| Prod safety gates | `python scripts/check_prod_safety.py` | OK. |
| Role/authz matrix | `tests/test_phase5_authz_matrix.py`, `test_phase1_security.py` | Included in the full run, all passing. |

Notes:
- `validate_openapi.py --live` run bare fails with `ModuleNotFoundError: No module named 'app'`. Set `PYTHONPATH` to the repo root. `sync_api_docs.py` and CI already do this.
- "shared_cache unavailable at boot" is logged when no Redis is configured locally. It is a fallback, not a failure.
- The skipped count was read from the progress output, not from a summary line.

## 2. Frontend compatibility report

- Client calls are unchanged. Batch 1 removed only the shell `POST .../bookmarks/{id}/delete` and `POST .../annotations/{id}/delete` aliases. They were replaced by the `DELETE` forms, and the test client was updated to match. The `/api/v1/app` surface the React app uses is untouched.
- `tsc --noEmit` reports 28 errors, all pre-existing and in files not modified this session:
  - `src/data/practiceJourney.ts`: 26
  - `src/data/practiceJourneyVersions.ts`: 1
  - `src/lib/practiceJourneyApi.ts`: 1
  - All are strict-mode typing issues (`noPropertyAccessFromIndexSignature`, `exactOptionalPropertyTypes`). None are API contract mismatches. They should be fixed separately.
- The Vite build and vitest could not run locally. Node 21.7.3 breaks vite and vitest (`styleText` error). The Docker and CI builds use Node 22, so run them there. Seed-fallback flag logic was checked with a plain Node assert script.
- Production builds force `VITE_SEED_FALLBACKS=false` and `VITE_ENTERPRISE_CHROME=false`.

## 3. Cleanup summary

- Routes audited: 430. Duplicate method+path pairs: 0.
- Confirmed-unused APIs (class A): 0. Nothing was deleted on the basis of "looks unused".
- Removed in Batch 1: the shell bookmark/annotation `POST .../delete` aliases only.
- Reorganised: OpenAPI tags now map to 13 LMS folders, and the Postman collection and environments were regenerated with Bearer automation variables.
- 18 `/api/v1/app` routes have no frontend literal (`files`, `practice-journey`, `voice`, `xr`, `deep-link`, `labs`, `sme`, `studio`). They are kept for review.

## 4. Open items (not done, need your decision)

1. Batch 2: demote the legacy Jinja HTML shell (about 121 routes) behind a `LEGACY_HTML_SHELL` flag.
2. Master phases 6-9 as specified: dedicated regression collection, `api-testing/` tree, Local/Development/Staging environments.
3. Run `vite build` and `vitest` under Node 22.

Resolved after this report was first written:
- The 28 `tsc` errors are fixed; `tsc --noEmit` now reports 0 errors.
- `tests/test_phase6_files_pj_routes.py` (new, 14 tests) covers `/api/v1/app/files*` and the practice-journey GET routes: auth, role gates, subject IDOR and error mapping.
