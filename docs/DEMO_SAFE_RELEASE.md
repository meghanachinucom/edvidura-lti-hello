# Safe Demo Release (controlled, isolated)

**Not a production certification.** Phase 3 audit remains **NO-GO** for production.  
This document prepares a **separate** public demo URL on its own Postgres.

## 1. Files changed for this release candidate

| Path | Why |
|------|-----|
| `app/settings.py` | `ENVIRONMENT=demo` is production-like (strong secrets, no ephemeral BF) |
| `app/security_boot.py` | Require Phase 25/26 in `schema_migrations` before boot |
| `app/main.py` | Gate `/demo` unless `DEMO_PUBLIC_LANDING=1` |
| `app/api/sme_public.py` | SME public API opt-in (`SME_PUBLIC_ENABLED=1`) + dedicated key only |
| `scripts/docker_entrypoint.sh` | Schema check after optional migrate |
| `scripts/check_schema_ready.py` | CLI schema gate |
| `scripts/seed_safe_demo.py` | Synthetic seed with production/DSN guards |
| `config.demo.example.env` | Demo env checklist (no real secrets) |
| `docs/DEMO_SAFE_RELEASE.md` | This package |

Preserved: `.cursor/settings.json`, `frontend-react/public/cyclones/`, all Phase 25/26 worktree files.

## 2. Demo environment variable checklist

See `config.demo.example.env`. Required for a public demo service:

| Variable | Demo value |
|----------|------------|
| `ENVIRONMENT` | `demo` |
| `APP_BASE_URL` | `https://<demo-host>` |
| `SESSION_SECRET` | unique ≥24 chars (not prod) |
| `ADMIN_API_KEY` | unique ≥16 chars (not prod) |
| `DATABASE_URL` | **demo** Postgres as `edvidura_app` |
| `LTI_PRIVATE_KEY_PEM` | demo-only key |
| `RUN_MIGRATIONS` | `1` first boot (prefer owner apply — §4) |
| `REQUIRE_SCHEMA_READY` | `1` |
| `DEMO_LAUNCH_ENABLED` | `1` for learner/instructor login without Moodle |
| `DEMO_ACCESS_CODE` | Secret store only — required for POST school-admin demo |
| `DEMO_PUBLIC_LANDING` | `0` recommended |
| `SME_PUBLIC_ENABLED` | `0` |
| `RATE_LIMIT_ENABLED` | `1` |
| `ENTERPRISE_EPHEMERAL_BF_ENABLED` | **unset** |

## 3. Migration commands (demo DB only)

**Never** run these against production.

```bash
# A) Owner DSN — create app role + apply all migrations (includes Phase 25/26)
export OWNER_DATABASE_URL='postgresql://OWNER:…@DEMO_HOST:5432/edvidura'
psql "$OWNER_DATABASE_URL" -v ON_ERROR_STOP=1 -f db/ensure_app_role.sql
# Edit edvidura_app password in ensure_app_role / ALTER ROLE …

DATABASE_URL="$OWNER_DATABASE_URL" MIGRATE_STRICT=1 python scripts/apply_migrations.py
DATABASE_URL="$OWNER_DATABASE_URL" python scripts/check_schema_ready.py

# B) Point the app at the non-bypass role
export DATABASE_URL='postgresql://edvidura_app:STRONG@DEMO_HOST:5432/edvidura'

# C) Synthetic data only
ALLOW_DEMO_SEED=1 ENVIRONMENT=demo python scripts/seed_safe_demo.py
```

Registered order ends with:

- `migration_phase25_enterprise_rls.sql`
- `migration_phase26_durable_bf.sql`
- `migration_phase26_g1_hardening.sql`
- `migration_phase26_group2_workforce_video.sql`
- `migration_phase26_group3_learner_progress.sql`
- `migration_phase26_group4_assessment_collab.sql`
- `migration_phase26_group5_durability_closure.sql`
- `migration_phase26_group5_tenant_quiz_settings.sql`

## 4. Build / start commands

**Local backend (after migrate + seed on demo DB):**

