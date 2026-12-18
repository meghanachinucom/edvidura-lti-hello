"""Postgres access helpers with tenant-scoped RLS session variable."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from app.settings import get_settings


def connect() -> psycopg.Connection:
    return psycopg.connect(
        get_settings().database_url,
        row_factory=dict_row,
        connect_timeout=5,
    )


def ping() -> bool:
    """True when Postgres accepts a connection and answers SELECT 1."""
    with connect() as conn:
        row = conn.execute("SELECT 1 AS ok").fetchone()
        return bool(row and int(row["ok"]) == 1)


@contextmanager
def tenant_connection(tenant_id: UUID | str) -> Iterator[psycopg.Connection]:
    """Open a connection and SET LOCAL app.tenant_id for RLS on tenant-owned tables."""
    tid = str(tenant_id)
    with connect() as conn:
        with conn.transaction():
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tid,))
            yield conn


@contextmanager
def capability_connection() -> Iterator[psycopg.Connection]:
    """Allow PK/token lookups on capability tables without listing other tenants.

    Sets ``app.capability_lookup=1`` for the transaction. Inserts still require
    ``tenant_connection`` (WITH CHECK does not allow capability-only inserts).
    """
    with connect() as conn:
        with conn.transaction():
            conn.execute(
                "SELECT set_config('app.capability_lookup', '1', true)"
            )
            yield conn


@contextmanager
def with_tenant(tenant_id: UUID | str) -> Iterator[psycopg.Connection]:
    """Alias for tenant_connection — preferred name for new call sites."""
    with tenant_connection(tenant_id) as conn:
        yield conn


def fetch_all_active_platforms() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT p.*, t.slug AS tenant_slug, t.name AS tenant_name
            FROM lti_platforms p
            JOIN tenants t ON t.id = p.tenant_id
            WHERE p.active = TRUE AND t.status = 'active'
            ORDER BY t.slug, p.issuer
            """
        ).fetchall()
        return list(rows)


def find_platform(issuer: str, client_id: str) -> dict[str, Any] | None:
    issuer = issuer.rstrip("/")
    with connect() as conn:
        row = conn.execute(
            """
            SELECT p.*, t.slug AS tenant_slug, t.name AS tenant_name
            FROM lti_platforms p
            JOIN tenants t ON t.id = p.tenant_id
            WHERE p.active = TRUE
              AND t.status = 'active'
              AND rtrim(p.issuer, '/') = %s
              AND p.client_id = %s
            LIMIT 1
            """,
            (issuer, client_id),
        ).fetchone()
        return dict(row) if row else None


def platform_allows_deployment(platform: dict[str, Any], deployment_id: str | None) -> bool:
    allowed = list(platform.get("deployment_ids") or [])
    if not allowed:
        return True
    if deployment_id is None:
        return False
    return deployment_id in allowed


def insert_launch_event(
    *,
    tenant_id: UUID | str,
    subject: str,
    roles: str,
    course_label: str,
    raw_claims: dict[str, Any],
) -> dict[str, Any]:
    import json

    with tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            INSERT INTO launch_events (tenant_id, subject, roles, course_label, raw_claims)
            VALUES (%s, %s, %s, %s, %s::jsonb)
            RETURNING id, tenant_id, subject, roles, course_label, created_at
            """,
            (
                str(tenant_id),
                subject,
                roles,
                course_label,
                json.dumps(raw_claims),
            ),
        ).fetchone()
        return dict(row)


def list_launch_events_for_tenant(tenant_id: UUID | str) -> list[dict[str, Any]]:
    with tenant_connection(tenant_id) as conn:
        rows = conn.execute(
            """
            SELECT id, tenant_id, subject, roles, course_label, created_at
            FROM launch_events
            ORDER BY created_at DESC
            LIMIT 50
            """
        ).fetchall()
        return list(rows)


def count_launch_events_visible(tenant_id: UUID | str) -> int:
    with tenant_connection(tenant_id) as conn:
        row = conn.execute("SELECT count(*) AS n FROM launch_events").fetchone()
        return int(row["n"])


def insert_quiz_attempt(
    *,
    tenant_id: UUID | str,
    subject: str,
    learner_name: str,
    course_label: str,
    score: int,
    max_score: int,
    answers: dict[str, Any],
    grade_sent: bool = False,
    grade_error: str | None = None,
) -> dict[str, Any]:
    import json

    with tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            INSERT INTO quiz_attempts (
                tenant_id, subject, learner_name, course_label,
                score, max_score, answers, grade_sent, grade_error
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
            RETURNING id, tenant_id, subject, learner_name, course_label,
                      score, max_score, answers, grade_sent, grade_error, created_at
            """,
            (
                str(tenant_id),
                subject,
                learner_name,
                course_label,
                score,
                max_score,
                json.dumps(answers),
                grade_sent,
                grade_error,
            ),
        ).fetchone()
        return dict(row)


