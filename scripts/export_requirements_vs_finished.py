"""Export requirements vs finished audit workbook."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

OUT = Path(__file__).resolve().parents[1] / "docs" / "EdVidura_Requirements_vs_Finished.xlsx"
OUT_FALLBACK = (
    Path(__file__).resolve().parents[1]
    / "docs"
    / "EdVidura_Requirements_vs_Finished_latest.xlsx"
)

# Status meaning for product rows
# Finished % heuristic used in Summary / Progress columns

PRODUCT_ROWS = [
    # Domain, Requirement / Capability, Required by, Surface / Evidence, Status, Finished %, Notes
    ("Platform", "LTI 1.3 launch → SPA session exchange", "MOBILE_API / LTI", "RoleContext → /api/v1/auth/exchange + /app/session", "LIVE", 100, "Core handoff works"),
    ("Platform", "Role home / nav RBAC", "CLAUDE.md / nav.ts", "nav.ts roleHome + allowedFor", "LIVE", 95, "Prototype role switcher still present"),
    ("Platform", "Review / demo persona launch", "Demo Alice/Priya", "review.tsx → /api/v1/auth/demo-launch", "LIVE", 100, "Dev/demo entry"),
    ("Platform", "Public App API + Postman contract", "API_STRUCTURE.md", "OpenAPI 130 ops; Postman App API", "LIVE", 95, "FE 84 / test 22 / contract-only 24"),
    ("Platform", "React-only product UI (no parallel frontends)", "CLAUDE.md", "frontend-react AppShell + routes", "PARTIAL", 80, "118 legacy HTML shell routes still mounted"),
    ("Platform", "Domain logic in app/modules (thin routes)", "module-architecture", "router_registry + modules/", "PARTIAL", 85, "Mostly followed; some shell HTML still owns flows"),
    ("Platform", "Ops console + Lego tenant packs", "Sales / ops workflow", "ops.dashboard.tsx + /admin/*", "LIVE", 100, "Best ops React surface"),
    ("Platform", "LTI Dynamic Registration UI", "LTI Advantage", "_shell.lti.register.tsx", "MOCK", 20, "UI not wired to invites API"),
    ("Platform", "LMS connection status page", "Institute nav", "_shell.lti-integration.tsx", "MOCK", 15, "Hardcoded gateways"),
    ("Platform", "Institution onboarding admin key", "Onboard flow", "_shell.onboard.tsx", "MOCK", 25, "Mock validAdminKey; not live onboard routes"),
    ("Platform", "LTI deep-link content picker (React)", "Deep Linking", "lti.deep-link.tsx", "MOCK", 30, "Prototype; real picker still server-side"),
    ("Learner", "Campus home / bootstrap", "nav /home", "_shell.home.tsx", "LIVE", 88, "Lessons/attempts from App API; seeds only if VITE_SEED_FALLBACKS=true"),
    ("Learner", "Lessons catalogue", "MOBILE_API", "_shell.lessons.index.tsx → GET /lessons", "LIVE", 90, "Fail-closed on App API; seeds only if VITE_SEED_FALLBACKS=true"),
    ("Learner", "Lesson read + complete", "MOBILE_API", "_shell.lessons.$lessonId.tsx", "LIVE", 88, "API required; complete fails closed; InteractiveLesson still local overlay"),
    ("Learner", "Active quizzes / attempts list", "nav", "_shell.active-quizzes.tsx", "LIVE", 90, "Attempts from API; no silent myAttempts seed"),
    ("Learner", "Quiz take + submit + AGS", "Slice A / MOBILE_API", "quiz routes + QuizSession", "LIVE", 88, "Gate attempts fail-closed; title still uses checkpointQuiz label"),
    ("Learner", "Quiz result + receipt", "Receipts module", "quiz.result + receipts.verify", "LIVE", 88, "Attempt from API/session; seed myAttempts only if VITE_SEED_FALLBACKS"),
    ("Learner", "Manuals catalogue", "PeBL / manuals", "_shell.manuals.index.tsx", "LIVE", 90, "Empty API = empty UI; ebook seeds opt-in only"),
    ("Learner", "eBook reader (TOC/HTML)", "PeBL", "EbookReader / StandaloneReader", "LIVE", 90, "Manual routes fail-closed; ebookById only if VITE_SEED_FALLBACKS"),
    ("Learner", "Reader progress / page-time / events / bookmarks", "MOBILE_API", "EbookReader posts", "LIVE", 92, "Progress/events live; bookmarks create/delete via App API"),
    ("Learner", "PeBL in-book Discuss rail", "pebl module / MOBILE_API", "PeblDiscussRail in EbookReader", "LIVE", 90, "GET/POST manuals/{id}/discussions wired"),
    ("Learner", "EPUB / SCORM export", "Interactive books", "href export/epub|scorm", "LIVE", 100, "Download links wired"),
    ("Learner", "Ask Vidura coach", "ai_tutor", "_shell.learn.coach.tsx", "LIVE", 85, "No pickReply seed unless VITE_SEED_FALLBACKS; failed turn on API miss"),
    ("Learner", "AI hint", "ai_tutor", "_shell.learn.ai.hint.tsx", "LIVE", 88, "Hint API fail-closed; seed reply only if VITE_SEED_FALLBACKS"),
    ("Learner", "Gap / PLE difference plan UI", "adaptive / nav plan", "_shell.learn.gap.tsx", "LIVE", 88, "Maps personalized_study_path + /plan; seeds opt-in only"),
    ("Learner", "Flashcards", "nav", "_shell.learn.flashcards.tsx", "LIVE", 88, "Uses API deck including empty; seeds opt-in"),
    ("Learner", "Micro-learning reels", "nav", "_shell.learn.micro.tsx", "LIVE", 85, "Remote reels only; no silent merge with seed reels"),
    ("Learner", "Learner analytics / skills passport", "analytics / skills", "_shell.learn.analytics.tsx", "LIVE", 82, "Attempts + progress from API; passport already live"),
    ("Learner", "Learner activity feed", "events", "_shell.learn.activity.tsx", "LIVE", 80, "Live stream only unless seed fallbacks on"),
    ("Learner", "Practice Journey (welding auto)", "feature branch goal", "_shell.practice-journey.tsx", "LIVE", 80, "Hydrates/persists via GET/PUT /practice-journey/state (process-local)"),
    ("Learner", "XR Store / labs / AR / VR", "XR Wave B / nav", "_shell.xr-store.tsx", "LIVE", 85, "Catalog from /xr/store+/xr/labs; seeds opt-in; telemetry still thin"),
    ("Learner", "Interactive lab packs (propose/publish)", "labs App API", "labs/* OpenAPI", "MISSING", 0, "Test-only consumers"),
    ("Learner", "Study plan card /plan", "MOBILE_API", "GET /api/v1/app/plan", "MISSING", 5, "No dedicated UX; gap ignores body"),
    ("Teacher", "Attempts / grade hub", "nav", "_shell.teacher.attempts.tsx", "LIVE", 88, "Attempts API fail-closed; grades/essay already live"),
    ("Teacher", "Content CRUD (lessons)", "content module", "_shell.teacher.content.tsx", "LIVE", 90, "Starts empty; replaces with API list (no seed merge)"),
    ("Teacher", "Teacher analytics KPIs", "analytics", "_shell.teacher.analytics.tsx", "LIVE", 85, "Attempts from API fail-closed; KPI cards derived from live attempts"),
    ("Teacher", "Teacher activity / event stream", "events firehose", "_shell.teacher.activity.tsx", "LIVE", 90, "LiveEventStreamViewer"),
    ("Teacher", "Manuals publish studio", "manuals", "_shell.teacher.manuals.tsx", "LIVE", 85, "Catalogue from API fail-closed; wizard UX still local-only steps"),
    ("Teacher", "AI hub (bank / simplify / translate)", "ai_assessment / i18n", "_shell.teacher.ai.index.tsx", "LIVE", 90, "Live calls; seed text only if VITE_SEED_FALLBACKS"),
    ("Teacher", "AI generate / bank / policy", "quiz bank", "_shell.teacher.ai.generate.tsx", "LIVE", 88, "Bank/policy/save fail-closed without silent success"),
    ("Teacher", "AI remediation / simplify / grade-assist", "ai_assessment", "teacher.ai.* routes", "LIVE", 88, "APIs required; aiDrafts only if VITE_SEED_FALLBACKS"),
    ("Teacher", "AI Author (D13 SME authoring)", "ai_authoring", "_shell.teacher.ai.author.tsx", "LIVE", 88, "POST /ai/author + lessons save; seed draft opt-in only"),
    ("Teacher", "Papermorph studio PDF→video", "papermorph", "_shell.teacher.studio.tsx", "LIVE", 95, "from-pdf + video + slug GET"),
    ("Teacher", "Coach insights", "ai_tutor / dct", "_shell.teacher.coach.insights.tsx", "LIVE", 82, "Publish posts dct/plans; seed doubts only if VITE_SEED_FALLBACKS"),
    ("Teacher", "Coach shortcuts", "nav", "_shell.teacher.coach.shortcuts.tsx", "LIVE", 90, "GET/PUT /coach/shortcuts → ai_tutor shortcuts module"),
    ("Teacher", "Skills / CAT map-bank-approve", "skills / CAT", "_shell.teacher.skills.tsx", "LIVE", 88, "CAT APIs; seed skills/role only if VITE_SEED_FALLBACKS"),
    ("Teacher", "SME sources / audit / airgap", "sme", "_shell.teacher.sme.tsx", "LIVE", 85, "audit-pro/iq/airgap live; smeSources seed opt-in only"),
    ("Teacher", "DCT micro planner", "adaptive DCT", "_shell.teacher.dct.tsx", "LIVE", 88, "dct/plans CRUD; seed reels only if VITE_SEED_FALLBACKS"),
    ("Teacher", "Student directory / groups", "school / groups", "_shell.student-directory.tsx", "LIVE", 85, "classes/groups/students from API; roster seed opt-in only"),
    ("Teacher", "Practice Journey instructor tabs", "feature branch", "practice-journey route", "LIVE", 80, "Same App API state hydrate/persist as learner tabs"),
    ("Institute", "School-admin overview + NRPS sync", "school / nrps", "_shell.school-admin.index.tsx", "LIVE", 85, "Overview API drives counts; sync fail-closed"),
    ("Institute", "Teachers directory", "nav", "_shell.school-admin.teachers.tsx", "LIVE", 90, "Remote teachers only; seed faculty opt-in"),
    ("Institute", "Classes management", "school", "_shell.school-admin.classes.tsx", "LIVE", 95, "Strongest admin CRUD"),
    ("Institute", "Students directory", "nav + /students API", "_shell.school-admin.students.tsx", "LIVE", 90, "GET /students fail-closed; NRPS sync no fake success"),
    ("Institute", "Institutional analytics", "analytics", "_shell.school-admin.analytics.tsx", "LIVE", 85, "KPIs from /analytics+/students+/classes; grade table live when classes exist"),
    ("Institute", "Audit activity", "nav", "_shell.school-admin.activity.tsx", "LIVE", 82, "Loads /audit-pro; seed events only if VITE_SEED_FALLBACKS"),
    ("Institute", "Institution detail", "tenancy", "_shell.institution-detail.tsx", "LIVE", 90, "GET/PUT institution"),
    ("Institute", "Institutions list", "nav", "_shell.institutions.tsx", "LIVE", 80, "Thin; uses school-admin/overview"),
    ("Backend/UI gap", "Skills framework import / TO proposals", "skills Slice Cat D", "/api/v1/skills/framework/*", "MISSING", 0, "Skills page is CAT-only"),
    ("Backend/UI gap", "Signals fuse chatbot/LMS/VR → plan", "signals module", "app/modules/signals", "MISSING", 0, "No React route"),
    ("Backend/UI gap", "Files middleware UI (store/stream/meta)", "MOBILE_API files*", "/api/v1/app/files*", "MISSING", 0, "API-only"),
    ("Backend/UI gap", "Workforce apprenticeship / continuity UX", "workforce Wave C", "teacher skills GETs only", "PARTIAL", 30, "No dedicated UX"),
    ("Integrations", "xAPI middleware store/promote/list", "xapi module", "/api/v1/xapi/*", "CONTRACT", 100, "No FE; protocol + pytest — keep"),
    ("Integrations", "TLA catalogue / experiences / profiles", "tla module", "/api/v1/tla/* etc.", "CONTRACT", 100, "No FE — keep"),
    ("Integrations", "Events pending/drain + eTIMS webhook", "events / etims", "integration routers", "CONTRACT", 100, "No FE — keep"),
    ("Lego", "Enterprise Lego widgets (grader, sync, video…)", "LEGO routers", "components/enterprise/*", "PARTIAL", 70, "52/65 Lego ops have FE callers; many in-memory demos"),
    ("Lego", "Dynamic workspace feature host", "ui_registry", "_shell.workspace.$featureId.tsx", "LIVE", 85, "Registry hygiene cleaned (null bad endpoints)"),
    ("Hygiene", "Remove obsolete App API aliases", "API_STRUCTURE.md", "studio/chapters 3-line; bookmark /delete", "LIVE", 100, "Removed; Postman DELETE fixed"),
    ("Hygiene", "Single voice cleanup route", "Audit remap", "voice_studio only", "LIVE", 100, "Duplicate removed"),
    ("Docs", "FRONTEND_FEATURE_COVERAGE.md accuracy", "Audit docs", "docs/FRONTEND_FEATURE_COVERAGE.md", "STALE", 20, "Overstates VERIFIED; outdated branch stats"),
]

API_SHEET = [
    ("Public App OpenAPI", "REQUIRED_USED", "130 ops", "FE 84 / test 22 / none 24", "KEEP", "Zero path gaps vs FastAPI /api/v1/app"),
    ("Auth + ops/admin", "REQUIRED_USED", "session + tenants", "RoleContext + ops.dashboard", "KEEP", "Live callers"),
    ("LTI / health / JWKS", "PROTOCOL_REQUIRED", "login|launch|register|jwks", "LMS handshake", "KEEP", "Keep with zero React callers"),
    ("Lego feature routers", "LEGO_USED", "65 ops", "FE 52 / test 3 / none 10", "KEEP", "grader, i18n, adaptive, sync, video…"),
    ("xAPI / TLA / eTIMS / events drain", "REQUIRED_UNUSED_BUT_CONTRACT", "integration routers", "pytest + external", "KEEP", "Do not delete without consumer proof"),
    ("Contract-only App ops", "REQUIRED_UNUSED_BUT_CONTRACT", "~24 OpenAPI ops", "files*, XR satellites, /plan…", "KEEP", "Mobile/contract reserve"),
    ("Shell HTML + legacy /api/v1/manuals", "LEGACY_COMPAT", "~118 HTML + 9 JSON", "shell_routes.py", "HIDE", "SPA is product UI"),
    ("In-memory BF-* Lego demos", "OVERBUILT/DEMO_ONLY", "workspace demo IDs", "ui_registry + services", "KEEP", "Demo-wired; not prod persistence"),
]

PRIORITY = [
    ("P0", "Practice Journey still client-only", "GET/PUT /practice-journey/state wired", "LIVE"),
    ("P0", "Wire XR Store to /xr/* (or demote from nav)", "Catalog from /xr/store + /xr/labs", "LIVE"),
    ("P0", "PeBL Discuss rail missing", "PeblDiscussRail in EbookReader", "LIVE"),
    ("P1", "School-admin students → GET /students", "Roster fail-closed on App API", "LIVE"),
    ("P1", "Replace mock fallbacks on core learner/teacher paths", "Done via seedFallbackEnabled() fail-closed", "LIVE"),
    ("P1", "Schema-hide 118 shell HTML routes", "415 HTTP combos vs 130 public ops", "LEGACY → HIDE"),
    ("P2", "AI Author call /ai/author; gap use difference-plan body", "Author + gap LIVE", "LIVE"),
    ("P2", "Refresh FRONTEND_FEATURE_COVERAGE.md", "Stale optimistic audit", "STALE → accurate"),
]

SUMMARY_BY_DOMAIN = [
    "Platform",
    "Learner",
    "Teacher",
    "Institute",
    "Backend/UI gap",
    "Integrations",
    "Lego",
    "Hygiene",
    "Docs",
]

STATUS_FILL = {
    "LIVE": "C6EFCE",
    "PARTIAL": "FFEB9C",
    "MOCK": "FFC7CE",
    "MISSING": "FF6B6B",
    "CONTRACT": "BDD7EE",
    "STALE": "F4B183",
    "KEEP": "C6EFCE",
    "HIDE": "D9D9D9",
}


def style_header(ws, ncols: int) -> None:
    fill = PatternFill("solid", fgColor="1F4E79")
    font = Font(color="FFFFFF", bold=True)
    thin = Border(
        left=Side(style="thin", color="D9D9D9"),
        right=Side(style="thin", color="D9D9D9"),
        top=Side(style="thin", color="D9D9D9"),
        bottom=Side(style="thin", color="D9D9D9"),
    )
    for c in range(1, ncols + 1):
        cell = ws.cell(1, c)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = thin
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def autosize(ws, max_width: int = 56) -> None:
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        width = 10
        for cell in col:
            if cell.value is None:
                continue
            width = max(width, min(max_width, len(str(cell.value)) + 2))
        ws.column_dimensions[letter].width = width


def apply_status_colors(ws, status_col: int, start_row: int = 2) -> None:
    thin = Border(
        left=Side(style="thin", color="D9D9D9"),
        right=Side(style="thin", color="D9D9D9"),
        top=Side(style="thin", color="D9D9D9"),
        bottom=Side(style="thin", color="D9D9D9"),
    )
    for row in range(start_row, ws.max_row + 1):
        for c in range(1, ws.max_column + 1):
            cell = ws.cell(row, c)
            cell.border = thin
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        status = ws.cell(row, status_col).value
        if status in STATUS_FILL:
            ws.cell(row, status_col).fill = PatternFill("solid", fgColor=STATUS_FILL[status])


def main() -> None:
    wb = Workbook()

    # --- Summary ---
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = "EdVidura — Requirements vs Finished"
    ws["A1"].font = Font(bold=True, size=16, color="1F4E79")
    ws["A2"] = f"Generated {date.today().isoformat()} · branch feature/scenario-welding-auto-journey"
    ws["A3"] = (
        "Status legend: LIVE = primary API path; PARTIAL = API + mock fallback; "
        "MOCK = local/hardcoded; MISSING = required but no UI; CONTRACT = keep for protocol "
        "(finished for server, N/A for React); STALE = docs wrong."
    )
    ws["A3"].alignment = Alignment(wrap_text=True)
    ws.merge_cells("A3:F3")
    ws.row_dimensions[3].height = 48

    headers = ["Domain", "Requirements", "LIVE", "PARTIAL", "MOCK", "MISSING", "CONTRACT/STALE", "Avg Finished %"]
    for i, h in enumerate(headers, 1):
        ws.cell(5, i, h)
    style_header(ws, len(headers))
    # restyle after writing into row 5 as header visually — rebuild cleanly
    # Move summary table to start at row 5 with proper header styling

    # Clear mistaken double header approach: rewrite summary table at row 5
    for col in range(1, 9):
        ws.cell(5, col).fill = PatternFill("solid", fgColor="1F4E79")
        ws.cell(5, col).font = Font(color="FFFFFF", bold=True)

    domain_stats: dict[str, dict[str, float | int]] = {}
    for domain, *_rest, status, finished, _notes in PRODUCT_ROWS:
        d = domain_stats.setdefault(
            domain,
            {"n": 0, "LIVE": 0, "PARTIAL": 0, "MOCK": 0, "MISSING": 0, "OTHER": 0, "sum": 0.0},
        )
        d["n"] = int(d["n"]) + 1
        d["sum"] = float(d["sum"]) + finished
        if status in ("LIVE", "PARTIAL", "MOCK", "MISSING"):
            d[status] = int(d[status]) + 1
        else:
            d["OTHER"] = int(d["OTHER"]) + 1

    r = 6
    for domain in SUMMARY_BY_DOMAIN:
        d = domain_stats[domain]
        n = int(d["n"])
        ws.cell(r, 1, domain)
        ws.cell(r, 2, n)
        ws.cell(r, 3, int(d["LIVE"]))
        ws.cell(r, 4, int(d["PARTIAL"]))
        ws.cell(r, 5, int(d["MOCK"]))
        ws.cell(r, 6, int(d["MISSING"]))
        ws.cell(r, 7, int(d["OTHER"]))
        ws.cell(r, 8, round(float(d["sum"]) / n, 1))
        r += 1

    total_n = len(PRODUCT_ROWS)
    total_sum = sum(row[5] for row in PRODUCT_ROWS)
    ws.cell(r, 1, "TOTAL")
    ws.cell(r, 1).font = Font(bold=True)
    ws.cell(r, 2, total_n)
    for col, key in enumerate(("LIVE", "PARTIAL", "MOCK", "MISSING"), 3):
        ws.cell(r, col, sum(1 for row in PRODUCT_ROWS if row[4] == key))
    ws.cell(r, 7, sum(1 for row in PRODUCT_ROWS if row[4] not in ("LIVE", "PARTIAL", "MOCK", "MISSING")))
    ws.cell(r, 8, round(total_sum / total_n, 1))
    ws.cell(r, 8).font = Font(bold=True)

    ws["A14"] = "Headline counts (server surface)"
    ws["A14"].font = Font(bold=True, color="1F4E79")
    metrics = [
        ("Live HTTP method/path combos", 415),
        ("Public OpenAPI operations", 130),
        ("Legacy shell HTML routes", 118),
        ("React route files", 62),
        ("Nav destinations (approx)", 35),
        ("OpenAPI ops with React callers", 84),
        ("OpenAPI ops test-only", 22),
        ("OpenAPI ops contract-only", 24),
        ("Lego ops with FE callers", "52 / 65"),
    ]
    ws["A15"] = "Metric"
    ws["B15"] = "Value"
    ws["A15"].fill = PatternFill("solid", fgColor="1F4E79")
    ws["B15"].fill = PatternFill("solid", fgColor="1F4E79")
    ws["A15"].font = Font(color="FFFFFF", bold=True)
    ws["B15"].font = Font(color="FFFFFF", bold=True)
    for i, (k, v) in enumerate(metrics, 16):
        ws.cell(i, 1, k)
        ws.cell(i, 2, v)

    ws["A26"] = "Overall finished score (simple average of requirement Finished %)"
    ws["B26"] = round(total_sum / total_n, 1)
    ws["B26"].font = Font(bold=True, size=14, color="1F4E79")
    ws["C26"] = "%"

    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 14
    for col in range(3, 9):
        ws.column_dimensions[get_column_letter(col)].width = 14

    # --- Requirements ---
    ws2 = wb.create_sheet("Requirements vs Finished")
    headers2 = [
        "Domain",
        "Requirement / Capability",
        "Required by",
        "Surface / Evidence",
        "Status",
        "Finished %",
        "Notes",
    ]
    ws2.append(headers2)
    for row in PRODUCT_ROWS:
        ws2.append(list(row))
    style_header(ws2, len(headers2))
    apply_status_colors(ws2, 5)
    autosize(ws2)
    ws2.column_dimensions["B"].width = 48
    ws2.column_dimensions["D"].width = 42
    ws2.column_dimensions["G"].width = 48

    # --- Priority ---
    ws3 = wb.create_sheet("Priority Gaps")
    headers3 = ["Priority", "Gap", "Why it matters", "Target transition"]
    ws3.append(headers3)
    for row in PRIORITY:
        ws3.append(list(row))
    style_header(ws3, len(headers3))
    apply_status_colors(ws3, 1)
    # color P0/P1/P2 manually
    for row in range(2, ws3.max_row + 1):
        p = ws3.cell(row, 1).value
        color = {"P0": "FF6B6B", "P1": "FFEB9C", "P2": "BDD7EE"}.get(str(p), "FFFFFF")
        ws3.cell(row, 1).fill = PatternFill("solid", fgColor=color)
    autosize(ws3)
    ws3.column_dimensions["B"].width = 48
    ws3.column_dimensions["C"].width = 48

    # --- API families ---
    ws4 = wb.create_sheet("API Families")
    headers4 = ["Family", "Classification", "Scale", "Callers / role", "Action", "Notes"]
    ws4.append(headers4)
    for row in API_SHEET:
        ws4.append(list(row))
    style_header(ws4, len(headers4))
    apply_status_colors(ws4, 5)
    autosize(ws4)
    ws4.column_dimensions["A"].width = 36
    ws4.column_dimensions["F"].width = 42

    # --- Legend ---
    ws5 = wb.create_sheet("Legend")
    ws5.append(["Status", "Meaning", "Finished % guidance"])
    legend = [
        ("LIVE", "Primary path uses real API; mock only for edge UX", "85–100"),
        ("PARTIAL", "API preferred but typed mock/seed fallbacks remain", "40–84"),
        ("MOCK", "Screen/nav exists; data/actions local or hardcoded", "1–39"),
        ("MISSING", "Required by docs/modules/API; no real React workflow", "0"),
        ("CONTRACT", "Server/protocol required; React N/A — keep mounted", "100 (server)"),
        ("STALE", "Documentation claims finished but code contradicts", "docs only"),
        ("KEEP", "Do not remove without consumer/protocol proof", "n/a"),
        ("HIDE", "Prefer schema-hide / unmount later; not product contract", "n/a"),
    ]
    for row in legend:
        ws5.append(list(row))
    style_header(ws5, 3)
    apply_status_colors(ws5, 1)
    autosize(ws5)
    ws5["A12"] = "Sources"
    ws5["A12"].font = Font(bold=True)
    ws5["A13"] = "docs/MODULES.md, MOBILE_API.md, API_STRUCTURE.md, nav.ts, OpenAPI, live FastAPI inventory, frontend-react callers, audit canvas app-vs-required-audit.canvas.tsx"
    ws5.merge_cells("A13:C13")
    ws5["A13"].alignment = Alignment(wrap_text=True)
    ws5.row_dimensions[13].height = 40

    OUT.parent.mkdir(parents=True, exist_ok=True)
    target = OUT
    try:
        wb.save(target)
    except PermissionError:
        target = OUT_FALLBACK
        wb.save(target)
        print(f"Primary workbook locked; wrote {target.resolve()}")
    else:
        print(f"Wrote {target.resolve()}")
    print(f"Requirements: {total_n}; overall avg finished %: {round(total_sum / total_n, 1)}")


if __name__ == "__main__":
    main()
