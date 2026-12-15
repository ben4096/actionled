import asyncio
import binascii
import time
from collections import deque
from datetime import date, datetime, timedelta
from io import BytesIO

import pytest
from PIL import Image, ImageSequence

from actionled.almanac import season_start, season_starting
from actionled.display import Display, Notice
from actionled.panel import KIND_GIF, KIND_PNG, LATENCY, Panel, frame_bytes
from actionled.render import Renderer, parse_color
from actionled.scenes import PEOPLE, SCENES, countdown_on, listed_on, load_people, programme, scenes_on, star_on, stars_on, theme_on
from actionled.schedule import EVENING, NIGHT, phase_at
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
        normalize_page({"type": "text", "text": "x", "effect": "nope"})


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
    d.notify_text({"text": "Dinner is ready!"})  # stale by morning: dropped
    d.notify_text({"text": "Alex - good news", "keep": True})
    assert not d.notices and len(d.held) == 1
    asyncio.run(d.set_screen(True))
    assert [n.label for n in d.notices] == ["message: Alex - good news"] and not d.held


def test_icons_are_12x12_in_the_palette():
    from actionled.icons import ICONS, PALETTE

    for name, rows in ICONS.items():
        assert len(rows) == 12 and all(len(row) == 12 for row in rows), name
        assert set("".join(rows)) <= set(PALETTE) | {"."}, name


def test_emoji_the_font_lacks_are_dropped():
    r = Renderer(Settings())
    assert r.drawable("📊 Zoé — déjà là\nÀ bientôt : 15/20") == "Zoé — déjà là À bientôt : 15/20"
    assert r.text("📊 Hi", "ffffff").data == r.text("Hi", "ffffff").data
    with pytest.raises(ValueError):
        r.text("Hi", effect="sparkles")


def test_bridge_link_helpers():
    from actionled.links import BridgeLink, LocalLink, int_to_mac, local_name, mac_to_int, make_link

    assert int_to_mac(mac_to_int("07:c0:1c:aa:bb:cc")) == "07:C0:1C:AA:BB:CC"
    adv = bytes([2, 0x01, 0x06]) + bytes([17, 0x09]) + b"LED_BLE_1C03992E" + bytes([3, 0xFF, 0x54, 0x52])
    assert local_name(adv) == "LED_BLE_1C03992E"
    assert local_name(bytes([3, 0xFF, 0x54, 0x52])) == ""
    link = make_link("192.0.2.10", "")
    assert isinstance(link, BridgeLink) and (link.host, link.port) == ("192.0.2.10", 6053)
    assert make_link("bridge.lan:7000", "").port == 7000
    assert isinstance(make_link("  ", ""), LocalLink)


@pytest.mark.parametrize("name", SCENES)
def test_films_are_sent_as_they_are(name):
    film = SCENES[name]
    frame = Renderer(Settings()).text("", effect=name)
    img = Image.open(BytesIO(frame.data))
    assert frame.kind == "gif" and frame.data == film.data and frame.preview == film.screen
    assert img.size == (64, 16) and img.info["loop"] == 0
    shown = sum(f.info["duration"] for f in ImageSequence.Iterator(img)) / 1000
    assert film.ms == 50 and frame.seconds == pytest.approx(shown) and len(film.pictures()) == film.frames
    assert 8 < frame.seconds < 32 and len(frame.data) < 356_000  # 356 KB is the most the panel was seen to take


def test_films_fit_other_panels_and_software_brightness():
    name = next(iter(SCENES))
    other = Renderer(Settings(width=32, height=32)).text("", effect=name)
    assert Image.open(BytesIO(other.data)).size == (32, 32)
    dim = Renderer(Settings(brightness_mode="software", brightness=20)).text("", effect=name)
    brightest = max(v for _, hi in Image.open(BytesIO(dim.data)).convert("RGB").getextrema() for v in [hi])
    assert brightest <= 52