def get_quiz_attempt(tenant_id: UUID | str, attempt_id: UUID | str) -> dict[str, Any] | None:
    with tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            SELECT id, tenant_id, subject, learner_name, course_label,
                   score, max_score, answers, grade_sent, grade_error, created_at
            FROM quiz_attempts
            WHERE id = %s
            """,
            (str(attempt_id),),
        ).fetchone()
        return dict(row) if row else None


def list_quiz_attempts_for_tenant(
    tenant_id: UUID | str,
    *,
    limit: int = 200,
    course_label: str | None = None,
    course_labels: set[str] | list[str] | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    subjects: set[str] | list[str] | None = None,
    name_keys: set[str] | list[str] | None = None,
) -> list[dict[str, Any]]:
    clauses = ["TRUE"]
    params: list[Any] = []
    label_needles: list[str] = []
    if course_label and str(course_label).strip():
        label_needles.append(str(course_label).strip())
    if course_labels:
        for lab in course_labels:
            s = str(lab or "").strip()
            if s and s not in label_needles:
                label_needles.append(s)
    if len(label_needles) == 1:
        clauses.append("course_label ILIKE %s")
        params.append(f"%{label_needles[0]}%")
    elif len(label_needles) > 1:
        parts = []
        for lab in label_needles:
            parts.append("course_label ILIKE %s")
            params.append(f"%{lab}%")
        clauses.append("(" + " OR ".join(parts) + ")")
    if date_from:
        clauses.append("created_at::date >= %s::date")
        params.append(date_from.strip())
    if date_to:
        clauses.append("created_at::date <= %s::date")
        params.append(date_to.strip())
    where = " AND ".join(clauses)
    params.append(limit)
    with tenant_connection(tenant_id) as conn:
        rows = conn.execute(
            f"""
            SELECT id, tenant_id, subject, learner_name, course_label,
                   score, max_score, grade_sent, grade_error, created_at
            FROM quiz_attempts
            WHERE {where}
            ORDER BY created_at DESC
            LIMIT %s
            """,
            tuple(params),
        ).fetchall()
        out = [dict(r) for r in rows]
    if subjects is not None or name_keys is not None:
        sub_set = {str(s).strip().lower() for s in (subjects or []) if str(s).strip()}
        name_set = {str(n).strip().lower() for n in (name_keys or []) if str(n).strip()}
        filtered = []
        for r in out:
            sub = str(r.get("subject") or "").strip().lower()
            name = str(r.get("learner_name") or "").strip().lower()
            if sub in sub_set or name in name_set:
                filtered.append(r)
        out = filtered
    return out


def quiz_attempt_class_summary(
    tenant_id: UUID | str,
    *,
    limit: int = 200,
    course_label: str | None = None,
    course_labels: set[str] | list[str] | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    subjects: set[str] | list[str] | None = None,
    name_keys: set[str] | list[str] | None = None,
) -> dict[str, Any]:
    """Aggregates + per-learner best score for teacher class results."""
    rows = list_quiz_attempts_for_tenant(
        tenant_id,
        limit=limit,
        course_label=course_label,
        course_labels=course_labels,
        date_from=date_from,
        date_to=date_to,
        subjects=subjects,
        name_keys=name_keys,
    )
    if not rows:
        return {
            "attempts": [],
            "total_attempts": 0,
            "learner_count": 0,
            "avg_percent": None,
            "pass_rate": None,
            "synced_count": 0,
            "learners": [],
            "course_labels": [],
        }
    percents: list[float] = []
    synced = 0
    by_subject: dict[str, dict[str, Any]] = {}
    labels: set[str] = set()
    for r in rows:
        label = str(r.get("course_label") or "").strip()
        if label:
            labels.add(label)
        max_score = int(r.get("max_score") or 0) or 1
        score = int(r.get("score") or 0)
        pct = 100.0 * score / max_score
        percents.append(pct)
        if r.get("grade_sent"):
            synced += 1
        sub = str(r.get("subject") or "")
        name = str(r.get("learner_name") or sub or "Learner")
        cur = by_subject.get(sub)
        if cur is None:
            by_subject[sub] = {
                "subject": sub,
                "learner_name": name,
                "best_score": score,
                "best_max": max_score,
                "best_percent": int(round(pct)),
                "best_at": r.get("created_at"),
                "best_attempt_id": str(r["id"]),
                "attempts": 1,
                "grade_sent": bool(r.get("grade_sent")),
                "course_label": label,
            }
        else:
            cur["attempts"] = int(cur["attempts"]) + 1
            if score > int(cur["best_score"]):
                cur["best_score"] = score
                cur["best_max"] = max_score
                cur["best_percent"] = int(round(pct))
                cur["best_at"] = r.get("created_at")
                cur["best_attempt_id"] = str(r["id"])
                cur["grade_sent"] = bool(r.get("grade_sent"))
                cur["learner_name"] = name
                cur["course_label"] = label

    learners = sorted(
        by_subject.values(),
        key=lambda x: (-int(x["best_percent"]), str(x["learner_name"]).lower()),
    )
    passed = sum(1 for L in learners if int(L["best_percent"]) >= 60)
    avg = int(round(sum(percents) / len(percents))) if percents else None
    return {
        "attempts": rows,
        "total_attempts": len(rows),
        "learner_count": len(learners),
        "avg_percent": avg,
        "pass_rate": int(round(100 * passed / len(learners))) if learners else None,
        "synced_count": synced,
        "learners": learners,
        "course_labels": sorted(labels),
    }


def set_platform_active(*, platform_id: UUID | str, active: bool) -> dict[str, Any] | None:
    with connect() as conn:
        with conn.transaction():
            row = conn.execute(
                """
                UPDATE lti_platforms
                SET active = %s
                WHERE id = %s
                RETURNING id, tenant_id, issuer, client_id, deployment_ids, active, created_at
                """,
                (bool(active), str(platform_id)),
            ).fetchone()
            return dict(row) if row else None


def update_quiz_attempt_grade(
    *,
    tenant_id: UUID | str,
    attempt_id: UUID | str,
    grade_sent: bool,
    grade_error: str | None,
) -> None:
    with tenant_connection(tenant_id) as conn:
        conn.execute(
            """
            UPDATE quiz_attempts
            SET grade_sent = %s, grade_error = %s
            WHERE id = %s
            """,
            (grade_sent, grade_error, str(attempt_id)),
        )


def save_launch_snapshot(
    *,
    launch_id: str,
    tenant_id: UUID | str | None,
    launch_data: dict[str, Any],
) -> None:
    import json

    if not tenant_id:
        raise ValueError("tenant_id is required to persist launch snapshots under RLS")

    with tenant_connection(tenant_id) as conn:
        conn.execute(
            """
            INSERT INTO lti_launch_snapshots (launch_id, tenant_id, launch_data)
            VALUES (%s, %s, %s::jsonb)
            ON CONFLICT (launch_id) DO UPDATE SET
                tenant_id = EXCLUDED.tenant_id,
                launch_data = EXCLUDED.launch_data,
                created_at = now()
            """,
            (launch_id, str(tenant_id), json.dumps(launch_data)),
        )


def get_launch_snapshot(launch_id: str) -> dict[str, Any] | None:
    """Load launch JWT body. Window is 24h so AGS survives a school day + reload."""
    with capability_connection() as conn:
        row = conn.execute(
            """
            SELECT launch_data
            FROM lti_launch_snapshots
            WHERE launch_id = %s
              AND created_at > now() - interval '24 hours'
            """,
            (launch_id,),
        ).fetchone()
        if not row:
            return None
        data = row["launch_data"]
        if isinstance(data, dict):
            return dict(data)
        if isinstance(data, str):
            import json

            parsed = json.loads(data)
            return dict(parsed) if isinstance(parsed, dict) else None
        return None


def touch_launch_snapshot(launch_id: str, *, tenant_id: UUID | str | None = None) -> bool:
    """Slide snapshot TTL while the learner is still active (quiz/coach)."""
    lid = str(launch_id or "").strip()
    if not lid:
        return False
    try:
        if tenant_id:
            with tenant_connection(tenant_id) as conn:
                cur = conn.execute(
                    """
                    UPDATE lti_launch_snapshots
                    SET created_at = now()
                    WHERE launch_id = %s
                    """,
                    (lid,),
                )
                return bool(getattr(cur, "rowcount", 0))
        with capability_connection() as conn:
            cur = conn.execute(
                """
                UPDATE lti_launch_snapshots
                SET created_at = now()
                WHERE launch_id = %s
                """,
                (lid,),
            )
            return bool(getattr(cur, "rowcount", 0))
    except Exception:  # noqa: BLE001
        return False


def save_quiz_context(token: str, context: dict[str, Any], *, ttl_sec: int = 3600) -> None:
    """Persist quiz session token so submit survives uvicorn --reload."""
    import json

    tenant_id = context.get("tenant_id")
    if not tenant_id:
        raise ValueError("quiz context requires tenant_id for RLS")

    with tenant_connection(tenant_id) as conn:
        conn.execute(
            """
            INSERT INTO quiz_session_tokens (token, tenant_id, context, expires_at)
            VALUES (%s, %s, %s::jsonb, now() + (%s || ' seconds')::interval)
            ON CONFLICT (token) DO UPDATE SET
                tenant_id = EXCLUDED.tenant_id,
                context = EXCLUDED.context,
                expires_at = EXCLUDED.expires_at
            """,
            (token, str(tenant_id), json.dumps(context), str(int(ttl_sec))),
        )


def delete_quiz_context(token: str, *, tenant_id: str) -> None:
    with tenant_connection(tenant_id) as conn:
        conn.execute("DELETE FROM quiz_session_tokens WHERE token = %s", (token,))


def revoke_session_token(token_hash: str, *, ttl_sec: int) -> None:
    """Record a revoked learner token by SHA-256 hash (shared by every instance)."""
    with connect() as conn:
        with conn.transaction():
            conn.execute(
                """
                INSERT INTO shared_cache (cache_key, payload, expires_at)
                VALUES (%s, '{"t": "json", "v": true}'::jsonb,
                        now() + (%s || ' seconds')::interval)
                ON CONFLICT (cache_key) DO UPDATE SET
                    payload = EXCLUDED.payload,
                    expires_at = GREATEST(shared_cache.expires_at, EXCLUDED.expires_at)
                """,
                (f"revoked_token:{token_hash}", str(int(ttl_sec))),
            )


def is_session_token_revoked(token_hash: str) -> bool:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT 1 AS revoked
            FROM shared_cache
            WHERE cache_key = %s
              AND (expires_at IS NULL OR expires_at > now())
            """,
            (f"revoked_token:{token_hash}",),
        ).fetchone()
    return row is not None


