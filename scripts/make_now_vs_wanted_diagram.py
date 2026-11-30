"""Generate now vs wanted diagram for learning journey."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "docs" / "learning_journey_review" / "assets"


def font(size, bold=False):
    cands = []
    if bold:
        cands += [r"C:\Windows\Fonts\seguisb.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
    cands += [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    for p in cands:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def round_box(d, box, fill, outline=None, r=14, w=2):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=w)


def center(d, box, lines, f, fill=(17, 24, 39), gap=4):
    x0, y0, x1, y1 = box
    ws, hs = [], []
    for line in lines:
        b = d.textbbox((0, 0), line, font=f)
        ws.append(b[2] - b[0])
        hs.append(b[3] - b[1])
    total = sum(hs) + gap * max(0, len(lines) - 1)
    y = y0 + (y1 - y0 - total) // 2
    for i, line in enumerate(lines):
        x = x0 + (x1 - x0 - ws[i]) // 2
        d.text((x, y), line, font=f, fill=fill)
        y += hs[i] + gap


def arrow(d, x1, y1, x2, y2, color=(100, 116, 139)):
    d.line((x1, y1, x2, y2), fill=color, width=3)
    if x2 > x1:
        d.polygon([(x2, y2), (x2 - 9, y2 - 6), (x2 - 9, y2 + 6)], fill=color)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    w, h = 1500, 980
    img = Image.new("RGB", (w, h), (248, 250, 252))
    d = ImageDraw.Draw(img)
    d.text((40, 24), "EdVidura: Now vs What they want", font=font(28, True), fill=(15, 23, 42))

    # NOW
    round_box(d, (40, 90, 1460, 470), (255, 255, 255), (148, 163, 184), 18)
    d.rectangle((40, 90, 1460, 150), fill=(37, 99, 235))
    center(d, (40, 90, 1460, 150), ["NOW — what EdVidura already does"], font(22, True), (255, 255, 255))

    now_steps = [
        ((219, 234, 254), "Moodle", "LTI launch"),
        ((191, 219, 254), "EdVidura", "Hub app"),
        ((186, 230, 253), "Learn", "Lessons"),
        ((165, 243, 252), "Practise", "Quiz"),
        ((153, 246, 228), "Plan", "Skill gaps"),
        ((167, 243, 208), "Help", "Coach / micro"),
    ]
    for i, (c, t, s) in enumerate(now_steps):
        x0 = 70 + i * 230
        round_box(d, (x0, 190, x0 + 200, 340), c, (148, 163, 184), 14)
        center(d, (x0, 200, x0 + 200, 270), [t], font(18, True))
        center(d, (x0, 280, x0 + 200, 330), [s], font(14), (71, 85, 105))
        if i < len(now_steps) - 1:
            arrow(d, x0 + 205, 265, x0 + 225, 265, (37, 99, 235))

    d.text(
        (70, 370),
        "Built: classroom learning + personal plans + coach + activity trail",
        font=font(16),
        fill=(30, 64, 175),
    )
    d.text(
        (70, 410),
        "Not built yet: photo/video evidence  ·  WeldIQ / walkthrough AI  ·  teacher decide queue  ·  Real Skill / full VR loop",
        font=font(15),
        fill=(185, 28, 28),
    )

    # WANTED
    round_box(d, (40, 500, 1460, 940), (255, 255, 255), (22, 163, 74), 18, 3)
    d.rectangle((40, 500, 1460, 560), fill=(22, 163, 74))
    center(
        d,
        (40, 500, 1460, 560),
        ["THEY WANT — from the journey document"],
        font(22, True),
        (255, 255, 255),
    )

    want = [
        ((219, 234, 254), "1 Learn"),
        ((254, 243, 199), "2 Practise"),
        ((254, 226, 226), "3 Upload"),
        ((237, 233, 254), "4 AI suggests"),
        ((220, 252, 231), "5 Teacher"),
        ((224, 242, 254), "6 Help"),
        ((241, 245, 249), "7 Again"),
    ]
    for i, (c, t) in enumerate(want):
        x0 = 60 + i * 198
        round_box(d, (x0, 600, x0 + 175, 760), c, (148, 163, 184), 14)
        center(d, (x0, 600, x0 + 175, 760), [t], font(16, True))
        if i < len(want) - 1:
            arrow(d, x0 + 180, 680, x0 + 193, 680, (22, 163, 74))

    d.text((60, 790), "Welding: photo → WeldIQ (surface check only)", font=font(16), fill=(21, 128, 61))
    d.text((60, 825), "Automotive: video → walkthrough AI (steps / safety)", font=font(16), fill=(21, 128, 61))
    d.text(
        (60, 860),
        "EdVidura = hub. AI suggests. Instructor decides. Then Real Skill / VR help. Pretend students test the loop.",
        font=font(15),
        fill=(22, 101, 52),
    )
    d.text(
        (60, 900),
        "Gap to close: steps 3-6 are mostly new build on top of today's EdVidura.",
        font=font(15, True),
        fill=(15, 23, 42),
    )

    path = OUT / "now_vs_wanted.png"
    img.save(path)
    print(path)


if __name__ == "__main__":
    main()
