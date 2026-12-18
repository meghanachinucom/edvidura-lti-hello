"""Central HTTP router registry.

Keep registration order explicit: compatibility page routes must be mounted
before the SPA fallback, while protocol and feature APIs remain independently
owned by their domain modules.

Lego / enterprise feature routers are imported lazily inside
``_lego_feature_routers`` so core App + LTI boot does not pay their import cost
until registration reaches that tier.
"""

from __future__ import annotations

from collections.abc import Iterable

from fastapi import APIRouter, Depends, FastAPI

from app.api.app_client.auth import require_learner

from app.api.admin_tenants import router as admin_tenants_router
from app.api.ai import router as ai_api_router
from app.api.analytics import router as analytics_api_router
from app.api.app_client import router as app_client_router
from app.api.etims_webhook import router as etims_webhook_router
from app.api.events import router as events_api_router
from app.api.institution import router as institution_router
from app.api.skills import router as skills_api_router
from app.api.sme_public import router as sme_public_router
from app.api.student import router as student_router
from app.api.tla import router as tla_api_router
from app.api.xapi import router as xapi_api_router
from app.auth_routes import router as auth_router
from app.deep_link_routes import router as deep_link_router
from app.dev_routes import router as dev_router
from app.lti_register_routes import router as lti_register_router
from app.modules.live_session import router as live_session_router
from app.onboard_routes import router as onboard_router
from app.ops_routes import router as ops_router
from app.quiz_routes import router as quiz_router
from app.sales_routes import router as sales_router
from app.shell_routes import router as shell_router
from app.upload_routes import router as upload_router


CORE_ROUTERS: tuple[APIRouter, ...] = (
    app_client_router,
    admin_tenants_router,
    auth_router,
    ops_router,
)

WEB_AND_LTI_ROUTERS: tuple[APIRouter, ...] = (
    onboard_router,
    sales_router,
    dev_router,
    deep_link_router,
    lti_register_router,
    upload_router,  # before the /static mount: gates /static/uploads/**
    shell_router,
)

INTEGRATION_ROUTERS: tuple[APIRouter, ...] = (
    institution_router,
    student_router,
    xapi_api_router,
    analytics_api_router,
    skills_api_router,
    tla_api_router,
    events_api_router,
    ai_api_router,
    sme_public_router,
    etims_webhook_router,
    quiz_router,
    live_session_router,  # self-authenticating: learner session + per-session ws token
)


def _lego_feature_routers() -> tuple[APIRouter, ...]:
    """Enterprise / Lego suite — deferred import for faster cold path."""
    from app.modules.adaptive.pathways import router as adaptive_pathways_router
    from app.modules.agents.engine import router as agents_engine_router
    from app.modules.coach.quiz_minter import router as coach_quiz_minter_router
    from app.modules.coach.topic_bot import router as coach_topic_bot_router
    from app.modules.compliance.engine import router as compliance_engine_router
    from app.modules.credentials.minter import router as credentials_minter_router
    from app.modules.credits.broker import router as credits_broker_router
    from app.modules.events.firehose import router as events_firehose_router
    from app.modules.grader.service import router as grader_service_router
    from app.modules.i18n.gateway import router as i18n_gateway_router
    from app.modules.interactive_books import router as interactive_books_router
    from app.modules.interactive_books.synthesizer import (
        router as interactive_books_synth_router,
    )
    from app.modules.learning_graph import router as learning_graph_router
    from app.modules.linked_data.routes import router as linked_data_router
    from app.modules.mastery_tutor import router as mastery_tutor_router
    from app.modules.peer_review.service import router as peer_review_router
    from app.modules.proctoring.service import router as proctoring_service_router
    from app.modules.quiz.algorithmic import router as quiz_algorithmic_router
    from app.modules.skills.benchmark import router as skills_benchmark_router
    from app.modules.sync.crdt import router as sync_crdt_router
    from app.modules.tenancy.blueprint import router as tenancy_blueprint_router
    from app.modules.video.service import router as video_service_router
    from app.modules.voice_studio import router as voice_studio_router
    from app.modules.workforce.apprenticeship import (
        router as workforce_apprenticeship_router,
    )
    from app.modules.workforce.transfer import router as workforce_transfer_router
    from app.papermorph_routes import router as papermorph_router

    return (
        mastery_tutor_router,
        interactive_books_router,
        papermorph_router,
        learning_graph_router,
        voice_studio_router,
        agents_engine_router,
        grader_service_router,
        adaptive_pathways_router,
        events_firehose_router,
        tenancy_blueprint_router,
        quiz_algorithmic_router,
        skills_benchmark_router,
        compliance_engine_router,
        peer_review_router,
        video_service_router,
        credentials_minter_router,
        credits_broker_router,
        i18n_gateway_router,
        sync_crdt_router,
        proctoring_service_router,
        coach_quiz_minter_router,
        interactive_books_synth_router,
        coach_topic_bot_router,
        workforce_transfer_router,
        workforce_apprenticeship_router,
        linked_data_router,
    )


_LEGO_MOUNT_DEPENDENCIES = [Depends(require_learner)]


def all_routers() -> Iterable[APIRouter]:
    """Introspection helper for non-Lego routers only.

    Lego/BF routers are **intentionally omitted**. Mounting them without the
    learner dependency is unsafe — use :func:`register_routers` (or
    :func:`iter_lego_routers_for_mount`) instead.
    """
    yield from CORE_ROUTERS
    yield from WEB_AND_LTI_ROUTERS
    yield from INTEGRATION_ROUTERS


def iter_lego_routers_for_mount() -> Iterable[tuple[APIRouter, list]]:
    """Yield ``(router, dependencies)`` pairs for secure Lego mounting."""
    for router in _lego_feature_routers():
        yield router, list(_LEGO_MOUNT_DEPENDENCIES)


def register_routers(app: FastAPI) -> None:
    """Mount routers. Lego/enterprise APIs always require an App session."""
    for router in CORE_ROUTERS:
        app.include_router(router)
    for router in WEB_AND_LTI_ROUTERS:
        app.include_router(router)
    for router in INTEGRATION_ROUTERS:
        app.include_router(router)
    # Defense in depth: every enterprise/BF route needs auth at the router layer.
    # Privileged writes still call require_staff / resource checks in handlers.
    for router, deps in iter_lego_routers_for_mount():
        app.include_router(router, dependencies=deps)
