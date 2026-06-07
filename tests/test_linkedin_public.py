from pathlib import Path
from types import SimpleNamespace

from app.models.runs import RunCreateRequest
from app.scrapers.adapters.linkedin_public import LinkedInPublicScraper


def test_linkedin_listing_parser_extracts_recent_cards() -> None:
    html = Path("data/linkedin_listing_sample.html").read_text(encoding="utf-8")

    cards = LinkedInPublicScraper()._parse_listing_cards(html)

    assert cards
    assert cards[0]["job_id"] == "4406496187"
    assert cards[0]["job_title"] == "AI Prompt Graduate"
    assert cards[1]["company_name"] == "Times Network"


def test_linkedin_detail_parser_extracts_description_and_criteria() -> None:
    detail_html = Path("data/linkedin_detail_sample.html").read_text(encoding="utf-8")
    card = {
        "job_id": "4408709987",
        "source_url": "https://in.linkedin.com/jobs/view/assistant-manager-finance-at-times-network-4408709987",
        "job_title": "Assistant Manager Finance",
        "company_name": "Times Network",
        "location": "Mumbai, Maharashtra, India",
        "date_posted": "2026-04-30T09:00:00+00:00",
        "listed_at_text": "11 hours ago",
    }

    payload = LinkedInPublicScraper()._parse_detail_payload(card=card, detail_html=detail_html)

    assert payload["job_title"] == "Assistant Manager Finance"
    assert payload["company_name"] == "Times Network"
    assert payload["job_type"] == "Full-time"
    assert payload["experience_text"] == "Fresher"
    assert "Chartered Accountant" in (payload["job_description"] or "")


def test_linkedin_query_selection_drops_location_suffixes() -> None:
    request = RunCreateRequest(
        roles=["CA Fresher"],
        locations=["Mumbai"],
        keywords_include=["GST"],
    )

    queries = LinkedInPublicScraper().build_search_urls(
        queries=["CA Fresher", "CA Fresher Mumbai", "CA Fresher GST"],
        request=request,
    )

    assert any("keywords=CA+Fresher&location=Mumbai" in url for url in queries)
    assert not any("keywords=CA+Fresher+Mumbai&location=Mumbai" in url for url in queries)


def test_linkedin_salary_extractor_rejects_vague_lines() -> None:
    scraper = LinkedInPublicScraper()
    description = "\n".join(
        [
            "Compensation Structure",
            "Salary as per industry standards",
            "Monday to Saturday | 10:00 AM - 8:00 PM",
            "The report shows that 30% of MBA graduates are earning below 10 lakh salary levels.",
            "The 5 lakh benchmark, once seen as basic, is now a dividing line between expectation and reality.",
            "The actual role details follow below.",
        ]
    )

    assert scraper._extract_salary_text(description) is None


def test_linkedin_salary_extractor_accepts_structured_yearly_range() -> None:
    scraper = LinkedInPublicScraper()
    description = "\n".join(
        [
            "Role overview",
            "Compensation: 8900000/yr - 15200000/yr",
        ]
    )

    assert scraper._extract_salary_text(description) == "Compensation: 8900000/yr - 15200000/yr"


def test_linkedin_relevance_check_does_not_depend_on_finance_terms() -> None:
    scraper = LinkedInPublicScraper()
    request = RunCreateRequest(
        domain="Software Engineering",
        roles=["Backend Engineer"],
        locations=[],
        keywords_include=[],
    )
    relevant_job = SimpleNamespace(
        job_title="Backend Engineer",
        job_description="Java Spring Boot backend engineer building REST APIs.",
    )
    unrelated_finance_job = SimpleNamespace(
        job_title="Finance Executive",
        job_description="Finance accounting and GST responsibilities.",
    )

    assert scraper._is_relevant_job(
        role_seed="Backend Engineer",
        request=request,
        job=relevant_job,
        query_terms=["backend engineer java"],
    )
    assert not scraper._is_relevant_job(
        role_seed="Backend Engineer",
        request=request,
        job=unrelated_finance_job,
        query_terms=["backend engineer java"],
    )
