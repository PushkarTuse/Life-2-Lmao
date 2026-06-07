from __future__ import annotations

from typing import Callable, Sequence

from app.models.runs import RunCreateRequest
from app.scrapers.base import BaseScraper, ScrapeProgress, ScrapeResult


class GenericPlaywrightScraper(BaseScraper):
    name = "generic_playwright"

    def search(
        self,
        *,
        role_seed: str,
        queries: Sequence[str],
        request: RunCreateRequest,
        progress_callback: Callable[[ScrapeProgress], None] | None = None,
    ) -> ScrapeResult:
        _ = (role_seed, queries, request, progress_callback)
        return ScrapeResult()
