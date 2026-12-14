"""Three films for St David's Day, 1 March: daffodils waking up, a whole valley of them, and the dragon."""
from __future__ import annotations

from PIL import Image, ImageDraw

from engine import _blur
from seasons import _bird, _loop, gather
from titles import *

GOLD, AMBER, LEAF = c("ffd800"), c("ff6400"), c("2c9c28")


def daffodil(img, x: float, y: float, r: float, opened: float = 1.0, turn: float = 0.0, look=(0.0, 0.0), light=1.0, k: float = 1.0) -> None:
    """Six petals and a trumpet pointing towards look; r in pixels."""
    if k <= 0 or opened <= 0.02:
        return
    reach = math.ceil(r * max(1, opened)) + 1
    x0, x1 = max(0, math.floor(x) - reach), min(W, math.floor(x) + reach + 2)
    y0, y1 = max(0, math.floor(y) - reach), min(H, math.floor(y) + reach + 2)
    if x0 >= x1 or y0 >= y1:
        return
    n = 4
    v, u = np.mgrid[y0 * n:y1 * n, x0 * n:x1 * n]
    u, v = ((u + 0.5) / n - 0.5 - x) / r, ((v + 0.5) / n - 0.5 - y) / r
    far = min(0.8, math.hypot(*look))
    if far > 0.01:  # seen from the side, the petals are flatter that way
        lx, ly = look[0] / far, look[1] / far
        along = (u * lx + v * ly) * (1 / math.sqrt(1 - far * far) - 1)
        pu, pv = u + along * lx, v + along * ly
    else:
        pu, pv = u, v
    rho, ang = np.hypot(pu, pv), np.arctan2(pv, pu) - turn
    wave = np.cos(3 * ang)
    lobe = np.abs(wave)
    edge = opened * (0.5 + 0.5 * lobe ** 0.55)
    petal = rho < edge
    tone = mix(c("ffa800"), c("ffe81c"), np.clip(rho / np.maximum(edge, 1e-6), 0, 1)[..., None])
    tone = tone * ((0.5 + 0.5 * lobe ** 1.5) * np.where(wave > 0, 1.0, 0.72) * (0.92 - 0.22 * v))[..., None]
    tu, tv = u - look[0] * 0.5, v - look[1] * 0.5
    tr, ta = np.hypot(tu, tv), np.arctan2(tv, tu)
    cup = 0.43 * opened ** 0.5 * (1 + 0.07 * np.cos(8 * ta))
    throat = np.clip(tr / cup, 0, 1)[..., None]
    horn = np.where(throat > 0.66, c("ff7a08") * 1.25, mix(c("8c1c00"), c("e84400"), throat / 0.66))
    horn = np.where(throat < 0.25, c("ffc020"), horn)
    cover = petal | (tr < cup)
    color = np.where((tr < cup)[..., None], horn, tone) * cover[..., None]
    shrink = lambda a: a.reshape(y1 - y0, n, x1 - x0, n, -1).mean((1, 3))  # noqa: E731
    part = img[y0:y1, x0:x1]
    part *= 1 - shrink(cover.astype(float)) * k
    part += shrink(color) * light * k


def stalk(img, x0, y0, x1, y1, color, k=1.0, wide=0.9) -> None:
    """A curved stem from the ground to the flower."""
    cover = np.zeros((H, W, 3))
    mx, my = x0, mix(y0, y1, 0.6)
    px, py = x0, y0
    for s in range(1, 9):
        t = s / 8
        qx = (1 - t) ** 2 * x0 + 2 * t * (1 - t) * mx + t * t * x1
        qy = (1 - t) ** 2 * y0 + 2 * t * (1 - t) * my + t * t * y1
        line(cover, px, py, qx, qy, np.ones(3), wide)
        px, py = qx, qy
    paint(img, np.clip(cover[..., 0], 0, 1) * k, color)


def _bee(img, f, x, y) -> None:
    for side in (0, 1):
        dot(img, x - 0.3 + side, y - 1.2, c("c0e0ff"), 0.5 + 0.5 * ((f + side) % 2))
    i, j = round(x), round(y)
    for dx, col in ((-1, c("ffb000") * 1.2), (0, c("201000")), (1, c("ffc000") * 1.4)):
        if 0 <= i + dx < W and 0 <= j < H:
            img[j, i + dx] = col


