"""Shared App API for web and mobile clients."""

from fastapi import APIRouter

from app.api.app_client.errors import AppApiError
from app.api.app_client.routes import router as _core_router
from app.api.app_client.routes_blocks import router as _blocks_router
from app.api.app_client.routes_practice_journey import router as _pj_router
from app.api.app_client.routes_school import router as _school_router

router = APIRouter()
router.include_router(_core_router)
router.include_router(_pj_router)
router.include_router(_blocks_router)
router.include_router(_school_router)

__all__ = ["router", "AppApiError"]
