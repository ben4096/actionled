"""The first day of each season, in local time (Meeus, Astronomical Algorithms, chapter 27; good to a minute or so)."""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

NAMES = ("spring", "summer", "autumn", "winter")
_MEAN = (  # polynomials in thousands of years from 2000: March, June, September, December
    (2451623.80984, 365242.37404, 0.05169, -0.00411, -0.00057),
    (2451716.56767, 365241.62603, 0.00325, 0.00888, -0.00030),
    (2451810.21715, 365242.01767, -0.11575, 0.00337, 0.00078),
    (2451900.05952, 365242.74049, -0.06223, -0.00823, 0.00032),
)
_TERMS = (
    (485, 324.96, 1934.136), (203, 337.23, 32964.467), (199, 342.08, 20.186), (182, 27.85, 445267.112),
    (156, 73.14, 45036.886), (136, 171.52, 22518.443), (77, 222.54, 65928.934), (74, 296.72, 3034.906),
    (70, 243.58, 9037.513), (58, 119.81, 33718.147), (52, 297.17, 150.678), (50, 21.02, 2281.226),
    (45, 247.54, 29929.562), (44, 325.15, 31555.956), (29, 60.93, 4443.417), (18, 155.12, 67555.328),
    (17, 288.79, 4562.452), (16, 198.04, 62894.029), (14, 199.76, 31436.921), (12, 95.39, 14577.848),
    (12, 287.11, 31931.756), (12, 320.81, 34777.259), (9, 227.73, 1222.114), (8, 15.45, 16859.074),
)


def season_start(year: int, season: int) -> datetime:
    """season: 0 spring, 1 summer, 2 autumn, 3 winter (northern hemisphere). UTC."""
    y = (year - 2000) / 1000
    jde = sum(k * y ** i for i, k in enumerate(_MEAN[season]))
    t = (jde - 2451545.0) / 36525
    w = math.radians(35999.373 * t - 2.47)
    spread = 1 + 0.0334 * math.cos(w) + 0.0007 * math.cos(2 * w)
    jde += 0.00001 * sum(a * math.cos(math.radians(b + c * t)) for a, b, c in _TERMS) / spread
    return datetime(2000, 1, 1, 12, tzinfo=timezone.utc) + timedelta(days=jde - 2451545.0, seconds=-70)


@lru_cache(maxsize=16)
def _days(year: int) -> dict[date, str]:
    return {season_start(year, i).astimezone().date(): name for i, name in enumerate(NAMES)}


def season_starting(day: date) -> str | None:
    """The season whose first day it is, if any."""
    return _days(day.year).get(day)