def daffodils():
    """A March shower, then five bulbs wake up and throw their trumpets open, one after the other."""
    n, ms = 372, 50
    rng = np.random.default_rng(31)
    #        x    y    r   up  opens  turn  look
    beds = [(21.5, 9.5, 3.5, 46, 176, 0.2, (0.15, 0.1)), (44.5, 9.2, 3.4, 52, 184, 0.5, (-0.2, 0.1)),
            (9.5, 7.2, 5.0, 34, 152, 0.1, (0.28, 0.12)), (55.5, 7.0, 5.0, 40, 164, 0.35, (-0.3, 0.1)), (32.5, 6.6, 6.3, 26, 134, 0.26, (0.0, 0.06))]
    rain = [(rng.uniform(0, W + 8), rng.random(), rng.uniform(0.8, 1.5), rng.uniform(0.3, 1)) for _ in range(60)]
    dust = np.stack([rng.normal(32, 22, 260), rng.normal(8, 4, 260)], 1)
    raw = []
    for f in range(n):
        wet = float(1 - smooth(70, 118, f))
        day = float(smooth(60, 150, f))
        img = mix(gradient([(0, c("0c1428")), (14, c("2c3c58"))]) * 0.5, gradient([(0, c("0440c8")), (9, c("2c90f0")), (14, c("90d8ff"))]) * 0.36, day)
        sx, sy = 50 - 0.03 * f, 22 - 20 * float(smooth(60, 200, f))
        d, ang = np.hypot(XX - sx, YY - sy), np.arctan2(YY - sy, XX - sx)
        img += ((0.6 + 0.4 * np.sin(ang * 11 + f * 0.04)) * np.exp(-d / 9))[..., None] * c("ffb838") * 0.7 * day
        paint(img, np.clip(YY - 13.6 + 0.3 * np.sin(XX * 0.7), 0, 1), mix(c("2a1608"), c("3c7c14"), day) * (0.5 + 0.2 * day))
        for x, ph, v, b in rain:  # the shower, and its splashes
            q = (f * 0.055 * v + ph) % 1
            yy = q * 17 - 1
            line(img, x - q * 4, yy - 2, x - q * 4 - 0.6, yy, c("80b0ff"), 0.42 * b * wet)
            if q > 0.84:
                dot(img, x - q * 4 + 1.2 * (q - 0.84) * 8, 13 - 6 * (q - 0.84), c("a0c8ff"), 0.5 * wet * b)
        light = 0.45 + 0.5 * day
        for i, (x, y, r, up, at, turn, look) in enumerate(beds):
            g = float(smooth(up, up + 82, f))
            if g <= 0:
                continue
            blow = (0.45 + 0.25 * day) * math.sin(f * 0.075 + x * 0.12) + 0.25 * math.sin(f * 0.17 + i)
            hx, hy = x + blow * g, mix(15, y, g)
            for side in (-1, 1):  # leaves
                tall = g * (5.6 + i % 2 + r * 0.35)
                stalk(img, x + side * 1.6, 15.5, x + side * (2.6 + 1.6 * g) + blow * 0.7, 15 - tall, mix(c("30b040"), c("186c28"), (side + 1) / 2) * light * 0.7)
            stalk(img, x, 15.5, hx, hy + 0.6, c("48c030") * light * 0.75, 1.0, 1.0 if r > 4 else 0.8)
            pop = (f - at) / 22
            o = 0.0 if pop <= 0 else 1 - math.exp(-4.2 * pop) * math.cos(6.5 * pop)  # springs open, a little too far
            if o < 0.6:  # the bud: green, then swollen with yellow
                swell = float(smooth(up + 50, at, f))
                rb = 0.7 + r * 0.22 * swell
                bud = np.clip(1.4 - np.hypot((XX - hx) / rb, (YY - hy) / (rb * 1.7)), 0, 1)
                paint(img, bud * (1 - o / 0.6), mix(c("40a828"), c("ffd010"), swell ** 2) * light)
            if o > 0:
                daffodil(img, hx, hy, r, o, turn + 0.07 * math.sin(f * 0.06 + i), (look[0] + 0.06 * blow, look[1]), light * 1.05)
                flash = math.exp(-max(0, f - at) / 5)
                glow(img, hx, hy, r * 1.3, c("ffc830"), 0.9 * flash)
                for s in range(16):  # pollen
                    q = (f - at) / (26 + s % 5 * 4)
                    if 0 < q < 1:
                        a = s * 2.4 + i
                        dot(img, hx + math.cos(a) * (r * 0.4 + 11 * q ** 0.6), hy + math.sin(a) * (r * 0.4 + 6 * q ** 0.6) + 2 * q * q, c("ffe060"), 1.5 * (1 - q))
        for k, (at, tx) in enumerate(((198, 33), (214, 10))):  # bees come to see
            u = f - at
            if 0 < u < 84:
                near = math.sin(math.pi * min(1, u / 84))
                _bee(img, f, mix(70 if k == 0 else -6, tx, near) + 2 * math.sin(u * 0.16), 4.5 - k + 2.4 * math.sin(u * 0.11 + k))
        drift = dust + np.stack([2 * np.sin(f * 0.05 + dust[:, 1]), np.sin(f * 0.07 + dust[:, 0])], 1)
        gather(img, f, "ST DAVID'S", drift, c("ffd840"), 246, 280, 312, 324, c("fff0a0") * 1.35, c("ff9000"), seed=7, swirl=8)
        gather(img, f, "DAY", drift, c("ffd840"), 308, 330, 352, 368, c("fff0a0") * 1.35, c("ff9000"), seed=8, swirl=6)
        raw.append(img)
    return [grade(i) for i in _loop(raw, 14)], ms


