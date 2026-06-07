"""Tests for the rule-based scorer including prestige, salary tiers, and domain tags."""
from __future__ import annotations

import tempfile
from datetime import UTC, datetime, timedelta

from app.models.jobs import CanonicalJob
from app.models.runs import RunCreateRequest
from app.services.scorer import _load_prestigious_company_rules, is_prestigious_company, score_job


def _make_job(**overrides: object) -> CanonicalJob:
    defaults = {
        "run_id": "test-run",
        "role_seed": "ca fresher",
        "job_title": "Chartered Accountant",
        "company_name": "Test Corp",
        "source_name": "linkedin_public",
        "source_url": "https://example.com/job/1",
        "scraped_at": datetime.now(UTC).isoformat(),
        "hash_id": "abc123",
    }
    defaults.update(overrides)
    return CanonicalJob(**defaults)


def _make_request(**overrides: object) -> RunCreateRequest:
    defaults = {
        "domain": "Finance",
        "roles": ["CA Fresher"],
        "locations": ["Mumbai"],
    }
    defaults.update(overrides)
    return RunCreateRequest(**defaults)


class TestSalaryBoost:
    def test_salary_text_without_numeric_bounds_adds_5_points(self) -> None:
        job_with_vague_salary = _make_job(salary_text="Salary as discussed", salary_max=None)
        job_without_salary = _make_job(salary_text=None)
        request = _make_request()

        assert score_job(job=job_with_vague_salary, request=request) - score_job(
            job=job_without_salary,
            request=request,
        ) == 5

    def test_salary_tiers_increase_with_salary_max(self) -> None:
        request = _make_request()
        low = _make_job(salary_text="500000/yr", salary_max=500_000)
        mid = _make_job(salary_text="800000/yr", salary_max=800_000)
        upper = _make_job(salary_text="2000000/yr", salary_max=2_000_000)
        elite = _make_job(salary_text="5000000/yr", salary_max=5_000_000)

        low_score = score_job(job=low, request=request)
        mid_score = score_job(job=mid, request=request)
        upper_score = score_job(job=upper, request=request)
        elite_score = score_job(job=elite, request=request)

        assert low_score < mid_score < upper_score < elite_score