def test_text_over_a_film():
    r = Renderer(Settings())
    short = r.text("Hi", "ffffff", "bell", effect="lights")
    assert short.kind == "gif" and 3 < short.seconds < 5 and len(short.data) < 60_000
    first = Image.open(BytesIO(short.data)).convert("RGB")
    assert (255, 255, 255) in [color for _, color in first.getcolors(1024)]
    words = r._cards("Dinner is ready, come downstairs", 60)
    assert len(words) >= 3 and all(r._width(w) <= 60 for w in words)
    assert r.text("Dinner is ready, come now", "ffffff", effect="lights").seconds > short.seconds
    assert r.text("word " * 40, "ffffff", effect="lights").kind == "text"  # too long: plain scrolling


def test_seasons():
    assert theme_on(date(2026, 12, 1)) == theme_on(date(2026, 12, 30)) == "christmas"
    assert theme_on(date(2026, 12, 31)) == theme_on(date(2027, 1, 1)) == "newyear"
    assert theme_on(date(2027, 1, 2)) is None and scenes_on(date(2027, 7, 14)) == []
    assert len(scenes_on(date(2026, 12, 25))) >= 9


def test_animation_pages():
    page = normalize_page({"type": "animation"})
    assert page["scene"] == "surprise" and page["seconds"] == 10 and page["every"] == 10
    assert normalize_page({"type": "animation", "every": 0})["every"] == 0
    assert normalize_page({"type": "animation", "scene": "santa", "seconds": 1})["seconds"] == 3
    with pytest.raises(ValueError):
        normalize_page({"type": "animation", "scene": "nope"})


class FlakyLink:
    """A panel link that loses the upload when too many writes go unconfirmed in a row."""

    connected, via, mtu, address = True, "test", 517, "AA"

    def __init__(self, panel):
        self.panel, self.run, self.lost, self.got = panel, 0, False, b""

    async def write(self, data, response):
        self.got += data
        self.run = 0 if response else self.run + 1
        self.lost = self.lost or self.run > 8
        if len(self.got) == int.from_bytes(self.got[:2], "little"):  # the whole window is in
            if not self.lost:
                self.panel._on_notify(bytes([5, 0, 3, 0, 3]))
            self.got, self.lost, self.run = b"", False, 0

    async def close(self):
        pass


def test_long_uploads_are_paced():
    async def go():
        panel = Panel(ack_timeout=0.05)
        connections = 0

        async def connect():
            nonlocal connections
            connections += 1
            panel._link = FlakyLink(panel)

        panel._connect = connect
        await panel.send_gif(bytes(12000))
        assert connections == 1 and panel.last_upload["bytes"] == 12000  # at the first try

    asyncio.run(go())


def test_text_width_is_the_drawn_width():
    r = Renderer(Settings())
    for text in ("New Year!", "Clean!", "Merry Christmas!"):
        ink = r._text_strip(text, width=200, x=0).getbbox()[2]
        assert ink <= r._width(text)


class SlowPanelLink(FlakyLink):
    """Takes a little time for each write and answers each window; keeps what was sent."""

    def __init__(self, panel):
        super().__init__(panel)
        self.files = []

    async def write(self, data, response):
        await asyncio.sleep(0.0005)
        self.got += data
        if len(self.got) == int.from_bytes(self.got[:2], "little"):
            kind, first = self.got[2], self.got[4] == 0
            if first:
                self.files.append([kind, int.from_bytes(self.got[5:9], "little"), 0])
            self.files[-1][2] += len(self.got) - 15
            done = self.files[-1][2] == self.files[-1][1]
            self.panel._on_notify(bytes([5, 0, kind, 0, 3 if done else 1]))
            self.got = b""


