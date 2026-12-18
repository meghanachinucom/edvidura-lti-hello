# EdVidura API inventory

_Generated 2026-12-11 from live FastAPI route table. Audit only — no deletions._

## How to read this

- **Source of truth for registration:** `app.main:app` after `register_routers`.
- **Machine dump:** `docs/_api_inventory_raw.json` (430 routes), `docs/_api_inventory_enriched.json` (FE/test flags).
- **Public App/Auth contract:** `docs/edvidura-app-api.openapi.json` (~125 path keys).
- Auth/role columns are **static heuristics**; confirm against `app/api/app_client/authz.py` and route handlers before cleanup.
- Frontend usage is based on **string literals** in `frontend-react/src` (template URLs may under-count).

## Totals

| Metric | Count |
|--------|------:|
| All registered routes (excl. HEAD/OPTIONS) | 430 |
| `/api/v1/app/*` | 137 |
| App routes with FE literal | 119 |
| App routes without FE literal | 18 |
| App routes with pytest path literal | 97 |
| OpenAPI App path keys | 125 |
| Duplicate method+path | 0 |
| Non-`/api` routes (HTML, LTI pages, ops UI, …) | 185 |

## Surfaces

| Surface | Routes | Notes |
|---------|-------:|-------|
| `/api/v1/app` | 137 | Canonical React + mobile App API (`{ok,data,error}`) |
| `legacy-html-shell` | 121 | Jinja/HTML teacher/learn/school-admin pages (`app.shell_routes`) |
| `other` | 59 | Health, ops HTML, sales, onboard, mounts, … |
| `/api/v1/xapi` | 13 | Integration / feature / misc |
| `/api/v1/manuals` | 9 | Integration / feature / misc |
| `/api/v1/skills` | 9 | Integration / feature / misc |
| `/lti` | 9 | IMS LTI 1.3 — do not remove |
| `/api/v1/coach` | 6 | Integration / feature / misc |
| `/api/v1/events` | 4 | Integration / feature / misc |
| `/api/v1/institutions` | 4 | Integration / feature / misc |
| `/api/v1/ops` | 4 | Integration / feature / misc |
| `/api/v1/students` | 4 | Integration / feature / misc |
| `/api/v1/workforce` | 4 | Integration / feature / misc |
| `/api/v1/agents` | 3 | Integration / feature / misc |
| `/api/v1/auth` | 3 | Exchange / demo-launch / logout |
| `/api/v1/grader` | 3 | Integration / feature / misc |
| `/api/v1/adaptive` | 2 | Integration / feature / misc |
| `/api/v1/blueprints` | 2 | Integration / feature / misc |
| `/api/v1/catalogue` | 2 | Integration / feature / misc |
| `/api/v1/compliance` | 2 | Integration / feature / misc |
| `/api/v1/credentials` | 2 | Integration / feature / misc |
| `/api/v1/credits` | 2 | Integration / feature / misc |
| `/api/v1/ld` | 2 | Integration / feature / misc |
| `/api/v1/peer-review` | 2 | Integration / feature / misc |
| `/api/v1/proctoring` | 2 | Integration / feature / misc |
| `/api/v1/quiz` | 2 | Integration / feature / misc |
| `/api/v1/sme` | 2 | Integration / feature / misc |
| `/api/v1/sync` | 2 | Integration / feature / misc |
| `/api/v1/tla` | 2 | Integration / feature / misc |
| `/api/v1/video` | 2 | Integration / feature / misc |
| `/api/v1/xi` | 2 | Integration / feature / misc |
| `/api/v1/ai` | 1 | Integration / feature / misc |
| `/api/v1/analytics` | 1 | Integration / feature / misc |
| `/api/v1/blocks` | 1 | Integration / feature / misc |
| `/api/v1/experiences` | 1 | Integration / feature / misc |
| `/api/v1/graph` | 1 | Integration / feature / misc |
| `/api/v1/i18n` | 1 | Integration / feature / misc |
| `/api/v1/profiles` | 1 | Integration / feature / misc |
| `/webhooks` | 1 | Inbound ETIMS etc. |

