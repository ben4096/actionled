"""Render the films into actionled/films/: python films/make.py [name ...]   (needs numpy and pillow)"""
import sys
from pathlib import Path

import christmas1
import christmas2
import christmas3
import engine
import halloween
import newyear
import seasons
import stdavid

YEARS = range(2027, 2031)  # the films that show the new year, one for each; after that, "midnight" has none
THEMES = {
    "christmas": {**christmas1.FILMS, **christmas2.FILMS, **christmas3.FILMS},
    "newyear": {"paris": newyear.paris, "champagne": newyear.champagne, "sparkler": newyear.sparkler,
                **{f"jackpot-{y}": newyear.jackpot(y) for y in YEARS}, **{f"midnight-{y}": newyear.midnight(y) for y in YEARS}, "midnight": newyear.midnight(None)},
    "stdavid": stdavid.FILMS,
    "seasons": seasons.FILMS,
    "halloween": halloween.FILMS,
}
OUT = Path(__file__).resolve().parent.parent / "actionled" / "films"

for theme, films in THEMES.items():
    for name, film in films.items():
        if len(sys.argv) > 1 and name not in sys.argv[1:]:
            continue
        frames, ms = film()
        size = engine.save(name, frames, ms, theme, OUT)["panel"]
        print(f"{theme}/{name}: {len(frames)} frames, {len(frames) * ms / 1000:.0f} s, {size // 1024} KB")
