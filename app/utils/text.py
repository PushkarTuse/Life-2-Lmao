from __future__ import annotations

import re


def normalize_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def normalize_multiline_text(value: str) -> str:
    lines = [normalize_whitespace(line) for line in value.splitlines()]
    return "\n".join(line for line in lines if line).strip()
