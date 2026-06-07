"""Excel workbook exporter with truthful raw/final/error sheets."""
from __future__ import annotations

import json
from pathlib import Path

from app.models.jobs import CanonicalJob
from app.models.runs import RunCreateRequest
from app.services.query_builder import build_query_rows

JOB_EXPORT_COLUMNS = [
    "Domain",
    "Role Seed",
    "Relevance Score",
    "Job Title",
    "Company Name",
    "Job Type",
    "Employment Mode",
    "Location",
    "Experience",
    "Salary Raw",
    "Salary / Expected Pay",
    "Salary Min",
    "Salary Max",
    "Currency",
    "Date Posted",
    "Skills Matched",
    "Job Description",
    "Apply Link",
    "Source",
    "Scraped At",
]
ERROR_COLUMNS = ["source", "stage", "url", "error_type", "message", "created_at"]
ROLE_MAPPING_COLUMNS = [
    "domain",
    "input_role",
    "expanded_query",
    "generated_query",
    "category",
    "priority",
    "tags",
    "variant",
]


def write_workbook(
    *,
    run_id: str,
    request: RunCreateRequest,
    jobs_final: list[CanonicalJob],
    jobs_raw: list[CanonicalJob],
    errors_rows: list[dict[str, object]],
    export_dir: Path,
    shortage_flag: bool,
    linkedin_status_counts: dict[str, int],
    live_linkedin_urls_tested: list[str],
) -> Path:
    import pandas as pd
    from openpyxl import load_workbook

    export_dir.mkdir(parents=True, exist_ok=True)
    export_path = export_dir / f"{request.output_basename or run_id}.xlsx"

    final_rows = [_job_to_row(job, domain=request.domain) for job in jobs_final]
    raw_rows = [_job_to_row(job, domain=request.domain) for job in jobs_raw]
    errors_frame_rows = _normalize_errors(errors_rows)
    actual_error_count = len(errors_rows)

    summary_rows = [
        {"metric": "run_id", "value": run_id},
        {"metric": "selected_domain", "value": request.domain},
        {"metric": "roles_count", "value": len(request.roles)},
        {"metric": "roles", "value": ", ".join(request.roles)},
        {"metric": "selected_roles", "value": ", ".join(request.roles)},
        {"metric": "locations", "value": ", ".join(request.locations) or "India"},
        {"metric": "listing_time_limit_hours", "value": request.listing_time_limit_hours},
        {"metric": "jobs_raw_count", "value": len(jobs_raw)},
        {"metric": "jobs_final_count", "value": len(jobs_final)},
        {"metric": "jobs_with_salary", "value": sum(1 for job in jobs_final if job.salary_text)},
        {"metric": "error_count", "value": actual_error_count},
        {"metric": "shortage_flag", "value": shortage_flag},
        {"metric": "days_back", "value": request.days_back},
        {"metric": "freshness_seconds", "value": request.freshness_seconds},
        {
            "metric": "priority_freshness_seconds",
            "value": request.priority_freshness_seconds,
        },
        {
            "metric": "linkedin_status_counts",
            "value": json.dumps(linkedin_status_counts, ensure_ascii=False, sort_keys=True),
        },
        {
            "metric": "live_linkedin_urls_tested",
            "value": "\n".join(live_linkedin_urls_tested) if live_linkedin_urls_tested else "N/A",
        },
    ]
    role_rows = build_query_rows(
        domain=request.domain,
        roles=request.roles,
        locations=request.locations,
        keywords_include=request.keywords_include,
    )

    with pd.ExcelWriter(export_path, engine="openpyxl") as writer:
        pd.DataFrame(final_rows, columns=JOB_EXPORT_COLUMNS).to_excel(writer, sheet_name="jobs_final", index=False)
        pd.DataFrame(raw_rows, columns=JOB_EXPORT_COLUMNS).to_excel(writer, sheet_name="jobs_raw", index=False)
        pd.DataFrame(summary_rows).to_excel(writer, sheet_name="run_summary", index=False)
        pd.DataFrame(role_rows, columns=ROLE_MAPPING_COLUMNS).to_excel(
            writer,
            sheet_name="role_mapping",
            index=False,
        )
        pd.DataFrame(errors_frame_rows, columns=ERROR_COLUMNS).to_excel(writer, sheet_name="errors", index=False)

    workbook = load_workbook(export_path)
    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for column in sheet.columns:
            letter = column[0].column_letter
            sheet.column_dimensions[letter].width = min(
                max(len(str(cell.value or "")) for cell in column) + 2,
                50,
            )
    workbook.save(export_path)
    workbook.close()
    return export_path


def _job_to_row(job: CanonicalJob, *, domain: str) -> dict[str, object]:
    return {
        "Domain": domain,
        "Role Seed": job.role_seed,
        "Relevance Score": job.relevance_score,
        "Job Title": job.job_title,
        "Company Name": job.company_name,
        "Job Type": job.job_type,
        "Employment Mode": job.employment_mode,
        "Location": job.location,
        "Experience": job.experience_text,
        "Salary Raw": job.salary_raw,
        "Salary / Expected Pay": job.salary_text,
        "Salary Min": job.salary_min,
        "Salary Max": job.salary_max,
        "Currency": job.currency,
        "Date Posted": job.date_posted,
        "Skills Matched": ", ".join(job.matched_keywords),
        "Job Description": job.job_description,
        "Apply Link": job.apply_link,
        "Source": job.source_name,
        "Scraped At": job.scraped_at,
    }


def _normalize_errors(errors_rows: list[dict[str, object]]) -> list[dict[str, object]]:
    if not errors_rows:
        return [
            {
                "source": "system",
                "stage": "info",
                "url": None,
                "error_type": "None",
                "message": "No errors recorded.",
                "created_at": None,
            }
        ]

    normalized: list[dict[str, object]] = []
    for row in errors_rows:
        normalized.append(
            {
                "source": row.get("source") or row.get("source_name"),
                "stage": row.get("stage"),
                "url": row.get("url"),
                "error_type": row.get("error_type"),
                "message": row.get("message"),
                "created_at": row.get("created_at"),
            }
        )
    return normalized
