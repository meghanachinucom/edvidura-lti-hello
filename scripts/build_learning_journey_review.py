"""Clear + professional review of the Welding/Automotive learner journey."""
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "learning_journey_review"
DOCX = OUT_DIR / "Pavan_Views_Learning_Journey.docx"
PDF = OUT_DIR / "Pavan_Views_Learning_Journey.pdf"
EN = "Calibri"


def font(run, size=11, bold=False, color=None):
    run.font.name = EN
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rFonts.set(qn(k), EN)
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def para(doc, text, *, bold=False, size=11, after=8, color=None, center=False):
    p = doc.add_paragraph()
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    font(r, size=size, bold=bold, color=color)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.15
    return p


def bullet(doc, text, *, bold_lead=None):
    p = doc.add_paragraph(style="List Bullet")
    if bold_lead:
        font(p.add_run(bold_lead), bold=True)
        font(p.add_run(text))
    else:
        font(p.add_run(text))
    p.paragraph_format.space_after = Pt(3)


def table(doc, headers, rows):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = "Table Grid"
    for i, h in enumerate(headers):
        cell = t.rows[0].cells[i].paragraphs[0]
        cell.text = ""
        font(cell.add_run(h), bold=True, size=10)
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = t.rows[ri + 1].cells[ci].paragraphs[0]
            cell.text = ""
            font(cell.add_run(val), size=10)
    doc.add_paragraph()


