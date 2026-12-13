"""Four films for the first day of each season: one hill, one tree, four metamorphoses."""
from __future__ import annotations

from titles import *

TX, TY = 17.0, 14.0  # foot of the tree
BLOBS = [(-8, -8.2, 3.2), (-4, -10.6, 3.2), (1, -11.4, 3.2), (5.5, -10, 3.2), (8.5, -7.4, 3.0), (-1, -7.8, 3.6), (4, -7, 2.6), (-5, -6.2, 2.4)]
BRANCHES = [((0, 0), (0, -6), 2.2), ((0, -5), (-5, -9), 1.0), ((0, -5), (5, -9.4), 1.0), ((0, -6), (0.5, -11), 1.0),
            ((-3, -7.4), (-8, -8), 0.7), ((3, -7.6), (8.4, -7), 0.7), ((-2, -8), (-3.6, -11), 0.6), ((2.5, -8), (3.6, -11.6), 0.6)]


def _limb(img, x0, y0, x1, y1, color, k) -> None:
    cover = np.zeros((H, W, 3))
    line(cover, x0, y0, x1, y1, np.ones(3), 1.3)
    paint(img, np.clip(cover[..., 0], 0, 1) * k, color)


class Tree:
    def __init__(self, seed: int = 4, count: int = 230) -> None:
        rng = np.random.default_rng(seed)
        b = np.array([BLOBS[i] for i in rng.integers(len(BLOBS), size=count)])
        a, r = rng.random(count) * TAU, np.sqrt(rng.random(count))
        self.leaf = np.stack([TX + b[:, 0] + np.cos(a) * r * b[:, 2], TY + b[:, 1] + np.sin(a) * r * b[:, 2] * 0.8], 1)
        self.leaf[:, 1] = np.maximum(self.leaf[:, 1], 0.2)
        self.ph, self.rank = rng.random(count) * TAU, rng.random(count)
        self.shade = 0.55 + 0.6 * np.clip((TY - 4 - self.leaf[:, 1]) / 9, 0, 1) + rng.uniform(-0.15, 0.15, count)
        self.count = count

    def at(self, f: float, wind: float = 1.0):
        sway = np.stack([np.sin(f * 0.09 + self.leaf[:, 1] * 0.3 + self.ph * 0.2), 0.3 * np.sin(f * 0.13 + self.ph)], 1)
        return self.leaf + sway * 0.45 * wind

    def trunk(self, img, light, snow: float = 0.0) -> None:
        wood = c("6a3c1c") * light
        for (x0, y0), (x1, y1), wide in BRANCHES:
            if wide > 2:
                paint(img, box(TX - 1, TY + y1, TX + 1, TY + y0 + 1), wood)
                paint(img, box(TX - 1, TY + y1, TX, TY + y0 + 1) * 0.5, wood * 1.7)
            else:
                _limb(img, TX + x0, TY + y0, TX + x1, TY + y1, wood, 1.0)
        if snow > 0:
            for (x0, y0), (x1, y1), wide in BRANCHES[1:]:
                _limb(img, TX + x0, TY + y0 - 1, TX + x1, TY + y1 - 1, c("c8d8ff") * light, 0.85 * snow)

    def leaves(self, img, pos, color, size) -> None:
        """Leaves cover what is behind them, then shine."""
        size = np.broadcast_to(np.asarray(size, float), (self.count,))
        cover = np.zeros((H, W, 3))
        points(cover, pos[:, 0], pos[:, 1], np.ones(3), size)
        cover = np.clip(cover * 1.3, 0, 1)
        paintwork = np.zeros((H, W, 3))
        weight = np.zeros((H, W, 3))
        points(paintwork, pos[:, 0], pos[:, 1], color, size)
        points(weight, pos[:, 0], pos[:, 1], np.ones(3), size)
        img *= 1 - cover
        img += cover * paintwork / np.maximum(weight, 1e-6)


