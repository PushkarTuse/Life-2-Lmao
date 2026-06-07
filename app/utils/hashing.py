from __future__ import annotations

import hashlib


def stable_job_hash(*, company_name: str, job_title: str, location: str) -> str:
    payload = "||".join(
        [
            company_name.strip().lower(),
            job_title.strip().lower(),
            location.strip().lower(),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
