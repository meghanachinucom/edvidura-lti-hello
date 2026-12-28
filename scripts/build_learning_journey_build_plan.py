"""Clean, visual build plan for the learning journey."""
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
from reportlab.platypus import Image as RLImage, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from learning_journey_plan_diagrams import generate_all

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "learning_journey_review"
DOCX = OUT_DIR / "EdVidura_Learning_Journey_Build_Plan.docx"
PDF = OUT_DIR / "EdVidura_Learning_Journey_Build_Plan.pdf"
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
    p.paragraph_format.line_spacing = 1.2


def bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    font(p.add_run(text))
    p.paragraph_format.space_after = Pt(4)


def add_image(doc, path: Path, width=6.3):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Inches(width))
    p.paragraph_format.space_after = Pt(10)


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


def build_docx(diagrams: dict[str, Path]):
    doc = Document()
    for s in doc.sections:
        s.top_margin = Inches(0.85)
        s.bottom_margin = Inches(0.85)
        s.left_margin = Inches(0.95)
        s.right_margin = Inches(0.95)

    # Cover
    para(doc, "EdVidura", bold=True, size=26, center=True, after=4)
    para(doc, "Learning Journey Build Plan", bold=True, size=16, center=True, after=4)
    para(
        doc,
        "Welding & Automotive  ·  Clear steps from plan to product",
        size=11,
        center=True,
        color=RGBColor(0x47, 0x55, 0x69),
        after=6,
    )
    para(doc, "28 November 2026", size=10, center=True, color=RGBColor(0x64, 0x74, 0x8B), after=16)

    # Big idea
    doc.add_heading("1. Big idea", level=1)
    para(
        doc,
        "We already have EdVidura for learning and practise. "
        "Now we will add: upload work → AI suggestion → teacher decision → help.",
    )
    add_image(doc, diagrams["plan_01_relation.png"])
    para(
        doc,
        "Journey document = the lesson plan.   EdVidura = the app.   AI machines = help check photos/videos.",
        bold=True,
        center=True,
        size=10,
        color=RGBColor(0x47, 0x55, 0x69),
    )

    # Loop
    doc.add_heading("2. What students will do", level=1)
    add_image(doc, diagrams["plan_02_loop.png"], width=6.5)
    para(doc, "Rule that never changes: AI suggests. Teacher decides. AI never passes a student alone.", bold=True)

    # Versions visual
    doc.add_heading("3. Three versions (do not build all at once)", level=1)
    add_image(doc, diagrams["plan_03_versions.png"])

    # Team
    doc.add_heading("4. Who builds what", level=1)
    add_image(doc, diagrams["plan_05_team.png"])
    para(doc, "GPUs (A6000 / A5000) help the AI connection team check photos and videos quickly.")

    # Timeline
    doc.add_heading("5. Build order", level=1)
    add_image(doc, diagrams["plan_04_timeline.png"])

    doc.add_heading("Step 0 — Prepare", level=2)
    para(doc, "Finish these before coding the AI link.")
    bullet(doc, "Choose first course type (welding if WeldIQ is ready)")
    bullet(doc, "Get one sample AI result (so we know what fields come back)")
    bullet(doc, "Agree photo/video privacy rules")
    bullet(doc, "Make a short list: AI finding → skill → help video")
    bullet(doc, "Agree simple v1 rules (how many passes, stall days)")

    doc.add_heading("Step 1 — Build v1 (first working loop)", level=2)
    para(doc, "Goal: one course type works end to end.")
    table(
        doc,
        ["Build", "Done when"],
        [
            ["Student history record", "Teacher sees full history on one screen"],
            ["Upload photo or video", "Bad uploads are stopped early"],
            ["Show AI suggestion to teacher", "Findings appear next to the work"],
            ["Connect one AI tool", "Result returns into EdVidura"],
            ["Teacher decide buttons", "No student message without teacher action"],
            ["Simple next-help steps", "Student sees what to do next"],
            ["Staging test", "Happy path works"],
        ],
    )
    para(doc, "Not in v1: second course type, Real Skill, full VR, fake students.", size=10, color=RGBColor(0x64, 0x74, 0x8B))

    doc.add_heading("Step 2 — Build v2 (help loop)", level=2)
    bullet(doc, "Add the second course type")
    bullet(doc, "Connect help videos (Real Skill) and VR results")
    bullet(doc, "Add skip-VR path for cyber sickness / no headset")
    bullet(doc, "Add fake students to test the teacher queue")
    para(doc, "Done when: help works without forcing VR, and fake tests stay separate from real students.")

    doc.add_heading("Step 3 — Build v3 (pilot ready)", level=2)
    bullet(doc, "Fill missing help videos for each finding type")
    bullet(doc, "Show how often teachers agree with AI")
    bullet(doc, "Polish alerts and readiness report (still not a certificate)")
    bullet(doc, "Use local GPUs for AI if it helps speed or cost")

    # Calendar
    doc.add_heading("6. Suggested timeline", level=1)
    table(
        doc,
        ["When", "Focus", "Exit"],
        [
            ["Week 1", "Prepare + assign machines", "Course type chosen; sample AI requested"],
            ["Weeks 2–3", "Student record, upload, teacher screen", "Screens visible on staging"],
            ["Weeks 3–5", "AI connection on GPUs", "Teacher sees AI suggestion"],
            ["Weeks 5–6", "Next-help + v1 test", "v1 happy path passes"],
            ["After v1", "v2 then v3", "Help loop, then pilot polish"],
        ],
    )

    # Equipment
    doc.add_heading("7. Equipment — real use", level=1)
    table(
        doc,
        ["Machine", "Use now", "Use later"],
        [
            ["A6000 96 GB", "Main AI photo/video checks while building", "Live AI scoring worker"],
            ["A5000 48 GB", "Second AI / testing environment", "Backup AI worker"],
            ["Digits Spark", "Wait until v1 works", "Small classroom demos"],
            ["Dev Box ×3", "Build app / AI link / help content", "Ongoing product work"],
        ],
    )
    para(
        doc,
        "Start the app and teacher screen first. Bring the big GPU in when connecting AI. Machines help speed — they do not replace the teacher.",
        bold=True,
    )

    # Rules
    doc.add_heading("8. Must-follow rules", level=1)
    bullet(doc, "Sample AI result before building the AI link")
    bullet(doc, "Teacher decide screen before fake students")
    bullet(doc, "Reuse EdVidura learn / practise / plans / short videos")
    bullet(doc, "Do not wait for every GPU before starting v1")
    bullet(doc, "Do not hard-require VR")

    # Start
    doc.add_heading("9. Start this week", level=1)
    bullet(doc, "Confirm this phased plan")
    bullet(doc, "Choose v1 course type")
    bullet(doc, "Ask for a sample AI result")
    bullet(doc, "Assign the 3 Dev Boxes (app / AI / content)")
    bullet(doc, "Begin student record + upload + teacher screen")

    # Bottom
    doc.add_heading("10. Bottom line", level=1)
    para(
        doc,
        "v1 = upload + AI suggest + teacher decide.  "
        "v2 = help videos/VR + skip-VR + fake tests.  "
        "v3 = pilot polish.  "
        "EdVidura runs the journey. GPUs check the work. Teachers stay in charge.",
        bold=True,
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(DOCX)
    (ROOT / "docs" / DOCX.name).write_bytes(DOCX.read_bytes())
    print(f"Wrote {DOCX}")


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("Cover", parent=styles["Title"], fontSize=20, alignment=TA_CENTER, spaceAfter=4))
    styles.add(ParagraphStyle("Sub", parent=styles["Normal"], fontSize=12, alignment=TA_CENTER, spaceAfter=2))
    styles.add(
        ParagraphStyle(
            "Meta",
            parent=styles["Normal"],
            fontSize=9,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#64748B"),
            spaceAfter=12,
        )
    )
    styles.add(ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.5, leading=12.5, spaceAfter=6, alignment=TA_LEFT))
    styles.add(
        ParagraphStyle(
            "H",
            parent=styles["Heading1"],
            fontSize=12,
            spaceBefore=10,
            spaceAfter=5,
            textColor=colors.HexColor("#0F172A"),
        )
    )
    styles.add(ParagraphStyle("Cell", parent=styles["Normal"], fontSize=8, leading=10))
    return styles


