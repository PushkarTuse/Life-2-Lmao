from __future__ import annotations

import shutil
from pathlib import Path
from uuid import uuid4

import pandas as pd

from app.services.pdf_exporter import build_detailed_jobs_pdf, build_jobs_pdf


def _write_jobs_workbook(workbook_path: Path, rows: list[dict[str, object]]) -> Path:
    workbook_path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows)
    with pd.ExcelWriter(workbook_path, engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="jobs_final", index=False)
    return workbook_path


def _make_test_dir() -> Path:
    workspace_tmp_root = (Path("data") / "test-pdf-exporter").resolve()
    workspace_tmp_root.mkdir(parents=True, exist_ok=True)
    test_dir = workspace_tmp_root / f"pdf-exporter-{uuid4().hex}"
    test_dir.mkdir(parents=True, exist_ok=True)
    return test_dir


def test_pdf_exporter_creates_valid_pdf_bytes() -> None:
    test_dir = _make_test_dir()
    workbook_path = _write_jobs_workbook(
        test_dir / "jobs.xlsx",
        [
            {
                "Relevance Score": 92,
                "Job Title": "Backend Engineer",
                "Company Name": "Example Tech",
                "Location": "Mumbai",
                "Salary / Expected Pay": "12 LPA",
                "Date Posted": "2 hours ago",
                "Apply Link": "https://example.com/jobs/1",
            }
        ],
    )

    pdf_bytes = build_jobs_pdf(
        workbook_path=workbook_path,
        run_id="run-123",
        request_payload={
            "domain": "Software Engineering",
            "roles": ["Backend Engineer"],
            "listing_time_limit_hours": 24,
        },
        completed_at="2026-05-04T10:30:00Z",
    )

    try:
        decoded = pdf_bytes.decode("latin-1", errors="ignore")
        assert pdf_bytes.startswith(b"%PDF")
        assert "Life" in decoded
        assert "Backend Engineer" in decoded
        assert "Software Engineering" in decoded
    finally:
        shutil.rmtree(test_dir, ignore_errors=True)


def test_pdf_exporter_handles_empty_jobs_final_sheet() -> None:
    test_dir = _make_test_dir()
    workbook_path = _write_jobs_workbook(
        test_dir / "empty.xlsx",
        [],
    )

    pdf_bytes = build_jobs_pdf(
        workbook_path=workbook_path,
        run_id="run-empty",
        request_payload={"domain": "Finance", "roles": ["Direct Tax"], "listing_time_limit_hours": 24},
        completed_at=None,
    )

    try:
        decoded = pdf_bytes.decode("latin-1", errors="ignore")
        assert pdf_bytes.startswith(b"%PDF")
        assert "No jobs found in jobs_final." in decoded
    finally:
        shutil.rmtree(test_dir, ignore_errors=True)


def test_pdf_exporter_tolerates_missing_optional_columns() -> None:
    test_dir = _make_test_dir()
    workbook_path = _write_jobs_workbook(
        test_dir / "partial.xlsx",
        [
            {
                "Job Title": "UI Designer",
                "Company Name": "Design Studio",
                "Apply Link": "https://example.com/design-role",
            }
        ],
    )

    pdf_bytes = build_jobs_pdf(
        workbook_path=workbook_path,
        run_id="run-partial",
        request_payload={"domain": "Graphic Design", "roles": ["UI Designer"]},
        completed_at=None,
    )

    try:
        decoded = pdf_bytes.decode("latin-1", errors="ignore")
        assert pdf_bytes.startswith(b"%PDF")
        assert "UI Designer" in decoded
        assert "Design Studio" in decoded
    finally:
        shutil.rmtree(test_dir, ignore_errors=True)


