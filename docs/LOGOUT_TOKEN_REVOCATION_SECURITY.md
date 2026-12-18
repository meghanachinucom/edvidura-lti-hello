# Logout token revocation (security fix)

Status: implemented and tested locally on `feature/frontend-integration-live-mode`
(backend baseline `ce64da4`). **Uncommitted, not pushed, not deployed.**

## Problem

`POST /api/v1/auth/logout` only removed keys from the signed session cookie.
The learner bearer token kept working after logout:

| Where the token lived | Lifetime | Effect after old logout |
|---|---|---|
| `quiz_session_tokens` row (Postgres, raw token PK) | 1 h | bearer still resolved |
| `shared_cache` `quizctx:<token>` + in-process L1 cache | 1 h | bearer still resolved |
| Signed Starlette session cookie (`lti_slice_a.quiz_token`) | 14 days (default `max_age`) | a copied cookie still authenticated, even after the token expired, because `resolve_quiz_session` falls back to cookie data |

The bearer is an opaque `uuid4().hex` (not a JWT), so there was no
signature/claims mechanism to revoke — and no revocation store at all.

## Design

Server-side deny-list keyed by **SHA-256 of the token**, stored in the existing
Postgres `shared_cache` table (key `revoked_token:<sha256hex>`).

- **No migration / no schema change.** `shared_cache` already exists in every
  environment (`db/migration_shared_cache.sql`), is granted to `edvidura_app`,
  and is shared by all instances; rows survive restarts and redeploys.
- **Raw tokens are never stored** in the revocation entry. Revocation rows live
  14 days so they outlive the signed cookie that carries the token.
- **Checked on every authenticated request:** `session_ctx.load_context`
  checks revocation *before* any cache (so a stale L1 copy on another instance
  cannot resurrect a token), and the cookie fallback in
  `resolve_quiz_session` rejects — and clears — a cookie whose `quiz_token`
  is revoked.
- **Fail closed** in production-like environments (`production`, `staging`,
  `demo`): if the revocation check cannot reach Postgres, the token is treated
  as revoked. DB-less local development has no store and fails open.
- **Logout** revokes the presented bearer / `X-EdVidura-Token` and the token in
  the signed cookie, deletes the `quiz_session_tokens` row (under the token's
  own tenant via `tenant_connection`) and the `quizctx:` cache entry.
  - Client-presented tokens are only recorded if they resolve to a live
    context, so junk strings cannot grow the table. Cookie tokens are trusted
    (signed by `SESSION_SECRET`).
  - Idempotent: upsert on the hashed key; repeat logouts return 200.
  - Unauthenticated logout still returns `200 {"ok": true, "data": {"signed_out": true}}`.
  - Only if the revocation cannot be persisted does logout return
    `503 revocation_failed` (cookie is still cleared). The frontend's logout
    is fire-and-forget after clearing local state, so this needs no UI change.

Unchanged: token creation, 1 h expiry, exchange-code flow, role checks,
RLS/tenant isolation, response contract for success and unauthenticated calls.
No password, refresh-token or new auth mechanism.

## Files

| File | Change |
|---|---|
| `app/db.py` | `revoke_session_token`, `is_session_token_revoked`, `delete_quiz_context` |
| `app/modules/quiz/session_ctx.py` | `is_revoked`, `revoke_context`, check in `load_context` |
| `app/modules/quiz/__init__.py` | export the two new functions |
| `app/quiz_routes.py` | `revoke_quiz_context` adapter; revoked-cookie rejection |
| `app/auth_routes.py` | logout revokes presented + cookie tokens |
| `tests/test_logout_token_revocation.py` | 8 unit + 9 Postgres-backed tests |

## Deployment notes

- No database migration, no environment variable change.
- Existing sessions are **not** invalidated by deploying; only tokens that are
  logged out after the deploy are revoked.
- Adds one indexed primary-key lookup on `shared_cache` per authenticated
  request (two on the cookie-only path).

## Known limitations

- `shared_cache` has no RLS (pre-existing design). Revocation rows contain only
  a hash and no tenant data.
- `shared_cache` (`quizctx:<token>`) and `quiz_session_tokens` already store raw
  tokens as keys for live sessions (pre-existing); logout now deletes them.
- Logging out revokes the session of whoever presents the token; holding a token
  already grants full use of it, so this is not an escalation.
- A request already past the auth check when logout commits may still finish.
- Optional future hardening: a dedicated RLS-protected `revoked_session_tokens`
  table (Phase 26 pattern) — requires an additive migration and approval.
