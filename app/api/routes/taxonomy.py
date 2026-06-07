from __future__ import annotations

from fastapi import APIRouter

from app.services.taxonomy import get_taxonomy_options

router = APIRouter(prefix="/taxonomy")


@router.get("/options")
def taxonomy_options() -> dict[str, object]:
    return get_taxonomy_options()