def build_docx():
    doc = Document()
    for s in doc.sections:
        s.top_margin = s.bottom_margin = Inches(0.85)
        s.left_margin = s.right_margin = Inches(0.95)

    para(doc, "EdVidura", bold=True, size=20, center=True, after=2)
    para(
        doc,
        "Review Notes — Welding & Automotive Learning Journey",
        bold=True,
        size=13,
        center=True,
        after=6,
    )
    para(
        doc,
        "Prepared by Pavan  ·  28 November 2026",
        size=10,
        center=True,
        color=RGBColor(0x47, 0x55, 0x69),
        after=14,
    )

    table(
        doc,
        ["Item", "Summary"],
        [
            ["Recommendation", "Approve direction; deliver in phases (v1 → v2 → v3)"],
            ["Main risk", "External AI / Real Skill / VR interfaces not yet confirmed"],
            ["Platform fit", "EdVidura can be the hub; evidence loop is mostly new work"],
        ],
    )

    doc.add_heading("1. Purpose of these notes", level=1)
    para(
        doc,
        "These notes record my review of the welding and automotive learner-journey "
        "requirements. The goal is to state what works, what needs care, where EdVidura "
        "stands today, and how we should build and use the new AI equipment.",
    )

    doc.add_heading("2. The journey in plain terms", level=1)
    para(
        doc,
        "Both scenarios follow the same loop. Only the evidence and the AI tool change.",
    )
    bullet(doc, "Learn theory and safety")
    bullet(doc, "Practise at the bench or on a vehicle")
    bullet(doc, "Submit evidence — weld photo, or procedure video")
    bullet(doc, "AI returns a suggestion")
    bullet(doc, "Instructor reviews and decides")
    bullet(doc, "Student receives matched short videos and optional VR practice")
    bullet(doc, "Student practises again, then progresses toward certification readiness")
    para(
        doc,
        "EdVidura should hold the single journey record. AI never issues a pass, level change, "
        "or readiness outcome on its own.",
        bold=True,
    )

    doc.add_heading("3. Overall assessment", level=1)
    para(
        doc,
        "The requirements are clear and product-ready in direction. Keeping the instructor "
        "in control is the correct design for safety-critical trades training.",
    )
    para(
        doc,
        "The main delivery issue is scope. Fifty-five requirements across evidence capture, "
        "two AI systems, instructor workflow, Real Skill, VR, progression, privacy, and "
        "pretend-student testing should not ship as one release. A phased plan is required. "
        "A non-VR path should also be planned for learners who cannot use VR (for example, cyber sickness).",
    )

    doc.add_heading("4. Strengths", level=1)
    bullet(doc, "One shared journey for both programmes reduces complexity.", bold_lead="Design. ")
    bullet(doc, "Hub model through EdVidura avoids fragile point-to-point links.", bold_lead="Architecture. ")
    bullet(doc, "AI suggests; instructor decides — no automatic pass.", bold_lead="Control. ")
    bullet(doc, "WeldIQ treated as a surface check only; automotive safety steps cannot auto-pass.", bold_lead="Safety. ")
    bullet(doc, "Common AI result format supports one instructor screen.", bold_lead="Usability. ")
    bullet(doc, "Pretend students can test routing before real cohorts.", bold_lead="Testability. ")
    bullet(doc, "Open dependencies are listed honestly.", bold_lead="Requirements quality. ")

    doc.add_heading("5. Concerns and recommended actions", level=1)
    table(
        doc,
        ["Concern", "Why it matters", "Recommended action"],
        [
            [
                "No non-VR path yet",
                "Some learners cannot or will not use VR",
                "Add videos + bench-only reinforce path; do not hard-require VR to progress",
            ],
            [
                "External interfaces unconfirmed",
                "Estimates and schedules will be wrong",
                "Short discovery spike for WeldIQ / walkthrough / Real Skill / VR before detailed build",
            ],
            [
                "Finding → content coverage may be incomplete",
                "Reinforce step fails if no video/VR exists",
                "SME/studio owns a content matrix as a release dependency",
            ],
            [
                "Large pretend-run decision load",
                "Expert fatigue; weak early signal",
                "Start smaller than ~100 new decisions; tune after a timed pilot",
            ],
            [
                "Learner media is personal data",
                "Compliance risk before real recording",
                "Confirm consent and retention before any live capture",
            ],
            [
                "Defaults in braces still open",
                "Acceptance criteria stay fuzzy",
                "Confirm v1 defaults with instructors in one short workshop",
            ],
        ],
    )

    doc.add_heading("6. Current EdVidura readiness", level=1)
    para(
        doc,
        "EdVidura already supports classroom learning and personalization. "
        "The industry evidence loop in this specification is largely new.",
    )
    table(
        doc,
        ["Capability", "Status", "Comment"],
        [
            ["Learn / practise / quiz", "Available", "Core path exists"],
            ["Skills, gap plans, personal learning plan", "Available", "Strong reuse for targeting"],
            ["In-platform micro-learning", "Available", "Not the same as Real Skill"],
            ["xAPI / activity signals", "Available", "Useful activity trail"],
            ["Photo / video practice evidence", "Not available", "Needed for the new loop"],
            ["WeldIQ / walkthrough adapters", "Not available", "Scenario AI not wired"],
            ["Instructor evidence decision queue", "Not available", "Essay-style review only today"],
            ["Real Skill integration", "Not available", "Named in requirements only"],
            ["VR closed loop in this journey", "Partial", "Catalog/stubs; not complete"],
            ["Levels + readiness report", "Partial", "Passport-style pieces only"],
            ["Pretend / sim learners", "Specified only", "Not implemented yet"],
        ],
    )

    doc.add_heading("7. Delivery plan", level=1)
    para(doc, "Recommended releases:")

    doc.add_heading("7.1 Release summary", level=2)
    table(
        doc,
        ["Release", "Objective", "Includes", "Defer"],
        [
            [
                "v1 — Evidence MVP",
                "Prove hub + instructor control on one scenario",
                "Journey record; evidence upload; one AI adapter; instructor decision; non-certificate readiness wording",
                "Second scenario; Real Skill; full VR; pretend students",
            ],
            [
                "v2 — Closed reinforce",
                "Complete remediation and testability",
                "Second scenario; Real Skill; VR results; non-VR path; pretend students",
                "Full content for every finding type",
            ],
            [
                "v3 — Pilot harden",
                "Ready for a real pilot cohort",
                "Full content map; AI vs instructor reporting; readiness polish; local GPU inference where useful",
                "Replacing the certifying body’s exam",
            ],
        ],
    )

    doc.add_heading("7.2 Build sequence", level=2)
    para(doc, "Workstreams:", bold=True, after=4)
    table(
        doc,
        ["Stream", "Focus"],
        [
            ["A — Hub / journey", "Journey record, uploads, instructor queue, progression"],
            ["B — AI adapters", "Common evaluation format; WeldIQ and/or walkthrough link"],
            ["C — Content / VR / Real Skill", "Playlists, VR results, non-VR alternate path"],
            ["D — Pretend learners", "After v1 decision path exists; sim-marked test runs"],
        ],
    )

    para(doc, "Phase 0 — Discovery (before AI coding)", bold=True, after=4)
    bullet(doc, "Choose v1 scenario (welding first if WeldIQ API is ready)")
    bullet(doc, "Capture a sample AI response payload and auth method")
    bullet(doc, "Confirm consent / retention for learner media")
    bullet(doc, "Approve a starter finding → skill → video map")
    bullet(doc, "Freeze v1 defaults (pass count, stall alert)")

    para(doc, "Phase 1 — Build v1", bold=True, after=4)
    bullet(doc, "Journey record and instructor history view")
    bullet(doc, "Evidence upload with basic quality checks")
    bullet(doc, "Common AI result display on one instructor screen")
    bullet(doc, "One AI adapter (live or controlled stub)")
    bullet(doc, "Instructor accept / edit / reject / reinforce decision")
    bullet(doc, "Simple next-step plan (in-platform micro-learning acceptable for v1)")
    bullet(doc, "Staging acceptance checks for the chosen scenario")

    para(doc, "Phase 2 — Build v2", bold=True, after=4)
    bullet(doc, "Second scenario adapter")
    bullet(doc, "Real Skill playlist and completion events")
    bullet(doc, "VR exercise results per skill")
    bullet(doc, "Non-VR reinforce path")
    bullet(doc, "Pretend-student runs with isolated records")

    para(doc, "Phase 3 — Build v3", bold=True, after=4)
    bullet(doc, "Complete content coverage for finding types")
    bullet(doc, "Instructor vs AI agreement reporting")
    bullet(doc, "Stall alerts and readiness report polish")
    bullet(doc, "Optional local GPU inference path")

    para(doc, "Sequencing rules:", bold=True, after=4)
    bullet(doc, "Do not code the AI adapter until a sample response exists")
    bullet(doc, "Do not run pretend students until the instructor decision screen exists")
    bullet(doc, "Reuse existing EdVidura modules where possible (skills, plans, micro-learning, xAPI)")

    doc.add_heading("8. AI equipment — assessment and use", level=1)
    para(
        doc,
        "The proposed hardware is appropriate for development and local AI work. "
        "It improves speed for vision/inference experiments and gives the team dedicated seats. "
        "It does not replace product work on the journey record, instructor decision path, "
        "or confirmed external APIs.",
    )
    table(
        doc,
        ["Equipment", "Recommended role", "Rationale"],
        [
            [
                "NVIDIA A6000 96 GB",
                "Primary AI / vision worker",
                "Highest memory for local models, WeldIQ-class experiments, and batch evaluation tests",
            ],
            [
                "NVIDIA A5000 48 GB",
                "Secondary model environment",
                "Supports parallel development while A6000 runs longer jobs",
            ],
            [
                "NVIDIA Digits Spark",
                "Edge / lightweight demos",
                "Useful after the hub loop works; not the main build dependency",
            ],
            [
                "Microsoft Surface Spark Dev Box ×3",
                "Three engineering seats",
                "Align to streams A/B/C: hub, AI adapter, content/VR/Real Skill",
            ],
        ],
    )
    para(doc, "Practical setup guidance:", bold=True, after=4)
    bullet(doc, "Assign the three Dev Boxes to the three build streams above")
    bullet(doc, "Treat A6000 as a shared AI service used by the team")
    bullet(doc, "Use A5000 for staging and alternate model trials")
    bullet(doc, "Introduce Digits Spark after v1 hub + instructor queue is stable")
    bullet(doc, "Do not delay v1 waiting for every GPU to be fully configured")
    para(
        doc,
        "Hardware success metric: faster, safer AI adapter development. "
        "Product success metric: one scenario running end-to-end with instructor control.",
        bold=True,
    )

    doc.add_heading("9. Recommendation", level=1)
    para(
        doc,
        "Approve the learning-journey requirements as the product baseline.",
        bold=True,
    )
    bullet(doc, "Start Increment v1 on one scenario after a short interface discovery")
    bullet(doc, "Track the concerns in Section 5 as explicit backlog risks")
    bullet(doc, "Schedule non-VR support and pretend students in v2")
    bullet(doc, "Use the AI equipment to support adapters and load tests — not as a substitute for the teacher loop")

    doc.add_heading("10. Closing summary", level=1)
    para(
        doc,
        "This is a strong learning-journey design with the right human control model. "
        "EdVidura is ready as the hub for learn, practise, and personal plans. "
        "The next major build is evidence → AI suggestion → instructor decision. "
        "Deliver that in phases, protect learners who cannot use VR, and use the new "
        "AI machines to accelerate development of the AI links — not to redefine the product.",
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(DOCX)
    (ROOT / "docs" / DOCX.name).write_bytes(DOCX.read_bytes())
    print(f"Wrote {DOCX}")


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("Cover", parent=styles["Title"], fontSize=17, alignment=TA_CENTER, spaceAfter=3))
    styles.add(ParagraphStyle("Sub", parent=styles["Normal"], fontSize=11, alignment=TA_CENTER, spaceAfter=3, leading=14))
    styles.add(
        ParagraphStyle(
            "Meta",
            parent=styles["Normal"],
            fontSize=9,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#475569"),
            spaceAfter=10,
        )
    )
    styles.add(ParagraphStyle("Body", parent=styles["Normal"], fontSize=9, leading=12, spaceAfter=5, alignment=TA_LEFT))
    styles.add(
        ParagraphStyle(
            "H",
            parent=styles["Heading1"],
            fontSize=11,
            spaceBefore=8,
            spaceAfter=4,
            textColor=colors.HexColor("#0F172A"),
        )
    )
    styles.add(ParagraphStyle("Cell", parent=styles["Normal"], fontSize=7.5, leading=9.5))
    return styles


