"""Halloween films. More mischief than terror: children live here."""
from __future__ import annotations

from titles import *

ORANGE, SLIME, VIOLET, BONE = c("ff6a00"), c("50ff10"), c("8020ff"), c("f0ecd8")
BAT = [["#...#", "##.##", ".###.", "..#.."], [".....", ".###.", "#####", "#.#.#"]]
WITCH = ["....kk.......", "...kkk.......", "..kkkkk......", "...gg........", "..kkkk.......", ".kkkkk.....yy", "bbbbbbbbbbbyyy", "...kk......yy"]
MANOR = [  # k wall, r roof, w window, d door
    "......r.............", "......r......r......", ".....rrr....rrr.....", "....rrrrr..rrrrr....", "....kkkkk...kkk.....",
    "....kwkwk.rrkwkrr...", "....kkkkkrrrkkkrrrr.", "..rrkkkkkkkkkkkkkkk.", ".rrrkwkwkkwkkwkkwkk.", "rrrrkkkkkkkkkkkkkkk.", "..kkkwkwkkkddkkwkk..", "..kkkkkkkkkddkkkkk.."]


def _bat(img, x, y, f, color=c("08040c"), k=1.0) -> None:
    for j, row in enumerate(BAT[(int(f) // 3) % 2]):
        for i, ch in enumerate(row):
            xx, yy = round(x) + i, round(y) + j
            if ch == "#" and 0 <= xx < W and 0 <= yy < H:
                img[yy, xx] = mix(img[yy, xx], color, k)


def _ghost(img, x, y, f, k=1.0, size=1.0, mood="o") -> None:
    """A sheet with eyes; k is how solid it is."""
    r = 2.6 * size
    body = np.maximum(disc(x, y, r), box(x - r - 0.3, y, x + r + 0.3, y + 3.4 * size))
    hem = y + 3.0 * size + 0.9 * np.sin(XX * 2.2 + f * 0.35)
    body = body * np.clip(hem + 0.8 - YY, 0, 1)
    img += halo(body, 1.8)[..., None] * c("80a0ff") * 0.20 * k
    paint(img, body * 0.92 * k, c("dce8ff") * (1.05 - 0.05 * np.abs(XX - x + 1))[..., None])
    for side in (-1, 1):
        paint(img, box(x + side * size * 1.1 - 0.5, y - 0.8, x + side * size * 1.1 + 0.5, y + 0.6 * size) * k, c("080818"))
    if mood == "o":
        paint(img, box(x - 0.5, y + 1.4, x + 0.5, y + 2.6) * k, c("201030"))


def _storm(f: float, strikes) -> float:
    """Light of the lightning at frame f."""
    return sum(math.exp(-(f - s) / 3) + 0.7 * math.exp(-max(0, f - s - 5) / 4) * (f >= s + 5) for s in strikes if f >= s)


def _bolt(img, f, at, x0, seed) -> None:
    if not at <= f < at + 7:
        return
    rng = np.random.default_rng(seed)
    x, y = x0, 0.0
    while y < 11:
        nx, ny = x + rng.uniform(-2.6, 2.6), y + rng.uniform(1.2, 2.4)
        line(img, x, y, nx, ny, c("d0d8ff"), 4 * (1 - (f - at) / 7))
        x, y = nx, ny


def manor():
    """A storm over the old house; the windows light up one by one; a witch crosses the moon."""
    n, ms = 360, 50
    strikes = (58, 150, 238)
    rng = np.random.default_rng(13)
    bats = [(rng.uniform(150, 200), rng.uniform(-1, 1), rng.uniform(0.5, 1.1), rng.random() * TAU) for _ in range(11)]
    panes = [(5, 5), (7, 5), (13, 5), (5, 8), (7, 8), (10, 8), (13, 8), (16, 8), (5, 10), (7, 10), (15, 10)]
    cloud = Noise(3, 16, 8)
    title = spelling("HAllOWEEN", 3, 1)
    frames = []
    hx, hy = 40, 2
    for f in range(n):
        flash = min(1.4, _storm(f, strikes))
        img = gradient([(0, c("0c0420")), (9, c("3a1048")), (13, c("a04010"))]) * 0.42
        img += c("8090ff") * 0.45 * flash
        d = np.hypot(XX - 18, YY - 6)
        img += np.exp(-np.maximum(d - 5, 0) / 4)[..., None] * c("ffa030") * 0.30
        paint(img, disc(18, 6, 5.2), c("ffc860") * 1.0)
        for cx, cy, r in ((16, 4, 1.2), (20.5, 7.5, 1.5), (17, 9, 0.8)):
            paint(img, disc(cx, cy, r) * 0.35, c("d08020") * 0.6)
        veil = np.clip(cloud(XX / 7 + f * 0.05, YY / 3 + 1) * 1.8 - 0.9, 0, 1) * 0.75
        paint(img, veil, c("180c28") * 0.5 + c("8090ff") * 0.3 * flash)
        _bolt(img, f, strikes[0], 33, 1)
        _bolt(img, f, strikes[1], 8, 2)
        _bolt(img, f, strikes[2], 36, 5)
        u = (f - 78) / 66  # the witch
        if -0.2 < u < 1.2:
            sprite(img, WITCH, 64 - 84 * u, 2 + 2.5 * math.sin(u * 7), {"k": c("08040c"), "g": c("30a020") * 0.6, "b": c("201008"), "y": c("503008")}, flip=True)
        hill = 13.2 - 1.8 * np.exp(-((XX - 50) / 13) ** 2) + 0.4 * np.sin(XX / 3)
        paint(img, np.clip(YY - hill + 0.5, 0, 1), c("0c0614") + c("6070b0") * 0.25 * flash)
        wall, roof = c("3a2060") * 0.55 + c("7080d0") * 0.4 * flash, c("701838") * 0.45 + c("7080d0") * 0.2 * flash
        sprite(img, MANOR, hx, hy, {"k": wall, "r": roof, "w": c("020104"), "d": c("020104")})
        for i, (x, y) in enumerate(panes):
            on = f > 30 + i * 13 and (f * 7 + i * 31) % 97 > 6
            if on:
                img[hy + y, hx + x] = c("ffa010") * (1.6 + 0.5 * math.sin(f * 0.5 + i * 2))
                glow(img, hx + x, hy + y, 1.6, c("ff7000"), 0.12)
        for x in (3, 8, 30, 35):  # graves and a dead tree
            paint(img, box(x, 12, x + 2, 15), c("303048") * 0.5 + c("8090d0") * 0.35 * flash)
        for (x0, y0), (x1, y1) in (((26, 14), (26, 7)), ((26, 10), (22, 7)), ((26, 9), (30, 5)), ((23, 8), (22, 5)), ((28, 7), (31, 8))):
            m = np.zeros((H, W, 3))
            line(m, x0, y0, x1, y1, np.ones(3), 1.3)
            paint(img, np.clip(m[..., 0], 0, 1), c("06030a"))
        for k, (at, gx) in enumerate(((165, 9), (185, 34))):  # ghosts leave the graves
            a = (f - at) / 70
            if 0 < a < 1:
                _ghost(img, gx + 2 * math.sin(a * 9 + k), 13 - 13 * a, f, math.sin(math.pi * a) * 0.9, 0.8)
        for at, vx, v, ph in bats:
            a = (f - at) / 62
            if 0 < a < 1:
                _bat(img, 48 + vx * 70 * a - 2, 7 - 5 * a * v + 3 * math.sin(ph + a * 9), f + ph * 4)
        show = float(smooth(238, 246, f) * (1 - smooth(n - 22, n - 4, f)))
        if show > 0:
            img *= 1 - 0.95 * show
            drip = np.zeros((H, W))
            for x in range(W):  # the letters melt
                col = np.nonzero(title[:, x] > 0.5)[0]
                if len(col) and (x * 37) % 5 < 2:
                    long = min(4.0, max(0.0, (f - 262 - (x * 13) % 30) * 0.07))
                    drip[:, x] = np.clip(np.minimum(YY[:, x] + 1, col[-1] + 1 + long) - np.maximum(YY[:, x], col[-1] + 1), 0, 1)
            ink = np.clip(title + drip, 0, 1)
            img *= (1 - 0.9 * halo(ink, 1.0) * show)[..., None]
            metal(img, ink, (f - 240) * 1.5 % 120 - 14, c("ffc020") * 1.5, c("ff3000") * 1.1, show * (0.8 + 0.2 * math.sin(f * 0.9) * (f % 37 < 8)), 0.02)
        frames.append(grade(img, exposure=float(smooth(0, 8, f) * (1 - smooth(n - 8, n - 1, f)))))
    return frames, ms


def _face(cx, mood: str, f: float, talk: float) -> np.ndarray:
    """Holes carved in a pumpkin, as a mask."""
    m = np.zeros((H, W))
    ex, top = 3.6, 4.4
    for side in (-1, 1):
        x = cx + side * ex
        if mood == "wink" and side == 1:
            m = np.maximum(m, box(x - 1.6, top + 1.2, x + 1.6, top + 2.1))
        elif mood == "wow":
            m = np.maximum(m, disc(x, top + 1.2, 1.5))
        else:  # triangles, slanting inwards when angry
            for j in range(3):
                half = 0.4 + j * 0.62
                off = side * (2 - j) * (0.5 if mood == "evil" else 0)
                m = np.maximum(m, box(x - half + off, top + j, x + half + off, top + j + 1))
    m = np.maximum(m, box(cx - 0.5, 7.8, cx + 0.5, 8.7))
    if mood == "wow":
        return np.maximum(m, disc(cx, 11.6, 1.3 + 0.7 * talk))
    for i in range(-5, 6):  # a toothy grin
        bend = 0.07 * i * i
        tooth = i in (-2, 2)
        high = 1.2 + 1.3 * talk
        m = np.maximum(m, box(cx + i - 0.5, 11.2 - bend + (0.9 if tooth else 0), cx + i + 0.5, 11.2 - bend + high))
    return m


def pumpkins():
    """Three lanterns light up, sing, argue; the middle one has the last word."""
    n, ms = 340, 50
    cs = (10, 32, 54)
    rng = np.random.default_rng(31)
    embers = [(rng.uniform(0, n), rng.uniform(0, W), rng.uniform(-3, 3), rng.uniform(30, 60)) for _ in range(90)]
    boo = spelling("BOO!", 3.5, 3)
    frames = []
    for f in range(n):
        img = gradient([(0, c("08031a")), (15, c("2a0a30"))]) * 0.45
        stars(img, 14, 18, f / n, rows=9, k=0.5)
        for i, cx in enumerate(cs):
            lit = float(smooth(14 + i * 14, 20 + i * 14, f))
            if f < 24 + i * 14:
                lit *= 1 if (f * 5 + i) % 3 else 0.3
            flicker = lit * (0.85 + 0.15 * math.sin(f * 0.9 + i * 2) + 0.08 * math.sin(f * 2.3 + i))
            turn = (f - 62) // 12
            sing = f >= 62 and f < 200 and (turn % 4 == i or turn % 4 == 3)
            talk = abs(math.sin((f - 62) * 0.5)) if sing else 0.12
            bounce = -1.2 * abs(math.sin((f - 62) * math.pi / 12)) * (1 if sing else 0.25) if 62 <= f < 200 else 0
            mood = ("grin", "evil", "wink")[i] if turn % 8 < 6 else "wow"
            if 200 <= f < 228:
                mood, talk = ("wow", "evil", "wow")[i], 0.3
            hush = float(smooth(204, 222, f)) if i != 1 else 0  # the others go dark
            flicker *= 1 - 0.85 * hush
            y0 = 9.2 + bounce
            out = np.hypot((XX - cx) / 9.0, (YY - y0) / 6.2)
            body = np.clip((1 - out) * 6, 0, 1)
            ribs = 0.72 + 0.28 * np.cos((XX - cx) * 1.45)
            shade = np.clip(1.15 - out * 0.75, 0.2, 1)
            if i == 1 and f >= 222:
                continue
            glow(img, cx, y0, 11, ORANGE, 0.07 * flicker)
            paint(img, body, c("ff5a00") * (ribs * shade)[..., None] * (0.16 + 0.80 * flicker))
            paint(img, box(cx - 1, y0 - 7.6, cx + 1, y0 - 5.4), c("207010") * (0.3 + 0.3 * flicker))
            hole = np.roll(_face(cx, mood, f, talk), round(bounce), axis=0) * body
            paint(img, hole, mix(c("ffd040") * 2.6, c("ff8000") * 1.8, np.clip((YY - 4) / 10, 0, 1)[..., None]) * flicker + c("040104"))
        if f >= 222:  # it grows and swallows the screen
            q = np.clip((f - 222) / 30, 0, 1)
            z = 1 + 5.5 * q ** 2.2
            lit = 1.0
            if f < 254:
                px, py = (XX - 32) / z + 32, (YY - 10 - 1.5 * q) / z + 10.5
                out = np.hypot((px - 32) / 9.0, (py - 9.2) / 6.2)
                body = np.clip((1 - out) * 6 * z, 0, 1)
                glow(img, 32, 9, 14 + 20 * q, ORANGE, 0.3)
                paint(img, body, c("ff5a00") * ((0.72 + 0.28 * np.cos((px - 32) * 1.45)) * np.clip(1.15 - out * 0.75, 0.2, 1))[..., None] * 0.6)
                src = _face(32, "evil", f, 0.3 + 0.9 * q)
                xi, yi = np.clip(np.round(px).astype(int), 0, W - 1), np.clip(np.round(py).astype(int), 0, H - 1)
                paint(img, src[yi, xi] * body, mix(c("ffd040") * 2.6, c("ff8000") * 1.8, 0.4))
            img += c("ffa020") * 1.6 * float(smooth(244, 254, f)) * (1 - float(smooth(254, 264, f)))
            if f >= 254:
                img = canvas(c("180400") * 0.4)
                glow(img, 32, 8, 24, ORANGE, 0.35 + 0.1 * math.sin(f * 0.7))
                k = float(smooth(254, 258, f) * (1 - smooth(316, 334, f)))
                jolt = round(1.6 * math.exp(-(f - 254) / 9) * math.sin(f * 2.6))
                m = np.roll(boo, jolt, axis=1)
                img += halo(m, 2.6)[..., None] * ORANGE * 0.6 * k
                paint(img, m * k, mix(c("ffffff") * 2.0, c("ffb000") * 1.4, np.clip((YY - 3) / 9, 0, 1)[..., None]))
                for side in (-1, 1):
                    for b in range(3):
                        _bat(img, 30 + side * (14 + (f - 254) * 0.35 + b * 5), 3 + b * 4 + math.sin(f * 0.2 + b), f + b * 2, ORANGE * 0.25, k)
        for born, x, vx, life in embers:
            a = (f - born) / life
            if 0 < a < 1:
                dot(img, x + vx * a + math.sin(a * 9 + x), 15 - 14 * a, c("ff7010"), 0.7 * (1 - a))
        frames.append(grade(img, exposure=float(1 - smooth(n - 8, n, f))))
    return frames, ms


def eyes():
    """Total darkness. Not quite empty."""
    n, ms = 330, 50
    pairs = [  # x, y, gap, size, colour, opens, shape
        (12, 5, 3, 1.1, c("ffd000"), 12, "cat"), (48, 10, 4, 1.4, c("ff2010"), 30, "slit"), (30, 4, 2.6, 0.9, c("40ff60"), 46, "dot"),
        (21, 12, 3, 1.1, c("c040ff"), 58, "dot"), (57, 4, 3, 1.0, c("30c0ff"), 68, "cat"), (38, 12, 2.4, 0.8, c("ffffff"), 76, "dot"),
        (5, 12, 2.4, 0.8, c("ff8000"), 82, "slit"), (40, 7, 2.4, 0.8, c("ffe080"), 88, "dot")]
    strike, big = 128, 206
    frames = []
    for f in range(n):
        img = canvas(c("05030c") * 0.5)
        flash = min(1.3, _storm(f, (strike, strike + 22))) if f < 196 else 0
        if flash > 0.03:  # the lightning shows who they are
            img += gradient([(0, c("5060d0")), (15, c("201850"))]) * flash * 0.8
            black = c("04020a")
            for j, row in enumerate(["#..#....", "####....", "####....", ".####..#", ".######.", ".####.#.", ".#.##..."]):  # cat
                for i, ch in enumerate(row):
                    if ch == "#":
                        img[3 + j, 10 + i] = black
            paint(img, np.maximum(box(44, 5, 53, 16), box(41, 13, 56, 16)), c("105020") * flash * 0.5 + black)  # the big one
            paint(img, box(44, 4, 53, 7), black)
            for x in (43, 53):
                paint(img, box(x, 11, x + 1, 12), c("a0a0a0") * flash)
            _ghost(img, 31, 5, f, 0.8 * min(1, flash), 0.9, "")
            for x in (21, 22, 23):
                paint(img, disc(22, 13, 3.2), black)
            _bat(img, 55, 3, 0, black)
            for k in range(3):
                line(img, 60 + k, 0, 60 + k, 3, c("a0a0c0"), 0.2 * flash)
        for i, (x, y, gap, size, color, at, shape) in enumerate(pairs):
            if f >= 186 + i % 3 * 3:
                continue
            age = f - at
            if age < 0:
                continue
            blink = min(1, age / 4) * (0.08 if (age * 3 + i * 41) % 130 < 9 else 1)
            if f > 182:
                blink *= max(0.05, 1 - (f - 182) / 6)
            look = round(1.0 * math.sin(f * 0.05 + i * 2))
            for side in (-1, 1):
                ex, ey = x + side * (gap / 1.5 + 0.6), y + 0.5
                lid = np.clip(size * blink + 0.5 - np.abs(YY - ey), 0, 1) * np.clip(size + 0.6 - np.abs(XX - ex), 0, 1)
                glow(img, ex, ey, 1.8, color, 0.22 * blink)
                paint(img, lid, color * 2.0)
                if size >= 1 and blink > 0.5:
                    paint(img, (box(ex + look * 0.6 - 0.5, ey - 1, ex + look * 0.6 + 0.5, ey + 2) if shape != "dot"
                                else disc(ex + look * 0.5, ey, 0.4)) * lid, c("050208"))
        if f >= big:  # one enormous eye opens
            o = float(smooth(big, big + 26, f)) * (1 - float(smooth(n - 26, n - 8, f)))
            if 262 <= f < 270:
                o *= abs(f - 266) / 4
            lx = 9 * float(smooth(236, 244, f)) - 18 * float(smooth(250, 259, f)) + 9 * float(smooth(272, 280, f))
            half = 7.6 * o * np.sqrt(np.clip(1 - ((XX - 31.5) / 29) ** 2, 0, 1))
            shape = np.clip(half + 0.5 - np.abs(YY - 7.5), 0, 1)
            img += halo(shape, 2.5)[..., None] * c("ff3000") * 0.25
            d, ang = np.hypot((XX - 31.5 - lx), (YY - 7.5) * 1.0), np.arctan2(YY - 7.5, XX - 31.5 - lx)
            white = mix(c("ffe0a0") * 0.8, c("c02000") * 0.6, np.clip(np.abs(XX - 31.5) / 30, 0, 1)[..., None] ** 1.5)
            veins = (np.sin(ang * 9 + np.sin(d * 0.8) * 1.2) > 0.93) * np.clip((d - 9) / 8, 0, 1)
            ball = mix(white, c("d00000") * 0.7, (veins * 0.8)[..., None])
            iris = np.clip(7.6 - d, 0, 1)[..., None]
            fire = mix(c("ffe000") * 1.8, c("ff2000") * 1.2, np.clip(d / 7.5 + 0.22 * np.sin(ang * 11 + f * 0.12), 0, 1)[..., None])
            ball = mix(ball, fire, iris)
            slit = np.clip((1.5 + 0.5 * math.sin(f * 0.2)) * np.sqrt(np.clip(1 - ((YY - 7.5) / 7.4) ** 2, 0, 1)) + 0.4 - np.abs(XX - 31.5 - lx), 0, 1)
            ball = mix(ball, c("050104"), slit[..., None])
            paint(img, shape, ball)
            dot(img, 29 + lx, 4, c("ffffff"), 2.2 * (o > 0.7))
        frames.append(grade(img))
    return frames, ms


def potion():
    """The cauldron boils over; slime spells the rule of the evening."""
    n, ms = 350, 50
    rng = np.random.default_rng(9)
    runs = rng.uniform(0.6, 1.3, W)
    runs = np.convolve(np.r_[runs, runs, runs], np.ones(3) / 3, "same")[W:2 * W]
    bubbles = [(rng.uniform(0, 118), rng.uniform(22, 42), rng.uniform(0.8, 2.1), rng.uniform(14, 26)) for _ in range(44)]
    sweets = [(rng.uniform(0, W), rng.uniform(0, 1), i % 5, rng.uniform(0.8, 1.3)) for i in range(26)]
    words = [(spelling("TRICK"), 162, 208), (spelling("OR"), 212, 234), (spelling("TREAT!"), 238, 306)]
    wave = Noise(15, 12, 8)
    frames = []
    for f in range(n):
        img = gradient([(0, c("0c0418")), (15, c("200a34"))]) * 0.5
        cover = float(smooth(100, 150, f))
        sip = float(smooth(312, 342, f))
        boil = float(smooth(10, 90, f))
        for k in range(5):  # shelves of jars
            x = 4 + k * 13
            if abs(x - 31) > 14:
                paint(img, box(x, 4, x + 4, 8), (c("ff4000"), VIOLET, c("00a0ff"), SLIME, c("ff20a0"))[k] * (0.16 + 0.05 * math.sin(f * 0.1 + k)))
                paint(img, box(x - 2, 8, x + 6, 9), c("402010") * 0.4)
        for s in range(14):  # the fire
            h = 1.5 + 1.8 * abs(math.sin(f * 0.5 + s * 1.9))
            paint(img, box(24 + s * 1.2, 16 - h, 25 + s * 1.2, 16), mix(c("ffc020"), c("ff3000"), s % 3 / 2) * 1.5)
        glow(img, 32, 15, 13, c("ff5000"), 0.20)
        for j, half in enumerate((9.5, 9.0, 10, 10.5, 10.5, 10, 8.5, 6)):
            y = 7 + j
            lum = (0.10 + 0.14 * np.exp(-((XX - 27) / 3.0) ** 2) + 0.05 * boil)[..., None]
            paint(img, box(32 - half, y, 32 + half, y + 1), c("8090b0") * lum + c("ff4000") * 0.02 * j)
        paint(img, box(23.5, 6.2, 40.5, 7.4), SLIME * (0.7 + 0.5 * boil))
        glow(img, 32, 5, 10, SLIME, 0.30 * boil)
        for at, x, r, life in bubbles:
            a = (f - at) / life
            if 0 < a < 1:
                y = 6.5 - 8 * a * a * boil
                ring = np.clip(r * min(1, a * 3) + 0.5 - np.hypot(XX - x - math.sin(a * 8), YY - y), 0, 1)
                paint(img, ring * 0.65, SLIME * 0.9)
                dot(img, x - 0.5 + -math.sin(a * 8) * -1, y - r * 0.4, c("ffffff"), 0.8)
        if cover > 0:  # slime runs down from the top, over everything
            edge = cover * 34 * runs - 4 + 1.2 * np.sin(XX[0] * 0.9) - sip * 0
            if sip > 0:
                upper = sip * 34 * runs[::-1] - 3
            m = np.clip(edge[None] - YY, 0, 1) * (np.clip(YY - upper[None], 0, 1) if sip > 0 else 1)
            tex = wave(XX / 5.3, YY / 3.2 - f * 0.05)
            paint(img, m, mix(c("107008"), c("60e018"), tex[..., None]) * 0.42)
            rim = np.clip(1 - np.abs(edge[None] - YY - 1), 0, 1)
            img += rim[..., None] * c("c0ff60") * 0.5 * (1 - sip)
            for x, o, kind, v in sweets:  # sweets swim in it
                y = ((o + f * 0.006 * v) % 1) * 22 - 3
                if f > 232 and m[int(np.clip(y, 0, 15)), int(x) % W] > 0.5:
                    col = (c("ff1030"), c("ffb000"), c("20a0ff"), c("ff40c0"), c("ffffff"))[kind]
                    paint(img, box(x, y, x + 2, y + 2) * float(smooth(232, 246, f)), col * 1.1)
                    dot(img, x - 1, y + 0.5, col, 0.7)
                    dot(img, x + 2, y + 0.5, col, 0.7)
        for w, (mask, a, b) in enumerate(words):
            k = float(smooth(a - 4, a + 6, f) * (1 - smooth(b - 4, b + 4, f)))
            if k > 0:
                wob = round(0.8 * math.sin(f * 0.16))
                mm = np.roll(mask, wob, axis=0)
                img *= (1 - 0.85 * halo(mm, 1.1) * k)[..., None]
                paint(img, mm * k, mix(c("ffffff") * 1.9, (ORANGE * 1.5, c("ffffff"), c("ff40c0") * 1.4)[w], np.clip((YY - 4) / 8, 0, 1)[..., None]))
        frames.append(grade(img, exposure=float(smooth(0, 6, f) * (1 - smooth(n - 6, n, f)))))
    return frames, ms


def _skeleton(img, x, f, ground, style, k=1.0, tint=BONE) -> None:
    """Dances on the beat: one beat is 10 frames."""
    b = f * math.pi / 10
    step = int(f // 40) % 4
    hop = -1.3 * abs(math.sin(b))
    sway = 0.9 * math.sin(b)
    hip, neck = (x + sway, ground - 4.2 + hop * 0.4), (x + sway * 0.4, ground - 8.2 + hop * 0.7)

    def bone(p, q, w=1.0):  # whole pixels: thin and crisp
        count = max(1, round(max(abs(q[0] - p[0]), abs(q[1] - p[1]))))
        for i in range(count + 1):
            xx, yy = round(mix(p[0], q[0], i / count)), round(mix(p[1], q[1], i / count))
            if 0 <= xx < W and 0 <= yy < H:
                img[yy, xx] = tint * 0.8 * w * k

    bone(hip, neck)
    for r in range(2):
        y = neck[1] + 1 + r * 2
        bone((neck[0] - 1.6, y), (neck[0] + 1.6, y), 0.7)
    for side in (-1, 1):
        kick = max(0, math.sin(b + (side > 0) * math.pi)) * 2
        knee = (hip[0] + side * (1.4 + 0.5 * kick), ground - 2 - kick * 0.6)
        bone(hip, knee)
        bone(knee, (hip[0] + side * (1.6 + kick), ground - kick * 0.7))
        if step == 0:
            a1, a2 = -0.9 + 0.5 * math.sin(b), -1.6 + 0.6 * math.sin(b)  # arms up
        elif step == 1:
            a1, a2 = 0.5, (0.9 if math.sin(b) * side > 0 else -1.5)  # robot
        elif step == 2:
            a1, a2 = 0.1 * math.sin(b), 0.6 * math.sin(b + side)  # wave
        else:
            a1, a2 = 0.9, -2.2 + 0.4 * math.sin(b * 2)  # hands on the skull
        elbow = (neck[0] + side * 2.4 * math.cos(a1), neck[1] + 0.8 + 2.4 * math.sin(a1))
        bone((neck[0], neck[1] + 0.8), elbow, 0.85)
        bone(elbow, (elbow[0] + side * 2.2 * math.cos(a2), elbow[1] + 2.2 * math.sin(a2)), 0.85)
    hx, hy = round(neck[0] - 2 + 0.6 * math.sin(b * 0.5 + style)), round(neck[1] - 4.2)
    jaw = math.sin(b) > 0
    for j, row in enumerate([".###.", "#o#o#", "#####", ".#.#."]):
        for i, ch in enumerate(row):
            xx, yy = hx + i, hy + j + (j == 3 and jaw)
            if 0 <= xx < W and 0 <= yy < H and ch != ".":
                img[yy, xx] = (tint * 1.2 if ch == "#" else (c("ff2000"), SLIME, VIOLET)[style % 3] * 1.8) * k


def skeletons():
    """Midnight in the graveyard: the dance floor is open."""
    n, ms = 320, 50
    xs = (12, 32, 52)
    frames = []
    for f in range(n):
        beat = math.exp(-(f % 10) / 4)
        rise = [float(smooth(20 + i * 12, 52 + i * 12, f) * (1 - smooth(276 + i * 5, 300 + i * 5, f))) for i in range(3)]
        go = float(smooth(84, 96, f) * (1 - smooth(268, 280, f)))
        img = gradient([(0, c("06041c")), (13, c("28104c"))]) * 0.5
        stars(img, 41, 20, f / n, rows=9, k=0.5)
        d = np.hypot(XX - 56, YY - 3)
        paint(img, disc(56, 3, 2.6), c("ffe0a0") * 0.8)
        img += np.exp(-np.maximum(d - 2.6, 0) / 3)[..., None] * c("ffb050") * 0.18
        for i in range(5):  # spotlights out of the ground
            a = 0.8 * math.sin(f * 0.07 + i * 1.7)
            x0 = 4 + i * 14
            cone = np.exp(-((XX - x0 - (15 - YY) * a) / (0.8 + (15 - YY) * 0.16)) ** 2) * np.clip((16 - YY) / 16, 0, 1) ** 0.4
            img += cone[..., None] * (SLIME, c("ff2080"), c("20a0ff"), ORANGE, VIOLET)[(i + f // 40) % 5] * go * (0.30 + 0.35 * beat)
        for i, x in enumerate((2, 21, 41, 60)):  # tombs nod on the beat
            top = 10.5 - 0.7 * beat * go * (i % 2 == (f // 10) % 2)
            paint(img, np.maximum(box(x, top + 1, x + 4, 15), box(x + 0.7, top, x + 3.3, top + 1)), c("5a6088") * 0.35)
            paint(img, box(x + 1, top + 2, x + 3, top + 2.8), c("10101c"))
        for i, x in enumerate(xs):
            if rise[i] > 0:
                part = canvas()
                _skeleton(part, x, f if 84 < f < 280 else 0, 14.5 + 13 * (1 - rise[i]), i)
                part[14:] = 0
                m = np.clip(part.max(axis=2) * 1.6, 0, 1)
                paint(img, m, np.minimum(part, 1.5) / np.maximum(m, 1e-3)[..., None] * m[..., None])
        for k in range(21):  # the floor
            on = (k * 5 + f // 10 * 7) % 4
            col = (SLIME, c("ff2080"), ORANGE, c("3060ff"))[on]
            paint(img, box(k * 3, 14, k * 3 + 3, 16), mix(c("140c20") * 0.5, col * (0.35 + 0.5 * beat), go))
        for i, x in enumerate(xs):  # earth flies while they climb out
            if 18 + i * 12 < f < 56 + i * 12:
                for s in range(7):
                    q = ((f * 0.07 + s * 0.31) % 1)
                    dot(img, x + (s - 3) * 1.8 * (0.5 + q), 14 - 7 * q + 8 * q * q, c("7a4a20"), 0.9 * (1 - q))
        for k in range(3):
            if go > 0:
                _bat(img, (f * 0.6 + k * 27) % 78 - 8, 1 + k + 1.5 * math.sin(f * 0.12 + k * 2), f + k * 2, c("08040c"))
        frames.append(grade(img, exposure=float(smooth(0, 6, f) * (1 - smooth(n - 6, n, f)))))
    return frames, ms


FILMS = {"manor": manor, "pumpkins": pumpkins, "eyes": eyes, "potion": potion, "skeletons": skeletons}