def get_quiz_context(token: str) -> dict[str, Any] | None:
    with capability_connection() as conn:
        row = conn.execute(
            """
            SELECT context
            FROM quiz_session_tokens
            WHERE token = %s
              AND expires_at > now()
            """,
            (token,),
        ).fetchone()
        if not row:
            return None
        data = row["context"]
        if isinstance(data, dict):
            return dict(data)
        if isinstance(data, str):
            import json

            parsed = json.loads(data)
            return dict(parsed) if isinstance(parsed, dict) else None
        return None


def upsert_platform(
    *,
    tenant_id: str,
    issuer: str,
    client_id: str,
    deployment_ids: list[str],
    auth_login_url: str,
    auth_token_url: str,
    key_set_url: str,
) -> dict[str, Any]:
    with connect() as conn:
        with conn.transaction():
            has_last_launch = conn.execute(
                """
                SELECT 1
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'lti_platforms'
                  AND column_name = 'last_launch_at'
                """
            ).fetchone()
            returning = (
                "id, tenant_id, issuer, client_id, deployment_ids, "
                "auth_login_url, auth_token_url, key_set_url, active, "
                + ("last_launch_at, " if has_last_launch else "")
                + "created_at"
            )
            row = conn.execute(
                f"""
                INSERT INTO lti_platforms (
                    tenant_id, issuer, client_id, deployment_ids,
                    auth_login_url, auth_token_url, key_set_url, active
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                ON CONFLICT (issuer, client_id) DO UPDATE SET
                    tenant_id = EXCLUDED.tenant_id,
                    deployment_ids = EXCLUDED.deployment_ids,
                    auth_login_url = EXCLUDED.auth_login_url,
                    auth_token_url = EXCLUDED.auth_token_url,
                    key_set_url = EXCLUDED.key_set_url,
                    active = TRUE
                RETURNING {returning}
                """,
                (
                    tenant_id,
                    issuer.rstrip("/"),
                    client_id,
                    deployment_ids,
                    auth_login_url,
                    auth_token_url,
                    key_set_url,
                ),
            ).fetchone()
            data = dict(row)
            data.setdefault("last_launch_at", None)
            return data


