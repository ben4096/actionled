"""Letters, gold, crowds of particles and fireworks, shared by the films."""
from __future__ import annotations

from functools import lru_cache

from PIL import ImageDraw, ImageFont

from engine import *
from engine import _blur

FONTS = {"serif": "C:/Windows/Fonts/georgiab.ttf", "black": "C:/Windows/Fonts/ariblk.ttf",
         "round": "C:/Windows/Fonts/comicbd.ttf", "sans": "C:/Windows/Fonts/arialbd.ttf"}


@lru_cache(maxsize=256)
def word(text: str, size: float, font: str = "sans", spacing: float = 0, cx: float = W / 2, cy: float = H / 2,
         width: float = 1.0) -> np.ndarray:
    """Coverage (H, W) of a word centred on (cx, cy); size is the height of a capital, in pixels."""
    k = 8
    face = ImageFont.truetype(FONTS[font], 200)
    cap = face.getbbox("H")
    face = ImageFont.truetype(FONTS[font], max(4, round(200 * size * k / (cap[3] - cap[1]))))
    top, bottom = face.getbbox("H")[1::2]
    total = sum(face.getlength(ch) + spacing * k for ch in text) - spacing * k
    big = Image.new("L", (max(1, int(total) + 4 * k), H * k), 0)
    d, x = ImageDraw.Draw(big), 2 * k
    for ch in text:
        d.text((x, cy * k - (top + bottom) / 2), ch, font=face, fill=255)
        x += face.getlength(ch) + spacing * k
    if width != 1.0:
        big = big.resize((max(1, round(big.width * width)), big.height), Image.LANCZOS)
    out = Image.new("L", (W * k, H * k), 0)
    out.paste(big, (round(cx * k - big.width / 2), 0))
    a = np.asarray(out, float).reshape(H, k, W, k).mean((1, 3)) / 255
    return np.clip(a * 1.35 - 0.12, 0, 1)  # firmer edges


def halo(mask, sigma: float = 2.2):
    return np.clip(_blur(mask[..., None], sigma)[..., 0] * 2, 0, 1)


def metal(img, mask, shine: float, light=c("ffd860") * 1.15, dark=c("c04a00") * 0.9, k: float = 1.0, aura=0.16) -> None:
    """Polished letters, a reflection sliding over them at x = shine."""
    ray = np.exp(-(((XX + YY * 0.8) - shine) / 4.0) ** 2)[..., None]
    face = mix(light, dark, np.clip((YY - 2) / 11, 0, 1)[..., None]) + c("ffffff") * 3.0 * ray
    paint(img, mask * k, face)
    img += halo(mask)[..., None] * dark * (aura * k)


def points(img, x, y, color, k) -> None:
    """Many dots at once: x, y, k of length n; color (3,) or (n, 3)."""
    x, y, k = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(k, float))
    color = np.broadcast_to(color, (len(x), 3))
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xi, yi = x0 + dx, y0 + dy
        ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
        np.add.at(img, (yi[ok], xi[ok]), color[ok] * (k * w)[ok][:, None])


def spots_in(mask, count: int, rng) -> np.ndarray:
    ys, xs = np.nonzero(mask > 0.3)
    p = mask[ys, xs] / mask[ys, xs].sum()
    pick = rng.choice(len(xs), count, p=p)
    return np.stack([xs[pick], ys[pick]], 1) + rng.uniform(-0.3, 0.3, (count, 2))


