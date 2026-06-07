from __future__ import annotations

from app.api.routes.runs import (
    _detailed_pdf_download_filename,
    _download_filename,
    _pdf_download_filename,
)


def test_download_filename_brands_old_website_exports() -> None:
    filename = _download_filename(
        "/app/data/exports/website-direct-tax-2026-05-01t10-10-19-675z.xlsx",
        "abc123",
    )

    assert filename == "Life^2-direct-tax-2026-05-01t10-10-19-675z.xlsx"


def test_download_filename_preserves_existing_life2_prefix() -> None:
    filename = _download_filename(
        "/app/data/exports/Life^2-ca-fresher.xlsx",
        "abc123",
    )

    assert filename == "Life^2-ca-fresher.xlsx"


def test_pdf_download_filename_adds_jobs_final_suffix() -> None:
    filename = _pdf_download_filename(
        "/app/data/exports/website-direct-tax-2026-05-01t10-10-19-675z.xlsx",
        "abc123",
    )

    assert filename == "Life^2-direct-tax-2026-05-01t10-10-19-675z-jobs-final.pdf"


def test_detailed_pdf_download_filename_adds_detailed_suffix() -> None:
    filename = _detailed_pdf_download_filename(
        "/app/data/exports/website-direct-tax-2026-05-01t10-10-19-675z.xlsx",
        "abc123",
    )

    assert filename == "Life^2-direct-tax-2026-05-01t10-10-19-675z-jobs-final-detailed.pdf"
