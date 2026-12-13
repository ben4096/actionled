"""New Year films, for 31 December and 1 January."""
from __future__ import annotations

from titles import *

GOLD, ROSE, ICE, MINT = c("ffb020"), c("ff2070"), c("40a0ff"), c("20ff90")
WARM = c("ffd890")
TOWER = [
    "....t....", "....t....", "....t....", "...ttt...", "....t....", "...ttt...", "...t.t...", "..ttttt..",
    "..tt.tt..", ".ttttttt.", ".tt...tt.", "tt.....tt"]


def _night(k=1.0):
    return gradient([(0, c("04061c")), (8, c("10103c")), (12, c("2c1848"))]) * 0.5 * k


def _mirror(img, shore: int, t: float, k=0.6) -> None:
    """Everything above the shore, upside down in rippling water."""
    for y in range(shore, H):
        d = y - shore
        shift = 1.0 * np.sin(XX[0] / 2.7 + TAU * t * 9 + d * 2.1) * (0.4 + d * 0.35)
        xs = np.clip(XX[0] + shift, 0, W - 1.001)
        i = xs.astype(int)
        fr = (xs - i)[:, None]
        src = max(0, int(shore - 1 - d * shore / (H - shore) * 0.9))
        row = (img[src] + img[max(0, src - 1)] + img[max(0, src - 2)]) / 3
        img[y] = (row[i] * (1 - fr) + row[i + 1] * fr) * (k - 0.06 * d) + c("081030") * 0.15