def _img(path: Path, width=6.3 * inch):
    from PIL import Image as PILImage

    with PILImage.open(path) as im:
        w, h = im.size
    return RLImage(str(path), width=width, height=width * (h / w))


def _tbl(headers, rows, styles, widths):
    data = [[Paragraph(h, styles["Cell"]) for h in headers]]
    for row in rows:
        data.append([Paragraph(c, styles["Cell"]) for c in row])
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2FF")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


def _bullets(items, styles):
    return ListFlowable(
        [ListItem(Paragraph(i, styles["Body"]), leftIndent=8) for i in items],
        bulletType="bullet",
    )


def build_pdf(diagrams: dict[str, Path]):
    styles = _styles()
    story = [
        Paragraph("EdVidura", styles["Cover"]),
        Paragraph("Learning Journey Build Plan", styles["Sub"]),
        Paragraph("Welding &amp; Automotive · Clear steps from plan to product · 28 Nov 2026", styles["Meta"]),
        Paragraph("1. Big idea", styles["H"]),
        Paragraph(
            "EdVidura already supports learn and practise. "
            "We will add: <b>upload → AI suggestion → teacher decision → help</b>.",
            styles["Body"],
        ),
        _img(diagrams["plan_01_relation.png"]),
        Spacer(1, 6),
        Paragraph("2. Student loop", styles["H"]),
        _img(diagrams["plan_02_loop.png"], 6.5 * inch),
        Paragraph("<b>AI suggests. Teacher decides. AI never passes a student alone.</b>", styles["Body"]),
        Paragraph("3. Three versions", styles["H"]),
        _img(diagrams["plan_03_versions.png"]),
        Paragraph("4. Who builds what", styles["H"]),
        _img(diagrams["plan_05_team.png"]),
        Paragraph("5. Build order", styles["H"]),
        _img(diagrams["plan_04_timeline.png"]),
        Paragraph(
            "<b>Step 0:</b> choose course · sample AI result · privacy · finding→video list · v1 rules.<br/>"
            "<b>Step 1 (v1):</b> record · upload · AI on teacher screen · decide · next help · staging test.<br/>"
            "<b>Step 2 (v2):</b> second course · Real Skill/VR · skip-VR · fake students.<br/>"
            "<b>Step 3 (v3):</b> full content · agreement report · readiness polish · GPU AI if useful.",
            styles["Body"],
        ),
        Paragraph("6. Timeline", styles["H"]),
        _tbl(
            ["When", "Focus", "Exit"],
            [
                ["Week 1", "Prepare + assign machines", "Course chosen; AI sample requested"],
                ["Weeks 2–3", "Record, upload, teacher screen", "Screens on staging"],
                ["Weeks 3–5", "AI on GPUs", "Teacher sees suggestion"],
                ["Weeks 5–6", "Help stub + v1 test", "v1 happy path passes"],
                ["After v1", "v2 then v3", "Help loop → pilot polish"],
            ],
            styles,
            [1.1 * inch, 2.6 * inch, 2.9 * inch],
        ),
        Spacer(1, 6),
        Paragraph("7. Equipment", styles["H"]),
        _tbl(
            ["Machine", "Use"],
            [
                ["A6000", "Main AI photo/video checks"],
                ["A5000", "Second AI / testing"],
                ["Digits Spark", "Small demos after v1"],
                ["Dev Box ×3", "App · AI · content seats"],
            ],
            styles,
            [1.8 * inch, 4.8 * inch],
        ),
        Spacer(1, 4),
        Paragraph(
            "Start app + teacher screen first. Use big GPU when connecting AI. Machines help speed — they do not replace the teacher.",
            styles["Body"],
        ),
        Paragraph("8. Start this week", styles["H"]),
        _bullets(
            [
                "Confirm this plan",
                "Choose v1 course type",
                "Request sample AI result",
                "Assign 3 Dev Boxes",
                "Begin student record + upload + teacher screen",
            ],
            styles,
        ),
        Spacer(1, 6),
        Paragraph(
            "<b>Bottom line:</b> v1 = upload + AI suggest + teacher decide. "
            "v2 = help + skip-VR + fake tests. v3 = pilot polish. Teachers stay in charge.",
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
        title="Learning Journey Build Plan",
        author="Pavan",
    ).build(story)
    (ROOT / "docs" / PDF.name).write_bytes(PDF.read_bytes())
    print(f"Wrote {PDF}")


def main():
    diagrams = generate_all()
    build_docx(diagrams)
    build_pdf(diagrams)


if __name__ == "__main__":
    main()