def touch_platform_last_launch(*, issuer: str, client_id: str) -> None:
    """Record a successful LTI launch for onboarding status."""
    with connect() as conn:
        with conn.transaction():
            conn.execute(
                """
                UPDATE lti_platforms
                SET last_launch_at = now()
                WHERE rtrim(issuer, '/') = %s
                  AND client_id = %s
                  AND active = TRUE
                """,
                (issuer.rstrip("/"), client_id),
            )


def list_platforms_for_tenant(tenant_id: UUID | str) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, tenant_id, issuer, client_id, deployment_ids,
                   auth_login_url, auth_token_url, key_set_url,
                   active, last_launch_at, created_at
            FROM lti_platforms
            WHERE tenant_id = %s
            ORDER BY created_at DESC
            """,
            (str(tenant_id),),
        ).fetchall()
        return list(rows)


def list_all_platforms() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT p.id, p.tenant_id, t.slug AS tenant_slug, t.name AS tenant_name,
                   p.issuer, p.client_id, p.deployment_ids,
                   p.auth_login_url, p.auth_token_url, p.key_set_url,
                   p.active, p.last_launch_at, p.created_at
            FROM lti_platforms p
            JOIN tenants t ON t.id = p.tenant_id
            ORDER BY t.slug, p.created_at DESC
            """
        ).fetchall()
        return list(rows)