class TestCompanyPrestige:
    def test_prestigious_company_recognized_from_txt_fallback(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as file:
            file.write("Deloitte\nPwC\nKPMG\n")
            file.flush()
            assert is_prestigious_company("Deloitte India", file_path=file.name)
            assert not is_prestigious_company("Random Startup", file_path=file.name)

    def test_finance_prestige_boost_in_scoring(self) -> None:
        request = _make_request()
        job_prestige = _make_job(company_name="Deloitte India")
        job_normal = _make_job(company_name="Random Startup XYZ")

        assert score_job(job=job_prestige, request=request) > score_job(job=job_normal, request=request)

    def test_domain_scoped_prestige_prefers_matching_domain(self) -> None:
        assert is_prestigious_company("Google India", domain="Software Engineering")
        assert not is_prestigious_company("Google India", domain="Ad Planning")

    def test_prestige_csv_does_not_duplicate_finance_company_rules(self) -> None:
        finance_companies = [
            rule.company for rule in _load_prestigious_company_rules() if rule.domain == "Finance"
        ]
        assert len(finance_companies) == len(set(finance_companies))

    def test_non_prestige_jobs_still_receive_a_score(self) -> None:
        request = _make_request()
        score = score_job(
            job=_make_job(
                company_name="Local Advisory LLP",
                job_title="Direct Tax Analyst",
                job_description="Entry level direct tax work for freshers.",
            ),
            request=request,
        )
        assert score > 0


class TestRecencyBoost:
    def test_recent_job_gets_boost(self) -> None:
        recent_time = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
        old_time = (datetime.now(UTC) - timedelta(days=3)).isoformat()
        request = _make_request()

        score_recent = score_job(job=_make_job(date_posted=recent_time), request=request)
        score_old = score_job(job=_make_job(date_posted=old_time), request=request)
        assert score_recent > score_old


class TestRoleMatch:
    def test_exact_title_match_highest(self) -> None:
        request = _make_request(roles=["chartered accountant"])
        job = _make_job(job_title="Chartered Accountant")
        assert score_job(job=job, request=request) >= 35

    def test_partial_title_match(self) -> None:
        request = _make_request(roles=["accountant"])
        job = _make_job(job_title="Junior Chartered Accountant")
        assert score_job(job=job, request=request) >= 25

    def test_broad_preset_still_scores_alias_match(self) -> None:
        request = _make_request(roles=["CA Finance All"], locations=[])
        job = _make_job(
            job_title="Audit Associate",
            job_description="Assurance role for statutory audit and financial reporting.",
        )
        assert score_job(job=job, request=request) >= 20

    def test_domain_tag_boost_helps_backend_roles(self) -> None:
        request = _make_request(domain="Software Engineering", roles=["Backend Engineer"], locations=[])
        job = _make_job(
            role_seed="Backend Engineer",
            job_title="Backend Engineer",
            job_description="Java Spring Boot microservices and REST API development.",
        )
        generic_job = _make_job(
            role_seed="Backend Engineer",
            job_title="Backend Engineer",
            job_description="General application engineering work.",
        )

        assert score_job(job=job, request=request) > score_job(job=generic_job, request=request)


class TestKeywordExclusion:
    def test_excluded_keyword_reduces_score(self) -> None:
        request = _make_request(keywords_exclude=["intern"])
        job = _make_job(job_title="CA Intern", job_description="This is an intern position.")
        assert score_job(job=job, request=request) < 50


class TestFresherAlignment:
    def test_vice_president_title_gets_strong_penalty(self) -> None:
        request = _make_request(roles=["Direct Tax"], locations=[])
        analyst_score = score_job(
            job=_make_job(job_title="Direct Tax Analyst", job_description="Direct tax role."),
            request=request,
        )
        vp_score = score_job(
            job=_make_job(job_title="Vice President Direct Tax", job_description="Direct tax role."),
            request=request,
        )
        assert analyst_score - vp_score >= 30

    def test_senior_title_gets_strong_penalty(self) -> None:
        request = _make_request(roles=["Finance Analyst"], locations=[])
        junior_score = score_job(
            job=_make_job(job_title="Finance Analyst", job_description="Entry level finance role."),
            request=request,
        )
        senior_score = score_job(
            job=_make_job(job_title="Senior Finance Analyst", job_description="Entry level finance role."),
            request=request,
        )
        assert junior_score > senior_score

    def test_manager_title_gets_strong_penalty(self) -> None:
        request = _make_request(roles=["Finance Analyst"], locations=[])
        analyst_score = score_job(
            job=_make_job(job_title="Finance Analyst", job_description="Fresher finance role."),
            request=request,
        )
        manager_score = score_job(
            job=_make_job(job_title="Finance Manager", job_description="Finance role."),
            request=request,
        )
        assert analyst_score > manager_score

    def test_analyst_title_gets_positive_boost(self) -> None:
        request = _make_request(roles=["Finance Analyst"], locations=[])
        analyst_score = score_job(
            job=_make_job(job_title="Finance Analyst", job_description="Finance role."),
            request=request,
        )
        generic_score = score_job(
            job=_make_job(job_title="Finance Executive", job_description="Finance role."),
            request=request,
        )
        assert analyst_score > generic_score

    def test_associate_title_gets_positive_boost(self) -> None:
        request = _make_request(roles=["Audit Associate"], locations=[])
        associate_score = score_job(
            job=_make_job(job_title="Audit Associate", job_description="Audit role."),
            request=request,
        )
        generic_score = score_job(
            job=_make_job(job_title="Audit Executive", job_description="Audit role."),
            request=request,
        )
        assert associate_score > generic_score

    def test_fresher_and_trainee_titles_get_positive_boost(self) -> None:
        request = _make_request(roles=["CA Fresher"], locations=[])
        fresher_score = score_job(
            job=_make_job(job_title="Finance Trainee", job_description="Fresher role."),
            request=request,
        )
        generic_score = score_job(
            job=_make_job(job_title="Finance Executive", job_description="Finance role."),
            request=request,
        )
        assert fresher_score > generic_score

    def test_zero_to_two_years_experience_gets_boost(self) -> None:
        request = _make_request(roles=["Finance Analyst"], locations=[])
        fresher_score = score_job(
            job=_make_job(
                job_title="Finance Analyst",
                job_description="Finance role.",
                experience_text="0-2 years",
            ),
            request=request,
        )
        mid_score = score_job(
            job=_make_job(
                job_title="Finance Analyst",
                job_description="Finance role.",
                experience_text="3-4 years",
            ),
            request=request,
        )
        assert fresher_score > mid_score

    def test_five_plus_years_description_gets_penalty(self) -> None:
        request = _make_request(roles=["Finance Analyst"], locations=[])
        fresher_score = score_job(
            job=_make_job(
                job_title="Finance Analyst",
                job_description="Entry level finance role for freshers.",
            ),
            request=request,
        )
        senior_score = score_job(
            job=_make_job(
                job_title="Finance Analyst",
                job_description="Requires 5+ years and managerial experience.",
            ),
            request=request,
        )
        assert fresher_score > senior_score

    def test_senior_role_ranks_below_analyst_role_with_similar_metadata(self) -> None:
        request = _make_request(roles=["CA Finance All"], locations=[])
        analyst_score = score_job(
            job=_make_job(
                job_title="Financial Reporting Analyst",
                job_description="0-2 years, fresher-friendly reporting role.",
                company_name="Random Startup",
                experience_text="0-2 years",
            ),
            request=request,
        )
        senior_score = score_job(
            job=_make_job(
                job_title="Vice President Financial Reporting",
                job_description="5+ years of managerial experience required.",
                company_name="Random Startup",
                experience_text="5+ years",
            ),
            request=request,
        )
        assert analyst_score > senior_score
