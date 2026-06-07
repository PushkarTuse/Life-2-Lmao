from __future__ import annotations

import ipaddress
import logging
from dataclasses import dataclass

import requests

from app.config import Settings

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class GeoLocation:
    country: str | None = None
    region: str | None = None
    city: str | None = None


class GeoIpService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._cache: dict[str, GeoLocation] = {}

    def lookup(self, client_ip: str | None) -> GeoLocation:
        if not client_ip:
            return GeoLocation()
        if client_ip in self._cache:
            return self._cache[client_ip]
        if not self._is_public_ip(client_ip):
            return GeoLocation()
        if self.settings.geoip_provider != "ipinfo_lite" or not self.settings.geoip_token:
            return GeoLocation()

        try:
            response = requests.get(
                f"https://api.ipinfo.io/lite/{client_ip}",
                params={"token": self.settings.geoip_token},
                timeout=5,
            )
            response.raise_for_status()
            payload = response.json()
            location = GeoLocation(country=payload.get("country"))
        except Exception as exc:  # pragma: no cover - network variance
            logger.warning("Geo IP lookup failed for %s: %s", client_ip, exc)
            location = GeoLocation()

        self._cache[client_ip] = location
        return location

    def _is_public_ip(self, client_ip: str) -> bool:
        try:
            ip = ipaddress.ip_address(client_ip)
        except ValueError:
            return False
        return not any(
            (
                ip.is_private,
                ip.is_loopback,
                ip.is_link_local,
                ip.is_multicast,
                ip.is_reserved,
                ip.is_unspecified,
            )
        )