def _castle(img, x: float, base: float, color, lit: float) -> None:
    for dx, w, h in ((0, 3, 4.2), (3, 5, 2.6), (8, 3, 5.0), (11, 4, 2.4), (15, 2, 3.6)):
        paint(img, box(x + dx, base - h, x + dx + w, base + 1), color)
    for dx, h in ((0, 5), (2, 5), (4, 3.4), (6, 3.4), (8, 5.8), (10, 5.8), (12, 3.2), (14, 3.2), (15, 4.4)):  # battlements
        paint(img, box(x + dx, base - h, x + dx + 1, base - h + 1), color)
    for dx, dy in ((1, 2.4), (9, 3.2), (5, 1.2)):
        dot(img, x + dx, base - dy, c("ffb040"), 1.1 * lit)


def valley():
    """Flying low over a valley at sunrise: wherever the light gets, the buds turn into gold."""
    n, ms = 330, 50
    rng = np.random.default_rng(12)
    deep, count, speed = 26.0, 1000, 26.0 / 110  # the field repeats three times in the film: it loops
    field = [(rng.uniform(-13, 13) if i % 2 else rng.uniform(-60, 60), rng.random() * deep, rng.uniform(0.8, 1.15), rng.random() * TAU, rng.uniform(-0.3, 0.3)) for i in range(count)]
    mist, hills = Noise(5, 16, 4), Noise(6, 32, 2)
    petals = [(rng.uniform(0, 80), rng.uniform(1, 14), rng.uniform(0.5, 1.3), rng.random() * TAU) for _ in range(34)]
    raw = []
    for f in range(n):
        sun = float(smooth(10, 120, f))
        bank = 0.9 * math.sin(TAU * f / n)
        sky = 6.6 + 0.5 * math.sin(TAU * f / n * 2)
        img = mix(gradient([(0, c("080c30")), (7, c("582c60"))]) * 0.5, gradient([(0, c("1c50c0")), (4, c("ff9858")), (7, c("ffd880"))]) * 0.42, sun)
        stars(img, 12, 26, f / n, rows=5, k=0.7 * (1 - sun))
        sx, sy = 40 - bank * 3, sky + 3.5 - 6 * sun
        d, ang = np.hypot(XX - sx, YY - sy), np.arctan2(YY - sy, XX - sx)
        img += ((0.6 + 0.4 * np.sin(ang * 13 + f * 0.05)) * np.exp(-d / 8))[..., None] * c("ffa030") * (0.25 + 0.75 * sun)
        paint(img, disc(sx, sy, 2.4), c("ffe890") * (0.6 + 1.6 * sun))
        for layer, (tall, dim) in enumerate(((3.6, 0.26), (2.2, 0.42))):  # mountains
            top = sky + 0.6 - tall * hills(XX[0] / (7 - layer * 2) + layer * 9 - bank * (0.3 + layer * 0.4), np.full(W, 0.5 + layer))
            paint(img, np.clip(YY - top + 0.5, 0, 1), mix(c("302868"), (c("7c5890"), c("2c7848"))[layer], sun) * dim)
            if layer == 0:
                _castle(img, 8 - bank * 3, sky - 0.6, mix(c("181030"), c("583c50"), sun) * 0.4, 1 - 0.6 * sun)
        for k in range(3):
            _bird(img, f + k * 3, (f * 0.3 + k * 4) % 90 - 10, 1.5 + k * 0.9, c("201828"), 0.4)
        ground = np.clip(YY - sky, 0, 1)
        depth = 1 / np.maximum(YY - sky + 0.4, 0.4)
        stripes = 0.8 + 0.2 * np.sin(depth * 18 + f * speed * 2.5 + XX * 0.1)
        paint(img, ground, mix(c("103c20"), c("38a020"), sun) * (0.34 * stripes)[..., None])
        seen = []
        for x, z, size, ph, tilt in field:
            zz = (z - f * speed) % deep + 0.75
            seen.append((zz, x, size, ph, tilt))
        seen.sort(reverse=True)
        front = 27 * float(1 - smooth(35, 140, f))  # the light comes down from the far end
        for zz, x, size, ph, tilt in seen:
            scale = 7.2 / zz
            px = 32 + (x - bank * 1.6) * scale * 0.8 - bank * 2
            if not -8 < px < 72:
                continue
            py = sky + 5.4 / zz + 0.25 * scale * 0.2 * math.sin(f * 0.12 + ph)
            near = float(smooth(deep, deep - 5, zz)) * float(smooth(0.75, 1.05, zz))  # no popping in or out
            o = float(smooth(front - 2.5, front + 1, zz))
            o *= float(1 - smooth(n - 40, n - 14, f + zz * 0.4)) if f > n - 60 else 1
            light = (0.4 + 0.55 * sun) * (0.65 + 0.35 * min(1, 5 / zz))
            r = 0.68 * scale * size * 0.8
            if r > 1.3:
                stalk(img, px + 0.3 * r, py + r * 2.4, px, py, c("38b028") * light * 0.7, near, 1.0)
                if o < 0.9:
                    paint(img, disc(px, py, r * 0.35) * near * (1 - o), c("70c028") * light)
                daffodil(img, px, py, r, o, ph, (tilt, 0.1), light, near)
            else:
                i, j = round(px), round(py)
                if 0 <= i < W and 0 <= j < H:
                    k = near * min(1, 0.35 + r)
                    img[j, i] = mix(img[j, i], mix(c("58b828") * 0.5, GOLD if ph > 1.2 else c("ff9c08"), o) * light * 1.1, k)
        fog = mist(XX / 7 + f * 0.04, YY / 3) * np.exp(-((YY - sky - 0.5) / 1.5) ** 2)
        img += fog[..., None] * mix(c("8088c0"), c("ffd0a0"), sun) * 0.24
        for x, y, v, ph in petals:  # blown past the lens
            q = (x - f * v * 1.3) % 84 - 10
            dot(img, q, y + 1.4 * math.sin(f * 0.1 + ph), c("ffd820"), 0.9 * sun * (0.5 + 0.5 * math.sin(f * 0.3 + ph)))
        start = np.stack([np.linspace(0, W, 240), 9 + 5 * np.sin(np.arange(240) * 2.4)], 1)
        gather(img, f, "DEWI SANT", start, c("ffe040"), 214, 250, 290, 314, c("ffffff") * 1.5, c("ffa000") * 1.1, seed=9, swirl=9)
        raw.append(img)
    return [grade(i) for i in _loop(raw, 14)], ms


