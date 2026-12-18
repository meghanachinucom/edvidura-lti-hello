"""Explicit classifications for process-local module-level stores.

Group 5 durability closure requires every AST-scanned process-local name to be
classified here. The static audit test fails on unclassified discoveries.

Classifications
--------------
durable_gated
    Mutable business store retained only behind ``use_durable`` /
    ``require_ephemeral_bf`` (production uses PostgreSQL).
immutable_catalogue
    Static curriculum/config alias or empty ranking map; not learner PII.
disposable_cache
    Loss-tolerant cache; not an authorization or ledger source of truth.
temporary_request
    Request/process helper that is not cross-request business truth.
platform_workflow_gated
    Non-tenant workflow state behind durable/ephemeral gates (e.g. studio jobs).
"""
from __future__ import annotations

# Patterns scanned by the static audit (module-level Assign / AnnAssign targets).
SCAN_NAME_RE = (
    r"^(_MEM_|_IN_MEMORY_|_STORE|_CACHE|_JOBS|_QUEUE|_REGISTRY|"
    r"_LEDGER|_ASSIGNMENTS|_INCIDENTS|_SUBMISSIONS|_RULES|_CREDENTIALS|"
    r"_CHANGE_LOG|_SERVER_VECTOR|_MINTED|_BENCHMARK|_BLUEPRINT|"
    r"_COMPLIANCE|_EVENT_STREAM|_EPHEMERAL_|_SUMMARIES|_TRANSLATION|"
    r"_STUDENT_SCORES|_EPHEMERAL_QUIZ)"
)

# key: "module.path:VARIABLE" — must match live AST discoveries.
CLASSIFICATIONS: dict[str, str] = {
    # --- Group 1–4 durable-gated ephemeral remnants ---
    "app.modules.adaptive.pathways:_MEM_PATHS": "durable_gated",
    "app.modules.adaptive.pathways:_STUDENT_SCORES": "durable_gated",
    "app.modules.mastery_tutor.service:_MEM_MASTERY": "durable_gated",
    "app.modules.learning_graph.service:_MEM_EVIDENCE": "durable_gated",
    "app.modules.learning_graph.service:_MEM_LINKS": "immutable_catalogue",
    "app.modules.voice_studio.service:_MEM_PREFS": "durable_gated",
    "app.modules.interactive_books.service:_MEM_BEATS": "durable_gated",
    "app.modules.interactive_books.synthesizer:_SUMMARIES_STORE": "durable_gated",
    "app.modules.video.service:_EPHEMERAL_TENANT_CUES": "durable_gated",
    "app.modules.workforce.transfer:_IN_MEMORY_TRANSFERS": "durable_gated",
    "app.modules.workforce.apprenticeship:_IN_MEMORY_FILINGS": "durable_gated",
    "app.modules.events.firehose:_EVENT_STREAM": "durable_gated",
    "app.modules.agents.engine:_RULES_STORE": "durable_gated",
    "app.modules.credentials.minter:_CREDENTIALS_STORE": "durable_gated",
    "app.modules.proctoring.service:_INCIDENTS_STORE": "durable_gated",
    "app.modules.peer_review.service:_ASSIGNMENTS": "durable_gated",
    "app.modules.credits.broker:_LEDGER_STORE": "durable_gated",
    "app.modules.grader.service:_SUBMISSIONS": "durable_gated",
    "app.modules.compliance.engine:_COMPLIANCE_RECORDS": "durable_gated",
    "app.modules.sync.crdt:_SERVER_VECTOR_CLOCK": "durable_gated",
    "app.modules.sync.crdt:_CHANGE_LOG": "durable_gated",
    "app.modules.tenancy.blueprint:_BLUEPRINT_REGISTRY": "durable_gated",
    "app.modules.quiz.algorithmic:_MINTED_STORE": "durable_gated",
    "app.modules.skills.benchmark:_BENCHMARK_PROFILES": "durable_gated",
    "app.modules.coach.quiz_minter:_MINTED_QUIZZES": "durable_gated",
    # --- Group 5 ---
    "app.modules.i18n.gateway:_TRANSLATION_CACHE": "durable_gated",
    "app.modules.papermorph.service:_JOBS": "platform_workflow_gated",
    "app.modules.quiz.personalized:_EPHEMERAL_QUIZ_SETTINGS": "durable_gated",
    # --- Immutable / empty ranking maps matched by scan ---
    "app.modules.tenancy.blocks:_QUEUE": "immutable_catalogue",
}

# Documented but not required to match SCAN_NAME_RE (report-only).
DOCUMENTED_IMMUTABLE: dict[str, str] = {
    "app.modules.coach.topic_bot:_CHAPTER_CONTEXTS": "immutable_catalogue",
    "app.modules.i18n.gateway:_SEED_TRANSLATIONS": "immutable_catalogue",
    "app.modules.interactive_books.service:_ALIAS_MAP": "immutable_catalogue",
    "app.modules.interactive_books.service:_DEMO_BEAT_TEMPLATES": "immutable_catalogue",
    "app.modules.learning_graph.service:_CURRICULUM_LINKS": "immutable_catalogue",
    "app.modules.quiz.algorithmic:TEMPLATES": "immutable_catalogue",
    "app.modules.video.service:_CURRICULUM_CUES": "immutable_catalogue",
    "app.modules.ui_registry:BUILTIN_FEATURES": "immutable_catalogue",
    "app.modules.tenancy.blocks:_TRACK": "immutable_catalogue",
    # LTI/OIDC/nonce protocol L1 only — tenant quiz prefs no longer use this path.
    "app.launch_cache:LAUNCH_CACHE": "disposable_cache",
}
