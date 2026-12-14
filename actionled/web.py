"""HTTP API and web page; wires the panel, the carousel and Home Assistant together."""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import date
from pathlib import Path

import aiohttp
from aiohttp import web

from . import __version__
from .display import Display
from .ha import HomeAssistant
from .icons import ICONS
from .panel import Panel, PanelError
from .render import Renderer
from .scenes import SCENES, listed_on, programme
from .settings import Settings, normalize_page, setup_logging

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"

# Settings the web page may change. HA's URL and token are deliberately absent.
EDITABLE = {
    "panel_address", "bridge", "chunk_size", "fast_write", "brightness_mode", "power_mode",
    "native_scroll", "native_speed",
    "schedule_enabled", "dim_at", "night_brightness", "off_at", "on_at", "new_year_until",
    "page_seconds", "notify_seconds", "clock_color", "date_color",
    "latitude", "longitude", "font_size", "clock_size", "scroll_step", "scroll_ms",
    "ha_event",
}


def _error(message: str, status: int = 400) -> web.Response:
    return web.json_response({"error": message}, status=status)


async def _json(request: web.Request) -> dict:
    # Requiring application/json makes browsers send a CORS preflight, which this
    # server never answers: other web sites cannot post to the panel.
    if request.content_type != "application/json":
        raise web.HTTPUnsupportedMediaType(text='{"error": "send JSON"}', content_type="application/json")
    try:
        data = await request.json()
    except Exception:
        raise web.HTTPBadRequest(text='{"error": "invalid JSON"}', content_type="application/json")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text='{"error": "expected a JSON object"}', content_type="application/json")
    return data


async def _revalidate(_request: web.Request, response: web.StreamResponse) -> None:
    # Without this header a browser guesses how long to keep the page and its script, each
    # on its own: after an update, an old page running the new script shows but does nothing.
    response.headers.setdefault("Cache-Control", "no-cache")


