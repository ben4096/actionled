"""Home Assistant link over the WebSocket API.

- Alerts: any HA automation or script fires the event `actionled_notify`
  (name configurable) with data {text, color, icon, seconds}; it is shown at once.
- Sensor pages: each "ha" page holds a Jinja template that HA renders and keeps
  up to date through a `render_template` subscription.

URL and token come from the environment (HA_URL, HA_TOKEN). Repeated failed logins get
the client's IP banned by HA. After a refused token the link stays off until the
container restarts (the token can only change then anyway).
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable

import aiohttp

log = logging.getLogger(__name__)


class HomeAssistant:
    def __init__(self, url: str, token: str, event_type: str, on_notify: Callable[[dict], None]) -> None:
        self.url = url.rstrip("/")
        self.token = token
        self.event_type = event_type
        self.on_notify = on_notify
        self.state = "not configured" if not (url and token) else "connecting"
        self.error: str | None = None
        self.version: str | None = None
        self.values: dict[str, str] = {}
        self.template_errors: dict[str, str] = {}
        self._templates: dict[str, str] = {}
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._changed = asyncio.Event()
        self._auth_refused = False

    @property
    def configured(self) -> bool:
        return bool(self.url and self.token)

    def set_templates(self, templates: dict[str, str]) -> None:
        if templates == self._templates:
            return
        self._templates = dict(templates)
        for key in list(self.values):
            if key not in templates:
                self.values.pop(key, None)
        self._restart()

    def set_event_type(self, event_type: str) -> None:
        if event_type != self.event_type:
            self.event_type = event_type
            self._restart()

    def _restart(self) -> None:
        self._changed.set()
        if self._ws is not None and not self._ws.closed:
            asyncio.get_running_loop().create_task(self._ws.close())

    def _ws_url(self) -> str:
        base = self.url.replace("https://", "wss://", 1).replace("http://", "ws://", 1)
        return base + "/api/websocket"

    async def run(self, http: aiohttp.ClientSession) -> None:
        if not self.configured:
            log.info("Home Assistant: HA_URL/HA_TOKEN not set, link disabled")
            return
        delay = 5
        while True:
            self._changed.clear()
            if self._auth_refused:
                return  # the token only changes with a container restart: never retry a refused login
            try:
                await self._session(http)
                delay = 5
            except (aiohttp.ClientError, OSError, TimeoutError, ValueError) as error:
                self.state = "disconnected"
                self.error = str(error) or error.__class__.__name__
                log.warning("Home Assistant link lost: %s (retry in %ds)", self.error, delay)
                try:
                    await asyncio.wait_for(self._changed.wait(), delay)
                except TimeoutError:
                    pass
                delay = min(120, delay * 2)

    async def _session(self, http: aiohttp.ClientSession) -> None:
        self.state = "connecting"
        async with http.ws_connect(self._ws_url(), heartbeat=30, timeout=aiohttp.ClientWSTimeout(ws_close=10)) as ws:
            self._ws = ws
            hello = await ws.receive_json(timeout=10)
            if hello.get("type") != "auth_required":
                raise ValueError(f"unexpected greeting {hello.get('type')}")
            await ws.send_json({"type": "auth", "access_token": self.token})
            reply = await ws.receive_json(timeout=10)
            if reply.get("type") != "auth_ok":
                self._auth_refused = True
                self.state = "token refused"
                self.error = "Home Assistant refused the token (HA_TOKEN). Fix it in the container settings."
                log.error(self.error)
                return
            self.version = reply.get("ha_version")
            self.state = "connected"
            self.error = None
            log.info("Home Assistant %s connected", self.version)

            next_id = 1
            event_sub = next_id
            await ws.send_json({"id": event_sub, "type": "subscribe_events", "event_type": self.event_type})
            pages: dict[int, str] = {}
            for page_id, template in self._templates.items():
                next_id += 1
                pages[next_id] = page_id
                await ws.send_json({"id": next_id, "type": "render_template", "template": template,
                                    "report_errors": True})

            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    break
                data = json.loads(msg.data)
                for item in data if isinstance(data, list) else [data]:
                    self._handle(item, event_sub, pages)
            if not self._changed.is_set():
                raise ConnectionError("Home Assistant closed the connection")
        self._ws = None

    def _handle(self, item: dict, event_sub: int, pages: dict[int, str]) -> None:
        msg_id, kind = item.get("id"), item.get("type")
        if kind == "result" and not item.get("success", True):
            target = "event subscription" if msg_id == event_sub else f"page {pages.get(msg_id)}"
            message = (item.get("error") or {}).get("message", "error")
            log.warning("Home Assistant rejected the %s: %s", target, message)
            if msg_id in pages:
                self.template_errors[pages[msg_id]] = message
            return
        if kind != "event":
            return
        event = item.get("event") or {}
        if msg_id == event_sub:
            payload = event.get("data") or {}
            log.info("HA notification: %s", str(payload.get("text", ""))[:60])
            self.on_notify(payload)
        elif msg_id in pages:
            page_id = pages[msg_id]
            if "result" in event:
                self.values[page_id] = str(event["result"]).strip()
                self.template_errors.pop(page_id, None)
            elif "error" in event:
                self.template_errors[page_id] = str(event["error"])

    def status(self) -> dict:
        return {
            "configured": self.configured,
            "url": self.url or None,
            "state": self.state,
            "error": self.error,
            "version": self.version,
            "event": self.event_type,
        }
