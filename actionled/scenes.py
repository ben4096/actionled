"""Animated films, grouped in seasonal themes.

They are computed in advance by films/ (at the root of the repository) and stored here as
GIFs: <theme>/<name>.gif in panel colours, <name>.screen.gif in screen colours for the web page.
To add one, render it into its theme's folder: it shows up everywhere by itself.
"""

from __future__ import annotations

import json
import logging
import random
import unicodedata
from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path

from PIL import Image, ImageSequence

from .almanac import season_starting

log = logging.getLogger(__name__)

FILMS = Path(__file__).parent / "films"
Day = tuple[int, int]  # month, day
BIRTHDAY = "birthday"  # theme of the personal films, kept in the data folder


@dataclass(frozen=True)
class Theme:
    """A season. Outside it, its films stay available by name, but nothing plays them by itself."""

    first: Day
    last: Day
    star: str  # the film of the "season" effect
    # On these days there is a film in every round of the carousel, and the films named here
    # come back one time in two, in this order from the morning on.
    feasts: dict[Day, tuple[str, ...]]


# Films named <name>-<year> show that year: they are called <name> here, and only play around its first day.
THEMES = {
    "christmas": Theme((12, 1), (12, 30), "santa", {
        (12, 24): ("santa", "magic", "present"),
        (12, 25): ("present", "magic", "santa"),
        (12, 26): ("present", "magic", "santa"),
    }),
    "newyear": Theme((12, 31), (1, 1), "paris", {
        (12, 31): ("paris", "champagne", "sparkler"),
        (1, 1): ("jackpot", "sparkler", "paris", "champagne"),
    }),
}
COUNTDOWN = "midnight"  # midnight-<year>: zero falls COUNTDOWN_SECONDS after it starts
COUNTDOWN_SECONDS = 10


@dataclass(frozen=True)
class Person:
    name: str
    slug: str  # of the films: <slug>-party, <slug>-cake-<age>, <slug>-balloons-<age>
    born: date

    def birthday(self, year: int) -> date:
        try:
            return self.born.replace(year=year)
        except ValueError:  # born on 29 February
            return date(year, 2, 28)

    def next_age(self, day: date) -> int:
        """The age on the next birthday, today included."""
        return day.year - self.born.year + (self.birthday(day.year) < day)

    def films(self, age: int) -> list[str]:
        return [n for n in (f"{self.slug}-party", f"{self.slug}-cake-{age}", f"{self.slug}-balloons-{age}") if n in SCENES]


PEOPLE: list[Person] = []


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


def _folder(theme: str, folder: Path) -> dict[str, Scene]:
    return {path.stem: Scene(path.stem, theme, path) for path in sorted(folder.glob("*.gif"))
            if not path.stem.endswith(".screen")}


SCENES: dict[str, Scene] = {}
for _theme in (*THEMES, "seasons"):
    SCENES.update(_folder(_theme, FILMS / _theme))


def slug(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return "".join(ch for ch in plain.lower() if ch.isalnum())


def load_people(data: Path) -> None:
    """birthdays.json ([{"name": ..., "date": "YYYY-MM-DD"}, ...]) and the films made from it by films/birthday.py.

    They are in the data folder, not in the image: names and dates of birth are nobody else's business.
    """
    PEOPLE.clear()
    for name in [n for n, s in SCENES.items() if s.theme == BIRTHDAY]:
        del SCENES[name]
    try:
        people = json.loads((data / "birthdays.json").read_text(encoding="utf-8"))
        PEOPLE.extend(Person(p["name"], slug(p["name"]), date.fromisoformat(p["date"])) for p in people)
    except FileNotFoundError:
        return
    except (ValueError, KeyError, TypeError, OSError) as error:
        log.error("birthdays.json ignored: %r", error)
        return
    SCENES.update(_folder(BIRTHDAY, data / "films" / BIRTHDAY))
    log.info("%d birthdays, %d birthday films", len(PEOPLE), sum(s.theme == BIRTHDAY for s in SCENES.values()))


def new_year(day: date) -> int:
    """The year being celebrated: this one on 1 January, else the next."""
    return day.year if (day.month, day.day) == (1, 1) else day.year + 1


def _yearly(name: str) -> int | None:
    head, _, tail = name.rpartition("-")
    return int(tail) if head and len(tail) == 4 and tail.isdigit() else None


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
    """The films of the theme in season, except those tied to a year."""
    theme = theme_on(day)
    return [name for name, scene in SCENES.items() if scene.theme == theme and _yearly(name) is None]


def birthdays_on(day: date) -> list[Person]:
    return [p for p in PEOPLE if p.birthday(day.year) == day and p.born <= day]


def stars_on(day: date) -> tuple[list[str], bool]:
    """The films in the spotlight that day, and whether it is a feast (a film in every round of the carousel)."""
    stars = [film for p in birthdays_on(day) for film in p.films(day.year - p.born.year)]
    theme = theme_on(day)
    feast = THEMES[theme].feasts.get((day.month, day.day), ()) if theme else ()
    for name in feast:
        stars.append(name if name in SCENES else f"{name}-{new_year(day)}")
    stars = [name for name in stars if name in SCENES]
    is_feast = bool(stars)
    season = season_starting(day)
    if season in SCENES:
        stars.append(season)
    return stars, is_feast


def feast_on(day: date) -> bool:
    return stars_on(day)[1]


def star_on(day: date) -> str | None:
    """The one film of the day: a birthday, the first day of a season, or the theme's."""
    stars = stars_on(day)[0]
    if birthdays_on(day) and stars:
        return stars[0]
    if season_starting(day) in SCENES:
        return season_starting(day)
    theme = theme_on(day)
    return THEMES[theme].star if theme else None


def programme(day: date) -> list[str]:
    """The films to play next: the stars of the day one time in two, each other film of the season once."""
    stars, _ = stars_on(day)
    others = [name for name in scenes_on(day) if name not in stars]
    random.shuffle(others)
    if not others:
        return stars
    if not stars:
        return others
    return [name for i, other in enumerate(others) for name in (stars[i % len(stars)], other)]


def listed_on(day: date) -> list[str]:
    """Every film, without those of other years and ages."""
    ages = {film for p in PEOPLE for film in p.films(p.next_age(day))}
    return [name for name, scene in SCENES.items()
            if (name in ages if scene.theme == BIRTHDAY else _yearly(name) in (None, new_year(day)))]


def countdown_on(day: date) -> Scene | None:
    """The film to start ten seconds before midnight."""
    return SCENES.get(f"{COUNTDOWN}-{day.year + 1}") if (day.month, day.day) == (12, 31) else None


def outline(img: Image.Image, mask: Image.Image, color, halo=(0, 0, 0)) -> None:
    """Paint a 1-bit mask on img with a dark halo, so that it reads on any background."""
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx or dy:
                img.paste(halo, (dx, dy), mask)
    img.paste(color, (0, 0), mask)
