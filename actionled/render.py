"""Render panel frames (still PNG or scrolling GIF) with Pillow."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from string import hexdigits

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps, ImageSequence

from .icons import ICON_SIZE, ICONS, PALETTE, draw_icon
from .settings import Settings

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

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


GLYPH_W, GLYPH_H = 8, 10
MAX_GLYPHS = 255
NATIVE_PX_PER_S_PER_SPEED = 0.5  # rough panel scroll rate per speed unit, used only to time notifications


def encode_text_record(tiles: list[tuple[tuple, tuple, bytes]], effect: int = 1, speed: int = 80) -> bytes:
    """Native text record: per 8x10 tile its colour, background and 10 row bytes (bit 0 = left)."""
    n = len(tiles)
    fg0, bg0, glyph0 = tiles[0]
    body = bytearray([n & 0xFF, 0x00, 0x01, 0x01, effect & 0xFF, max(0, min(100, speed)), 0x00])
    body += bytes(fg0) + bytes(bg0) + b"\x00\x00" + bytes(fg0) + bytes(bg0)
    body += glyph0 + b"\x00" * (4 if n > 1 else 3)
    for i, (fg, bg, glyph) in enumerate(tiles[1:], start=1):
        body += bytes(fg) + bytes(bg) + glyph + b"\x00" * (4 if i < n - 1 else 3)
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

    def configure(self, s: Settings) -> None:
        self.w, self.h = s.width, s.height
        self.font = _load_font(s.font, TEXT_FONTS, s.font_size)
        self.big = _load_font(s.clock_font, CLOCK_FONTS, s.clock_size)
        self.step = max(1, s.scroll_step)
        self.ms = max(20, s.scroll_ms)
        self.clock_color = s.clock_color
        self.date_color = s.date_color
        self.native = s.native_scroll
        self.native_speed = s.native_speed
        self.glyph_font = _load_font(s.font, TEXT_FONTS, s.native_font_size)
        # software dimming applies only when the panel's own brightness command is not used
        self.dim = max(0, min(100, s.brightness)) / 100 if s.brightness_mode == "software" else 1.0

    def _c(self, rgb: tuple[int, int, int]) -> tuple[int, int, int]:
        return rgb if self.dim >= 1 else tuple(int(v * self.dim) for v in rgb)

    def _dimmed(self, img: Image.Image) -> Image.Image:
        return img if self.dim >= 1 else img.point(lambda v: int(v * self.dim))

    # ---- helpers ----------------------------------------------------------

    def _canvas(self, bg) -> tuple[Image.Image, ImageDraw.ImageDraw]:
        img = Image.new("RGB", (self.w, self.h), bg)
        draw = ImageDraw.Draw(img)
        draw.fontmode = "1"  # crisp pixels, no antialiasing
        return img, draw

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

    def text(self, text: str, color="ffffff", icon: str | None = None, bg="000000") -> Frame:
        if icon and icon not in ICONS:
            raise ValueError(f"unknown icon {icon!r}; choose from: {', '.join(sorted(ICONS))}")
        fg, bgc = parse_color(color), parse_color(bg)
        text = " ".join(str(text).split())  # one line
        x0 = ICON_SIZE + 3 if icon else 0
        area = self.w - x0
        y = self._text_y()
        width = int(self.font.getlength(text))

        if width <= area:
            img, draw = self._canvas(bgc)
            draw.text((x0 + (area - width) // 2, y), text, font=self.font, fill=fg)
            if icon:
                draw_icon(img, icon)
            return Frame("png", self._png(img))

        if self.native:
            return self.native_text(text, fg, icon, bgc)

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

    # ---- native text: the panel scrolls it itself ---------------------------

    def native_text(self, text: str, fg: tuple, icon: str | None, bgc: tuple) -> Frame:
        """Draw the line with a real font, cut it into 8x10 tiles and send them as "glyphs".

        The panel lays its glyphs side by side, so proportional text keeps its natural
        spacing; each tile carries its own colour, which lets an icon lead the text.
        """
        segments: list[tuple[tuple, Image.Image]] = []
        if icon:
            segments.append(self._icon_mono(icon))
        segments.append((fg, self._text_strip(text)))
        tiles = []
        for color, img in segments:
            for x in range(0, img.width, GLYPH_W):
                tiles.append((self._c(color), self._c(bgc), _tile_bytes(img, x)))
        tiles = tiles[:MAX_GLYPHS]
        record = encode_text_record(tiles, effect=1, speed=self.native_speed)
        width = len(tiles) * GLYPH_W
        px_per_s = max(5.0, self.native_speed * NATIVE_PX_PER_S_PER_SPEED)
        return Frame("text", record, (width + self.w) / px_per_s, self._native_preview(segments, bgc, px_per_s))

    def _text_strip(self, text: str) -> Image.Image:
        f = self.glyph_font
        top = f.getbbox("H")[1]
        bottom = f.getbbox("Hgjpqy")[3]
        y = -top + max(0, (GLYPH_H - (bottom - top)) // 2)
        width = int(f.getlength(text)) + 2 + 16  # 16 px gap before the text comes round again
        width = -(-width // GLYPH_W) * GLYPH_W
        img = Image.new("1", (width, GLYPH_H), 0)
        draw = ImageDraw.Draw(img)
        draw.fontmode = "1"
        draw.text((1, y), text, font=f, fill=1)
        return img

    @staticmethod
    def _icon_mono(name: str) -> tuple[tuple, Image.Image]:
        """One-colour, 10-pixel-high version of an icon, on two tiles (16 px)."""
        rows = ICONS[name]
        lit = [ch for row in rows for ch in row if ch not in ".K"]
        main = PALETTE[max(set(lit), key=lit.count)]
        src = Image.new("1", (ICON_SIZE, ICON_SIZE), 0)
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch not in ".K":
                    src.putpixel((i, j), 1)
        src = src.crop(src.getbbox())
        if src.height > GLYPH_H:
            src = src.resize((max(1, src.width * GLYPH_H // src.height), GLYPH_H), Image.NEAREST)
        out = Image.new("1", (16, GLYPH_H), 0)
        out.paste(src, ((14 - src.width) // 2, (GLYPH_H - src.height) // 2))
        return main, out

    def _native_preview(self, segments: list[tuple[tuple, Image.Image]], bgc: tuple, px_per_s: float) -> bytes:
        """What the panel should show, as a GIF for the web page (glyphs drawn rows 3-12)."""
        width = sum(img.width for _, img in segments)
        strip = Image.new("RGB", (width, self.h), bgc)
        x = 0
        for color, img in segments:
            strip.paste(Image.new("RGB", img.size, color), (x, 3), img)
            x += img.width
        frames = []
        for offset in range(0, width, 2):
            frame = Image.new("RGB", (self.w, self.h), bgc)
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
