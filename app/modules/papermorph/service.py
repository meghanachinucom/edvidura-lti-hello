"""Turn a full chapter PDF into a Papermorph chapter, then an MP4.

The picture, narration file, and voice step are Papermorph's own engine and
``tts.py``. ``export.py`` renders the MP4. This module does not copy a shelf book.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from html import escape
from pathlib import Path
from typing import Any

from app.modules.papermorph.author import brief_for, render_lesson

_REPO = Path(__file__).resolve().parents[3]
_ROOT = _REPO / "papermorph-src"
_SKILL = _ROOT / ".claude" / "skills" / "papermorph" / "scripts"
# Development-only ephemeral job status. Production uses ``papermorph_jobs``.
_JOBS: dict[str, dict[str, Any]] = {}
_LOCK = threading.Lock()


class StudioError(Exception):
    """The brief or the Papermorph checkout cannot produce a chapter."""


def slug_for(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (title or "").strip().lower()).strip("-")
    slug = slug[:40].strip("-")
    if not slug:
        raise StudioError("Give the chapter a title.")
    return slug


def chapter_script(
    title: str,
    points: list[str],
    *,
    prompt: str,
    choices: list[str],
    correct_index: int,
) -> tuple[str, dict[str, Any]]:
    """The chapter page and the narration file. No disk, no network."""
    clean = [p.strip() for p in points if p and p.strip()]
    if len(clean) < 3:
        raise StudioError("Write three things for the narration to say.")
    clean = clean[:8]
    if len(choices) < 2 or not (prompt or "").strip():
        raise StudioError("The check needs a question and at least two answers.")
    if not 0 <= correct_index < len(choices):
        raise StudioError("The correct answer is not one of the choices.")
    return render_lesson(title, clean)


def brief_from_text(text: str, *, filename: str = "", title: str = "") -> dict[str, Any]:
    """A full chapter's sentences and the check written from them. No disk, no network."""
    sentences = [item for item in _sentences(text) if len(item) >= 40]
    if len(sentences) < 6:
        raise StudioError(
            "Upload the full chapter PDF. This file does not have enough text to build the video."
        )
    points = [_clip(item, 180) for item in sentences[:8]]
    heading = _usable_title(title) or _heading(text) or _name_title(filename) or _clip(sentences[0], 60).rstrip(".")
    return brief_for(heading, points)


def brief_from_pdf(data: bytes, *, filename: str = "") -> dict[str, Any]:
    """Read a chapter PDF and return the brief the studio narrates."""
    text, meta_title = _pdf_text(data)
    return brief_from_text(text, filename=filename, title=meta_title)


def generate_chapter_from_pdf(data: bytes, *, filename: str = "") -> dict[str, Any]:
    """Voice a chapter from the sentences of a full chapter PDF."""
    brief = brief_from_pdf(data, filename=filename)
    chapter = generate_chapter(
        brief["title"],
        brief["points"],
        prompt=brief["prompt"],
        choices=brief["choices"],
        correct_index=int(brief["correct_index"]),
    )
    chapter["brief"] = brief
    return chapter


