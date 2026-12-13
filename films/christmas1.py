"""Christmas films, first reel: the sleigh, the express."""
from __future__ import annotations

from engine import *

SNOW_LIT = c("b8ccff")
GOLD = c("ffb428")

DEER = [  # 10 x 8, four steps of a gallop
    ["......n..n", ".......nn.", ".......bbb", "wbbbbbbbbN", ".bbbbbbb..", ".bb...bb..", "b.......b.", "..........."],
    ["......n..n", ".......nn.", ".......bbb", "wbbbbbbbbN", ".bbbbbbb..", "..b...b...", "..b....b..", "..........."],
    ["......n..n", ".......nn.", ".......bbb", "wbbbbbbbbN", ".bbbbbbb..", "...bbb....", "..b..b....", "..........."],
    ["......n..n", ".......nn.", ".......bbb", "wbbbbbbbbN", ".bbbbbbb..", "..b..b....", ".b....b...", "..........."],
]
SLEIGH = [
    "....RR......",
    "...RRRW.....",
    "..W.sss.....",
    ".GG.WWW.....",
    "GYGRRWRs...y",
    "rrrRRRRs..yr",
    "rrrrrrrrrrr.",
    ".rrrrrrrrr..",
    "y..y...y..y.",
    ".yyyyyyyyy..",
]
HOUSE_A = ["....w....c.", "...www...c.", "..wwwww..w.", ".wwwwwwwww.", "wwwwwwwwwww", ".hhhhhhhhh.", ".hLhhLhhLh.", ".hhhhhhhhh."]
HOUSE_B = [".....", "..w..", ".www.", "wwwww", "hhhhh", "hLhLh", "hhhhh"]
CHURCH = ["..y....", "..w....", ".www...", ".hhh...", ".hLhwww", ".hhwwww", ".hhhhhh", ".hLhLhL", ".hhhhhh"]


