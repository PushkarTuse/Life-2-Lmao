from pathlib import Path

import pytest

from app.services.query_builder import build_queries, build_query_rows


def test_finance_query_builder_expands_role_aliases_and_locations() -> None:
    query_map = build_queries(
        domain="Finance",
        roles=["Direct Tax"],
        locations=["Mumbai"],
        keywords_include=["GST"],
    )

    queries = query_map["Direct Tax"]
    lowered = [query.lower() for query in queries]

    assert "direct tax" in lowered
    assert "corporate tax" in lowered
    assert "tax analyst fresher" in lowered
    assert "direct tax mumbai" in lowered
    assert "direct tax gst" in lowered


def test_query_builder_role_mapping_rows_include_domain_and_tags() -> None:
    role_rows = build_query_rows(
        domain="Finance",
        roles=["CA Fresher"],
        locations=[],
        keywords_include=[],
    )

    base_rows = [row for row in role_rows if row["variant"] == "base"]
    assert any(
        row["domain"] == "Finance"
        and row["expanded_query"] == "audit associate"
        and row["category"] == "AUDIT_AND_ASSURANCE"
        and row["priority"] == 2
        and "audit" in str(row["tags"])
        for row in base_rows
    )
    assert any(
        row["expanded_query"] == "financial reporting analyst"
        and row["category"] == "FINANCIAL_REPORTING_AND_ACCOUNTING"
        and "financial-reporting" in str(row["tags"])
        for row in base_rows
    )


def test_ca_finance_all_covers_multiple_major_categories() -> None:
    role_rows = build_query_rows(
        domain="Finance",
        roles=["CA Finance All"],
        locations=[],
        keywords_include=[],
    )

    categories = {str(row["category"]) for row in role_rows if row["variant"] == "base"}
    assert {
        "AUDIT_AND_ASSURANCE",
        "TAXATION",
        "CORPORATE_FINANCE_AND_FPNA",
        "FINANCIAL_REPORTING_AND_ACCOUNTING",
        "COMPLIANCE_AND_RISK",
        "ADVISORY_AND_CONSULTING",
        "BIG4_AND_REPUTED_FIRM_QUERIES",
    }.issubset(categories)


def test_query_builder_keeps_domains_isolated() -> None:
    software_rows = build_query_rows(
        domain="Software Engineering",
        roles=["Backend Engineer"],
        locations=[],
        keywords_include=[],
    )
    design_rows = build_query_rows(
        domain="Graphic Design",
        roles=["UI Designer"],
        locations=[],
        keywords_include=[],
    )
    ad_rows = build_query_rows(
        domain="Ad Planning",
        roles=["Performance Marketing"],
        locations=[],
        keywords_include=[],
    )

    assert all(row["domain"] == "Software Engineering" for row in software_rows)
    assert all(
        "backend" in str(row["generated_query"]).lower()
        or "java" in str(row["generated_query"]).lower()
        or "python" in str(row["generated_query"]).lower()
        or "node" in str(row["generated_query"]).lower()
        or "spring" in str(row["generated_query"]).lower()
        for row in software_rows
        if row["variant"] == "base"
    )
    assert all(row["domain"] == "Graphic Design" for row in design_rows)
    assert all("designer" in str(row["generated_query"]).lower() or "ui" in str(row["generated_query"]).lower() or "figma" in str(row["generated_query"]).lower() for row in design_rows if row["variant"] == "base")
    assert all(row["domain"] == "Ad Planning" for row in ad_rows)
    assert all(
        "media" in str(row["generated_query"]).lower()
        or "marketing" in str(row["generated_query"]).lower()
        or "ads" in str(row["generated_query"]).lower()
        or "performance" in str(row["generated_query"]).lower()
        or "campaign" in str(row["tags"]).lower()
        or "roas" in str(row["generated_query"]).lower()
        for row in ad_rows
        if row["variant"] == "base"
    )


@pytest.mark.parametrize(
    ("domain", "role"),
    [
        ("Finance", "CA Finance All"),
        ("Software Engineering", "Software Engineering All"),
        ("Graphic Design", "Graphic Design All"),
        ("Ad Planning", "Ad Planning All"),
    ],
)
def test_all_presets_expand_in_their_own_domains(domain: str, role: str) -> None:
    role_rows = build_query_rows(
        domain=domain,
        roles=[role],
        locations=[],
        keywords_include=[],
    )

    base_rows = [row for row in role_rows if row["variant"] == "base"]
    assert base_rows
    assert all(row["domain"] == domain for row in base_rows)


def test_query_builder_falls_back_to_defaults_when_config_missing() -> None:
    missing_path = Path("configs") / "does-not-exist.csv"
    query_map = build_queries(
        domain="Finance",
        roles=["CA Finance All"],
        locations=[],
        keywords_include=[],
        file_path=str(missing_path),
    )

    lowered = [query.lower() for query in query_map["CA Finance All"]]
    assert "audit associate" in lowered
    assert "direct tax analyst" in lowered
    assert "finance analyst fresher" in lowered


def test_finance_fallback_queries_include_fresher_friendly_terms() -> None:
    missing_path = Path("configs") / "does-not-exist.csv"
    query_map = build_queries(
        domain="Finance",
        roles=["Direct Tax", "CA Finance All"],
        locations=[],
        keywords_include=[],
        file_path=str(missing_path),
    )

    finance_all = [query.lower() for query in query_map["CA Finance All"]]
    direct_tax = [query.lower() for query in query_map["Direct Tax"]]
    assert "audit associate fresher" in finance_all
    assert "entry level finance" in finance_all
    assert "tax analyst fresher" in direct_tax


def test_software_fallback_queries_include_fresher_friendly_terms() -> None:
    missing_path = Path("configs") / "does-not-exist.csv"
    query_map = build_queries(
        domain="Software Engineering",
        roles=["Software Engineering All", "Backend Engineer", "Frontend Engineer"],
        locations=[],
        keywords_include=[],
        file_path=str(missing_path),
    )

    software_all = [query.lower() for query in query_map["Software Engineering All"]]
    backend = [query.lower() for query in query_map["Backend Engineer"]]
    frontend = [query.lower() for query in query_map["Frontend Engineer"]]
    assert "sde 1" in software_all
    assert "fresher software engineer" in software_all
    assert "backend developer fresher" in backend
    assert "frontend developer fresher" in frontend
