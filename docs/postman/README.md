# EdVidura LMS — Mobile Postman pack

Import these files into **Postman Desktop** (or Postman web) to explore every **implemented** App API operation used by iOS / mobile clients.

## Files

| File | Purpose |
|---|---|
| `EdVidura-Mobile-API.postman_collection.json` | Collection v2.1 — **EdVidura LMS — Mobile API** |
| `EdVidura-Local.postman_environment.json` | `http://127.0.0.1:8000` |
| `EdVidura-Demo.postman_environment.json` | Safe Demo HTTPS host |
| `EdVidura-Staging.postman_environment.json` | Placeholder staging URL |
| `EdVidura-Production-Template.postman_environment.json` | Template only — no live secrets |

Companion docs (repo root `docs/`):

- `MOBILE_API_HANDOFF.md` — iOS integration guide + Swift samples
- `MOBILE_API_COVERAGE.md` — endpoint coverage table + gaps
- `edvidura-app-api.openapi.json` — OpenAPI 3.1 source of truth
- `MOBILE_API.md` — shorter App API overview

## Import (2 minutes)

1. Open Postman → **Import** → select the collection JSON and one environment JSON.
2. Top-right environment picker → **EdVidura Local** (or Demo).
3. Open folder **02 — Authentication → Bootstrap**.
4. Run **Obtain learner (student) token** (requires local API or demo with `DEMO_LAUNCH_ENABLED`).
5. Confirm `access_token` is set under environment variables (secret).
6. Call **03 — Student → Session** (or Home).

Instructor path: run **Obtain instructor (teacher) token**, then folder **09 — Teacher**.

## Folder map

| Folder | Contents |
|---|---|
| 01 Health | `/health`, App health, registry |
| 02 Authentication | Demo bootstrap, exchange, logout (no password login) |
| 03 Student | Session, home, progress, coach, tutor, passport |
| 04 Courses and Learning | Lessons, manuals, micro, XR, voice, … |
| 05 Quizzes | Quiz fetch/submit, bank, attempts |
| 06 Assignments | Assignments + practice journey |
| 07 Attendance | **Not implemented** (placeholder) |
| 08 Notifications | **Not implemented** (placeholder) |
| 09 Teacher | Dashboard, classes, students, analytics, AI, … |
| 10 Administrator | School-admin / institution (not platform `X-Admin-Key`) |
| 11 File and Media | Files meta / stream / store |
| 12 Error and Security | 401 / invalid token / role denial smoke tests |

## Security rules for mobile developers

- Never put `ADMIN_API_KEY` or `DEMO_ACCESS_CODE` in the iOS app.
- Never commit exported environments that contain real `access_token` values.
- Production environment file is a **template** — fill secrets only in private Postman vaults.
- Do not call production from automated collection runs in CI without approval.

## Regenerate from OpenAPI

```bash
python scripts/export_app_openapi.py
python scripts/generate_mobile_postman.py
```

Do not hand-edit the generated collection for endpoint inventory — change OpenAPI / generators instead.