def hill(y0: float = 13.4, seed: float = 0.0) -> np.ndarray:
    """Coverage of the ground."""
    top = y0 + 0.9 * np.cos((XX[0] - 17) / 13) * -1 + 0.4 * np.sin(XX[0] / 6 + seed) + 0.6
    return np.clip(YY - top[None] + 0.5, 0, 1)


def gather(img, f: float, text: str, start, color, a: int, b: int, leave: int, gone: int, light, dark, seed=1, swirl=7.0):
    """Particles fly from start into the word, which then solidifies; returns how solid it is."""
    mask = spelling(text)
    count = len(start)
    rng = np.random.default_rng(seed)
    home, late, ph = spots_in(mask, count, rng), rng.random(count), rng.random(count) * TAU
    home = home[np.argsort(home[:, 0] + rng.uniform(-9, 9, count))]
    into = np.clip((f - a - late * (b - a) * 0.45) / ((b - a) * 0.55), 0, 1)
    into = into * into * (3 - 2 * into)
    out = np.clip((f - leave - late * 8) / (gone - leave - 8), 0, 1)
    k = into.mean()
    solid = float(smooth(0.85, 1.0, k) * (1 - smooth(leave, leave + 7, f)))
    if solid > 0:
        img *= (1 - 0.72 * solid) * (1 - 0.7 * halo(mask, 1.2) * solid)[..., None]
        metal(img, mask, (f - b + 4) * 1.5 % 130 - 14, light, dark, solid, 0.10)
    if k > 0 and f < gone:
        ang = ph + into * 5 + f * 0.1
        r = np.sin(np.pi * into) * swirl
        p = mix(start, home, into[:, None]) + np.stack([np.cos(ang) * r * 1.5, np.sin(ang) * r * 0.6], 1)
        p[:, 0] += out * out * 60 * (0.4 + late)
        p[:, 1] += -out * 6 * np.sin(ph) + 3 * out * np.sin(out * 8 + ph)
        points(img, p[:, 0], p[:, 1], color, np.where(into > 0, 0.9, 0) * (1 - solid) * (1 - out) ** 0.7)
    return solid


def _loop(raw: list, fade: int = 22) -> list:
    """Melt the end into the beginning (raw pictures, before grading)."""
    n = len(raw) - fade
    for i in range(fade):
        raw[i] = mix(raw[n + i], raw[i], float(smooth(0, fade, i + 1)))
    return raw[:n]


def _butterfly(img, f, x, y, color, ph) -> None:
    flap = abs(math.sin(f * 0.7 + ph))
    for side in (-1, 1):
        dot(img, x + side * (0.4 + flap), y - 0.5, color, 1.5)
        dot(img, x + side * (0.3 + 0.7 * flap), y + 0.5, color, 0.8)
    dot(img, x, y, c("402010"), 1)


def _bird(img, f, x, y, color, speed=0.5) -> None:
    up = math.sin(f * speed)
    dot(img, x, y, color, 1.2)
    for side in (-1, 1):
        dot(img, x + side, y - 0.5 * up, color, 1.0)
        dot(img, x + side * 1.9, y - 1.2 * up, color, 0.6)


