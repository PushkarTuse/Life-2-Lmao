from __future__ import annotations

from fastapi import APIRouter

from app.api.routes.admin import router as admin_router
from app.api.routes.analytics import router as analytics_router
from app.api.routes.auth import router as auth_router
from app.api.routes.health import router as health_router
from app.api.routes.runs import router as runs_router
from app.api.routes.taxonomy import router as taxonomy_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(auth_router, tags=["auth"])
api_router.include_router(analytics_router, tags=["analytics"])
api_router.include_router(taxonomy_router, tags=["taxonomy"])
api_router.include_router(runs_router, prefix="/runs", tags=["runs"])
api_router.include_router(admin_router, tags=["admin"])
