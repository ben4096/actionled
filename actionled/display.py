"""The carousel: shows enabled pages in turn; notifications cut in and are never cut off."""

from __future__ import annotations

import asyncio
import logging
import math
import random
import time
from collections import deque
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

import aiohttp

from .ha import HomeAssistant
from .icons import weather_icon
from .panel import Interrupted, Panel, PanelError
from .render import Frame, Renderer
from .scenes import COUNTDOWN_SECONDS, SCENES, countdown_on, feast_on, programme, star_on
from .schedule import EVENING, NIGHT, phase_at
from .settings import SEASON, SURPRISE, Settings
from .sources import Weather

log = logging.getLogger(__name__)


COUNTDOWN_MARGIN = 28  # seconds its upload may take
COUNTDOWN_LEAD = 60  # seconds before midnight when New Year's countdown starts uploading
HOLD_HOURS = 12  # a kept notification older than this is stale by the time the screen comes back
FILM_PLAYS = 2  # a film always plays whole, this many times


@dataclass
class Notice:
    label: str
    frame: Frame
    seconds: float
    keep: bool = False  # arriving while the screen is off: shown when it comes back on
    since: float = 0.0  # time.monotonic() when it arrived
    film: bool = False  # a film played on demand: every message goes before it


class Display:
    def __init__(self, settings: Settings, panel: Panel, renderer: Renderer, ha: HomeAssistant,
                 http: aiohttp.ClientSession) -> None:
        self.settings = settings
        self.panel = panel
        self.renderer = renderer
        self.ha = ha
        self.http = http
        self.weather = Weather(settings.latitude, settings.longitude)
        self.notices: deque[Notice] = deque()
        self.held: deque[Notice] = deque(maxlen=20)  # kept notifications waiting for the screen
        self.paused_until = 0.0
        self.current = ""
        self.current_frame: Frame | None = None
        self.last_error: str | None = None
        self._last_sent: bytes | None = None
        self._index = 0
        self._last_surprise: str | None = None
        self._deck: list[str] = []  # films the "surprise" pages have yet to play
        self._deck_day: date | None = None
        self._counted: int | None = None  # year whose last seconds were counted down
        self._played: dict[str, float] = {}  # animation page -> time.monotonic() of its last film
        self._wake = asyncio.Event()
        self._blanked = False
        self.phase: str | None = None  # night mode: day / evening / night, None when off
        self.level = settings.brightness  # brightness in force now (day or evening value)
        self.renderer.configure(settings, self.level)
        self.sync_ha_templates()
        self._sync_panel_commands()

    # ---- inputs ------------------------------------------------------------

    def sync_ha_templates(self) -> None:
        self.ha.set_templates({p["id"]: p["template"] for p in self.settings.pages
                               if p["type"] == "ha" and p.get("enabled", True)})

    def _sync_panel_commands(self) -> None:
        """Brightness the panel gets back after every reconnection (panel mode only)."""
        s = self.settings
        level = self.level if s.brightness_mode == "panel" else 100
        self.panel.after_connect = [Panel.brightness_command(level)]

    def settings_changed(self, changed: list[str] | None = None) -> None:
        s = self.settings
        self.renderer.configure(s, self.level)
        self.panel.configure(s.panel_address, s.chunk_size, s.fast_write, s.bridge)
        self.weather = Weather(s.latitude, s.longitude)
        self.ha.set_event_type(s.ha_event)
        self.sync_ha_templates()
        self._sync_panel_commands()
        if changed and {"schedule_enabled", "dim_at", "night_brightness", "off_at", "on_at", "new_year_until"} & set(changed):
            self.phase = "recheck"  # re-apply the night mode on the next loop turn
        if changed and "brightness_mode" in changed:
            asyncio.get_running_loop().create_task(self._apply_brightness())
        self._last_sent = None  # re-render the current page with the new look
        self._wake.set()

    # ---- screen ------------------------------------------------------------

    async def _apply_brightness(self) -> None:
        s = self.settings
        try:
            await self.panel.set_brightness(self.level if s.brightness_mode == "panel" else 100)
        except PanelError as error:
            self.last_error = str(error)
            log.warning("brightness not applied: %s", error)

    async def _set_level(self, level: int) -> None:
        self.level = max(0, min(100, int(level)))
        self._sync_panel_commands()
        if self.settings.brightness_mode == "panel":
            await self._apply_brightness()
        else:
            self.renderer.configure(self.settings, self.level)
            self._last_sent = None
            self._wake.set()

    async def set_brightness(self, level: int) -> None:
        """Manual change: applies now and is kept as the day (or, in the evening, the night) brightness."""
        s = self.settings
        level = max(0, min(100, int(level)))
        if self.phase == EVENING:
            s.night_brightness = level
        else:
            s.brightness = level
        s.save()
        await self._set_level(level)

    async def _apply_schedule(self) -> None:
        """Night mode acts only when the part of the day changes, so manual changes hold until then."""
        s = self.settings
        if s.schedule_enabled and s.dim_at == "sunset":
            await self.weather.current(self.http)  # cached; brings today's sunset
        phase = phase_at(datetime.now(), s, self.weather.sunset)
        if phase == self.phase:
            return
        try:
            if phase is None:
                await self._set_level(s.brightness)  # schedule switched off: back to the day setting
                if self.phase == NIGHT and not s.screen_on:
                    await self.set_screen(True)
            elif phase == NIGHT:
                if s.screen_on:
                    await self.set_screen(False)
            else:
                if not s.screen_on:
                    await self.set_screen(True)
                await self._set_level(s.night_brightness if phase == EVENING else s.brightness)
        except PanelError as error:
            log.warning("night mode: %s not applied yet (%s)", phase, error)
            return  # retried on the next loop turn
        log.info("night mode: %s -> %s", self.phase, phase)
        self.phase = phase

    async def set_screen(self, on: bool) -> None:
        s = self.settings
        s.screen_on = bool(on)
        s.save()
        if s.power_mode == "panel":
            await self.panel.set_power(on)
        self._blanked = False
        self._last_sent = None
        if on:
            self._release_held()
        else:
            self.held.extend(n for n in self.notices if n.keep)
            self.notices.clear()
        self._wake.set()

    def _release_held(self) -> None:
        fresh = [n for n in self.held if time.monotonic() - n.since < HOLD_HOURS * 3600]
        self.held.clear()
        if fresh:
            log.info("screen back on: %d kept notification(s) to show", len(fresh))
        self.notices.extend(fresh)

    def notify(self, frame: Frame, label: str, seconds: float | None = None, keep: bool = False,
               film: bool = False) -> None:
        if film:
            seconds = max(seconds or 0, FILM_PLAYS * frame.seconds)  # whole plays, never cut half way
        seconds = seconds or self.settings.notify_seconds
        if frame.kind == "gif" and not film:
            seconds = max(seconds, 2 * frame.seconds)  # let a scrolling GIF come round twice
        elif frame.kind == "text":
            seconds = max(seconds, 1.2 * frame.seconds)  # at least one full pass of the panel's scroll
        notice = Notice(label, frame, seconds, keep, time.monotonic(), film)
        if not self.settings.screen_on:
            if keep:
                self.held.append(notice)
                log.info("screen is off: %s kept for later", label)
            else:
                log.info("screen is off: %s dropped", label)
            return
        self._queue(notice)

    def _queue(self, notice: Notice) -> None:
        """Messages in order of arrival, films after them; a message also stops a film on its way or playing."""
        if notice.film:
            self.notices.append(notice)
        else:
            place = next((i for i, n in enumerate(self.notices) if n.film), len(self.notices))
            self.notices.insert(place, notice)
            self.panel.interrupt.set()
        self._wake.set()

    def notify_text(self, data: dict) -> Frame:
        """Render and queue a text notification; raises ValueError on bad input."""
        text = str(data.get("text") or "").strip()
        effect = data.get("effect") or None
        if effect == SEASON:
            effect = star_on(datetime.now().date())
            if not text and not effect:
                raise ValueError("no film is in season")
        if not text and effect not in SCENES:
            raise ValueError("'text' is required (unless 'effect' is an animation)")
        frame = self.renderer.text(text, data.get("color") or "ffffff", data.get("icon") or None,
                                   data.get("bg") or "000000", effect)
        seconds = data.get("seconds")
        keep = data.get("keep") in (True, 1) or str(data.get("keep", "")).lower() in ("true", "1", "yes", "on")
        self.notify(frame, f"message: {text[:40]}" if text else f"animation: {effect}", float(seconds) if seconds else None, keep, film=not text)
        return frame

    def on_ha_notify(self, data: dict) -> None:
        try:
            self.notify_text(data)
        except (ValueError, TypeError) as error:
            log.warning("ignored HA notification: %s", error)

    def pause(self, minutes: float) -> None:
        self.paused_until = time.monotonic() + minutes * 60
        self.panel.interrupt.set()
        self._wake.set()

    def resume(self) -> None:
        self.paused_until = 0.0
        self._wake.set()

    # ---- pages -------------------------------------------------------------

    async def render_page(self, page: dict) -> Frame | None:
        kind = page["type"]
        if kind == "clock":
            return self.renderer.clock()
        if kind == "date":
            return self.renderer.date()
        if kind == "weather":
            value = await self.weather.current(self.http)
            if value is None:
                return None
            temp, code = value
            color = "6ab4ff" if temp < 5 else "ffffff" if temp < 25 else "ff8c3c"
            return self.renderer.text(f"{round(temp)}°C", color, weather_icon(code))
        if kind == "text":
            return self.renderer.text(page["text"], page.get("color", "ffffff"), page.get("icon"),
                                      effect=page.get("effect"))
        if kind == "ha":
            text = self.ha.values.get(page["id"], "")
            if not text:
                return None  # not rendered yet, or the template chose to show nothing
            return self.renderer.text(text, page.get("color", "ffffff"), page.get("icon"),
                                      effect=page.get("effect"))
        if kind == "animation":
            if not self._film_due(page):
                return None
            name = self._next_surprise() if page["scene"] == SURPRISE else page["scene"]
            if name is None:
                return None  # no theme in season
            frame = self.renderer.text("", effect=name)
            loops = max(FILM_PLAYS, math.ceil(page["seconds"] / frame.seconds))  # whole loops, never cut half way
            return replace(frame, seconds=loops * frame.seconds)
        return None

    def _next_surprise(self) -> str | None:
        """The next film of the programme, which starts afresh every day."""
        today = datetime.now().date()
        if not self._deck or self._deck_day != today:
            self._deck, self._deck_day = programme(today), today
            if len(self._deck) > 1 and self._deck[0] == self._last_surprise:
                self._deck.append(self._deck.pop(0))  # never the same one twice in a row
        self._last_surprise = self._deck.pop(0) if self._deck else None
        return self._last_surprise

    def _film_due(self, page: dict) -> bool:
        """Films are rare enough to stay a treat, except on feast days."""
        last = self._played.get(page["id"])
        if last is None or feast_on(datetime.now().date()):
            return True
        return time.monotonic() - last >= page["every"] * 60

    @staticmethod
    def page_label(page: dict) -> str:
        names = {"clock": "clock", "date": "date", "weather": "weather",
                 "animation": f"animation: {page.get('scene')}"}
        return page.get("name") or names.get(page["type"], page["id"])

    # ---- loop --------------------------------------------------------------

    async def _sleep(self, seconds: float, interruptible: bool = True) -> None:
        # _wake is cleared at the top of each loop turn, so an event that arrived
        # while a frame was uploading still cuts this wait short.
        if not interruptible:
            await asyncio.sleep(seconds)
            return
        try:
            await asyncio.wait_for(self._wake.wait(), seconds)
        except TimeoutError:
            pass

    def _to_midnight(self) -> float | None:
        """Seconds to midnight on New Year's Eve, as long as its countdown is still to play."""
        now = datetime.now()
        if self._counted == now.year or countdown_on(now.date()) is None:
            return None
        midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time())
        return (midnight - now).total_seconds()

    def _until_countdown(self, seconds: float) -> float:
        """A wait that does not run past the moment to prepare the countdown."""
        left = self._to_midnight()
        if left is None or left <= COUNTDOWN_LEAD:
            return seconds
        return min(seconds, left - COUNTDOWN_LEAD)

    async def _countdown(self, left: float) -> None:
        """Send the film ahead of time, start it so that zero falls on midnight, then celebrate."""
        year = datetime.now().year
        film = countdown_on(datetime.now().date())
        frame = Frame("gif", film.data, film.seconds, film.screen)
        start_at = time.monotonic() + left - COUNTDOWN_SECONDS
        try:
            shown = await self._show("New Year countdown", frame, yielding=True, start_at=start_at)
        except Interrupted:
            return  # a message first; run() comes back here if there is time left
        self._counted = year
        if shown:
            await self._sleep(COUNTDOWN_SECONDS + 6)  # the next film uploads while this one goes on
            for i, page in enumerate(p for p in self.settings.pages if p.get("enabled", True)):
                if page["type"] == "animation":
                    self._index = i
                    break

    async def _show(self, label: str, frame: Frame, yielding: bool = False, start_at: float | None = None) -> bool:
        """Raises Interrupted if yielding and something more urgent came up during the upload."""
        if frame.data == self._last_sent:
            self.current = label
            return True
        try:
            if frame.kind == "gif":
                await self.panel.send_gif(frame.data, yielding, start_at)
            elif frame.kind == "text":
                await self.panel.send_text(frame.data)
            else:
                await self.panel.send_png(frame.data)
        except Interrupted:
            self._last_sent = None
            raise
        except PanelError as error:
            self.last_error = str(error)
            self._last_sent = None
            log.error("cannot show %s: %s", label, error)
            return False
        self._last_sent = frame.data
        self.current = label
        self.current_frame = frame
        self.last_error = None
        return True

    async def _screen_off(self) -> None:
        """Screen off: nothing goes to the panel; in software mode it first gets a black frame."""
        if self.settings.power_mode == "software" and not self._blanked:
            black = self.renderer.blank()
            if await self._show("screen off", black):
                self._blanked = True
        self.current = "screen off"
        await self._sleep(60)  # wake up to follow the night mode

    async def run(self) -> None:
        failures = 0
        empty = 0
        while True:
            self._wake.clear()
            self.panel.interrupt.clear()
            await self._apply_schedule()
            if not self.settings.screen_on:
                await self._screen_off()
                continue
            remaining = self.paused_until - time.monotonic()
            if remaining > 0:
                if self.panel.connected:
                    await self.panel.close()
                    self._last_sent = None
                    self.current = "paused (Bluetooth released)"
                    log.info("paused for %.0f min: the phone app can connect now", remaining / 60)
                await self._sleep(remaining)
                continue

            if self.notices:
                notice = self.notices.popleft()
                try:
                    shown = await self._show(notice.label, notice.frame, yielding=notice.film)
                except Interrupted:
                    self.notices.append(notice)  # films wait at the end of the queue
                    continue
                if shown:
                    failures = 0
                    await self._sleep(notice.seconds, interruptible=notice.film)
                else:
                    failures += 1
                    await self._sleep(min(60, 5 * failures))
                continue

            left = self._to_midnight()
            if left is not None and COUNTDOWN_SECONDS + COUNTDOWN_MARGIN < left <= COUNTDOWN_LEAD:
                await self._countdown(left)
                continue

            pages = [p for p in self.settings.pages if p.get("enabled", True)]
            if not pages:
                await self._sleep(5)
                continue
            self._index %= len(pages)
            page = pages[self._index]
            self._index += 1
            try:
                frame = await self.render_page(page)
            except Exception:
                log.exception("page %s failed to render", page["id"])
                frame = None
            if frame is None:
                empty += 1
                if empty >= len(pages):  # a full round with nothing to show
                    empty = 0
                    await self._sleep(5)
                continue
            empty = 0
            try:
                shown = await self._show(self.page_label(page), frame, yielding=True)
            except Interrupted:
                self._index -= 1  # this page again, after the message
                if page["type"] == "animation" and page["scene"] == SURPRISE and self._last_surprise:
                    self._deck.insert(0, self._last_surprise)  # and the same film
                continue
            if shown:
                failures = 0
                if page["type"] == "animation":
                    self._played[page["id"]] = time.monotonic()
                await self._sleep(self._until_countdown(max(self.settings.page_seconds, frame.seconds)))
            else:
                failures += 1
                await self._sleep(min(60, 5 * failures))

    def status(self) -> dict:
        paused = max(0.0, self.paused_until - time.monotonic())
        return {
            "panel": {
                "connected": self.panel.connected,
                "address": self.panel.address or self.panel.found_address,
                "via": self.panel.via,
                "device_type": self.panel.device_type,
                "mtu": self.panel.mtu,
                "last_upload": self.panel.last_upload,
            },
            "screen": {
                "on": self.settings.screen_on,
                "brightness": self.level,
                "phase": self.phase,
                "brightness_mode": self.settings.brightness_mode,
                "power_mode": self.settings.power_mode,
            },
            "showing": self.current,
            "paused_minutes": round(paused / 60, 1),
            "pending_notifications": len(self.notices),
            "kept_for_screen_on": len(self.held),
            "last_error": self.last_error,
            "ha": self.ha.status(),
            "ha_values": self.ha.values,
            "ha_errors": self.ha.template_errors,
        }
