"""Birthday films, with the name and the age of the person.

    python films/birthday.py people.json out/ [years]

people.json: [{"name": "Alex", "date": "2016-05-04", "color": "2090ff"}, ...]. Names and dates
stay out of this repository: put the json and the films in the data folder of actionLED
(birthdays.json and films/birthday/), which finds the right ones every morning.
"""
from __future__ import annotations

import json
import sys
import unicodedata
from datetime import date

from titles import *

GOLD = c("ffb020")
DIGITS = {"0": "###|#.#|#.#|#.#|###", "1": ".#.|##.|.#.|.#.|###", "2": "###|..#|###|#..|###", "3": "###|..#|.##|..#|###",
          "4": "#.#|#.#|###|..#|..#", "5": "###|#..|###|..#|###", "6": "###|#..|###|#.#|###", "7": "###|..#|..#|.#.|.#.",
          "8": "###|#.#|###|#.#|###", "9": "###|#.#|###|..#|###"}
PARTY = [c("ff1040"), c("ff9000"), c("ffe000"), c("20e040"), c("00b0ff"), c("a030ff"), c("ff30b0")]


def _bokeh(img, f: float, hue, k: float = 1.0) -> None:
    for i in range(11):
        x, y, r = (i * 19 + 5) % 66, (i * 7 + 3) % 16, 2 + (i * 5) % 3
        d = np.hypot(XX - x - 2 * math.sin(f * 0.03 + i), YY - y)
        img += np.clip(r - d, 0, 1)[..., None] * (hue if i % 2 else PARTY[i % 7]) * (0.09 + 0.05 * math.sin(f * 0.1 + i * 2)) * k