def create_tenant(
    *,
    slug: str,
    name: str,
    status: str = "active",
    segment: str = "school",
    capabilities: dict[str, Any] | None = None,
    enabled_blocks: list[str] | None = None,
) -> dict[str, Any]:
    import json

    from app.modules.tenancy.blocks import parse_enabled_blocks
    from app.modules.tenancy.capabilities import (
        merge_capabilities,
        normalize_segment,
    )

    seg = normalize_segment(segment)
    caps = merge_capabilities(seg, capabilities)
    blocks = parse_enabled_blocks(enabled_blocks)
    with connect() as conn:
        with conn.transaction():
            row = conn.execute(
                """
                INSERT INTO tenants (
                    slug, name, status, segment, capabilities, enabled_blocks
                )
                VALUES (%s, %s, %s, %s, %s::jsonb, %s::jsonb)
                RETURNING id, slug, name, status, segment, capabilities,
                          enabled_blocks, created_at
                """,
                (
                    slug.strip().lower(),
                    name.strip(),
                    status,
                    seg,
                    json.dumps(caps),
                    json.dumps(blocks),
                ),
            ).fetchone()
            return dict(row)


def get_tenant_by_slug(slug: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT id, slug, name, status, segment, capabilities,
                   COALESCE(enabled_blocks, '[]'::jsonb) AS enabled_blocks,
                   COALESCE(preferred_state, '') AS preferred_state,
                   COALESCE(preferred_language, '') AS preferred_language,
                   created_at
            FROM tenants
            WHERE slug = %s
            """,
            (slug.strip().lower(),),
        ).fetchone()
        return dict(row) if row else None


def list_tenants() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, slug, name, status, segment, capabilities,
                   COALESCE(enabled_blocks, '[]'::jsonb) AS enabled_blocks,
                   COALESCE(preferred_state, '') AS preferred_state,
                   COALESCE(preferred_language, '') AS preferred_language,
                   created_at
            FROM tenants
            ORDER BY created_at ASC
            """
        ).fetchall()
        return list(rows)