def test_a_message_goes_before_a_film_on_its_way():
    class NoHA:
        values: dict = {}

        def set_templates(self, _templates):
            pass

    async def go():
        settings = Settings()
        settings.save = lambda *_a: None
        settings.pages = [normalize_page({"type": "animation", "scene": "surprise"})]
        panel = Panel(ack_timeout=1)
        panel._link = link = SlowPanelLink(panel)
        display = Display(settings, panel, Renderer(settings), NoHA(), None)
        display._next_surprise = lambda real=display._next_surprise: real() or "santa"  # whatever today's date
        task = asyncio.create_task(display.run())
        while not link.files or link.files[0][2] < 30_000:
            await asyncio.sleep(0.001)
        display.notify_text({"text": "Home!", "seconds": 0.05})
        while len(link.files) < 3 or link.files[2][2] < link.files[2][1]:
            await asyncio.sleep(0.005)
        task.cancel()
        film, message, again = link.files[:3]
        assert film[0] == KIND_GIF and film[2] < film[1] and film[2] < 80_000  # given up on the way
        assert message[0] == KIND_PNG and message[1] == message[2]  # the message, whole
        assert again[:2] == film[:2] and again[2] == again[1]  # then the same film from its start

    asyncio.run(asyncio.wait_for(go(), 20))


def test_messages_are_queued_before_films():
    display = Display.__new__(Display)
    display.notices, display._wake, display.panel = deque(), asyncio.Event(), Panel()
    for label, film in (("film 1", True), ("a", False), ("film 2", True), ("b", False)):
        display._queue(Notice(label, None, 1, film=film))
    assert [n.label for n in display.notices] == ["a", "b", "film 1", "film 2"]


def test_programme_of_a_day():
    plain = programme(date(2026, 12, 13))
    assert sorted(plain) == sorted(scenes_on(date(2026, 12, 13)))  # every film once
    feast = programme(date(2026, 12, 25))
    assert feast[0::2][:3] == ["present", "magic", "santa"] and set(feast) == set(plain)
    assert programme(date(2026, 12, 24))[0] == "santa"
    assert programme(date(2026, 12, 31)) == ["paris", "champagne", "sparkler"]  # 2027 is for the next day
    assert programme(date(2027, 1, 1)) == ["jackpot-2027", "sparkler", "paris", "champagne"]
    assert programme(date(2027, 1, 2)) == [] and star_on(date(2027, 1, 2)) is None


def test_first_day_of_each_season():
    assert abs(season_start(2026, 3).replace(tzinfo=None) - datetime(2026, 12, 21, 20, 50)) < timedelta(minutes=3)
    assert abs(season_start(2027, 0).replace(tzinfo=None) - datetime(2027, 3, 20, 20, 25)) < timedelta(minutes=3)
    assert season_starting(date(2027, 6, 21)) == "summer" and season_starting(date(2027, 6, 22)) is None
    assert programme(date(2027, 3, 20)) == ["spring"] and stars_on(date(2027, 3, 20)) == (["spring"], False)
    solstice = programme(date(2026, 12, 21))
    assert solstice[0::2] == ["winter"] * 9 and sorted(solstice[1::2]) == sorted(scenes_on(date(2026, 12, 21)))
    assert star_on(date(2026, 12, 21)) == "winter"


def test_birthdays_come_from_the_data_folder(tmp_path):
    folder = tmp_path / "films" / "birthday"
    folder.mkdir(parents=True)
    for name in ("zoe-party", "zoe-cake-7", "zoe-balloons-7", "zoe-cake-8"):
        for suffix in (".gif", ".screen.gif"):
            (folder / (name + suffix)).write_bytes(SCENES["santa"].data)
    (tmp_path / "birthdays.json").write_text('[{"name": "Zoé", "date": "2020-02-29"}]', encoding="utf-8")
    try:
        load_people(tmp_path)
        assert programme(date(2027, 2, 28)) == ["zoe-party", "zoe-cake-7", "zoe-balloons-7"]  # no 29 February
        assert stars_on(date(2027, 2, 28))[1] and star_on(date(2027, 2, 28)) == "zoe-party"
        assert programme(date(2028, 2, 28)) == [] and programme(date(2028, 2, 29)) == ["zoe-party", "zoe-cake-8"]
        assert "zoe-cake-7" in listed_on(date(2026, 12, 13)) and "zoe-cake-8" not in listed_on(date(2026, 12, 13))
        assert normalize_page({"type": "animation", "scene": "zoe-party"})["scene"] == "zoe-party"
        (tmp_path / "birthdays.json").write_text("{broken", encoding="utf-8")
        load_people(tmp_path)
        assert not PEOPLE and "zoe-party" not in SCENES
    finally:
        load_people(tmp_path / "nothing")


