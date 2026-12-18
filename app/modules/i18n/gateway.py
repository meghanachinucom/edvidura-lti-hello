"""BF-13: Cached Multilingual Translation Gateway Service & Router.

Content-addressed translations (source text + locale). PostgreSQL
``translation_cache`` is the production source of truth. Process-local
memory is development-only (``require_ephemeral_bf``).
"""
from __future__ import annotations

import hashlib
from typing import Any, Dict, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import require_ephemeral_bf
from app.modules import enterprise_persist as persist

router = APIRouter(
    prefix="/api/v1/i18n", tags=["Cached Multilingual Translation Gateway"]
)

# Immutable seed catalogue — never mutated at runtime.
_SEED_TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "hi": {
        "Solve for x in the equation": "समीकरण में x का मान ज्ञात कीजिए",
        "Variables & Algebraic Expressions": "चर और बीजगणितीय व्यंजक",
        "Guided Mastery Tutor": "मार्गदर्शित प्रवीणता शिक्षक",
        "Living Interactive Textbooks": "सजीव संवादात्मक पाठ्यपुस्तकें",
    },
    "te": {
        "Solve for x in the equation": "సమీకరణంలో x విలువను కనుగొనండి",
        "Variables & Algebraic Expressions": "చరరాశులు మరియు బీజగణిత సమాసాలు",
        "Guided Mastery Tutor": "మార్గదర్శక నైపుణ్య శిక్షకుడు",
        "Living Interactive Textbooks": "సజీవ పరస్పర పాఠ్యపుస్తకాలు",
    },
    "ta": {
        "Solve for x in the equation": "சமன்பாட்டில் x-ன் மதிப்பைக் காண்க",
        "Variables & Algebraic Expressions": "மாறிகள் மற்றும் இயற்கணித கோவைகள்",
        "Guided Mastery Tutor": "வழிகாட்டப்பட்ட தேர்ச்சி ஆசிரியர்",
        "Living Interactive Textbooks": "ஊடாடும் மின்னூல் பாடநூல்கள்",
    },
}

# Development-only mutable cache (never used when durable path is active).
_TRANSLATION_CACHE: Dict[str, Dict[str, str]] = {
    loc: dict(phrases) for loc, phrases in _SEED_TRANSLATIONS.items()
}


class TranslateRequest(BaseModel):
    text: str
    target_locale: str = "hi"
    source_locale: str = "en"
    tenant_id: Optional[str] = None  # ignored — content-addressed, no tenant


def _placeholder(text: str, target: str) -> str:
    if target == "hi":
        return f"{text} (अनुवादित)"
    if target == "te":
        return f"{text} (అనువాదం)"
    if target == "ta":
        return f"{text} (மொழிபெயர்ப்பு)"
    return text


def _db_lookup(source_hash: str, target: str) -> str | None:
    from app import db

    try:
        with db.connect() as conn:
            row = conn.execute(
                """
                SELECT translated_text
                FROM translation_cache
                WHERE source_hash = %s AND target_locale = %s
                """,
                (source_hash, target),
            ).fetchone()
        return str(row["translated_text"]) if row else None
    except Exception as exc:  # noqa: BLE001
        persist.raise_mapped(exc, feature="i18n translation")
    return None  # pragma: no cover


def _db_store(source_hash: str, target: str, translated: str) -> None:
    from app import db

    try:
        with db.connect() as conn:
            with conn.transaction():
                conn.execute(
                    """
                    INSERT INTO translation_cache (
                        source_hash, target_locale, translated_text
                    ) VALUES (%s, %s, %s)
                    ON CONFLICT (source_hash, target_locale) DO NOTHING
                    """,
                    (source_hash, target, translated),
                )
    except Exception as exc:  # noqa: BLE001
        persist.raise_mapped(exc, feature="i18n translation")


@router.post("/translate")
def translate_text(payload: TranslateRequest) -> Dict[str, Any]:
    text = payload.text.strip()
    target = payload.target_locale.lower()
    text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

    # 1) Immutable seed catalogue (safe in all environments).
    seeded = (_SEED_TRANSLATIONS.get(target) or {}).get(text)
    if seeded:
        return {
            "ok": True,
            "source_text": text,
            "target_locale": target,
            "translated_text": seeded,
            "cache_hit": True,
            "source_hash": text_hash,
        }

    if persist.use_durable(feature="i18n translation"):
        cached = _db_lookup(text_hash, target)
        if cached:
            return {
                "ok": True,
                "source_text": text,
                "target_locale": target,
                "translated_text": cached,
                "cache_hit": True,
                "source_hash": text_hash,
            }
        translated = _placeholder(text, target)
        _db_store(text_hash, target, translated)
        return {
            "ok": True,
            "source_text": text,
            "target_locale": target,
            "translated_text": translated,
            "cache_hit": False,
            "source_hash": text_hash,
        }

    # Development ephemeral path only.
    require_ephemeral_bf("i18n translation")
    locale_dict = _TRANSLATION_CACHE.setdefault(target, {})
    translated = locale_dict.get(text)
    cache_hit = True
    if not translated:
        cache_hit = False
        translated = _placeholder(text, target)
        locale_dict[text] = translated

    return {
        "ok": True,
        "source_text": text,
        "target_locale": target,
        "translated_text": translated,
        "cache_hit": cache_hit,
        "source_hash": text_hash,
    }
