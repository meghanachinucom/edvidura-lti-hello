# Production Frontend Data Security Audit

Branch: `feature/frontend-integration-live-mode` (PR #8, not merged).
Status: local, uncommitted, not deployed.

## 1. Receipt verification (HIGH — remediated)

### Finding

`/receipts/verify` (`frontend-react/src/routes/_shell.receipts.verify.tsx`) had
three paths that could show a fictitious receipt as **valid** in production:

1. If the backend call failed, the page fell back to `findReceipt()` over the
   bundled samples in `src/data/receipts.ts` (Meena / Siti / ... `SEAL-*` codes).
2. Missing backend fields defaulted to an invented learner (`"Alice Nguyen"`)
   and title (`"Class 8"`).
3. `mockState.receiptVerify` could force a valid result regardless of the backend.

### Fix

New module `src/lib/receiptVerify.ts` owns the decision:

| Backend result | UI |
|---|---|
| HTTP 200, `ok: true`, `valid: true`, matching `credential_id` | **Valid** — identity from backend only |
| `valid: false` (not found / signature mismatch) | **Invalid** |
| HTTP 4xx/5xx, network error, timeout (15 s), non-JSON, malformed body, missing `valid`, `credential_id` mismatch | **Verification unavailable** |
| Malformed code (fails `^[A-Za-z0-9._-]{1,128}$`) | **Invalid**, no request sent |

- Missing identity fields render "Not provided by the issuer". No invented names.
- `mockState.receiptVerify` removed (no other consumers).
- Score / Moodle status rows only render when present (demo samples only; the
  backend contract has no score).

### Demo samples

Demo receipts are retained only for local review builds, behind **both**:

- `import.meta.env.DEV` — a compile-time constant; `false` in every `vite build`.
  The `import("@/data/receipts")` is dead-code-eliminated from production bundles.
- `seedFallbackEnabled()` — already returns `false` when `PROD` or
  `MODE === "production"`, even if `VITE_SEED_FALLBACKS=true`.

The public `VITE_SEED_FALLBACKS` flag therefore cannot enable sample receipts in
a production build. Demo results are labelled "Demo sample receipt (review builds only)."

### Tests

`src/test/receiptVerify.test.tsx` (27 tests):

- valid (backend identity, URL), invalid (not found, signature mismatch)
- unavailable (500 / 401 / 503, network failure, timeout)
- malformed responses (null, string, array, `ok:false` + `valid:true`, missing `valid`, `credential_id` mismatch)
- missing identity (empty fields, never Alice / Meena / Class 8)
- malformed codes (no fetch)
- production mode with `VITE_SEED_FALLBACKS=true`: every bundled sample is never valid
- dev demo on/off
- page render: unavailable, missing identity, invalid

`scripts/check-prod-bundle.mjs` (`pnpm check:prod-bundle [distDir]`): scans a
built bundle for the sample seals and exits 1 on any hit.

- Fresh `vite build` with `VITE_SEED_FALLBACKS=true` → **OK, no demo receipts**.
- `frontend-react/dist/` has been rebuilt in place with production settings
  (see section 7). The previously committed build (`328d35e`) failed the check;
  the rebuilt working-tree `dist/` passes it.

## 2. Teacher attempts — skill gaps (MEDIUM — remediated)

`QuietClassRadar` and `WhoLacksWhat` always rendered static
`questionFailRates` / `skillGaps` from `src/data/teacherInsights.ts`, and the
"next step" sentence used a static `earthingMissCount` and fixed lesson `3`. They
rendered ungated whenever real API attempts existed, mixing fake insight with
genuine data.

No App API serves this: `app.modules.specials.quiet_class_radar` is used only by
legacy Jinja routes and the capsule export.

Fix: the radar, skill-gap panel and next-step sentence render only when
`seedFallbackEnabled()` (dev / review). In production, the page shows only API
data: attempts list, KPIs and pass rate from `/api/v1/app/attempts`.

Follow-up (feature, not in scope): expose `quiet_class_radar` via an
`/api/v1/app/...` endpoint and bind the panels to it.

## 3. School-admin teachers — emails / phones (LOW — production-safe, unchanged)

`_shell.school-admin.teachers.tsx` shows the seed `faculty` list (fake emails
and phones) only when `seedFallbackEnabled()`. In production it shows
`/api/v1/app/teachers` data, or an error with an empty list. Fake strings
remain in the bundle as dead data but are never rendered in production. Remote
rows with no name display `"Teacher"` (a label, not an identity).

## 4. Learner focus analytics (MEDIUM — remediated)

`LearnerFocusAnalytics` always rendered static `learnerFocus`,
`performanceCounts` and hardcoded percentages on `/learn/analytics`. There is no
focus-time API. The rest of the page uses `/api/v1/app/attempts` and
`/api/v1/app/progress` with seed data already gated.

Fix: the panel renders only when `seedFallbackEnabled()`.

Tests: `src/test/staticInsightsGating.test.tsx` (4 tests). These check that the
production build hides the static panels while real API data still renders, and
that demo/review builds still show them. Mutation check: removing either gate
makes the production test fail.

## 5. Full route audit — production fallbacks (second pass)

Scope: every route in `frontend-react/src/routes/` and the shared learner/teacher/
enterprise components they render. Search terms: `mockState`, `src/data/*` seed
imports, `catch {}` blocks that set success, `?? <literal>` / `|| <literal>`
defaults, hardcoded identities (`"6"`, `student-demo`, `instructor-demo`,
`Alice Nguyen`), and local-only "saved/sent" states.

Approved scope: central switches + all HIGH items; MEDIUM items recorded below
as remaining risk. Identities: use the signed-in session where the endpoint
accepts it, otherwise send an empty value so the server binds the session
subject (each endpoint checked).

### 5.1 Central switches

| Change | Effect |
|---|---|
| `enterpriseChromeEnabled()` now returns `false` when `PROD` / `MODE=production` | `VITE_ENTERPRISE_CHROME=true` can no longer turn on enterprise demo panels in a production build (same hard-off as `seedFallbackEnabled()`) |
| New `demoOnly(Screen)` + `DemoOnlyNotice` | Simulated pages show "Not available yet" in production |
| New `confirmed(call)` | Returns `false` on API error in production so pages show "Not saved: the live service did not confirm this change." instead of a fake success |

Pages blocked in production with `demoOnly`: `/onboard` (client-side
`demo-admin-key` check), `/lti/deep-link`, `/lti/register`, `/lti-integration`,
`/__prototype/components`.

### 5.2 Real bugs found while auditing

| Bug | Impact | Fix |
|---|---|---|
| Coach / tutor calls sent hardcoded `subject: "6"` | Real learners got 403 (`require_self_or_staff`), which triggered canned fallback answers | Field dropped / sent empty; server binds session subject |
| Content studio sent `course_id: "RHS-C08"` (backend expects `UUID \| None`) | Lesson create always failed 422 behind a fake "Created" message | Invalid field removed; failures surface |
| Ops dashboard hardcoded DB "Healthy"; platform badge "Connected" | False health signal | "Healthy" only when data loads, otherwise "Unknown"; badge "Registered" |
| Teacher activity "Record Live Event" posted synthetic learner telemetry (`actor_id "6"`, score 100) to `/api/v1/events/ingest` | Could inject fake learning events into production telemetry | Recorder demo-only; failures no longer added locally |
| `Attempt.outOf` fixed at 5; adapter used `quizId: "qz-checkpoint"` | Wrong "x of 5" scores and quiz names for real attempts | `outOf` from `max_score`; label from `course_label` |

### 5.3 HIGH items fixed (by area)

Shell / shared
- Institutions: production builds one campus from `/api/v1/app/school-admin/overview`; seed campuses demo-only.
- Launch hub: name/course/institute from API or session only; seed lessons/attempts/pathway demo-only.
- AppShell `FocusStreakPill` requires enterprise chrome (off in production).
- `index.tsx` sample Institution/Course/Activity lines demo-only.
- Ops dashboard LRS retry shows an error on failure (previously silent).

Teacher
- Attempts: quiz filter from real attempts; seed emails, Grade & Review, Send to SIS, rubric grader demo-only.
- Analytics: deficiency matrix, heatmap, item stats demo-only; averages use real `outOf`.
- Content: save/create/publish/delete use `confirmed()`; checkpoint save blocked (no API).
- DCT: publish/delete failures shown.
- Manuals: publish/version/create/upload blocked (no write API); errors shown.
- SME: sources tab and skills prerequisites tab show `DemoOnlyNotice` (no API); unsealed audit rows labelled "UNSEALED"; air-gap "not confirmed" unless server says ready.
- Skills: passport/workforce/coverage defaults "—".
- Student directory: seed formative checks demo-only.
- AI generate / author / simplify / grade-assist: canned drafts and Apply/Save actions without persistence are demo-only; bank failures shown.

Learner
- Activity: events filtered to the signed-in learner; name from session.
- Coach: seed skill tree demo-only; fabricated benchmark post (`measured_score: 85`) removed; diagnostic failures shown.
- Analytics: passport no longer requests `?subject=6`; best attempt by percent.
- Quiz result: seed answers only for seed attempts in demo builds (`answersFor`); gradebook starts "pending" (waiting for Moodle) instead of "sent"; receipt download failure shown instead of an unsealed text file.
- Quiz session: no sample quiz fallback (empty state); mode badge from the actual practice/graded flag; unpersisted Save demo-only.
- Ask Vidura: no canned answers or invented citations ("Algebra I Chapter 1") on failure; shows "unavailable"; only API citations rendered.
- eBook / standalone reader: simplify/translate failure shows an error instead of a fake "Simplified:" / "Translation" result.
- Lesson page: "Undo" completion removed in production (no un-complete API; it only changed local state).
- Practice journey: subject from session (was `student-demo`); `safety_confirmed_by` is the signed-in user (was `instructor-demo`); local-only "request sent" and level unlock report "Not saved".
- Gap plan, interactive beat check, quiz minter, revision notes: `"6"` replaced by empty subject (server binds session).

Enterprise widgets rendered without a gate — now behind `enterpriseChromeEnabled()` (off in production):
`ChapterDoubtTutorDrawer` (3 places; canned answers), `VideoCheckpointCard`,
in-quiz `ExamIntegrityMonitor`, `OfflineSyncPill`, `AdaptivePathwayBanner`.
`LiveEventStreamViewer` stays (real `/api/v1/events/stream`) but seed events and
the hardcoded student filter (Alice/Marcus/…) were removed in production.

## 6. Remaining risks

### Backend (not changed — frontend-only pass)

| Risk | Severity |
|---|---|
| `POST /practice-journey/prerequisites`: a learner can record their own safety sign-off; `safety_confirmed_by` is free text (default `"instructor-1"`). Should be staff-only and server-set. | HIGH |
| Request models default `user_id` / `subject` to `"6"` (`coach/quiz_minter.py`, `interactive_books/synthesizer.py`, `interactive_books/routes.py`). A staff caller that omits the field acts on learner 6. Frontend now always sends the field. | MEDIUM |
| `POST /ops/.../retry-lrs` requires `tenant_id`; the ops dashboard does not send it, so retry fails (now shown as an error). | MEDIUM |

### Frontend MEDIUM (recorded, not fixed)

- School-admin activity/analytics derive some fields client-side.
- Classes `RHS-C08` badge; students tab title.
- `learn.micro` `?? 48`, playlist and simulated audio time.
- Coach topic copy; remediation/simplify seed catalogues.
- DCT builds a plan when `res.plan` is missing.
- Manuals `|| 4` / `|| 64` / "Class 8" defaults.
- Fake JWT preview; bank review `batch-gen-01`; `personById` name lookups.
- Local-only state labelled as saved: eBook highlights/notes, lesson notes (localStorage), practice-journey plan steps and streak.
- Widgets inside `EnterpriseChrome` blocks still contain hardcoded ids (`"6"`, `sess-alice-slice-a`, "Alice Nguyen"); they never render in production.

### Bundle contents

Seed constants (e.g. "Alice Nguyen", `RHS-C08`, the `demo-admin-key` string in
`mockState`) are still present in the JS as dead data: they are gated at runtime,
not stripped. None is a secret. Sample receipts are stripped (verified).

### Process

- Not browser-tested end-to-end against a live backend in this pass.
- On this 8 GB machine the default vitest worker count can run out of memory;
  use `--maxWorkers=4`.
- Prettier was run on touched files, adding some formatting-only diff lines.

## 7. Verification

| Check | Result |
|---|---|
| `tsc --noEmit -p tsconfig.json` | exit 0 |
| `vitest run --maxWorkers=4` | 21 files, 194 tests passed, 3 consecutive runs |
| `vitest run` (default workers) | passes when memory allows; intermittent worker OOM on this 8 GB host ("Zone Allocation failed"), not a test failure |
| `vite build` into real `frontend-react/dist/` (`.env.production`: `VITE_SEED_FALLBACKS=false`, `VITE_ENTERPRISE_CHROME=false`; no shell overrides) | exit 0 |
| `node scripts/check-prod-bundle.mjs dist` on the old committed `dist` | **FAIL** (3 sample seals in `index-DKgsXhcV.js`) |
| `node scripts/check-prod-bundle.mjs dist` on the rebuilt `dist` | OK |
| Reproducibility: two consecutive production builds | 184/184 files byte-identical (main bundle `assets/index-Bpl5j7-_.js`) |
| `src/routeTree.gen.ts` | unchanged by the build |
| Secrets scan of `dist` (`sk-…`, flags) | no keys; flags baked as `false` |

New tests:
- `src/test/productionFallbacks.test.tsx` (10): enterprise switch off in production with flag on; `demoOnly` notice; `confirmed()` failure; seed answers hidden; activity stream has no seed events, no sample student names, no synthetic recorder.
- `src/test/staticInsightsGating.test.tsx` (4): now with `cleanup()` and a 30 s timeout (cold route import exceeded 5 s).

### `dist/` status

The working-tree `frontend-react/dist/` is the latest production build. It is
**not committed**: HEAD still holds the stale `328d35e` build. `git status dist`
shows 38 deleted, 3 modified and 135 new files. `dist/cyclones/` (copied from
`public/cyclones/`) is excluded via `.git/info/exclude` and must stay out of any
commit. After an approved commit of `dist/` (excluding `cyclones/`), the
committed build will match the latest production build byte for byte.