def paris():
    """The tower glitters, the sky explodes, the Seine doubles everything."""
    n, ms = 320, 50
    shells = [(22, 14, 5, "peony", ROSE, GOLD, 9), (40, 52, 4, "willow", GOLD, c("ff6010"), 9),
              (64, 22, 4, "ring", ICE, c("ffffff"), 8), (78, 8, 6, "crackle", MINT, GOLD, 8),
              (98, 56, 5, "peony", c("b040ff"), ROSE, 9), (118, 18, 4, "willow", c("ffd060"), GOLD, 10),
              (140, 50, 5, "heart", ROSE, c("ff4060"), 6), (160, 10, 5, "ring", MINT, ICE, 8)]
    for i in range(13):  # the finale
        shells.append((190 + i * 6, (9, 54, 20, 48, 5, 60, 14, 52, 24, 46, 8, 57, 18)[i], 3 + (i * 5) % 4,
                       ("peony", "crackle", "willow", "ring")[i % 4], (ROSE, GOLD, ICE, MINT, c("c040ff"))[i % 5],
                       (GOLD, c("ffffff"), ROSE)[i % 3], 7 + i % 3))
    show = Fireworks(5, shells, rise=14, ground=12)
    rng = np.random.default_rng(8)
    roofs = np.array([9 + (i * 7 % 3) for i in range(13)])
    windows = [(rng.integers(W), rng.integers(10, 13), rng.random()) for _ in range(46)]
    frames = []
    for f in range(n):
        t = f / n
        img = _night()
        stars(img, 4, 26, t, rows=8, k=0.7)
        show.draw(img, f)
        sky = img[:9].mean((0, 1)) * 1.3  # the fireworks light the town
        # the beam of the tower
        a = TAU * t * 4
        reach = math.cos(a)
        beam = np.exp(-((YY - 1 - (XX - 35) * 0.04 * np.sign(reach)) / 0.8) ** 2) * (np.sign(XX - 35) == np.sign(reach))
        img += (beam * np.exp(-np.abs(XX - 35) / (3 + 24 * abs(reach))) * abs(reach) * 0.7)[..., None] * c("a0c0ff")
        for i, top in enumerate(roofs):  # roofs
            x = i * 5 - 1
            if 29 <= x + 2 <= 40:
                continue
            paint(img, box(x, top, x + 5, 13), c("141838") * 0.5 + sky * 0.25)
            paint(img, box(x, top, x + 5, top + 1), c("303870") * 0.4 + sky * 0.5)
        for wx, wy, wp in windows:
            if not 30 <= wx <= 40 and wy > roofs[min(12, (wx + 1) // 5)]:
                img[wy, wx] = c("ffb040") * (0.5 + 0.3 * math.sin(TAU * (t * 3 + wp)))
        sparkle = 1.0 if 180 <= f < 290 else smooth(0.3, 0.9, math.sin(TAU * t * 3))
        for j, row in enumerate(TOWER):
            for i, ch in enumerate(row):
                if ch == "t":
                    glitter = ((i * 31 + j * 17 + f // 2 * 13) % 11 == 0) * sparkle
                    img[1 + j, 31 + i] = c("ff9a20") * (1.1 + 0.05 * j) + c("ffffff") * 5 * glitter
        glow(img, 35, 9, 6, c("ff8010"), 0.10)
        img[1, 35] += c("ffffff") * (1 + 3 * max(0, math.sin(a)) ** 8)
        _mirror(img, 13, t)
        frames.append(grade(img))
    return frames, ms


BOTTLE_SHADE = np.array([0.35, 0.9, 1.5, 1.0, 0.75, 0.6, 0.5, 0.4, 0.3])


def champagne():
    """Shaken, popped, poured over the whole screen: cheers."""
    n, ms = 320, 50
    pop, full, drain = 78, 138, 268
    rng = np.random.default_rng(2)
    title = spelling("CHEERS!")
    m = 300
    spots = spots_in(title, m, rng)
    ph, late, px = rng.random(m) * TAU, rng.random(m), rng.uniform(0, W, m)
    jet = [(pop + rng.uniform(0, 62), rng.uniform(0.6, 1.25), rng.uniform(-0.45, 0.35), rng.random()) for _ in range(420)]
    rise = [(rng.uniform(0, W), rng.random(), rng.integers(2, 6), rng.random() * TAU, rng.random()) for _ in range(46)]
    frames = []
    for f in range(n):
        t = f / n
        img = gradient([(0, c("10041c")), (9, c("28082c")), (15, c("401020"))]) * 0.45
        for i in range(9):  # party lights behind
            x, y = (i * 23 + 4) % 64, (i * 7) % 15
            d = np.hypot(XX - x - 2 * math.sin(TAU * t + i), YY - y)
            img += (np.clip(3.2 - d, 0, 1))[..., None] * (GOLD, ROSE, ICE)[i % 3] * (0.07 + 0.04 * math.sin(TAU * t * 3 + i))
        q = np.clip((f - 24) / (pop - 24), 0, 1)
        shake = (1.7 * q * math.sin(f * 2.5) if f < pop else 1.5 * math.exp(-(f - pop) / 6) * math.sin(f * 2.1))
        slide = -34 * (1 - smooth(0, 20, f)) - 44 * smooth(pop + 44, full + 6, f) - (3 * math.exp(-(f - pop) / 5) if f >= pop else 0)
        bx, by = slide + 0.4 * shake, 8 + shake
        level = H + 2 - (H + 5) * smooth(pop + 10, full, f) + (H + 5) * smooth(drain, n - 12, f)
        if bx > -40:  # the bottle, lying down, neck to the right
            for j in range(-4, 5):
                y = by + j
                paint(img, box(bx - 8, y, bx + 19, y + 1), c("0c6a30") * 0.55 * BOTTLE_SHADE[j + 4])
                if abs(j) <= 3:
                    paint(img, box(bx + 19, y, bx + 22, y + 1), c("0c6a30") * 0.55 * BOTTLE_SHADE[j + 4])
                if abs(j) <= 2:
                    paint(img, box(bx + 22, y, bx + 25, y + 1), c("0c6a30") * 0.55 * BOTTLE_SHADE[j + 4])
                if abs(j) <= 1:
                    paint(img, box(bx + 25, y, bx + 33, y + 1), GOLD * (1.6, 1.0, 0.6)[j + 1])
                if abs(j) <= 2:
                    paint(img, box(bx + 4, y, bx + 14, y + 1), c("fff0c8") * (0.75 - 0.08 * j))
            paint(img, disc(bx + 9, by + 0.5, 1.2), c("c01020"))
            if f < pop:  # cork and its cap
                paint(img, box(bx + 33, by - 1, bx + 36 + 1.2 * q ** 3, by + 2), c("d09050") * 0.9)
                glow(img, bx + 34, by + 0.5, 3 + 3 * q, c("ffe0a0"), 0.8 * q ** 4)
        if pop <= f < pop + 26:  # the cork flies off
            a = (f - pop) / 26
            x, y = 36 + 62 * a, 7 - 12 * a + 17 * a * a
            paint(img, box(x, y, x + 3, y + 2 + math.sin(f)), c("e0a060"))
            img += c("fff0d0") * 1.2 * max(0, 1 - (f - pop) / 5) ** 2
            glow(img, 34, 8, 4 + 30 * a, c("ffe8b0"), 1.6 * (1 - a) ** 3)
        bubbles = np.array([(f - b) / 20 for b, *_ in jet])
        ok = (bubbles > 0) & (bubbles < 1)
        if ok.any():  # foam
            a = bubbles[ok]
            s = np.array([j[1:] for j in jet])[ok]
            points(img, bx + 33 + 50 * a * s[:, 0], by + (s[:, 1] * 22) * a + 13 * a * a, mix(c("fff6e0"), GOLD, s[:, 2:3] * 0.7),
                   1.1 * (1 - a) ** 0.6)
        if level < H + 1:  # the liquid
            top = level + 0.9 * np.sin(XX / 5.5 + f * 0.17) + 0.5 * np.sin(XX / 2.3 - f * 0.23)
            depth = YY - top
            body = np.clip(depth + 0.5, 0, 1)
            paint(img, body, mix(c("ffc840") * 0.62, c("c85a00") * 0.42, np.clip(depth / 15, 0, 1)[..., None]))
            foam = np.exp(-((depth - 0.6) / 0.9) ** 2)
            img += foam[..., None] * c("fff4d8") * 1.1
            for x, o, laps, p, z in rise:
                u = (o + t * laps * 2) % 1
                y = H + 1 - (H + 3) * u
                xx = x + 1.2 * math.sin(p + u * 9)
                if y > level + 0.5:
                    dot(img, xx, y, c("fff4d0"), 0.25 + 0.75 * z)
            # bubbles settle into the word
            into = np.clip((f - full + 8 - late * 18) / 22, 0, 1)
            into = into * into * (3 - 2 * into)
            out = smooth(drain - 12, drain + 4, f)
            solid = float(smooth(0.8, 1, into.mean())) * (1 - out)
            if into.max() > 0 and solid < 1 and out < 1:
                start = np.stack([px, np.full(m, H + 3.0)], 1)
                p = mix(start, spots, into[:, None])
                points(img, p[:, 0] + (1 - into) * 2 * np.sin(ph + f * 0.2), p[:, 1] - out * 14 * late, c("ffffff"),
                       0.9 * (into > 0) * (1 - solid) * (1 - out))
            if solid > 0:
                bob = spelling("CHEERS!", round((3.2 + 0.7 * math.sin(f * 0.13)) * 4) / 4)
                img *= (1 - 0.7 * halo(bob, 1.2) * solid)[..., None]
                paint(img, bob * solid, mix(c("ffffff") * 1.5, c("ffe8a0"), np.clip(YY / 14, 0, 1)[..., None]))
                ray = np.exp(-((XX + YY * 0.8 - (f - full) * 1.6 % 120) / 3) ** 2)
                img += (ray * bob * solid)[..., None] * c("ffffff") * 3
        frames.append(grade(img, exposure=float(1 - smooth(n - 8, n, f))))
    return frames, ms


STROKES = {  # letters as the hand writes them, in a 1 x 1 box
    "H": [[(0, 0), (0, 1)], [(0, .5), (1, .5)], [(1, 0), (1, 1)]],
    "A": [[(0, 1), (.5, 0), (1, 1)], [(.2, .62), (.8, .62)]],
    "P": [[(0, 1), (0, 0), (.75, 0), (1, .25), (.75, .52), (0, .52)]],
    "Y": [[(0, 0), (.5, .5), (1, 0)], [(.5, .5), (.5, 1)]],
    "N": [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    "E": [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, .5), (.8, .5)]],
    "W": [[(0, 0), (.25, 1), (.5, .3), (.75, 1), (1, 0)]],
    "R": [[(0, 1), (0, 0), (.75, 0), (1, .25), (.75, .5), (0, .5)], [(.45, .5), (1, 1)]],
}


def _handwriting(text: str, wide: float, gap: float, y0: float, high: float, step=0.35):
    """Points along the strokes of the words, in writing order."""
    size = {" ": 2, "W": wide + 1}
    total = sum(size.get(ch, wide) + gap for ch in text) - gap
    x, pts = round((W - 1 - total) / 2), []
    for ch in text:
        if ch == " ":
            x += size[" "] + gap
            continue
        for stroke in STROKES[ch]:
            for (ax, ay), (bx, by) in zip(stroke, stroke[1:]):
                a, b = np.array([x + ax * size.get(ch, wide), y0 + ay * high]), np.array([x + bx * size.get(ch, wide), y0 + by * high])
                k = max(2, int(np.hypot(*(b - a)) / step))
                pts += [a + (b - a) * i / k for i in range(k)]
        x += size.get(ch, wide) + gap
    return np.array(pts)


def sparkler():
    """Somebody writes in the dark with a sparkler."""
    n, ms = 320, 50
    rng = np.random.default_rng(21)
    parts = [(_handwriting("HAPPY", 8, 4, 2, 11), 10, 92, 128), (_handwriting("NEW YEAR", 5, 3, 2, 11), 132, 232, 296)]
    sparks = [(rng.uniform(0, n), rng.random() * TAU, rng.uniform(3, 9), rng.random()) for _ in range(1500)]
    frames = []
    for f in range(n):
        t = f / n
        img = gradient([(0, c("02030e")), (15, c("0c0a24"))]) * 0.5
        stars(img, 31, 30, t, rows=16, k=0.6)
        tip = None

        def where(g):
            for pts, a, b, _end in parts:
                if a <= g <= b:
                    return pts[min(len(pts) - 1, int((g - a) / (b - a) * len(pts)))]
            (p, _a, _b, _e), (q, a2, _b2, _e2) = parts
            if g < parts[0][1]:
                return mix(np.array([-8.0, 14]), p[0], smooth(0, parts[0][1], g))
            if g < a2:
                return mix(p[-1], q[0], smooth(parts[0][2], a2, g)) + np.array([0, 9 * math.sin(math.pi * (g - parts[0][2]) / (a2 - parts[0][2]))])
            return mix(q[-1], np.array([76.0, 2]), smooth(parts[1][2], parts[1][2] + 22, g))

        for pts, a, b, end in parts:
            if f < a or f > end + 22:
                continue
            count = int(np.clip((f - a) / (b - a), 0, 1) * len(pts))
            if not count:
                continue
            born = a + np.arange(count) / len(pts) * (b - a)
            age = f - born
            fade = 1 - smooth(end, end + 22, f + 8 * np.sin(pts[:count, 0] * 1.3))
            heat = np.exp(-age / 9)[:, None]
            tone = mix(c("ff7a10") * 0.50, c("fff0d0") * 1.6, heat)
            twinkle = 0.8 + 0.2 * np.sin(age * 0.5 + pts[:count, 0] * 2)
            drop = (1 - fade) * 7
            points(img, pts[:count, 0], pts[:count, 1] + drop, tone, fade * twinkle * 0.62)
        tip = where(f)
        glow(img, tip[0], tip[1], 5.5, c("ff9030"), 0.45 + 0.1 * math.sin(f * 1.7))
        glow(img, tip[0], tip[1], 1.1, c("ffffff"), 4)
        for born, ang, v, z in sparks:
            a = (f - born) / (6 + 12 * z)
            if 0 < a < 1:
                p = where(born)
                dot(img, p[0] + math.cos(ang) * v * a * 1.1, p[1] + math.sin(ang) * v * a * 0.8 + 6 * a * a * z,
                    mix(c("fff4d8"), c("ff7008"), a), 1.5 * (1 - a) ** 1.4)
        frames.append(grade(img))
    return frames, ms


def jackpot(year: int):
    """The slot machine of time: three reels stop on the year."""
    def film():
        n, ms = 300, 50
        goal = [int(d) for d in str(year)]
        before = [int(d) for d in str(year - 1)]
        faces = [word(str(d), 11.5, "black", 0, W / 2, H / 2, 0.92) for d in range(10)]
        centre = [11.5, 25.2, 38.8, 52.5]
        stop = [92, 112, 132, 170]
        win = 172
        rng = np.random.default_rng(year)
        coins = [(win + rng.uniform(0, 70), rng.uniform(0, W), rng.uniform(-10, 10), rng.uniform(0.7, 1.15), rng.random() * TAU) for _ in range(130)]
        frames = []
        for f in range(n):
            t = f / n
            won = smooth(win, win + 5, f)
            img = canvas(c("300410") * 0.45)
            if won > 0:
                ang = np.arctan2(YY - 8, (XX - 32) * 0.7)
                img += ((0.5 + 0.5 * np.sin(ang * 12 + f * 0.16)) ** 2)[..., None] * mix(c("ff2060"), c("ffa000"), 0.5 + 0.5 * math.sin(f * 0.2)) * 0.5 * won
            for i in range(4):
                cx = centre[i]
                if f < 26:
                    pos, speed = float(before[i]), 0.0
                    if i == 0:
                        pos += 0.0
                else:
                    total = 10 * (3 + i) + (goal[i] - before[i]) % 10  # cells to travel
                    q = np.clip((f - 26) / (stop[i] - 26), 0, 1)
                    if i == 3:  # the last one drags on, then falls into place
                        e = 1 - (1 - q) ** 3.2
                    else:
                        e = 1 - (1 - q) ** 2
                    g = np.clip((f + 1 - 26) / (stop[i] - 26), 0, 1)
                    e2 = 1 - (1 - g) ** (3.2 if i == 3 else 2)
                    speed = (e2 - e) * total
                    pos = before[i] + total * e
                    if f >= stop[i]:
                        pos += 0.12 * math.exp(-(f - stop[i]) / 4) * math.sin((f - stop[i]) * 1.3)
                reel = np.abs(XX - cx + 0.5) < 6.2
                drum = np.cos(np.clip((YY - 7.5) / 8.4, -1, 1) * 1.25)  # a lit cylinder
                paint(img, reel * 1.0, mix(c("fff2d8"), c("ffd890"), won)[None, None] * (0.10 + 0.62 * drum ** 2)[..., None] * (1 + 0.5 * won))
                acc = np.zeros((H, W))
                subs = min(6, 1 + int(speed * 10))
                for s in range(subs):  # motion blur
                    p = pos + speed * s / subs
                    base = math.floor(p)
                    for cell in (base, base + 1):
                        dy = (p - cell) * 16
                        rows = np.arange(H) + (7.5 - np.arange(H)) * 0 - dy
                        src = np.round(rows).astype(int)
                        ok = (src >= 0) & (src < H)
                        face = np.roll(faces[cell % 10], round(cx - W / 2), axis=1)
                        acc[ok] += face[src[ok]] / subs
                ink = mix(c("18040a"), c("d00020"), float(f >= stop[i]))
                paint(img, np.clip(acc, 0, 1) * reel, ink)
                if stop[i] <= f < stop[i] + 8:
                    img += (reel * (1 - (f - stop[i]) / 8) ** 2)[..., None] * c("ffe0a0") * 1.4
            for i in range(16):  # bulbs around the frame
                for y in (0, 15):
                    x = i * 4 + 2 if y == 0 else 61 - i * 4
                    chase = (i + f // (2 if won else 4)) % (2 if won and f // 6 % 2 else 4) == 0
                    img[y, x] = (GOLD if not won else (ROSE, GOLD, ICE, MINT)[(i + f // 3) % 4]) * (3.0 if chase else 0.25)
            if win <= f < win + 10:
                img += c("ffd080") * 1.0 * (1 - (f - win) / 10) ** 2
            for born, x, vx, vy, p in coins:
                a = (f - born) / 46
                if 0 < a < 1:
                    y = 17 - vy * 40 * a + 42 * a * a
                    wide = abs(math.cos(p + f * 0.5))
                    paint(img, box(x + vx * a - wide, y - 1, x + vx * a + wide + 0.3, y + 1), GOLD * (0.9 + 2.2 * wide ** 6))
            frames.append(grade(img, exposure=float(smooth(0, 8, f) * (1 - smooth(n - 9, n - 1, f)))))
        return frames, ms
    return film


def midnight(year: int | None):
    """Ten seconds to go (year None: HAPPY NEW YEAR, whatever the year). Zero falls at exactly 10 s: the display starts it at 23:59:50."""
    def film():
        n, ms, zero = 620, 50, 200
        tones = [c("2060ff"), c("00a0ff"), c("00d0c0"), c("20e060"), c("a0e000"), c("ffc800"), c("ff8000"), c("ff4000"), c("ff1030"), c("ff0060")]
        seed = year or 1
        rng = np.random.default_rng(seed)
        kinds = ("peony", "ring", "crackle", "willow", "peony", "heart")
        hues = (ROSE, GOLD, ICE, MINT, c("c040ff"), c("ff5010"))
        shells = [(zero + 2 + (i * 6 if i < 13 else 96 + (i - 13) * 26), float((i * 29 + 6) % 60 + 2), 3.0 + (i * 3) % 6, kinds[i % 6], hues[i % 6],
                   hues[(i + 2) % 6], 8 + i % 4) for i in range(26)]
        show = Fireworks(seed, shells, rise=10)
        titles = [word(str(year), 12.5, "black", 0.3, W / 2, H / 2, 1.0)] if year else [spelling("HAPPY"), spelling("NEW"), spelling("YEAR!")]
        title = titles[0]
        dust = spots_in(title, 340, rng)
        fly = rng.normal(0, 1, (340, 2)) * [26, 12]
        frames = []
        for f in range(n):
            t = f / n
            if f < zero:
                left = 10 - f // 20
                u = (f % 20) / 20
                tone = tones[10 - left]
                img = canvas(tone * 0.03)
                # a tunnel of light rushes in, faster and faster
                d = np.hypot((XX - 31.5) * 0.55, YY - 7.5)
                ang = np.arctan2(YY - 7.5, (XX - 31.5) * 0.55)
                rush = 0.5 + 0.5 * np.sin(d * 1.15 + f * (0.25 + 0.03 * (10 - left)) + np.sin(ang * 3) * 0.6)
                img += (rush ** 4 * np.clip(d / 11, 0, 1))[..., None] * tone * 0.75
                ring = np.exp(-((d - 7 - 18 * u) / 1.6) ** 2) * (1 - u) ** 1.5
                img += ring[..., None] * mix(tone, c("ffffff"), 0.4) * 2.4
                size = round((10.5 + 5 * (1 - min(1, u * 4)) ** 2 + (0.8 * math.sin(u * math.pi) if left <= 3 else 0)) * 4) / 4
                mask = word(str(left), size, "black", -0.5, W / 2, H / 2, 1.0)
                img *= (1 - 0.95 * halo(mask, 1.6))[..., None]
                paint(img, mask, mix(c("ffffff") * 2.6, mix(tone, c("ffffff"), 0.7) * 1.5, min(1, u * 3)))
                img += (halo(mask) * (1 - mask))[..., None] * tone * (0.35 * (1 - u))
                for side in (-1, 1):  # the seconds left, as bars closing in
                    for b in range(left):
                        x = 31.5 + side * (12 + b * 2.0)
                        img[14 if b % 2 else 1, int(np.clip(x, 0, 63))] += tone * 1.5
                frames.append(grade(img))
                continue
            g = f - zero
            img = _night(0.8)
            stars(img, 9, 20, t, rows=14, k=0.6)
            show.draw(img, f, 0.95)
            if g < 14:
                img += c("fff4e0") * 5 * (1 - g / 14) ** 2
            into = 1 - (1 - smooth(6, 34, g)) ** 1
            out = smooth(n - zero - 26, n - zero - 4, g)
            if into < 1:
                p = dust + fly * (1 - into) ** 2
                points(img, p[:, 0], p[:, 1], c("ffd060"), 0.9 * into)
            solid = float(smooth(0.7, 1, into) * (1 - out))
            title = titles[0 if g < 60 else (g - 60) // 40 % len(titles)]
            if solid > 0:
                img *= (1 - 0.8 * halo(title, 1.1) * solid)[..., None]
                beat = 1 + 0.25 * math.exp(-(g % 20) / 5)
                hue = (g // 60) % 3
                light, dark = ((c("ffe070"), c("ff6a00")), (c("ffc0e0"), c("ff0060")), (c("c0f0ff"), c("0060ff")))[hue]
                metal(img, title, (g * 1.9) % 110 - 12, light * 1.3 * beat, dark * beat, solid, 0.12)
            frames.append(grade(img))
        return frames, ms
    return film


FILMS = {"midnight": midnight(None), "paris": paris, "champagne": champagne, "sparkler": sparkler, "jackpot-2027": jackpot(2027), "midnight-2027": midnight(2027)}
