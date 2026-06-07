"""Tests for the salary text parser."""
from __future__ import annotations

from app.utils.salary import parse_salary_text


class TestLPARange:
    def test_simple_lpa_range(self) -> None:
        assert parse_salary_text("8-12 LPA") == (800_000.0, 1_200_000.0, "INR")

    def test_lpa_range_with_spaces(self) -> None:
        assert parse_salary_text("8 - 12 LPA") == (800_000.0, 1_200_000.0, "INR")

    def test_lpa_range_decimal(self) -> None:
        assert parse_salary_text("6.5 to 10.5 LPA") == (650_000.0, 1_050_000.0, "INR")

    def test_lakhs_per_annum(self) -> None:
        assert parse_salary_text("8 - 12 Lakhs Per Annum") == (800_000.0, 1_200_000.0, "INR")


class TestLPASingle:
    def test_single_lpa(self) -> None:
        assert parse_salary_text("10 LPA") == (1_000_000.0, 1_000_000.0, "INR")

    def test_single_lakhs_pa(self) -> None:
        assert parse_salary_text("15 Lakhs PA") == (1_500_000.0, 1_500_000.0, "INR")


class TestCTC:
    def test_ctc_range_lpa(self) -> None:
        assert parse_salary_text("CTC: 8-12 LPA") == (800_000.0, 1_200_000.0, "INR")

    def test_ctc_single(self) -> None:
        assert parse_salary_text("CTC 10 LPA") == (1_000_000.0, 1_000_000.0, "INR")


class TestMonthly:
    def test_monthly_range(self) -> None:
        assert parse_salary_text("₹30,000 - ₹50,000 per month") == (30_000.0, 50_000.0, "INR")

    def test_monthly_single(self) -> None:
        assert parse_salary_text("Rs 40000 per month") == (40_000.0, 40_000.0, "INR")

    def test_monthly_slash_range(self) -> None:
        assert parse_salary_text("₹40,000/mo - ₹60,000/mo") == (40_000.0, 60_000.0, "INR")

    def test_monthly_k_range(self) -> None:
        assert parse_salary_text("₹40k to 50k per month") == (40_000.0, 50_000.0, "INR")


class TestYearly:
    def test_yearly_range(self) -> None:
        assert parse_salary_text("₹5,00,000 - ₹8,00,000 per annum") == (500_000.0, 800_000.0, "INR")

    def test_yearly_slash_range_large_numbers(self) -> None:
        assert parse_salary_text("₹8,900,000.00/yr - ₹15,200,000.00/yr") == (
            8_900_000.0,
            15_200_000.0,
            "INR",
        )

    def test_yearly_slash_range_mid_numbers(self) -> None:
        assert parse_salary_text("₹550,000.00/yr - ₹800,000.00/yr") == (
            550_000.0,
            800_000.0,
            "INR",
        )


class TestStipend:
    def test_stipend_range(self) -> None:
        assert parse_salary_text("Stipend: ₹15,000 - ₹20,000") == (15_000.0, 20_000.0, "INR")

    def test_stipend_single(self) -> None:
        assert parse_salary_text("Stipend: 15000") == (15_000.0, 15_000.0, "INR")


class TestNotDisclosed:
    def test_not_disclosed(self) -> None:
        assert parse_salary_text("Not Disclosed") == (None, None, "INR")

    def test_confidential(self) -> None:
        assert parse_salary_text("Confidential") == (None, None, "INR")

    def test_competitive(self) -> None:
        assert parse_salary_text("Competitive") == (None, None, "INR")

    def test_compensation_structure_is_vague(self) -> None:
        assert parse_salary_text("Compensation Structure") == (None, None, "INR")

    def test_salary_as_per_industry_standards_is_vague(self) -> None:
        assert parse_salary_text("Salary as per industry standards") == (None, None, "INR")


class TestEdgeCases:
    def test_empty_string(self) -> None:
        assert parse_salary_text("") == (None, None, "INR")

    def test_whitespace_only(self) -> None:
        assert parse_salary_text("   ") == (None, None, "INR")

    def test_generic_rupee_range(self) -> None:
        assert parse_salary_text("₹3,00,000 - ₹5,00,000") == (300_000.0, 500_000.0, "INR")

    def test_fallback_bare_numbers(self) -> None:
        assert parse_salary_text("50000 to 80000") == (50_000.0, 80_000.0, "INR")
