"""Christmas films, third reel: outdoors, and the biggest present of all."""
from __future__ import annotations

from engine import *

GOLD = c("ffb428")
SNOW_LIT = c("b8ccff")

MAN = [  # a snowman, facing right
    "...hhhh...",
    "...hhhh...",
    "...bbbb...",
    "..hhhhhh..",
    "...wwww...",
    "..wwkwko..",
    "..wwwwwoo.",
    "...ssss...",
    "..wwwwsw..",
    ".wwwwkwww.",
    ".wwwwwwww.",
    ".wwwwkwww.",
    "..wwwwww..",
]
BALD = [".........."] * 4 + MAN[4:]


def _snowman(img, x, y, hat, scarf, flip, light, mood=0, bald=False, arm=0.0):
    rows = BALD if bald else MAN
    cols = {"h": hat, "b": scarf, "w": c("e8f0ff"), "k": c("101018"), "o": c("ff6a00") * 1.3, "s": scarf}
    sprite(img, rows, x, y, cols, flip=flip, light=light)
    side = -1 if flip else 1
    cx, cy = round(x) + 4.5, round(y) + 9
    a = -0.5 - arm * 1.9
    line(img, cx + side * 4, cy, cx + side * (4 + 3.6 * math.cos(a)), cy + 3.6 * math.sin(a), c("a05a20"), 1.0)
    if mood:  # angry eyebrows
        for i in (4, 6):
            xx = round(x) + (9 - i if flip else i)
            if 0 <= xx < W and 0 <= round(y) + 4 < H:
                img[round(y) + 4, xx] = c("101018")


