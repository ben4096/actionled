"""Render panel frames (still PNG or scrolling GIF) with Pillow."""

from __future__ import annotations

import math
import os
import random
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from string import hexdigits

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps, ImageSequence

from .icons import ICON_SIZE, ICONS, PALETTE, draw_icon
from .scenes import SCENES, outline
from .settings import EFFECTS, Settings

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
# Pure LED colours: ff4040-style reds turn pink on the panel.
XMAS_RED, XMAS_GREEN = (255, 0, 0), (0, 200, 0)
SNOW_NEAR, SNOW_FAR, SNOW_GROUND = (255, 255, 255), (80, 100, 140), (190, 200, 220)
STAR_GLINT, GOLD = (255, 255, 200), (255, 190, 0)

TEXT_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/tahomabd.ttf",
    "DejaVuSans-Bold.ttf",
]
CLOCK_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "C:/Windows/Fonts/consolab.ttf",
    "DejaVuSansMono-Bold.ttf",
]


@dataclass
class Frame:
    kind: str  # "png", "gif", or "text" (native text record the panel scrolls itself)
    data: bytes
    seconds: float = 0.0  # length of one animation loop (0 for a still image)
    preview: bytes | None = None  # image for the web page when data is not one

    @property
    def mime(self) -> str:
        return "image/png" if self.kind == "png" else "image/gif"

    @property
    def image(self) -> bytes:
        return self.preview if self.preview is not None else self.data


SCENE_DIM = 0.45  # brightness of a scene behind a text
CARD_SECONDS = 1.5  # how long each group of words stays on a scene
MAX_CARDS = 5
MIN_TEXT_FILM = 4.0  # seconds of film behind a short text
FADE = 6  # frames
GLYPH_W, GLYPH_H = 8, 16
MAX_GLYPHS = 255
NATIVE_PX_PER_S_PER_SPEED = 0.5  # rough panel scroll rate per speed unit, used only to time notifications
NO_GLYPH = "\U0010fffd"  # private-use code point: draws the font's "missing glyph" box


def encode_text_record(tiles: list[tuple[tuple, bytes]], effect: int = 1, speed: int = 80) -> bytes:
    """Native text record (iPixel layout), checked on the ACT1025.

    n, `00 01 01`, effect, speed, rainbow `00`, default colour, background `00 00 00 00`
    (none), then per glyph: opcode `00` (8 px wide, 16 rows), its colour, 16 row bytes
    with bit 0 = leftmost pixel. Bk-Light-AppBypass sends the same bytes but reads them
    as 8x10 glyphs padded with three empty rows above and below; using all 16 rows
    centres the text like the still frames.
    """
    n = len(tiles)
    body = bytearray([n & 0xFF, 0x00, 0x01, 0x01, effect & 0xFF, max(0, min(100, speed)), 0x00])
    body += bytes(tiles[0][0]) + b"\x00\x00\x00\x00"
    for color, glyph in tiles:
        body += b"\x00" + bytes(color) + glyph
    return bytes(body)


def _tile_bytes(img: Image.Image, x: int) -> bytes:
    rows = bytearray()
    for y in range(GLYPH_H):
        row = 0
        for i in range(GLYPH_W):
            if img.getpixel((x + i, y)):
                row |= 1 << i
        rows.append(row)
    return bytes(rows)


def parse_color(value) -> tuple[int, int, int]:
    if isinstance(value, (tuple, list)):
        return tuple(int(v) for v in value[:3])
    text = str(value).strip()
    if len(text) in (3, 6) and all(c in hexdigits for c in text):
        text = "#" + text
    try:
        return ImageColor.getrgb(text)[:3]
    except ValueError:
        raise ValueError(f"unknown color {value!r}") from None


def _load_font(path: str, candidates: list[str], size: int):
    for candidate in ([path] if path else []) + candidates:
        if candidate.startswith(("/", "C:")) and not os.path.exists(candidate):
            continue
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