def spring():
    """Snow melts, the hill wakes up, the tree blossoms; petals write the word."""
    n, ms = 382, 50
    tree, rng = Tree(), np.random.default_rng(5)
    flowers = sorted((int(x), rng.uniform(70, 170), (c("ff2050"), c("ffd000"), c("ffffff"), c("b040ff"), c("ff7010"))[i % 5])
                     for i, x in enumerate(rng.choice(np.r_[0:13, 22:64], 24, replace=False)))
    clouds = [(8, 3, 1.0), (34, 2, 1.4), (55, 4, 1.1)]
    loose = [(rng.integers(tree.count), rng.uniform(150, 360), rng.uniform(0.5, 1.2)) for _ in range(50)]
    pink = mix(c("ff2c78"), c("ffc8e0"), rng.random(tree.count)[:, None] ** 1.8)
    raw = []
    for f in range(n):
        day, melt = float(smooth(10, 110, f)), smooth(20, 105, f)
        img = mix(gradient([(0, c("101838")), (14, c("40506c"))]) * 0.5, gradient([(0, c("0848d0")), (13, c("3aa0f0"))]) * 0.42, day)
        sy = 18 - 14.5 * float(smooth(0, 130, f))  # the sun comes up
        ang = np.arctan2(YY - sy, XX - 49)
        d = np.hypot(XX - 49, YY - sy)
        img += ((0.6 + 0.4 * np.sin(ang * 12 + f * 0.05)) * np.exp(-d / 4.5))[..., None] * c("ffb020") * 0.9 * (0.35 + 0.65 * day)
        paint(img, disc(49, sy, 2.6), c("ffe070") * 2.2)
        for x, y, r in clouds:
            xx = (x + f * 0.03) % 76 - 6
            for dx, rr in ((-2, 0.9), (0, 1.5), (2.2, 1.0)):
                paint(img, disc(xx + dx, y - rr * 0.3, rr * r) * 0.75, c("ffffff") * (0.25 + 0.5 * day))
        if 120 <= f < 330:  # rainbow
            bow = np.hypot((XX - 40) / 1.9, YY - 17)
            vis = float(smooth(120, 160, f) * (1 - smooth(225, 260, f)))
            for i, hue in enumerate(("ff0000", "ff8000", "ffff00", "00ff40", "0080ff", "a000ff")):
                paint(img, np.clip(1 - np.abs(bow - 14.5 + i) / 0.9, 0, 1) * 0.62 * vis, c(hue) * 0.75)
        ground = hill()
        grow = np.clip((melt * 1.5 - np.abs(XX - 49) / 64) / 0.5, 0, 1)[..., None]  # from the sunny side
        grass = mix(c("3ca818"), c("186008"), np.clip((YY - 12) / 4, 0, 1)[..., None]) * (0.35 + 0.35 * day)
        paint(img, ground, mix(np.broadcast_to(c("c0d4ff") * 0.55, img.shape), grass, grow))
        tree.trunk(img, 0.5 + 0.4 * day, snow=float(1 - smooth(20, 70, f)))
        for x, at, color in flowers:
            g = smooth(at, at + 14, f)
            if g > 0:
                top = 13.2 - 1.6 * g + 0.2 * math.sin(f * 0.1 + x)
                line(img, x, 14, x, top + 0.8, c("30c020"), 0.5 * g)
                if 0 <= x < W:
                    img[round(top), x] = mix(img[round(top), x], color * 1.1, g)
        born = np.clip((f - 95 - tree.rank * 75) / 16, 0, 1)
        tint = mix(np.broadcast_to(c("60d020"), pink.shape), pink, np.clip(born * 1.6 - 0.6, 0, 1)[:, None]) * tree.shade[:, None] * 0.95
        pos = tree.at(f, 1 + 1.5 * float(smooth(185, 215, f)))
        left = 1 - smooth(200, 250, f - tree.rank * 30) * 0.45
        tree.leaves(img, pos, tint, born * left)
        for i, at, v in loose:
            a = (f - at) / 60
            if 0 < a < 1:
                p = pos[i]
                dot(img, p[0] + 34 * a * v, p[1] + 10 * a + 1.2 * math.sin(a * 14 + i), pink[i], 1.2 * (1 - a) ** 0.5)
        for k, (at, col) in enumerate(((128, c("ffb000")), (150, c("30a0ff")))):
            u = f - at
            if 0 < u < 120:
                _butterfly(img, f, 70 - u * 0.62, 7.5 + 2.6 * math.sin(u * 0.09 + k * 2) - k * 2, col, k)
        for k in range(3):
            u = f - 30 - k * 5
            if 0 < u < 80:
                _bird(img, f + k * 3, -4 + u * 0.95, 4 + k * 1.7 - u * 0.02, c("101830"))
        gather(img, f, "SPRING", pos, pink, 205, 262, 338, 372, c("ffe0ee") * 1.4, c("ff1070") * 1.0, seed=3)
        raw.append(img)
    return [grade(i) for i in _loop(raw)], ms