def dragon_shape(f: float, jaw: float, size: float = 1.0, beat: float = 0.36, proud: float = 0.0):
    """Masks (body, near wing, far wing, bones, belly) of the dragon, looking left, its chest in (32, 8)."""
    k = 8
    sheets = [Image.new("L", (W * k, H * k), 0) for _ in range(5)]
    body, near, far, bones, belly = (ImageDraw.Draw(s) for s in sheets)
    bob = 0.7 * math.sin(f * beat - 1.9)
    at = lambda x, y: ((32 + x * size + 0.5) * k, (8 + (y + bob) * size + 0.5) * k)  # noqa: E731

    def blob(d, x, y, r):
        px, py = at(x, y)
        r *= k * size
        d.ellipse((px - r, py - r, px + r, py + r), fill=255)

    spine = [(-9.4, -3.0, 0.9), (-7.6, -3.7, 0.85), (-5.8, -3.2, 0.95), (-4.4, -1.6, 1.25), (-2.6, -0.1, 1.75), (0, 0.4, 1.85), (2.8, 0.4, 1.6),
             (5.2, 0.3, 1.2), (7.6, 0.2, 0.8), (10, 0, 0.6), (12.4, 0, 0.45), (14.6, 0, 0.4)]
    pts = [(x, y + (0.0 if x < 4 else (x - 4) * 0.2 * math.sin(f * beat * 0.8 - x * 0.42)), r) for x, y, r in spine]
    for (xa, ya, ra), (xb, yb, rb) in zip(pts, pts[1:]):
        for s in range(8):
            t = s / 8
            blob(body, mix(xa, xb, t), mix(ya, yb, t), mix(ra, rb, t))
            if -5 < xa < 5:
                blob(belly, mix(xa, xb, t) - 0.2, mix(ya, yb, t) + mix(ra, rb, t) * 0.62, 0.42)
    tx, ty, _ = pts[-1]
    body.polygon([at(tx - 0.4, ty - 1.7), at(tx + 2.8, ty - 0.2), at(tx - 0.4, ty + 1.5), at(tx + 0.4, ty)], fill=255)  # the barb
    hx, hy = pts[0][:2]
    body.polygon([at(hx + 0.8, hy - 1.1), at(hx - 3.0, hy - 0.9), at(hx - 3.3, hy - 0.1), at(hx + 0.5, hy + 0.4)], fill=255)  # snout
    body.polygon([at(hx + 0.6, hy + 0.1), at(hx - 2.5, hy + 0.5 + 1.2 * jaw), at(hx - 2.2, hy + 1.1 + 1.3 * jaw), at(hx + 0.8, hy + 1.0)], fill=255)
    body.polygon([at(hx - 0.2, hy - 0.8), at(hx + 2.6, hy - 2.3), at(hx + 1.0, hy - 0.2)], fill=255)  # horn
    for lx, swing in ((-2.6, 0.3), (3.0, 0.0)):  # legs, claws out
        s = 0.3 * math.sin(f * beat + lx)
        body.line([at(lx, 1.2), at(lx - 0.6 + s, 3.0), at(lx - 2.1 + s + swing, 3.5)], fill=255, width=round(0.95 * k * size))
    for d, shift, lag in ((far, -1.8, 0.35), (near, 0.0, 0.0)):  # wings: an arm and three fingers
        up = mix(0.35 + 0.65 * math.sin(f * beat - lag), 0.86 + 0.14 * math.sin(f * beat * 0.4 - lag), proud)
        fold = 0.78 + 0.22 * up
        wrist = (shift - 1.2 - 0.6 * up, -1.0 - 4.2 * up)
        tips = [(shift + 1.8 + 1.0 * (1 - up), -1.0 - 7.4 * up * fold), (shift + 6.4, -0.8 - 6.0 * up * fold), (shift + 8.6, -0.5 - 3.0 * up * fold)]
        root, back = (shift - 1.6, -1.0), (shift + 3.6, -0.4)
        dip = lambda a, b: ((a[0] + b[0]) / 2 - 0.9, (a[1] + b[1]) / 2 + 1.0 * up)  # noqa: E731
        edge = [root, wrist, tips[0], dip(tips[0], tips[1]), tips[1], dip(tips[1], tips[2]), tips[2], dip(tips[2], back), back]
        d.polygon([at(*p) for p in edge], fill=255)
        if d is near:
            bones.line([at(*root), at(*wrist)], fill=255, width=round(0.9 * k * size))
            for tip in tips:
                bones.line([at(*wrist), at(*tip)], fill=255, width=round(0.55 * k * size))
    head = (at(hx, hy)[0] / k - 0.5, at(hx, hy)[1] / k - 0.5)
    return [np.asarray(s, float).reshape(H, k, W, k).mean((1, 3)) / 255 for s in sheets], head


