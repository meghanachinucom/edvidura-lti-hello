# Consolidated Production Data Integrity Audit (read-only phase)

Branch: `feature/frontend-integration-live-mode` · HEAD `fa476ef` · date 2026-12-18
Phase: **audit only**. No application code, build output, Git state, environment,
database, Railway or Vercel configuration was changed in this phase. This file is
the only artifact written.

## 0. How to read this report

Every finding was checked against two code states:

| State | Meaning |
|---|---|
| **HEAD** | Committed code on the branch (what PR #8 would merge). |
| **WT** | The current *uncommitted* working tree. It already contains a remediation pass from the previous session. That remediation is **not committed, not reviewed, not deployed**. |

Status values in the register:

| Status | Meaning |
|---|---|
| **OPEN** | Unsafe behaviour is present in WT (and in HEAD unless noted). |
| **WT-REM** | Unsafe in HEAD. WT code prevents it in a production build (verified by reading the code; only some items have unit tests). It is not fixed until reviewed, committed and released. |

Severity follows the brief: P0 critical integrity, P1 high, P2 medium, P3 low.
Where I moved a reviewer's severity, the reason is stated in the row or in section 5.

---

## 1. Audit coverage and missing reviews

All three role reviews exist. They are read-only subagent reports from the same
session (2026-12-18 ~20:43 IST), not repository files:

| Review | Scope | Reviewer's count | Source transcript |
|---|---|---|---|
| Teacher routes | 14 teacher route files + `components/teacher/*` | "14 high, ~20 medium" (the high table actually has 29 rows) | `7e2c0f8d` |
| Learner routes | 16 learner routes + `components/learner/*`, AppShell, RoleContext | 24 unsafe (12 high) + whole-tree grep | `74ab5699` |
| Admin/Ops routes | onboard, LTI, index, school-admin/*, ops, institutions, `components/enterprise/*`, prototype | 13 high, 9 medium | `cf6d03bc` |

**No review is missing.** Coverage gaps: the reviewers did not line-audit every
route that imports `@/data` (they relied on the presence of `seedFallbackEnabled()`),
and `_shell.xr-store.tsx`, `_shell.blocks.tsx`, `_shell.home.tsx` were only covered by
grep. These are listed in section 11.

Additional sources inspected for verification: `src/lib/adapters.ts`,
`src/lib/api.ts` consumers, `src/data/*`, backend `app/onboard_routes.py`,
`app/ops_routes.py`, `app/api/app_client/routes.py`, `app/shell_routes.py`,
`app/modules/events/firehose.py`, `app/modules/coach/quiz_minter.py`,
`app/modules/interactive_books/*`, `app/api/app_client/routes_practice_journey.py`,
`app/auth_routes.py`, `app/csrf_guard.py`, `app/main.py` (SPA routing).

---

## 2. Verified Teacher findings

Summary: every high-severity teacher finding was confirmed in HEAD. 22 of the 24
P0 items are WT-REM. **Two P0 items are OPEN in both HEAD and WT and were not in the
teacher review**: `T-36` and `T-37` on `/teacher/ai/generate`. One P1 (`T-52`) was
missed by the previous remediation.

Severity changes vs the teacher review:
- `T-40` raised (message mismatch → P0): `TeacherLessonCreateIn.status` defaults to
  `"published"`, so HEAD's "save draft" POST without `status` **publishes the lesson to
  learners**.
- `T-03` raised (medium → P0): `course_id: "RHS-C08"` is not a UUID
  (`course_id: UUID | None`), so every lesson create returned 422 behind a fake
  "Created" message.
- Local-only "saved" states that write nothing and affect no other user (skills
  role add) are P1, not P0.

## 3. Verified Student (learner) findings

Summary: 12 P0 confirmed in HEAD; 11 are WT-REM. **`L-14` (micro-learning posts
fabricated progress) is OPEN** — the learner review rated it medium; it persists
invented learner data, so it is P0.

Severity changes vs the learner review:
- `L-06` lowered (high → P1): `GET /api/v1/events/stream` requires a `StaffSession`
  (`firehose.get_event_stream`). Learners never receive other learners' events; the
  defect is mislabelling ("Alice Nguyen") for staff and an empty page for learners
  (`L-07`, new integration gap).
- `L-14` raised (medium → P0), see above.
- `L-19` raised (medium → P1): "Recommended next" uses seed `lessons` and seed
  `markedDone`, misrepresenting progress.

## 4. Verified Admin/Ops findings

Summary: 8 P0 confirmed in HEAD; all 8 are WT-REM (pages blocked or gated).
Integration gaps remain OPEN: onboarding has no working production UI (`A-02`) and
LRS retry always fails (`A-08`).

Corrections to the admin/ops review:
- `A-09`: the proposed fix "render `integration_status.db_healthy`" is **invalid** —
  `/api/v1/ops/overview` returns `tenants`, `institutions`, `platforms`,
  `integration_status{schema, local_xapi_store, yet_analytics_lrs, metabase,
  product_complete, docs}`. There is no DB health field. The finding (hardcoded
  "Healthy") stands.
- `A-12` (`/review`): kept as P2 OPEN, not "static content": the route is served in
  production (`review` is in `_SPA_CLIENT_ROOTS`) and shows a "Production Deployment
  Ready" badge. Backend `/api/v1/auth/demo-launch` returns 404 in production-like
  environments unless `DEMO_LAUNCH_ENABLED` is set.

### 4.1 Onboarding integration (requested deep check)

Backend contract (`app/onboard_routes.py`):

| Endpoint | Request | Auth | Response |
|---|---|---|---|
| `POST /onboard/connect` | form: `admin_key`, `name` (req, ≤120), `slug`, `segment` | `admin_key_matches(admin_key)` **or** `session.ops_auth.roles ∋ ops/admin` | `303` → `/onboard?invite=<token>&ok=…` or `/onboard?err=…` |
| `POST /onboard/tenant` | form: `admin_key`, `slug` (req, `^[a-z0-9][a-z0-9_-]{1,62}$`), `name` (req), `segment` | same | `303` → `/onboard?ok=…` / `?err=…` |
| `POST /onboard/platform` | form: `admin_key`, `tenant_id` (UUID), `issuer` (http(s)://host, no path), `client_id` (≤200), `deployment_ids` (CSV ≤20) | same | `303` → `/onboard?ok=…` / `?err=…` |
| `GET /onboard` | — | inventory only for ops | Jinja `onboard.html` |

All are `application/x-www-form-urlencoded` posts returning redirects; none returns
JSON. CSRF: `CsrfOriginGuardMiddleware` checks Origin/Referer for cookie-authenticated
unsafe requests.

Frontend (`src/routes/_shell.onboard.tsx`):

| Question | HEAD | WT |
|---|---|---|
| Calls the correct endpoint | **No call at all** | No call (page blocked) |
| Correct request shape | N/A. UI collects `name`, `issuer`, `key`; backend `connect` takes `name/slug/segment` (no issuer), `platform` takes `tenant_id/issuer/client_id/deployment_ids` | N/A |
| Auth/errors | Compares key to `mockState.onboard.validAdminKey = "demo-admin-key"` **in the browser** | Not rendered in production |
| Success only after backend | **No** — `setCreated(true)` locally, then shows Moodle settings built from `toolBase = "http://localhost:8000"` (`src/data/institute.ts:16`) | N/A |
| Fails closed in production | **No** | Yes (`demoOnly` → "Not available yet") |

Routing conflict: `onboard` is in `_SPA_CLIENT_ROOTS` (`app/main.py:887-914`), so in
production `GET /onboard` serves the SPA and shadows the real Jinja onboarding page.
The backend's own `303 → /onboard?ok|err|invite=` redirects land on the SPA, which
ignores those parameters. Net effect: **in HEAD the production onboarding page is
fake; in WT it is honestly unavailable, but there is still no working onboarding UI
in production** unless `LEGACY_HTML_SHELL=1`. (`A-01`, `A-02`.)

## 5. Shared findings

`adaptAttempt` (`src/lib/adapters.ts:316-341`):

| Field | HEAD | WT |
|---|---|---|
| `quizId` | `"qz-checkpoint"` for every attempt → seed title "Riverside Algebra check" | `course_label || "Quiz attempt"` |
| `outOf` | `5` for every attempt; i18n `shared.scoreOf = "{n} of 5"` | `max(max_score, 1)`; `"{n} of {outOf}"` |
| pass/fail | consumers compute `score / 5 >= 0.6` | `score / outOf` |
| `personId` | `subject || "p-learner"` | unchanged |
| `submittedAt` | `created_at || now()` | unchanged |

Backend semantics (`_attempt_card`, `app_client/routes.py:193-219`): `score` is raw
points, `max_score` is the maximum (may be 0), `score_percent` is `null` when
`max_score` is 0.

Consumers (9 routes): `_shell.quiz.index`, `_shell.active-quizzes`,
`_shell.learn.analytics`, `_shell.lessons.index`, `_shell.quiz.result.$attemptId`,
`_shell.teacher.analytics`, `_shell.launch-hub`, `_shell.teacher.attempts`, plus
`quiz.result` held-attempt path. Impact in HEAD: a 7/10 attempt shows "7 of 5"
(140 %), a 3/10 counts as passed, all attempts are grouped under the seed quiz in
the teacher module chart and quiz filter. WT residual: `max_score = 0` shows "of 1",
missing `created_at` shows "now" (`S-02`).

---

## 6. Consolidated P0–P3 issue register

Columns: **Loc** = file:line (HEAD line → WT line where they differ).
**Prod** = can it appear in a production build (HEAD / WT). **API** = backend
endpoint status. Tests and dependencies are in sections 9–10 by ID group.

### 6.1 Shared

| ID | Sev | Loc | Actual behaviour | Why unsafe | Prod H/WT | API | Minimal remediation | Status |
|---|---|---|---|---|---|---|---|---|
| S-01 | P0 | `lib/adapters.ts:333-337`, `data/attempts.ts:10`, `i18n/en.json shared.scoreOf` | Fixed quiz id, `outOf: 5`, "{n} of 5" | Misstates every real score and pass rate on 9 pages | Y / N | `GET /api/v1/app/attempts` returns `score`, `max_score`, `course_label` | Use backend values | WT-REM |
| S-02 | P2 | `lib/adapters.ts:333,337,339` | `max_score 0` → "of 1"; `created_at` missing → now; `p-learner` | Invents a maximum and a date | Y / Y | same | Show "Not available" when `max_score` ≤ 0 or date missing | OPEN |
| S-03 | P1 | `lib/enterpriseChrome.ts:7` | Flag only, no PROD hard-off | A build-time `VITE_ENTERPRISE_CHROME=true` would expose ~12 enterprise panels with fabricated data | Latent / N | n/a | PROD hard-off | WT-REM |
| S-04 | P1 | `data/mockState.ts` used as runtime switch (`teacher.ai.generate.tsx:37`, `learn.ai.hint.tsx:68`, `lti.deep-link.tsx`, `onboard.tsx`) | Static prototype constants drive real UI states | Production shows states nobody measured (e.g. generate "loaded") | Y / Y (generate, hint) | n/a | Never read `mockState` outside `seedFallbackEnabled()` | OPEN |
| S-05 | P0 | `routes/_shell.receipts.verify.tsx` (HEAD), committed `frontend-react/dist` | Sample receipts shown as **valid** on backend failure; committed dist contains `SEAL-*` samples | Forged credential verification | Y / N (WT dist rebuilt, uncommitted) | `GET` receipt verify (backend) | Already remediated in WT; commit rebuilt dist | WT-REM |
| S-06 | P3 | production JS chunks | Seed constants (names, `RHS-C08`, `demo-admin-key` string) present as dead data | Not rendered; no secrets; bundle hygiene only | dead / dead | n/a | Optional: move seed modules behind dynamic DEV import | OPEN |
| S-07 | P2 | `components/shell/RoleContext.tsx:289-299` | `signIn()` builds a session from `demoAccounts` client-side | Latent (no callers); would bypass real auth if wired | N / N | n/a | Remove or guard with `import.meta.env.DEV` | OPEN |
| S-08 | P0 | backend `routes_practice_journey.py` (`PracticeJourneyPrereqIn`) | Learner can record own safety prerequisite; `safety_confirmed_by` free text, default `"instructor-1"` | Security-sensitive sign-off not enforced server-side | Y / Y | `POST /api/v1/app/practice-journey/prerequisites` | Staff-only confirmation; server sets confirmer from session | OPEN |
| S-09 | P1 | backend `coach/quiz_minter.py:30,39`, `interactive_books/synthesizer.py:97`, `interactive_books/routes.py:34` | `user_id`/`subject` default `"6"` | Omitted field → staff act on learner 6; learners get 403 | Y / Y | `require_self_or_staff` | Default `""` so session subject is used | OPEN |

### 6.2 Teacher

| ID | Sev | Loc | Actual behaviour | Why unsafe | Prod H/WT | API | Minimal remediation | Status |
|---|---|---|---|---|---|---|---|---|
| T-01 | P0 | `teacher.analytics.tsx:221-473 → 224-483` | Hardcoded student mastery grid, 7-day heatmap, item difficulty/discrimination, "remediation sent" banner | Fabricated learner analytics beside real data | Y / N | none | Gate (done) or bind to future API | WT-REM |
| T-02 | P0 | `teacher.content.tsx:213,243,274,306 → 206,239,278,322` | `catch {}` then success message on save/create/status/delete | Fake success | Y / N | `PUT/POST/DELETE /api/v1/app/lessons*` exist | `confirmed()` + error | WT-REM |
| T-03 | P0 | `teacher.content.tsx:238` | `course_id: "RHS-C08"` (not UUID) → 422 every create, hidden by T-02 | Lesson creation never worked | Y / N | `TeacherLessonCreateIn.course_id: UUID|None` | Omit field | WT-REM |
| T-04 | P0 | `teacher.content.tsx:281-298 → 297-311` | Checkpoint "Attached" with no API; sample BigBuckBunny URL | Fake success | Y / N | none (App API) | Block in prod | WT-REM |
| T-05 | P0 | `teacher.dct.tsx:196-197 → 194-198` | "Published" when publish failed | Fake success | Y / N | `POST /api/v1/app/dct/plans` | Show error | WT-REM |
| T-06 | P0 | `teacher.dct.tsx:205-208 → 205-210` | `catch {}` then "Removed" | Fake success | Y / N | `DELETE /api/v1/app/dct/plans/{id}` | `confirmed()` | WT-REM |
| T-07 | P0 | `teacher.manuals.tsx:106-127 → 118-133` | publish / addVersion local only + success banner | Fake success, no App API | Y / N | Jinja-only `POST /teacher/manuals/{id}/versions` | Block in prod until JSON API | WT-REM |
| T-08 | P0 | `teacher.manuals.tsx:333-350 → 347-362` | WYSIWYG "created … Saved to PostgreSQL", no call | Fake success | Y / N | Jinja-only `POST /teacher/manuals/new` | Block | WT-REM |
| T-09 | P0 | `teacher.manuals.tsx:830-837 → 845-853` | Simulated AI conversion pipeline | Fake AI processing | Y / N | Jinja-only `/teacher/manuals/from-pdf`, `/upload-epub` | Block | WT-REM |
| T-10 | P1 | `teacher.manuals.tsx:194 → 207` | "Active readers 220 · From reading telemetry" | Invented metric | Y / residual: shows 0 | none | Show "Not available" | WT-REM (P2 residual) |
| T-11 | P1 | `teacher.manuals.tsx:139-140,192,427-429 → 152-153,205,444-446` | `|| 4` chapters, `|| 64` pages, "Class 8" | Invented counts | Y / Y | n/a | "—" | OPEN |
| T-12 | P1 | `teacher.manuals.tsx:959-970 → ~989` | Fake JWT preview (`aud: moodle.example`) on failure | Misleading integration output | Y / Y | `POST /api/v1/app/deep-link/preview` | Show error | OPEN |
| T-13 | P2 | `teacher.manuals.tsx:933-945 → ~958` | Hardcoded `quiz-class8` + seed ebooks in picker | Stale options | Y / Y | — | Load from API | OPEN |
| T-14 | P0 | `teacher.sme.tsx:141-173,367-373,455-468,781-817` | SME add/bootstrap via `setTimeout`, fixed fake upload, "SHA-256 Verified", "8 Grounded Chunks" | Fake success + fabricated integrity claims | Y / N (sources tab → "Not available yet") | Jinja-only `/teacher/sme/manual|lesson|ensure-defaults` | Block until JSON API | WT-REM |
| T-15 | P1 | `teacher.sme.tsx:653-668` | IQ review `?? 48`, `?? 2`, `"0.42 (Optimal)"` | Invented metrics | Y / N | `GET /api/v1/app/iq-review` | "—" | WT-REM |
| T-16 | P0 | `teacher.sme.tsx:700-733 → 710-742` | "Pack Certified", "Zero-Network Verification: Passed" when API failed | Fabricated security status | Y / N | air-gap status API | Only when server says ready | WT-REM |
| T-17 | P1 | `teacher.sme.tsx:632` | "VERIFIED_SEAL" without hash | False audit seal | Y / N | audit API | "UNSEALED" | WT-REM |
| T-18 | P1 | `teacher.skills.tsx:677-693,718-734` | `?? 12` passports, `"88%"`, `?? 14`, `"92%"` transfer, `"0.89"` | Invented metrics | Y / N | passport / sim-to-real APIs | "—" | WT-REM |
| T-19 | P0 | `teacher.skills.tsx:942-987 → 939+` | Hardcoded 5-stage cohort mastery 96/88/84/72/65 % | Fabricated cohort analytics | Y / N (tab blocked) | none | Block | WT-REM |
| T-20 | P1 | `teacher.skills.tsx:780-813 → 824` | Coverage `?? 75`, `?? 2`, `?? 4`, "16 Nodes" | Invented metrics | Y / N | coverage API | "—" | WT-REM |
| T-21 | P1 | `teacher.skills.tsx:18,126,296` | "Priority gaps" count and skill state from seed `skillGaps` | Seed analytics as real | Y / Y | none | Gate | OPEN |
| T-22 | P1 | `teacher.skills.tsx:539 → 544` | `?? 20` bank items | Invented count | Y / Y | bank API | Real length / "—" | OPEN |
| T-23 | P2 | `teacher.skills.tsx:895 → 907` | Hardcoded `STD-MATH-08` | Stale reference | Y / Y | — | Bind to row | OPEN |
| T-24 | P1 | `teacher.skills.tsx:334-355` | Role/skill add local only, then "saved" | Not persisted; lost on reload (no other user affected → P1) | Y / Y | none in App API | Disable in prod or label "not saved" | OPEN |
| T-25 | P0 | `student-directory.tsx:580-591 → 708-713` | Fixed "Recent Formative Checks" scores for any real student | Fabricated learner scores | Y / N | none | Gate | WT-REM |
| T-26 | P2 | `student-directory.tsx:541 → 662` | "Class 8 (RHS-C08)" | Wrong class label | Y / Y | roster API | Real class | OPEN |
| T-27 | P1 | `student-directory.tsx:681 → 814` | `?? 3` members | Invented count | Y / Y | groups API | "—" | OPEN |
| T-28 | P2 | `student-directory.tsx:236 → 358` | `activity_id: "quiz-module"` on group assign | Assignment points at a non-specific id | Y / Y | `POST /api/v1/app/groups/assign` | Real activity id | OPEN |
| T-29 | P0 | `teacher.attempts.tsx:779-791` | Essay score `?? 9`, canned rationale as AI output | Fabricated grade | Y / N | `POST /api/v1/app/quiz/essay-grade` | Error when missing | WT-REM |
| T-30 | P0 | `teacher.attempts.tsx:395-399 → 407` | "Send to SIS" queued/confirmed, no call | Fake success; **no SIS endpoint exists** | Y / N (hidden) | none | Keep hidden until API | WT-REM |
| T-31 | P1 | `teacher.attempts.tsx:247,271` | `name@example.edu` per learner | Invented PII | Y / N | — | Remove | WT-REM |
| T-32 | P1 | `teacher.attempts.tsx:121-123 → 115-117` | Inbound grade form prefilled `user-student-01 / Rajesh Kumar / 85`; click writes it | Fabricated grade write | Y / N | `POST /api/v1/app/grades` | Empty defaults | WT-REM |
| T-33 | P0 | `teacher.attempts.tsx:350,412,908-913` → `UnifiedRubricGraderDrawer.tsx:51-80,244,265` | Hardcoded roster, fixed `sub-alice-slice-a`, "Grades published!" in `catch` | Fake grade publication | Y / N (gated) | `POST …/publish-grades` | Gate (done); fix catch before enabling | WT-REM |
| T-34 | P3 | `teacher.attempts.tsx:224,245,259,377,679,902` | `personById` seed-name lookup | Collides only if subject equals a seed id | Y / Y | — | Prefer API learner name | OPEN |
| T-35 | P0 | `teacher.ai.generate.tsx:38,292-330` | Canned `draftQuestions` shown as AI drafts (`mockState` state `"loaded"`) | Fabricated AI output | Y / N (list hidden) | `POST /api/v1/app/quiz/bank/generate` | Empty state unless AI result | WT-REM |
| **T-36** | **P0** | `teacher.ai.generate.tsx:57-75, 352-360` | "Save selected" still rendered (state from `mockState`) and posts **seed `draftQuestions`** to `POST /api/v1/app/quiz/questions` | Writes fabricated questions into the tenant question bank | Y / **Y** | `POST /api/v1/app/quiz/questions` | Render Save only for questions returned by the AI API; never from `@/data` | **OPEN** (not in teacher review) |
| **T-37** | **P0** | `teacher.ai.generate.tsx:129-152, 236-250` | Bank review posts `batch_id: "batch-gen-01"`, `item_ids: item-1..n`; shows "Approved … Promoted to live active quizzes" without checking `updated` / `promoted` | Fake success; could act on wrong batch | Y / **Y** | `POST /api/v1/app/quiz/bank/review` → `{updated, promoted}` | Use ids from `bank/generate` response; require `updated > 0` | **OPEN** |
| T-38 | P1 | `teacher.ai.generate.tsx:114` | `?? 10` items generated | Invented count | Y / N | bank/generate | Real length | WT-REM |
| T-39 | P2 | `teacher.ai.generate.tsx:202-204` | Error text in green banner | Misleading state | Y / N | — | Error variant | WT-REM |
| T-40 | P0 | `teacher.ai.author.tsx:112-117` | Save POST omits `status` → backend default `"published"` | Drafts published to learners | Y / N | `TeacherLessonCreateIn.status` default `published` | Send `status` | WT-REM |
| T-41 | P0 | `teacher.ai.author.tsx:263-268 → 265-269` | "Apply" success, no call | Fake success | Y / N | Jinja-only `/teacher/ai/author/apply` | Hidden in prod | WT-REM |
| T-42 | P2 | `teacher.ai.author.tsx:83,101` | Seed `draftLessonText.title` applied to real AI draft | Stale seed label | Y / Y | — | Leave blank | OPEN |
| T-43 | P0 | `teacher.ai.simplify.tsx:208 → 210` | "Apply" success, no call | Fake success | Y / N | Jinja-only `/teacher/ai/simplify/apply` | Hidden | WT-REM |
| T-44 | P0 | `teacher.ai.grade-assist.tsx:214-217 → 218` | "Save" sets saved, no call | Fake success | Y / N | none | Hidden | WT-REM |
| T-45 | P1 | `teacher.ai.grade-assist.tsx:39-40,61-62` | Seed strengths/improvements shown as AI output | Fabricated AI feedback | Y / N | essay-grade | `[]` | WT-REM |
| T-46 | P1 | `teacher.ai.grade-assist.tsx:50-57,114,118` | Grades the **seed** question and answer, not a real submission | Missing integration presented as functional | Y / Y | essay-grade | Take a real submission / disable | OPEN |
| T-47 | P1 | `teacher.ai.remediation.tsx:206` | Seed `remediationDraft.sources` cited under real AI output | Invented citations | Y / Y | `POST /api/v1/app/ai/remediation` | Sources from response | OPEN |
| T-48 | P2 | `teacher.ai.remediation.tsx:56-63,148`, `teacher.ai.simplify.tsx:59-64,127` | Seed catalogues; body fallback "Lesson instructional material." | Stale inputs | Y / Y | — | Load from API | OPEN |
| T-49 | P2 | `teacher.dct.tsx:489-491 → 493` | "Live in Learner Reels" regardless of `status` | Misleading status | Y / Y | dct plans | Bind to status | OPEN |
| T-50 | P2 | `teacher.dct.tsx:178-191 → 179` | Fabricates a plan object when `res.plan` missing | Displays fields not returned | Y / Y | dct plans | Refetch | OPEN |
| T-51 | P0 | `teacher.activity.tsx:30` → `LiveEventStreamViewer.tsx:25-61,105-115,286` | Seed events, fake "event added" on failure, recorder posting `actor_id "6"`, score 100 to ingest | Fabricated telemetry, can write fake learner events | Y / N | `GET /api/v1/events/stream`, `POST /api/v1/events/ingest` | Gate recorder, `[]`, error | WT-REM |
| **T-52** | **P1** | `LiveEventStreamViewer.tsx:239-256 → 249-272` | KPIs "4 Students · Class 8 Section A", "92.5% Mastery Ratio", "18 / hr" | Invented metrics on a production teacher page | Y / **Y** | stream API returns events only | Compute from events or remove | **OPEN** (missed by previous remediation) |

### 6.3 Student (learner)

| ID | Sev | Loc | Actual behaviour | Why unsafe | Prod H/WT | API | Minimal remediation | Status |
|---|---|---|---|---|---|---|---|---|
| L-01 | P0 | `launch-hub.tsx:177,179` | Seed lessons on failure; seed attempts when learner has 0 | Fabricated learner record | Y / N | home, attempts | `[]` | WT-REM |
| L-02 | P0 | `launch-hub.tsx:292-357 → 303-341` | Teacher home = seed attempts + KPIs | Fabricated class data | Y / N | — | Gate | WT-REM |
| L-03 | P0 | `launch-hub.tsx:383-409 → 395+` | Admin home = seed counts and classes | Fabricated tenant data | Y / N | school-admin overview | Gate | WT-REM |
| L-04 | P1 | `launch-hub.tsx:128-130,184-186` | Seed course, institute, pathway, lesson total | Invented context | Y / N | home | API only | WT-REM |
| L-05 | P2 | `launch-hub.tsx:127` | `currentUsers[role].name` fallback | Latent invented identity | latent / N | session | Session only | WT-REM |
| L-06 | P1 | `learn.activity.tsx:56-80` | Events filtered to actor `"6"`, relabelled "Alice Nguyen" | Wrong identity (lowered: stream is staff-only) | Y / N | `events/stream` (StaffSession) | Session filter | WT-REM |
| L-07 | P2 | `learn.activity.tsx` | Learner activity depends on a staff-only endpoint → empty for learners | Integration gap / misleading empty state | Y / Y | needs learner-scoped endpoint | Learner endpoint or label | OPEN (new) |
| L-08 | P0 | `learn.coach.tsx:110-139` | Hardcoded "My Skill Levels" kept on failure | Fabricated mastery | Y / N | skill tree API | `[]` | WT-REM |
| L-09 | P0 | `learn.coach.tsx:155-156,830-841` | "Proficient · 84th Percentile — Verified" before any diagnostic | Fabricated assessment | Y / N | benchmark API | `null` until API | WT-REM |
| L-10 | P0 | `learn.coach.tsx:245-256` | Posts `user_id "6", measured_score 85`; on error fakes calibration | Writes and shows fabricated score | Y / N | `/api/v1/skills/benchmark/start` | Removed | WT-REM |
| L-11 | P1 | `learn.coach.tsx:197-217` | Seed diagnostic questions on failure | Fake assessment content | Y / N | diagnostic API | Error | WT-REM |
| L-12 | P1 | `learn.coach.tsx:327-328,938,944` | Invented citation "Class 8 RHS-C08 Manual"; `userId="6"` (→ 403 → fallbacks) | Invented sources, wrong identity | Y / N | coach APIs | `[]`, session | WT-REM |
| L-13 | P1 | `learn.micro.tsx:470-483` | Dept KPIs `?? 48`, `?? 32`, `?? 12` | Invented metrics | Y / Y | pravachana stats | "—" | OPEN |
| **L-14** | **P0** | `learn.micro.tsx:166-169,524-532,596-614` | Posts `position_sec: 15` progress on play; fake "01:15 / 12:00"; seed playlist when empty | Persists fabricated learner progress | Y / **Y** | `POST /api/v1/app/pravachanas/{id}/progress` | Post real player position only; empty state | **OPEN** |
| L-15 | P0 | `quiz.result.$attemptId.tsx:78-89` + `data/attemptAnswers.ts` | Seed answers for `at-m1..3` render as a real attempt | Fabricated attempt | Y / N | attempts | `answersFor` | WT-REM |
| L-16 | P0 | `quiz.result.$attemptId.tsx:135,153-154` | Gradebook "sent" by default and when pending/failed | False grade-sync status | Y / N | AGS status | "pending" state | WT-REM |
| L-17 | P1 | `quiz.result.$attemptId.tsx:200-204` | Learner can switch gradebook pills | Manipulable status | Y / N | — | Gate | WT-REM |
| L-18 | P1 | `quiz.result.$attemptId.tsx:302-307` | Unsealed client-built "receipt" on failure | Unverifiable evidence | Y / N | sealed receipt API | Error | WT-REM |
| L-19 | P1 | `quiz.index.tsx:11,134,203-215` | "Recommended next" from seed `lessons` / seed `markedDone` | Misleading progress | Y / Y | lessons API | API lessons or hide | OPEN |
| L-20 | P2 | `learn.ai.hint.tsx:68` | Link to `mockState.quiz.submittedAttemptId` (`at-m3`) | Points at a seed attempt (WT shows unavailable) | Y / Y | — | Link to real attempt | OPEN |
| L-21 | P0 | `practice-journey.tsx:75,78,189` | Shared subject `student-demo`; confirmer `instructor-demo` | All learners' evidence under one identity; fake sign-off | Y / N | practice-journey APIs (see S-08) | Session subject | WT-REM |
| L-22 | P1 | `practice-journey.tsx:322-339,677-679` | "Request sent", level unlocked — local only | Fake success | Y / N | none | "Not saved" | WT-REM |
| L-23 | P2 | `practice-journey.tsx:234,310-320` | Plan step done, streak +1 — local only | Not persisted | Y / Y | none | Label or persist | OPEN |
| L-24 | P1 | `lessons.$lessonId.tsx:186-189,440` | Undo completion local only | Server keeps completion | Y / N | Jinja-only `/lessons/{id}/uncomplete` | No undo in prod | WT-REM |
| L-25 | P1 | `InteractiveLesson.tsx:15-23` + `lessons.$lessonId.tsx` `toggle()` | `toggle()` swallows the error, so the interactive lesson shows "done" after a failed complete | Misleading progress | Y / Y | `POST /api/v1/app/lessons/{id}/complete` | `toggle` returns ok/throws | OPEN |
| L-26 | P1 | `lessons.index.tsx:324`, `read.manuals.$manualId.tsx:95`, `EbookReader.tsx:540`, `StandaloneReader.tsx:323` | Hardcoded `"6"` | Wrong identity | Y / N | — | Session / empty | WT-REM |
| L-27 | P0 | `AskViduraPanel.tsx:113-120,141-144` | Canned answers on failure; invented citations | Fabricated tutor output | Y / N | `POST /api/v1/app/coach` | Error, API citations only | WT-REM |
| L-28 | P0 | `QuizSession.tsx:119-123,209,500-502` | Seed quiz served as real; badge from `mockState`; Save without persistence | Fake assessment | Y / N | `GET /api/v1/app/quiz` | Empty state; real flag; hide Save | WT-REM |
| L-29 | P1 | `EbookReader.tsx:150-157`, `StandaloneReader.tsx:103-110` | Fake "Simplified:/Translation" result on error | Fabricated AI output | Y / N | `POST /api/v1/app/voice/edit-selection` | Error | WT-REM |
| L-30 | P1 | `EbookReader.tsx:324-336` | Highlights/notes "Saved" after `setTimeout`, no call | Not persisted although APIs exist | Y / Y | `POST /api/v1/app/manuals/{id}/bookmarks`, `/api/v1/manuals/{id}/annotations` | Use API or label "this session only" | OPEN |

### 6.4 Admin / Ops

| ID | Sev | Loc | Actual behaviour | Why unsafe | Prod H/WT | API | Minimal remediation | Status |
|---|---|---|---|---|---|---|---|---|
| A-01 | P0 | `onboard.tsx:65-71,159-175`, `data/institute.ts:16` | Client-side `demo-admin-key` check, fake "created", localhost tool URLs | Fake tenant creation; wrong registration URLs | Y / N (blocked) | `/onboard/connect|tenant|platform` (form → 303) | Blocked (done) | WT-REM |
| A-02 | P1 | `app/main.py:887-914` + `onboard.tsx` | SPA owns `/onboard`, shadowing the Jinja onboarding UI; backend redirects land on SPA | No working production onboarding UI | Y / Y | see 4.1 | Either route `/onboard` to Jinja (remove from SPA roots) or add JSON onboarding endpoints and bind | OPEN |
| A-03 | P0 | `lti.deep-link.tsx:39-44,108` | `setTimeout` → "Added", no call | Fake LMS content link | Y / N | deep-link routes (`app/deep_link_routes.py`) | Blocked | WT-REM |
| A-04 | P2 | `lti.register.tsx:23` | Status from `mockState` (always "waiting") | Can never show real status | Y / N | `/lti/register` (server flow) | Blocked | WT-REM |
| A-05 | P0 | `institutions.tsx:57-94` | 3 hardcoded campuses with counts | Fabricated tenant data | Y / N | `GET /api/v1/app/school-admin/overview` | From API | WT-REM |
| A-06 | P0 | `lti-integration.tsx:11-49,69,100-112` | Hardcoded platforms, client IDs, latency, "Connected"; fake Test/Sync | Fabricated integration status | Y / N (blocked) | `/api/v1/ops/overview.platforms` | Blocked; bind later | WT-REM |
| A-07 | P0 | `ops.dashboard.tsx:175-176` | LRS retry failure → success banner | Fake success | Y / N | `POST /api/v1/ops/retry-lrs` | Error (done) | WT-REM |
| A-08 | P1 | `ops.dashboard.tsx:172` | Posts no body; contract requires `OpsRetryPayload.tenant_id` | Retry always fails | Y / Y | same | Send tenant id (select per tenant) | OPEN |
| A-09 | P1 | `ops.dashboard.tsx:341-343 → 342-347` | "Database State: Healthy" hardcoded | False health signal | Y / residual (inferred from overview success → P3) | no DB-health field exists | Rename to "Overview reachable" or add backend probe | WT-REM |
| A-10 | P2 | `ops.dashboard.tsx:436,552` | All platforms "Connected"; segment default "vocational" | Misleading status | Y / N | overview | "Registered", "—" | WT-REM |
| A-11 | P2 | `index.tsx:95-110` | Signed-out page shows sample institution/course/activity | Looks like a real launch | Y / N | — | Gate | WT-REM |
| A-12 | P2 | `review.tsx:27-116` | Demo personas + "Production Deployment Ready" badge, served in prod | Misleading readiness claim | Y / Y | `/api/v1/auth/demo-launch` 404 unless `DEMO_LAUNCH_ENABLED` | Gate route or remove badge | OPEN |
| A-13 | P2 | `school-admin.students.tsx:44` | Title "Riverside High School" for every tenant | Wrong tenant name | Y / Y | — | Generic / tenant name | OPEN |
| A-14 | P2 | `school-admin.classes.tsx:229,436,443` | Real class coded `RHS-C08` gets "LTI 1.3 Bound · Course 10" badge/highlight | Fabricated binding status | Y / Y | `binding_id` in API | Derive from `binding_id` | OPEN |
| A-15 | P1 | `school-admin.analytics.tsx:92-93` | Per-class avg falls back to tenant avg; pass rate invented from avg | Invented metrics | Y / Y | analytics API | "—" when missing | OPEN |
| A-16 | P1 | `school-admin.activity.tsx:115,120-121,317-319` | Every event "grade", "Verified" unless `verified===false`, missing time → now | Misleading audit trail | Y / Y | activity API | Map real fields | OPEN |
| A-17 | P0 | `AppShell.tsx:148-151` → `FocusStreakPill.tsx` | Every learner sees "Focus Streak 04:12 · Keystroke cadence: Consistent & engaged" — nothing measured | Fabricated monitoring claim | Y / N | none | Gated | WT-REM |
| A-18 | P0 | `ChapterDoubtTutorDrawer.tsx:39-74` (3 mounts) | Canned answer, "Grounded context loaded" on failure, `user_id "6"` | Fabricated tutor output | Y / N (gated) | coach topic APIs | Fix catch before enabling | WT-REM |
| A-19 | P0 | `AdaptivePathwayBanner.tsx:57-114,303`, `OfflineSyncPill.tsx:37-41` | "Enrichment · 88% Mastery", `?? 75`%, "All Progress Saved" on failure | Fabricated mastery and sync | Y / N (gated) | adaptive APIs | Fix catch before enabling | WT-REM |
| A-20 | P1 | `VideoCheckpointCard.tsx:31-83,130` | Hardcoded cues on any lesson; telemetry as `"6"` | Wrong content and identity | Y / N (gated) | video APIs | `[]`, session | WT-REM |
| A-21 | P1 | `ExamIntegrityMonitor.tsx:47` | Incidents posted as `user_id "6"` | Integrity data attributed to wrong learner | Y / N (gated) | proctoring API | Drop field | WT-REM |
| A-22 | P2 | `[__prototype].components.tsx:30` | Prototype gallery with seed data publicly routable | Demo UI in prod | Y / N | — | Blocked | WT-REM |

### 6.5 Counts (verified findings)

| Role | P0 | P1 | P2 | P3 | Total | OPEN in WT |
|---|---|---|---|---|---|---|
| Shared | 3 | 3 | 2 | 1 | 9 | 6 |
| Teacher | 24 | 18 | 9 | 1 | 52 | 20 |
| Student | 12 | 14 | 4 | 0 | 30 | 8 |
| Admin/Ops | 8 | 7 | 7 | 0 | 22 | 7 |
| **Total** | **47** | **42** | **22** | **2** | **113** | **41** |

OPEN P0 in WT: **S-08** (backend safety sign-off), **T-36**, **T-37**, **L-14**.
In HEAD (what PR #8 would merge), all 47 P0 are present.

Disproved / corrected: no high-severity finding was disproved as a non-issue.
Corrections: A-09 proposed fix (field does not exist); L-06 severity (stream is
staff-only); T-40 and T-03 under-rated; L-14 under-rated. Duplicates merged:
launch hub (learner #1-5 = admin #5), `LiveEventStreamViewer` (admin #22 → T-51/T-52),
rubric grader (admin #24 → T-33), coach widgets (admin #26 → L-12), enterprise flag
(admin #30-31, learner #31 → S-03).

---

## 7. Backend endpoint availability and integration gaps

| Frontend action | App API (JSON) | Other backend | Frontend calls it? | Response checked? |
|---|---|---|---|---|
| Lesson create/update/status/delete | `POST/PUT/DELETE /api/v1/app/lessons*` | — | Yes | HEAD no (`catch {}`); WT yes |
| Lesson un-complete (Undo) | **none** | Jinja `POST /lessons/{id}/uncomplete` | No | — |
| Reel publish/delete | `POST/DELETE /api/v1/app/dct/plans` | — | Yes | HEAD no; WT yes |
| Manual publish / new version / create / PDF / EPUB | **none** | Jinja `/teacher/manuals/new`, `/{id}/versions`, `/from-pdf`, `/upload-epub` | No | — |
| SME add manual / lesson / bootstrap | **none** | Jinja `/teacher/sme/manual`, `/lesson`, `/ensure-defaults`; `POST /api/v1/sme/index/{manual_id}` | No | — |
| AI author generate / Apply | `POST /api/v1/app/ai/author` / **none** | Jinja `/teacher/ai/author/apply` | Generate yes / Apply no | — |
| AI author Save as lesson | `POST /api/v1/app/lessons` (`status` default `published`) | — | Yes | HEAD sends no status |
| Simplify generate / Apply | `POST /api/v1/app/ai/simplify` / **none** | Jinja `/teacher/ai/simplify/apply` | Generate yes / Apply no | — |
| Remediation generate / save | `POST /api/v1/app/ai/remediation` / **none** | Jinja `/teacher/ai/remediation/save` | Generate yes | — |
| Grade-assist | `POST /api/v1/app/quiz/essay-grade` (stateless) | Jinja `/teacher/ai/grade-assist` | Yes, with seed input | No save endpoint |
| Send to SIS | **none anywhere** | — | No | — |
| Question bank save / generate / review | `POST /quiz/questions`, `/quiz/bank/generate`, `/quiz/bank/review` | — | Yes | Review response not checked; save posts seed data |
| Rubric grader publish | `POST …/publish-grades` (grader module) | — | Yes | `catch` shows success |
| Onboarding | **none (JSON)** | Form `POST /onboard/connect|tenant|platform` (303) | No | — |
| Ops LRS retry | `POST /api/v1/ops/retry-lrs` (`tenant_id` required) | form `/ops/retry-lrs` | Yes, without body | Fails 422 |
| Ops DB health | no field | — | — | — |
| eBook highlights/notes | `POST /api/v1/app/manuals/{id}/bookmarks`; `/api/v1/manuals/{id}/annotations` | — | No | — |
| Learner activity stream | none learner-scoped (`/api/v1/events/stream` is staff-only) | — | Yes | 403 for learners |

---

## 8. Shared root causes

1. **No single production/demo gate.** Four mechanisms were treated as gates:
   `seedFallbackEnabled()` (correct), `enterpriseChromeEnabled()` (no PROD hard-off in
   HEAD), static `mockState` values, and user UI toggles (`showExtras`). Fix centrally:
   one rule — demo content only behind `seedFallbackEnabled()` / `import.meta.env.DEV`;
   `mockState` read only inside that gate; enterprise switch hard-off in PROD.
2. **Swallowed-error success pattern.** `try { await api.x() } catch {}` followed by an
   unconditional success message, and `.catch(() => null)` followed by seed data.
   Central fix: a tiny helper (WT has `confirmed()`) plus a lint/grep check for
   `catch {}` and `catch { set…Msg(` in `src/routes` and `src/components`.
3. **Success not tied to the response body.** Bank review, ingest, rubric publish
   report success on HTTP 2xx without checking `updated`/`promoted`/ids. Rule: success
   copy must be derived from returned fields.
4. **Shared adapter defaults that invent values.** `adaptAttempt` (quiz id, max score,
   date). Fix once in the adapter; never default a numeric or date field.
5. **Hardcoded identity `"6"`** in frontend props and backend request-model defaults.
   Fix: frontend sends nothing or the session subject; backend defaults to `""` so
   `require_self_or_staff` binds the session.
6. **`?? <number>` / `|| <number>` display defaults.** Fix with one display helper that
   renders "Not available" / "—" for `null | undefined`, and a grep check for
   `?? [0-9]` / `|| [0-9]` in JSX.
7. **SPA screens for features whose backend is Jinja-only.** Manuals, SME, AI apply,
   onboarding, un-complete. Until JSON endpoints exist, these must be unavailable in
   production (WT uses `DemoOnlyNotice` / hidden actions).
8. **Missing reusable unavailable state.** WT adds `DemoOnlyNotice` / `demoOnly()`;
   reuse it rather than per-page copies.

No architectural rewrite is needed; all fixes are local to the files listed in
section 9.

---

## 9. Recommended remediation order

0. **Decide on the WT remediation** (72 findings): review the uncommitted diff as its
   own change. Nothing in this audit counts as fixed until that is reviewed,
   committed and released.
1. **Open P0 (frontend):** `T-36` (generate Save posts seed questions), `T-37` (bank
   review fake ids / unchecked response), `L-14` (fabricated listening progress).
2. **Open P0 (backend):** `S-08` safety sign-off must be staff-only with a
   server-set confirmer.
3. **Shared:** `S-09` backend `"6"` defaults → `""`; `S-02` adapter `max_score ≤ 0`
   / missing date → "Not available"; `S-04` remove remaining `mockState` reads
   (generate, hint).
4. **Open P1:** `T-52` stream KPIs; `A-08` ops retry `tenant_id`; numeric defaults
   `T-11`, `T-21`, `T-22`, `T-27`, `L-13`, `A-15`; `A-16` activity mapping; `L-25`
   completion error propagation; `L-19` recommended lesson; `L-30` use annotation
   API or label; `T-46`/`T-47` grade-assist input and remediation sources; `T-12` JWT
   preview; `T-24` skills add; `A-02` onboarding routing decision.
5. **P2/P3** as capacity allows.

Files likely to require changes for steps 1–4:

- `frontend-react/src/routes/_shell.teacher.ai.generate.tsx` (T-36, T-37, S-04)
- `frontend-react/src/routes/_shell.learn.micro.tsx` (L-13, L-14)
- `app/api/app_client/routes_practice_journey.py` (S-08) + its tests
- `app/modules/coach/quiz_minter.py`, `app/modules/interactive_books/synthesizer.py`, `app/modules/interactive_books/routes.py` (S-09)
- `frontend-react/src/lib/adapters.ts` (S-02)
- `frontend-react/src/routes/_shell.learn.ai.hint.tsx` (L-20, S-04)
- `frontend-react/src/components/enterprise/LiveEventStreamViewer.tsx` (T-52)
- `frontend-react/src/routes/ops.dashboard.tsx` (A-08, A-09 label)
- `frontend-react/src/routes/_shell.teacher.manuals.tsx` (T-11, T-12)
- `frontend-react/src/routes/_shell.teacher.skills.tsx` (T-21, T-22, T-24)
- `frontend-react/src/routes/_shell.student-directory.tsx` (T-27)
- `frontend-react/src/routes/_shell.school-admin.analytics.tsx` (A-15)
- `frontend-react/src/routes/_shell.school-admin.activity.tsx` (A-16)
- `frontend-react/src/routes/_shell.lessons.$lessonId.tsx`, `src/components/learner/InteractiveLesson.tsx` (L-25)
- `frontend-react/src/routes/_shell.quiz.index.tsx` (L-19)
- `frontend-react/src/components/learner/EbookReader.tsx` (L-30)
- `frontend-react/src/routes/_shell.teacher.ai.grade-assist.tsx`, `_shell.teacher.ai.remediation.tsx` (T-46, T-47)
- `app/main.py` `_SPA_CLIENT_ROOTS` **or** new onboarding JSON endpoints (A-02 — product decision)

---

## 10. Required regression tests

Frontend (vitest, production env stubbed: `PROD=true`, `MODE=production`,
`VITE_SEED_FALLBACKS=true`, `VITE_ENTERPRISE_CHROME=true` to prove flags cannot
re-enable demo content):

| Area | Test |
|---|---|
| Gates | `seedFallbackEnabled()` and `enterpriseChromeEnabled()` false in PROD with flags on; `demoOnly` pages render the notice (onboard, deep-link, lti register, lti-integration, prototype) |
| Adapter | `adaptAttempt` preserves `score`/`max_score`/`course_label`; 7/10 renders "7 of 10"; pass rate uses real max; `max_score 0` renders "Not available" |
| Fake success | For each mutation (content save/create/status/delete, DCT publish/delete, bank review, inbound grade, LRS retry): rejected `api` mock → error text, no success text, no local state change |
| Response checking | Bank review with `{updated: 0}` → no "Approved" message |
| Seed writes | Generate page in PROD: no Save button without an AI response; `api.post('/api/v1/app/quiz/questions')` never called with `@/data` content |
| Learner | Quiz session empty state on failure; Ask Vidura shows unavailable (no canned text, no invented citations); quiz result shows no seed answers and gradebook "pending"; coach renders no seed skill tree/badge; micro page posts no progress without real playback |
| Identity | No request body or URL contains `"6"`, `student-demo`, `instructor-demo` (spy on `api`) |
| Numeric defaults | Missing fields render "—"/"Not available" on skills, SME, manuals, student directory, school-admin analytics, micro |
| Bundle | `check:prod-bundle` on the production `dist` (sample seals); extend to assert no `demo-admin-key` comparison is reachable (optional) |

Backend (pytest):

| Area | Test |
|---|---|
| S-08 | Learner POST to practice-journey prerequisites with safety confirmation → 403 or ignored; staff confirmation records the staff session subject, not the payload string |
| S-09 | Staff calling mint-quiz / synthesize-notes / beat check without `user_id`/`subject` acts on the staff subject, not `"6"` |
| A-08 | `/api/v1/ops/retry-lrs` contract test with and without `tenant_id` |
| Tenant isolation | Existing RLS tests must still pass; no client-supplied tenant id is trusted |

End-to-end (not yet done): one browser pass per role against a live backend with
seed flags off.

---

## 11. Remaining uncertainties and blockers

- **WT vs HEAD:** 72 findings are only remediated in uncommitted, unreviewed code.
  The previous session's tests (tsc 0; vitest 21 files / 194 tests with
  `--maxWorkers=4`; production build; `check:prod-bundle` OK) apply to WT only.
- **Deployment source:** not verified whether Railway serves the committed
  `frontend-react/dist` or rebuilds in the Dockerfile; the committed dist (`328d35e`)
  contains sample receipts.
- **Environment flags not inspected** (by design, no Railway/Vercel access):
  `DEMO_LAUNCH_ENABLED`, `LEGACY_HTML_SHELL`, `VITE_*` on the hosts.
- **`promote_approved` with a non-UUID `batch_id`** (`T-37`): behaviour (error vs
  no-op) not executed; either way the UI does not check the result.
- **Medium items not individually re-verified** beyond grep: school-admin backend
  field names for A-15/A-16; `_shell.xr-store.tsx`, `_shell.blocks.tsx`,
  `_shell.home.tsx` were covered only by reviewers' grep for ungated `@/data` use.
- **No end-to-end browser verification** of any role in this phase.

---

## 12. Release recommendation

**NO-GO.**

- HEAD (PR #8 as committed) contains all 47 P0 findings, including forged-receipt
  verification, fake success on content/grade/publish actions, fabricated learner
  and class analytics, a shared adapter that misstates every score, and a fake
  onboarding page that shows localhost registration URLs.
- The working tree reduces this to 4 open P0 (`S-08`, `T-36`, `T-37`, `L-14`), but
  that remediation is uncommitted and unreviewed, and two of the open P0 items write
  fabricated data into production stores (question bank, listening progress).
- A backend authorization gap (`S-08`) allows learners to self-attest a safety
  prerequisite.
- Production onboarding has no working UI path (`A-02`).

Minimum for reconsideration: review and commit the WT remediation; fix the four open
P0 items with tests; resolve `A-02`; rebuild and verify `dist`; one end-to-end pass
per role with seed flags off.
