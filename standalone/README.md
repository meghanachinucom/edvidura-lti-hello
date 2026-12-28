# Standalone apps

Apps here are **not** wired into EdVidura’s FastAPI `app/` or the old `frontend/`.

## practice-journey

Welding & automotive learner loop from the Scenario Requirements doc:

`upload evidence → AI suggestion → instructor decide → reinforce stubs`

Run:

```bash
cd standalone/practice-journey
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\uvicorn app.main:app --reload --port 8090
```

UI: http://127.0.0.1:8090/