## `/api/v1/app` inventory (detail)

| Method | Endpoint | Backend file | Function | Authentication | Required role (heuristic) | Frontend usage | Test coverage | Current status |
|--------|----------|--------------|----------|----------------|---------------------------|----------------|---------------|----------------|
| POST | `/api/v1/app/ai/author` | `app/api/app_client/routes.py` | `app_ai_author` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/ai/hint` | `app/api/app_client/routes.py` | `app_ai_hint` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/ai/remediation` | `app/api/app_client/routes.py` | `app_ai_remediation` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/ai/simplify` | `app/api/app_client/routes.py` | `app_ai_simplify` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/airgap-pack` | `app/api/app_client/routes.py` | `app_airgap_pack` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/analytics` | `app/api/app_client/routes.py` | `app_analytics` | Bearer quiz_token | instructor | school_admin | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/assignments` | `app/api/app_client/routes.py` | `app_assignments` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/attempts` | `app/api/app_client/routes.py` | `app_attempts` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/audit-pro` | `app/api/app_client/routes.py` | `app_audit_pro` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/audit-pro/attempts/{attempt_id}/verify` | `app/api/app_client/routes.py` | `app_audit_pro_verify` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/cat` | `app/api/app_client/routes.py` | `app_cat_overview` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/cat/bank` | `app/api/app_client/routes.py` | `app_cat_bank` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/cat/map` | `app/api/app_client/routes.py` | `app_cat_map` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/cat/proposals/{proposal_id}/approve` | `app/api/app_client/routes.py` | `app_cat_approve` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/cat/proposals/{proposal_id}/reject` | `app/api/app_client/routes.py` | `app_cat_reject` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/classes` | `app/api/app_client/routes.py` | `app_classes` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/classes` | `app/api/app_client/routes_school.py` | `app_teacher_class_create` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/classes/{class_id}` | `app/api/app_client/routes_school.py` | `app_teacher_class_detail` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/coach` | `app/api/app_client/routes.py` | `app_coach` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/coach/shortcuts` | `app/api/app_client/routes.py` | `app_coach_shortcuts_list` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| PUT | `/api/v1/app/coach/shortcuts` | `app/api/app_client/routes.py` | `app_coach_shortcuts_replace` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/curriculum/coverage` | `app/modules/learning_graph/routes.py` | `get_curriculum_coverage` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/dct/plans` | `app/api/app_client/routes.py` | `app_dct_plans_list` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/dct/plans` | `app/api/app_client/routes.py` | `app_dct_plan_create` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| DELETE | `/api/v1/app/dct/plans/{plan_id}` | `app/api/app_client/routes.py` | `app_dct_plan_delete` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/deep-link/items` | `app/deep_link_routes.py` | `deep_link_items_api` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | Yes (pytest literal) | Contracted / tested; FE literal miss |
| POST | `/api/v1/app/deep-link/preview` | `app/deep_link_routes.py` | `deep_link_preview_api` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/document-search` | `app/api/app_client/routes.py` | `app_document_search` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/files` | `app/api/app_client/routes.py` | `app_put_file` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| GET | `/api/v1/app/files/{file_id}` | `app/api/app_client/routes.py` | `app_fetch_json` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| GET | `/api/v1/app/files/{file_id}/meta` | `app/api/app_client/routes.py` | `app_file_meta` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| GET | `/api/v1/app/files/{file_id}/stream` | `app/api/app_client/routes.py` | `app_stream_file` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| GET | `/api/v1/app/flashcards` | `app/api/app_client/routes.py` | `app_flashcards` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/grades` | `app/api/app_client/routes.py` | `app_inbound_grade` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/groups` | `app/api/app_client/routes.py` | `app_groups` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/groups` | `app/api/app_client/routes.py` | `app_groups_create` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/groups/assign` | `app/api/app_client/routes.py` | `app_groups_assign` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/health` | `app/api/app_client/routes.py` | `app_health` | None | Public | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/home` | `app/api/app_client/routes.py` | `app_home` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/institution` | `app/api/app_client/routes_school.py` | `app_institution_get` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| PUT | `/api/v1/app/institution` | `app/api/app_client/routes_school.py` | `app_institution_update` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/iq-review` | `app/api/app_client/routes.py` | `app_iq_review` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/labs/packs` | `app/api/app_client/routes.py` | `app_labs_list` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/labs/packs` | `app/api/app_client/routes.py` | `app_labs_save` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/labs/packs/by-chapter` | `app/api/app_client/routes.py` | `app_labs_by_chapter` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | Yes (pytest literal) | Contracted / tested; FE literal miss |
| POST | `/api/v1/app/labs/packs/{pack_id}/publish` | `app/api/app_client/routes.py` | `app_labs_publish` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/labs/propose` | `app/api/app_client/routes.py` | `app_labs_propose` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/learner/passport` | `app/modules/learning_graph/routes.py` | `get_skill_passport` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/lessons` | `app/api/app_client/routes.py` | `app_lessons` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/lessons` | `app/api/app_client/routes.py` | `app_teacher_lesson_create` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| DELETE | `/api/v1/app/lessons/{lesson_id}` | `app/api/app_client/routes.py` | `app_teacher_lesson_delete` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/lessons/{lesson_id}` | `app/api/app_client/routes.py` | `app_lesson_read` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| PUT | `/api/v1/app/lessons/{lesson_id}` | `app/api/app_client/routes.py` | `app_teacher_lesson_update` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/lessons/{lesson_id}/complete` | `app/api/app_client/routes.py` | `app_lesson_complete` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/lessons/{lesson_id}/reorder` | `app/api/app_client/routes.py` | `app_teacher_lesson_reorder` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/lessons/{lesson_id}/status` | `app/api/app_client/routes.py` | `app_teacher_lesson_set_status` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/manuals` | `app/api/app_client/routes.py` | `app_manuals` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/manuals/{manual_id}` | `app/api/app_client/routes.py` | `app_manual_read` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/manuals/{manual_id}/beats` | `app/modules/interactive_books/routes.py` | `get_beats` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/manuals/{manual_id}/beats/{beat_id}/check` | `app/modules/interactive_books/routes.py` | `grade_beat` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/manuals/{manual_id}/bookmarks` | `app/api/app_client/routes.py` | `app_manual_list_bookmarks` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/manuals/{manual_id}/bookmarks` | `app/api/app_client/routes.py` | `app_manual_create_bookmark` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| DELETE | `/api/v1/app/manuals/{manual_id}/bookmarks/{bookmark_id}` | `app/api/app_client/routes.py` | `app_manual_delete_bookmark` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/manuals/{manual_id}/classes` | `app/api/app_client/routes.py` | `app_teacher_manual_classes_get` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/manuals/{manual_id}/classes` | `app/api/app_client/routes.py` | `app_teacher_manual_classes_set` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/manuals/{manual_id}/compile-beats` | `app/modules/interactive_books/routes.py` | `compile_beats` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/manuals/{manual_id}/discussions` | `app/api/app_client/routes.py` | `app_discuss_list` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/manuals/{manual_id}/discussions` | `app/api/app_client/routes.py` | `app_discuss_post` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/manuals/{manual_id}/events` | `app/api/app_client/routes.py` | `app_manual_event` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/manuals/{manual_id}/export/epub` | `app/modules/interactive_books/routes.py` | `export_epub` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/manuals/{manual_id}/export/scorm` | `app/modules/interactive_books/routes.py` | `export_scorm` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/manuals/{manual_id}/page-time` | `app/api/app_client/routes.py` | `app_manual_page_time` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/manuals/{manual_id}/progress` | `app/api/app_client/routes.py` | `app_manual_get_progress` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/manuals/{manual_id}/progress` | `app/api/app_client/routes.py` | `app_manual_save_progress` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/micro` | `app/api/app_client/routes.py` | `app_micro` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/micro/viewed` | `app/api/app_client/routes.py` | `app_micro_viewed` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/plan` | `app/api/app_client/routes.py` | `app_plan` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/ple/difference-plan` | `app/modules/learning_graph/routes.py` | `get_difference_training_plan` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/practice-journey/decide` | `app/api/app_client/routes_practice_journey.py` | `app_practice_journey_decide` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/practice-journey/evidence` | `app/api/app_client/routes_practice_journey.py` | `app_practice_journey_evidence` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/practice-journey/journey` | `app/api/app_client/routes_practice_journey.py` | `app_practice_journey_journey` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| GET | `/api/v1/app/practice-journey/learner` | `app/api/app_client/routes_practice_journey.py` | `app_practice_journey_learner` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/practice-journey/prerequisites` | `app/api/app_client/routes_practice_journey.py` | `app_practice_journey_prereq` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/practice-journey/queue` | `app/api/app_client/routes_practice_journey.py` | `app_practice_journey_queue` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| GET | `/api/v1/app/practice-journey/readiness` | `app/api/app_client/routes_practice_journey.py` | `app_practice_journey_readiness` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| POST | `/api/v1/app/practice-journey/submit` | `app/api/app_client/routes_practice_journey.py` | `app_practice_journey_submit` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/practice-journey/tasks` | `app/api/app_client/routes_practice_journey.py` | `app_practice_journey_tasks` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | Yes (pytest literal) | Contracted / tested; FE literal miss |
| GET | `/api/v1/app/pravachanas` | `app/api/app_client/routes.py` | `app_pravachanas` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/pravachanas/stats` | `app/api/app_client/routes.py` | `app_pravachana_stats` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/pravachanas/{episode_id}` | `app/api/app_client/routes.py` | `app_pravachana_read` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/pravachanas/{episode_id}/notes` | `app/api/app_client/routes.py` | `app_pravachana_notes` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/pravachanas/{episode_id}/notes` | `app/api/app_client/routes.py` | `app_pravachana_note_add` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/pravachanas/{episode_id}/progress` | `app/api/app_client/routes.py` | `app_pravachana_progress` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/progress` | `app/api/app_client/routes.py` | `app_progress` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/quiz` | `app/api/app_client/routes.py` | `app_quiz` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/quiz/bank` | `app/api/app_client/routes.py` | `app_quiz_bank` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/quiz/bank/generate` | `app/api/app_client/routes.py` | `app_quiz_bank_generate` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/quiz/bank/review` | `app/api/app_client/routes.py` | `app_quiz_bank_review` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/quiz/essay-grade` | `app/api/app_client/routes.py` | `app_quiz_essay_grade` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/quiz/export` | `app/api/app_client/routes.py` | `app_quiz_export` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/quiz/policy` | `app/api/app_client/routes.py` | `app_quiz_policy` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/quiz/questions` | `app/api/app_client/routes.py` | `app_teacher_question_create` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| DELETE | `/api/v1/app/quiz/questions/{question_id}` | `app/api/app_client/routes.py` | `app_teacher_question_delete` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/quiz/submit` | `app/api/app_client/routes.py` | `app_quiz_submit` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/roster/nrps` | `app/api/app_client/routes_school.py` | `app_roster_nrps_get` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/roster/nrps/sync` | `app/api/app_client/routes_school.py` | `app_roster_nrps_sync` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/school-admin/overview` | `app/api/app_client/routes_school.py` | `app_school_admin_overview` | Bearer quiz_token | school_admin (or staff — see authz) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/session` | `app/api/app_client/routes.py` | `app_session` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/skills-passport` | `app/api/app_client/routes.py` | `app_skills_passport` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/sme/link-competency` | `app/modules/learning_graph/routes.py` | `link_sme_competency` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| GET | `/api/v1/app/students` | `app/api/app_client/routes_school.py` | `app_students_list` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/studio/chapters/from-pdf` | `app/papermorph_routes.py` | `create_chapter_from_pdf` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| GET | `/api/v1/app/studio/chapters/{slug}` | `app/papermorph_routes.py` | `read_chapter` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/studio/chapters/{slug}/video` | `app/papermorph_routes.py` | `create_video` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| GET | `/api/v1/app/teacher/dashboard` | `app/api/app_client/routes_school.py` | `app_teacher_dashboard` | Bearer quiz_token | instructor | school_admin | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/teachers` | `app/api/app_client/routes_school.py` | `app_teachers_list` | Bearer quiz_token | school_admin (or staff — see authz) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/teachers` | `app/api/app_client/routes_school.py` | `app_teacher_create` | Bearer quiz_token | school_admin (or staff — see authz) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/tutor/diagnostic` | `app/modules/mastery_tutor/routes.py` | `run_diagnostic` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/tutor/reviews-due` | `app/modules/mastery_tutor/routes.py` | `get_reviews_due` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/tutor/skill-tree` | `app/modules/mastery_tutor/routes.py` | `get_skill_tree` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/tutor/turn` | `app/modules/mastery_tutor/routes.py` | `tutor_turn` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/ui-registry` | `app/api/app_client/routes.py` | `app_ui_registry` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | No pytest path literal | Actively used (FE literal) |
| POST | `/api/v1/app/voice/cleanup` | `app/modules/voice_studio/routes.py` | `cleanup_voice` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| POST | `/api/v1/app/voice/edit-selection` | `app/modules/voice_studio/routes.py` | `edit_selection` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/voice/languages` | `app/modules/voice_studio/routes.py` | `list_languages` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| GET | `/api/v1/app/voice/preferences` | `app/modules/voice_studio/routes.py` | `get_preferences` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| PUT | `/api/v1/app/voice/preferences` | `app/modules/voice_studio/routes.py` | `update_preferences` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | No pytest path literal | In OpenAPI surface; verify consumer |
| GET | `/api/v1/app/workforce/apprenticeship` | `app/api/app_client/routes.py` | `app_apprenticeship` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/workforce/continuity` | `app/api/app_client/routes.py` | `app_continuity` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/workforce/sim-to-real` | `app/api/app_client/routes.py` | `app_sim_to_real` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/xr/ar` | `app/api/app_client/routes.py` | `app_xr_ar` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/xr/assets` | `app/api/app_client/routes.py` | `app_xr_assets` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | Yes (pytest literal) | Contracted / tested; FE literal miss |
| GET | `/api/v1/app/xr/configurator` | `app/api/app_client/routes.py` | `app_xr_configurator` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | Yes (pytest literal) | Contracted / tested; FE literal miss |
| GET | `/api/v1/app/xr/labs` | `app/api/app_client/routes.py` | `app_xr_labs` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/xr/overview` | `app/api/app_client/routes.py` | `app_xr_overview` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/xr/store` | `app/api/app_client/routes.py` | `app_xr_store` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | Yes (string literal in frontend-react/src) | Yes (pytest literal) | Actively used (FE literal) |
| GET | `/api/v1/app/xr/vr-maintainer` | `app/api/app_client/routes.py` | `app_xr_vr_maintainer` | Bearer quiz_token (or cookie session) | learner | staff (endpoint-specific) | No literal found — may still be mobile/docs/dynamic | Yes (pytest literal) | Contracted / tested; FE literal miss |