def _name(img, f: float, text: str, start: float, end: float, y: float = 3, hold_hue=None) -> None:
    """Letters drop in one by one, bounce, then dance."""
    for i, (x, glyph) in enumerate(spelled(text)):
        a = (f - start - i * 4) / 22
        if a <= 0 or f > end + i * 2 + 10:
            continue
        yy = -11 + (y + 11) * ease_out_bounce(min(1, a))
        if a > 1:
            yy += 1.5 * -abs(math.sin((f - start) * 0.12 - i * 0.55)) * min(1, (a - 1) * 2)
        if f > end + i * 2:
            yy += (f - end - i * 2) ** 2 * 0.22
        hue = PARTY[(i + int(f // 10)) % 7] if hold_hue is None else hold_hue
        m = stamp(x, yy, glyph)
        img *= (1 - 0.75 * halo(m, 0.9))[..., None]
        paint(img, m, mix(mix(hue, c("ffffff"), 0.55) * 1.6, hue * 1.1, np.clip((YY - yy) / 8, 0, 1)[..., None]))


def cake(name: str, age: int, hue):
    """The cake falls into place, the candles light up, somebody blows."""
    n, ms = 320, 50
    blow, boom = 168, 188
    digits = str(age)
    cx = 32
    rng = np.random.default_rng(age)
    smoke = [(blow + 6 + rng.uniform(0, 14), rng.integers(len(digits)), rng.uniform(-3, 3)) for _ in range(26)]
    show = Fireworks(age + 3, [(boom + 14 + i * 12, (8, 56, 20, 46, 32, 10, 54, 26)[i], 3 + i % 4, ("peony", "heart", "ring", "crackle")[i % 4],
                                PARTY[(i * 3) % 7], c("ffffff") if i % 2 else GOLD, 7) for i in range(8)], rise=10)
    frames = []
    for f in range(n):
        dark = float(smooth(96, 124, f) * (1 - smooth(boom, boom + 5, f)))
        away = float(smooth(boom + 2, boom + 26, f)) * 18
        img = gradient([(0, c("180828")), (15, c("401030"))]) * 0.5 * (1 - 0.75 * dark)
        _bokeh(img, f, hue, 1 - 0.8 * dark)
        light = 1 - 0.72 * dark
        lit = [float(smooth(100 + i * 10, 106 + i * 10, f) * (1 - smooth(blow + 3 + (len(digits) - i) * 3, blow + 6 + (len(digits) - i) * 3, f))) for i in range(len(digits))]
        for i, on in enumerate(lit):
            glow(img, cx - 2 * len(digits) + 1.5 + i * 4, 4, 13, c("ff7010"), 0.11 * on)
        warm = 0.30 * sum(lit) / len(lit)

        def layer(y0, high, half, color, icing, at):
            a = np.clip((f - at) / 18, 0, 1)
            y = -16 + (y0 + 16) * ease_out_bounce(a) + away
            squash = 0.9 * math.exp(-max(0, f - at - 7) / 4) * (f > at + 6)
            x0, x1 = cx - half - squash, cx + half + squash
            side = np.clip(1.15 - np.abs(XX - cx + 5) / (half * 1.7), 0.3, 1.2)[..., None]
            paint(img, box(x0, y, x1, y + high), color * side * (light * 0.8 + warm))
            paint(img, box(x0 - 0.5, y, x1 + 0.5, y + 1), icing * side * (light * 1.0 + warm * 1.6))
            for d in range(int(half * 2 / 3) + 1):  # icing running down
                xx = x0 + 0.5 + d * 3
                if xx < x1 - 1:
                    paint(img, box(xx, y + 1, xx + 1.4, y + 1.7 + (d * 7 % 3) * 0.5), icing * side * (light * 0.9 + warm))
            return y

        for k in range(3):  # the plate
            paint(img, box(cx - 20 + k, 15 + away, cx + 20 - k, 16 + away), c("c0d0ff") * 0.28 * light * float(smooth(0, 8, f)))
        y1 = layer(11, 4, 17, c("6a3010"), mix(hue, c("ffffff"), 0.45), 6)
        for d in range(8):  # sweets
            if f > 26 and 0 <= y1 + 2.4 < H:
                dot(img, cx - 15 + d * 4.3, y1 + 2.5, PARTY[d % 7], 1.1 * light + warm)
        layer(8, 3, 10.5, c("fff0d8"), hue, 24)
        for i, ch in enumerate(digits):  # candles shaped as the age
            a = np.clip((f - 46 - i * 8) / 16, 0, 1)
            if a <= 0:
                continue
            x, y = cx - 2 * len(digits) + i * 4 + 0.5, -8 + 11 * ease_out_bounce(a) + away
            for j, row in enumerate(DIGITS[ch].split("|")):
                for q, px in enumerate(row):
                    if px == "#":
                        paint(img, box(x + q - 0.5, y + j, x + q + 0.5, y + j + 1), PARTY[(i * 3 + 1) % 7] * (light * 1.2 + warm * 1.4) + c("ffffff") * 0.12)
            if lit[i] > 0:
                lean = 3.2 * float(smooth(blow - 4, blow + 8, f)) + 0.35 * math.sin(f * 0.9 + i * 2)
                for s in range(4):
                    dot(img, x + 1 - lean * s * 0.35, y - 0.6 - s * 0.75, mix(c("fff0a0"), c("ff5000"), s / 3), lit[i] * (3.2 - s * 0.7))
                glow(img, x + 1, y - 1.5, 2.6, c("ff9020"), 0.5 * lit[i])
        for born, i, vx in smoke:
            a = (f - born) / 34
            if 0 < a < 1:
                dot(img, cx - 2 * len(digits) + 1.5 + i * 4 - 8 * a + vx * a, 2.5 - 6 * a + math.sin(a * 9 + vx), c("a0a8c0"), 0.5 * (1 - a))
        if blow - 14 < f < blow + 14:  # the breath
            for k in range(6):
                x = 70 - (f - blow + 14) * 3.2 + k * 5
                for s in range(7):
                    dot(img, x + s, 2 + (k * 5) % 7 + 0.5 * math.sin(x * 0.4 + k), c("d0e8ff"), 0.35 * (1 - s / 7))
        if f >= boom:
            glow(img, 32, 8, 10 + (f - boom) * 2.0, c("ffe0a0"), 1.5 * max(0, 1 - (f - boom) / 12) ** 2)
            show.draw(img, f, 0.8)
            confetti(img, f, age, boom, 80, PARTY, 80)
            _name(img, f, name, boom + 8, n - 24)
        frames.append(grade(img, exposure=float(1 - smooth(n - 6, n, f))))
    return frames, ms


def balloons(name: str, age: int, hue):
    """One balloon for each letter; then they pop, and the age rises in gold foil."""
    n, ms = 320, 50
    pop, up = 140, 168
    count = len(name)
    step = min(12.0, 62 / count)
    r = min(4.9, step / 2 + 0.35)
    letters = [word(ch, 5.2 if step > 9 else 4.6, "sans", 0, W / 2, H / 2) for ch in name]
    title = word(str(age), 12.5, "black", 0.5, W / 2, H / 2, 1.1)
    show = Fireworks(age, [(up + 24 + i * 11, (7, 57, 13, 51, 5, 59, 16, 48, 9)[i], 3 + (i * 2) % 5, ("ring", "peony", "crackle", "heart")[i % 4],
                            PARTY[(i * 2 + 1) % 7], c("ffffff") if i % 2 else hue, 7) for i in range(9)], rise=10)
    clouds = [(6, 3, 1.1), (27, 12, 1.5), (45, 5, 1.2), (60, 11, 1.4)]
    frames = []
    for f in range(n):
        night = float(smooth(pop + 5, up + 20, f))
        img = mix(gradient([(0, c("1040c0")), (15, c("50a8f0"))]) * 0.34, gradient([(0, c("080420")), (15, c("301040"))]) * 0.5, night)
        for x, y, s in clouds:
            xx, yy = (x + f * 0.04) % 74 - 5, y + (f * 0.10 * s) % 22 - 4
            for dx, rr in ((-2, 0.9), (0, 1.5), (2.2, 1.0)):
                paint(img, disc(xx + dx, yy - rr * 0.3, rr * s) * 0.6 * (1 - night), c("ffffff") * 0.6)
        if night > 0:
            stars(img, 12, 26, f / n, rows=16, k=0.7 * night)
            _bokeh(img, f, hue, 0.7 * night)
        for i in range(count):
            gone = pop + i * 3
            a = np.clip((f - 4 - i * 5) / 62, 0, 1)
            x = W / 2 - 0.5 + (i - (count - 1) / 2) * step + 0.5 * math.sin(f * 0.07 + i * 1.7)
            y = mix(26, 6.2, 1 - (1 - a) ** 3) + 0.9 * math.sin(f * 0.09 + i * 1.1)
            col = PARTY[i % 7]
            if f < gone:
                for s in range(9):  # string
                    dot(img, x + 0.7 * math.sin(s * 0.9 + f * 0.12 + i), y + r + 0.8 + s, c("ffffff"), 0.22)
                shade = np.clip(1.15 - np.hypot(XX - x + 1.4, YY - y + 1.8) / (r * 1.9), 0.25, 1.2)[..., None]
                paint(img, disc(x, y, r - 0.2), col * shade * 1.05)
                dot(img, x - r * 0.45, y - r * 0.5, c("ffffff"), 0.9)
                if y < H + 3:
                    m = np.roll(letters[i], (round(y - H / 2 + 0.2), round(x - W / 2 + 0.5)), (0, 1))
                    paint(img, m * (np.abs(YY - y) < 6), c("ffffff") * 1.7)
            elif f < gone + 14:
                q = (f - gone) / 14
                glow(img, x, y, 2 + 4 * q, mix(col, c("ffffff"), 0.4), 2.0 * (1 - q) ** 3)
                ang = np.arange(18) * 2.4
                points(img, x + np.cos(ang) * 8 * q, y + np.sin(ang) * 6 * q + 8 * q * q, col, 1.8 * (1 - q))
        confetti(img, f, age + 7, pop + 4, 70, PARTY, 80)
        if f > up:
            show.draw(img, f, 0.85)
            a = min(1, (f - up) / 40)
            y = round((20 * (1 - a) ** 3 + 0.8 * math.sin(f * 0.1) * a - 22 * float(smooth(n - 22, n - 2, f))) * 4) / 4
            m = word(str(age), 12.5, "black", 0.5, W / 2, H / 2 + y, 1.1) if abs(y) < 22 else title * 0
            img *= (1 - 0.8 * halo(m, 1.1))[..., None]
            metal(img, m, (f - up) * 1.7 % 100 - 10, c("ffe890") * 1.3, c("e07000"), 1.0, 0.12)
        frames.append(grade(img, exposure=float(1 - smooth(n - 6, n, f))))
    return frames, ms


def party(name: str, hue):
    """HAPPY, BIRTHDAY, and the name, under a mirror ball."""
    n, ms = 320, 50
    rng = np.random.default_rng(len(name))
    tiles = [(rng.random() * TAU, rng.uniform(-1, 1), i % 7) for i in range(44)]
    beat = 12
    frames = []
    for f in range(n):
        img = gradient([(0, c("0c0420")), (15, c("20083c"))]) * 0.5
        thump = math.exp(-(f % beat) / 4)
        for lon, lat, k in tiles:  # spots of light turning around the room
            a = lon + f * 0.035
            if math.cos(a) > -0.2:
                x, y = 32 + 40 * math.sin(a), 8 + lat * 9
                glow(img, x, y, 1.5 + 0.6 * math.cos(a), PARTY[k], 0.30 * (0.5 + 0.5 * math.cos(a)) * (0.7 + 0.6 * thump))
        for k in range(4):  # spotlights
            x0, a = (6, 22, 42, 58)[k], 0.9 * math.sin(f * 0.045 + k * 1.9)
            cone = np.exp(-((XX - x0 - (YY + 1) * a * 1.6) / (0.8 + YY * 0.22)) ** 2)
            img += (cone * (0.35 + 0.25 * thump))[..., None] * PARTY[(k * 2 + f // 48) % 7] * 0.8
        for b in range(21):  # equaliser
            high = (1.2 + 3.0 * abs(math.sin(b * 1.3 + (f // beat) * 2.1)) * (0.45 + 0.55 * thump))
            paint(img, box(b * 3 + 0.5, 16 - high, b * 3 + 2.5, 16) * 0.9, PARTY[(b // 3) % 7] * 0.5)
        confetti(img, f, 40, 196, 80, PARTY, 90)
        _name(img, f, "HAPPY", 2, 74, 2.5)
        _name(img, f, "BIRTHDAY", 84, 176, 2.5)
        _name(img, f, name, 188, n - 24, 2.5)
        if 188 <= f < 200:
            img += hue * 0.8 * (1 - (f - 188) / 12) ** 2
        frames.append(grade(img, exposure=float(smooth(-2, 4, f) * (1 - smooth(n - 6, n, f)))))
    return frames, ms


FILMS = {"alex-cake-12": lambda: cake("ALEX", 12, c("10d060")), "alex-balloons-12": lambda: balloons("ALEX", 12, c("10d060")),
         "alex-party": lambda: party("ALEX", c("10d060"))}


def slug(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return "".join(ch for ch in plain.lower() if ch.isalnum())


def main() -> None:
    import engine
    people, out = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), Path(sys.argv[2])
    years = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    today = date.today()
    for number, person in enumerate(people, 1):
        born, who, hue = date.fromisoformat(person["date"]), slug(person["name"]), c(person.get("color", "2090ff"))
        first = today.year + ((born.month, born.day) < (today.month, today.day))
        engine.save(f"{who}-party", *party(who.upper(), hue), "birthday", out)
        for year in range(first, first + years):
            age = year - born.year
            engine.save(f"{who}-cake-{age}", *cake(who.upper(), age, hue), "birthday", out)
            engine.save(f"{who}-balloons-{age}", *balloons(who.upper(), age, hue), "birthday", out)
        print(f"{number} of {len(people)} done")


if __name__ == "__main__":
    main()
