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
    frame = r.text("12°C", "ffffff", "sun")
    assert frame.kind == "png"
    assert Image.open(BytesIO(frame.data)).size == (64, 16)


def test_long_text_scrolls():
    r = Renderer(Settings())  # native scroll by default: tiny upload, GIF preview for the web page
    frame = r.text("The washing machine has finished", "00ff80", "bell")
    img = Image.open(BytesIO(frame.image))
    assert frame.kind == "text" and img.is_animated and img.size == (64, 16)
    assert frame.seconds > 1 and len(frame.data) < 1000


def test_clock_and_date():
    r = Renderer(Settings())
    assert r.clock(datetime(2026, 11, 29, 21, 45)).kind == "png"
    assert r.date(datetime(2026, 11, 29)).kind == "png"  # "Sun 29/11" fits


def test_bad_icon_and_color():
    r = Renderer(Settings())
    with pytest.raises(ValueError):
        r.text("x", "ffffff", "unicorn")
    with pytest.raises(ValueError):
        parse_color("not-a-colour")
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


def test_native_text_record_layout():
    from actionled.render import encode_text_record
    tiles = [((0, 255, 128), bytes(range(16))) for _ in range(5)]
    record = encode_text_record(tiles, effect=1, speed=80)
    assert len(record) == 20 * 5 + 14  # same size rule as the reference sender
    assert record[:7] == bytes([5, 0, 1, 1, 1, 80, 0])
    assert record[7:10] == b"\x00\xff\x80" and record[10:14] == b"\x00" * 4
    assert record[14] == 0 and record[15:18] == b"\x00\xff\x80" and record[18:34] == bytes(range(16))


def test_reference_sender_bytes_are_padded_16_row_glyphs():
    """Bk-Light-AppBypass's 8x10 layout == our 8x16 layout with 3 empty rows above and below."""
    from actionled.render import encode_text_record
    fg, g10 = (255, 255, 255), bytes(range(1, 11))
    ref = bytearray([2, 0, 1, 1, 1, 80, 0]) + bytes(fg) + bytes(3) + b"\x00\x00" + bytes(fg) + bytes(3)
    ref += g10 + b"\x00" * 4 + bytes(fg) + bytes(3) + g10 + b"\x00" * 3
    ours = encode_text_record([(fg, bytes(3) + g10 + bytes(3))] * 2)
    assert ours == bytes(ref)


def test_native_text_frame_and_bits():
    from actionled.panel import text_frame
    from actionled.render import _tile_bytes
    img = Image.new("1", (8, 16), 0)
    img.putpixel((0, 0), 1)  # leftmost pixel -> bit 0
    img.putpixel((7, 1), 1)  # rightmost pixel -> bit 7
    assert _tile_bytes(img, 0)[:2] == bytes([0x01, 0x80])
    r = Renderer(Settings())
    frame = r.text("A long message that the panel scrolls by itself", "00ff80", "bell")
    assert frame.kind == "text" and frame.preview[:3] == b"GIF"
    packet = text_frame(frame.data)
    assert packet[2:5] == b"\x00\x01\x00" and packet[13:15] == b"\x00\x65"
    assert int.from_bytes(packet[:2], "little") == len(packet)


def test_gif_when_native_scroll_is_off():
    s = Settings()
    s.native_scroll = False
    assert Renderer(s).text("A long message that has to scroll", "ffffff").kind == "gif"


def test_old_settings_file_with_null_brightness(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"brightness": null, "page_seconds": 7, "pages": [{"type": "clock"}]}', encoding="utf-8")
    s = Settings.load(path)
    assert s.brightness == 100 and s.page_seconds == 7 and s.pages[0]["type"] == "clock"


def test_software_dimming():
    s = Settings()
    s.brightness, s.brightness_mode = 50, "software"
    frame = Renderer(s).text("ok", "ffffff")
    img = Image.open(BytesIO(frame.data)).convert("RGB")
    assert max(hi for _, hi in img.getextrema()) <= 128


def test_page_validation():
    with pytest.raises(ValueError):
        normalize_page({"type": "text", "text": ""})
    with pytest.raises(ValueError):
        normalize_page({"type": "nope"})
    assert normalize_page({"type": "clock"})["enabled"] is True