## Auth & LTI (summary)

| Method | Endpoint | Module.function | Status |
|--------|----------|-----------------|--------|
| GET | `/.well-known/jwks.json` | `app.main.jwks` | Protocol / handoff |
| GET | `/api/v1/auth/demo-launch` | `app.auth_routes.demo_launch` | Protocol / handoff |
| POST | `/api/v1/auth/exchange` | `app.auth_routes.auth_exchange` | Protocol / handoff |
| POST | `/api/v1/auth/logout` | `app.auth_routes.auth_logout_api` | Protocol / handoff |
| GET | `/lti-integration` | `app.shell_routes.lti_integration` | Protocol / handoff |
| GET | `/lti/deep-link` | `app.deep_link_routes.deep_link_picker` | Protocol / handoff |
| POST | `/lti/deep-link/submit` | `app.deep_link_routes.deep_link_submit` | Protocol / handoff |
| GET | `/lti/launch` | `app.main.lti_launch` | Protocol / handoff |
| POST | `/lti/launch` | `app.main.lti_launch` | Protocol / handoff |
| GET | `/lti/login` | `app.main.lti_login` | Protocol / handoff |
| POST | `/lti/login` | `app.main.lti_login` | Protocol / handoff |
| GET | `/lti/register` | `app.lti_register_routes.lti_dynamic_register` | Protocol / handoff |
| POST | `/lti/register` | `app.lti_register_routes.lti_dynamic_register` | Protocol / handoff |

