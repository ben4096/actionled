"""A tiny film studio for a 64x16 LED panel.

Films are computed in advance, in linear light (like a 3D renderer), then graded and saved
as GIFs in actionled/films/. numpy is only needed here, never in the container.

A picture is a float array (16, 64, 3); light adds up and may go far above 1: bright things
then bloom onto their neighbours and turn white at their heart, as in a photograph.
"""

from __future__ import annotations

import math
from pathlib import Path

import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from actionled import gif  # noqa: E402

W, H = 64, 16
TAU = math.tau
YY, XX = np.mgrid[0:H, 0:W].astype(float)
# LEDs are driven in linear light, screens are not: without this, dark tones come out washed
# and "ff4040" looks pink. 1.0 would be exact; a bit more keeps the deep shadows visible.
PANEL_GAMMA = 1.3


def c(text: str, k: float = 1.0) -> np.ndarray:
    """'ff8000' as seen on a screen -> linear light, times k."""
    return np.array([(int(text[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)]) * k


def canvas(color=None) -> np.ndarray:
    img = np.zeros((H, W, 3))
    if color is not None:
        img[:] = color
    return img


def smooth(a: float, b: float, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ease_out_bounce(t: float) -> float:
    for a, b, k in ((1 / 2.75, 0, 0), (2 / 2.75, 1.5, 0.75), (2.5 / 2.75, 2.25, 0.9375), (9, 2.625, 0.984375)):
        if t < a:
            t -= b / 2.75
            return 7.5625 * t * t + k
    return 1.0


def mix(a, b, t):
    return a + (b - a) * t


def gradient(stops: list[tuple[float, np.ndarray]]) -> np.ndarray:
    """A vertical gradient: [(row, colour), ...]."""
    img = canvas()
    ys = [s[0] for s in stops]
    for ch in range(3):
        img[:, :, ch] = np.interp(np.arange(H), ys, [s[1][ch] for s in stops])[:, None]
    return img


# ---- drawing ------------------------------------------------------------------


def paint(img, mask, color) -> None:
    """Lay a colour on img through a 0..1 mask."""
    m = np.clip(mask, 0, 1)[..., None]
    img *= 1 - m
    img += m * color


def disc(x: float, y: float, r: float) -> np.ndarray:
    return np.clip(r + 0.5 - np.hypot(XX - x, YY - y), 0, 1)


def box(x0: float, y0: float, x1: float, y1: float) -> np.ndarray:
    """Coverage of the rectangle [x0, x1) x [y0, y1), with soft sub-pixel edges."""
    fx = np.clip(np.minimum(XX + 1, x1) - np.maximum(XX, x0), 0, 1)
    fy = np.clip(np.minimum(YY + 1, y1) - np.maximum(YY, y0), 0, 1)
    return fx * fy


def dot(img, x: float, y: float, color, k: float = 1.0) -> None:
    """Add a point of light between pixels: it glides instead of jumping."""
    x0, y0 = math.floor(x), math.floor(y)
    fx, fy = x - x0, y - y0
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xi, yi = x0 + dx, y0 + dy
        if 0 <= xi < W and 0 <= yi < H:
            img[yi, xi] += color * (k * w)


def glow(img, x: float, y: float, r: float, color, k: float = 1.0) -> None:
    img += np.exp(-((XX - x) ** 2 + (YY - y) ** 2) / (r * r))[..., None] * (color * k)


def lamp(x: float, y: float, r: float) -> np.ndarray:
    """How much light a lamp gives each pixel (to multiply surfaces with)."""
    return (1 / (1 + ((XX - x) ** 2 + (YY - y) ** 2) / (r * r)))[..., None]


def sprite(img, rows, x: float, y: float, colors: dict, flip: bool = False, light=None, k: float = 1.0) -> None:
    """Pixel art at whole pixels. light: an (H, W, 1|3) array that shades it."""
    x, y = round(x), round(y)
    for j, row in enumerate(rows):
        if not 0 <= y + j < H:
            continue
        for i, ch in enumerate(reversed(row) if flip else row):
            if ch not in ". " and 0 <= x + i < W:
                color = colors[ch] * k
                img[y + j, x + i] = color if light is None else color * light[y + j, x + i]


def line(img, x0, y0, x1, y1, color, k=1.0) -> None:
    n = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 1.5))
    for i in range(n + 1):
        dot(img, mix(x0, x1, i / n), mix(y0, y1, i / n), color, k / 1.5)


# ---- atmosphere -----------------------------------------------------------------


class Noise:
    """Smooth noise repeating every px by py cells."""

    def __init__(self, seed: int, px: int, py: int) -> None:
        self.g = np.random.default_rng(seed).random((py, px))
        self.px, self.py = px, py

    def __call__(self, x, y):
        xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
        fx, fy = x - xi, y - yi
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        g = lambda i, j: self.g[j % self.py, i % self.px]  # noqa: E731
        return (g(xi, yi) * (1 - fx) + g(xi + 1, yi) * fx) * (1 - fy) + (g(xi, yi + 1) * (1 - fx)
                                                                         + g(xi + 1, yi + 1) * fx) * fy


class Snow:
    """Falling snow in depth: near flakes are big, bright and fast, far ones dim and slow.

    Loops with the film: every flake covers whole laps of the screen.
    """

    def __init__(self, seed: int, count: int, seconds: float, wind: float = 0.0, color="dfe8ff") -> None:
        rng = np.random.default_rng(seed)
        self.color = c(color)
        self.flakes = []
        for _ in range(count):
            z = rng.random() ** 1.5  # 0 far, 1 near
            laps_y = max(1, round((2.5 + 7 * z) * seconds / (H + 4)))
            laps_x = round(wind * (0.5 + z) * seconds / (W + 4))
            self.flakes.append((rng.random(), rng.random(), z, laps_x, laps_y, rng.random() * TAU, rng.integers(1, 4)))

    def draw(self, img, t: float, k: float = 1.0, near: bool | None = None) -> None:
        """t goes 0..1 over the film; near: True only the front flakes, False only the back ones."""
        for x, y, z, lx, ly, ph, sw in self.flakes:
            if near is not None and (z > 0.45) != near:
                continue
            px = ((x + lx * t) % 1) * (W + 4) - 2 + (0.6 + z) * math.sin(TAU * t * ly * sw + ph)
            py = ((y + ly * t) % 1) * (H + 4) - 2
            dot(img, px, py, self.color, k * (0.10 + 1.3 * z * z))


def stars(img, rng_seed: int, count: int, t: float, rows: int = 10, k: float = 1.0) -> None:
    rng = np.random.default_rng(rng_seed)
    for _ in range(count):
        x, y, ph, n, b = rng.integers(W), rng.integers(rows), rng.random() * TAU, rng.integers(2, 7), rng.random()
        tw = 0.5 + 0.5 * math.sin(TAU * t * n + ph)
        img[y, x] += c("cdd8ff") * k * (0.03 + 0.35 * b * b + 0.5 * b * tw ** 6)


# ---- finishing --------------------------------------------------------------------


def _blur(img, sigma: float):
    r = max(1, int(sigma * 3))
    g = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sigma * sigma))
    g /= g.sum()
    p = np.pad(img, ((r, r), (r, r), (0, 0)))
    p = sum(w * p[i:i + H, :] for i, w in enumerate(g))
    return sum(w * p[:, i:i + W] for i, w in enumerate(g))


