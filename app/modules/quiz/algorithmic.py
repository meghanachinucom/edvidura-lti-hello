"""BF-06: Dynamic STEM Question Generator Service & Router.

Generates randomized numeric/algebraic variants per student and evaluates student answers
within tolerance using safe pure-Python AST expression evaluation (zero eval/injection risks).
"""
from __future__ import annotations

import ast
import operator
import random
from typing import Any, Dict, Optional
from uuid import uuid4

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.app_client.authz import is_staff
from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    AuthenticatedSession,
    require_ephemeral_bf,
    require_self_or_staff,
    resource_key,
    session_subject,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(
    prefix="/api/v1/quiz/algorithmic", tags=["Dynamic STEM Question Generator"]
)

_ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.Pow: operator.pow,
}


def safe_eval_expr(node: ast.AST, variables: Dict[str, float]) -> float:
    if isinstance(node, ast.Expression):
        return safe_eval_expr(node.body, variables)
    elif isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return float(node.value)
        raise ValueError(f"Unsupported constant type: {type(node.value)}")
    elif isinstance(node, ast.Name):
        if node.id in variables:
            return float(variables[node.id])
        raise ValueError(f"Unknown variable in formula: {node.id}")
    elif isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type in _ALLOWED_OPERATORS:
            return _ALLOWED_OPERATORS[op_type](safe_eval_expr(node.operand, variables))
        raise ValueError(f"Unsupported unary operator: {op_type}")
    elif isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type in _ALLOWED_OPERATORS:
            left_val = safe_eval_expr(node.left, variables)
            right_val = safe_eval_expr(node.right, variables)
            return _ALLOWED_OPERATORS[op_type](left_val, right_val)
        raise ValueError(f"Unsupported binary operator: {op_type}")
    raise ValueError(f"Unsafe AST element: {type(node)}")


def evaluate_safe_formula(formula: str, variables: Dict[str, float]) -> float:
    parsed = ast.parse(formula, mode="eval")
    return safe_eval_expr(parsed, variables)


# Immutable catalogue — not tenant business data.
TEMPLATES = {
    "linear-balance": {
        "key": "linear-balance",
        "title": "Two-Step Linear Equation Solver",
        "question_text": "Solve for x in the equation: {a}x + {b} = {c}",
        "formula": "(c - b) / a",
        "var_ranges": {"a": [2, 8], "b": [3, 20], "c": [25, 100]},
        "tolerance_pct": 1.0,
    },
    "circuit-ohms-law": {
        "key": "circuit-ohms-law",
        "title": "Ohm's Law Current & Power",
        "question_text": (
            "A circuit has a supply voltage of {v} V and a resistor of {r} Ω. "
            "Calculate the current I in Amperes."
        ),
        "formula": "v / r",
        "var_ranges": {"v": [110, 240], "r": [10, 80]},
        "tolerance_pct": 2.0,
    },
    "kinetic-energy": {
        "key": "kinetic-energy",
        "title": "Kinetic Energy Calculation",
        "question_text": (
            "A projectile of mass {m} kg travels at a speed of {v} m/s. "
            "Calculate its kinetic energy (Joules)."
        ),
        "formula": "0.5 * m * (v ** 2)",
        "var_ranges": {"m": [2, 15], "v": [4, 25]},
        "tolerance_pct": 1.5,
    },
}

# Ephemeral only
_MINTED_STORE: Dict[str, Dict[str, Any]] = {}


class MintRequest(BaseModel):
    template_key: str = "linear-balance"
    student_id: Optional[str] = "6"
    tenant_id: Optional[str] = None  # ignored


class EvaluateRequest(BaseModel):
    variant_id: str
    student_answer: float
    tenant_id: Optional[str] = None  # ignored


def _row_to_variant(row: Dict[str, Any]) -> Dict[str, Any]:
    doc = persist.as_json(row.get("doc")) or {}
    return {
        "variant_id": row.get("variant_id") or str(row["id"]),
        "tenant_id": str(row["tenant_id"]),
        "template_key": row["template_key"],
        "student_id": row.get("student_id") or "",
        "question_text": doc.get("question_text") or row.get("expression_template") or "",
        "variables": persist.as_json(row.get("variable_ranges"))
        or doc.get("variables")
        or {},
        "correct_answer": float(doc.get("correct_answer") or 0),
        "tolerance_pct": float(row.get("tolerance_pct") or doc.get("tolerance_pct") or 1.0),
    }


