from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response

from app.api.router import api_router
from app.config import get_settings
from app.core.logging import setup_logging
from app.db.sqlite import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    setup_logging(settings.log_dir)
    init_db(settings.database_path)
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, lifespan=lifespan)

if settings.frontend_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.frontend_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

app.include_router(api_router)

if settings.frontend_dir.exists():
    @app.get("/", include_in_schema=False)
    def serve_frontend() -> FileResponse:
        return FileResponse(settings.frontend_dir / "index.html")

    @app.get("/config.js", include_in_schema=False)
    def serve_config_script() -> Response:
        payload = f"window.LIFE2_API_BASE = window.LIFE2_API_BASE || {settings.base_url!r};\n"
        return Response(payload, media_type="application/javascript")

    @app.get("/styles.css", include_in_schema=False)
    def serve_styles() -> FileResponse:
        return FileResponse(_frontend_asset_path("styles.css"))

    @app.get("/app.js", include_in_schema=False)
    def serve_app_script() -> FileResponse:
        return FileResponse(_frontend_asset_path("app.js"))

    @app.get("/admin.js", include_in_schema=False)
    def serve_admin_script() -> FileResponse:
        return FileResponse(_frontend_asset_path("admin.js"))


def _frontend_asset_path(name: str) -> Path:
    return settings.frontend_dir / name