def _dolphin(img, u: float, x0: float, span: float, base: float) -> None:
    if not 0 < u < 1:
        return
    for s in range(9):
        q = u - s * 0.022
        x, y = x0 + span * q, base - 6.5 * math.sin(math.pi * np.clip(q, 0, 1))
        if 0 < q < 1:
            size = (0.5, 0.9, 1.2, 1.3, 1.2, 1.0, 0.7, 0.5, 0.9)[s]
            paint(img, disc(x, y, size), c("0c2850") * 0.8)
            dot(img, x, y + size * 0.6, c("a0c8e8"), 0.35)
            if s == 3:
                paint(img, disc(x, y - 1.5, 0.3), c("0c2850") * 0.8)
    for edge in (0, 1):
        for s in range(8):
            a = (u - edge * 0.93) / 0.3
            if 0 < a < 1:
                dot(img, x0 + span * edge + (s - 3.5) * 1.1 * a * 2, base - 4 * a * (1 - a) * (2 + s % 3), c("ffffff"), 1.2 * (1 - a))


def summer():
    """The longest day, from dawn to fireflies, by the sea."""
    n, ms = 382, 50
    tree, rng = Tree(), np.random.default_rng(6)
    green = mix(c("1c8c10"), c("9ce020"), rng.random(tree.count)[:, None] ** 1.6)
    flies = np.stack([rng.uniform(0, W, 230), rng.uniform(3, 15, 230)], 1)
    fph, fr = rng.random(230) * TAU, rng.random(230)
    skies = [(0, "0a1038", "c04858"), (45, "2c50a0", "ffa050"), (95, "0850d8", "40a8f8"), (150, "0850d8", "40a8f8"), (195, "503090", "ff7020"),
             (225, "1c1450", "b02858"), (255, "050824", "141850"), (382, "050824", "141850")]
    raw = []
    for f in range(n):
        keys = [s[0] for s in skies]
        top = np.array([np.interp(f, keys, [c(s[1])[i] for s in skies]) for i in range(3)])
        low = np.array([np.interp(f, keys, [c(s[2])[i] for s in skies]) for i in range(3)])
        img = gradient([(0, top), (11, low)]) * 0.5
        night = float(smooth(215, 255, f))
        if night > 0:
            stars(img, 77, 34, f / n, rows=10, k=0.9 * night)
        u = (f - 8) / 222  # the sun's whole journey, right to left
        sx, sy = 60 - 54 * u, 12.5 - 10.5 * math.sin(math.pi * np.clip(u, 0, 1)) + 12 * max(0, u - 1) * 2
        low_sun = 1 - math.sin(math.pi * np.clip(u, 0, 1))
        tone = mix(c("fff0a0"), c("ff6a10"), low_sun ** 1.5)
        if -0.1 < u < 1.15:
            d, ang = np.hypot(XX - sx, YY - sy), np.arctan2(YY - sy, XX - sx)
            img += ((0.65 + 0.35 * np.sin(ang * 14 + f * 0.06)) * np.exp(-d / (5 + 5 * low_sun)))[..., None] * tone * 1.1
            paint(img, disc(sx, sy, 2.8), tone * 2.6)
        # the sea
        sea = np.clip(YY - 10.5, 0, 1) * np.clip((XX - 24) / 3, 0, 1)
        water = mix(low, c("0848a0"), 0.65) * 0.42
        ripple = 0.75 + 0.25 * np.sin(XX * 0.9 + YY * 2.3 + f * 0.16) * np.sin(XX * 0.31 - f * 0.07)
        paint(img, sea, water * ripple[..., None])
        road = np.exp(-((XX - sx) / (1.8 + np.maximum(YY - 10, 0) * 0.9)) ** 2) * (np.sin(XX * 2.1 + YY * 3 + f * 0.6) > -0.1) * sea
        img += road[..., None] * tone * 1.3 * (1 - night) * float(smooth(-0.1, 0.1, u))
        bx = 70 - 0.16 * f  # a sailing boat
        lum = 1 - 0.7 * night
        for j, wdt in enumerate((0.6, 1.4, 2.2, 3)):
            paint(img, box(bx, 6 + j, bx + wdt, 7 + j), c("ffffff") * 0.9 * lum)
        paint(img, box(bx - 2, 10, bx + 4, 11), c("e03018") * 0.8 * lum)
        _dolphin(img, (f - 78) / 34, 44, -13, 11.5)
        _dolphin(img, (f - 88) / 34, 47, -13, 11.8)
        _dolphin(img, (f - 148) / 34, 30, 14, 11.5)
        ground = hill(13.2) * np.clip((33 - XX) / 8 + (YY - 12.5) * 1.2, 0, 1)
        light = 0.22 + 0.55 * (1 - night) * (1 - 0.5 * low_sun)
        paint(img, ground, mix(c("48a818"), c("e8c070"), np.clip((XX - 22) / 9, 0, 1)[..., None]) * light)
        tree.trunk(img, light * 1.3)
        warm = mix(np.ones(3), np.array([1.5, 0.8, 0.5]), low_sun * (1 - night))
        tree.leaves(img, tree.at(f), green * tree.shade[:, None] * warm * (light * 1.55), 1.0)
        if f > 150:
            for k in range(2):
                q = f - 160 - k * 7
                if 0 < q < 90:
                    _bird(img, f + k * 4, 68 - q * 0.8, 3 + k * 2 + math.sin(q * 0.08), c("ffffff") * 0.8, 0.25)
        drift = flies + np.stack([2.5 * np.sin(f * 0.045 + fph), 1.4 * np.sin(f * 0.07 + fph * 2)], 1)
        if night > 0:
            lit = fr < 0.22
            blink = np.clip(np.sin(f * 0.16 + fph * 3), 0, 1) ** 2
            points(img, drift[lit, 0], drift[lit, 1], c("d0ff30"), 1.7 * blink[lit] * night * (1 - float(smooth(262, 290, f))))
        gather(img, f, "SUMMER", drift, c("ffe040"), 252, 300, 344, 374, c("fff090") * 1.35, c("ff6000"), seed=4)
        raw.append(img)
    return [grade(i) for i in _loop(raw)], ms