def make_app(settings: Settings, display: Display) -> web.Application:
    routes = web.RouteTableDef()

    def save_pages() -> None:
        settings.save()
        display.sync_ha_templates()

    def find_page(page_id: str) -> int:
        for i, page in enumerate(settings.pages):
            if page["id"] == page_id:
                return i
        raise web.HTTPNotFound(text='{"error": "no such page"}', content_type="application/json")

    @routes.get("/")
    async def index(_request):
        return web.FileResponse(STATIC / "index.html")

    @routes.get("/api/status")
    async def status(_request):
        data = display.status()
        data["version"] = __version__
        return web.json_response(data)

    @routes.get("/api/preview")
    async def preview(_request):
        frame = display.current_frame
        if frame is None:
            return web.Response(status=204)
        return web.Response(body=frame.image, content_type=frame.mime, headers={"Cache-Control": "no-store"})

    @routes.get("/api/render")
    async def render(request):
        q = request.query
        try:
            frame = display.renderer.text(q.get("text", ""), q.get("color") or "ffffff", q.get("icon") or None,
                                          effect=q.get("effect") or None)
        except ValueError as error:
            return _error(str(error))
        return web.Response(body=frame.image, content_type=frame.mime,
                            headers={"Cache-Control": "no-store", "X-Frame-Kind": frame.kind})

    @routes.get("/api/icons")
    async def icons(_request):
        return web.json_response(sorted(ICONS))

    @routes.get("/api/scenes")
    async def scenes(_request):
        today = date.today()
        playing = set(programme(today))
        return web.json_response([{"name": name, "theme": SCENES[name].theme, "in_season": name in playing,
                                   "seconds": round(SCENES[name].seconds, 1)} for name in listed_on(today)])

    @routes.post("/api/notify")
    async def notify(request):
        try:
            frame = display.notify_text(await _json(request))
        except (ValueError, TypeError) as error:
            return _error(str(error))
        return web.json_response({"ok": True, "kind": frame.kind, "bytes": len(frame.data)})

    @routes.post("/api/image")
    async def image(request):
        if not request.content_type.startswith("image/"):
            return _error("send the image with an image/* content type", 415)
        try:
            frame = display.renderer.image(await request.read())
        except Exception as error:
            return _error(f"unreadable image: {error}")
        seconds = request.query.get("seconds")
        display.notify(frame, "image", float(seconds) if seconds else 30.0)
        return web.json_response({"ok": True, "kind": frame.kind, "bytes": len(frame.data)})

    @routes.get("/api/settings")
    async def get_settings(_request):
        data = settings.public()
        data["ha_url"] = display.ha.url or None
        data["ha_token_set"] = bool(display.ha.token)
        return web.json_response(data)

    @routes.put("/api/settings")
    async def put_settings(request):
        values = {k: v for k, v in (await _json(request)).items() if k in EDITABLE}
        try:
            changed = settings.update(values)
        except ValueError as error:
            return _error(str(error))
        if changed:
            settings.save()
            display.settings_changed(changed)
        return web.json_response({"ok": True, "changed": changed})

    @routes.get("/api/pages")
    async def pages(_request):
        return web.json_response(settings.pages)

    @routes.post("/api/pages")
    async def add_page(request):
        data = await _json(request)
        data.pop("id", None)
        try:
            page = normalize_page(data)
            if page["type"] == "text":
                display.renderer.text(page["text"], page["color"], page["icon"])  # validate
        except ValueError as error:
            return _error(str(error))
        settings.pages.append(page)
        save_pages()
        return web.json_response(page)

    @routes.put("/api/pages/{id}")
    async def edit_page(request):
        i = find_page(request.match_info["id"])
        data = {**settings.pages[i], **(await _json(request)), "id": settings.pages[i]["id"]}
        try:
            page = normalize_page(data)
            if page["type"] == "text":
                display.renderer.text(page["text"], page["color"], page["icon"])
        except ValueError as error:
            return _error(str(error))
        settings.pages[i] = page
        save_pages()
        return web.json_response(page)

    @routes.delete("/api/pages/{id}")
    async def delete_page(request):
        i = find_page(request.match_info["id"])
        settings.pages.pop(i)
        save_pages()
        return web.json_response({"ok": True})

    @routes.post("/api/pages/order")
    async def order(request):
        ids = (await _json(request)).get("ids") or []
        by_id = {p["id"]: p for p in settings.pages}
        if sorted(ids) != sorted(by_id):
            return _error("ids must list every page exactly once")
        settings.pages[:] = [by_id[i] for i in ids]
        save_pages()
        return web.json_response({"ok": True})

    @routes.post("/api/pause")
    async def pause(request):
        minutes = float((await _json(request)).get("minutes") or 10)
        display.pause(max(1.0, minutes))
        return web.json_response({"ok": True})

    @routes.post("/api/resume")
    async def resume(_request):
        display.resume()
        return web.json_response({"ok": True})

    @routes.post("/api/brightness")
    async def brightness(request):
        try:
            level = int((await _json(request))["level"])
            await display.set_brightness(level)
        except (KeyError, ValueError, TypeError):
            return _error("'level' (0-100) is required")
        except PanelError as error:
            return _error(str(error), 503)
        return web.json_response({"ok": True})

    @routes.post("/api/power")
    async def power(request):
        try:
            await display.set_screen(bool((await _json(request)).get("on", True)))
        except PanelError as error:
            return _error(str(error), 503)
        return web.json_response({"ok": True})

    app = web.Application(client_max_size=8 * 1024 * 1024)
    app.add_routes(routes)
    app.router.add_static("/static", STATIC)
    app.on_response_prepare.append(_revalidate)
    return app


async def serve() -> None:
    settings = Settings.load()
    host = os.environ.get("ACTIONLED_HOST", "0.0.0.0")
    port = int(os.environ.get("ACTIONLED_PORT", "8770"))
    panel = Panel(settings.panel_address, settings.chunk_size, settings.fast_write, bridge=settings.bridge)
    renderer = Renderer(settings)
    async with aiohttp.ClientSession() as http:
        holder: dict[str, Display] = {}
        ha = HomeAssistant(os.environ.get("HA_URL", ""), os.environ.get("HA_TOKEN", ""), settings.ha_event,
                           on_notify=lambda data: holder["display"].on_ha_notify(data))
        display = Display(settings, panel, renderer, ha, http)
        holder["display"] = display
        runner = web.AppRunner(make_app(settings, display), access_log=None)
        await runner.setup()
        try:
            await web.TCPSite(runner, host, port).start()
        except OSError as error:
            await runner.cleanup()
            raise SystemExit(f"Port {port} unavailable ({error}). Is actionLED already running?")
        log.info("actionLED %s listening on http://%s:%d", __version__, host, port)
        tasks = [asyncio.create_task(display.run(), name="display"),
                 asyncio.create_task(ha.run(http), name="home-assistant")]
        tasks[1].add_done_callback(
            lambda t: t.cancelled() or t.exception() is None
            or log.error("Home Assistant link crashed: %r", t.exception()))
        try:
            await tasks[0]  # the carousel runs forever; HA may stop on a refused token
        finally:
            for task in tasks:
                task.cancel()
            await runner.cleanup()
            await panel.close()


def main(verbose: bool = False) -> None:
    setup_logging(verbose)
    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        pass
