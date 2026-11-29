"""The carousel: shows enabled pages in turn; notifications cut in and are never cut off."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from dataclasses import dataclass

import aiohttp

from .ha import HomeAssistant
from .icons import weather_icon
from .panel import Panel, PanelError
from .render import Frame, Renderer
from .settings import Settings
from .sources import Weather

log = logging.getLogger(__name__)


@dataclass
class Notice:
    label: str
    frame: Frame
    seconds: float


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
        self.paused_until = 0.0
        self.current = ""
        self.current_frame: Frame | None = None
        self.last_error: str | None = None
        self._last_sent: bytes | None = None
        self._index = 0
        self._wake = asyncio.Event()
        self.sync_ha_templates()

    # ---- inputs ------------------------------------------------------------

    def sync_ha_templates(self) -> None:
        self.ha.set_templates({p["id"]: p["template"] for p in self.settings.pages
                               if p["type"] == "ha" and p.get("enabled", True)})

    def settings_changed(self) -> None:
        s = self.settings
        self.renderer.configure(s)
        self.panel.configure(s.panel_address, s.chunk_size, s.fast_write)
        self.weather = Weather(s.latitude, s.longitude)
        self.ha.set_event_type(s.ha_event)
        self.sync_ha_templates()
        self._last_sent = None  # re-render the current page with the new look
        self._wake.set()

    def notify(self, frame: Frame, label: str, seconds: float | None = None) -> None:
        seconds = seconds or self.settings.notify_seconds
        if frame.kind == "gif":
            seconds = max(seconds, 2 * frame.seconds)  # let a scrolling text run twice
        self.notices.append(Notice(label, frame, seconds))
        self._wake.set()

    def notify_text(self, data: dict) -> Frame:
        """Render and queue a text notification; raises ValueError on bad input."""
        text = str(data.get("text") or "").strip()
        if not text:
            raise ValueError("'text' is required")
        frame = self.renderer.text(text, data.get("color") or "ffffff", data.get("icon") or None,
                                   data.get("bg") or "000000")
        seconds = data.get("seconds")
        self.notify(frame, f"message: {text[:40]}", float(seconds) if seconds else None)
        return frame

    def on_ha_notify(self, data: dict) -> None:
        try:
            self.notify_text(data)
        except (ValueError, TypeError) as error:
            log.warning("ignored HA notification: %s", error)

    def pause(self, minutes: float) -> None:
        self.paused_until = time.monotonic() + minutes * 60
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
            return self.renderer.text(page["text"], page.get("color", "ffffff"), page.get("icon"))
        if kind == "ha":
            text = self.ha.values.get(page["id"], "")
            if not text:
                return None  # not rendered yet, or the template chose to show nothing
            return self.renderer.text(text, page.get("color", "ffffff"), page.get("icon"))
        return None

    @staticmethod
    def page_label(page: dict) -> str:
        names = {"clock": "clock", "date": "date", "weather": "weather"}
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

    async def _show(self, label: str, frame: Frame) -> bool:
        if frame.data == self._last_sent:
            self.current = label
            return True
        try:
            if frame.kind == "gif":
                await self.panel.send_gif(frame.data)
            else:
                await self.panel.send_png(frame.data)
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

    async def run(self) -> None:
        if self.settings.brightness is not None:
            try:
                await self.panel.set_brightness(self.settings.brightness)
            except PanelError as error:
                log.warning("brightness not set: %s", error)
        failures = 0
        empty = 0
        while True:
            self._wake.clear()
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
                if await self._show(notice.label, notice.frame):
                    failures = 0
                    await self._sleep(notice.seconds, interruptible=False)
                else:
                    failures += 1
                    await self._sleep(min(60, 5 * failures))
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
            if await self._show(self.page_label(page), frame):
                failures = 0
                await self._sleep(max(self.settings.page_seconds, frame.seconds))
            else:
                failures += 1
                await self._sleep(min(60, 5 * failures))

    def status(self) -> dict:
        paused = max(0.0, self.paused_until - time.monotonic())
        return {
            "panel": {
                "connected": self.panel.connected,
                "address": self.panel.address or self.panel.found_address,
                "device_type": self.panel.device_type,
                "mtu": self.panel.mtu,
                "last_upload": self.panel.last_upload,
            },
            "showing": self.current,
            "paused_minutes": round(paused / 60, 1),
            "pending_notifications": len(self.notices),
            "last_error": self.last_error,
            "ha": self.ha.status(),
            "ha_values": self.ha.values,
            "ha_errors": self.ha.template_errors,
        }
