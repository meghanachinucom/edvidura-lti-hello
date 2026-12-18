# Practice Journey (standalone)

Separate FastAPI app for the **welding & automotive learner journey** from the Scenario Requirements doc.

**Not EdVidura.** No LTI, no shared DB, no imports from `edvidura-lti-hello`.

## Loop

Student completes theory/safety/drills → submits photo (welding) or video (auto) → AI suggestion (WeldIQ / walkthrough stubs) → instructor decides (`repeat | reinforce | advance | coach_in_person`) → micro-video + optional VR stubs → bench again → readiness report (not a certificate).

## Run

```bash
cd F:\practice-journey
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\uvicorn app.main:app --reload --port 8090
```

Open http://127.0.0.1:8090/docs

## Tests

```bash
.\.venv\Scripts\pytest -q
```

## Demo flow

1. `POST /api/v1/tasks/seed`
2. `POST /api/v1/prerequisites` with a `subject`
3. `POST /api/v1/submit` with a task id and media_ref (e.g. `weld_uneven_bead.jpg`)
4. `GET /api/v1/queue`
5. `POST /api/v1/decide` with `reinforce` or `advance`
6. `GET /api/v1/journey?subject=...` / `GET /api/v1/readiness?subject=...`

Pretend students: `POST /api/v1/pretend/run`
