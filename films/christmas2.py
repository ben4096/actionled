"""Christmas films, second reel: indoors, and pure light."""
from __future__ import annotations

from PIL import ImageDraw, ImageFont

from engine import *

GOLD = c("ffb428")
SNOW_LIT = c("b8ccff")


def flames(k: float, f: int, x0: float, x1: float, base: float, height: float, noise: Noise) -> np.ndarray:
    """Fire between x0 and x1, standing on row base."""
    up = (base - YY) / height
    mid, half = (x0 + x1) / 2, (x1 - x0) / 2
    n = 0.6 * noise(XX / 2.6, YY / 3.4 + f * 0.16) + 0.4 * noise(XX / 1.3 + 9, YY / 1.8 + f * 0.30)
    heat = (1.15 - up * 1.05 - ((XX - mid) / half) ** 2 * (0.35 + 0.5 * np.clip(up, 0, 1)) + (n - 0.5) * 1.5) * k
    heat = np.clip(heat, 0, 1.4) * (YY < base) * (XX >= x0) * (XX < x1)
    return (heat ** 1.6)[..., None] * c("ff3a00") * 2.6 + (np.maximum(heat - 0.45, 0) ** 1.3)[..., None] * c("ffb010") * 4


SANTA = [
    [".....WR.", "...RRRR.", "..RRRRR.", "..WWWWW.", "..ssKsN.", "..WWWWW.", ".RRWWWR.", "RRRRWRRs", ".KKYYKK.", ".RRRRRR.", ".RR..RR.", ".KK..KKK"],
    [".....WR.", "...RRRR.", "..RRRRR.", "..WWWWW.", "..ssKsN.", "..WWWWW.", ".RRWWWR.", "RRRRWRRs", ".KKYYKK.", ".RRRRRR.", "..RRRR..", "..KKKK.."],
]
SANTA_COL = {"R": c("ff0808") * 1.1, "W": c("ffffff"), "s": c("ffa070"), "K": c("100808") * 0.4, "Y": GOLD * 1.6, "N": c("ff6040")}
SACK = ["..b..", ".bbb.", "bbbbb", "bbBbb", "bbbbb", ".bbb."]
CAT = ["k...k....", "kkkkk....", "keKek....", "kkpkkkkk.", ".kkkkkkkk", ".kwkkkkkk", ".k.kkkkk."]
CAT_ASLEEP = [".........", ".........", "k...k....", "kkkkkkkk.", "kKkKkkkkk", "kkpkkkkkk", ".kkkkkkkk"]
STOCKING = ["WW.", "RR.", "RR.", "RRR", ".RR"]
BIG_FIR = ["......g......", ".....ggd.....", "....gggdd....", ".....ggd.....", "....ggggd....", "...gggggdd...", "....gggdd....",
           "...gggggdd...", "..gggggggdd..", "...ggggggd...", "..ggggggggd..", ".ggggggggggd.", "ggggggggggddd", "......t......"]
BOX = ["y..y", ".yy.", "rryr", "rryr", "yyyy", "rryr"]


