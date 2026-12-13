"""Settings: defaults, persisted as JSON in the data folder, editable from the web page.

Home Assistant's URL and token come only from the environment (the Unraid template):
the web page has no login, so it must not be able to send the token elsewhere.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import asdict, dataclass, field, fields
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .scenes import SCENES, load_people

log = logging.getLogger(__name__)


def data_dir() -> Path:
    env = os.environ.get("ACTIONLED_DATA")
    if env:
        return Path(env)
    if Path("/config").is_dir():
        return Path("/config")
    return Path.home() / ".actionled"


PAGE_TYPES = ("clock", "date", "weather", "text", "ha", "animation")
SURPRISE = "surprise"  # an animation page that plays another film of the season each time
SEASON = "season"  # effect of an alert: the star film of the season, or nothing out of season


def default_pages() -> list[dict]:
    return [
        {"id": "clock", "type": "clock", "enabled": True},
        {"id": "date", "type": "date", "enabled": True},
        {"id": "weather", "type": "weather", "enabled": True},
    ]


@dataclass
class Settings:
    # panel
    panel_address: str = ""  # empty: use the first LED_BLE_* device found
    bridge: str = ""  # ESPHome Bluetooth proxy "host[:port]" (bridge/); empty: this machine's adapter
    width: int = 64
    height: int = 16
    chunk_size: int = 512  # at most what the Bluetooth link accepts (MTU - 3)
    fast_write: bool = True
    # screen: "panel" uses the panel's own command, "software" dims / blanks the frames we send
    brightness: int = 100
    brightness_mode: str = "panel"
    screen_on: bool = True
    power_mode: str = "panel"
    # night mode: day brightness from on_at, night_brightness from dim_at, screen off from off_at
    schedule_enabled: bool = False
    dim_at: str = "sunset"  # "sunset" or "HH:MM"
    night_brightness: int = 25
    off_at: str = "23:00"  # "" = never off
    on_at: str = "07:00"
    new_year_until: str = "00:30"  # on New Year's Eve the screen stays on until then; "" = as every night
    # long text: let the panel scroll it itself (tiny upload) instead of sending a GIF
    native_scroll: bool = True
    native_speed: int = 40  # 80 scrolls too fast to read comfortably
    # carousel
    page_seconds: float = 10.0
    notify_seconds: float = 15.0
    clock_color: str = "e0e0ff"
    date_color: str = "ffb040"
    # weather (Open-Meteo, no key)
    latitude: float = 48.8566
    longitude: float = 2.3522
    # rendering
    font: str = ""  # empty: first bundled/system font that exists
    font_size: int = 11
    clock_font: str = ""
    clock_size: int = 16
    scroll_step: int = 2
    scroll_ms: int = 60
    # Home Assistant (URL and token come from the environment)
    ha_event: str = "actionled_notify"
    # carousel pages, in display order
    pages: list[dict] = field(default_factory=default_pages)

    # ---- persistence -------------------------------------------------------

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        path = path or data_dir() / "settings.json"
        load_people(path.parent)  # first: pages may name a birthday film
        s = cls()
        if path.exists():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                s.update(raw, strict=False)
            except Exception as error:
                log.error("cannot read %s (%s); using defaults", path, error)
        if os.environ.get("PANEL_ADDRESS"):
            s.panel_address = os.environ["PANEL_ADDRESS"].strip()
        if os.environ.get("ACTIONLED_BRIDGE"):
            s.bridge = os.environ["ACTIONLED_BRIDGE"].strip()
        return s

    def save(self, path: Path | None = None) -> None:
        path = path or data_dir() / "settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
        _chown(path)

    # ---- editing -----------------------------------------------------------

    def update(self, values: dict, strict: bool = True) -> list[str]:
        """Apply known keys with type coercion; return the keys that changed.

        strict=False (loading a saved file) skips bad values instead of failing, so one
        stale key from an older version never throws away the pages.
        """
        changed = []
        types = {f.name: f.type for f in fields(self)}
        for key, value in values.items():
            if key not in types:
                continue
            try:
                if key == "pages":
                    value = [normalize_page(p) for p in value]
                else:
                    value = _coerce(key, types[key], value)
                if key in _CHOICES and value not in _CHOICES[key]:
                    raise ValueError(f"{key} must be one of {', '.join(_CHOICES[key])}")
                if key in _TIMES:
                    _check_time(key, value)
            except ValueError as error:
                if strict:
                    raise
                log.warning("settings: %s ignored (%s)", key, error)
                continue
            if getattr(self, key) != value:
                setattr(self, key, value)
                changed.append(key)
        return changed

    def public(self) -> dict:
        data = asdict(self)
        data.pop("pages")
        return data


_CHOICES = {"brightness_mode": ("panel", "software"), "power_mode": ("panel", "software")}
_TIMES = {"dim_at": ("sunset",), "off_at": ("",), "on_at": (), "new_year_until": ("",)}  # key -> extra allowed words
# value: the panel's own effect code, or None for an animation actionLED draws itself.
# (The panel's own snow, code 7, looked poor: "snow" is drawn here instead.)
EFFECTS = {"scroll": 1, "scroll_right": 2, "fixed": 0, "blink": 5, "breathe": 6, "laser": 8,
           "snow": None, "christmas": None}  # and the name of any film (scenes.py)


def parse_hhmm(text: str):
    """'07:30' -> datetime.time, or None if it is not a time."""
    from datetime import time
    try:
        hours, minutes = str(text).strip().split(":")
        return time(int(hours), int(minutes))
    except (ValueError, TypeError):
        return None


def _check_time(key: str, value: str) -> None:
    if value in _TIMES[key] or parse_hhmm(value) is not None:
        return
    words = " or ".join(repr(w) for w in _TIMES[key] if w) or ""
    raise ValueError(f"{key} must be HH:MM{' or ' + words if words else ''}")


def _coerce(key: str, type_name, value):
    t = str(type_name)
    if value is None or value == "":
        if "None" in t:
            return None
        if t == "str":
            return ""
        raise ValueError(f"{key} needs a value")
    try:
        if t.startswith("bool"):
            return value if isinstance(value, bool) else str(value).lower() in ("1", "true", "on", "yes")
        if t.startswith("int"):
            return int(value)
        if t.startswith("float"):
            return float(value)
        return str(value).strip()
    except (TypeError, ValueError):
        raise ValueError(f"invalid value for {key}: {value!r}")


def normalize_page(page: dict) -> dict:
    kind = page.get("type")
    if kind not in PAGE_TYPES:
        raise ValueError(f"unknown page type {kind!r}")
    out = {
        "id": str(page.get("id") or uuid.uuid4().hex[:8]),
        "type": kind,
        "enabled": bool(page.get("enabled", True)),
    }
    if kind in ("text", "ha"):
        out["name"] = str(page.get("name") or "").strip()
        out["color"] = str(page.get("color") or "ffffff")
        out["icon"] = page.get("icon") or None
        out["effect"] = page.get("effect") or "scroll"
        if out["effect"] not in EFFECTS and out["effect"] not in SCENES:
            raise ValueError(f"effect must be one of {', '.join((*EFFECTS, *SCENES))}")
    if kind == "animation":
        out["name"] = str(page.get("name") or "").strip()
        out["scene"] = page.get("scene") or SURPRISE
        if out["scene"] != SURPRISE and out["scene"] not in SCENES:
            raise ValueError(f"scene must be {SURPRISE} or one of {', '.join(SCENES)}")
        try:
            out["seconds"] = max(3.0, min(600.0, float(page.get("seconds") or 10)))
        except (TypeError, ValueError):
            raise ValueError(f"invalid value for seconds: {page.get('seconds')!r}") from None
        try:
            # minutes between two films; 0: in every round of the carousel
            out["every"] = max(0.0, min(1440.0, float(page.get("every", 10))))
        except (TypeError, ValueError):
            raise ValueError(f"invalid value for every: {page.get('every')!r}") from None
    if kind == "text":
        out["text"] = str(page.get("text") or "").strip()
        if not out["text"]:
            raise ValueError("a text page needs some text")
    if kind == "ha":
        out["template"] = str(page.get("template") or "").strip()
        if not out["template"]:
            raise ValueError("a Home Assistant page needs a template")
    return out


def _chown(path: Path) -> None:
    uid, gid = os.environ.get("PUID"), os.environ.get("PGID")
    if uid and gid and hasattr(os, "chown"):
        try:
            os.chown(path, int(uid), int(gid))
        except OSError:
            pass


def setup_logging(verbose: bool = False) -> None:
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)
    try:
        d = data_dir()
        d.mkdir(parents=True, exist_ok=True)
        fh = RotatingFileHandler(d / "actionled.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)
    except OSError as error:
        log.warning("no log file: %s", error)
    logging.getLogger("bleak").setLevel(logging.WARNING)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)