def get_tenant(tenant_id: UUID | str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT id, slug, name, status, segment, capabilities,
                   COALESCE(enabled_blocks, '[]'::jsonb) AS enabled_blocks,
                   COALESCE(preferred_state, '') AS preferred_state,
                   COALESCE(preferred_language, '') AS preferred_language,
                   created_at
            FROM tenants
            WHERE id = %s
            """,
            (str(tenant_id),),
        ).fetchone()
        return dict(row) if row else None


def update_tenant_prefs(
    tenant_id: UUID | str,
    *,
    preferred_state: str | None = None,
    preferred_language: str | None = None,
) -> dict[str, Any] | None:
    """Set optional reader defaults (IN state / BCP-47 language)."""
    from app.modules.manuals.locales import normalize_state
    from app.modules.ai_tutor.voice import normalize_voice_lang

    existing = get_tenant(tenant_id) or {}
    state = (
        normalize_state(preferred_state)
        if preferred_state is not None
        else str(existing.get("preferred_state") or "")
    )
    if preferred_language is not None:
        lang = (
            normalize_voice_lang(preferred_language)
            if str(preferred_language).strip()
            else ""
        )
    else:
        lang = str(existing.get("preferred_language") or "")
    with connect() as conn:
        with conn.transaction():
            row = conn.execute(
                """
                UPDATE tenants
                SET preferred_state = %s, preferred_language = %s
                WHERE id = %s
                RETURNING id, slug, name, status, segment, capabilities,
                          preferred_state, preferred_language, created_at
                """,
                (state, lang, str(tenant_id)),
            ).fetchone()
            return dict(row) if row else None


def update_tenant_name(
    tenant_id: UUID | str,
    *,
    name: str,
) -> dict[str, Any] | None:
    """Rename a tenant (sales display name for the client)."""
    cleaned = (name or "").strip()
    if len(cleaned) < 2 or len(cleaned) > 200:
        raise ValueError("Client name must be 2–200 characters")
    with connect() as conn:
        with conn.transaction():
            row = conn.execute(
                """
                UPDATE tenants
                SET name = %s
                WHERE id = %s
                RETURNING id, slug, name, status, segment, capabilities,
                          COALESCE(enabled_blocks, '[]'::jsonb) AS enabled_blocks,
                          created_at
                """,
                (cleaned, str(tenant_id)),
            ).fetchone()
            return dict(row) if row else None


def update_tenant_segment(
    tenant_id: UUID | str,
    *,
    segment: str,
    capabilities: dict[str, Any] | None = None,
    reset_capabilities: bool = True,
) -> dict[str, Any] | None:
    """Set segment; by default refresh capabilities to segment defaults."""
    import json

    from app.modules.tenancy.capabilities import (
        merge_capabilities,
        normalize_segment,
    )

    seg = normalize_segment(segment)
    if reset_capabilities or capabilities is not None:
        caps = merge_capabilities(seg, capabilities if not reset_capabilities else None)
    else:
        existing = get_tenant(tenant_id) or {}
        caps = merge_capabilities(seg, existing.get("capabilities"))
    with connect() as conn:
        with conn.transaction():
            row = conn.execute(
                """
                UPDATE tenants
                SET segment = %s, capabilities = %s::jsonb
                WHERE id = %s
                RETURNING id, slug, name, status, segment, capabilities,
                          COALESCE(enabled_blocks, '[]'::jsonb) AS enabled_blocks,
                          created_at
                """,
                (seg, json.dumps(caps), str(tenant_id)),
            ).fetchone()
            return dict(row) if row else None


def update_tenant_blocks(
    tenant_id: UUID | str,
    *,
    block_ids: list[str] | None = None,
    preset: str | None = None,
    segment: str | None = None,
    replace: bool = True,
) -> dict[str, Any]:
    """Apply Lego block selection; writes enabled_blocks + derived capabilities.

    Returns {tenant, merge} where merge includes warnings / unavailable.
    """
    import json

    from app.modules.tenancy.blocks import merge_blocks
    from app.modules.tenancy.capabilities import normalize_segment

    existing = get_tenant(tenant_id)
    if not existing:
        return {"tenant": None, "merge": None}

    seg = normalize_segment(segment if segment is not None else existing.get("segment"))
    merge = merge_blocks(seg, block_ids, preset=preset, replace=replace)
    with connect() as conn:
        with conn.transaction():
            row = conn.execute(
                """
                UPDATE tenants
                SET segment = %s,
                    capabilities = %s::jsonb,
                    enabled_blocks = %s::jsonb
                WHERE id = %s
                RETURNING id, slug, name, status, segment, capabilities,
                          enabled_blocks, created_at
                """,
                (
                    seg,
                    json.dumps(merge["capabilities"]),
                    json.dumps(merge["enabled_blocks"]),
                    str(tenant_id),
                ),
            ).fetchone()
            return {"tenant": dict(row) if row else None, "merge": merge}


def set_tenant_blocks(
    tenant_id: UUID | str,
    *,
    enabled_blocks: list[str],
    capabilities: dict[str, bool],
) -> dict[str, Any] | None:
    """Persist an already-merged block selection + capability flags verbatim."""
    import json

    with connect() as conn:
        with conn.transaction():
            row = conn.execute(
                """
                UPDATE tenants
                SET capabilities = %s::jsonb,
                    enabled_blocks = %s::jsonb
                WHERE id = %s
                RETURNING id, slug, name, status, segment, capabilities,
                          enabled_blocks, created_at
                """,
                (json.dumps(capabilities), json.dumps(enabled_blocks), str(tenant_id)),
            ).fetchone()
            return dict(row) if row else None


def create_institution(
    *,
    tenant_id: UUID | str,
    institution_code: str,
    institution_name: str,
    issuer: str,
    client_id: str,
    deployment_ids: list[str] | None = None,
    status: str = "active",
) -> dict[str, Any]:
    if deployment_ids is None:
        deployment_ids = ["1"]
    with tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            INSERT INTO institutions (
                tenant_id, institution_code, institution_name,
                issuer, client_id, deployment_ids, status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id, tenant_id, institution_code, institution_name,
                      issuer, client_id, deployment_ids, status, created_at
            """,
            (
                str(tenant_id),
                institution_code,
                institution_name,
                issuer,
                client_id,
                deployment_ids,
                status,
            ),
        ).fetchone()
        return dict(row)