## Legacy HTML shell (`app.shell_routes`) — summary only

**131** routes. Examples:

- `GET /active-quizzes` → `active_quizzes`
- `GET /api/v1/manuals/{manual_id}/annotations` → `api_list_annotations`
- `POST /api/v1/manuals/{manual_id}/annotations` → `api_create_annotation`
- `POST /api/v1/manuals/{manual_id}/annotations/{annotation_id}` → `api_update_annotation`
- `POST /api/v1/manuals/{manual_id}/annotations/{annotation_id}/delete` → `api_delete_annotation`
- `GET /api/v1/manuals/{manual_id}/bookmarks` → `api_list_bookmarks`
- `POST /api/v1/manuals/{manual_id}/bookmarks` → `api_create_bookmark`
- `POST /api/v1/manuals/{manual_id}/bookmarks/{bookmark_id}/delete` → `api_delete_bookmark`
- `GET /api/v1/manuals/{manual_id}/progress` → `api_get_progress`
- `POST /api/v1/manuals/{manual_id}/progress` → `api_save_progress`
- `POST /incident` → `report_incident`
- `GET /institution-detail` → `institution_detail`
- `GET /institutions` → `institutions_shell`
- `GET /launch-hub` → `launch_hub`
- `GET /learn/activity` → `learner_activity`
- `POST /learn/ai/hint` → `learner_ai_hint`
- `GET /learn/analytics` → `learner_analytics`
- `GET /learn/coach` → `learner_coach_get`
- `POST /learn/coach` → `learner_coach_post`
- `POST /learn/coach/ask` → `learner_coach_ask_json`
- `POST /learn/coach/feedback` → `learner_coach_feedback`
- `GET /learn/coach/shortcuts` → `learner_coach_shortcuts_json`
- `GET /learn/flashcards` → `learner_flashcards_get`
- `GET /learn/gap` → `learner_gap_path`
- `POST /learn/gap/placement` → `learner_gap_placement`
- … and 106 more (see raw JSON).

These largely parallel React `/_shell/*` pages. Treat as **deprecated UI**, not as unused domain APIs, until Moodle return URLs and bookmarks are proven clear.

## Database / service dependencies

Domain SQL and rules live under `app/modules/*` (school, content, quiz, nrps, practice_journey, events, …). HTTP files should stay thin. RLS via `db.tenant_connection` / `SET LOCAL app.tenant_id`. Per-endpoint DB mapping is not exhaustively expanded here; follow imports from the listed function into `app.modules.*`.

