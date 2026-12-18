"""BF-11: Cryptographic Verifiable Credentials.

Primary: ``verifiable_credentials`` (tenant RLS). HMAC-SHA256 signing preserved.
Dev/test memory fallback only when Postgres is unreachable and not production-like.

Identifier contract
-------------------
``credential_id`` uses a full UUID hex segment (128-bit) after a stable
display prefix. Inserts retry only on the credential_id unique constraint;
unrelated DB failures never retry and never surface SQL to clients.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    AuthenticatedSession,
    StaffSession,
    require_ephemeral_bf,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

logger = logging.getLogger("edvidura.credentials")

router = APIRouter(
    prefix="/api/v1/credentials", tags=["Cryptographic Verifiable Credentials"]
)

MIN_SIGNING_SECRET_LENGTH = 32

_CREDENTIALS_STORE: Dict[str, Dict[str, Any]] = {}


def _enforce_secret_strength(secret: str) -> str:
    if len(secret) < MIN_SIGNING_SECRET_LENGTH:
        raise AppApiError(
            (
                f"Credential signing secret must be at least "
                f"{MIN_SIGNING_SECRET_LENGTH} characters"
            ),
            code="signing_unconfigured",
            status_code=503,
        )
    return secret


def _signing_secret() -> str:
    from app.settings import get_settings

    settings = get_settings()
    dedicated = (getattr(settings, "credential_signing_secret", "") or "").strip()
    if dedicated:
        return _enforce_secret_strength(dedicated)
    receipt = (settings.receipt_signing_key or "").strip()
    if receipt:
        return _enforce_secret_strength(receipt)
    if settings.is_production_like:
        raise AppApiError(
            "Credential signing is not configured",
            code="signing_unconfigured",
            status_code=503,
        )
    fallback = (settings.session_secret or "").strip()
    if not fallback or fallback == "dev-only-change-me":
        raise AppApiError(
            "Set CREDENTIAL_SIGNING_SECRET (or RECEIPT_SIGNING_KEY) before minting",
            code="signing_unconfigured",
            status_code=503,
        )
    logger.warning(
        "credential_signing_using_session_secret",
        extra={"hint": "Set CREDENTIAL_SIGNING_SECRET for durable credentials"},
    )
    return _enforce_secret_strength(fallback)


def _compute_signature(payload: Dict[str, Any], *, secret: str) -> str:
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hmac.new(
        secret.encode("utf-8"), serialized, hashlib.sha256
    ).hexdigest()


def _new_credential_id() -> str:
    # Preserve display prefix; use full UUID hex for collision resistance.
    year = datetime.now(timezone.utc).year
    return f"EDV-RHS-{year}-{persist.new_resource_id().upper()}"


def _row_to_cred(row: Dict[str, Any]) -> Dict[str, Any]:
    claim = persist.as_json(row.get("claim_payload")) or {}
    if not isinstance(claim, dict):
        claim = {}
    doc = persist.as_json(row.get("doc")) or {}
    if not isinstance(doc, dict):
        doc = {}
    return {
        "credential_id": row["credential_id"],
        "tenant_id": str(row["tenant_id"]),
        "recipient_id": row["recipient_id"],
        "recipient_name": row.get("recipient_name")
        or claim.get("recipient_name")
        or "",
        "course_name": row["course_name"],
        "issuer": row.get("issuer")
        or doc.get("issuer")
        or "Riverside High School Academic Authority",
        "issued_at": claim.get("issued_at")
        or (
            row["issued_at"].isoformat()
            if hasattr(row.get("issued_at"), "isoformat")
            else str(row.get("issued_at") or "")
        ),
        "claim": claim,
        "signature_digest": row["signature_digest"],
        "qr_verification_url": row.get("qr_verification_url")
        or f"/receipts/verify?cid={row['credential_id']}",
    }


class MintCredentialRequest(BaseModel):
    recipient_id: str = "6"
    recipient_name: str = "Alice Nguyen"
    course_name: str = "Class 8 Algebra & Industrial Math"
    skills: List[str] = ["Solving Linear Equations", "Balance Scale Modeling"]
    mastery_level: int = 5
    tenant_id: Optional[str] = None  # ignored — session tenant wins


@router.post("/mint")
def mint_verifiable_credential(
    payload: MintCredentialRequest,
    session: StaffSession,
) -> Dict[str, Any]:
    secret = _signing_secret()
    tenant_id = session_tenant_id(session)
    claim_base = {
        "recipient_id": payload.recipient_id,
        "recipient_name": payload.recipient_name,
        "course": payload.course_name,
        "skills": payload.skills,
        "mastery_level": payload.mastery_level,
        "institution": "Riverside High School",
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "tenant_id": tenant_id,
    }
    issuer = "Riverside High School Academic Authority"

    if persist.use_durable(feature="credentials"):

        def _insert(cid: str) -> Dict[str, Any]:
            claim = dict(claim_base)
            sig = _compute_signature(claim, secret=secret)
            qr = f"/receipts/verify?cid={cid}"
            # Raw insert so UniqueViolation can be inspected for ID-only retries.
            persist.execute_raw(
                tenant_id,
                """
                INSERT INTO verifiable_credentials (
                    tenant_id, credential_id, recipient_id, course_name,
                    claim_payload, signature_digest, recipient_name, issuer,
                    qr_verification_url, doc
                ) VALUES (
                    %s::uuid, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s::jsonb
                )
                """,
                (
                    tenant_id,
                    cid,
                    payload.recipient_id,
                    payload.course_name,
                    persist.dumps(claim),
                    sig,
                    payload.recipient_name,
                    issuer,
                    qr,
                    persist.dumps({"issuer": issuer}),
                ),
            )
            return {
                "credential_id": cid,
                "tenant_id": tenant_id,
                "recipient_id": payload.recipient_id,
                "recipient_name": payload.recipient_name,
                "course_name": payload.course_name,
                "issuer": issuer,
                "issued_at": claim["issued_at"],
                "claim": claim,
                "signature_digest": sig,
                "qr_verification_url": qr,
            }

        cred = persist.insert_with_id_retry(
            feature="credentials",
            constraint_substr="credential_id",
            mint_id=_new_credential_id,
            insert=_insert,
        )
    else:
        require_ephemeral_bf("credentials")
        cid = _new_credential_id()
        claim = dict(claim_base)
        sig = _compute_signature(claim, secret=secret)
        qr = f"/receipts/verify?cid={cid}"
        cred = {
            "credential_id": cid,
            "tenant_id": tenant_id,
            "recipient_id": payload.recipient_id,
            "recipient_name": payload.recipient_name,
            "course_name": payload.course_name,
            "issuer": issuer,
            "issued_at": claim["issued_at"],
            "claim": claim,
            "signature_digest": sig,
            "qr_verification_url": qr,
        }
        _CREDENTIALS_STORE[cid] = cred

    return {
        "ok": True,
        "credential": cred,
        "status": "Cryptographically signed and minted.",
    }


@router.get("/verify/{id}")
def verify_credential(id: str, session: AuthenticatedSession) -> Dict[str, Any]:
    secret = _signing_secret()
    tenant_id = session_tenant_id(session)
    cred: Dict[str, Any] | None = None
    if persist.use_durable(feature="credentials"):
        row = persist.fetchone(
            tenant_id,
            """
            SELECT credential_id, tenant_id, recipient_id, course_name,
                   claim_payload, signature_digest, recipient_name, issuer,
                   qr_verification_url, issued_at, doc
            FROM verifiable_credentials
            WHERE credential_id = %s
            """,
            (id,),
        )
        if row:
            cred = _row_to_cred(row)
    else:
        require_ephemeral_bf("credentials")
        cred = _CREDENTIALS_STORE.get(id)
        if cred and str(cred.get("tenant_id") or "") != tenant_id:
            cred = None

    if not cred:
        return {
            "ok": False,
            "valid": False,
            "reason": "Credential ID not found in ledger.",
        }

    expected = _compute_signature(cred.get("claim") or {}, secret=secret)
    authentic = hmac.compare_digest(expected, str(cred.get("signature_digest") or ""))
    return {
        "ok": True,
        "valid": authentic,
        "credential_id": cred["credential_id"],
        "recipient_name": cred["recipient_name"],
        "course_name": cred["course_name"],
        "issuer": cred["issuer"],
        "issued_at": cred["issued_at"],
        "claim": cred["claim"],
        "signature_verified": authentic,
        "tamper_status": (
            "Cryptographically Authentic (0 modifications detected)"
            if authentic
            else "Signature mismatch"
        ),
    }