def _shifted(mask, dx: float, dy: float):
    """The mask moved by a fraction of a pixel."""
    out = np.zeros_like(mask)
    x0, y0 = math.floor(dx), math.floor(dy)
    fx, fy = dx - x0, dy - y0
    for ox, oy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        sx, sy = x0 + ox, y0 + oy
        if abs(sx) < W and abs(sy) < H:
            out[max(0, sy):H + min(0, sy), max(0, sx):W + min(0, sx)] += w * mask[max(0, -sy):H - max(0, sy), max(0, -sx):W - max(0, sx)]
    return out


def draw_dragon(img, f, x, y, jaw=0.0, light=1.0, size=1.0, proud=0.0):
    """Returns where the mouth is."""
    masks, head = dragon_shape(f, jaw, size, proud=proud)
    body, near, far, bones, belly = (_shifted(m, x - 32, y - 8) for m in masks)
    edge = np.clip(_blur(np.maximum(body, near)[..., None], 0.8)[..., 0] * 1.5, 0, 1)
    img *= (1 - 0.45 * edge)[..., None]  # a thin shadow detaches it from the sky
    paint(img, far, c("900418") * 0.4 * light)
    paint(img, body, mix(c("ff1408") * 1.15, c("b00000") * 0.8, np.clip((YY - y + 2) / 5, 0, 1)[..., None]) * light)
    paint(img, belly * body, c("ff7010") * 0.95 * light)
    paint(img, near, c("d00420") * 0.42 * light)
    paint(img, bones, c("ff4818") * 1.5 * light)
    hx, hy = head[0] + x - 32, head[1] + y - 8
    i, j = round(hx - 0.5), round(hy - 0.4)
    if 0 <= i < W and 0 <= j < H:
        img[j, i] = c("ffe840") * 2.2
    return hx - 2.8 * size, hy + 0.4 * size