def snowball():
    """Two snowmen settle their differences."""
    n, ms = 340, 50
    snow = Snow(51, 30, n * ms / 1000)
    rng = np.random.default_rng(3)
    red, blue = c("e00818"), c("1048e0")
    # (launch, landing, thrower 0 left / 1 right, height, hits?)
    shots = [(40, 58, 0, 9, True), (98, 110, 1, 5, False), (112, 124, 1, 7, False), (126, 138, 1, 4, True),
             (168, 180, 0, 6, True), (176, 188, 1, 6, True), (184, 196, 0, 8, True), (192, 204, 1, 8, True)]
    boom = 262  # the sky falls on them
    frames = []
    for f in range(n):
        t = f / n
        img = gradient([(0, c("0a1048")), (8, c("2a3488")), (14, c("7058a0"))]) * 0.30
        stars(img, 61, 20, t, rows=8, k=0.8)
        d = np.hypot(XX - 32, YY - 4)
        paint(img, np.clip(3.6 - d, 0, 1), c("ffeec0") * 0.95)
        img += np.exp(-np.maximum(d - 3, 0) / 4)[..., None] * c("ffd890") * 0.16
        for fx, size in ((15, 1), (21, 0), (40, 2), (25, 1), (36, 0)):
            fir(img, fx, 14, size, 0.42, t, lights=fx if size == 2 else None)
        ground = 13.6 + 0.6 * np.sin(XX[0] / 7 + 1)
        paint(img, np.clip(YY - ground[None] + 0.5, 0, 1), SNOW_LIT * 0.55)
        snow.draw(img, t, 0.8, near=False)
        light = np.full((H, W, 1), 0.9)
        # state of the two
        duck = 5.5 * (smooth(98, 102, f) - smooth(124, 129, f))
        shake_l = 2 * math.exp(-max(0, f - 138) / 5) * math.sin(f * 1.6) if 138 <= f < 165 else 0
        shake_r = 2 * math.exp(-max(0, f - 58) / 5) * math.sin(f * 1.6) if 58 <= f < 90 else 0
        for a, b, who, _h, hit in shots[4:]:
            if b <= f < b + 12:
                s = 1.6 * math.exp(-(f - b) / 4) * math.sin(f * 1.8)
                shake_l, shake_r = (shake_l + s, shake_r) if who else (shake_l, shake_r + s)
        buried = smooth(boom, boom + 5, f) * (1 - smooth(300, 318, f))
        hats = (58 <= f < 330, 138 <= f < 330)  # right one loses it first
        wind_l = max([math.exp(-((f - s[0] + 2) / 5) ** 2) for s in shots if s[2] == 0])
        wind_r = max([math.exp(-((f - s[0] + 2) / 5) ** 2) for s in shots if s[2] == 1])
        hop = abs(math.sin(f * 0.16)) * 0.7
        ly, ry = 2 + duck + buried * 11 - hop * (f < 40), 2 + buried * 11 - 1.4 * abs(math.sin(f * 0.5)) * (70 < f < 98)
        _snowman(img, 1 + shake_l, ly, c("10a040"), blue, False, light, mood=f > 138, bald=hats[1] and f < 330, arm=wind_l)
        _snowman(img, 53 + shake_r, ry, red, red, True, light, mood=66 < f, bald=hats[0] and f < 330, arm=wind_r)
        # the hats fly, turn, and land; at the end they hop back on
        for lost, x0, col, side in ((138, 4, c("10a040"), -1), (58, 56, red, 1)):
            if lost <= f < 330:
                a = min(1, (f - lost) / 22)
                back = smooth(316, 330, f)
                hx = mix(x0 - side * 0, x0 - side * 11 * -0.6, a) * (1 - back) + x0 * back
                hx = x0 + side * -9 * a * (1 - back)
                hy = 2 + 10.5 * a * a - 9 * math.sin(math.pi * a) * 0.6 if a < 1 else 12.2
                hy = hy * (1 - back) + 2 * back - 6 * math.sin(math.pi * back)
                tip = math.sin(a * 9) if a < 1 else 0
                paint(img, box(hx, hy, hx + 4, hy + 3), col * 0.8)
                paint(img, box(hx - 1 + tip, hy + 3, hx + 5 + tip, hy + 4), col * 0.8)
        # snowballs
        for a, b, who, high, hit in shots:
            x0, x1 = (11, 54) if who == 0 else (52, 9)
            if not hit:
                x1 = -6
            if a <= f <= b:
                p = (f - a) / (b - a)
                for back in range(5):
                    q = max(0, p - back * 0.035)
                    x, y = mix(x0, x1, q), 8 - high * math.sin(math.pi * q) * 0.9 + (2 * q if hit else 0)
                    if back == 0:
                        paint(img, disc(x, y, 1.3), c("ffffff") * 1.5)
                        glow(img, x, y, 2.4, c("a0c0ff"), 0.35)
                    else:
                        dot(img, x, y, c("c0d4ff"), 0.7 / back)
            elif hit and b < f < b + 18:
                q = (f - b) / 18
                glow(img, x1, 8, 2 + 4 * q, c("c0d4ff"), 0.9 * (1 - q) ** 3)
                for s in range(20):
                    ang = s * 2.4
                    v = 5 + (s * 7) % 8
                    dot(img, x1 + math.cos(ang) * v * q, 8 + math.sin(ang) * v * q * 0.8 + 9 * q * q, c("ffffff"), 1.5 * (1 - q))
        # both roll up one giant ball... which comes down on them
        if 214 <= f < boom:
            q = (f - 214) / (boom - 214)
            paint(img, np.clip(1 - np.abs(np.hypot((XX - 32) / 24, (YY - 14) / 1.2) - 1), 0, 1) * q * 0.7, c("080818"))
            whistle = 0.5 + 0.5 * math.sin(f * 0.9)
            for yy in range(3):  # an exclamation mark over each head
                for xx in (12, 50):
                    if f > 226:
                        img[1 + yy + (yy == 2), xx] = c("ffd000") * (1 + 2 * whistle)
        if boom - 9 <= f < boom + 4:
            y = mix(-16, 10, ((f - boom + 9) / 13) ** 2)
            paint(img, disc(32, y, 12), c("e8f0ff") * 0.95)
            paint(img, np.clip(disc(34, y + 3, 12) - disc(31, y - 1.5, 11.5), 0, 1) * 0.6, c("7090e0") * 0.6)
        if f >= boom:
            q = (f - boom) / 34
            if q < 1:
                img += (np.exp(-((YY - 13) / (2 + 9 * q)) ** 2))[..., None] * c("d0e0ff") * 2.6 * (1 - q) ** 3
                for s in range(90):
                    ang = -math.pi * (s + 0.5) / 90
                    v = 12 + 22 * ((s * 37) % 90) / 90
                    dot(img, 32 + math.cos(ang) * v * 1.6 * q, 14 + math.sin(ang) * v * q + 24 * q * q, c("ffffff"), 1.8 * (1 - q))
            heap = buried * np.clip(YY - (13.5 - 6.5 * np.exp(-((XX - 32) / 24) ** 2)) + 0.5, 0, 1)
            paint(img, heap, SNOW_LIT * (0.45 + 0.4 * np.clip((14 - YY) / 8, 0, 1))[..., None])
            if f > boom + 12 and buried > 0.5:  # two pairs of eyes blink in the heap
                for ex in (22, 40):
                    if (f // 4) % 5:
                        for i in (0, 3):
                            img[10, ex + i] = c("080810")
                        img[11, ex + 1] = img[11, ex + 2] = c("ff6a00") * 1.3
        snow.draw(img, t, 1.0, near=True)
        frames.append(grade(img))
    return frames, ms


STAG = [
    ["n.n.n......", ".nnn.......", "..bb.......", ".bbbb......", "...bbbbbbw.", "...bbbbbbb.", "...bbbbbb..", "...b.b.bb..", "...b.b.b.b.", "...b.b.b.b."],
    ["n.n.n......", ".nnn.......", "..bb.......", ".bbbb......", "...bbbbbbw.", "...bbbbbbb.", "...bbbbbb..", "...bb..bb..", "..b..b.b.b.", "..b..bb...b"],
]


def northern():
    """Northern lights over a frozen lake; a stag walks by; a star falls."""
    n, ms = 300, 50
    a1, a2 = Noise(71, 12, 8), Noise(72, 24, 8)
    ridge, snow = Noise(74, 16, 1), Snow(73, 14, n * ms / 1000)
    shore = 11
    frames = []
    for f in range(n):
        t = f / n
        img = gradient([(0, c("020618")), (10, c("0a1a44"))]) * 0.6
        stars(img, 75, 40, t, rows=10, k=1.0)
        tt = t * 8
        for lay, (noise, hue, hue2, foot, k) in enumerate(((a1, "00ff70", "5020ff", 8.6, 1.0), (a2, "00e0b0", "ff20b0", 6.4, 0.7))):
            wave = foot + 2.3 * np.sin(XX / 11 + TAU * t * (1 + lay) + lay) + 1.1 * np.sin(XX / 5 - TAU * t * 2 + lay * 2)
            rays = noise(XX / 5.4 + np.sin(TAU * t + lay) * 1.5, np.full_like(XX, tt)) ** 1.6
            fine = 0.6 + 0.4 * np.sin(XX * 1.7 + 4 * np.sin(XX / 6 + TAU * t * 2) + TAU * t * 5)
            up = wave - YY
            body = np.where(up < 0, np.exp(up * 1.5), np.exp(-up / (2.2 + 6.5 * rays)))
            k2 = body * rays * fine * k * 2.7
            tone = np.clip(up / 8, 0, 1)[..., None]
            img += k2[..., None] * mix(c(hue), c(hue2), tone)
        # a falling star
        for start, x0 in ((60, 50), (205, 24)):
            if start <= f < start + 22:
                q = (f - start) / 22
                for s in range(12):
                    dot(img, x0 - 26 * q + s * 0.9, 1 + 6 * q - s * 0.22, c("ffffff"), 3.5 * (1 - s / 12) ** 2 * math.sin(math.pi * q))
        top = shore - 0.8 - 3.2 * ridge(XX[0] / 8, np.zeros(W))
        paint(img, np.clip(YY - top[None] + 0.5, 0, 1), c("101c40") * 0.35)
        for fx, size in ((-2, 2), (4, 1), (9, 0), (46, 1), (52, 2), (58, 1), (40, 0)):
            fir(img, fx, shore, size, 0.17)
        # a cabin on the shore, somebody is home
        sprite(img, ["..ww...", ".wwwww.", "wwwwwww", ".hhhhh.", ".hLhLh."], 14, shore - 5,
               {"w": SNOW_LIT * 0.35, "h": c("502010") * 0.4, "L": c("ffa020") * (2.6 + 0.4 * math.sin(f * 0.4))})
        glow(img, 17, shore - 1, 3.5, c("ff9020"), 0.22)
        x = 70 - 84 * t * 1.0
        pause = 0
        sprite(img, STAG[(f // 6) % 2], x, shore - 10 + pause, {"b": c("c07030") * 0.42, "n": c("e0b070") * 0.6, "w": c("ffffff") * 0.7})
        # the lake: everything above, upside down, stretched and broken by ripples
        for y in range(shore, H):
            depth = y - shore
            src = shore - 1 - depth * 1.9
            shift = 0.9 * np.sin(XX[0] / 3.1 + TAU * t * 6 + depth * 2) * (0.3 + depth * 0.25)
            xs = np.clip(XX[0] + shift, 0, W - 1.001)
            x0 = xs.astype(int)
            fr = (xs - x0)[:, None]
            row = img[max(0, int(src))]
            mirrored = row[x0] * (1 - fr) + row[x0 + 1] * fr
            img[y] = mirrored * (0.62 - 0.05 * depth) + c("0a1c50") * 0.10
            spark = np.sin(XX[0] * 2.3 + depth * 5) * np.sin(XX[0] * 0.7 - TAU * t * 4 + depth)
            img[y] += (np.clip(spark - 0.82, 0, 1) * 2.2)[:, None] * c("c0e0ff")
        img[shore] = img[shore] * 0.5 + SNOW_LIT * 0.14
        snow.draw(img, t, 0.5)
        frames.append(grade(img))
    return frames, ms


TOYS = [
    ([".rwr.", "w...r", "r...w", "....r", "...w.", "...r."], {"r": c("ff0808"), "w": c("ffffff")}),  # candy cane
    (["..y..", ".yyy.", "yyyyy", ".yyy.", ".y.y."], {"y": c("ffc020") * 1.6}),  # star
    ([".bbb.", ".kbk.", "bbbbb", ".bwb.", ".bbb.", ".b.b."], {"b": c("b86018"), "k": c("ffffff"), "w": c("ff2020")}),  # gingerbread man
    (["b...b", "bbbbb", "bkbkb", "bbpbb", ".bbb.", "bb.bb"], {"b": c("c07838"), "k": c("080404"), "p": c("ffb0a0")}),  # teddy bear
    ([".gg.", "rrrr", "rwrr", "rrrr", ".rr."], {"g": GOLD, "r": c("ff0840") * 1.1, "w": c("ffffff") * 2}),  # bauble
    (["h.h..", "hhh..", ".hhhh", ".h..h"], {"h": c("20a0ff")}),  # little horse
    (["..w..", "w.w.w", ".www.", "w.w.w", "..w.."], {"w": c("c0e8ff") * 1.3}),  # snowflake
    (["yyyy", "r..r", "bbbb", "r..r", "yyyy"], {"y": GOLD, "r": c("e01020"), "b": c("1050ff")}),  # drum
]


def big_present():
    """It falls, it shakes, it cannot hold it any longer."""
    n, ms = 300, 50
    rng = np.random.default_rng(15)
    burst, close = 84, 262
    cx, base = 32, 15
    toys = []
    for i in range(26):
        born = burst + i * 5.2 + rng.uniform(0, 2)
        toys.append((born, i % len(TOYS), rng.uniform(-1.05, 1.05), rng.uniform(0.80, 1.05)))
    confetti = [(burst + rng.uniform(0, 120), rng.uniform(-1.5, 1.5), rng.uniform(0.6, 1.25), i % 5, rng.random() * TAU) for i in range(150)]
    frames = []
    for f in range(n):
        t = f / n
        pulse = smooth(burst - 2, burst + 6, f) * (1 - smooth(close - 26, close, f))
        img = gradient([(0, c("14041c")), (10, c("3a0814")), (15, c("501018"))]) * 0.35
        for k in range(16):  # wallpaper of faint stars
            sx, sy = (k * 23 + 5) % 64, (k * 7 + 2) % 13
            img[sy, sx] += GOLD * (0.05 + 0.06 * math.sin(TAU * t * 4 + k))
        lid_y = base - 8.5
        if pulse > 0:  # rays of light turn in the air
            ang = np.arctan2(YY - lid_y, XX - cx)
            dist = np.hypot(XX - cx, YY - lid_y)
            rays = (0.5 + 0.5 * np.sin(ang * 9 + f * 0.10)) ** 3 + 0.6 * (0.5 + 0.5 * np.sin(ang * 14 - f * 0.07)) ** 4
            hue = (0.5 + 0.5 * np.sin(ang * 3 + f * 0.05))[..., None]
            fan = smooth(0.2, -0.5, np.sin(ang)) * np.exp(-dist / 24)
            img += (rays * fan)[..., None] * mix(c("ffb030"), c("ff3080"), hue) * 1.25 * pulse
            glow(img, cx, lid_y, 7, c("ffe0a0"), 1.5 * pulse * (0.85 + 0.15 * math.sin(f * 0.6)))
        if burst <= f < burst + 14:
            q = (f - burst) / 14
            ring = np.exp(-((np.hypot((XX - cx) * 0.6, YY - lid_y) - 30 * q) / 2.2) ** 2)
            img += ring[..., None] * c("fff0d0") * 2.2 * (1 - q) + c("ffe8c0") * 1.8 * (1 - q) ** 3
        paint(img, box(0, base, W, base + 1), c("702018") * 0.35)
        # toys and confetti: thrown up, then gravity
        for born, vx, vy, hue, ph in confetti:
            a = (f - born) / 46
            if 0 < a < 1:
                x = cx + vx * 34 * (1 - (1 - a) ** 2) + math.sin(ph + a * 14)
                y = lid_y - vy * 25 * a + 34 * a * a
                dot(img, x, y, FESTIVE[hue], 1.9 * abs(math.cos(ph + f * 0.45)) * (1 - a ** 4))
        for born, kind, vx, vy in toys:
            a = (f - born) / 40
            if 0 < a < 1:
                rows, cols = TOYS[kind]
                x = cx + vx * 34 * a - len(rows[0]) / 2
                y = lid_y - vy * 33 * a + 36 * a * a - 3
                sprite(img, rows, x, y, cols, flip=(f // 6) % 2 == 0)
        # the box
        if f < 22:
            y, sq = mix(-14, 0, (f / 22) ** 2), 0.0
        else:
            q = f - 22
            y = -abs(math.sin(q * 0.28)) * 5 * math.exp(-q / 9)
            sq = 1.6 * math.exp(-q / 5) * math.cos(q * 0.9)
        shake = 0.0
        if 48 <= f < burst:
            q = (f - 48) / (burst - 48)
            shake = 2.0 * q * math.sin(f * 2.3)
            sq += 1.2 * q * math.sin(f * 1.15)
            glow(img, cx, lid_y, 5 + 4 * q, c("ffd070"), 1.2 * q * q)
        if pulse > 0:
            sq += 0.7 * math.sin(f * 1.2) * pulse
        gone = smooth(n - 14, n - 1, f)
        wide, tall = 7 + sq * 0.7, 8 - sq
        x0, x1, y0, y1 = cx - wide + shake, cx + wide + shake, base - tall + y - gone * 18, base + y - gone * 18
        side = np.clip(1.0 - np.abs(XX - cx - shake + 3) / 16, 0.35, 1)[..., None]
        paint(img, box(x0, y0, x1, y1), c("d80818") * side)
        paint(img, box(cx - 1.5 + shake, y0, cx + 1.5 + shake, y1), GOLD * 1.15)
        paint(img, box(x0, y0 + tall * 0.45, x1, y0 + tall * 0.45 + 1.6), GOLD * 0.95)
        if pulse > 0.02:
            paint(img, box(x0 + 1, y0, x1 - 1, y0 + 1), c("fff0c0") * 4 * pulse)
        # the lid: blown off, it flutters above, then comes home
        up = smooth(burst - 2, burst + 8, f) * (1 - smooth(close - 8, close, f))
        lx = shake + up * 17 * math.sin((f - burst) * 0.045)
        ly = y0 - 2.4 - up * (3.4 + 1.2 * math.sin(f * 0.2))
        tilt = up * 1.2 * math.sin(f * 0.17)
        for half in (-1, 1):
            xa, xb = (cx - wide - 1 + lx, cx + lx) if half < 0 else (cx + lx, cx + wide + 1 + lx)
            paint(img, box(xa, ly + half * tilt, xb, ly + 2.6 + half * tilt), c("ff1828") * side)
        paint(img, box(cx - 1.5 + lx, ly, cx + 1.5 + lx, ly + 2.6), GOLD * 1.15)
        for half in (-1, 1):  # bow
            paint(img, disc(cx + lx + half * 2.4, ly - 1.5, 1.5), GOLD * 1.25)
            paint(img, disc(cx + lx + half * 2.4, ly - 1.5, 0.4), c("803000"))
        frames.append(grade(img, exposure=1 - 0.85 * gone if gone else min(1, 0.15 + f / 8)))
    return frames, ms


FILMS = {"snowball": snowball, "northern": northern, "present": big_present}
