"""Clean diagrams for the learning journey build plan."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "docs" / "learning_journey_review" / "assets"


def _font(size: int, bold: bool = False):
    cands = []
    if bold:
        cands += [r"C:\Windows\Fonts\seguisb.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
    cands += [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\calibri.ttf"]
    for p in cands:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _round(draw, box, fill, outline=None, radius=16, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _center(draw, box, lines, font, fill=(17, 24, 39), gap=5):
    x0, y0, x1, y1 = box
    widths, heights = [], []
    for line in lines:
        b = draw.textbbox((0, 0), line, font=font)
        widths.append(b[2] - b[0])
        heights.append(b[3] - b[1])
    total = sum(heights) + gap * max(0, len(lines) - 1)
    y = y0 + (y1 - y0 - total) // 2
    for i, line in enumerate(lines):
        x = x0 + (x1 - x0 - widths[i]) // 2
        draw.text((x, y), line, font=font, fill=fill)
        y += heights[i] + gap


def _arrow(draw, x1, y1, x2, y2, color=(100, 116, 139)):
    draw.line((x1, y1, x2, y2), fill=color, width=3)
    if x2 > x1:
        draw.polygon([(x2, y2), (x2 - 10, y2 - 6), (x2 - 10, y2 + 6)], fill=color)
    elif y2 > y1:
        draw.polygon([(x2, y2), (x2 - 6, y2 - 10), (x2 + 6, y2 - 10)], fill=color)


def diagram_relation() -> Path:
    w, h = 1400, 420
    img = Image.new("RGB", (w, h), (248, 250, 252))
    d = ImageDraw.Draw(img)
    title = _font(26, True)
    body = _font(18)
    d.text((40, 24), "How the pieces fit", font=title, fill=(15, 23, 42))

    _round(d, (40, 100, 420, 340), (255, 255, 255), (148, 163, 184), 18)
    _center(d, (50, 120, 410, 200), ["Journey document"], _font(20, True), (30, 41, 59))
    _center(d, (50, 210, 410, 320), ["The lesson plan", "what students should do"], body, (71, 85, 105), 8)

    _arrow(d, 440, 220, 520, 220, (79, 70, 229))

    _round(d, (540, 100, 920, 340), (238, 242, 255), (99, 102, 241), 18, 3)
    _center(d, (550, 120, 910, 200), ["EdVidura app"], _font(20, True), (49, 46, 129))
    _center(d, (550, 210, 910, 320), ["The software", "where the plan runs"], body, (67, 56, 202), 8)

    _arrow(d, 940, 220, 1020, 220, (22, 163, 74))

    _round(d, (1040, 100, 1360, 340), (220, 252, 231), (22, 163, 74), 18, 3)
    _center(d, (1050, 120, 1350, 200), ["AI machines"], _font(20, True), (21, 128, 61))
    _center(d, (1050, 210, 1350, 320), ["Help check", "photos / videos"], body, (22, 101, 52), 8)

    path = OUT / "plan_01_relation.png"
    img.save(path)
    return path


def diagram_loop() -> Path:
    w, h = 1500, 320
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((40, 18), "Student loop we will build", font=_font(24, True), fill=(15, 23, 42))
    steps = [
        ((219, 234, 254), "1. Learn"),
        ((254, 243, 199), "2. Practise"),
        ((254, 226, 226), "3. Upload"),
        ((237, 233, 254), "4. AI suggests"),
        ((220, 252, 231), "5. Teacher"),
        ((224, 242, 254), "6. Help"),
        ((241, 245, 249), "7. Again"),
    ]
    gap, bw = 18, 185
    for i, (color, label) in enumerate(steps):
        x0 = 40 + i * (bw + gap)
        _round(d, (x0, 90, x0 + bw, 260), color, (148, 163, 184), 14)
        _center(d, (x0, 90, x0 + bw, 260), [label], _font(18, True))
        if i < len(steps) - 1:
            _arrow(d, x0 + bw + 2, 175, x0 + bw + gap - 8, 175)
    path = OUT / "plan_02_loop.png"
    img.save(path)
    return path


def diagram_versions() -> Path:
    w, h = 1400, 520
    img = Image.new("RGB", (w, h), (248, 250, 252))
    d = ImageDraw.Draw(img)
    d.text((40, 20), "Three versions", font=_font(26, True), fill=(15, 23, 42))
    cards = [
        ((99, 102, 241), "v1", "Basic loop", ["One course type", "Upload work", "One AI check", "Teacher decides"]),
        ((14, 165, 233), "v2", "Help loop", ["Second course type", "Help videos / VR", "Skip-VR option", "Fake-student tests"]),
        ((22, 163, 74), "v3", "Pilot ready", ["Full help content", "Teacher vs AI report", "Readiness polish", "GPU AI if useful"]),
    ]
    for i, (color, ver, title, lines) in enumerate(cards):
        x0 = 40 + i * 450
        _round(d, (x0, 90, x0 + 420, 470), (255, 255, 255), color, 18, 4)
        d.rectangle((x0, 90, x0 + 420, 150), fill=color)
        _center(d, (x0, 90, x0 + 420, 150), [f"{ver}  ·  {title}"], _font(22, True), (255, 255, 255))
        y = 180
        for line in lines:
            d.text((x0 + 36, y), f"•  {line}", font=_font(18), fill=(51, 65, 85))
            y += 50
    path = OUT / "plan_03_versions.png"
    img.save(path)
    return path


def diagram_timeline() -> Path:
    w, h = 1400, 480
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((40, 20), "Build order", font=_font(26, True), fill=(15, 23, 42))
    phases = [
        ((241, 245, 249), "Step 0", "Prepare", "Choose course\nSample AI result\nPrivacy rules"),
        ((219, 234, 254), "Step 1", "Build v1", "Record + upload\nTeacher screen\nOne AI link"),
        ((254, 243, 199), "Step 2", "Build v2", "Help videos/VR\nSkip-VR\nFake students"),
        ((220, 252, 231), "Step 3", "Build v3", "Full content\nReports\nPilot polish"),
    ]
    for i, (fill, step, title, body) in enumerate(phases):
        y0 = 90 + i * 90
        _round(d, (40, y0, 220, y0 + 70), fill, (148, 163, 184), 12)
        _center(d, (40, y0, 220, y0 + 70), [step], _font(18, True))
        _round(d, (250, y0, 1360, y0 + 70), (248, 250, 252), (203, 213, 225), 12)
        d.text((280, y0 + 12), title, font=_font(18, True), fill=(15, 23, 42))
        d.text((480, y0 + 14), body.replace("\n", "   ·   "), font=_font(16), fill=(71, 85, 105))
        if i < 3:
            _arrow(d, 120, y0 + 72, 120, y0 + 88, (148, 163, 184))
    path = OUT / "plan_04_timeline.png"
    img.save(path)
    return path


def diagram_team() -> Path:
    w, h = 1400, 360
    img = Image.new("RGB", (w, h), (248, 250, 252))
    d = ImageDraw.Draw(img)
    d.text((40, 20), "Who builds what", font=_font(26, True), fill=(15, 23, 42))
    cards = [
        ((59, 130, 246), "Dev Box 1", "EdVidura app", "Student record\nUpload\nTeacher screen"),
        ((168, 85, 247), "Dev Box 2 + GPUs", "AI connection", "Photo / video check\nShow result to teacher"),
        ((234, 88, 12), "Dev Box 3", "Help content", "Videos · VR\nSkip-VR · Real Skill"),
    ]
    for i, (color, box, title, body) in enumerate(cards):
        x0 = 40 + i * 450
        _round(d, (x0, 90, x0 + 420, 320), (255, 255, 255), color, 18, 3)
        d.rectangle((x0, 90, x0 + 420, 130), fill=color)
        _center(d, (x0, 90, x0 + 420, 130), [box], _font(16, True), (255, 255, 255))
        _center(d, (x0, 145, x0 + 420, 200), [title], _font(20, True), color)
        _center(d, (x0 + 20, 210, x0 + 400, 300), body.split("\n"), _font(16), (51, 65, 85), 8)
    path = OUT / "plan_05_team.png"
    img.save(path)
    return path


def generate_all() -> dict[str, Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    paths = [
        diagram_relation(),
        diagram_loop(),
        diagram_versions(),
        diagram_timeline(),
        diagram_team(),
    ]
    return {p.name: p for p in paths}


if __name__ == "__main__":
    for p in generate_all().values():
        print(p)