def dragon():
    """Y Ddraig Goch: its fire does not burn the field, it makes it bloom."""
    n, ms = 366, 50
    rng = np.random.default_rng(16)
    plants = sorted((rng.uniform(11.2, 14.2), x + rng.uniform(-0.8, 0.8), rng.random() * TAU, rng.uniform(1.5, 2.2)) for x in np.arange(0.5, W, 2.9))
    sparks = [(rng.uniform(0, 1), rng.uniform(-1, 1), rng.uniform(0.6, 1.3), rng.random()) for _ in range(90)]
    flick = Noise(8, 16, 8)
    dust = np.stack([rng.uniform(0, W, 240), rng.uniform(9, 15, 240)], 1)
    lit = {i: None for i in range(len(plants))}
    raw = []
    for f in range(n):
        flag = float(smooth(206, 232, f) * (1 - smooth(328, 352, f)))
        dawn = float(smooth(96, 190, f))
        img = mix(gradient([(0, c("04061c")), (11, c("241858"))]) * 0.55, gradient([(0, c("20286c")), (6, c("a03c60")), (11, c("ffa050"))]) * 0.40, dawn)
        stars(img, 21, 34, f / n, rows=9, k=0.9 * (1 - dawn))
        top = 10.4 - 2.2 * np.exp(-((XX[0] - 14) / 10) ** 2) - 3.0 * np.exp(-((XX[0] - 47) / 12) ** 2)
        paint(img, np.clip(YY - top + 0.5, 0, 1), mix(c("100c30"), c("40306c"), dawn) * 0.45)
        paint(img, np.clip(YY - 11.4 + 0.4 * np.sin(XX / 5), 0, 1), mix(c("082810"), c("207c1c"), dawn) * 0.45)
        # the flight: a pass right to left breathing fire, then back to the middle
        if f < 160:
            u = f - 24
            x, y = 84 - u * 0.78, 7.4 + 1.2 * math.sin(u * 0.05) - 1.5 * float(smooth(90, 130, u))
        else:
            q = float(smooth(164, 222, f))
            x, y = mix(88, 31, q), mix(4, 9.6, q) + 0.3 * math.sin(f * 0.09)
            y -= 22 * float(smooth(316, 344, f)) ** 2
        blow = float(smooth(46, 56, f) * (1 - smooth(128, 140, f)))
        mouth_x = x - 12.6
        for i, (py, px, ph, r) in enumerate(plants):
            if lit[i] is None and blow > 0.6 and mouth_x - 11 < px:
                lit[i] = f
            a = -1 if lit[i] is None else f - lit[i]
            o = 0.0 if a <= 0 else 1 - math.exp(-a / 5) * math.cos(a / 3.4)
            o *= float(1 - smooth(344, 360, f + (i % 5)))
            sway = 0.35 * math.sin(f * 0.1 + px * 0.2) + (1.4 * math.exp(-((px - x) / 8) ** 2) * math.sin(f * 0.36) if f < 160 else 0)
            light = 0.35 + 0.6 * dawn + (1.1 * math.exp(-a / 14) if a >= 0 else 0)
            stalk(img, px, 16, px + sway, py, c("2c9820") * (0.3 + 0.4 * dawn))
            if o < 0.5:
                dot(img, px + sway, py - 0.3, c("60a828"), 0.45 + 0.4 * dawn)
            daffodil(img, px + sway, py, r, o, ph, (0, 0), min(light, 1.5))
            if 0 <= a < 22:
                for s in range(5):
                    q = a / 22
                    dot(img, px + (s - 2) * 1.2 * q * 2, py - 7 * q * (0.6 + 0.2 * s) + 3 * q * q, c("ffc020"), 1.2 * (1 - q))
        if flag > 0:  # white over green, rippling: with the dragon on it, it is the flag
            wave = 0.8 * np.sin(XX * 0.22 - f * 0.16)
            cloth = mix(c("ffffff") * 0.66, c("00a030") * 0.55, np.clip(YY + wave - 7, 0, 1)[..., None]) * (0.86 + 0.2 * np.sin(XX * 0.22 - f * 0.16 + 1.2))[..., None]
            wipe = np.clip(flag * 1.5 - np.abs(XX - 32) / 64, 0, 1) if f < 280 else np.full((H, W), flag)
            img = mix(img, cloth, np.clip(wipe, 0, 1)[..., None])
        mx, my = draw_dragon(img, f, x, y, jaw=blow, light=0.85 + 0.25 * dawn, proud=flag) if -24 < x < 90 and y > -12 else (x, y)
        if blow > 0:  # fire: a cone towards the ground, white at its root
            ax, ay = -0.80, 0.60
            along = (XX - mx) * ax + (YY - my) * ay
            across = (XX - mx) * -ay + (YY - my) * ax
            wide = 0.5 + np.maximum(along, 0) * 0.27
            turb = flick(along * 0.45 - f * 0.9, across * 0.55 + 4) * 0.8 + flick(along * 0.9 - f * 1.4, across * 1.1) * 0.4
            heat = np.clip(1.25 - np.abs(across) / wide - along / 17 + (turb - 0.6) * 1.1, 0, 1.4) * (along > -0.3) * blow
            hot = np.clip(heat, 0, 1)[..., None]
            img *= 1 - 0.8 * hot
            img += hot ** 1.2 * mix(c("ff2400"), c("ffc840"), np.clip(heat * 1.1 - 0.1, 0, 1)[..., None]) * (1.2 + 2.2 * hot ** 2)
            glow(img, mx - 6, 12, 9, c("ff6010"), 0.35 * blow)
            for ph, spread, v, z in sparks:
                q = (f * 0.035 * v + ph) % 1
                dot(img, mx - 15 * q + spread * 3 * q, my + 9 * q - 9 * q * q * z, c("ff9020"), 1.4 * (1 - q) * blow)
        gather(img, f, "CYMRU", dust, c("ffd020"), 280, 304, 334, 352, c("ffe860") * 1.5, c("ff8000") * 1.1, seed=5, swirl=6)
        raw.append(img)
    return [grade(i, exposure=float(smooth(-1, 5, k) * (1 - smooth(n - 8, n - 1, k)))) for k, i in enumerate(raw)], ms


FILMS = {"daffodils": daffodils, "valley": valley, "dragon": dragon}