def grade(img, bloom: float = 0.35, exposure: float = 1.0):
    """Bloom, then a film-like curve: highlights roll off to white instead of clipping."""
    hot = np.maximum(img - 0.55, 0)
    img = (img + bloom * (0.6 * _blur(hot, 0.9) + 0.5 * _blur(hot, 2.4))) * exposure
    out = 1 - np.exp(-1.55 * np.maximum(img, 0))
    top = img.max(axis=2, keepdims=True)
    spill = np.clip((top - 1.6) / 5, 0, 0.75)  # very bright lights whiten
    out = out + (1 - np.exp(-1.55 * top) - out) * spill
    return np.clip(out, 0, 1) ** 1.25  # deeper shadows: at 64x16, contrast is what makes things readable


def _hold(imgs, limit: int):
    """A pixel keeps its value until it really changes: invisible, and it halves the file."""
    shown = imgs[0].astype(int)
    out = [imgs[0]]
    for img in imgs[1:]:
        move = np.abs(img.astype(int) - shown).max(axis=2)
        keep = move <= limit + shown.max(axis=2) // 24
        shown = np.where(keep[..., None], shown, img)
        out.append(shown.astype("uint8"))
    return out


def _gif(frames, ms: int, gamma: float) -> bytes:
    imgs = [(np.clip(f, 0, 1) ** (1 / gamma) * 255 + 0.5).astype("uint8") for f in frames]
    imgs = _hold(imgs, 5)
    pick = imgs[:: max(1, len(imgs) // 90)]
    sheet = Image.fromarray(np.concatenate(pick))
    palette = sheet.quantize(127, method=Image.Quantize.MEDIANCUT, kmeans=2, dither=Image.Dither.NONE)
    q = [Image.fromarray(f).quantize(palette=palette, dither=Image.Dither.NONE) for f in imgs]
    rgb = palette.getpalette()[: 3 * gif.TRANSPARENT]
    colours = [tuple(rgb[i : i + 3]) for i in range(0, len(rgb), 3)]
    # one palette for the whole film: the panel freezes on films whose frames carry their own
    return gif.encode(imgs[0].shape[1], imgs[0].shape[0], colours, [f.tobytes() for f in q], [ms] * len(q))


def save(name: str, frames: list, ms: int, theme: str, out: Path) -> dict[str, int]:
    """<theme>/<name>.gif for the panel, and <name>.screen.gif with screen colours for the web page."""
    folder = out / theme
    folder.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for suffix, gamma in (("", PANEL_GAMMA), (".screen", 2.2)):
        data = _gif(frames, ms, gamma)
        (folder / f"{name}{suffix}.gif").write_bytes(data)
        sizes[suffix or "panel"] = len(data)
    return sizes


FIRS = [
    ["..w..", ".wgd.", ".ggd.", "wgggd", "gggdd"],
    ["...w...", "..wgd..", "..ggd..", ".wgggd.", ".gggdd.", "wggggdd", "ggggddd"],
    ["....w....", "...wgd...", "...ggd...", "..wgggd..", "..gggdd..", ".wggggdd.", ".ggggddd.", "wgggggddd", "gggggdddd"],
]
FESTIVE = (c("ff0808"), c("ffb800"), c("1860ff"), c("08ff30"), c("ff20c0"))


def fir(img, x, base, size: int, lum, t=0.0, lights: float | None = None) -> None:
    """A snowy fir tree; lights: a phase, to dress it up with blinking bulbs."""
    rows = FIRS[size]
    lum = np.asarray(lum, float)
    sprite(img, rows, x, base - len(rows), {"w": c("c8d8ff") * lum, "g": c("0c7038") * lum, "d": c("04301c") * lum})
    if lights is None:
        return
    x0, y0 = round(x), round(base - len(rows))
    k = 0
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch in "gd" and (i * 3 + j * 5) % 7 == 0 and 0 <= x0 + i < W and 0 <= y0 + j < H:
                on = 0.5 + 0.5 * math.sin(TAU * (t * 20 + k * 0.37 + lights))
                img[y0 + j, x0 + i] = FESTIVE[k % 5] * (0.15 + 2.6 * on ** 2)
                k += 1
    top = x0 + len(rows[0]) // 2
    if 0 <= top < W and 0 <= y0 - 1 < H:
        img[y0 - 1, top] = c("ffd040") * (2.2 + math.sin(TAU * t * 24 + lights))
