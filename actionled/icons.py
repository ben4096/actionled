"""12x12 pixel icons, drawn as text. '.' = transparent; letters index PALETTE."""

from __future__ import annotations

from PIL import Image

PALETTE = {
    "Y": (255, 200, 0),
    "O": (255, 120, 0),
    "W": (210, 210, 220),
    "G": (110, 110, 125),
    "B": (40, 110, 255),
    "C": (120, 210, 255),
    "R": (255, 40, 40),
    "g": (0, 220, 80),
    "K": (0, 0, 0),
}

_CLOUD_TOP = [
    ".....WWW....",
    "....WWWWW...",
    "..WWWWWWWW..",
    ".WWWWWWWWWW.",
    "WWWWWWWWWWWW",
    ".WWWWWWWWWW.",
]

ICONS: dict[str, list[str]] = {
    "soleil": [
        "............",
        "......Y.....",
        "..Y...Y...Y.",
        "...Y.....Y..",
        ".....YYY....",
        "....YYYYY...",
        ".YY.YYYYY.YY",
        "....YYYYY...",
        ".....YYY....",
        "...Y.....Y..",
        "..Y...Y...Y.",
        "......Y.....",
    ],
    "nuage": [
        "............",
        "............",
        "............",
        ".....WWW....",
        "....WWWWW...",
        "..WWWWWWWW..",
        ".WWWWWWWWWW.",
        "WWWWWWWWWWWW",
        "WWWWWWWWWWWW",
        ".WWWWWWWWWW.",
        "............",
        "............",
    ],
    "eclaircie": [
        "..Y...Y.....",
        "...YYY......",
        ".YYYYYY.....",
        "YYYYYWWW....",
        ".YYYWWWWW...",
        "..WWWWWWWW..",
        ".WWWWWWWWWW.",
        "WWWWWWWWWWWW",
        "WWWWWWWWWWWW",
        ".WWWWWWWWWW.",
        "............",
        "............",
    ],
    "pluie": _CLOUD_TOP + [
        "............",
        "..B...B...B.",
        ".B...B...B..",
        "............",
        "...B...B....",
        "..B...B.....",
    ],
    "neige": _CLOUD_TOP + [
        "............",
        "..C...C...C.",
        "............",
        "....C...C...",
        "............",
        "..C...C...C.",
    ],
    "orage": [row.replace("W", "G") for row in _CLOUD_TOP] + [
        "......YY....",
        ".....YY.....",
        "....YYYY....",
        "......YY....",
        ".....YY.....",
        "....Y.......",
    ],
    "brouillard": [
        "............",
        "............",
        "WWWWWWWWWW..",
        "............",
        "..WWWWWWWWWW",
        "............",
        "WWWWWWWWWW..",
        "............",
        "..WWWWWWWWWW",
        "............",
        "WWWWWWWWWW..",
        "............",
    ],
    "cloche": [
        ".....YY.....",
        "....YYYY....",
        "...YYYYYY...",
        "...YYYYYY...",
        "...YYYYYY...",
        "..YYYYYYYY..",
        "..YYYYYYYY..",
        ".YYYYYYYYYY.",
        "YYYYYYYYYYYY",
        "............",
        ".....YY.....",
        "............",
    ],
    "info": [
        "....BBBB....",
        "..BBBBBBBB..",
        ".BBBBWWBBBB.",
        ".BBBBWWBBBB.",
        "BBBBBBBBBBBB",
        "BBBBWWWBBBBB",
        "BBBBBWWBBBBB",
        "BBBBBWWBBBBB",
        ".BBBBWWBBBB.",
        ".BBBWWWWBBB.",
        "..BBBBBBBB..",
        "....BBBB....",
    ],
    "alerte": [
        ".....OO.....",
        ".....OO.....",
        "....OOOO....",
        "....OKKO....",
        "...OOKKOO...",
        "...OOKKOO...",
        "..OOOKKOOO..",
        "..OOOKKOOO..",
        ".OOOOOOOOOO.",
        ".OOOOKKOOOO.",
        "OOOOOOOOOOOO",
        "OOOOOOOOOOOO",
    ],
    "ok": [
        "............",
        "............",
        "..........gg",
        ".........gg.",
        "........gg..",
        ".......gg...",
        "gg....gg....",
        ".gg..gg.....",
        "..gggg......",
        "...gg.......",
        "............",
        "............",
    ],
    "coeur": [
        "............",
        ".RRR....RRR.",
        "RRRRR..RRRRR",
        "RRRRRRRRRRRR",
        "RRRRRRRRRRRR",
        "RRRRRRRRRRRR",
        ".RRRRRRRRRR.",
        "..RRRRRRRR..",
        "...RRRRRR...",
        "....RRRR....",
        ".....RR.....",
        "............",
    ],
}

ICON_SIZE = 12


def draw_icon(img: Image.Image, name: str, x: int = 1, y: int = 2) -> None:
    for j, row in enumerate(ICONS[name]):
        for i, ch in enumerate(row):
            if ch != ".":
                img.putpixel((x + i, y + j), PALETTE[ch])


def weather_icon(code: int) -> str:
    """Map a WMO weather code (Open-Meteo) to an icon name."""
    if code == 0:
        return "soleil"
    if code in (1, 2):
        return "eclaircie"
    if code in (45, 48):
        return "brouillard"
    if code in (71, 73, 75, 77, 85, 86):
        return "neige"
    if code >= 95:
        return "orage"
    if code >= 51:
        return "pluie"
    return "nuage"
