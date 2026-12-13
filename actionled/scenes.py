"""Animated films, grouped in seasonal themes.

They are computed in advance by films/ (at the root of the repository) and stored here as
GIFs: <theme>/<name>.gif in panel colours, <name>.screen.gif in screen colours for the web page.
To add one, render it into its theme's folder: it shows up everywhere by itself.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path

from PIL import Image, ImageSequence

FILMS = Path(__file__).parent / "films"
Day = tuple[int, int]  # month, day


@dataclass(frozen=True)
class Theme:
    """A season. Outside it, its films stay available by name, but nothing plays them by itself."""

    first: Day
    last: Day
    star: str  # the film of the "season" effect
    # On these days there is a film in every round of the carousel, and the films named here
    # come back one time in two, in this order from the morning on.
    feasts: dict[Day, tuple[str, ...]]


THEMES = {
    "christmas": Theme((12, 1), (12, 31), "santa", {
        (12, 24): ("santa", "magic", "present"),
        (12, 25): ("present", "magic", "santa"),
        (12, 26): ("present", "magic", "santa"),
    }),
}


@dataclass(frozen=True)
class Scene:
    name: str
    theme: str
    path: Path

    @cached_property
    def data(self) -> bytes:
        return self.path.read_bytes()

    @cached_property
    def screen(self) -> bytes:
        """The same film for a computer screen, which shows dark tones much darker than LEDs do."""
        return self.path.with_suffix(".screen.gif").read_bytes()

    @cached_property
    def _timing(self) -> tuple[int, int]:
        with Image.open(self.path) as img:
            return img.n_frames, int(img.info["duration"])

    @property
    def frames(self) -> int:
        return self._timing[0]

    @property
    def ms(self) -> int:
        return self._timing[1]

    @property
    def seconds(self) -> float:
        return self.frames * self.ms / 1000

    def pictures(self, step: int = 1, count: int | None = None) -> list[Image.Image]:
        """One frame in step, count of them at most."""
        out = []
        with Image.open(self.path) as img:
            for i, frame in enumerate(ImageSequence.Iterator(img)):
                if count is not None and len(out) >= count:
                    break
                if i % step == 0:
                    out.append(frame.convert("RGB"))
        return out


SCENES: dict[str, Scene] = {
    path.stem: Scene(path.stem, theme, path)
    for theme in THEMES
    for path in sorted((FILMS / theme).glob("*.gif"))
    if not path.stem.endswith(".screen")
}


def theme_on(day: date) -> str | None:
    """The theme in season that day."""
    for name, theme in THEMES.items():
        now = (day.month, day.day)
        first, last = theme.first, theme.last
        inside = first <= now <= last if first <= last else now >= first or now <= last
        if inside:
            return name
    return None


def scenes_on(day: date) -> list[str]:
    theme = theme_on(day)
    return [name for name, scene in SCENES.items() if scene.theme == theme]


def feast_on(day: date) -> tuple[str, ...]:
    """The films in the spotlight that day, if it is a feast."""
    theme = theme_on(day)
    return THEMES[theme].feasts.get((day.month, day.day), ()) if theme else ()


def programme(day: date) -> list[str]:
    """The films to play next: each film of the season once, in a random order, or the feast's programme."""
    films = scenes_on(day)
    stars = feast_on(day)
    others = [name for name in films if name not in stars]
    random.shuffle(others)
    if not stars:
        return others
    return [name for i, other in enumerate(others) for name in (stars[i % len(stars)], other)]


def outline(img: Image.Image, mask: Image.Image, color, halo=(0, 0, 0)) -> None:
    """Paint a 1-bit mask on img with a dark halo, so that it reads on any background."""
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx or dy:
                img.paste(halo, (dx, dy), mask)
    img.paste(color, (0, 0), mask)