```bash
# Windows PowerShell
$env:ENVIRONMENT='demo'
# …set secrets + DATABASE_URL from checklist…
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Frontend (dev against local API):**

```bash
cd frontend-react
pnpm install --frozen-lockfile
pnpm run dev
```

**Production-like image (what Railway uses):**

```bash
docker build -t edvidura-demo .
# entrypoint: migrate if RUN_MIGRATIONS=1 → schema check → uvicorn $PORT
```

**Frontend unit checks:**

```bash
cd frontend-react && pnpm test
```

## 5. Demo accounts & synthetic data plan

| Role | How to access | Synthetic identity |
|------|---------------|--------------------|
| Learner | `GET /api/v1/auth/demo-launch?persona=learner` (when `DEMO_LAUNCH_ENABLED=1`) | Riverside Alice / subject from seed |
| Teacher / instructor | `?persona=instructor` | Seeded teacher codes (`TCH-R01`, …) |
| School admin | `POST /api/v1/auth/demo-launch` + `DEMO_ACCESS_CODE` body (never GET/query) | Synthetic Alex; not platform ops |
| Ops admin | `X-Admin-Key: $ADMIN_API_KEY` (demo key only) | Not a real person |
| Institution | Seeded `riverside` / Riverside High School | Fake `@riverside.test` emails |

Data source: `scripts/seed_schools.py` via `seed_safe_demo.py` — **no** copy from production. Lakeside second tenant is skipped unless `SEED_LAKESIDE_DEMO=1` (optional isolation demo).

## 6. Test results (this preparation)

Recorded after code changes — see agent follow-up test run in the release message.

Minimum gates to re-run before you approve deploy:

```bash
$env:REQUIRE_DB='1'
$env:DATABASE_URL='postgresql://edvidura_app:edvidura_app@127.0.0.1:5433/edvidura'
python -m pytest -q tests/test_security_boot.py tests/test_phase26_group5_durability_closure.py tests/test_spa_quiz_fallback.py
python scripts/check_schema_ready.py
cd frontend-react; pnpm run build
```

## 7. Railway deployment instructions (after your approval)

1. Create a **new** Railway project (e.g. `edvidura-demo`) — do **not** reuse prod Postgres.
2. Add a **new** Postgres plugin; note owner URL.
3. Run §3 migrate + `ensure_app_role` + seed from a laptop/CI job against that DB.
4. Create a web service from this repo/Dockerfile; set variables from `config.demo.example.env`.
5. Set `DATABASE_URL` to **edvidura_app** DSN (not owner).
6. First deploy: `RUN_MIGRATIONS=1` only if owner grants allow app role to migrate; otherwise migrate offline and set `RUN_MIGRATIONS=0`.
7. Generate domain → set `APP_BASE_URL=https://…`.
8. Smoke: `GET /health` → `ok` + `db_ok`; demo-launch learner; SPA refresh on `/app/…`.
9. Do **not** enable GitHub `railway-deploy.yml` against this project unless the workflow is pointed at the demo service explicitly.

**Blocker reminder:** Phase 25/26 files must be present in the **deployed git tree**. Untracked worktree files are **not** on `origin` until you approve commit/push.

## 8. Rollback

1. Railway → deploy previous successful deployment (or delete demo service).
2. Drop demo Postgres (or restore empty) — demo data is disposable.
3. Rotate demo `SESSION_SECRET` / `ADMIN_API_KEY` if they leaked.
4. Leave production untouched.

## 9. Remaining demo risks

- Uncommitted Phase 25/26 / enterprise modules must be in the deploy artifact.
- Railway default DB user may be superuser — must switch to `edvidura_app`.
- `DEMO_LAUNCH_ENABLED=1` mints learner/instructor for anyone with the URL — prefer edge auth; school-admin requires `DEMO_ACCESS_CODE`.
- SME remains disabled; do not turn on without tenant-bound keys.
- SharedCache memory fallback under DB blips (protocol, not ledger).
- Not GDPR-certified; synthetic emails only — still treat logs carefully.