@router.post("/mint")
def mint_question_variant(
    payload: MintRequest, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    student_id = require_self_or_staff(session, payload.student_id)
    if not student_id:
        raise AppApiError(
            "Session subject required",
            code="unauthorized",
            status_code=401,
        )
    tpl = TEMPLATES.get(payload.template_key)
    if not tpl:
        raise AppApiError(
            "Template key not found",
            code="not_found",
            status_code=404,
        )

    vars_picked = {}
    for var, (low, high) in tpl["var_ranges"].items():
        vars_picked[var] = random.randint(low, high)

    correct_val = evaluate_safe_formula(tpl["formula"], vars_picked)
    var_id = f"var-{uuid4().hex[:12]}"
    q_rendered = tpl["question_text"].format(**vars_picked)

    record = {
        "variant_id": var_id,
        "tenant_id": tenant,
        "template_key": payload.template_key,
        "student_id": student_id,
        "question_text": q_rendered,
        "variables": vars_picked,
        "correct_answer": round(correct_val, 4),
        "tolerance_pct": tpl["tolerance_pct"],
    }

    if persist.use_durable(feature="quiz algorithmic"):
        persist.execute(
            tenant,
            """
            INSERT INTO algorithmic_questions (
                tenant_id, template_key, expression_template, variable_ranges,
                tolerance_pct, variant_id, student_id, doc
            ) VALUES (
                %s::uuid, %s, %s, %s::jsonb, %s, %s, %s, %s::jsonb
            )
            """,
            (
                tenant,
                payload.template_key,
                q_rendered,
                persist.dumps(vars_picked),
                tpl["tolerance_pct"],
                var_id,
                student_id,
                persist.dumps(
                    {
                        "question_text": q_rendered,
                        "correct_answer": record["correct_answer"],
                        "tolerance_pct": tpl["tolerance_pct"],
                        "variables": vars_picked,
                    }
                ),
            ),
            feature="quiz algorithmic",
        )
    else:
        require_ephemeral_bf("quiz algorithmic")
        _MINTED_STORE[resource_key(tenant, var_id)] = record

    return {
        "ok": True,
        "variant_id": var_id,
        "title": tpl["title"],
        "question": q_rendered,
        "variables_rendered": vars_picked,
        "unit": "numeric",
    }


@router.post("/evaluate")
def evaluate_student_answer(
    payload: EvaluateRequest, session: AuthenticatedSession
) -> Dict[str, Any]:
    """Evaluate a minted variant with ownership binding."""
    tenant = session_tenant_id(session)

    if persist.use_durable(feature="quiz algorithmic"):
        row = persist.fetchone(
            tenant,
            """
            SELECT id, tenant_id, template_key, expression_template, variable_ranges,
                   tolerance_pct, variant_id, student_id, doc
            FROM algorithmic_questions
            WHERE variant_id = %s
            """,
            (payload.variant_id,),
            feature="quiz algorithmic",
        )
        rec = _row_to_variant(row) if row else None
    else:
        require_ephemeral_bf("quiz algorithmic")
        rec = _MINTED_STORE.get(resource_key(tenant, payload.variant_id))

    if not rec:
        raise AppApiError(
            "Question variant expired or invalid",
            code="not_found",
            status_code=404,
        )

    owner = str(rec.get("student_id") or "").strip()
    if not owner:
        raise AppApiError(
            "Cannot evaluate variant without ownership binding",
            code="forbidden",
            status_code=403,
        )

    caller = session_subject(session)
    if caller != owner and not is_staff(session):
        raise AppApiError(
            "Cannot evaluate another learner's variant",
            code="forbidden",
            status_code=403,
        )

    target = float(rec["correct_answer"])
    tol = float(rec["tolerance_pct"]) / 100.0
    diff = abs(payload.student_answer - target)
    max_allowed_diff = max(abs(target * tol), 0.05)
    is_correct = diff <= max_allowed_diff

    return {
        "ok": True,
        "variant_id": payload.variant_id,
        "is_correct": is_correct,
        "submitted_answer": payload.student_answer,
        "correct_answer": target,
        "error_margin_pct": (
            round((diff / abs(target)) * 100, 2) if target != 0 else 0.0
        ),
        "feedback": (
            "Correct! Mathematical solution confirmed within acceptable scientific tolerance."
            if is_correct
            else f"Incorrect. Target value was {target:.2f}."
        ),
    }