LETTERS = {
    "A": "..##..|.####.|##..##|##..##|######|######|##..##|##..##|##..##",
    "B": "#####.|######|##..##|#####.|#####.|##..##|##..##|######|#####.",
    "C": ".####.|######|##..##|##....|##....|##....|##..##|######|.####.",
    "D": "#####.|######|##..##|##..##|##..##|##..##|##..##|######|#####.",
    "E": "######|######|##....|####..|####..|##....|##....|######|######",
    "F": "######|######|##....|#####.|#####.|##....|##....|##....|##....",
    "G": ".####.|######|##..##|##....|##.###|##.###|##..##|######|.####.",
    "H": "##..##|##..##|##..##|######|######|##..##|##..##|##..##|##..##",
    "I": "##|##|##|##|##|##|##|##|##",
    "J": "....##|....##|....##|....##|....##|....##|##..##|######|.####.",
    "K": "##..##|##..##|##.##.|####..|###...|####..|##.##.|##..##|##..##",
    "L": "##....|##....|##....|##....|##....|##....|##....|######|######",
    "l": "##...|##...|##...|##...|##...|##...|##...|#####|#####",
    "?": ".####.|######|##..##|....##|...##.|..##..|......|..##..|..##..",
    "M": "##...##|###.###|#######|#######|##.#.##|##...##|##...##|##...##|##...##",
    "N": "##...##|###..##|###..##|####.##|##.#.##|##.####|##..###|##..###|##...##",
    "O": ".####.|######|##..##|##..##|##..##|##..##|##..##|######|.####.",
    "P": "#####.|######|##..##|##..##|######|#####.|##....|##....|##....",
    "Q": ".####.|######|##..##|##..##|##..##|##..##|##.###|######|.###.#",
    "R": "#####.|######|##..##|##..##|#####.|####..|##.##.|##..##|##..##",
    "S": ".####.|######|##..##|###...|.####.|...###|##..##|######|.####.",
    "T": "######|######|..##..|..##..|..##..|..##..|..##..|..##..|..##..",
    "U": "##..##|##..##|##..##|##..##|##..##|##..##|##..##|######|.####.",
    "V": "##..##|##..##|##..##|##..##|##..##|##..##|.####.|.####.|..##..",
    "W": "##....##|##....##|##....##|##.##.##|##.##.##|##.##.##|########|.##..##.|.##..##.",
    "X": "##..##|##..##|.####.|.####.|..##..|.####.|.####.|##..##|##..##",
    "Y": "##..##|##..##|##..##|.####.|.####.|..##..|..##..|..##..|..##..",
    "Z": "######|######|....##|...##.|..##..|.##...|##....|######|######",
    "!": "##|##|##|##|##|##|..|##|##",
    "'": "##|##|.#|#.|..|..|..|..|..",
    " ": "...|...|...|...|...|...|...|...|...",
}


def spelled(text: str, gap: int = 2) -> list[tuple[int, np.ndarray]]:
    """(x, glyph) of each letter, centred: 9 rows of crisp pixels, readable from across the room."""
    glyphs = [np.array([[ch == "#" for ch in row] for row in LETTERS[ch].split("|")], float) for ch in text]
    while gap > 1 and sum(g.shape[1] + gap for g in glyphs) - gap > W:
        gap -= 1
    x = (W - sum(g.shape[1] + gap for g in glyphs) + gap) // 2
    out = []
    for g in glyphs:
        out.append((x, g))
        x += g.shape[1] + gap
    return out


def stamp(x: float, y: float, glyph: np.ndarray) -> np.ndarray:
    """Coverage of a glyph at any height (y may be fractional), x rounded."""
    out, x, y0 = np.zeros((H + 2, W)), round(x), math.floor(y)
    fy = y - y0
    for dy, k in ((0, 1 - fy), (1, fy)):
        for j, row in enumerate(glyph):
            yy = y0 + j + dy
            if 0 <= yy < H:
                a, b = max(0, x), min(W, x + len(row))
                if a < b:
                    out[yy, a:b] += row[a - x:b - x] * k
    return np.clip(out[:H], 0, 1)


def spelling(text: str, y: float = 3, gap: int = 2) -> np.ndarray:
    return np.clip(sum(stamp(x, y, g) for x, g in spelled(text, gap)), 0, 1)