def test_pdf_exporter_wraps_long_text_and_paginate_rows() -> None:
    test_dir = _make_test_dir()
    long_title = "Senior Associate Platform Engineer " * 6
    long_location = "Mumbai / Bengaluru / Pune / Gurgaon " * 4
    long_url = "https://example.com/jobs/" + ("very-long-segment-" * 12)
    rows = []
    for index in range(60):
        rows.append(
            {
                "Relevance Score": 80 + index % 10,
                "Job Title": f"{long_title}{index}",
                "Company Name": f"Example Company {index}",
                "Location": long_location,
                "Salary / Expected Pay": "Competitive",
                "Date Posted": "1 hour ago",
                "Apply Link": f"{long_url}{index}",
            }
        )

    workbook_path = _write_jobs_workbook(test_dir / "many.xlsx", rows)
    pdf_bytes = build_jobs_pdf(
        workbook_path=workbook_path,
        run_id="run-many",
        request_payload={"domain": "Software Engineering", "roles": ["Backend Engineer"]},
        completed_at=None,
    )

    try:
        decoded = pdf_bytes.decode("latin-1", errors="ignore")
        assert pdf_bytes.startswith(b"%PDF")
        assert "Page 2" in decoded
        assert "Example Company 0" in decoded
    finally:
        shutil.rmtree(test_dir, ignore_errors=True)


def test_detailed_pdf_exporter_includes_full_jobs_final_fields() -> None:
    test_dir = _make_test_dir()
    workbook_path = _write_jobs_workbook(
        test_dir / "detailed.xlsx",
        [
            {
                "Domain": "Finance",
                "Role Seed": "CA Finance All",
                "Relevance Score": 94,
                "Job Title": "Direct Tax Analyst",
                "Company Name": "Example Advisory",
                "Job Type": "Full-time",
                "Employment Mode": "Hybrid",
                "Location": "Mumbai",
                "Experience": "0-2 years",
                "Salary Raw": "8-10 LPA",
                "Salary / Expected Pay": "9 LPA",
                "Salary Min": 800000,
                "Salary Max": 1000000,
                "Currency": "INR",
                "Date Posted": "2 hours ago",
                "Skills Matched": "direct tax, gst, compliance",
                "Job Description": "Freshers welcome. Graduate trainee exposure across direct tax, compliance, and reporting.",
                "Apply Link": "https://example.com/jobs/direct-tax-1",
                "Source": "linkedin_public",
                "Scraped At": "2026-05-04T12:00:00Z",
            }
        ],
    )

    pdf_bytes = build_detailed_jobs_pdf(
        workbook_path=workbook_path,
        run_id="run-detailed",
        request_payload={
            "domain": "Finance",
            "roles": ["CA Finance All"],
            "listing_time_limit_hours": 24,
        },
        completed_at="2026-05-04T13:00:00Z",
    )

    try:
        decoded = pdf_bytes.decode("latin-1", errors="ignore")
        assert pdf_bytes.startswith(b"%PDF")
        assert "Detailed Job Listings" in decoded
        assert "Direct Tax Analyst" in decoded
        assert "Job Description" in decoded
        assert "Skills Matched" in decoded
        assert "CA Finance All" in decoded
        assert "Finance" in decoded
    finally:
        shutil.rmtree(test_dir, ignore_errors=True)


def test_detailed_pdf_exporter_tolerates_missing_optional_fields() -> None:
    test_dir = _make_test_dir()
    workbook_path = _write_jobs_workbook(
        test_dir / "detailed-partial.xlsx",
        [
            {
                "Domain": "Software Engineering",
                "Role Seed": "Backend Engineer",
                "Relevance Score": 88,
                "Job Title": "Backend Developer Fresher",
                "Company Name": "Example Tech",
                "Apply Link": "https://example.com/jobs/backend-1",
            }
        ],
    )

    pdf_bytes = build_detailed_jobs_pdf(
        workbook_path=workbook_path,
        run_id="run-detailed-partial",
        request_payload={
            "domain": "Software Engineering",
            "roles": ["Backend Engineer"],
        },
        completed_at=None,
    )

    try:
        decoded = pdf_bytes.decode("latin-1", errors="ignore")
        assert pdf_bytes.startswith(b"%PDF")
        assert "Backend Developer Fresher" in decoded
        assert "Example Tech" in decoded
    finally:
        shutil.rmtree(test_dir, ignore_errors=True)