def living_room():
    """The fire dies down, Santa drops in, leaves the presents, and vanishes up the chimney."""
    n, ms = 380, 50
    noise, flick = Noise(41, 64, 64), Noise(42, 64, 4)
    snow = Snow(43, 60, n * ms / 1000)
    frames = []
    gifts = [(44, "ff1020", 165), (49, "2080ff", 176), (54, "10c030", 187), (59, "c020ff", 198)]
    key = [c("ff0808"), c("ffb800"), c("1860ff"), c("08ff30"), c("ff20c0")]
    for f in range(n):
        t = f / n
        fire = 1 - smooth(70, 92, f) + smooth(292, 312, f) + 0.9 * math.exp(-((f - 306) / 7) ** 2)
        fl = fire * (0.8 + 0.45 * float(flick(np.array([f * 0.23]), np.array([0.5]))[0]))
        show = smooth(6, 0, f) if f < 20 else 1.0  # presents from the previous round fade away at the start
        # light in the room
        tree_c = canvas(0)
        for k, col in enumerate(key):
            tree_c += lamp(53 + 3 * math.sin(k * 2.2), 4 + 2 * k, 4.5) * col * (0.10 + 0.10 * math.sin(TAU * t * 14 + k * 1.3))
        light = c("30387a") * 0.10 + lamp(31, 11, 9) * c("ff7a20") * 1.25 * fl + tree_c + lamp(53, 0, 5) * c("ffd060") * 0.15
        wall = canvas(c("9a3a30"))
        wall[:, ::4] = c("b05040")
        wall[12:13] = c("e0b080") * 0.6
        wall[13:] = c("8a4a20")
        wall[14:, 3::9] = c("40200c")
        img = wall * light * 0.9
        # window: the snowy night
        paint(img, box(2, 1, 14, 11), c("e8d0b0") * (light[6, 8] + 0.02))
        night = gradient([(1, c("081450")), (10, c("3050a0"))]) * 0.55
        stars(night, 8, 20, t, rows=8, k=0.7)
        snow.draw(night, t, 1.1)
        pane = box(3, 2, 13, 10)[..., None]
        img = img * (1 - pane) + night * pane
        paint(img, box(7.5, 2, 8.5, 10) + box(3, 5.5, 13, 6.5) * 0.8, c("e8d0b0") * (light[6, 8] + 0.02) * 0.8)
        paint(img, box(3, 9, 13, 10), SNOW_LIT * 0.5)
        # chimney piece
        stone = canvas(c("a09088"))
        stone[(YY.astype(int) % 3 == 0)] *= 0.55
        stone[(XX.astype(int) + (YY.astype(int) // 3) * 2) % 5 == 0] *= 0.6
        m = (box(20, 4, 43, 14) - box(25, 7, 38, 14))[..., None]
        img = img * (1 - m) + stone * (light * 0.75 + 0.01) * m
        hearth = box(25, 7, 38, 14)[..., None]
        img = img * (1 - hearth) + hearth * (c("201008") * 0.05 + lamp(31, 13, 4) * c("ff4000") * 0.35 * fl)
        paint(img, box(18, 3, 45, 4), c("c07840") * (light[4, 31] * 0.5 + 0.06))
        for k in range(14):  # garland on the mantelpiece
            gx = 18.5 + k * 2
            gy = 4 + 0.9 * abs(math.sin(k * 0.9))
            paint(img, disc(gx, gy, 0.6), c("0a7030") * 0.5)
            if k % 2:
                dot(img, gx, gy, key[k % 5], 0.5 + 1.8 * (0.5 + 0.5 * math.sin(TAU * t * 18 + k * 1.9)) ** 2)
        for cx in (21, 42):  # candles
            img[2, cx] = c("ffffff") * 0.5
            lick = 1.6 + 0.5 * math.sin(f * 0.9 + cx)
            img[1, cx] = c("ffa020") * lick * 1.6
            glow(img, cx, 1, 2.2, c("ff8010"), 0.20 * lick)
        if fire > 0.02:
            img += flames(fire, f, 26, 37, 14, 7.5, noise)
            for s in range(5):
                a = (f / 26 + s / 5) % 1
                dot(img, 31 + 4 * math.sin(s * 2.1 + a * 5), 12 - a * 5, c("ff8010"), 1.6 * (1 - a) * fire)
        paint(img, box(27, 13, 36, 14), c("401808") * (0.3 + fl) * 0.6)
        for sx, col in ((20, "ff1010"), (40, "10a030")):
            sprite(img, STOCKING, sx, 5, {"W": c("ffffff"), "R": c(col)}, light=light + 0.05)
        # the tree
        tl = light * 0.35 + 0.13
        sprite(img, BIG_FIR, 47, 1, {"g": c("10a045"), "d": c("06502a"), "t": c("704020")}, light=tl)
        k = 0
        for j, row in enumerate(BIG_FIR[:-1]):
            for i, ch in enumerate(row):
                if ch in "gd" and (i * 7 + j * j * 3 + j) % 9 == 0:
                    on = (0.5 + 0.5 * math.sin(TAU * (t * 16 + k * 0.23))) ** 2
                    img[1 + j, 47 + i] = key[k % 5] * (0.25 + 3.2 * on)
                    k += 1
        star = 2.4 + 0.9 * math.sin(f * 0.35)
        img[0, 53] = img[1, 53] = c("ffd050") * star
        img[1, 52] = img[1, 54] = c("ffb020") * star * 0.5
        glow(img, 53, 0.5, 3, c("ffc040"), 0.22 * star)
        # presents
        for gx, col, born in gifts:
            if f < 20:
                k_show, hop = show, 0
            elif f < born:
                continue
            else:
                k_show, hop = 1, 3 * math.exp(-(f - born) / 5) * abs(math.sin((f - born) * 0.55))
                a = (f - born) / 16
                if a < 1:
                    glow(img, gx + 2, 12, 2 + 4 * a, c("ffd060"), 1.3 * (1 - a) ** 2)
                    for s in range(9):
                        an = math.pi * (1 + s / 8)
                        dot(img, gx + 2 + math.cos(an) * 8 * a, 12 + math.sin(an) * 7 * a + 5 * a * a, c("ffe090"), 2.2 * (1 - a))
            if k_show > 0.05:
                sprite(img, BOX, gx, 10 - hop, {"r": c(col), "y": GOLD * 1.3}, light=np.clip(light + 0.35, 0, 1.3) * k_show)
        # the cat
        awake = 128 < f < 300
        tail = math.sin(f * 0.12)
        sprite(img, CAT if awake else CAT_ASLEEP, 3, 8, {"k": c("d07020"), "K": c("301004"), "e": c("60ff40") * 2.2, "p": c("ff8080"),
                                                         "w": c("ffffff")}, light=light * 1.3 + 0.22)
        line(img, 11.5, 14, 14 + tail, 12.2 - tail * 1.3, c("d07020") * (light[13, 12] * 1.3 + 0.22), 1.2)
        paint(img, box(1, 15, 14, 16), c("b01030") * (light[14, 8] + 0.05))
        # soot, then boots, then Santa
        if 78 <= f < 150:
            for s in range(16):
                a = (f - 78) / 30 - s * 0.05
                if 0 < a < 1:
                    glow(img, 31 + 6 * math.sin(s * 2.4) * a, 8 + 6 * min(1, a * 1.6), 0.8 + 1.8 * a, c("8090b0"), 0.16 * (1 - a))
        sack = c("a06a30")
        sx = sy = None
        step, flip = 0, False
        if 96 <= f < 268:
            if f < 118:  # sliding down the flue
                sx, sy = 28, 3 + (f - 96) / 8 - 11 + 0 if f < 100 else mix(-8, 3, ease_out_bounce((f - 96) / 22))
            elif f < 130:
                sx, sy = 28, 3
            elif f < 158:
                sx, sy, step = mix(28, 37, (f - 130) / 28), 3, (f // 4) % 2
            elif f < 214:
                sx, sy = 37, 3 + (1 if (f - 158) % 11 < 4 else 0)
            elif f < 242:
                sx, sy, step, flip = mix(37, 28, (f - 214) / 28), 3, (f // 4) % 2, True
            else:
                sx, sy = 28, 3
            vanish = smooth(252, 266, f)
            before = img.copy()
            lit = np.clip(light * 0.8 + 0.42, 0, 1.2)
            if f < 214:
                sprite(img, SACK, sx - 3, sy + 4, {"b": sack, "B": sack * 0.5}, light=lit)
            sprite(img, SANTA[step], sx, sy, SANTA_COL, flip=flip, light=lit)
            if f < 118:  # still inside: only the hearth shows him
                img = np.where(hearth > 0.5, img, before)
            img = img * (1 - vanish) + before * vanish
        if 248 <= f < 300:  # up the chimney in a swirl of gold
            for s in range(46):
                a = (f - 248 - s * 0.45) / 24
                if 0 < a < 1:
                    r = 5.5 * (1 - a * 0.8)
                    dot(img, 32 + r * math.cos(s * 1.7 + a * 9), 14 - 15 * a ** 1.4 + 1.5 * math.sin(s * 1.7 + a * 9),
                        mix(c("ffd050"), c("ffffff"), (s % 3) / 3), 3.2 * math.sin(math.pi * a) ** 0.7)
            glow(img, 32, 11 - (f - 248) * 0.2, 5, c("ffb030"), 0.8 * math.sin(math.pi * (f - 248) / 52))
        frames.append(grade(img, exposure=1.15))
    return frames, ms


LETTERS = {
    "C": [".####.", "######", "##..##", "##....", "##....", "##....", "##..##", "######", ".####."],
    "H": ["##..##", "##..##", "##..##", "######", "######", "##..##", "##..##", "##..##", "##..##"],
    "R": ["#####.", "######", "##..##", "##..##", "#####.", "####..", "##.##.", "##..##", "##..##"],
    "I": ["##"] * 9,
    "S": [".####.", "######", "##..##", "###...", ".####.", "...###", "##..##", "######", ".####."],
    "T": ["######", "######"] + ["..##.."] * 7,
    "M": ["##...##", "###.###", "#######", "#######", "##.#.##", "##...##", "##...##", "##...##", "##...##"],
    "A": ["..##..", ".####.", "##..##", "##..##", "######", "######", "##..##", "##..##", "##..##"],
}


def _pixel_word(text: str) -> np.ndarray:
    """The same, in crisp pixels, for a word that only just fits."""
    out = np.zeros((H, W))
    x = (W - sum(len(LETTERS[ch][0]) + 1 for ch in text) + 1) // 2
    for ch in text:
        for j, row in enumerate(LETTERS[ch]):
            for i, px in enumerate(row):
                out[3 + j, x + i] = px == "#"
        x += len(LETTERS[ch][0]) + 1
    return out


def _word(text: str, size: int, spacing: float = 0) -> np.ndarray:
    """A word in soft type, centred: (H, W) coverage."""
    font = ImageFont.truetype("C:/Windows/Fonts/georgiab.ttf", size * 4)
    img = Image.new("L", (W * 4, H * 4), 0)
    d = ImageDraw.Draw(img)
    total = sum(d.textlength(ch, font=font) + spacing * 4 for ch in text) - spacing * 4
    x = (W * 4 - total) / 2
    left, top, right, bottom = d.textbbox((0, 0), text.upper(), font=font)
    for ch in text:
        d.text((x, H * 2 - (top + bottom) / 2), ch, font=font, fill=255)
        x += d.textlength(ch, font=font) + spacing * 4
    return np.asarray(img, float).reshape(H, 4, W, 4).mean((1, 3)) / 255


def magic():
    """A snowstorm gathers into MERRY, then CHRISTMAS, in liquid gold."""
    n, ms = 260, 50
    rng = np.random.default_rng(12)
    words = [_word("MERRY", 14, 0.4), _pixel_word("CHRISTMAS")]
    count = 520
    spots = []
    for m in words:
        ys, xs = np.nonzero(m > 0.25)
        p = m[ys, xs] / m[ys, xs].sum()
        pick = rng.choice(len(xs), count, p=p)
        spots.append(np.stack([xs[pick] + rng.uniform(-0.3, 0.3, count), ys[pick] + rng.uniform(-0.3, 0.3, count)], 1))
    home = np.stack([rng.uniform(-6, W + 6, count), rng.uniform(-4, H + 4, count)], 1)
    ph, late, fall = rng.random(count) * TAU, rng.random(count), rng.integers(1, 3, count)
    bokeh = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(2, 4.5), rng.random() * TAU, i % 4) for i in range(13)]
    hues = [c("ff2010"), c("ff9010"), c("20a040"), c("2050ff")]
    frames = []

    def gathered(f, a, b, leave, gone):
        """0 free, 1 in place, for each particle."""
        into = np.clip((f - a - late * 16) / (b - a - 16), 0, 1)
        out = np.clip((f - leave - late * 5) / (gone - leave - 5), 0, 1)
        return into * into * (3 - 2 * into), out

    for f in range(n):
        t = f / n
        img = gradient([(0, c("140418")), (9, c("2a0818")), (15, c("3a1010"))]) * 0.25
        for bx, by, br, bp, hue in bokeh:  # out-of-focus lights far behind
            d = np.hypot(XX - bx - 2 * math.sin(TAU * t + bp), YY - by)
            img += (np.clip(br - d, 0, 1) * (0.6 + 0.4 * np.clip(d / br, 0, 1)))[..., None] * hues[hue] * (
                0.10 + 0.07 * math.sin(TAU * t * 2 + bp))
        free = home + np.stack([4 * np.sin(TAU * t * fall + ph), np.zeros(count)], 1)
        free[:, 1] = (home[:, 1] + 4 + (H + 8) * fall * t * 2) % (H + 8) - 4
        pos, col, power = free.copy(), np.tile(c("c8d8ff"), (count, 1)), 0.02 + 0.6 * late ** 7
        for w, (a, b, leave, gone) in enumerate(((8, 52, 96, 118), (112, 158, 232, 256))):
            into, out = gathered(f, a, b, leave, gone)
            if f < a or f > gone:
                continue
            swirl = (1 - into) * 7
            ang = ph + into * 5 + f * 0.09
            target = spots[w] + np.stack([np.cos(ang) * swirl * 1.6, np.sin(ang) * swirl * 0.7], 1)
            p = free * (1 - into[:, None]) + target * into[:, None]
            boom = spots[w] - np.array([W / 2, H / 2])  # then everything bursts out
            p = p + boom * (out[:, None] * 1.5) + np.stack([np.cos(ph), np.sin(ph)], 1) * (out * 13)[:, None]
            k = into * (1 - out)
            pos = np.where((into > 0)[:, None], p, pos)
            col = col * (1 - into[:, None]) + mix(GOLD, c("fff0c0"), 0.2) * into[:, None]
            power = np.where(into > 0, power * (1 - into) + into * (0.55 * (1 - out) ** 2), power)
            solid = float(smooth(0.75, 1.0, k.mean()))
            if solid > 0:  # liquid gold: a moving reflection across the letters, snow on top
                m = words[w]
                shine = np.exp(-(((XX + YY * 0.8) - ((f - b + 10) * 2.4 % 110) + 12) / 4.5) ** 2)
                ramp = np.clip((YY - 2) / 11, 0, 1)[..., None]
                gold = mix(c("ffd860") * 1.15, c("c04a00") * 0.9, ramp) + c("ffffff") * 3.0 * shine[..., None]
                img = img * (1 - m[..., None] * solid) + gold * (m * solid)[..., None]
                img += _halo(m)[..., None] * c("ff8010") * 0.16 * solid
                cap = np.clip(m - np.vstack([np.zeros((1, W)), m[:-1]]) - 0.3, 0, 1)
                grow = float(smooth(b, b + 34, f))
                img += (np.vstack([cap[1:], np.zeros((1, W))]) * grow * solid)[..., None] * c("dfe8ff") * 1.1
                power = power * (1 - solid)
                for s in range(5):  # glints
                    g = spots[w][(f // 7 * 5 + s * 91) % count]
                    tw = math.sin(math.pi * (f % 7) / 7)
                    for dx, dy, gk in ((0, 0, 3), (1, 0, .9), (-1, 0, .9), (0, 1, .9), (0, -1, .9)):
                        dot(img, round(g[0]) + dx, round(g[1]) + dy, c("fff4d0"), gk * tw * solid)
            if out.max() > 0:
                glow(img, W / 2, H / 2, 10 + 34 * out.mean(), c("ffa030"), 0.9 * (1 - out.mean()) ** 3 * (out.mean() > 0.01))
        for i in range(count):
            dot(img, pos[i, 0], pos[i, 1], col[i], power[i])
        frames.append(grade(img))
    return frames, ms


def _halo(m):
    from engine import _blur
    return np.clip(_blur(m[..., None], 2.2)[..., 0] * 2, 0, 1)


def baubles():
    """Glass balls the size of the panel, with a whole room reflected in each."""
    n, ms = 240, 50
    rng = np.random.default_rng(7)
    balls = [(7, 8.6, 6.0, "ff0818", 1, 0.0), (21.5, 6.4, 5.0, "ffb010", 1, 1.4), (35, 9.4, 6.3, "0a50ff", 1, 2.9),
             (48.5, 6.6, 5.2, "08c040", 1, 4.0), (60, 9.6, 5.6, "e010a0", 1, 5.3)]
    bokeh = [(rng.uniform(-2, W + 2), rng.uniform(-2, H + 2), rng.uniform(1.6, 3.6), rng.random() * TAU, i % 5) for i in range(22)]
    snow = Snow(17, 26, n * ms / 1000)
    needles = Noise(3, 64, 16)
    frames = []
    for f in range(n):
        t = f / n
        img = (canvas(c("06301a")) * (0.12 + 0.35 * needles(XX * 0.9 + YY * 0.5, YY * 0.8 - XX * 0.2)[..., None]))
        for bx, by, br, bp, hue in bokeh:
            d = np.hypot(XX - bx, YY - by)
            on = 0.5 + 0.5 * math.sin(TAU * t * (2 + hue % 3) + bp)
            img += np.clip(br + 0.5 - d, 0, 1)[..., None] * FESTIVE[hue] * (0.05 + 0.34 * on * on)
        for x, y, r, col, laps, ph in balls:
            swing = 0.16 * math.sin(TAU * t * 2 * laps + ph)
            bx, by = x + math.sin(swing) * (y + 4), y + 0.5 * math.cos(TAU * t * 2 + ph)
            line(img, x, -1, bx, by - r - 1, GOLD, 0.35)
            paint(img, box(bx - 1, by - r - 1.2, bx + 1.4, by - r + 0.6), GOLD * 1.1)
            nx, ny = (XX - bx) / r, (YY - by) / r
            rr = nx * nx + ny * ny
            nz = np.sqrt(np.maximum(1 - rr, 0))
            rx, ry = 2 * nz * nx, 2 * nz * ny  # where each point of the glass looks
            base = c(col)
            shade = 0.05 + 0.7 * np.clip(0.55 * nz - 0.5 * ny - 0.35 * nx, 0, 1)
            ball = shade[..., None] * base
            turn = TAU * t + ph
            for k in range(7):  # the fairy lights of the room glide over the glass
                a = turn + k * TAU / 7
                lx, ly = math.sin(a) * 0.95, 0.28 * math.sin(a * 2 + k) - 0.05
                if math.cos(a) > -0.2:
                    ball += np.exp(-((rx - lx) ** 2 + (ry - ly) ** 2) / 0.035)[..., None] * (
                        FESTIVE[k % 5] * 0.5 + c("ffd890") * 0.7) * 1.5
            window = np.exp(-((rx + 0.85) / 0.30) ** 4 - ((ry + 0.80) / 0.36) ** 4)
            ball += window[..., None] * c("e8f0ff") * 2.4
            ball += (np.clip(rr, 0, 1) ** 5)[..., None] * mix(base, c("ffffff"), 0.2) * 0.35  # bright rim
            belt = np.exp(-((ny + 0.05 * np.sin(nx * 6 + turn * 2)) / 0.13) ** 2) * (0.5 + 0.5 * np.sin(np.arcsin(
                np.clip(nx / np.sqrt(np.maximum(1 - ny * ny, 0.05)), -1, 1)) * 5 + turn * 2) > 0.35)
            ball += belt[..., None] * GOLD * (0.25 + 0.75 * nz[..., None]) * 0.9
            cover = np.clip((1 - np.sqrt(rr)) * r + 0.5, 0, 1)
            glow(img, bx, by, r * 1.35, base, 0.10)
            paint(img, cover, ball)
            g = 0.5 + 0.5 * math.sin(TAU * t * 5 + ph * 3)
            for dx, dy, gk in ((0, 0, 4), (1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1)):
                dot(img, round(bx - r * 0.42) + dx, round(by - r * 0.45) + dy, c("ffffff"), gk * g ** 6)
        snow.draw(img, t, 0.9)
        frames.append(grade(img))
    return frames, ms


def lights():
    """An old-fashioned garland puts on a show over the snow."""
    n, ms = 280, 50
    snow = Snow(27, 36, n * ms / 1000, wind=4)
    cols = [c("ff0a08"), c("ffa000"), c("08e030"), c("1050ff"), c("ff10b0")]
    bulbs = 11
    frames = []
    for f in range(n):
        t = f / n
        img = gradient([(0, c("040a30")), (12, c("101c58"))]) * 0.28
        stars(img, 19, 18, t, rows=7, k=0.6)
        snow.draw(img, t, 0.6, near=False)
        sway = 0.9 * math.sin(TAU * t * 3)
        cable = []
        for x in range(W):
            u = (x % 21.4) / 21.4
            cable.append(1.2 + 3.4 * (1 - (2 * u - 1) ** 2) + sway * 0.25 * math.sin(math.pi * u))
            dot(img, x, cable[-1], c("104020"), 0.9)
            if 0.15 < u < 0.85:
                dot(img, x, cable[-1] - 1, c("c8d8ff"), 0.22)
        show = f // 56  # five numbers of 56 frames
        p = (f % 56) / 56
        light = canvas()
        for k in range(bulbs):
            x = 2.2 + k * (W - 4) / (bulbs - 1)
            y = cable[min(W - 1, int(x))] + 1
            lean = sway * 0.5 * math.sin(k * 0.8 + TAU * t * 3)
            if show == 0:  # one colour after the other
                on = math.exp(-((((p * 2 * bulbs - k) % bulbs) / 2.2) ** 2)) * 1.3 + 0.12
                col = cols[k % 5]
            elif show == 1:  # rainbow wave
                a = k / bulbs - p * 2
                col = np.array([max(0, math.cos(TAU * (a + s / 3))) ** 1.5 for s in range(3)]) + 0.02
                on = 1.0
            elif show == 2:  # from the middle outwards, twice
                d = abs(k - (bulbs - 1) / 2) / ((bulbs - 1) / 2)
                on = 0.1 + 1.4 * math.exp(-((d - (p * 2 % 1) * 1.4) / 0.22) ** 2)
                col = cols[(int(p * 2) * 2 + 1) % 5]
            elif show == 3:  # every other one, faster and faster
                beat = int((p * 3.4) ** 2)
                on = 1.1 if (k + beat) % 2 else 0.08
                col = cols[0] if k % 2 else cols[2]
            else:  # and all together, to a great flash
                on = 0.25 + 1.2 * p ** 2 + (1.8 * math.exp(-((p - 0.86) / 0.05) ** 2))
                on *= 1 - smooth(0.9, 1.0, p) * 0.85
                col = mix(cols[k % 5], c("ffd890"), float(smooth(0.6, 0.9, p)))
            paint(img, box(x - 1, y - 0.2, x + 1, y + 0.9), c("207040") * 0.5)
            glass = np.clip(1.15 - np.hypot((XX - x - lean) / 1.55, (YY - y - 2.6) / 2.3), 0, 0.45) / 0.45
            paint(img, glass, col * (0.10 + 2.2 * on))
            dot(img, x + lean - 0.5, y + 2.0, c("ffffff"), 0.25 + 1.6 * on)
            light += np.exp(-((XX - x - lean) ** 2 + (YY - y - 2.6) ** 2) / 15)[..., None] * col * on * 0.42
            # each bulb lights the snow below it
            light += (np.exp(-((XX - x) / 4.2) ** 2) * np.clip(YY - 12, 0, 1) * (0.75 + 0.25 * (YY == 13)))[..., None] * col * on * 0.75
        ground = 13.2 + 0.8 * np.sin(XX[0] / 9) + 0.5 * np.sin(XX[0] / 4 + 2)
        paint(img, np.clip(YY - ground[None] + 0.5, 0, 1), SNOW_LIT * 0.17)
        img += light
        snow.draw(img, t, 1.0, near=True)
        frames.append(grade(img, bloom=0.5))
    return frames, ms


FILMS = {"living-room": living_room, "magic": magic, "baubles": baubles, "lights": lights}