def _tbl(headers, rows, styles, widths):
    data = [[Paragraph(h, styles["Cell"]) for h in headers]]
    for row in rows:
        data.append([Paragraph(c, styles["Cell"]) for c in row])
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#94A3B8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return t


def _bullets(items, styles):
    return ListFlowable(
        [ListItem(Paragraph(i, styles["Body"]), leftIndent=8) for i in items],
        bulletType="bullet",
    )


def build_pdf():
    styles = _styles()
    story = [
        Paragraph("EdVidura", styles["Cover"]),
        Paragraph("Review Notes — Welding &amp; Automotive Learning Journey", styles["Sub"]),
        Paragraph("Prepared by Pavan · 28 November 2026", styles["Meta"]),
        _tbl(
            ["Item", "Summary"],
            [
                ["Recommendation", "Approve direction; deliver in phases (v1 → v2 → v3)"],
                ["Main risk", "External AI / Real Skill / VR interfaces not yet confirmed"],
                ["Platform fit", "EdVidura can be the hub; evidence loop is mostly new work"],
            ],
            styles,
            [1.5 * inch, 5.1 * inch],
        ),
        Spacer(1, 6),
        Paragraph("1. Purpose of these notes", styles["H"]),
        Paragraph(
            "These notes record my review of the welding and automotive learner-journey requirements: "
            "what works, what needs care, where EdVidura stands, the build plan, and how to use the new AI equipment.",
            styles["Body"],
        ),
        Paragraph("2. The journey in plain terms", styles["H"]),
        Paragraph(
            "Learn → practise → submit photo/video → AI suggests → <b>instructor decides</b> → "
            "matched videos / optional VR → practise again → readiness for certification. "
            "EdVidura holds the journey record. AI never auto-passes.",
            styles["Body"],
        ),
        Paragraph("3. Overall assessment", styles["H"]),
        Paragraph(
            "Direction is strong and instructor control is correct. Scope is too large for one release; "
            "phase delivery. Plan a non-VR path for cyber sickness / VR intolerance.",
            styles["Body"],
        ),
        Paragraph("4. Strengths", styles["H"]),
        _bullets(
            [
                "<b>Design.</b> Shared journey for both programmes.",
                "<b>Architecture.</b> EdVidura as hub.",
                "<b>Control.</b> AI suggests; instructor decides.",
                "<b>Safety.</b> Surface-only WeldIQ; no auto-pass on safety steps.",
                "<b>Testability.</b> Pretend students after the decision path exists.",
            ],
            styles,
        ),
        Paragraph("5. Concerns and actions", styles["H"]),
        _tbl(
            ["Concern", "Action"],
            [
                ["No non-VR path", "Add videos + bench-only option"],
                ["APIs unconfirmed", "Interface discovery before detailed build"],
                ["Content gaps", "SME/studio content matrix"],
                ["Heavy pretend-run load", "Start smaller; retune after pilot"],
                ["Media privacy", "Consent/retention before live capture"],
                ["Open defaults", "Confirm v1 defaults with instructors"],
            ],
            styles,
            [2.4 * inch, 4.2 * inch],
        ),
        Paragraph("6. Current EdVidura readiness", styles["H"]),
        _tbl(
            ["Capability", "Status"],
            [
                ["Learn / practise / plans / micro-learning / xAPI", "Available"],
                ["Photo/video evidence + WeldIQ/walkthrough + instructor queue", "Not available"],
                ["Real Skill / full VR loop / full readiness", "Partial or missing"],
                ["Pretend learners", "Specified only"],
            ],
            styles,
            [4.4 * inch, 2.2 * inch],
        ),
        Paragraph("7. Delivery plan", styles["H"]),
        Paragraph(
            "<b>v1:</b> one scenario — journey, evidence, one AI, instructor decision.<br/>"
            "<b>v2:</b> second scenario, Real Skill, VR, non-VR path, pretend students.<br/>"
            "<b>v3:</b> full content map, agreement reporting, readiness polish, GPU inference where useful.",
            styles["Body"],
        ),
        Paragraph(
            "<b>Build order:</b> Discovery (sample AI payload, consent, defaults) → "
            "Hub + instructor queue → one AI adapter → reinforce integrations → pretend students. "
            "Reuse skills, plans, micro-learning, xAPI.",
            styles["Body"],
        ),
        Paragraph("8. AI equipment", styles["H"]),
        _tbl(
            ["Equipment", "Role"],
            [
                ["A6000 96 GB", "Primary AI / vision worker"],
                ["A5000 48 GB", "Secondary models / staging"],
                ["Digits Spark", "Edge / light demos after v1"],
                ["Surface Spark ×3", "Seats for hub, AI, content/VR streams"],
            ],
            styles,
            [2.2 * inch, 4.4 * inch],
        ),
        Spacer(1, 4),
        Paragraph(
            "Use hardware to accelerate AI adapters and demos. Do not delay v1 for full GPU setup. "
            "Product success remains: one scenario end-to-end with instructor control.",
            styles["Body"],
        ),
        Paragraph("9. Recommendation", styles["H"]),
        Paragraph(
            "<b>Approve</b> as product baseline. Start <b>v1</b> after interface discovery. "
            "Track Section 5 risks. Place non-VR and pretend students in <b>v2</b>. "
            "Use AI equipment to support — not replace — the teacher loop.",
            styles["Body"],
        ),
        Paragraph("10. Closing summary", styles["H"]),
        Paragraph(
            "Strong journey design with the right human control model. EdVidura is ready as the "
            "learn/practise/plan hub. Next build is evidence → AI suggestion → instructor decision, "
            "delivered in phases, with VR-optional support and hardware used for AI development speed.",
            styles["Body"],
        ),
    ]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(
        str(PDF),
        pagesize=LETTER,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title="Review Notes — Learning Journey",
        author="Pavan",
    ).build(story)
    (ROOT / "docs" / PDF.name).write_bytes(PDF.read_bytes())
    print(f"Wrote {PDF}")


if __name__ == "__main__":
    build_docx()
    build_pdf()
