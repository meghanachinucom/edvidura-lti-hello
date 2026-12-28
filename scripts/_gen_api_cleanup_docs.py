#!/usr/bin/env python3
"""Generate docs/API_INVENTORY.md + docs/API_CLEANUP_REPORT.md from audit JSON (no API changes)."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENRICHED = json.loads((ROOT / "docs/_api_inventory_enriched.json").read_text(encoding="utf-8"))
RAW = json.loads((ROOT / "docs/_api_inventory_raw.json").read_text(encoding="utf-8"))

# Auth / role heuristics from module + path (static; not runtime)
def auth_guess(path: str, module: str, fn: str) -> tuple[str, str]:
    if path in ("/health", "/api/v1/app/health") or path.startswith("/.well-known"):
        return "None", "Public"
    if path.startswith("/webhooks/"):
        return "HMAC / shared secret", "External system"
    if path.startswith("/lti/") or path.startswith("/auth/"):
        return "LTI / session", "LMS launch"
    if path.startswith("/api/v1/auth/"):
        return "Public or session", "Browser / mobile handoff"
    if path.startswith("/api/v1/ops") or path.startswith("/api/v1/institutions") or path.startswith("/api/v1/students") and "admin" in module:
        return "X-Admin-Key (typical)", "Ops / admin"
    if path.startswith("/admin") or path.startswith("/ops") or path.startswith("/dev"):
        return "Ops session / admin key / dev gate", "Platform ops"
    if path.startswith("/api/v1/app"):
        if "school-admin" in path or path.endswith("/teachers") or "/institution" in path and "PUT" in fn:
            return "Bearer quiz_token", "school_admin (or staff — see authz)"
        if "/teacher" in path or path in ("/api/v1/app/analytics",):
            return "Bearer quiz_token", "instructor | school_admin"
        return "Bearer quiz_token (or cookie session)", "learner | staff (endpoint-specific)"
    if path.startswith("/api/v1/"):
        return "Bearer / admin key / capability (varies)", "Feature / Lego"
    if module.startswith("app.shell_routes"):
        return "LTI cookie session", "HTML shell (legacy)"
    return "Session / unknown", "Unknown"


def status_for(r: dict) -> str:
    path = r["path"]
    fe = r.get("fe")
    test = r.get("test")
    if path.startswith("/api/v1/app"):
        if fe:
            return "Actively used (FE literal)"
        if test:
            return "Contracted / tested; FE literal miss"
        return "In OpenAPI surface; verify consumer"
    if module_is_shell(r):
        return "Legacy HTML shell"
    if path.startswith("/lti/") or path.startswith("/webhooks/"):
        return "Protocol / integration"
    if path.startswith("/api/v1/"):
        return "Integration or Lego API"
    return "Other"


def module_is_shell(r: dict) -> bool:
    return (r.get("module") or "").startswith("app.shell_routes")


def fe_usage(r: dict) -> str:
    if r.get("fe"):
        return "Yes (string literal in frontend-react/src)"
    if r["path"].startswith("/api/v1/app"):
        return "No literal found — may still be mobile/docs/dynamic"
    if r["path"].startswith("/api/v1/") and not r["path"].startswith("/api/v1/app"):
        return "Often enterprise/* components or none"
    if module_is_shell(r):
        return "HTML forms / redirects (not SPA fetch)"
    return "N/A / protocol"


def write_inventory() -> None:
    lines: list[str] = []
    lines.append("# EdVidura API inventory")
    lines.append("")
    lines.append(f"_Generated {date.today().isoformat()} from live FastAPI route table. Audit only — no deletions._")
    lines.append("")
    lines.append("## How to read this")
    lines.append("")
    lines.append("- **Source of truth for registration:** `app.main:app` after `register_routers`.")
    lines.append("- **Machine dump:** `docs/_api_inventory_raw.json` (430 routes), `docs/_api_inventory_enriched.json` (FE/test flags).")
    lines.append("- **Public App/Auth contract:** `docs/edvidura-app-api.openapi.json` (~125 path keys).")
    lines.append("- Auth/role columns are **static heuristics**; confirm against `app/api/app_client/authz.py` and route handlers before cleanup.")
    lines.append("- Frontend usage is based on **string literals** in `frontend-react/src` (template URLs may under-count).")
    lines.append("")
    s = ENRICHED["summary"]
    lines.append("## Totals")
    lines.append("")
    lines.append("| Metric | Count |")
    lines.append("|--------|------:|")
    lines.append(f"| All registered routes (excl. HEAD/OPTIONS) | {s['total_routes']} |")
    lines.append(f"| `/api/v1/app/*` | {s['api_v1_app']} |")
    lines.append(f"| App routes with FE literal | {s['api_v1_app_fe_hit']} |")
    lines.append(f"| App routes without FE literal | {s['api_v1_app_fe_miss']} |")
    lines.append(f"| App routes with pytest path literal | {s['api_v1_app_test_hit']} |")
    lines.append(f"| OpenAPI App path keys | {s['openapi_app_paths']} |")
    lines.append(f"| Duplicate method+path | {s['duplicate_method_path']} |")
    lines.append(f"| Non-`/api` routes (HTML, LTI pages, ops UI, …) | {s['legacy_non_api_routes']} |")
    lines.append("")

    # Group all routes by first meaningful prefix
    by_surface: dict[str, list] = defaultdict(list)
    for r in ENRICHED["all_routes"]:
        p = r["path"]
        if p.startswith("/api/v1/app"):
            key = "/api/v1/app"
        elif p.startswith("/api/v1/auth"):
            key = "/api/v1/auth"
        elif p.startswith("/api/"):
            parts = p.strip("/").split("/")
            key = "/" + "/".join(parts[:3]) if len(parts) >= 3 else p
        elif p.startswith("/lti"):
            key = "/lti"
        elif p.startswith("/webhooks"):
            key = "/webhooks"
        elif (r.get("module") or "").startswith("app.shell_routes"):
            key = "legacy-html-shell"
        else:
            key = "other"
        by_surface[key].append(r)

    lines.append("## Surfaces")
    lines.append("")
    lines.append("| Surface | Routes | Notes |")
    lines.append("|---------|-------:|-------|")
    notes = {
        "/api/v1/app": "Canonical React + mobile App API (`{ok,data,error}`)",
        "/api/v1/auth": "Exchange / demo-launch / logout",
        "/lti": "IMS LTI 1.3 — do not remove",
        "/webhooks": "Inbound ETIMS etc.",
        "legacy-html-shell": "Jinja/HTML teacher/learn/school-admin pages (`app.shell_routes`)",
        "other": "Health, ops HTML, sales, onboard, mounts, …",
    }
    for key in sorted(by_surface.keys(), key=lambda k: (-len(by_surface[k]), k)):
        lines.append(
            f"| `{key}` | {len(by_surface[key])} | {notes.get(key, 'Integration / feature / misc')} |"
        )
    lines.append("")

    # Detailed App API inventory
    lines.append("## `/api/v1/app` inventory (detail)")
    lines.append("")
    lines.append(
        "| Method | Endpoint | Backend file | Function | Authentication | Required role (heuristic) | Frontend usage | Test coverage | Current status |"
    )
    lines.append("|--------|----------|--------------|----------|----------------|---------------------------|----------------|---------------|----------------|")
    app_routes = sorted(
        [r for r in ENRICHED["all_routes"] if r["path"].startswith("/api/v1/app")],
        key=lambda r: (r["path"], r["method"]),
    )
    for r in app_routes:
        auth, role = auth_guess(r["path"], r.get("module") or "", r.get("function") or "")
        mod = r.get("module") or ""
        file_hint = mod.replace(".", "/") + ".py" if mod else "—"
        # shorten app.api.app_client.routes -> app/api/app_client/routes.py
        if mod.startswith("app."):
            file_hint = "app/" + "/".join(mod.split(".")[1:]) + ".py"
        fe = fe_usage(r)
        test = "Yes (pytest literal)" if r.get("test") else "No pytest path literal"
        st = status_for(r)
        lines.append(
            f"| {r['method']} | `{r['path']}` | `{file_hint}` | `{r.get('function')}` | {auth} | {role} | {fe} | {test} | {st} |"
        )
    lines.append("")

    lines.append("## Auth & LTI (summary)")
    lines.append("")
    lines.append("| Method | Endpoint | Module.function | Status |")
    lines.append("|--------|----------|-----------------|--------|")
    for r in sorted(ENRICHED["all_routes"], key=lambda x: (x["path"], x["method"])):
        if r["path"].startswith(("/api/v1/auth", "/lti", "/.well-known")):
            lines.append(
                f"| {r['method']} | `{r['path']}` | `{r.get('module')}.{r.get('function')}` | Protocol / handoff |"
            )
    lines.append("")

    lines.append("## Legacy HTML shell (`app.shell_routes`) — summary only")
    lines.append("")
    shell = [r for r in ENRICHED["all_routes"] if module_is_shell(r)]
    lines.append(f"**{len(shell)}** routes. Examples:")
    lines.append("")
    for r in shell[:25]:
        lines.append(f"- `{r['method']} {r['path']}` → `{r.get('function')}`")
    if len(shell) > 25:
        lines.append(f"- … and {len(shell) - 25} more (see raw JSON).")
    lines.append("")
    lines.append(
        "These largely parallel React `/_shell/*` pages. Treat as **deprecated UI**, not as unused domain APIs, until Moodle return URLs and bookmarks are proven clear."
    )
    lines.append("")

    lines.append("## Database / service dependencies")
    lines.append("")
    lines.append(
        "Domain SQL and rules live under `app/modules/*` (school, content, quiz, nrps, practice_journey, events, …). "
        "HTTP files should stay thin. RLS via `db.tenant_connection` / `SET LOCAL app.tenant_id`. "
        "Per-endpoint DB mapping is not exhaustively expanded here; follow imports from the listed function into `app.modules.*`."
    )
    lines.append("")

    (ROOT / "docs" / "API_INVENTORY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote docs/API_INVENTORY.md", len(app_routes), "app rows")


def write_cleanup_report() -> None:
    s = ENRICHED["summary"]
    lines: list[str] = []
    lines.append("# API cleanup report")
    lines.append("")
    lines.append(f"**Date:** {date.today().isoformat()}  ")
    lines.append("**Mode:** Audit only — **no endpoints deleted or contracts changed.**  ")
    lines.append("**Stack:** FastAPI + Postgres RLS + React (`frontend-react`) + LTI 1.3  ")
    lines.append("")
    lines.append("## Executive summary")
    lines.append("")
    lines.append(
        f"The running app registers **{s['total_routes']}** HTTP routes. "
        f"The production SPA/mobile contract is concentrated on **`/api/v1/app` ({s['api_v1_app']} ops)** "
        f"plus `/api/v1/auth` and LTI. "
        f"**{s['legacy_non_api_routes']}** non-`/api` routes remain (mostly Jinja HTML shell). "
        f"**0** duplicate method+path registrations were found at the FastAPI table."
    )
    lines.append("")
    lines.append("| Finding | Count / note |")
    lines.append("|---------|--------------|")
    lines.append(f"| App API with FE string literal | {s['api_v1_app_fe_hit']} / {s['api_v1_app']} |")
    lines.append(f"| App API without FE literal | {s['api_v1_app_fe_miss']} (still mostly in OpenAPI / mobile docs) |")
    lines.append(f"| Duplicate FastAPI registrations | {s['duplicate_method_path']} |")
    lines.append("| Confirmed unused (safe delete now) | **0** — none claimed without runtime logs |")
    lines.append("| Proposed demotion candidates | Legacy HTML shell (~122 `shell_routes`) |")
    lines.append("")
    lines.append("**Decision gate:** Do not remove or change any endpoint until this plan is approved. Prefer demotion, docs exclusion, and feature flags over hard deletes.")
    lines.append("")

    lines.append("## Methodology")
    lines.append("")
    lines.append("1. Exported live routes from `app.main:app` → `docs/_api_inventory_raw.json`.")
    lines.append("2. Cross-referenced string literals in `frontend-react/src/**/*.{ts,tsx}` and `tests/**/*.py`.")
    lines.append("3. Compared against `docs/edvidura-app-api.openapi.json` and `docs/MOBILE_API.md`.")
    lines.append("4. Checked webhooks (`/webhooks/etims`), event outbox drain, admin/ops routers, Lego `/api/v1/*` enterprise components.")
    lines.append("5. **Did not** treat missing FE literals alone as delete-safe (mobile, Moodle, webhooks, enterprise chrome, Postman, scripts).")
    lines.append("6. No production access logs were available in-repo → class **F** where runtime evidence is required.")
    lines.append("")

    lines.append("## Classification legend")
    lines.append("")
    lines.append("| Code | Meaning |")
    lines.append("|------|---------|")
    lines.append("| **A** | Confirmed unused |")
    lines.append("| **B** | Potentially unused |")
    lines.append("| **C** | Duplicate functionality |")
    lines.append("| **D** | Deprecated but still referenced |")
    lines.append("| **E** | Actively used |")
    lines.append("| **F** | Cannot determine without runtime evidence |")
    lines.append("")

    lines.append("## Findings (candidates)")
    lines.append("")

    # Finding groups
    findings = [
        {
            "id": "F-LEGACY-SHELL",
            "class": "D / B",
            "risk": "High if removed without URL audit",
            "endpoint": "`GET|POST /teacher/*`, `/learn/*`, `/school-admin/*`, `/manuals/*` (HTML)",
            "source": "`app/shell_routes.py` (~122 handlers)",
            "evidence": "Parallel React routes under `frontend-react/src/routes/_shell.*`; SPA is canonical cloud UI. Coverage doc still lists some HTML paths as FE-linked via forms/exports.",
            "deps": "LTI session cookie, Moodle return URLs, CSV/PDF export links, deep bookmarks",
            "impact": "Breaking old LMS bookmarks and HTML-only workflows; React stays intact if only HTML is removed later",
            "action": "Demote: stop linking from SPA; gate behind `LEGACY_HTML_SHELL=1`; migrate remaining form POSTs to App API; then delete in a later approved batch",
        },
        {
            "id": "F-APP-FILES",
            "class": "B / F",
            "risk": "Medium",
            "endpoint": "`POST/GET /api/v1/app/files`, `.../{id}`, `.../meta`, `.../stream`",
            "source": "`app.api.app_client.routes`",
            "evidence": "No FE string literal; present in OpenAPI + MOBILE_API (F-4/F-9). No pytest path literals found.",
            "deps": "Mobile clients per MOBILE_API.md; possible future reader/file UX",
            "impact": "Breaks documented mobile file fetch if removed",
            "action": "Keep. Add FE or explicit mobile test; do not delete",
        },
        {
            "id": "F-PJ-EXTRA",
            "class": "E / F",
            "risk": "Low–Medium",
            "endpoint": "`GET /api/v1/app/practice-journey/{journey,queue,readiness,tasks}`",
            "source": "`routes_practice_journey.py`",
            "evidence": "FE uses other PJ endpoints; these four lack literals but are OpenAPI + pytest (tasks). Welding journey product surface.",
            "deps": "`app.modules.practice_journey`",
            "impact": "Breaks PJ tooling / mobile",
            "action": "Keep. Wire FE or mark as staff/API-only in docs",
        },
        {
            "id": "F-VOICE-XR-LABS",
            "class": "E / B",
            "risk": "Medium",
            "endpoint": "Subset of `/api/v1/app/voice/*`, `/xr/*`, `/labs/*`, `/studio/.../video`, `/deep-link/items`, `/sme/link-competency`",
            "source": "app_client + voice_studio + papermorph + learning_graph",
            "evidence": "Static scan missed some template URLs; FE does call related paths (e.g. studio video, voice cleanup/edit-selection, labs in tests).",
            "deps": "Enterprise / PeBL / XR store",
            "impact": "Feature breakage",
            "action": "Keep. Improve inventory matcher; no delete",
        },
        {
            "id": "F-LEGO-API",
            "class": "E",
            "risk": "Medium if demoted carelessly",
            "endpoint": "`/api/v1/{grader,coach,compliance,proctoring,agents,blueprints,sync,peer-review,credentials,video,workforce,adaptive,...}`",
            "source": "Lego routers in `router_registry._lego_feature_routers`",
            "evidence": "Called from `frontend-react/src/components/enterprise/*` (now behind `VITE_ENTERPRISE_CHROME`).",
            "deps": "Enterprise suite tables / migrations",
            "impact": "Enterprise demos fail when flag on",
            "action": "Keep mounted; document as optional; exclude from default Postman LMS folders unless tagged Enterprise",
        },
        {
            "id": "F-XAPI-ADMIN",
            "class": "E / F",
            "risk": "High if removed",
            "endpoint": "`/api/v1/xapi/*`, `/api/v1/tla/*`, `/api/v1/events/*`, `/api/v1/skills/*`, institutions/students admin APIs",
            "source": "integration routers",
            "evidence": "Not primary SPA fetch surface; used for LRS, TLA, ops, skills import. Admin key consumers / scripts.",
            "deps": "External LRS, Metabase, ops tooling",
            "impact": "Integration outage",
            "action": "Keep. Separate Postman folder 'Integrations'",
        },
        {
            "id": "F-ETIMS-WEBHOOK",
            "class": "E",
            "risk": "High",
            "endpoint": "`POST /webhooks/etims`",
            "source": "`app.api.etims_webhook`",
            "evidence": "Inbound webhook; rate-limited; HMAC via settings",
            "deps": "External ETIMS; manuals versioning",
            "impact": "Document refresh pipeline dies",
            "action": "Keep forever unless product retires ETIMS",
        },
        {
            "id": "F-DUPLICATE-REG",
            "class": "C",
            "risk": "N/A",
            "endpoint": "—",
            "source": "FastAPI route table",
            "evidence": "0 duplicate (method, path) pairs in live registry",
            "deps": "—",
            "impact": "—",
            "action": "None. Watch for future alias reintroduction (see Removed aliases in API_STRUCTURE.md)",
        },
        {
            "id": "F-REMOVED-ALIASES",
            "class": "A (already removed)",
            "risk": "None",
            "endpoint": "Historical: `POST .../studio/chapters`, bookmark `/delete` alias, `/legacy/ops/dashboard`",
            "source": "`docs/API_STRUCTURE.md`",
            "evidence": "Documented as already unmounted",
            "deps": "—",
            "impact": "—",
            "action": "No further action",
        },
        {
            "id": "F-DEV-ROUTES",
            "class": "E (gated)",
            "risk": "Low in prod (gated)",
            "endpoint": "`/dev/*`",
            "source": "`app.main` / `dev_routes`",
            "evidence": "`require_dev_tools` / production-like gates",
            "deps": "Local diagnostics",
            "action": "Keep gated; exclude from public Postman",
            "impact": "None if gates hold",
        },
    ]

    for f in findings:
        lines.append(f"### {f['id']} — class **{f['class']}** (risk: {f['risk']})")
        lines.append("")
        lines.append(f"- **Endpoint / area:** {f['endpoint']}")
        lines.append(f"- **Source:** {f['source']}")
        lines.append(f"- **Evidence:** {f['evidence']}")
        lines.append(f"- **Dependencies checked:** {f['deps']}")
        lines.append(f"- **Potential impact:** {f['impact']}")
        lines.append(f"- **Recommended action:** {f['action']}")
        lines.append("")

    lines.append("## App API FE-literal misses (detail)")
    lines.append("")
    lines.append(
        "These `/api/v1/app` operations lacked a static string match in React. "
        "**None are approved for deletion** — most appear in OpenAPI / MOBILE_API."
    )
    lines.append("")
    for prefix, items in ENRICHED.get("fe_miss_details", {}).items():
        lines.append(f"#### `{prefix}`")
        lines.append("")
        for item in items:
            lines.append(f"- `{item}`")
        lines.append("")

    lines.append("## Duplicate API report")
    lines.append("")
    if ENRICHED.get("duplicates"):
        for k, v in ENRICHED["duplicates"].items():
            lines.append(f"- `{k}` → {v}")
    else:
        lines.append("No duplicate `(method, path)` registrations in the live FastAPI app.")
        lines.append("")
        lines.append("**Functional overlap (not duplicate routes):**")
        lines.append("")
        lines.append("| Pair | Notes | Recommendation |")
        lines.append("|------|-------|-----------------|")
        lines.append("| HTML `/teacher/attempts` vs App API attempts | Same domain, different transport | Prefer App API; demote HTML |")
        lines.append("| HTML `/learn/analytics` vs `GET /api/v1/app/analytics` | SPA uses App API | Demote HTML |")
        lines.append("| Lego `/api/v1/*` vs `/api/v1/app/*` | Different products/tags | Keep both; document |")
        lines.append("")

    lines.append("## Proposed cleanup plan (awaiting approval)")
    lines.append("")
    lines.append("### Batch 0 — Docs & inventory only (this PR / commit set)")
    lines.append("")
    lines.append("- [x] Publish `docs/API_INVENTORY.md` + this report")
    lines.append("- [x] Keep raw JSON dumps for CI/diff")
    lines.append("- [ ] **No route deletions**")
    lines.append("")
    lines.append("### Batch 1 — Safe hygiene (after your approval)")
    lines.append("")
    lines.append("1. Tag OpenAPI / Postman: mark Lego + files/voice as optional capability.")
    lines.append("2. Add pytest coverage for `/api/v1/app/files*` and remaining PJ GETs if product still ships them.")
    lines.append("3. Ensure SPA never deep-links to HTML shell paths (nav already React-first).")
    lines.append("")
    lines.append("### Batch 2 — Legacy HTML demotion (explicit approval required)")
    lines.append("")
    lines.append("1. Inventory Moodle `target_link_uri` / return URLs hitting `/teacher/*` `/learn/*`.")
    lines.append("2. Feature-flag `LEGACY_HTML_SHELL` default off in production-like.")
    lines.append("3. Migrate any remaining HTML-only POST exports to App API downloads.")
    lines.append("4. Delete shell handlers only after 30-day log silence (**class A** then).")
    lines.append("")
    lines.append("### Batch 3 — Never delete without product sign-off")
    lines.append("")
    lines.append("- LTI, auth exchange, webhooks, xAPI, NRPS, school roster, quiz submit, manuals/PeBL, practice-journey core.")
    lines.append("")

    lines.append("## Frontend compatibility (current)")
    lines.append("")
    lines.append("| Area | Status |")
    lines.append("|------|--------|")
    lines.append("| React App API envelope `{ok,data,error}` | Required — do not change |")
    lines.append("| Bearer `quiz_token` / exchange `code` | Required |")
    lines.append("| Seed fallbacks in production | Forced off (Phase 3) |")
    lines.append("| Enterprise chrome | Optional `VITE_ENTERPRISE_CHROME` |")
    lines.append("| HTML shell | Still mounted; SPA is primary |")
    lines.append("")

    lines.append("## Postman / OpenAPI (current vs master-task Phases 4–9)")
    lines.append("")
    lines.append("| Asset | Location | Status |")
    lines.append("|-------|----------|--------|")
    lines.append("| OpenAPI App contract | `docs/edvidura-app-api.openapi.json` | Live generator via `scripts/sync_api_docs.py` |")
    lines.append("| Swagger | `/docs` `/redoc` (dev; gated in prod) | Exists |")
    lines.append("| Postman collection | `postman/generated/EdVidura-App-API.postman_collection.json` | Exists — reorganise to LMS folder IA in later phase |")
    lines.append("| Environments | `postman/environments/` | Exists (local/staging/production) |")
    lines.append("| Role permission pytest | `tests/test_phase5_authz_matrix.py` | Exists |")
    lines.append("")
    lines.append(
        "**Deferred until cleanup approval:** renaming collection to “LMS Backend API”, "
        "13-folder IA, refresh-token automation (backend uses quiz_token/exchange, not OAuth refresh), "
        "and `api-testing/` tree. Do not invent mock APIs."
    )
    lines.append("")

    lines.append("## Test execution (audit tooling)")
    lines.append("")
    lines.append("```bash")
    lines.append("python -c \"from app.main import app; ...\"  # route export")
    lines.append("python scripts/_audit_api_inventory.py")
    lines.append("python scripts/_gen_api_cleanup_docs.py")
    lines.append("python scripts/check_prod_safety.py")
    lines.append("python -m pytest -q tests/test_phase5_authz_matrix.py tests/test_phase2_api_contracts.py")
    lines.append("```")
    lines.append("")
    lines.append("## Approval checklist")
    lines.append("")
    lines.append("Reply with which batches to execute:")
    lines.append("")
    lines.append("- [ ] **Batch 0 only** (docs already done)")
    lines.append("- [ ] **Batch 1** hygiene / docs tags / tests")
    lines.append("- [ ] **Batch 2** legacy HTML demotion (specify env)")
    lines.append("- [ ] **Do not remove** any `/api/v1/app` operations yet")
    lines.append("")

    (ROOT / "docs" / "API_CLEANUP_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote docs/API_CLEANUP_REPORT.md")


if __name__ == "__main__":
    write_inventory()
    write_cleanup_report()