def santa_flight():
    """The sleigh crosses the whole night: forest, village, presents, the giant moon."""
    n, ms = 320, 50
    far_len, mid_len, near_len = 64 * 1, 64 * 3, 64 * 10  # each layer covers its length once per film
    ridge = Noise(4, 8, 1)
    hill = Noise(5, 24, 1)
    ground = Noise(6, 40, 1)
    rng = np.random.default_rng(77)
    firs = [(x + rng.integers(-2, 3), int(rng.integers(0, 3))) for x in list(range(4, 232, 13)) + list(range(430, 636, 12))]
    houses = [(250, HOUSE_A), (268, HOUSE_B), (283, CHURCH), (300, HOUSE_A), (318, HOUSE_B), (332, HOUSE_A),
              (351, HOUSE_B), (366, HOUSE_A), (386, CHURCH), (404, HOUSE_B)]
    chimneys = {250: 9, 300: 9, 332: 9, 366: 9}
    snow = Snow(11, 26, n * ms / 1000, wind=-11)
    sparks = [(rng.random(), rng.random(), rng.random(), rng.random()) for _ in range(70)]
    frames = []

    def sleigh_xy(f):
        t = f / n
        return 7 + 4 * math.sin(TAU * t), 1.3 + 1.7 * math.sin(TAU * 2 * t + 1)

    # presents: thrown when the right chimney is about to pass under
    drops = []
    for hx, cdx in chimneys.items():
        land = next(f for f in range(n) if (hx + cdx) - near_len * f / n <= 18)
        drops.append((land - 26, land, hx + cdx, rng.integers(3)))
    for f in range(n):
        t = f / n
        sky = gradient([(0, c("05082e")), (7, c("122a78")), (11, c("30409a")), (15, c("6050a0"))]) * 0.20
        img = sky
        # a slow veil of northern lights
        veil = np.sin(XX / 9 + TAU * t) + np.sin(XX / 4.3 - TAU * 2 * t) * 0.5
        band = np.exp(-((YY - 3.5 - veil) / 2.2) ** 2) * (0.5 + 0.5 * np.sin(XX / 2.1 + veil * 2 + TAU * 3 * t))
        img += band[..., None] * c("10ff90") * 0.11
        stars(img, 9, 26, t, rows=9)
        # the giant moon rises behind the team in the last third
        mx = 92 - 118 * smooth(0.60, 1.0, t) if t > 0.5 else 200
        if mx < 90:
            d = np.hypot(XX - mx, YY - 6.2)
            face = 1 - 0.22 * np.exp(-((XX - mx + 3) ** 2 + (YY - 4) ** 2) / 5) - 0.25 * np.exp(
                -((XX - mx - 3) ** 2 + (YY - 8.5) ** 2) / 7) - 0.16 * np.exp(-((XX - mx - 1) ** 2 + (YY - 2) ** 2) / 2)
            paint(img, np.clip(9.2 - d, 0, 1), c("ffe9b0")[None, None] * (face * 0.8)[..., None])
            img += (np.exp(-np.maximum(d - 9, 0) / 4.5) * (d > 8.6))[..., None] * c("ffd890") * 0.30
        # far mountains, hills with firs
        sx = XX[0] + far_len * t
        top = 11.4 - 4.2 * ridge(sx / 8, np.zeros(W))
        paint(img, np.clip(YY - top[None] + 0.5, 0, 1), c("283c80") * 0.22)
        paint(img, np.clip(YY - top[None] + 0.5, 0, 1) * np.clip(top[None] + 1.2 - YY, 0, 1), c("a0b8ff") * 0.22)
        sx = XX[0] + mid_len * t
        top = 12.6 - 2.0 * hill(sx / 8, np.zeros(W))
        paint(img, np.clip(YY - top[None] + 0.5, 0, 1), c("4060b0") * 0.16)
        # the ground we fly over
        sx = XX[0] + near_len * t
        top = 14.4 - 1.1 * ground(sx / 16, np.zeros(W))
        for bx, size in firs:
            x = (bx - near_len * t + 10) % near_len - 10
            if x < W + 5:
                fir(img, x - 4, 15, size, 0.75, t, lights=bx * 0.7 if bx % 3 == 0 else None)
        warm = canvas()
        for hx, rows in houses:
            x = (hx - near_len * t + 14) % near_len - 14
            if x >= W + 2:
                continue
            flick = 0.85 + 0.15 * math.sin(f * 0.7 + hx)
            sprite(img, rows, x, 15 - len(rows), {"w": SNOW_LIT * 0.75, "h": c("6a3018") * 0.5, "c": c("8a4020") * 0.6,
                                                  "L": c("ffb030") * 2.6 * flick, "y": GOLD * 1.6})
            glow(warm, x + 4, 14, 6, c("ff9020"), 0.22 * flick)
            if hx in chimneys:  # smoke
                for s in range(6):
                    a = (s / 6 + t * 20) % 1
                    glow(img, x + 9 - a * 5, 15 - len(rows) - 1 - a * 5, 0.8 + a * 1.4, c("9098c0"), 0.16 * (1 - a))
        paint(img, np.clip(YY - top[None] + 0.5, 0, 1), SNOW_LIT * 0.5)
        img += warm
        snow.draw(img, t, 0.5, near=False)
        # the trail of stardust
        sx0, sy0 = sleigh_xy(f)
        for p0, dy, life, hue in sparks:
            a = (p0 + t * 16) % 1
            x = sx0 + 2 - a * (14 + 22 * life)
            y = sy0 + 8 + (dy - 0.5) * 5 * a + 2.2 * a * a + math.sin(TAU * (a * 1.5 + hue)) * 0.8
            tw = 0.4 + 0.6 * math.sin(f * (0.6 + dy) + hue * 30) ** 2
            dot(img, x, y, mix(c("ffd040"), c("ff70c0") if hue > 0.7 else c("80d0ff") if hue > 0.45 else c("ffe8a0"), 0.6),
                1.5 * (1 - a) ** 1.5 * tw)
        # presents falling under a little shower of light
        for start, land, wx, kind in drops:
            if start <= f <= land + 16:
                cx = wx - near_len * t
                cy = 15 - 9
                if f <= land:
                    p = (f - start) / (land - start)
                    x0, y0 = sleigh_xy(start)
                    x = mix(x0 + 1, cx, p ** 0.9)
                    y = mix(y0 + 4, cy, p * p) - 3.5 * math.sin(math.pi * p)
                    col = (c("ff1020"), c("20c0ff"), c("30ff50"))[kind]
                    paint(img, box(x - 0.6, y - 0.6, x + 1.9, y + 1.9), col * 1.6)
                    dot(img, x + 0.2, y + 0.2, GOLD, 2.4)
                    glow(img, x + 0.5, y + 0.5, 2.6, col, 0.28)
                else:  # the chimney answers with a fountain of gold
                    a = (f - land) / 16
                    glow(img, cx, cy, 2 + 5 * a, GOLD, 1.1 * (1 - a) ** 2)
                    for s in range(14):
                        ang = -math.pi * (0.15 + 0.7 * s / 13)
                        v = 7 + 4 * ((s * 7) % 5) / 4
                        dot(img, cx + math.cos(ang) * v * a, cy + math.sin(ang) * v * a + 9 * a * a, GOLD, 3 * (1 - a))
        # the team
        light = np.ones((H, W, 1)) * 1.0
        if mx < 90:  # backlit in front of the moon
            light = light * (1 - 0.35 * np.clip(9.5 - np.hypot(XX - mx, YY - 6.2), 0, 1))[..., None]
        for k in range(2, -1, -1):
            dy = 0.9 * math.sin(TAU * 2 * t * 4 + k * 1.1)
            x, y = sx0 + 14 + k * 11, sy0 + 0.8 - k * 0.5 + dy * 0.6
            x = min(x, W + 20)
            line(img, x - 2, sy0 + 5, x + 1, y + 4, c("b07010"), 0.5)
            nose = c("ff0808") * (5 if k == 2 else 0) + (c("301008") if k != 2 else 0)
            sprite(img, DEER[(f // 2 + k * 2) % 4], x, y,
                   {"b": c("b86018") * (0.95 - 0.1 * k), "n": c("e8c070"), "w": c("ffffff"), "N": nose}, light=light)
            if k == 2:
                glow(img, round(x) + 9, round(y) + 3, 2.1, c("ff0000"), 0.55 + 0.3 * math.sin(f * 0.45))
        sprite(img, SLEIGH, sx0, sy0, {"R": c("ff0a0a") * 1.25, "r": c("c00010"), "W": c("ffffff") * 1.2, "s": c("ffb080"),
                                       "G": c("10a030"), "Y": GOLD * 1.5, "y": GOLD * 1.2}, light=light)
        snow.draw(img, t, 0.9, near=True)
        frames.append(grade(img))
    return frames, ms


LOCO = [  # 24 x 12, facing right
    "..................kk....",
    ".kkkkkkkk....YY...kk....",
    "..k.LL.k.....YY..kkkk...",
    "..k.LL.k..kk.kk...kk....",
    "..kLLLLkrrrrrrrrrrrrrr..",
    "..kkkkkkrhhhhhhhhhhhhrk.",
    "..rrrrrrrrrrYrrrrrYrrrkH",
    "..rrrrrrrrrrYrrrrrYrrrkH",
    "..kkkkkkkrrrYrrrrrYrrrk.",
    "YYYYYYYYYYYYYYYYYYYYYYYr",
    "........................",
    "........................",
]
COACH = [  # 22 x 10
    ".wwwwwwwwwwwwwwwwwwww.",
    "gggggggggggggggggggggg",
    "gYYYYYYYYYYYYYYYYYYYYg",
    "gLLLLgLLLLgLLLLgLLLLgg",
    "gLLLLgLLLLgLLLLgLLLLgg",
    "gLLLLgLLLLgLLLLgLLLLgg",
    "gggggggggggggggggggggg",
    "gYYYYYYYYYYYYYYYYYYYYg",
    "gggggggggggggggggggggg",
    "kkkkkkkkkkkkkkkkkkkkkk",
]


def express():
    """The Christmas express thunders through a snowy forest."""
    n, ms = 320, 50
    snow = Snow(21, 34, n * ms / 1000, wind=-6)
    rng = np.random.default_rng(5)
    firs = [(x + int(rng.integers(-1, 2)), int(rng.integers(1, 3))) for x in range(-3, 64, 8)]
    puffs = [(rng.random(), rng.random(), rng.random()) for _ in range(34)]
    smoke = Noise(31, 64, 32)
    coaches = ["0a7a2a", "c00818", None, "1438b0"]  # None: the open wagon, with its giant tree
    frames = []
    rail_y = 14
    speed = 0.67  # pixels per frame
    for f in range(n):
        t = f / n
        x = -34 + f * speed * (1 + 0.0 * t)  # the nose of the engine is at x + 24
        nose = x + 24
        img = gradient([(0, c("030824")), (8, c("0c2058")), (13, c("203a80"))]) * 0.3
        stars(img, 3, 22, t, rows=8, k=0.8)
        # the headlamp reveals the forest before the train is in
        beam = canvas()
        ang = np.arctan2(YY - 6.5, XX - nose)
        dist = np.hypot(XX - nose, YY - 6.5)
        cone = np.exp(-(ang / 0.17) ** 2) * (XX > nose - 0.5) / (1 + (dist / 13) ** 1.5)
        fog = 0.65 + 0.7 * smoke(XX / 5 - f * 0.11, YY / 4 + f * 0.04)
        beam += (cone * fog)[..., None] * c("ffd070") * 1.1
        reveal = (np.exp(-((XX - nose - 12) / 22) ** 2) * (nose > -40))[..., None]
        for fx, size in firs:
            lum = 0.22 + 0.75 * float(np.exp(-((fx - nose - 12) / 20) ** 2))
            fir(img, fx, 13, size, lum)
        ground = np.clip(YY - 12.4, 0, 1)
        paint(img, ground, SNOW_LIT * 0.22)
        img += (np.clip(YY - 12.2, 0, 1) * np.exp(-((XX - nose - 11) / 12) ** 2) * (XX > nose))[..., None] * c("ffd890") * 0.7
        paint(img, box(0, rail_y, W, rail_y + 1) * 0.7, c("98a8d0") * 0.35)
        snow.draw(img, t, 0.45, near=False)
        img += beam
        # smoke: lit from below by the firebox, blown back over the coaches
        chim = x + 19
        for p0, r1, r2 in puffs:
            a = (p0 + f / 46) % 1
            px = chim - a * 34 + math.sin(a * 5 + r1 * 6) * 1.2
            py = 0.5 - 2.6 * a ** 0.6 + (r2 - 0.5) * 3.2 * a + 1.8
            glow(img, px, py, 1.1 + 2.4 * a, mix(c("ffb070"), c("98a4d0"), min(1, a * 3)), 0.42 * (1 - a) ** 1.3)
        bump = 1 if f % 14 == 0 else 0
        # coaches behind the engine, drawn back to front
        spill = canvas()
        cx = x - 2
        for k, col in enumerate(coaches):
            cx0 = cx - 23 * (k + 1)
            if cx0 > W + 2 or cx0 < -26:
                continue
            for w in (3, 7, 14, 18):  # bogies
                _wheel(img, cx0 + w, 13.2, 1.3, f, speed)
            if col is None:
                _open_wagon(img, spill, round(cx0), bump, t, f)
                continue
            flick = 1 + 0.06 * math.sin(f * 0.9 + k * 2)
            sprite(img, COACH, cx0, 3 + bump, {"w": SNOW_LIT * 0.8, "g": c(col) * 1.0, "Y": GOLD * 0.9, "k": c("181828") * 0.5,
                                               "L": c("ffb848") * 2.0 * flick})
            for w in range(4):  # travellers: Santa, an elf, a bear, a child waving
                wx = round(cx0) + 1 + 5 * w
                who = (k * 4 + w) % 5
                skin, hat = (("ffb080", "ff0000"), ("ffb080", "00b030"), ("8a4818", "8a4818"), ("ffb080", "2040ff"),
                             (None, None))[who]
                if skin:
                    bob = (f // 9 + w) % 4 == 0  # they bounce with the rails
                    look = {"h": c(hat) * 0.9, "s": c(skin) * 0.8, "b": c("ffffff" if who == 0 else hat) * 0.8}
                    sprite(img, ["hh", "ss", "bb"], wx + 1, 6 + bump - bob, look)
                glow(spill, wx + 1.5, 14.5, 3.0, c("ffa030"), 0.34 * flick)
        sprite(img, LOCO, x, 1 + bump, {"k": c("303848") * 0.55, "r": c("d00010"), "h": c("ff5040") * 1.3, "Y": GOLD * 1.5,
                                        "L": c("ff8010") * 2.6 * (0.9 + 0.15 * math.sin(f * 1.3)), "H": c("fff0c0") * 9})
        glow(spill, x + 5, 12, 4, c("ff5000"), 0.3 * (0.85 + 0.2 * math.sin(f * 1.1)))
        turn = f * speed / 2.2
        for w in (5, 10, 15):
            _wheel(img, x + w, 12.4, 2.1, f, speed)
        _wheel(img, x + 20, 13.2, 1.2, f, speed)
        rod = (math.cos(turn) * 1.2, math.sin(turn) * 1.2)
        line(img, x + 5 + rod[0], 12.4 + rod[1], x + 15 + rod[0], 12.4 + rod[1], c("ffd890"), 1.3)
        # steam at the pistons, sparks from the wheels
        for s in range(5):
            a = (f / 18 + s / 5) % 1
            glow(img, x + 18 - a * 7, 13.6 - a * 1.2, 0.8 + a * 1.6, c("c8d4ff"), 0.2 * (1 - a))
        img += spill
        glow(img, nose, 8, 2.2, c("fff0c0"), 1.1)
        # snow thrown up behind the last coach
        tail = cx - 23 * len(coaches)
        glow(img, tail - 0.5, 10, 1.6, c("ff0000"), 1.6)  # the red lantern
        for s in range(26):
            a = (f / 20 + s / 26) % 1
            dot(img, tail + 6 - a * 16 + (s * 37 % 11), 14 - 9 * a * (s % 5 + 2) / 6 + 6 * a * a, c("c8d8ff"), 1.1 * (1 - a))
        snow.draw(img, t, 1.0, near=True)
        fade = min(1, f / 8, (n - 1 - f) / 8)
        frames.append(grade(img, exposure=0.15 + 0.85 * fade))
    return frames, ms


GIFT = ["y.y", "ryr", "yyy", "ryr"]


def _open_wagon(img, spill, x, bump, t, f):
    """A lying-down load of presents around a Christmas tree in full light."""
    paint(img, box(x, 10 + bump, x + 22, 12 + bump), c("703010") * 0.7)
    paint(img, box(x, 10 + bump, x + 22, 11 + bump), GOLD * 0.8)
    for gx, gy, col in ((1, 6, "ff1020"), (4, 6, "2080ff"), (2, 3, "20d040"), (15, 6, "c020ff"), (18, 6, "ff1020"),
                        (17, 3, "ffffff")):
        sprite(img, GIFT, x + gx, gy + bump, {"r": c(col) * 1.1, "y": GOLD * 1.5})
    fir(img, x + 7, 10 + bump, 2, 1.0, t * 2, lights=0.3)
    for k, col in enumerate(FESTIVE):
        glow(spill, x + 2 + k * 4.5, 14.5, 3, col, 0.3 + 0.2 * math.sin(f * 0.35 + k * 1.7))


def _wheel(img, x, y, r, f, speed):
    d = np.hypot(XX - x, YY - y)
    paint(img, np.clip(r + 0.5 - d, 0, 1), c("202030") * 0.5)
    paint(img, np.clip(1 - np.abs(d - r), 0, 1) * 0.9, c("d01820") * 0.8)
    a = f * speed / r
    dot(img, x + math.cos(a) * r * 0.55, y + math.sin(a) * r * 0.55, c("ffd070"), 0.8)


FILMS = {"santa": santa_flight, "express": express}