def test_family_days(tmp_path):
    for theme, names in (("birthday", ("zoe-party", "zoe-cake-7")), ("family", ("rings", "waltz", "santa", "years-9", "years-10"))):
        folder = tmp_path / "films" / theme
        folder.mkdir(parents=True)
        for name in names:
            for suffix in (".gif", ".screen.gif"):
                (folder / (name + suffix)).write_bytes(SCENES["magic"].data)
    (tmp_path / "birthdays.json").write_text('[{"name": "Zoé", "date": "2020-08-14"}]', encoding="utf-8")
    (tmp_path / "family.json").write_text(
        '[{"date": "08-14", "films": ["rings", "waltz", "lost"]}, {"date": "02-29", "films": ["waltz"]}]', encoding="utf-8")
    try:
        load_people(tmp_path)
        both = date(2027, 8, 14)
        assert programme(both) == ["zoe-party", "rings", "zoe-cake-7", "waltz"] and star_on(both) == "zoe-party"
        assert programme(date(2019, 8, 14)) == ["rings", "waltz"] and star_on(date(2019, 8, 14)) == "rings"
        assert stars_on(date(2019, 8, 14))[1] and programme(date(2028, 2, 29)) == ["waltz"]
        assert programme(date(2027, 8, 15)) == [] and "rings" in listed_on(date(2027, 1, 5))
        (tmp_path / "family.json").write_text(
            '[{"date": "08-14", "since": 2018, "films": ["years-{years}", "waltz"]}]', encoding="utf-8")
        load_people(tmp_path)
        assert programme(both) == ["zoe-party", "years-9", "zoe-cake-7", "waltz"]
        assert programme(date(2017, 8, 14)) == [] and programme(date(2030, 8, 14))[1] == "waltz"  # no years-12
        assert {"years-9", "years-10", "rings"} & set(listed_on(both)) == {"years-9", "rings"}
        assert {"years-9", "years-10"} & set(listed_on(date(2027, 8, 15))) == {"years-10"}
        assert SCENES["santa"].theme == "christmas"  # a private film does not take the place of another
        (tmp_path / "family.json").write_text('[{"date": "13-45", "films": []}]', encoding="utf-8")
        load_people(tmp_path)
        assert programme(both) == ["zoe-party", "zoe-cake-7"] and "rings" not in SCENES  # birthdays still work
    finally:
        load_people(tmp_path / "nothing")


def test_the_screen_stays_on_for_new_year():
    s = Settings(schedule_enabled=True)
    phase = lambda *when: phase_at(datetime(*when), s, None)  # noqa: E731
    assert phase(2026, 12, 30, 23, 30) == NIGHT and phase(2026, 12, 31, 5) == NIGHT
    assert phase(2026, 12, 31, 23, 30) == EVENING and phase(2027, 1, 1, 0, 29) == EVENING
    assert phase(2027, 1, 1, 0, 30) == NIGHT and phase(2027, 1, 2, 0, 10) == NIGHT
    s.new_year_until = ""
    assert phase(2026, 12, 31, 23, 30) == NIGHT


