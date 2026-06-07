from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse

from app.config import get_settings
from app.deps import (
    get_analytics_repository,
    get_orchestrator,
    get_run_repository,
    require_allowed_origin,
    require_current_user,
    require_json_request,
)
from app.models.auth import AuthUser
from app.models.runs import RunCreateRequest, RunRecord
from app.services.pdf_exporter import build_detailed_jobs_pdf, build_jobs_pdf, normalize_pdf_sheet
from app.services.taxonomy import DEFAULT_REQUEST_DOMAIN

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("", response_model=RunRecord, status_code=202)
def create_run(
    payload: RunCreateRequest,
    background_tasks: BackgroundTasks,
    request: Request,
) -> RunRecord:
    require_allowed_origin(request)
    require_json_request(request)
    current_user = require_current_user(request)

    orchestrator = get_orchestrator()
    run = orchestrator.create_run(payload, user_id=current_user.user_id)
    background_tasks.add_task(orchestrator.execute_run, run.run_id, payload)

    if get_settings().analytics_enabled and payload.visitor_id and payload.session_id:
        get_analytics_repository().record_event(
            visitor_id=payload.visitor_id,
            session_id=payload.session_id,
            user_id=current_user.user_id,
            event_type="curation_started",
            page="/",
            domain=payload.domain,
            role=payload.roles[0] if payload.roles else None,
            run_id=run.run_id,
            metadata={
                "output_basename": payload.output_basename or "",
                "listing_time_limit_hours": payload.listing_time_limit_hours,
            },
        )
    return run


@router.get("/{run_id}", response_model=RunRecord)
def get_run(run_id: str, request: Request) -> RunRecord:
    current_user = require_current_user(request)
    repository = get_run_repository()
    context = repository.get_run_context(run_id)
    if context is None:
        raise HTTPException(status_code=404, detail="Run not found")
    _ensure_run_owner(context, current_user)

    run = get_orchestrator().get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.get("/{run_id}/download")
def download_run(run_id: str, request: Request) -> FileResponse:
    current_user = require_current_user(request)
    repository = get_run_repository()
    context = repository.get_run_context(run_id)
    if context is None:
        raise HTTPException(status_code=404, detail="Run not found")
    _ensure_run_owner(context, current_user)

    run = get_orchestrator().get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if not run.export_path:
        raise HTTPException(status_code=409, detail="Run export is not ready")

    request_payload = context.get("request_json", {})
    if get_settings().analytics_enabled and context.get("visitor_id") and context.get("session_id"):
        get_analytics_repository().record_event(
            visitor_id=str(context["visitor_id"]),
            session_id=str(context["session_id"]),
            user_id=current_user.user_id,
            event_type="excel_download_clicked",
            page="/",
            domain=_extract_domain(request_payload),
            role=_extract_role(request_payload),
            run_id=run_id,
            metadata={
                "file_name": _download_filename(run.export_path, run.run_id),
                "listing_time_limit_hours": _extract_listing_time_limit_hours(request_payload),
            },
        )

    return FileResponse(path=run.export_path, filename=_download_filename(run.export_path, run.run_id))


@router.get("/{run_id}/download/pdf")
def download_run_pdf(
    run_id: str,
    request: Request,
    sheet: str = Query(default="jobs_final"),
) -> Response:
    current_user = require_current_user(request)
    repository = get_run_repository()
    context = repository.get_run_context(run_id)
    if context is None:
        raise HTTPException(status_code=404, detail="Run not found")
    _ensure_run_owner(context, current_user)

    run = get_orchestrator().get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if not run.export_path:
        raise HTTPException(status_code=409, detail="Run export is not ready")

    try:
        normalized_sheet = normalize_pdf_sheet(sheet)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    workbook_path = Path(run.export_path)
    if not workbook_path.exists():
        raise HTTPException(status_code=404, detail="Export workbook not found for this run.")

    request_payload = context.get("request_json", {})
    try:
        pdf_bytes = build_jobs_pdf(
            workbook_path=workbook_path,
            run_id=run.run_id,
            request_payload=request_payload if isinstance(request_payload, dict) else {},
            completed_at=run.completed_at or run.started_at,
            sheet=normalized_sheet,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover - defensive runtime guard
        logger.exception("PDF export failed for run %s", run_id)
        raise HTTPException(status_code=500, detail="PDF export failed.") from exc

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{_pdf_download_filename(run.export_path, run.run_id)}"'
        },
    )


@router.get("/{run_id}/download/pdf-detailed")
def download_run_detailed_pdf(
    run_id: str,
    request: Request,
    sheet: str = Query(default="jobs_final"),
) -> Response:
    current_user = require_current_user(request)
    repository = get_run_repository()
    context = repository.get_run_context(run_id)
    if context is None:
        raise HTTPException(status_code=404, detail="Run not found")
    _ensure_run_owner(context, current_user)

    run = get_orchestrator().get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if not run.export_path:
        raise HTTPException(status_code=409, detail="Run export is not ready")

    try:
        normalized_sheet = normalize_pdf_sheet(sheet)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    workbook_path = Path(run.export_path)
    if not workbook_path.exists():
        raise HTTPException(status_code=404, detail="Export workbook not found for this run.")

    request_payload = context.get("request_json", {})
    try:
        pdf_bytes = build_detailed_jobs_pdf(
            workbook_path=workbook_path,
            run_id=run.run_id,
            request_payload=request_payload if isinstance(request_payload, dict) else {},
            completed_at=run.completed_at or run.started_at,
            sheet=normalized_sheet,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover - defensive runtime guard
        logger.exception("Detailed PDF export failed for run %s", run_id)
        raise HTTPException(status_code=500, detail="Detailed PDF export failed.") from exc

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{_detailed_pdf_download_filename(run.export_path, run.run_id)}"'
        },
    )


def _extract_role(request_payload: object) -> str | None:
    if not isinstance(request_payload, dict):
        return None
    roles = request_payload.get("roles")
    if not isinstance(roles, list) or not roles:
        return None
    return str(roles[0])


def _extract_domain(request_payload: object) -> str | None:
    if not isinstance(request_payload, dict):
        return DEFAULT_REQUEST_DOMAIN
    domain = request_payload.get("domain")
    return str(domain) if domain else DEFAULT_REQUEST_DOMAIN


def _extract_listing_time_limit_hours(request_payload: object) -> int | None:
    if not isinstance(request_payload, dict):
        return 24
    value = request_payload.get("listing_time_limit_hours")
    try:
        return int(value) if value is not None else 24
    except (TypeError, ValueError):
        return 24


def _ensure_run_owner(context: dict[str, object], current_user: AuthUser) -> None:
    if context.get("user_id") != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Run access denied")


def _download_filename(export_path: str, run_id: str) -> str:
    return f"{_download_base_stem(export_path, run_id)}{Path(export_path).suffix or '.xlsx'}"


def _pdf_download_filename(export_path: str, run_id: str) -> str:
    return f"{_download_base_stem(export_path, run_id)}-jobs-final.pdf"


def _detailed_pdf_download_filename(export_path: str, run_id: str) -> str:
    return f"{_download_base_stem(export_path, run_id)}-jobs-final-detailed.pdf"


def _download_base_stem(export_path: str, run_id: str) -> str:
    original_name = Path(export_path).name
    stem = Path(original_name).stem
    if stem.lower().startswith("life^2"):
        return stem
    if stem.startswith("website-"):
        stem = stem[len("website-") :]
    return f"Life^2-{stem or run_id}"
