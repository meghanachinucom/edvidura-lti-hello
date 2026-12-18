"""Phase 2.5 enterprise / engine RLS proofs. Require Postgres as edvidura_app."""
from __future__ import annotations

import os
from uuid import uuid4

import pytest

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://edvidura_app:edvidura_app@127.0.0.1:5433/edvidura",
)

from app import db  # noqa: E402
from app.modules.isolation.proofs import (  # noqa: E402
    prove_enterprise_table_isolation,
    prove_institutions_students_isolation,
)
from app.modules.tenancy import TENANT_A_ID, TENANT_B_ID  # noqa: E402


def _db_required() -> bool:
    return os.getenv("CI", "").lower() in ("1", "true") or os.getenv(
        "REQUIRE_DB", ""
    ).lower() in ("1", "true", "yes")


def _db_reachable() -> bool:
    try:
        with db.connect() as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001
        return False


def _table_exists(name: str) -> bool:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT to_regclass(%s) IS NOT NULL AS ok",
            (f"public.{name}",),
        ).fetchone()
        return bool(row and row["ok"])


def _rls_forced(name: str) -> bool:
    with db.connect() as conn:
        row = conn.execute(
            """
            SELECT c.relrowsecurity AS rls, c.relforcerowsecurity AS force
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname = %s
            """,
            (name,),
        ).fetchone()
        return bool(row and row["rls"] and row["force"])


def _ensure_fixture_tenants() -> None:
    with db.connect() as conn:
        with conn.transaction():
            conn.execute(
                """
                INSERT INTO tenants (id, slug, name, status)
                VALUES
                  (%s::uuid, 'tenant-a', 'Tenant A', 'active'),
                  (%s::uuid, 'tenant-b', 'Tenant B (RLS fixture)', 'active')
                ON CONFLICT (id) DO UPDATE SET status = 'active'
                """,
                (TENANT_A_ID, TENANT_B_ID),
            )


@pytest.fixture(scope="module", autouse=True)
def _postgres_available():
    if not _db_reachable():
        if _db_required():
            pytest.fail(
                "Postgres not reachable as edvidura_app — Phase 2.5 RLS CI cannot pass"
            )
        pytest.skip("Postgres not reachable as edvidura_app (start db/ docker compose)")
    _ensure_fixture_tenants()
    yield


def test_app_role_not_bypassrls_phase25():
    with db.connect() as conn:
        row = conn.execute(
            """
            SELECT current_user AS usr, rolsuper, rolbypassrls
            FROM pg_roles WHERE rolname = current_user
            """
        ).fetchone()
    assert row["usr"] == "edvidura_app"
    assert row["rolsuper"] is False
    assert row["rolbypassrls"] is False


def _run_table_case(
    *,
    table: str,
    insert_sql: str,
    build_a,
    build_b,
    marker_col: str,
    marker_from_params,
) -> None:
    if not _table_exists(table):
        pytest.fail(f"Expected table {table} missing under REQUIRE_DB=1")
    if not _rls_forced(table):
        pytest.fail(f"Table {table} missing ENABLE+FORCE RLS after Phase 2.5 migration")

    marker = uuid4().hex[:10]
    params_a = build_a(marker, TENANT_A_ID)
    params_b = build_b(marker, TENANT_B_ID)
    forge = build_a(marker + "f", TENANT_B_ID)
    result = prove_enterprise_table_isolation(
        table=table,
        insert_sql=insert_sql,
        params_a=params_a,
        params_b=params_b,
        marker_col=marker_col,
        marker_a=marker_from_params(params_a),
        marker_b=marker_from_params(params_b),
        forge_tenant_params=forge,
    )
    assert result["ok"] is True, result


def test_rls_intelligent_agents():
    _run_table_case(
        table="intelligent_agents",
        insert_sql="""
            INSERT INTO intelligent_agents
                (id, tenant_id, rule_name, condition_expr, action_type)
            VALUES (%s::uuid, %s::uuid, %s, '{}'::jsonb, 'test')
        """,
        build_a=lambda m, tid: (str(uuid4()), tid, f"rule-a-{m}"),
        build_b=lambda m, tid: (str(uuid4()), tid, f"rule-b-{m}"),
        marker_col="rule_name",
        marker_from_params=lambda p: p[2],
    )


def test_rls_mastery_paths():
    _run_table_case(
        table="mastery_paths",
        insert_sql="""
            INSERT INTO mastery_paths
                (id, tenant_id, course_id, module_id,
                 support_branch, core_branch, enrichment_branch)
            VALUES (%s::uuid, %s::uuid, %s, %s,
                    '{}'::jsonb, '{}'::jsonb, '{}'::jsonb)
        """,
        build_a=lambda m, tid: (str(uuid4()), tid, f"course-a-{m}", f"mod-a-{m}"),
        build_b=lambda m, tid: (str(uuid4()), tid, f"course-b-{m}", f"mod-b-{m}"),
        marker_col="course_id",
        marker_from_params=lambda p: p[2],
    )