def get_institution(
    institution_id: UUID | str,
    *,
    tenant_id: UUID | str,
) -> dict[str, Any] | None:
    """Fetch institution under authenticated tenant context (RLS)."""
    with tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            SELECT id, tenant_id, institution_code, institution_name,
                   issuer, client_id, deployment_ids, status, created_at
            FROM institutions
            WHERE id = %s
            """,
            (str(institution_id),),
        ).fetchone()
        return dict(row) if row else None


def get_institution_by_code(
    institution_code: str,
    *,
    tenant_id: UUID | str,
) -> dict[str, Any] | None:
    with tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            SELECT id, tenant_id, institution_code, institution_name,
                   issuer, client_id, deployment_ids, status, created_at
            FROM institutions
            WHERE institution_code = %s
            """,
            (institution_code,),
        ).fetchone()
        return dict(row) if row else None


def list_institutions(
    *,
    tenant_id: UUID | str | None = None,
) -> list[dict[str, Any]]:
    """List institutions for one tenant, or all tenants via per-tenant RLS scans.

    Cross-tenant ops listing never uses BYPASSRLS: it walks the ``tenants``
    catalog (platform table) and opens a tenant-scoped connection per tenant.
    """
    if tenant_id is not None:
        with tenant_connection(tenant_id) as conn:
            rows = conn.execute(
                """
                SELECT id, tenant_id, institution_code, institution_name,
                       issuer, client_id, deployment_ids, status, created_at
                FROM institutions
                ORDER BY created_at DESC
                """
            ).fetchall()
            return list(rows)

    out: list[dict[str, Any]] = []
    for tenant in list_tenants():
        out.extend(list_institutions(tenant_id=tenant["id"]))
    out.sort(key=lambda r: r.get("created_at") or "", reverse=True)
    return out


