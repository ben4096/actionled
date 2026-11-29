"""Render panel frames (still PNG or scrolling GIF) with Pillow."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from string import hexdigits

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps, ImageSequence

from .icons import ICON_SIZE, ICONS, draw_icon
from .settings import Settings

JOURS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]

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
    kind: str  # "png" or "gif"
    data: bytes
    seconds: float = 0.0  # length of one animation loop (0 for a still image)

    @property
    def mime(self) -> str:
        return "image/gif" if self.kind == "gif" else "image/png"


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

    # ---- helpers ----------------------------------------------------------

    def _canvas(self, bg) -> tuple[Image.Image, ImageDraw.ImageDraw]:
        img = Image.new("RGB", (self.w, self.h), bg)
        draw = ImageDraw.Draw(img)
        draw.fontmode = "1"  # crisp pixels, no antialiasing
        return img, draw

    def _text_y(self) -> int:
        ascent, descent = self.font.getmetrics()
        return (self.h - (ascent + descent)) // 2

    @staticmethod
    def _png(img: Image.Image) -> bytes:
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    @staticmethod
    def _gif(frames: list[Image.Image], durations, palette_src: Image.Image) -> bytes:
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
        return self.text(f"{JOURS[now.weekday()]} {now.day:02d}/{now.month:02d}", self.date_color)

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