def test_night_mode_phases():
    from actionled.schedule import phase_at
    s = Settings()
    sunset = datetime(2026, 11, 29, 16, 56)
    assert phase_at(datetime(2026, 11, 29, 12, 0), s, sunset) is None  # schedule off
    s.schedule_enabled = True
    at = lambda h, m=0: phase_at(datetime(2026, 11, 29, h, m), s, sunset)
    assert at(12) == "day" and at(16, 50) == "day"
    assert at(17) == "evening" and at(22, 59) == "evening"
    assert at(23) == "night" and at(2) == "night" and at(6, 59) == "night"
    assert at(7) == "day"
    s.off_at = ""  # never off: dimmed until morning
    assert at(2) == "evening" and at(7) == "day"
    s.dim_at, s.off_at = "20:30", "00:30"  # off after midnight
    assert at(21) == "evening" and at(0, 15) == "evening" and at(0, 45) == "night"


def test_time_settings_are_checked():
    s = Settings()
    s.update({"dim_at": "sunset", "off_at": "", "on_at": "6:45"})
    with pytest.raises(ValueError):
        s.update({"on_at": "morning"})
    with pytest.raises(ValueError):
        normalize_page({"type": "text", "text": "x", "effect": "fireworks"})


def test_panel_effects():
    r = Renderer(Settings())
    frame = r.text("Hi", "ff0000", "tree", effect="blink")
    assert frame.kind == "text" and frame.data[4] == 5  # short text still goes native for the effect
    cut = r.text("Dishwasher done!", "00ff80", "dishwasher", effect="blink")
    assert cut.kind == "text" and cut.data[4] == 1 and cut.seconds > 0  # too long to blink: it scrolls
    snow = r.text("Ho ho ho!", "ff0000", effect="christmas")  # drawn here: a looping GIF
    img = Image.open(BytesIO(snow.data))
    assert snow.kind == "gif" and img.is_animated and img.n_frames == 40
    long_snow = r.text("Merry Christmas and a happy new year", "ff0000", "tree", effect="snow")
    assert long_snow.kind == "gif" and long_snow.seconds > 3
    assert r.text("Hi", "ff0000").kind == "png"  # no effect: a plain still frame


def test_kept_notifications_wait_for_the_screen(tmp_path, monkeypatch):
    import asyncio

    from actionled.display import Display

    monkeypatch.setenv("ACTIONLED_DATA", str(tmp_path))

    class FakeHA:
        def set_templates(self, templates):
            pass

    class FakePanel:
        after_connect: list = []

        async def set_power(self, on):
            pass

    s = Settings()
    s.screen_on = False
    d = Display(s, FakePanel(), Renderer(s), FakeHA(), None)
    d.notify_text({"text": "Louis will be home soon."})  # stale by morning: dropped
    d.notify_text({"text": "Louis - nouvelle note", "keep": True})
    assert not d.notices and len(d.held) == 1
    asyncio.run(d.set_screen(True))
    assert [n.label for n in d.notices] == ["message: Louis - nouvelle note"] and not d.held


def test_icons_are_12x12_in_the_palette():
    from actionled.icons import ICONS, PALETTE

    for name, rows in ICONS.items():
        assert len(rows) == 12 and all(len(row) == 12 for row in rows), name
        assert set("".join(rows)) <= set(PALETTE) | {"."}, name


def test_emoji_the_font_lacks_are_dropped():
    r = Renderer(Settings())
    assert r.drawable("📊 Louis — nouvelle note\nMathématiques : 15/20") == "Louis — nouvelle note Mathématiques : 15/20"
    assert r.text("📊 Hi", "ffffff").data == r.text("Hi", "ffffff").data
    with pytest.raises(ValueError):
        r.text("Hi", effect="sparkles")


def test_bridge_link_helpers():
    from actionled.links import BridgeLink, LocalLink, int_to_mac, local_name, mac_to_int, make_link

    assert int_to_mac(mac_to_int("07:c0:1c:03:99:2e")) == "07:C0:1C:03:99:2E"
    adv = bytes([2, 0x01, 0x06]) + bytes([17, 0x09]) + b"LED_BLE_1C03992E" + bytes([3, 0xFF, 0x54, 0x52])
    assert local_name(adv) == "LED_BLE_1C03992E"
    assert local_name(bytes([3, 0xFF, 0x54, 0x52])) == ""
    link = make_link("192.168.1.213", "")
    assert isinstance(link, BridgeLink) and (link.host, link.port) == ("192.168.1.213", 6053)
    assert make_link("bridge.lan:7000", "").port == 7000
    assert isinstance(make_link("  ", ""), LocalLink)
