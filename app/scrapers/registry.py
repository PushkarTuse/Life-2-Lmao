from __future__ import annotations

from app.scrapers.adapters.generic_bs4 import GenericBs4Scraper
from app.scrapers.adapters.generic_playwright import GenericPlaywrightScraper
from app.scrapers.adapters.greenhouse import GreenhouseScraper
from app.scrapers.adapters.lever import LeverScraper
from app.scrapers.adapters.linkedin_public import LinkedInPublicScraper
from app.scrapers.adapters.workday import WorkdayScraper
from app.scrapers.base import BaseScraper


def build_scraper_registry() -> dict[str, BaseScraper]:
    scrapers: list[BaseScraper] = [
        LinkedInPublicScraper(),
        GreenhouseScraper(),
        LeverScraper(),
        WorkdayScraper(),
        GenericBs4Scraper(),
        GenericPlaywrightScraper(),
    ]
    return {scraper.name: scraper for scraper in scrapers}
