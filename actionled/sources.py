"""Built-in data sources."""

from __future__ import annotations

import logging
import time

import aiohttp

log = logging.getLogger(__name__)


class Weather:
    """Current temperature and WMO weather code from Open-Meteo (free, no API key)."""

    URL = "https://api.open-meteo.com/v1/forecast"
    TTL = 600  # seconds between fetches
    RETRY = 120  # seconds before retrying after a failure

    def __init__(self, latitude: float, longitude: float) -> None:
        self.params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,weather_code",
            "timezone": "auto",
        }
        self._value: tuple[float, int] | None = None
        self._next_fetch = 0.0

    async def current(self, http: aiohttp.ClientSession) -> tuple[float, int] | None:
        if time.monotonic() < self._next_fetch:
            return self._value
        try:
            async with http.get(self.URL, params=self.params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                resp.raise_for_status()
                data = (await resp.json())["current"]
            self._value = (float(data["temperature_2m"]), int(data["weather_code"]))
            self._next_fetch = time.monotonic() + self.TTL
        except Exception as error:  # keep the last value if the network hiccups
            log.warning("weather fetch failed: %s", error)
            self._next_fetch = time.monotonic() + self.RETRY
        return self._value