def test_rhythm_of_the_films(monkeypatch):
    class Clock(datetime):
        day_shown = datetime(2026, 12, 13, 12)

        @classmethod
        def now(cls, tz=None):
            return cls.day_shown

    monkeypatch.setattr("actionled.display.datetime", Clock)
    display = Display.__new__(Display)
    display._played, display._deck, display._deck_day, display._last_surprise = {}, [], None, None
    display.renderer, display.notices = Renderer(Settings()), deque()
    page = normalize_page({"type": "animation"})
    render = lambda: asyncio.run(display.render_page(page))  # noqa: E731
    assert render() is not None
    display._played[page["id"]] = time.monotonic()
    assert render() is None  # ten minutes of rest
    display._played[page["id"]] -= 601
    assert render() is not None
    display._played[page["id"]] = time.monotonic()
    Clock.day_shown = datetime(2026, 12, 25, 7)
    assert render().data == SCENES["present"].data  # Christmas morning: at once, and the present first
    Clock.day_shown = datetime(2027, 1, 2, 7)
    assert render() is None
    with pytest.raises(ValueError):
        display.notify_text({"effect": "season"})


@pytest.mark.parametrize("message", [False, True])
def test_the_countdown_ends_at_midnight(monkeypatch, message):
    class NoHA:
        values: dict = {}

        def set_templates(self, _templates):
            pass

    async def go():
        shift = datetime(2026, 12, 31, 23, 59, 52) - datetime.now()

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.now(tz) + shift

        for name, value in (("datetime", Clock), ("COUNTDOWN_SECONDS", 1), ("COUNTDOWN_MARGIN", 1.5), ("COUNTDOWN_LEAD", 6)):
            monkeypatch.setattr(f"actionled.display.{name}", value)
        monkeypatch.setattr("actionled.panel.SLOW", 400_000)
        settings = Settings(page_seconds=30)
        settings.save = lambda *_a: None
        settings.pages = [normalize_page({"type": "text", "text": "x"}), normalize_page({"type": "animation"})]
        panel = Panel(ack_timeout=1)
        panel._link = link = SlowPanelLink(panel)
        display = Display(settings, panel, Renderer(settings), NoHA(), None)
        display._played[settings.pages[1]["id"]] = time.monotonic()
        starts = []
        real = panel._on_notify

        def spy(data):
            if len(data) == 5 and data[4] == 3:
                starts.append((link.files[-1][1], Clock.now()))
            real(data)

        panel._on_notify = spy
        task = asyncio.create_task(display.run())
        film = len(SCENES["midnight-2027"].data)
        if message:  # while the film is ready and waits
            while not any(f[1] == film for f in link.files) or Clock.now() < datetime(2026, 12, 31, 23, 59, 55, 500000):
                await asyncio.sleep(0.01)
            display.notify_text({"text": "!", "seconds": 0.05})
        while not any(size == film for size, _ in starts):
            await asyncio.sleep(0.01)
        when = next(at for size, at in starts if size == film)
        assert abs((when - datetime(2026, 12, 31, 23, 59, 59)).total_seconds() + LATENCY) < 0.25
        if message:
            assert sum(f[1] == film for f in link.files) == 2 and display._counted is None or display._counted == 2026
        display.settings.pages[1]["seconds"] = 1
        while not any(size == len(SCENES["jackpot-2027"].data) for size, _ in starts):  # then the new year
            await asyncio.sleep(0.02)
        assert display._to_midnight() is None
        task.cancel()

    asyncio.run(asyncio.wait_for(go(), 40))


def test_halloween():
    films = ["manor", "pumpkins", "eyes", "potion", "skeletons"]
    assert programme(date(2027, 10, 31)) == films and stars_on(date(2027, 10, 31))[1]
    assert programme(date(2027, 10, 30)) == programme(date(2027, 11, 1)) == []


def test_st_davids_day():
    for year in (2027, 2028):  # 2028 is a leap year
        assert stars_on(date(year, 3, 1)) == (["daffodils", "dragon", "valley"], True)
        assert programme(date(year, 3, 1)) == ["daffodils", "dragon", "valley"]
        assert programme(date(year, 3, 2)) == []
    assert programme(date(2027, 2, 28)) == programme(date(2028, 2, 29)) == []


