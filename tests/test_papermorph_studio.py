from app.modules.papermorph.service import StudioError, brief_from_pdf, brief_from_text, chapter_script, slug_for


def test_slug_uses_the_title():
    assert slug_for("Sound waves") == "sound-waves"


def test_script_names_the_three_points_and_the_check():
    html, narration = chapter_script(
        "Sound",
        ["Sound is a vibration.", "It travels through air.", "A higher pitch means a faster vibration."],
        prompt="What is sound?",
        choices=["A vibration", "A colour", "A magnet"],
        correct_index=0,
    )
    assert "Sound is a vibration." in html
    assert "What is sound?" in html
    assert "[[go]]" in narration["beats"]["s0"]
    assert "travels" in narration["beats"]["s1"]
    assert "Tap the line you just heard" not in html
    assert narration["beats"]["intro"].endswith("Sound.")
    assert narration["beats"]["q1"] == "Quick check."
    assert narration["voice"] == "en-IN-NeerjaNeural"


_HEAT = (
    "Heat\n"
    "Heat is energy moving from a warmer object to a cooler one. "
    "The warmer object loses energy as the cooler one gains it. "
    "Temperature tells how hot something is, not how much heat it holds. "
    "A metal spoon in hot soup soon feels warm at the handle. "
    "The spoon itself does not create any new heat. "
    "Heat keeps moving until both ends reach the same temperature."
)


def test_brief_uses_the_chapter_sentences():
    brief = brief_from_text(_HEAT, filename="ignored.pdf")
    assert brief["title"] == "Heat"
    assert len(brief["points"]) == 6
    assert brief["points"][0].startswith("Heat is energy")
    assert brief["prompt"] == "What is heat?"
    assert brief["correct_index"] == 0
    assert brief["choices"][0].startswith("Energy moving")


def test_a_short_pdf_is_not_enough_for_a_video():
    try:
        brief_from_text(
            "Heat\n"
            "Heat is energy moving from a warmer object to a cooler one. "
            "The warmer object loses energy as the cooler one gains it. "
            "Temperature tells how hot something is, not how much heat it holds.",
            filename="heat.pdf",
        )
    except StudioError as exc:
        assert "full chapter" in str(exc)
    else:
        raise AssertionError("expected StudioError")


def test_pdf_brief_reads_selectable_text():
    brief = brief_from_pdf(_pdf(_HEAT), filename="heat.pdf")
    assert "warm" in brief["points"][0].lower() or "energy" in brief["points"][0].lower()
    assert brief["title"] == "Heat"
    assert len(brief["points"]) >= 6


def _pdf(text: str) -> bytes:
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 36 720 Td ({safe}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def test_a_question_about_another_topic_is_replaced():
    html, _narration = chapter_script(
        "Heat",
        [
            "Heat is energy on the move.",
            "It flows from warmer to cooler.",
            "Temperature is not the same as heat.",
        ],
        prompt="What is sound?",
        choices=["A vibration", "A colour", "A magnet"],
        correct_index=0,
    )
    assert "What is sound?" not in html
    assert "What is heat?" in html
    assert "flows" in html
    assert "Heat is energy on the move." in html
    assert "The chapter opens with" not in html
    assert "Tap the line you just heard" not in html


def test_force_definition_asks_the_student_to_push_and_pull():
    html, narration = chapter_script(
        "force",
        ["push or pull of an object is called force"] * 3,
        prompt="What is sound?",
        choices=["A vibration", "A colour", "A magnet"],
        correct_index=0,
    )
    assert "What is a force?" in html
    assert "A push or a pull of an object" in html
    assert "Only a push" in html
    assert "counts as well" in html
    assert "What is sound?" not in html
    assert "Push the block" not in html
    assert narration["beats"]["intro"].endswith("Force.")
    assert "[[go]]" in narration["beats"]["s0"]
    assert narration["beats"]["q1"] == "Quick check."


def test_a_mark_stays_on_a_whole_word():
    html, narration = chapter_script(
        "Photosynthesis",
        [
            "A leaf is the part of a plant that makes food.",
            "Photosynthesis is the process a green plant uses to make sugar.",
            "Chlorophyll is the green pigment that catches sunlight.",
        ],
        prompt="What is sound?",
        choices=["A vibration", "A colour", "A magnet"],
        correct_index=0,
    )
    assert narration["beats"]["s1"] == "Photosynthesis [[go]]is the process a green plant uses to make sugar."
    assert "What is a leaf?" in html
    assert "What is leaf?" not in html
    assert "function arrow(" not in html
    assert '"actor": "Photosynthesis"' in html


def test_a_sentence_picks_the_drawn_scene():
    html, _narration = chapter_script(
        "Transport",
        [
            "A bus travels along the street.",
            "The road is a hard path for wheels.",
            "People wait at the stop.",
        ],
        prompt="What is sound?",
        choices=["A vibration", "A colour", "A magnet"],
        correct_index=0,
    )
    assert '"kind": "bus"' in html
    assert '"watch": "the bus"' in html
    assert "The bus drives along the road." in html
    assert '"mark": "travels"' in html
    assert '"kind": "road"' in html
    assert '"kind": "person"' in html
    assert "coachBus" in html
    assert "castKid" in html
    assert "function arrow(" not in html


def test_script_refuses_a_short_brief():
    try:
        chapter_script("Sound", ["Only one."], prompt="?", choices=["A", "B"], correct_index=0)
    except StudioError as exc:
        assert "three" in str(exc)
    else:
        raise AssertionError("expected StudioError")
