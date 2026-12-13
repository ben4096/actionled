"""Night mode: which part of the day it is, from the settings and today's sunset."""

from __future__ import annotations

from datetime import datetime, time

from .settings import Settings, parse_hhmm

DAY, EVENING, NIGHT = "day", "evening", "night"
FALLBACK_SUNSET = time(18, 0)


def in_window(t: time, start: time, end: time) -> bool:
    """t in [start, end), the window possibly running over midnight."""
    if start <= end:
        return start <= t < end
    return t >= start or t < end


def new_year_night(now: datetime, off: time, s: Settings) -> bool:
    """New Year's Eve after the usual bedtime of the screen, until new_year_until."""
    until = parse_hhmm(s.new_year_until)
    if until is None or until >= time(12):
        return False
    if (now.month, now.day) == (12, 31):
        return now.time() >= max(off, time(12)) and off >= time(12)
    return (now.month, now.day) == (1, 1) and now.time() < until


def phase_at(now: datetime, s: Settings, sunset: datetime | None) -> str | None:
    """None when the schedule is off; else day (normal brightness), evening (dimmed) or night (screen off)."""
    if not s.schedule_enabled:
        return None
    t = now.time()
    on = parse_hhmm(s.on_at) or time(7, 0)
    off = parse_hhmm(s.off_at)  # None: the screen never goes off
    if s.dim_at == "sunset":
        dim = sunset.time() if sunset is not None else FALLBACK_SUNSET
    else:
        dim = parse_hhmm(s.dim_at) or FALLBACK_SUNSET
    if off is not None and in_window(t, off, on):
        if new_year_night(now, off, s):
            return EVENING
        return NIGHT
    if in_window(t, dim, off or on):
        return EVENING
    return DAY
