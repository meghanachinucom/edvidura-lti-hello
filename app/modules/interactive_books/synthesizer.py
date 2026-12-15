"""BF-17: Study Notes Synthesizer — durable in ``dynamic_ebook_summaries``."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.api.app_client.authz import is_staff
from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    AuthenticatedSession,
    DEMO_SUITE_TENANT,
    demo_seeds_enabled,
    require_ephemeral_bf,
    require_self_or_staff,
    resource_key,
    session_subject,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(
    prefix="/api/v1/coach", tags=["Conversational Study Notes Synthesizer"]
)

_SUMMARIES_STORE: Dict[tuple[str, str], Dict[str, Any]] = {}
_seeds_loaded = False


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _SUMMARIES_STORE[resource_key(DEMO_SUITE_TENANT, "default-notes")] = {
        "id": "default-notes",
        "tenant_id": DEMO_SUITE_TENANT,
        "topic": "Linear Equations & Industrial Balance",
        "user_id": "6",
        "student_name": "Alice Nguyen",
        "school": "Riverside High School",
        "formulas": [
            {
                "name": "Slope-Intercept Form",
                "formula": "y = mx + b",
                "note": "m is slope (rate of change), b is y-intercept.",
            },
            {
                "name": "One-Step Inverse Property",
                "formula": "ax = c  =>  x = c / a",
                "note": "Division cancels coefficient multiplication.",
            },
            {
                "name": "Ohm's Law Analogy",
                "formula": "V = I * R",
                "note": "Linear voltage relation to current and resistance.",
            },
        ],
        "key_takeaways": [
            "Equations represent physical balance scales; operations must be applied symmetrically to both sides.",
            "Constants are separated before dividing by coefficients in two-step equations.",
            "Always substitute your final answer back into the original expression to verify zero error.",
        ],
        "created_at": datetime.now(timezone.utc).strftime("%B %d, %Y"),
    }


def _row_to_summary(row: Dict[str, Any]) -> Dict[str, Any]:
    doc = persist.as_json(row.get("doc")) or {}
    if not isinstance(doc, dict):
        doc = {}
    formulas = persist.as_json(row.get("formula_sheet_json")) or doc.get("formulas") or []
    takeaways = doc.get("key_takeaways") or []
    return {
        "id": row.get("notes_id") or str(row.get("id")),
        "tenant_id": str(row["tenant_id"]),
        "topic": row.get("topic") or "",
        "user_id": row.get("subject") or row.get("user_id") or "",
        "student_name": doc.get("student_name") or row.get("subject") or row.get("user_id") or "",
        "school": doc.get("school") or "Riverside High School",
        "formulas": formulas if isinstance(formulas, list) else [],
        "key_takeaways": takeaways if isinstance(takeaways, list) else [],
        "created_at": doc.get("created_at")
        or (
            row["created_at"].strftime("%B %d, %Y")
            if hasattr(row.get("created_at"), "strftime")
            else str(row.get("created_at") or "")
        ),
    }


class SynthesizeRequest(BaseModel):
    user_id: str = "6"
    topic: Optional[str] = "Linear Equations & Balance"
    student_name: Optional[str] = "Alice Nguyen"
    messages: Optional[List[Dict[str, str]]] = None
    tenant_id: Optional[str] = None  # ignored


@router.post("/synthesize-notes")
def synthesize_notes(
    payload: SynthesizeRequest, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    user_id = require_self_or_staff(session, payload.user_id)
    notes_id = f"notes-{persist.new_resource_id()}"
    topic = payload.topic or "Linear Equations & Industrial Math"
    created_at = datetime.now(timezone.utc).strftime("%B %d, %Y")
    formulas = [
        {
            "name": "Linear Equation Core",
            "formula": "ax + b = c",
            "note": "Standard 2-step linear form",
        },
        {
            "name": "Inverse Balance Rule",
            "formula": "x = (c - b) / a",
            "note": "Subtract b first, then divide by a",
        },
    ]
    takeaways = [
        f"Mastered core principles of {topic} through Ask Vidura guided inquiry.",
        "Maintained step-by-step equality across both sides of the mathematical model.",
        "Verified accuracy through active quick-check diagnostics.",
    ]
    rec = {
        "id": notes_id,
        "tenant_id": tenant,
        "topic": topic,
        "user_id": user_id,
        "student_name": payload.student_name or session_subject(session),
        "school": "Riverside High School",
        "formulas": formulas,
        "key_takeaways": takeaways,
        "created_at": created_at,
    }

    if persist.use_durable(feature="coach notes"):
        html = f"<h1>{topic}</h1>"
        persist.execute(
            tenant,
            """
            INSERT INTO dynamic_ebook_summaries (
                tenant_id, user_id, subject, topic, compiled_notes_html,
                formula_sheet_json, notes_id, doc
            ) VALUES (
                %s::uuid, %s, %s, %s, %s, %s::jsonb, %s, %s::jsonb
            )
            """,
            (
                tenant,
                user_id,
                user_id,
                topic,
                html,
                persist.dumps(formulas),
                notes_id,
                persist.dumps(
                    {
                        "student_name": rec["student_name"],
                        "school": rec["school"],
                        "key_takeaways": takeaways,
                        "created_at": created_at,
                        "formulas": formulas,
                    }
                ),
            ),
            feature="coach notes",
        )
    else:
        require_ephemeral_bf("coach notes")
        _ensure_seeds()
        _SUMMARIES_STORE[resource_key(tenant, notes_id)] = rec

    return {
        "ok": True,
        "notes_id": notes_id,
        "topic": topic,
        "download_url": f"/api/v1/coach/download-notes/{notes_id}",
        "summary": rec,
    }


@router.get("/download-notes/{id}")
def download_notes(id: str, session: AuthenticatedSession) -> Response:
    tenant = session_tenant_id(session)
    rec: Dict[str, Any] | None = None

    if persist.use_durable(feature="coach notes"):
        row = persist.fetchone(
            tenant,
            """
            SELECT id, tenant_id, user_id, subject, topic, compiled_notes_html,
                   formula_sheet_json, notes_id, doc, created_at
            FROM dynamic_ebook_summaries
            WHERE notes_id = %s
            """,
            (id,),
            feature="coach notes",
        )
        if row:
            rec = _row_to_summary(row)
    else:
        require_ephemeral_bf("coach notes")
        _ensure_seeds()
        rec = _SUMMARIES_STORE.get(resource_key(tenant, id))

    if not rec:
        raise AppApiError("Notes not found", code="not_found", status_code=404)

    if not is_staff(session) and str(rec.get("user_id") or "") != session_subject(
        session
    ):
        raise AppApiError(
            "Cannot download another learner's notes",
            code="forbidden",
            status_code=403,
        )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>EdVidura Study Sheet - {rec['topic']}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0f172a; padding: 40px; max-width: 800px; margin: 0 auto; line-height: 1.6; }}
  .header {{ border-bottom: 3px solid #0f766e; padding-bottom: 16px; margin-bottom: 24px; }}
  .badge {{ background: #ccfbf1; color: #0f766e; padding: 4px 12px; border-radius: 9999px; font-weight: bold; font-size: 12px; text-transform: uppercase; }}
  h1 {{ margin: 12px 0 4px 0; color: #0f172a; font-size: 26px; }}
  .meta {{ font-size: 13px; color: #475569; }}
  .card {{ border: 1px solid #e2e8f0; border-radius: 12px; padding: 18px; margin-bottom: 20px; background: #f8fafc; }}
  h2 {{ color: #0f766e; font-size: 18px; margin-top: 0; }}
  .formula {{ font-family: ui-monospace, monospace; background: #fff; border: 1px solid #cbd5e1; padding: 8px 12px; border-radius: 8px; display: inline-block; margin: 6px 0; }}
  ul {{ padding-left: 20px; }}
</style>
</head>
<body>
  <div class="header">
    <span class="badge">EdVidura Revision Sheet</span>
    <h1>{rec['topic']}</h1>
    <div class="meta">{rec.get('student_name','')} · {rec.get('school','')} · {rec.get('created_at','')}</div>
  </div>
  <div class="card">
    <h2>Key Formulas</h2>
    {''.join(f"<div><strong>{f['name']}</strong><div class='formula'>{f['formula']}</div><div class='meta'>{f['note']}</div></div>" for f in rec.get('formulas', []))}
  </div>
  <div class="card">
    <h2>Takeaways</h2>
    <ul>{''.join(f"<li>{t}</li>" for t in rec.get('key_takeaways', []))}</ul>
  </div>
</body>
</html>"""
    return Response(content=html, media_type="text/html; charset=utf-8")