def test_rls_peer_reviews():
    _run_table_case(
        table="peer_reviews",
        insert_sql="""
            INSERT INTO peer_reviews
                (id, tenant_id, assignment_id, reviewer_hash, reviewee_hash, rubric_scores)
            VALUES (%s::uuid, %s::uuid, %s, 'r1', 'r2', '{}'::jsonb)
        """,
        build_a=lambda m, tid: (str(uuid4()), tid, f"asg-a-{m}"),
        build_b=lambda m, tid: (str(uuid4()), tid, f"asg-b-{m}"),
        marker_col="assignment_id",
        marker_from_params=lambda p: p[2],
    )


def test_rls_proctoring_incidents():
    _run_table_case(
        table="proctoring_incidents",
        insert_sql="""
            INSERT INTO proctoring_incidents
                (id, tenant_id, session_id, user_id, incident_type)
            VALUES (%s::uuid, %s::uuid, %s, 'u1', 'gaze')
        """,
        build_a=lambda m, tid: (str(uuid4()), tid, f"sess-a-{m}"),
        build_b=lambda m, tid: (str(uuid4()), tid, f"sess-b-{m}"),
        marker_col="session_id",
        marker_from_params=lambda p: p[2],
    )


def test_rls_verifiable_credentials():
    _run_table_case(
        table="verifiable_credentials",
        insert_sql="""
            INSERT INTO verifiable_credentials
                (id, tenant_id, credential_id, recipient_id, course_name,
                 claim_payload, signature_digest)
            VALUES (%s::uuid, %s::uuid, %s, 'r1', 'c', '{}'::jsonb, 'sig')
        """,
        build_a=lambda m, tid: (str(uuid4()), tid, f"cred-a-{m}"),
        build_b=lambda m, tid: (str(uuid4()), tid, f"cred-b-{m}"),
        marker_col="credential_id",
        marker_from_params=lambda p: p[2],
    )


def test_rls_book_chapter_beats():
    _run_table_case(
        table="book_chapter_beats",
        insert_sql="""
            INSERT INTO book_chapter_beats
                (id, tenant_id, manual_id, chapter_index, beat_index, title, narration_text)
            VALUES (%s::uuid, %s::uuid, %s, 0, 0, 't', 'n')
        """,
        build_a=lambda m, tid: (str(uuid4()), tid, f"manual-a-{m}"),
        build_b=lambda m, tid: (str(uuid4()), tid, f"manual-b-{m}"),
        marker_col="manual_id",
        marker_from_params=lambda p: p[2],
    )


def test_rls_learner_skill_mastery():
    _run_table_case(
        table="learner_skill_mastery",
        insert_sql="""
            INSERT INTO learner_skill_mastery
                (id, tenant_id, subject, skill_id, skill_name, parent_topic)
            VALUES (%s::uuid, %s::uuid, %s, %s, 'Skill', 'Topic')
        """,
        build_a=lambda m, tid: (str(uuid4()), tid, f"sub-a-{m}", f"sk-a-{m}"),
        build_b=lambda m, tid: (str(uuid4()), tid, f"sub-b-{m}", f"sk-b-{m}"),
        marker_col="subject",
        marker_from_params=lambda p: p[2],
    )


def test_rls_user_voice_preferences():
    _run_table_case(
        table="user_voice_preferences",
        insert_sql="""
            INSERT INTO user_voice_preferences (tenant_id, subject)
            VALUES (%s::uuid, %s)
        """,
        build_a=lambda m, tid: (tid, f"voice-a-{m}"),
        build_b=lambda m, tid: (tid, f"voice-b-{m}"),
        marker_col="subject",
        marker_from_params=lambda p: p[1],
    )


def test_institutions_students_rls():
    if not _table_exists("institutions") or not _table_exists("students"):
        pytest.fail("institutions/students missing under REQUIRE_DB=1")
    if not _rls_forced("institutions") or not _rls_forced("students"):
        pytest.fail("institutions/students missing FORCE RLS")
    result = prove_institutions_students_isolation()
    assert result["ok"] is True, result


def test_missing_tenant_context_fails_closed_on_enterprise():
    if not _table_exists("intelligent_agents"):
        pytest.fail("intelligent_agents missing")
    from psycopg import Error as PsycopgError

    with db.connect() as conn:
        with conn.transaction():
            n = conn.execute("SELECT count(*) AS n FROM intelligent_agents").fetchone()
            assert int(n["n"]) == 0
            with pytest.raises(PsycopgError):
                conn.execute(
                    """
                    INSERT INTO intelligent_agents
                        (tenant_id, rule_name, condition_expr, action_type)
                    VALUES (%s::uuid, 'no-ctx', '{}'::jsonb, 'x')
                    """,
                    (TENANT_A_ID,),
                )


def test_pooled_connection_does_not_retain_tenant_guc():
    if not _table_exists("intelligent_agents"):
        pytest.fail("intelligent_agents missing")
    marker = uuid4().hex[:10]
    rid = str(uuid4())
    with db.tenant_connection(TENANT_A_ID) as conn:
        conn.execute(
            """
            INSERT INTO intelligent_agents
                (id, tenant_id, rule_name, condition_expr, action_type)
            VALUES (%s::uuid, %s::uuid, %s, '{}'::jsonb, 'pool')
            """,
            (rid, TENANT_A_ID, f"pool-{marker}"),
        )
    with db.connect() as conn:
        with conn.transaction():
            rows = conn.execute(
                "SELECT id FROM intelligent_agents WHERE rule_name = %s",
                (f"pool-{marker}",),
            ).fetchall()
            assert rows == []