def create_student(
    *,
    tenant_id: UUID | str,
    institution_id: UUID | str,
    student_code: str,
    name: str,
    email: str,
    status: str = "active",
) -> dict[str, Any]:
    with tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            INSERT INTO students (
                tenant_id, institution_id, student_code, name, email, status
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id, tenant_id, institution_id, student_code, name, email,
                      status, created_at
            """,
            (
                str(tenant_id),
                str(institution_id),
                student_code,
                name,
                email,
                status,
            ),
        ).fetchone()
        return dict(row)


def get_student(
    student_id: UUID | str,
    *,
    tenant_id: UUID | str,
) -> dict[str, Any] | None:
    with tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            SELECT id, tenant_id, institution_id, student_code, name, email,
                   status, created_at
            FROM students
            WHERE id = %s
            """,
            (str(student_id),),
        ).fetchone()
        return dict(row) if row else None


def get_student_by_institution_and_code(
    institution_id: UUID | str,
    student_code: str,
    *,
    tenant_id: UUID | str,
) -> dict[str, Any] | None:
    with tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            SELECT id, tenant_id, institution_id, student_code, name, email,
                   status, created_at
            FROM students
            WHERE institution_id = %s AND student_code = %s
            """,
            (str(institution_id), student_code),
        ).fetchone()
        return dict(row) if row else None


def list_students(
    *,
    tenant_id: UUID | str | None = None,
    institution_id: UUID | str | None = None,
) -> list[dict[str, Any]]:
    """List students under tenant RLS. Cross-tenant ops walks ``tenants``."""
    if tenant_id is not None:
        with tenant_connection(tenant_id) as conn:
            if institution_id:
                rows = conn.execute(
                    """
                    SELECT id, tenant_id, institution_id, student_code, name, email,
                           status, created_at
                    FROM students
                    WHERE institution_id = %s
                    ORDER BY created_at DESC
                    """,
                    (str(institution_id),),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, tenant_id, institution_id, student_code, name, email,
                           status, created_at
                    FROM students
                    ORDER BY created_at DESC
                    """
                ).fetchall()
            return list(rows)

    out: list[dict[str, Any]] = []
    for tenant in list_tenants():
        out.extend(
            list_students(
                tenant_id=tenant["id"],
                institution_id=institution_id,
            )
        )
    out.sort(key=lambda r: r.get("created_at") or "", reverse=True)
    return out