def generate_chapter(
    title: str,
    points: list[str],
    *,
    prompt: str,
    choices: list[str],
    correct_index: int,
) -> dict[str, Any]:
    """Write the book, voice it with Papermorph's tts.py, and return its URLs."""
    _require_checkout()
    slug = slug_for(title)
    html, narration = chapter_script(
        title, points, prompt=prompt, choices=choices, correct_index=correct_index
    )
    site = _ROOT / "site" / slug
    if not (site / "lib" / "engine.js").is_file():
        _run([sys.executable, str(_SKILL / "new_book.py"), "lesson", slug, "--root", str(_ROOT)])
    _write_cover(site / "index.html", title.strip())
    chapter = site / "ch01"
    audio = chapter / "audio" / "en"
    audio.mkdir(parents=True, exist_ok=True)
    (chapter / "index.html").write_text(html, encoding="utf-8")
    narration_path = _ROOT / "content" / slug / "ch01" / "narration.en.json"
    narration_path.parent.mkdir(parents=True, exist_ok=True)
    narration_path.write_text(json.dumps(narration, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _run([sys.executable, str(_SKILL / "tts.py"), str(narration_path), str(audio)])
    brief = brief_for(title, [p.strip() for p in points if p and p.strip()][:8])
    return {
        "slug": slug,
        "title": brief["title"],
        "player_url": f"/studio-books/{slug}/ch01/index.html",
        "video_url": _video_url(slug),
        "video_status": _video_state(slug),
        "brief": brief,
    }


def export_video(slug: str) -> dict[str, Any]:
    """Start Papermorph's export.py for a chapter that already has a voice."""
    slug = _existing_slug(slug)
    if _video_state(slug) == "running":
        return chapter_status(slug)
    if not _playwright_installed():
        raise StudioError(
            "The chapter is ready to play. The MP4 step needs Playwright "
            "(pip install playwright, then playwright install chromium)."
        )
    out = _ROOT / "site" / slug / "video"
    out.mkdir(parents=True, exist_ok=True)
    _write_state(slug, "running", "")
    thread = threading.Thread(target=_export_job, args=(slug, out), daemon=True)
    thread.start()
    return chapter_status(slug)


def chapter_status(slug: str) -> dict[str, Any]:
    slug = _existing_slug(slug)
    return {
        "slug": slug,
        "player_url": f"/studio-books/{slug}/ch01/index.html",
        "video_url": _video_url(slug),
        "video_status": _video_state(slug),
        "video_error": _job_error(slug),
    }


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    out: list[str] = []
    for part in parts:
        part = re.sub(r"\s+", " ", part).strip(" \t•*-")
        if part:
            out.append(part)
    return out


def _clip(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return (cut or text[:limit]).rstrip(".") + "."


def _usable_title(value: str) -> str:
    value = re.sub(r"\s+", " ", (value or "").strip())
    if not (3 <= len(value) <= 80):
        return ""
    if value.lower() in {"untitled", "unknown", "microsoft word", "document"}:
        return ""
    return value


def _heading(text: str) -> str:
    for line in (text or "").splitlines():
        line = line.strip()
        if _usable_title(line) and line[-1] not in ".!?":
            return line
    return ""


def _name_title(filename: str) -> str:
    stem = Path(filename or "").stem.replace("_", " ").replace("-", " ")
    stem = re.sub(r"\s+", " ", stem).strip()
    if stem.lower() in {"", "upload", "chapter", "document", "file"}:
        return ""
    titled = stem[:1].upper() + stem[1:]
    return _usable_title(titled)


def _unique(lines: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        item = line
        extra = 2
        while item.lower() in seen:
            item = f"{line} ({extra})"
            extra += 1
        seen.add(item.lower())
        out.append(item)
    return out


def _pdf_text(data: bytes) -> tuple[str, str]:
    if not data:
        raise StudioError("The PDF is empty.")
    if len(data) > 20 * 1024 * 1024:
        raise StudioError("The PDF is larger than 20 MB.")
    if not data.startswith(b"%PDF"):
        raise StudioError("Upload a PDF file.")
    try:
        from io import BytesIO

        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover
        raise StudioError("PDF reading is not installed.") from exc
    try:
        reader = PdfReader(BytesIO(data))
    except Exception as exc:
        raise StudioError("That PDF could not be read.") from exc
    if getattr(reader, "is_encrypted", False):
        try:
            opened = reader.decrypt("")
        except Exception as exc:
            raise StudioError("This PDF is password-protected. Upload one without a password.") from exc
        if opened == 0:
            raise StudioError("This PDF is password-protected. Upload one without a password.")
    pages: list[str] = []
    for page in reader.pages[:30]:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            continue
    text = "\n".join(pages).strip()
    if len(re.sub(r"\s+", " ", text)) < 40:
        raise StudioError("This PDF has no selectable text. A scanned chapter needs a text PDF.")
    meta = ""
    try:
        if reader.metadata and reader.metadata.title:
            meta = str(reader.metadata.title)
    except Exception:
        meta = ""
    return text, meta


_STOP_WORDS = {
    "what", "which", "when", "where", "this", "that", "with", "from", "into",
    "your", "have", "does", "called", "about", "than", "then", "them", "they",
}


def _write_cover(path: Path, title: str) -> None:
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    safe = escape(title)
    text = text.replace("<title>BOOK TITLE</title>", f"<title>{safe}</title>")
    text = text.replace("<h1>BOOK &amp; TITLE</h1>", f"<h1>{safe}</h1>")
    text = text.replace("<strong>BOOK &amp; TITLE</strong>", f"<strong>{safe}</strong>")
    block = (
        "Contents.book({\n"
        "  start: { unit: 1, chapter: 1 },\n"
        f"  units: [['Lessons', [[{json.dumps(title)}, 2]]]],\n"
        "  hues: ['#7ec8e3'],\n"
        "});"
    )
    text = re.sub(r"Contents\.book\(\{.*?\}\);", block, text, count=1, flags=re.S)
    path.write_text(text, encoding="utf-8")


def _require_checkout() -> None:
    if not (_SKILL / "tts.py").is_file() or not (_ROOT / "engine" / "engine.js").is_file():
        raise StudioError("Papermorph is not in papermorph-src next to the app.")


def _existing_slug(slug: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "", (slug or "").strip().lower())
    if not slug or not (_ROOT / "site" / slug / "ch01" / "index.html").is_file():
        raise StudioError("Generate the chapter before exporting the video.")
    return slug


def _chrome() -> str:
    """An installed browser for export.py. Papermorph uses it when CHROME is set."""
    named = os.environ.get("CHROME", "")
    if named and Path(named).is_file():
        return named
    roots = [
        os.environ.get("PROGRAMFILES", r"C:\Program Files"),
        os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
    ]
    names = (
        Path("Google/Chrome/Application/chrome.exe"),
        Path("Microsoft/Edge/Application/msedge.exe"),
    )
    for root in roots:
        for name in names:
            candidate = Path(root) / name
            if candidate.is_file():
                return str(candidate)
    return ""


def _tool_env() -> dict[str, str]:
    env = os.environ.copy()
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        matches = sorted(Path(local).glob("Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg-*/bin"))
        if matches:
            env["PATH"] = str(matches[-1]) + os.pathsep + env.get("PATH", "")
    chrome = _chrome()
    if chrome:
        env["CHROME"] = chrome
    return env


def _run(cmd: list[str]) -> None:
    done = subprocess.run(cmd, cwd=str(_ROOT), env=_tool_env(), capture_output=True, text=True)
    if done.returncode != 0:
        detail = (done.stderr or done.stdout or "Papermorph stopped").strip().splitlines()
        raise StudioError(detail[-1][:400] if detail else "Papermorph stopped.")


def _playwright_installed() -> bool:
    try:
        import playwright  # noqa: F401
    except ImportError:
        return False
    return True


def _video_path(slug: str) -> Path:
    return _ROOT / "site" / slug / "video" / "ch01.mp4"


def _video_url(slug: str) -> str | None:
    return f"/studio-books/{slug}/video/ch01.mp4" if _video_path(slug).is_file() else None


def _job_error(slug: str) -> str:
    from app.modules import enterprise_persist as persist

    if persist.use_durable(feature="papermorph jobs"):
        from app import db

        try:
            with db.connect() as conn:
                row = conn.execute(
                    "SELECT error FROM papermorph_jobs WHERE slug = %s",
                    (slug,),
                ).fetchone()
            return str(row["error"] or "") if row else ""
        except Exception as exc:  # noqa: BLE001
            persist.raise_mapped(exc, feature="papermorph jobs")
    from app.api.enterprise_auth import require_ephemeral_bf

    require_ephemeral_bf("papermorph jobs")
    return str((_JOBS.get(slug) or {}).get("error") or "")


def _video_state(slug: str) -> str:
    if _video_url(slug):
        return "ready"
    from app.modules import enterprise_persist as persist

    if persist.use_durable(feature="papermorph jobs"):
        from app import db

        try:
            with db.connect() as conn:
                row = conn.execute(
                    "SELECT status FROM papermorph_jobs WHERE slug = %s",
                    (slug,),
                ).fetchone()
            return str(row["status"] or "idle") if row else "idle"
        except Exception as exc:  # noqa: BLE001
            persist.raise_mapped(exc, feature="papermorph jobs")
    from app.api.enterprise_auth import require_ephemeral_bf

    require_ephemeral_bf("papermorph jobs")
    return str((_JOBS.get(slug) or {}).get("status") or "idle")


def _write_state(slug: str, status: str, error: str) -> None:
    from app.modules import enterprise_persist as persist

    if persist.use_durable(feature="papermorph jobs"):
        from app import db

        try:
            with db.connect() as conn:
                with conn.transaction():
                    conn.execute(
                        """
                        INSERT INTO papermorph_jobs (slug, status, error, updated_at)
                        VALUES (%s, %s, %s, NOW())
                        ON CONFLICT (slug) DO UPDATE SET
                            status = EXCLUDED.status,
                            error = EXCLUDED.error,
                            updated_at = NOW()
                        """,
                        (slug, status, error or ""),
                    )
            return
        except Exception as exc:  # noqa: BLE001
            persist.raise_mapped(exc, feature="papermorph jobs")
    from app.api.enterprise_auth import require_ephemeral_bf

    require_ephemeral_bf("papermorph jobs")
    with _LOCK:
        _JOBS[slug] = {"status": status, "error": error}


def _export_job(slug: str, out: Path) -> None:
    cmd = [
        sys.executable,
        str(_SKILL / "export.py"),
        "ch01",
        "--url",
        f"http://127.0.0.1:8000/studio-books/{slug}/",
        "--out",
        str(out),
        "--height",
        "720",
        "--fps",
        "10",
        "--timeout",
        "180",
    ]
    done = subprocess.run(cmd, cwd=str(_ROOT), env=_tool_env(), capture_output=True, text=True)
    if done.returncode == 0 and _video_path(slug).is_file():
        _write_state(slug, "ready", "")
        return
    detail = (done.stderr or done.stdout or "export failed").strip().splitlines()
    _write_state(slug, "error", detail[-1][:400] if detail else "export failed")
