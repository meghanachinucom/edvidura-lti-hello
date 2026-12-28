# API Compatibility Report — frontend vs ce64da4

Source of truth: the backend route table of `ce64da4` (FastAPI), compared with every API path referenced in `frontend-react/src` by `python scripts/audit_frontend_api_paths.py`.

## Summary

| Metric | Result |
|--------|--------|
| Distinct backend paths called by the frontend | 141 |
| Matched to a real backend route | 139 (the audit reports 138; `cat/proposals/{id}/{action}` is a false positive, since `approve` and `reject` both exist) |
| Missing on ce64da4 | 2: `/api/v1/app/live/config`, `/api/v1/app/live/session` (plus the `live/ws` WebSocket) |
| Invented / unsupported endpoints added by this integration | 0 |

**Verdict: PASS**, with Live Mode's realtime backend documented as not available on ce64da4.

## Workflow compatibility

| Area | Frontend calls | Backend (ce64da4) | Status |
|---|---|---|---|
| LTI launch → exchange | `?code=` → `POST /api/v1/auth/exchange` | Single-use code, returns `data.token` and a cookie | Compatible |
| Session / roles | `GET /api/v1/app/session` | `is_instructor`, `is_school_admin`, `tenant_id`, `class_id` | Compatible |
| Logout | `POST /api/v1/auth/logout` + local token clear | Clears cookie session only | Compatible; bearer revocation is a backend gap |
| Student home / lessons | `/app/home`, `/app/lessons`, `/app/attempts` | Real data | Compatible |
| Quiz | `GET /app/quiz[?practice=1]`, `POST /app/quiz/submit {answers, practice}` | Server-side grading; answer keys never sent; submit returns 201 with `attempt_id`, `score` | Compatible |
| Instructor | `/app/attempts`, `/app/analytics`, `/app/classes`, `/app/teacher/dashboard`, `/app/quiz/essay-grade`, `/app/quiz/bank/*`, `/app/lessons` (POST) | Staff-only (403 for learners) | Compatible |
| Manual reader (SPA) | `GET /app/manuals`, `GET /app/manuals/{id}`, progress/bookmarks/events/discussions | Class-scoped for learners; IDOR → 403 | Compatible |
| Standalone EPUB reader | `/read/manuals/{id}?sig=…`, `/read/manuals/{id}/epub-files/*` | HMAC-signed, server-rendered; proxied by Vercel rewrites | Compatible (forged `sig` → 403) |
| Coach / tutor | `/app/coach`, `/app/tutor/skill-tree`, `/app/tutor/diagnostic`, `/app/tutor/turn` | Present | Compatible |
| Live Mode realtime | `/app/live/config`, `/app/live/session`, `WS /app/live/ws/{id}` | Absent | **Missing**; frontend falls back to browser voice + `/app/coach` |
| Admin | `/admin/*` with `X-Admin-Key` | Not proxied by Vercel; never sent from the SPA | Correctly not exposed |

## Authentication compatibility

- The bearer header is the primary credential, and the cookie is secondary for iframe/LTI persistence.
- CSRF applies only to cookie-only unsafe requests. Bearer requests are unaffected. The Vercel origin must be in `CSRF_TRUSTED_ORIGINS` (production now has it).
- Tenant comes from the server session only. Spoofed `X-Tenant-ID` / `tenant_id` query is ignored (verified).

## Request/response notes

- Envelope: `{ ok, data, error: {code, message} }`. The client unwraps `data` and raises `ApiError` otherwise.
- `POST /app/quiz/submit` returns **201** (not 200). The frontend reads `attempt_id` from the body and is unaffected.
- `GET /app/manuals` returns `[]` for learners without a class binding (by design: no tenant-wide listing).

## Pre-existing frontend behaviours worth noting (not changed here)

- `QuizSession` falls back to the bundled `checkpointQuiz` if `GET /app/quiz` fails with a non-401 error. That can mask an outage on the quiz page; recommend gating it with `seedFallbackEnabled()`.
- `/review` "sign in" with local demo accounts is a review-only UI convenience. It sets no bearer and every API call still returns 401.
