from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable, Sequence

from app.models.jobs import CanonicalJob
from app.models.runs import RunCreateRequest


@dataclass(slots=True)
class ScrapeError:
    source_name: str
    stage: str
    error_type: str
    message: str
    url: str | None = None


@dataclass(slots=True)
class ScrapeResult:
    jobs: list[CanonicalJob] = field(default_factory=list)
    errors: list[ScrapeError] = field(default_factory=list)
    urls_visited: int = 0
    status_counts: dict[str, int] = field(default_factory=dict)
    tested_urls: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ScrapeProgress:
    phase: str
    jobs_found: int = 0
    urls_visited: int = 0
    current_query: str | None = None
    query_index: int | None = None
    total_queries: int | None = None


class BaseScraper(ABC):
    name: str = "base"

    @abstractmethod
    def search(
        self,
        *,
        role_seed: str,
        queries: Sequence[str],
        request: RunCreateRequest,
        progress_callback: Callable[[ScrapeProgress], None] | None = None,
    ) -> ScrapeResult:
        raise NotImplementedError
