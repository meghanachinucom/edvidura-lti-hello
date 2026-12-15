"""BF-16: Instant Quiz Minter from Chat — learner self-assessment.

Learner feature: authenticated; ``user_id`` bound to session subject (staff may
override). Quizzes stored under ``(tenant_id, quiz_id)``. Durable-primary.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    AuthenticatedSession,
    require_ephemeral_bf,
    require_self_or_staff,
    resource_key,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(prefix="/api/v1/coach", tags=["Instant Chat Quiz Minter"])

_MINTED_QUIZZES: Dict[tuple[str, str], Dict[str, Any]] = {}


class MintQuizRequest(BaseModel):
    user_id: str = "6"
    chat_thread_id: str = "thread-default"
    topic: Optional[str] = "Linear Equations & Balance"
    chat_messages: Optional[List[Dict[str, str]]] = None
    tenant_id: Optional[str] = None  # ignored


class SubmitMintedQuizRequest(BaseModel):
    quiz_id: str
    user_id: str = "6"
    answers: Dict[str, int]
    tenant_id: Optional[str] = None  # ignored


def _row_to_quiz(row: Dict[str, Any]) -> Dict[str, Any]:
    doc = persist.as_json(row.get("doc")) or {}
    questions = persist.as_json(row.get("questions")) or doc.get("questions") or []
    return {
        "quiz_id": row.get("quiz_id") or str(row["id"]),
        "tenant_id": str(row["tenant_id"]),
        "user_id": row["user_id"],
        "chat_thread_id": row.get("chat_thread_id") or "",
        "title": row.get("quiz_title") or doc.get("title") or "",
        "questions": questions if isinstance(questions, list) else [],
        "total_questions": len(questions) if isinstance(questions, list) else 0,
        "score": row.get("score"),
    }


@router.post("/mint-quiz")
def mint_quiz_from_chat(
    payload: MintQuizRequest, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    user_id = require_self_or_staff(session, payload.user_id)
    quiz_id = f"qmint-{uuid4().hex[:10]}"
    topic = payload.topic or "Algebraic Balance & Equations"

    questions = [
        {
            "id": f"{quiz_id}-q1",
            "question": (
                f"When solving an equation based on '{topic}', what happens to "
                "the equality if you add 7 to both sides?"
            ),
            "options": [
                "The equality breaks",
                "The equality remains strictly balanced",
                "The variable changes signs",
                "The constant becomes zero",
            ],
            "correct_index": 1,
            "explanation": (
                "Adding the same quantity to both sides preserves exact "
                "mathematical equality."
            ),
        },
        {
            "id": f"{quiz_id}-q2",
            "question": (
                f"In {topic}, to isolate 'x' in 3x = 21, which inverse operation "
                "must be applied?"
            ),
            "options": [
                "Multiply both sides by 3",
                "Subtract 3 from both sides",
                "Divide both sides by 3",
                "Square both sides",
            ],
            "correct_index": 2,
            "explanation": (
                "Division is the mathematical inverse of multiplication: 21 / 3 = 7."
            ),
        },
        {
            "id": f"{quiz_id}-q3",
            "question": (
                "If an unknown quantity satisfies 2x + 5 = 17, what is the value of x?"
            ),
            "options": ["5", "6", "7", "11"],
            "correct_index": 1,
            "explanation": "Subtract 5: 2x = 12. Divide by 2: x = 6.",
        },
    ]

    record = {
        "quiz_id": quiz_id,
        "tenant_id": tenant,
        "user_id": user_id,
        "chat_thread_id": payload.chat_thread_id,
        "title": f"Ask Vidura Quick Check: {topic}",
        "questions": questions,
        "total_questions": len(questions),
    }

    if persist.use_durable(feature="coach quiz minter"):
        persist.execute(
            tenant,
            """
            INSERT INTO chat_minted_quizzes (
                tenant_id, user_id, chat_thread_id, quiz_title, questions,
                quiz_id, doc
            ) VALUES (
                %s::uuid, %s, %s, %s, %s::jsonb, %s, %s::jsonb
            )
            """,
            (
                tenant,
                user_id,
                payload.chat_thread_id,
                record["title"],
                persist.dumps(questions),
                quiz_id,
                persist.dumps({"title": record["title"]}),
            ),
            feature="coach quiz minter",
        )
    else:
        require_ephemeral_bf("coach quiz minter")
        _MINTED_QUIZZES[resource_key(tenant, quiz_id)] = record

    student_view = [
        {"id": q["id"], "question": q["question"], "options": q["options"]}
        for q in questions
    ]
    return {
        "ok": True,
        "quiz_id": quiz_id,
        "title": record["title"],
        "questions": student_view,
    }


@router.post("/submit-minted-quiz")
def submit_minted_quiz(
    payload: SubmitMintedQuizRequest, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    user_id = require_self_or_staff(session, payload.user_id)

    if persist.use_durable(feature="coach quiz minter"):
        row = persist.fetchone(
            tenant,
            """
            SELECT id, tenant_id, user_id, chat_thread_id, quiz_title,
                   questions, score, quiz_id, doc
            FROM chat_minted_quizzes
            WHERE quiz_id = %s
            """,
            (payload.quiz_id,),
            feature="coach quiz minter",
        )
        rec = _row_to_quiz(row) if row else None
    else:
        require_ephemeral_bf("coach quiz minter")
        rec = _MINTED_QUIZZES.get(resource_key(tenant, payload.quiz_id))

    if not rec or str(rec.get("user_id") or "") != user_id:
        raise AppApiError(
            "Quiz session expired or not found",
            code="not_found",
            status_code=404,
        )

    correct_count = 0
    feedback_items = []
    for q in rec["questions"]:
        qid = q["id"]
        chosen = payload.answers.get(qid)
        correct_idx = q["correct_index"]
        is_q_correct = chosen == correct_idx
        if is_q_correct:
            correct_count += 1
        feedback_items.append(
            {
                "question_id": qid,
                "is_correct": is_q_correct,
                "selected_index": chosen,
                "correct_index": correct_idx,
                "explanation": q["explanation"],
            }
        )

    score_pct = int((correct_count / len(rec["questions"])) * 100)

    if persist.use_durable(feature="coach quiz minter"):
        n = persist.execute_rowcount(
            tenant,
            """
            UPDATE chat_minted_quizzes
            SET score = %s
            WHERE quiz_id = %s AND user_id = %s
            """,
            (score_pct, payload.quiz_id, user_id),
            feature="coach quiz minter",
        )
        if n == 0:
            raise AppApiError(
                "Quiz session expired or not found",
                code="not_found",
                status_code=404,
            )
    else:
        rec["score"] = score_pct

    return {
        "ok": True,
        "quiz_id": payload.quiz_id,
        "score_pct": score_pct,
        "correct_count": correct_count,
        "total": len(rec["questions"]),
        "mastery_awarded": score_pct >= 66,
        "feedback": feedback_items,
    }