def autumn():
    """Green burns into gold and red; a gust takes everything and writes the word."""
    n, ms = 382, 50
    tree, rng = Tree(), np.random.default_rng(7)
    green = mix(c("2c8c14"), c("80b820"), rng.random(tree.count)[:, None])
    hues = np.array([(c("ff9c00"), c("ff5000"), c("e01808"), c("ffc810"))[i] for i in rng.integers(4, size=tree.count)])
    far = [(x, rng.integers(0, 2), hues[i]) for i, x in enumerate((30, 35, 41, 46, 52, 57, 62))]
    mist = Noise(9, 16, 4)
    litter = [(rng.uniform(0, W), 12.6 + rng.random() * 2.6, hues[i]) for i in range(80)]
    raw = []
    for f in range(n):
        turn = float(smooth(20, 150, f))
        img = mix(gradient([(0, c("3070b8")), (13, c("c8d8d8"))]), gradient([(0, c("402858")), (7, c("d86830")), (13, c("ffc060"))]), turn) * 0.34
        d = np.hypot(XX - 50, YY - 8.5 - 2 * turn)
        img += np.exp(-d / 7)[..., None] * c("ffb050") * 0.75
        paint(img, disc(50, 8.5 + 2 * turn, 2.5), c("ffd080") * 1.9)
        for k in range(9):  # wild geese
            row = (k + 1) // 2 * (1 if k % 2 else -1)
            x, y = -18 + f * 0.48 - abs(row) * 2.6, 3.4 + row * 0.75 + 0.5 * math.sin(f * 0.05)
            _bird_small = math.sin(f * 0.45 + k)
            dot(img, x, y, c("180c18"), 1)
            for s in (-1, 1):
                dot(img, x + s * 0.4 - 0.4, y + s * 0.6 * _bird_small, c("180c18"), 0.8)
            xi, yi = round(x), round(y)
            if 0 <= xi < W and 0 <= yi < H:
                img[yi, xi] *= 0.15
        for x, size, hue in far:  # woods on the other side
            col = mix(c("2c8c14"), hue, float(smooth(30, 130, f - (x - 30) * 1.2))) * 0.34
            paint(img, disc(x, 11, 2.0 + size), col)
            paint(img, disc(x - 0.7, 10, 1.1 + size * 0.5) * 0.6, col * 1.7)
        ground = hill()
        paint(img, ground, mix(c("58a020"), c("a06818"), turn) * 0.42)
        fall = float(smooth(120, 230, f))
        for i, (x, y, hue) in enumerate(litter):
            if i < fall * 80 and ground[min(15, int(y)), int(x)] > 0.3:
                img[min(15, int(y)), int(x)] = hue * (0.45 + 0.2 * math.sin(f * 0.1 + i))
        tree.trunk(img, 0.75)
        wave = np.clip((f - 25 - (tree.leaf[:, 0] - 6) * 2.2 - tree.rank * 40) / 34, 0, 1)[:, None]
        color = mix(green, hues, wave)
        gust = float(smooth(185, 215, f))
        pos = tree.at(f, 1 + 2.5 * gust)
        gone = smooth(195, 250, f - tree.rank * 45)
        tree.leaves(img, pos, color * tree.shade[:, None] * 0.95, 1 - gone)
        for i in range(0, tree.count, 4):  # a few leave early, rocking as they fall
            a = (f - 70 - tree.rank[i] * 120) / 60
            if 0 < a < 1:
                dot(img, pos[i, 0] + 6 * a + 2.2 * math.sin(a * 9 + i), pos[i, 1] + (14 - pos[i, 1]) * a, hues[i], 1.3)
        fog = mist(XX / 6 + f * 0.03, YY / 3) * np.exp(-((YY - 12) / 2) ** 2)
        img += fog[..., None] * c("ffd8a0") * 0.16
        if 200 < f < 290:  # the gust itself
            for k in range(5):
                x = (f - 200) * 2.6 - k * 13
                for s in range(8):
                    dot(img, x - s, 2 + k * 2.8 + 0.8 * math.sin((x - s) * 0.3 + k), c("fff0d0"), 0.35 * (1 - s / 8))
        gather(img, f, "AUTUMN", pos, hues, 205, 266, 340, 372, c("ffc830") * 1.25, c("e02000") * 0.95, seed=5, swirl=9)
        raw.append(img)
    return [grade(i) for i in _loop(raw)], ms


