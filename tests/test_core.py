import binascii
from datetime import datetime
from io import BytesIO

import pytest
from PIL import Image

from actionled.panel import KIND_GIF, KIND_PNG, frame_bytes
from actionled.render import Renderer, parse_color
from actionled.settings import Settings, normalize_page


def test_png_frame_layout():
    payload = b"\x89PNG" + bytes(100)
    (frame,) = frame_bytes(KIND_PNG, payload)
    assert int.from_bytes(frame[:2], "little") == len(frame)
    assert frame[2:5] == bytes([KIND_PNG, 0, 0])
    assert int.from_bytes(frame[5:9], "little") == len(payload)
    assert frame[9:13] == binascii.crc32(payload).to_bytes(4, "little")
    assert frame[13:15] == b"\x00\x65"
    assert frame[15:] == payload


def test_gif_frame_is_windowed():
    payload = bytes(range(256)) * 100  # 25.6 KB -> 3 windows of 12 KB
    frames = frame_bytes(KIND_GIF, payload)
    assert len(frames) == 3
    assert [f[4] for f in frames] == [0, 2, 2]
    assert all(f[13:15] == b"\x02\x65" for f in frames)
    assert b"".join(f[15:] for f in frames) == payload


def test_short_text_is_a_still_image():
    r = Renderer(Settings())
    frame = r.text("12°C", "ffffff", "soleil")
    assert frame.kind == "png"
    assert Image.open(BytesIO(frame.data)).size == (64, 16)


def test_long_text_scrolls():
    r = Renderer(Settings())
    frame = r.text("Le lave-linge a terminé son cycle", "00ff80", "cloche")
    img = Image.open(BytesIO(frame.data))
    assert frame.kind == "gif" and img.is_animated and img.size == (64, 16)
    assert frame.seconds > 1


def test_clock_and_date():
    r = Renderer(Settings())
    assert r.clock(datetime(2026, 11, 29, 21, 45)).kind == "png"
    assert r.date(datetime(2026, 11, 29)).kind == "png"  # "Dim 29/11" fits


def test_bad_icon_and_color():
    r = Renderer(Settings())
    with pytest.raises(ValueError):
        r.text("x", "ffffff", "licorne")
    with pytest.raises(ValueError):
        parse_color("pas-une-couleur")
    assert parse_color("00ff80") == (0, 255, 128)
    assert parse_color("red") == (255, 0, 0)


def test_settings_roundtrip(tmp_path):
    s = Settings()
    changed = s.update({"page_seconds": "12", "fast_write": "false", "unknown": 1})
    assert changed == ["page_seconds", "fast_write"]
    s.pages.append(normalize_page({"type": "ha", "template": "{{ 1 }}", "name": "test"}))
    path = tmp_path / "settings.json"
    s.save(path)
    again = Settings.load(path)
    assert again.page_seconds == 12.0 and again.fast_write is False
    assert again.pages[-1]["template"] == "{{ 1 }}"


def test_page_validation():
    with pytest.raises(ValueError):
        normalize_page({"type": "text", "text": ""})
    with pytest.raises(ValueError):
        normalize_page({"type": "nope"})
    assert normalize_page({"type": "clock"})["enabled"] is True
