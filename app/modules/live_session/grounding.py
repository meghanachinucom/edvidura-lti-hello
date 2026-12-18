"""Curriculum RAG grounding, safety guardrails, and spoken brevity for Live Mode."""
from __future__ import annotations

import re
from typing import Any

from app.modules.ai_tutor.integrity import detect_integrity_violation
from app.modules.ai_tutor.service import curriculum_chunks_for_session
from app.modules.ai_tutor.voice import (
    normalize_voice_lang,
    reply_language_instruction,
    voice_language_meta,
)

ABSTAIN_UNCLEAR_FRAME = (
    "I cannot see that clearly right now. Please hold your camera steady or move closer, "
    "and tell me which step you are working on."
)

ABSTAIN_NO_CONTEXT = (
    "I do not have enough clear info from your active class lessons for that question. "
    "Could you rephrase it or tell me which chapter you are studying?"
)


def cap_spoken_sentences(text: str, *, max_sentences: int = 2) -> str:
    """Keep spoken tutor responses concise (1 to 2 sentences per turn)."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return ""
    parts = re.split(r"(?<=[.!?।])\s+", cleaned)
    selected = [p.strip() for p in parts if p.strip()][: max(1, max_sentences)]
    return " ".join(selected)


def retrieve_live_curriculum(
    session: dict[str, Any],
    question: str,
    *,
    limit: int = 4,
) -> dict[str, Any]:
    """Load active course/chapter chunks and score relevance to the question."""
    from app.modules import content

    tenant_id = str(session.get("tenant_id") or "")
    course_id = session.get("edvidura_course_id") or None
    class_name = str(session.get("class_name") or "")

    course_title, chunks = curriculum_chunks_for_session(
        tenant_id,
        course_id,
        list_lessons_fn=content.list_lessons,
        get_bound_course_fn=content.get_bound_course,
        class_name=class_name,
    )

    if not chunks:
        return {
            "course_title": course_title,
            "class_name": class_name,
            "matched_chunks": [],
            "has_relevant_context": False,
        }

    q_tokens = {
        tok
        for tok in re.findall(r"[a-z0-9]+", (question or "").lower())
        if len(tok) >= 3
    }
    scored: list[tuple[int, dict[str, Any]]] = []
    for chunk in chunks:
        hay = f"{chunk.get('title', '')} {chunk.get('body', '')} {chunk.get('focus', '')}".lower()
        score = sum(1 for tok in q_tokens if tok in hay)
        scored.append((score, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    relevant = [c for s, c in scored if s > 0][:limit]
    if not relevant and not q_tokens:
        relevant = [c for _, c in scored[:limit]]

    return {
        "course_title": course_title,
        "class_name": class_name,
        "matched_chunks": relevant,
        "has_relevant_context": len(relevant) > 0,
    }


def check_live_safety(question: str) -> str | None:
    """Return a concise refusal if the learner asks for exam/assignment answers."""
    blocked = detect_integrity_violation(question)
    if not blocked:
        return None
    return cap_spoken_sentences(
        str(
            blocked.get("answer")
            or "I cannot solve graded work for you, but I can walk you through the concept step by step."
        )
    )


def build_live_system_prompt(
    *,
    locale: str,
    course_title: str,
    chunks: list[dict[str, Any]],
) -> str:
    """Build a concise, curriculum-grounded system prompt for Live Mode."""
    lang = normalize_voice_lang(locale)
    meta = voice_language_meta(lang)
    lang_instr = reply_language_instruction(lang)
    excerpts = "\n".join(
        f"- {c.get('title', 'Lesson')}: {str(c.get('body', ''))[:400]}"
        for c in chunks[:3]
    )
    return (
        "You are Ask Vidura Live, a calm, encouraging school tutor. "
        "Keep every spoken reply to 1 or 2 short sentences, step by step. "
        f"Answer ONLY using the active curriculum context for {course_title or 'this class'}. "
        "If the context does not cover the question or an image is blurry or unclear, "
        "say you do not have enough clear information and ask the learner to rephrase or hold the camera steady. "
        "Never guess or invent facts. "
        f"Respond in {meta['name']} ({lang}). {lang_instr}\n"
        f"Curriculum context:\n{excerpts}"
    )