FOX = [["........o.o", "wo......ooo", "ooo.oooooow", ".ooooooooo.", "...o.o.o.o."],
       ["........o.o", "wo......ooo", "ooo.oooooow", ".ooooooooo.", "..o..oo..o."]]


def winter():
    """The last leaf lets go; snow, moon, a fox, and the cold writes on the window."""
    n, ms = 382, 50
    tree, rng = Tree(), np.random.default_rng(8)
    snow, storm = Snow(9, 40, n * ms / 1000), Snow(10, 46, n * ms / 1000, wind=5)
    frost = np.full((H, W), 1e9)  # when each pixel of the window freezes
    for _ in range(26):  # feathers of ice growing from the edges
        x, y = rng.uniform(0, W), float(rng.choice([-0.5, 15.5]))
        ang, at = math.atan2(7.5 - y, rng.uniform(-14, 14)), rng.uniform(0, 14)
        for s in range(int(rng.uniform(6, 13))):
            for side, reach in ((0, 1), (1, 3.2 - s * 0.2), (-1, 3.2 - s * 0.2)):
                for q in range(max(1, int(reach * 1.5))):
                    a2 = ang + side * 1.0
                    px, py = x + math.cos(a2) * q * 0.7, y + math.sin(a2) * q * 0.7
                    xi, yi = round(px), round(py)
                    if 0 <= xi < W and 0 <= yi < H:
                        frost[yi, xi] = min(frost[yi, xi], at + s * 2.4 + q * 1.2)
            x, y = x + math.cos(ang) * 0.9, y + math.sin(ang) * 0.9
    glint = rng.random((H, W)) * TAU
    flakes = np.stack([rng.uniform(-4, W + 4, 260), rng.uniform(-14, 4, 260)], 1)
    raw = []
    for f in range(n):
        cold = float(smooth(20, 95, f))
        img = mix(gradient([(0, c("302850")), (9, c("b05840")), (13, c("e09050"))]) * 0.32, gradient([(0, c("040a28")), (13, c("203c80"))]) * 0.52, cold)
        stars(img, 55, 30, f / n, rows=9, k=0.8 * cold)
        my = 16 - 11.5 * float(smooth(50, 150, f))
        d = np.hypot(XX - 48, YY - my)
        img += np.exp(-np.maximum(d - 3, 0) / 4)[..., None] * c("a0c0ff") * 0.34 * cold
        paint(img, disc(48, my, 3.2), c("e8f0ff") * 1.05)
        paint(img, disc(47, my - 0.8, 0.8) * 0.4 + disc(49.4, my + 1, 0.6) * 0.4, c("7088b8") * 0.7)
        white = float(smooth(75, 150, f))
        back = np.clip(YY - (11.6 + 1.1 * np.sin(XX / 7 + 2))[:] + 0.5, 0, 1)
        paint(img, back, mix(c("402818") * 0.3, c("6080c8") * 0.34, white))
        for x, s in ((31, 1), (37, 0), (58, 1), (62, 0)):
            fir(img, x, 13, s, 0.16 + 0.22 * white)
        ground = hill()
        paint(img, ground, mix(c("604020") * 0.4, c("c0d4ff") * (0.55 + 0.03 * np.sin(XX / 4)[..., None]), white))
        tree.trunk(img, 0.62, snow=white)
        # seven leaves hold on; the last one takes its time
        for k in range(7):
            p = tree.leaf[k * 11]
            drop = 18 + k * 7 if k < 6 else 84
            a = np.clip((f - drop) / (34 if k < 6 else 62), 0, 1)
            if a < 1:
                x = p[0] + (3.2 if k < 6 else 4.5) * math.sin(a * 11) * (a > 0) + 9 * a
                dot(img, x, p[1] + (13.4 - p[1]) * a, c("ff4808"), 1.9)
                if k == 6:
                    glow(img, x, p[1] + (13.4 - p[1]) * a, 2.2, c("ff7020"), 0.35)
        fall = float(smooth(78, 130, f))
        if fall > 0:
            snow.draw(img, f / n, 0.9 * fall)
        if 130 <= f < 245:  # the fox, and its track
            x = -13 + (f - 130) * 0.72
            for s in range(0, int(x + 8), 4):
                if 0 <= s < W:
                    img[14 + (s // 4) % 2, s] *= 0.5
            sprite(img, FOX[(f // 4) % 2], x, 9 - (1 if f % 16 < 4 else 0), {"o": c("ff6a08") * 0.95, "w": c("ffffff") * 0.9})
        windy = float(smooth(200, 230, f) * (1 - smooth(250, 275, f)))
        if windy > 0:
            storm.draw(img, f / n, windy)
        ice = np.clip((f - 208 - frost * 1.3) / 8, 0, 1) * (1 - smooth(338, 366, f)) * (1 - 0.35 * float(smooth(255, 275, f)))
        img *= (1 - 0.45 * ice)[..., None]
        img += (ice * (0.30 + 0.16 * np.sin(glint + f * 0.12)))[..., None] * c("a8d0ff")
        img += (ice * (np.sin(glint * 7 + f * 0.21) > 0.985))[..., None] * c("ffffff") * 2.5
        gather(img, f, "WINTER", flakes, c("d8e8ff"), 222, 272, 340, 372, c("f0f8ff") * 1.6, c("1070ff") * 1.1, seed=6)
        raw.append(img)
    return [grade(i) for i in _loop(raw)], ms


FILMS = {"spring": spring, "summer": summer, "autumn": autumn, "winter": winter}