class Fireworks:
    """Shells: (burst frame, x, y, kind, colour, second colour, size)."""

    def __init__(self, seed: int, shells: list, rise: int = 16, ground: float = H) -> None:
        rng = np.random.default_rng(seed)
        self.rise, self.ground, self.shells = rise, ground, []
        for at, x, y, kind, color, color2, size in shells:
            n = {"willow": 46, "ring": 26, "heart": 34, "palm": 14}.get(kind, 60)
            if kind == "heart":
                a = np.linspace(0, TAU, n, endpoint=False)
                d = np.stack([16 * np.sin(a) ** 3, -(13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a))], 1) / 15
            elif kind == "ring":
                a = np.linspace(0, TAU, n, endpoint=False)
                d = np.stack([np.cos(a), np.sin(a) * 0.75], 1)
            else:
                z = rng.uniform(-1, 1, n)
                a = rng.random(n) * TAU
                r = np.sqrt(1 - z * z)
                d = np.stack([r * np.cos(a), r * np.sin(a)], 1) * rng.uniform(0.75, 1, n)[:, None]
            self.shells.append((at, x, y, kind, color, color2, size, d, rng.random(n), x + rng.uniform(-5, 5)))

    def draw(self, img, f: float, k: float = 1.0) -> None:
        for at, x, y, kind, color, color2, size, d, ph, x0 in self.shells:
            a = f - at
            if -self.rise <= a < 0:  # climbing
                for s in range(5):
                    q = (a - s * 0.7 + self.rise) / self.rise
                    if q > 0:
                        e = 1 - (1 - q) ** 2
                        dot(img, mix(x0, x, e), mix(self.ground, y, e), c("ffc070"), k * 1.1 * (1 - s / 5) ** 2)
                continue
            life = {"willow": 52, "palm": 44}.get(kind, 36)
            if not 0 <= a < life:
                continue
            if a < 5:
                glow(img, x, y, 3 + 3 * a, mix(color, c("ffffff"), 0.5), k * 2.2 * (1 - a / 5) ** 2)
            if a < 8:
                img += color * (0.05 * k * (1 - a / 8))
            for s, fade in enumerate((1, 0.5, 0.25, 0.12) if kind in ("willow", "palm") else (1, 0.35)):
                q = max(0, a - s * 1.3) / life
                r = size * (1 - np.exp(-3.6 * q)) / 0.97
                fall = (9 if kind in ("willow", "palm") else 4.5) * q * q
                power = (1 - q) ** (1.0 if kind in ("willow", "palm") else 1.5)
                tone = mix(color, color2, float(smooth(0.2, 0.7, q)))
                p = np.full(len(d), power * fade * 1.9 * k)
                if kind == "crackle" and q > 0.35:
                    p *= 2.2 * (np.sin(ph * 90 + f * 2.7) > 0.4)
                    tone = c("fff4d8")
                elif q > 0.5:
                    p *= 0.5 + 0.8 * (np.sin(ph * 60 + f * 1.9) > 0)
                points(img, x + d[:, 0] * r, y + d[:, 1] * r * 0.9 + fall, tone, p)


def confetti(img, f: float, seed: int, start: int, count: int = 90, colors=FESTIVE, life: int = 80, up: float = 24) -> None:
    rng = np.random.default_rng(seed)
    x0, vx, vy, ph = rng.uniform(0, W, count), rng.uniform(-9, 9, count), rng.uniform(0.5, 1.2, count), rng.random(count) * TAU
    late = rng.uniform(0, 12, count)
    a = (f - start - late) / life
    ok = (a > 0) & (a < 1)
    if not ok.any():
        return
    a, i = a[ok], np.nonzero(ok)[0]
    y = H + 1 - vy[i] * up * (1 - (1 - np.minimum(1, a * 2.2)) ** 2) + 26 * np.maximum(0, a - 0.35) ** 1.3
    points(img, x0[i] + vx[i] * a + 1.4 * np.sin(ph[i] + a * 12), y, np.array([colors[j % len(colors)] for j in i]),
           1.7 * np.abs(np.cos(ph[i] + f * 0.4)) * (1 - a ** 5))
