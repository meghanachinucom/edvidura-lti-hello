"""Context-Aware Multilingual Voice Studio Service (Phase 4 Engine).

Preferences are durable in ``user_voice_preferences`` (tenant RLS).
Cleanup / edit transforms remain pure functions (no tenant store).
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    DEMO_SUITE_TENANT,
    demo_seeds_enabled,
    learner_store_key,
    require_ephemeral_bf,
)
from app.modules import enterprise_persist as persist

SUPPORTED_VOICE_LANGUAGES = [
    {"code": "en-IN", "name": "English (India)", "native": "English"},
    {"code": "hi-IN", "name": "Hindi", "native": "हिन्दी"},
    {"code": "te-IN", "name": "Telugu", "native": "తెలుగు"},
    {"code": "ta-IN", "name": "Tamil", "native": "தமிழ்"},
    {"code": "kn-IN", "name": "Kannada", "native": "ಕನ್ನಡ"},
    {"code": "ml-IN", "name": "Malayalam", "native": "മലയാളം"},
    {"code": "mr-IN", "name": "Marathi", "native": "मराठी"},
    {"code": "bn-IN", "name": "Bengali", "native": "বাংলা"},
    {"code": "gu-IN", "name": "Gujarati", "native": "ગુજરાતી"},
    {"code": "pa-IN", "name": "Punjabi", "native": "ਪੰਜਾਬੀ"},
    {"code": "od-IN", "name": "Odia", "native": "ଓଡ଼ିଆ"},
    {"code": "ur-IN", "name": "Urdu", "native": "اردو"},
]

_SUPPORTED_LANG_CODES = {x["code"] for x in SUPPORTED_VOICE_LANGUAGES}
_SUPPORTED_CLEANUP = {"smart", "exact"}

VERBAL_FILLERS = [
    r"\bum+\b",
    r"\buh+\b",
    r"\blike\b",
    r"\byou know\b",
    r"\bbasically\b",
    r"\bactually\b",
    r"\bमतलब\b",
    r"\bఅంటే\b",
]

NUMBER_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "fifteen": "15", "twenty": "20",
}

_MEM_PREFS: Dict[tuple[str, str], Dict[str, Any]] = {}
_seeds_loaded = False


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _MEM_PREFS[learner_store_key(DEMO_SUITE_TENANT, "6")] = {
        "preferred_language": "en-IN",
        "cleanup_mode": "smart",
        "tts_speed": 1.0,
    }


def _validate_prefs(preferred_language: str, cleanup_mode: str, tts_speed: float) -> None:
    if preferred_language not in _SUPPORTED_LANG_CODES:
        raise AppApiError(
            "Unsupported preferred_language",
            code="validation",
            status_code=400,
        )
    if cleanup_mode not in _SUPPORTED_CLEANUP:
        raise AppApiError(
            "Unsupported cleanup_mode",
            code="validation",
            status_code=400,
        )
    if not (0.5 <= float(tts_speed) <= 2.0):
        raise AppApiError(
            "tts_speed must be between 0.5 and 2.0",
            code="validation",
            status_code=400,
        )


def _require_tenant_subject(tenant_id: str, subject: str) -> tuple[str, str]:
    tid = str(tenant_id or "").strip()
    sub = str(subject or "").strip()
    if not tid or not sub:
        raise AppApiError(
            "Session tenant and subject required",
            code="unauthorized",
            status_code=401,
        )
    return tid, sub


def clean_voice_transcript(
    transcript: str,
    language: str = "en-IN",
    course_id: Optional[str] = "RHS-C08",
    screen_context: Optional[str] = None,
    mode: str = "smart",
) -> Dict[str, Any]:
    raw = (transcript or "").strip()
    if not raw:
        return {"raw": "", "cleaned": "", "latency_ms": 15, "mode": mode}
    if mode == "exact":
        return {
            "raw": raw,
            "cleaned": raw,
            "fillers_removed": [],
            "math_normalized": False,
            "mode": "exact",
        }

    cleaned = raw
    fillers_found = []
    for pattern in VERBAL_FILLERS:
        matches = re.findall(pattern, cleaned, flags=re.IGNORECASE)
        if matches:
            fillers_found.extend(matches)
            cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)
    for word, digit in NUMBER_WORDS.items():
        cleaned = re.sub(rf"\b{word}\b", digit, cleaned, flags=re.IGNORECASE)

    math_patterns = [
        (r"(\d+)\s*x\s*(?:plus|\+)\s*(\d+)\s*(?:equals to|equals|=|is)\s*(\d+)", r"\1x + \2 = \3"),
        (r"(\d+)\s*x\s*(?:minus|-)\s*(\d+)\s*(?:equals to|equals|=|is)\s*(\d+)", r"\1x - \2 = \3"),
        (r"(\d+)\s*x\s*(?:equals to|equals|=|is)\s*(\d+)", r"\1x = \2"),
        (r"y\s*(?:equals to|equals|=|is)\s*m\s*x\s*(?:plus|\+)\s*b", r"y = mx + b"),
        (r"x\s*(?:plus|\+)\s*(\d+)\s*(?:equals to|equals|=|is)\s*(\d+)", r"x + \1 = \2"),
    ]
    math_normalized = False
    for pat, repl in math_patterns:
        if re.search(pat, cleaned, flags=re.IGNORECASE):
            cleaned = re.sub(pat, repl, cleaned, flags=re.IGNORECASE)
            math_normalized = True
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if cleaned and not cleaned[0].isupper() and cleaned[0].isalpha():
        cleaned = cleaned[0].upper() + cleaned[1:]
    return {
        "raw": raw,
        "cleaned": cleaned,
        "fillers_removed": list(set(fillers_found)),
        "math_normalized": math_normalized,
        "language": language,
        "mode": mode,
    }


def edit_selection_by_voice(
    selected_text: str,
    spoken_command: str,
    language: str = "en-IN",
) -> Dict[str, Any]:
    text = (selected_text or "").strip()
    cmd = (spoken_command or "").strip().lower()
    if not text:
        return {"ok": False, "error": "No text provided for transformation."}
    if any(k in cmd for k in ["simplify", "simple", "easier", "explain"]):
        action_type = "simplify"
        transformed = (
            f"Key Idea Simply Put: In simple terms, {text[:140]}... "
            "Think of it like keeping both sides of a scale equal at all times."
        )
    elif any(k in cmd for k in ["translate", "hindi", "te"]):
        action_type = "translate"
        if "te" in cmd or "telugu" in cmd:
            transformed = f"తెలుగు వివరణ: {text[:120]}... ఈ భావనను క్రమపద్ధతిలో అర్థం చేసుకోవచ్చు."
        else:
            transformed = f"सरल हिन्दी अनुवाद: {text[:120]}... इसे सरल शब्दों में समझा जा सकता है।"
    elif any(k in cmd for k in ["bullet", "points", "list", "summary"]):
        action_type = "bulletize"
        sentences = [s.strip() for s in text.split(".") if s.strip()]
        if len(sentences) < 2:
            sentences = [text, "Main operational rule", "Verification step"]
        transformed = "\n".join(f"• {s}." for s in sentences[:3])
    elif any(k in cmd for k in ["quiz", "check", "question"]):
        action_type = "quiz"
        transformed = (
            f"Quick Concept Check:\n"
            f"Q1: What is the primary purpose described above?\n"
            f"Q2: How do you verify this step in your practical workbook?"
        )
    else:
        action_type = "rephrase"
        transformed = f"Refined Summary: {text}"
    return {
        "ok": True,
        "action": action_type,
        "original_text": text,
        "command": spoken_command,
        "transformed_text": transformed,
        "language": language,
    }


def get_user_preferences(tenant_id: str, subject: str) -> Dict[str, Any]:
    tid, sub = _require_tenant_subject(tenant_id, subject)
    defaults = {
        "preferred_language": "en-IN",
        "cleanup_mode": "smart",
        "tts_speed": 1.0,
    }

    if persist.use_durable(feature="voice studio preferences"):
        row = persist.fetchone(
            tid,
            """
            SELECT preferred_language, cleanup_mode, tts_speed
            FROM user_voice_preferences
            WHERE subject = %s
            """,
            (sub,),
            feature="voice studio preferences",
        )
        prefs = (
            {
                "preferred_language": row["preferred_language"],
                "cleanup_mode": row["cleanup_mode"],
                "tts_speed": float(row["tts_speed"]),
            }
            if row
            else defaults
        )
    else:
        require_ephemeral_bf("voice studio preferences")
        _ensure_seeds()
        prefs = dict(_MEM_PREFS.get(learner_store_key(tid, sub), defaults))

    return {
        "ok": True,
        "subject": sub,
        "tenant_id": tid,
        "preferences": prefs,
        "available_languages": SUPPORTED_VOICE_LANGUAGES,
    }


def save_user_preferences(
    tenant_id: str,
    subject: str,
    preferred_language: str = "en-IN",
    cleanup_mode: str = "smart",
    tts_speed: float = 1.0,
) -> Dict[str, Any]:
    tid, sub = _require_tenant_subject(tenant_id, subject)
    _validate_prefs(preferred_language, cleanup_mode, tts_speed)
    prefs = {
        "preferred_language": preferred_language,
        "cleanup_mode": cleanup_mode,
        "tts_speed": float(tts_speed),
    }

    if persist.use_durable(feature="voice studio preferences"):
        persist.execute(
            tid,
            """
            INSERT INTO user_voice_preferences (
                tenant_id, subject, preferred_language, cleanup_mode, tts_speed, updated_at
            ) VALUES (
                %s::uuid, %s, %s, %s, %s, NOW()
            ) ON CONFLICT (tenant_id, subject) DO UPDATE SET
                preferred_language = EXCLUDED.preferred_language,
                cleanup_mode = EXCLUDED.cleanup_mode,
                tts_speed = EXCLUDED.tts_speed,
                updated_at = NOW()
            """,
            (tid, sub, preferred_language, cleanup_mode, float(tts_speed)),
            feature="voice studio preferences",
        )
    else:
        require_ephemeral_bf("voice studio preferences")
        _ensure_seeds()
        _MEM_PREFS[learner_store_key(tid, sub)] = prefs

    return {
        "ok": True,
        "message": "Voice preferences updated successfully.",
        "subject": sub,
        "tenant_id": tid,
        "preferences": prefs,
    }
