"""Salary text parser for common Indian job-market compensation formats."""
from __future__ import annotations

import re

AMOUNT = r"\d[\d,]*(?:\.\d+)?(?:\s*[kK])?"
RANGE_SEP = r"(?:-|–|to)"
CURRENCY = r"(?:₹|rs\.?\s*|inr\s*)"
YEARLY_UNIT = r"(?:per\s*annum|p\.?a\.?|/\s*(?:yr|year|yearly)|annual|yearly)"
MONTHLY_UNIT = r"(?:per\s*month|/\s*(?:mo|month)|monthly)"

_LPA = re.compile(
    rf"({AMOUNT})\s*{RANGE_SEP}\s*({AMOUNT})\s*(?:lpa|lakhs?\s*(?:per\s*annum|p\.?a\.?))",
    re.IGNORECASE,
)
_LPA_SINGLE = re.compile(
    rf"({AMOUNT})\s*(?:lpa|lakhs?\s*(?:per\s*annum|p\.?a\.?))",
    re.IGNORECASE,
)
_CTC_RANGE = re.compile(
    rf"ctc[:\s]*(?:{CURRENCY})?({AMOUNT})\s*{RANGE_SEP}\s*({AMOUNT})\s*(?:lpa|lakhs?)?",
    re.IGNORECASE,
)
_CTC_SINGLE = re.compile(
    rf"ctc[:\s]*(?:{CURRENCY})?({AMOUNT})\s*(?:lpa|lakhs?)?",
    re.IGNORECASE,
)
_MONTHLY_RANGE = re.compile(
    rf"(?:{CURRENCY})({AMOUNT})(?:\s*{MONTHLY_UNIT})?\s*{RANGE_SEP}\s*(?:{CURRENCY})?({AMOUNT})\s*{MONTHLY_UNIT}",
    re.IGNORECASE,
)
_MONTHLY_SINGLE = re.compile(
    rf"(?:{CURRENCY})({AMOUNT})\s*{MONTHLY_UNIT}",
    re.IGNORECASE,
)
_YEARLY_RANGE = re.compile(
    rf"(?:{CURRENCY})({AMOUNT})(?:\s*{YEARLY_UNIT})?\s*{RANGE_SEP}\s*(?:{CURRENCY})?({AMOUNT})\s*{YEARLY_UNIT}",
    re.IGNORECASE,
)
_YEARLY_SINGLE = re.compile(
    rf"(?:{CURRENCY})({AMOUNT})\s*{YEARLY_UNIT}",
    re.IGNORECASE,
)
_STIPEND_RANGE = re.compile(
    rf"stipend[:\s]*(?:{CURRENCY})?({AMOUNT})\s*{RANGE_SEP}\s*(?:{CURRENCY})?({AMOUNT})",
    re.IGNORECASE,
)
_STIPEND_SINGLE = re.compile(
    rf"stipend[:\s]*(?:{CURRENCY})?({AMOUNT})",
    re.IGNORECASE,
)
_GENERIC_RUPEE_RANGE = re.compile(
    rf"(?:{CURRENCY})({AMOUNT})\s*{RANGE_SEP}\s*(?:{CURRENCY})?({AMOUNT})",
    re.IGNORECASE,
)
_GENERIC_RUPEE_SINGLE = re.compile(
    rf"(?:{CURRENCY})({AMOUNT})",
    re.IGNORECASE,
)
_NOT_DISCLOSED = re.compile(
    r"(?:not\s*disclosed|confidential|as\s*per\s*industry|competitive)",
    re.IGNORECASE,
)
_VAGUE_SALARY = re.compile(
    r"(?:compensation\s+structure|salary\s+as\s+per\s+industry\s+standards?|"
    r"competitive\s+compensation|competitive\s+salary|salary\s+and\s+perks|"
    r"perks\s*&\s*benefits|benefits\s+package)",
    re.IGNORECASE,
)


def _parse_amount(value: str) -> float:
    cleaned = value.replace(",", "").strip()
    multiplier = 1
    if cleaned.lower().endswith("k"):
        multiplier = 1_000
        cleaned = cleaned[:-1].strip()
    return float(cleaned) * multiplier


def _lpa_to_absolute(value: float) -> float:
    return value * 100_000


def parse_salary_text(value: str) -> tuple[float | None, float | None, str]:
    """Parse salary text into (salary_min, salary_max, currency)."""
    cleaned = value.strip()
    if not cleaned:
        return (None, None, "INR")

    if _NOT_DISCLOSED.search(cleaned) or _VAGUE_SALARY.search(cleaned):
        return (None, None, "INR")

    match = _LPA.search(cleaned)
    if match:
        return (
            _lpa_to_absolute(_parse_amount(match.group(1))),
            _lpa_to_absolute(_parse_amount(match.group(2))),
            "INR",
        )

    match = _LPA_SINGLE.search(cleaned)
    if match:
        value_single = _lpa_to_absolute(_parse_amount(match.group(1)))
        return (value_single, value_single, "INR")

    match = _CTC_RANGE.search(cleaned)
    if match:
        low = _parse_amount(match.group(1))
        high = _parse_amount(match.group(2))
        if low < 200 and high < 200:
            return (_lpa_to_absolute(low), _lpa_to_absolute(high), "INR")
        return (low, high, "INR")

    match = _CTC_SINGLE.search(cleaned)
    if match:
        value_single = _parse_amount(match.group(1))
        if value_single < 200:
            value_single = _lpa_to_absolute(value_single)
        return (value_single, value_single, "INR")

    match = _MONTHLY_RANGE.search(cleaned)
    if match:
        return (_parse_amount(match.group(1)), _parse_amount(match.group(2)), "INR")

    match = _MONTHLY_SINGLE.search(cleaned)
    if match:
        value_single = _parse_amount(match.group(1))
        return (value_single, value_single, "INR")

    match = _YEARLY_RANGE.search(cleaned)
    if match:
        return (_parse_amount(match.group(1)), _parse_amount(match.group(2)), "INR")

    match = _YEARLY_SINGLE.search(cleaned)
    if match:
        value_single = _parse_amount(match.group(1))
        return (value_single, value_single, "INR")

    match = _STIPEND_RANGE.search(cleaned)
    if match:
        return (_parse_amount(match.group(1)), _parse_amount(match.group(2)), "INR")

    match = _STIPEND_SINGLE.search(cleaned)
    if match:
        value_single = _parse_amount(match.group(1))
        return (value_single, value_single, "INR")

    match = _GENERIC_RUPEE_RANGE.search(cleaned)
    if match:
        return (_parse_amount(match.group(1)), _parse_amount(match.group(2)), "INR")

    match = _GENERIC_RUPEE_SINGLE.search(cleaned)
    if match:
        value_single = _parse_amount(match.group(1))
        return (value_single, value_single, "INR")

    numbers = re.findall(r"\d+(?:\.\d+)?", cleaned.replace(",", ""))
    if not numbers:
        return (None, None, "INR")

    parsed = [float(number) for number in numbers[:2]]
    if len(parsed) == 1:
        return (parsed[0], parsed[0], "INR")
    return (parsed[0], parsed[1], "INR")