def test_a_film_always_plays_twice_in_full():
    from actionled.display import Display
    from actionled.render import Renderer
    from actionled.settings import Settings

    class FakePanel:
        interrupt = asyncio.Event()

    class FakeHA:
        def set_templates(self, templates):
            pass

    settings = Settings()
    display = Display(settings, FakePanel(), Renderer(settings), FakeHA(), None)
    settings.screen_on = True
    display.notify_text({"effect": "dragon"})
    display.notify_text({"effect": "dragon", "seconds": 5})
    assert [n.seconds for n in display.notices] == [2 * SCENES["dragon"].seconds] * 2 and SCENES["dragon"].seconds > 18
    # in the carousel too, whatever the page's own length
    page = {"id": "f", "type": "animation", "scene": "dragon", "seconds": 10, "every": 10}
    frame = asyncio.run(display.render_page(page))
    assert frame.seconds == 2 * SCENES["dragon"].seconds


def test_no_film_for_the_year():
    assert countdown_on(date(2026, 12, 31)).name == "midnight-2027" and "midnight" not in listed_on(date(2026, 12, 31))
    late = date(2050, 12, 31)
    assert countdown_on(late).name == "midnight" and "midnight" in listed_on(late)
    assert countdown_on(date(2050, 12, 30)) is None
    assert "midnight" not in programme(late)  # a countdown out of time would be a lie
    assert programme(date(2051, 1, 1)) == ["sparkler", "paris", "champagne"]


def test_the_page_and_its_script_are_always_checked_for_updates():
    from aiohttp import web as aioweb
    from aiohttp.test_utils import TestClient, TestServer

    from actionled.web import make_app

    class FakeDisplay:
        def status(self):
            return {}

    async def scenario():
        app = make_app(None, FakeDisplay())
        assert isinstance(app, aioweb.Application)
        async with TestClient(TestServer(app)) as client:
            for path in ("/", "/static/app.js", "/static/style.css", "/api/status"):
                answer = await client.get(path)
                assert answer.status == 200
                assert answer.headers["Cache-Control"] == "no-cache", path
            etag = (await client.get("/static/app.js")).headers["ETag"]
            again = await client.get("/static/app.js", headers={"If-None-Match": etag})
            assert again.status == 304 and again.headers["Cache-Control"] == "no-cache"

    asyncio.run(scenario())


def test_films_have_one_palette():
    """The panel freezes on the first frame of a GIF whose frames carry their own colour table."""
    from pathlib import Path

    from actionled.gif import local_tables
    films = sorted((Path(__file__).parent.parent / "actionled" / "films").glob("*/*.gif"))
    assert films
    assert [f.name for f in films if local_tables(f.read_bytes())] == []


def test_repack_is_lossless_and_drops_local_tables():
    from actionled.gif import TABLE, local_tables, repack
    # Pillow's own output for a film that starts nearly black: a 2-colour global table, bigger local ones
    frames = []
    for i in range(30):
        img = Image.new("RGB", (64, 16))
        for x in range(min(64, i * 3)):
            img.putpixel((x, (x + i) % 16), (40 * ((x + i) % 6), 255 - 30 * (x % 7), 200))
        frames.append(img)
    frames.append(frames[-1].copy())  # an unchanged frame is merged into the one before
    buf = BytesIO()
    frames[0].save(buf, format="GIF", save_all=True, append_images=frames[1:], duration=50, loop=0, optimize=True)
    old = buf.getvalue()
    assert local_tables(old)
    new = repack(old)
    assert local_tables(new) == 0 and new[10] & 7 == TABLE.bit_length() - 2

    def timeline(data):
        out = []
        for f in ImageSequence.Iterator(Image.open(BytesIO(data))):
            out += [f.convert("RGB").tobytes()] * (f.info["duration"] // 10)
        return out
    assert timeline(new) == timeline(old)