class Renderer:
    def __init__(self, settings: Settings) -> None:
        self.configure(settings)

    def configure(self, s: Settings, brightness: int | None = None) -> None:
        self.w, self.h = s.width, s.height
        self.font = _load_font(s.font, TEXT_FONTS, s.font_size)
        self.big = _load_font(s.clock_font, CLOCK_FONTS, s.clock_size)
        self.step = max(1, s.scroll_step)
        self.ms = max(20, s.scroll_ms)
        self.clock_color = s.clock_color
        self.date_color = s.date_color
        self.native = s.native_scroll
        self.native_speed = s.native_speed
        self._has_glyph: dict[str, bool] = {}
        self._notdef = self._glyph_key(NO_GLYPH)
        # software dimming applies only when the panel's own brightness command is not used
        level = s.brightness if brightness is None else brightness
        self.dim = max(0, min(100, level)) / 100 if s.brightness_mode == "software" else 1.0

    def _c(self, rgb: tuple[int, int, int]) -> tuple[int, int, int]:
        return rgb if self.dim >= 1 else tuple(int(v * self.dim) for v in rgb)

    def _dimmed(self, img: Image.Image) -> Image.Image:
        return img if self.dim >= 1 else img.point(lambda v: int(v * self.dim))

    # ---- helpers ----------------------------------------------------------

    def _glyph_key(self, ch: str) -> bytes:
        img = Image.new("1", (40, 24), 0)
        ImageDraw.Draw(img).text((4, 2), ch, font=self.font, fill=1)
        return img.tobytes()

    def drawable(self, text: str) -> str:
        """One line, without the characters the font has no glyph for (emoji, mostly):
        they would come out as empty boxes ("📊 Alex" -> "Alex")."""
        keep = []
        for ch in str(text):
            if not (ch.isascii() or ch.isspace()):
                if ch not in self._has_glyph:
                    self._has_glyph[ch] = self._glyph_key(ch) != self._notdef
                if not self._has_glyph[ch]:
                    continue
            keep.append(ch)
        return " ".join("".join(keep).split())

    def _canvas(self, bg) -> tuple[Image.Image, ImageDraw.ImageDraw]:
        img = Image.new("RGB", (self.w, self.h), bg)
        draw = ImageDraw.Draw(img)
        draw.fontmode = "1"  # crisp pixels, no antialiasing
        return img, draw

    def _width(self, text: str) -> int:
        """Width as drawn: without antialiasing ("1") glyphs can be wider than the default measure says."""
        return int(self.font.getlength(text, "1"))

    def _text_y(self) -> int:
        ascent, descent = self.font.getmetrics()
        return (self.h - (ascent + descent)) // 2

    def _png(self, img: Image.Image) -> bytes:
        buf = BytesIO()
        self._dimmed(img).save(buf, format="PNG")
        return buf.getvalue()

    def _gif(self, frames: list[Image.Image], durations, palette_src: Image.Image) -> bytes:
        if self.dim < 1:
            frames = [self._dimmed(f) for f in frames]
            palette_src = self._dimmed(palette_src)
        return self._gif_raw(frames, durations, palette_src)

    @staticmethod
    def _gif_raw(frames: list[Image.Image], durations, palette_src: Image.Image) -> bytes:
        # The smallest palette that holds every colour keeps LZW codes short: text
        # frames use 2-8 colours, and every byte costs upload time over Bluetooth.
        used = palette_src.getcolors(256)
        colors = 256 if used is None else max(2, len(used))
        palette = palette_src.quantize(colors=colors, dither=Image.Dither.NONE)
        quantized = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
        buf = BytesIO()
        quantized[0].save(buf, format="GIF", save_all=True, append_images=quantized[1:],
                          duration=durations, loop=0, optimize=True)
        return buf.getvalue()

    # ---- frames -----------------------------------------------------------

    def text(self, text: str, color="ffffff", icon: str | None = None, bg="000000",
             effect: str | None = None) -> Frame:
        if icon and icon not in ICONS:
            raise ValueError(f"unknown icon {icon!r}; choose from: {', '.join(sorted(ICONS))}")
        fg, bgc = parse_color(color), parse_color(bg)
        text = self.drawable(text)
        x0 = ICON_SIZE + 3 if icon else 0
        area = self.w - x0
        y = self._text_y()
        width = self._width(text)

        if effect and effect not in EFFECTS and effect not in SCENES:
            raise ValueError(f"unknown effect {effect!r}; choose from: {', '.join((*EFFECTS, *SCENES))}")
        if effect in ("snow", "christmas"):
            return self.snow_scene(text, fg, icon, festive=effect == "christmas")
        if effect in SCENES:
            frame = self.scene(effect, text, fg, icon)
            if frame is not None:
                return frame
            effect = None  # too long to read over a scene: plain scrolling text
        special = effect not in (None, "", "scroll")  # an effect only the panel can play

        if width <= area and not special:
            img, draw = self._canvas(bgc)
            draw.text((x0 + (area - width) // 2, y), text, font=self.font, fill=fg)
            if icon:
                draw_icon(img, icon)
            return Frame("png", self._png(img))

        if self.native or special:
            return self.native_text(text, fg, icon, bgc, EFFECTS.get(effect or "scroll"))


        gap = 24
        strip = width + gap
        frames = []
        for offset in range(0, strip, self.step):
            img, draw = self._canvas(bgc)
            for base in (x0 - offset, x0 - offset + strip):
                draw.text((base, y), text, font=self.font, fill=fg)
            if icon:
                draw.rectangle([0, 0, x0 - 1, self.h - 1], fill=bgc)
                draw_icon(img, icon)
            frames.append(img)
        palette_src = Image.new("RGB", (strip + x0, self.h), bgc)
        pd = ImageDraw.Draw(palette_src)
        pd.fontmode = "1"
        pd.text((x0, y), text, font=self.font, fill=fg)
        if icon:
            draw_icon(palette_src, icon)
        return Frame("gif", self._gif(frames, self.ms, palette_src), len(frames) * self.ms / 1000)

    # ---- animated films (scenes.py), alone or behind a text ---------------------

    def scene(self, name: str, text: str = "", fg: tuple = (255, 255, 255), icon: str | None = None) -> Frame | None:
        """A film as it is, or the beginning of it behind a text, a few words at a time.

        Returns None when the text would need more than MAX_CARDS screens.
        """
        film = SCENES[name]
        fits = (self.w, self.h) == (64, 16)
        if not text and not icon:
            if fits and self.dim >= 1:
                return Frame("gif", film.data, film.seconds, film.screen)
            frames = [self._fitted(f) for f in film.pictures()]
            return Frame("gif", self._gif(frames, film.ms, self._sheet(frames)), film.seconds)

        x0 = ICON_SIZE + 3 if icon else 0
        cards = self._cards(text, self.w - x0 - 1) if text else []
        if len(cards) > MAX_CARDS:
            return None
        # A message must not wait for a big upload: a few seconds of film, at half its frame rate.
        ms = film.ms * 2
        count = round(max(MIN_TEXT_FILM, len(cards) * CARD_SECONDS) * 1000 / ms)
        frames = [self._fitted(f) for f in film.pictures(step=2, count=count + FADE)]
        for i in range(min(FADE, len(frames) - count)):  # melt the end into the beginning
            frames[i] = Image.blend(frames[count + i], frames[i], (i + 1) / (FADE + 1))
        frames = [f.point(lambda v: int(v * SCENE_DIM)) for f in frames[:count]]
        masks = [self._card_mask(card, x0) for card in cards] or [None]
        tile = Image.new("RGB", (self.w, self.h), (0, 0, 0))
        silhouette = Image.new("1", (self.w, self.h), 0)
        if icon:
            draw_icon(tile, icon)
            silhouette.paste(tile.convert("L").point(lambda v: 255 if v else 0, "1"), (0, 0))
        for i, frame in enumerate(frames):
            mask = masks[i * len(masks) // len(frames)]
            if mask is not None:
                outline(frame, mask, fg)
            if icon:
                outline(frame, silhouette, (0, 0, 0))
                frame.paste(tile, (0, 0), silhouette)
        return Frame("gif", self._gif(frames, ms, self._sheet(frames)), len(frames) * ms / 1000)

    def _fitted(self, img: Image.Image) -> Image.Image:
        return img if img.size == (self.w, self.h) else ImageOps.fit(img, (self.w, self.h), Image.BOX)

    def _sheet(self, frames: list[Image.Image]) -> Image.Image:
        """Some of the frames in one picture, to choose the colours of the GIF from."""
        picked = frames[:: max(1, len(frames) // 40)]
        sheet = Image.new("RGB", (self.w, self.h * len(picked)))
        for i, frame in enumerate(picked):
            sheet.paste(frame, (0, i * self.h))
        return sheet

    def _cards(self, text: str, area: int) -> list[str]:
        """Split a text into groups of words that each fit the screen."""
        cards: list[str] = []
        line = ""
        for word in text.split():
            if line and self._width(f"{line} {word}") <= area:
                line += " " + word
                continue
            if line:
                cards.append(line)
            while self._width(word) > area and len(word) > 1:  # one word wider than the screen
                cut = next(i for i in range(len(word) - 1, 0, -1) if i == 1 or self._width(word[:i]) <= area)
                cards.append(word[:cut])
                word = word[cut:]
            line = word
        return cards + [line] if line else cards

    def _card_mask(self, card: str, x0: int) -> Image.Image:
        mask = Image.new("1", (self.w, self.h), 0)
        draw = ImageDraw.Draw(mask)
        draw.fontmode = "1"
        x = x0 + (self.w - x0 - self._width(card)) // 2
        draw.text((x, self._text_y()), card, font=self.font, fill=1)
        return mask

    # ---- snow scene: drawn here, played by the panel as a GIF ---------------

    def _draw_text(self, draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, fg: tuple,
                   festive: bool) -> None:
        if not festive:
            draw.text(xy, text, font=self.font, fill=fg)
            return
        x, y = xy
        colors = (XMAS_RED, XMAS_GREEN)
        n = 0
        for i, ch in enumerate(text):
            if ch.strip():
                # position from the whole prefix keeps the font's kerning
                draw.text((x + self._width(text[:i]), y), ch, font=self.font, fill=colors[n % 2])
                n += 1

    def snow_scene(self, text: str, fg: tuple, icon: str | None, festive: bool = False) -> Frame:
        """Text over falling snow: two layers of flakes drifting down, a snowy ground line.

        The flakes move a whole number of screen heights per loop, so the GIF loops seamlessly;
        a text too long for the screen scrolls through the snow.
        """
        x0 = ICON_SIZE + 3 if icon else 0
        area = self.w - x0
        width = self._width(text)
        y = self._text_y()
        scroll = width > area
        strip = width + 24
        n = max(1, strip // self.step) if scroll else 40
        ms = self.ms if scroll else 100
        rng = random.Random(25_12)
        flakes = []
        for i in range(26):
            near = i % 3 != 0
            flakes.append((rng.randrange(self.w), rng.random() * self.h, 2 if near else 1,
                           rng.random() * math.tau, SNOW_NEAR if near else SNOW_FAR))
        ground = [x for x in range(self.w) if rng.random() < 0.55]
        frames = []
        for f in range(n):
            img = Image.new("RGB", (self.w, self.h), (0, 0, 0))
            draw = ImageDraw.Draw(img)
            draw.fontmode = "1"
            for fx, fy, laps, phase, color in flakes:
                yy = int((fy + self.h * laps * f / n) % self.h)
                xx = (fx + round(math.sin(math.tau * f / n * laps + phase))) % self.w
                img.putpixel((xx, yy), color)
            for gx in ground:
                img.putpixel((gx, self.h - 1), SNOW_GROUND)
            if scroll:
                offset = f * self.step
                for base in (x0 - offset, x0 - offset + strip):
                    self._draw_text(draw, (base, y), text, fg, festive)
            else:
                self._draw_text(draw, (x0 + (area - width) // 2, y), text, fg, festive)
            if icon:
                if scroll:
                    draw.rectangle([0, 0, x0 - 1, self.h - 2], fill=(0, 0, 0))
                draw_icon(img, icon)
                if icon == "tree":
                    self._twinkle(img, f)
            frames.append(img)
        swatch = Image.new("RGB", (self.w, self.h * 2), (0, 0, 0))
        swatch.paste(frames[0], (0, 0))
        for i, color in enumerate((fg, XMAS_RED, XMAS_GREEN, SNOW_NEAR, SNOW_FAR, SNOW_GROUND, STAR_GLINT, GOLD)):
            swatch.putpixel((i, self.h), color)
        if icon:
            draw_icon(swatch, icon, x=20, y=self.h + 2)
        return Frame("gif", self._gif(frames, ms, swatch), n * ms / 1000)

    @staticmethod
    def _twinkle(img: Image.Image, f: int, x: int = 1, y: int = 2) -> None:
        """The tree's star glints and its baubles turn gold in turn."""
        bauble = 0
        for j, row in enumerate(ICONS["tree"]):
            for i, ch in enumerate(row):
                if ch == "Y" and (f // 5) % 2:
                    img.putpixel((x + i, y + j), STAR_GLINT)
                elif ch == "R":
                    if (f // 4 + bauble) % 3 == 0:
                        img.putpixel((x + i, y + j), GOLD)
                    bauble += 1

    # ---- native text: the panel scrolls it itself ---------------------------

    def native_text(self, text: str, fg: tuple, icon: str | None, bgc: tuple, effect: int = 1) -> Frame:
        """Draw the line like a still frame, cut it into 8x16 tiles and send them as "glyphs".

        The panel lays its glyphs side by side, so proportional text keeps its natural
        spacing and the same size and height as the still frames. Each tile carries its own
        colour, which lets an icon (in its main colour) lead the text. The panel draws no
        background colour here: it stays black.
        """
        segments: list[tuple[tuple, Image.Image]] = []
        if icon:
            segments.append(self._icon_mono(icon))
        area = self.w - (16 if icon else 0)
        text_w = self._width(text)
        if effect not in (1, 2) and text_w > area:
            effect = 1  # blink, fixed, laser... show one screen only: the end would be cut off
        scrolling = effect in (1, 2)
        if not scrolling and text_w <= area:
            segments.append((fg, self._text_strip(text, width=area, x=(area - text_w) // 2)))  # centred
        else:
            segments.append((fg, self._text_strip(text)))
        tiles = []
        for color, img in segments:
            for x in range(0, img.width, GLYPH_W):
                tiles.append((self._c(color), _tile_bytes(img, x)))
        tiles = tiles[:MAX_GLYPHS]
        record = encode_text_record(tiles, effect=effect, speed=self.native_speed)
        if not scrolling:
            return Frame("text", record, 0.0, self._native_still(segments, effect))
        width = len(tiles) * GLYPH_W
        px_per_s = max(5.0, self.native_speed * NATIVE_PX_PER_S_PER_SPEED)
        return Frame("text", record, (width + self.w) / px_per_s, self._native_preview(segments, px_per_s))

    def _text_strip(self, text: str, width: int | None = None, x: int = 1) -> Image.Image:
        if width is None:
            width = self._width(text) + 2 + 16  # 16 px gap before the text comes round again
        width = -(-width // GLYPH_W) * GLYPH_W
        img = Image.new("1", (width, GLYPH_H), 0)
        draw = ImageDraw.Draw(img)
        draw.fontmode = "1"
        draw.text((x, self._text_y()), text, font=self.font, fill=1)
        return img

    def _native_still(self, segments: list[tuple[tuple, Image.Image]], effect: int) -> bytes:
        """Preview of a non-scrolling panel effect: the first screen (blinking when it blinks)."""
        frame = Image.new("RGB", (self.w, self.h), (0, 0, 0))
        x = 0
        for color, img in segments:
            frame.paste(Image.new("RGB", img.size, color), (x, 0), img)
            x += img.width
        frames = [frame, Image.new("RGB", (self.w, self.h), (0, 0, 0))] if effect in (5, 6) else [frame]
        return self._gif_raw(frames, 500, frame)

    @staticmethod
    def _icon_mono(name: str) -> tuple[tuple, Image.Image]:
        """One-colour version of an icon, placed as on the still frames, on two tiles (16 px)."""
        rows = ICONS[name]
        lit = [ch for row in rows for ch in row if ch not in ".K"]
        main = PALETTE[max(set(lit), key=lit.count)]
        out = Image.new("1", (16, GLYPH_H), 0)
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch not in ".K":
                    out.putpixel((1 + i, 2 + j), 1)
        return main, out

    def _native_preview(self, segments: list[tuple[tuple, Image.Image]], px_per_s: float) -> bytes:
        """What the panel should show, as a GIF for the web page."""
        width = sum(img.width for _, img in segments)
        strip = Image.new("RGB", (width, self.h), (0, 0, 0))
        x = 0
        for color, img in segments:
            strip.paste(Image.new("RGB", img.size, color), (x, 0), img)
            x += img.width
        frames = []
        for offset in range(0, width, 2):
            frame = Image.new("RGB", (self.w, self.h), (0, 0, 0))
            frame.paste(strip, (-offset, 0))
            frame.paste(strip, (width - offset, 0))
            frames.append(frame)
        return self._gif_raw(frames, max(20, int(2000 / px_per_s)), strip)

    def blank(self) -> Frame:
        img, _ = self._canvas((0, 0, 0))
        return Frame("png", self._png(img))

    def clock(self, now: datetime | None = None) -> Frame:
        now = now or datetime.now()
        label = now.strftime("%H:%M")
        img, draw = self._canvas((0, 0, 0))
        _, top, _, bottom = self.big.getbbox("0123456789:")
        width = int(self.big.getlength(label))
        y = (self.h - (bottom - top)) // 2 - top
        draw.text(((self.w - width) // 2, y), label, font=self.big, fill=parse_color(self.clock_color))
        return Frame("png", self._png(img))

    def date(self, now: datetime | None = None) -> Frame:
        now = now or datetime.now()
        return self.text(f"{DAYS[now.weekday()]} {now.day:02d}/{now.month:02d}", self.date_color)

    def image(self, data: bytes) -> Frame:
        """Fit any image (PNG, JPG, animated GIF...) to the panel."""
        src = Image.open(BytesIO(data))
        size = (self.w, self.h)
        if getattr(src, "is_animated", False):
            frames, durations = [], []
            for frame in ImageSequence.Iterator(src):
                frames.append(ImageOps.fit(frame.convert("RGB"), size, Image.LANCZOS))
                durations.append(max(20, int(frame.info.get("duration", 100))))
            sheet = Image.new("RGB", (self.w, self.h * min(len(frames), 16)))
            for i, f in enumerate(frames[:16]):
                sheet.paste(f, (0, i * self.h))
            return Frame("gif", self._gif(frames, durations, sheet), sum(durations) / 1000)
        img = ImageOps.fit(src.convert("RGB"), size, Image.LANCZOS)
        return Frame("png", self._png(img))
