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
    "sun": [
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
    "cloud": [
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
    "partly_cloudy": [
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
    "rain": _CLOUD_TOP + [
        "............",
        "..B...B...B.",
        ".B...B...B..",
        "............",
        "...B...B....",
        "..B...B.....",
    ],
    "snow": _CLOUD_TOP + [
        "............",
        "..C...C...C.",
        "............",
        "....C...C...",
        "............",
        "..C...C...C.",
    ],
    "storm": [row.replace("W", "G") for row in _CLOUD_TOP] + [
        "......YY....",
        ".....YY.....",
        "....YYYY....",
        "......YY....",
        ".....YY.....",
        "....Y.......",
    ],
    "fog": [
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
    "bell": [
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
    "alert": [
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
    "check": [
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
    "heart": [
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

ICONS.update({
    "washer": [
        "WWWWWWWWWWWW",
        "W.B.B.....GW",
        "WWWWWWWWWWWW",
        "W..........W",
        "W...CCCC...W",
        "W..C....C..W",
        "W.C......C.W",
        "W.C......C.W",
        "W..C....C..W",
        "W...CCCC...W",
        "W..........W",
        "WWWWWWWWWWWW",
    ],
    "printer": [
        "OOOOOOOOOOOO",
        "O..........O",
        "O....WW....O",
        "O....WW....O",
        "O.....W....O",
        "O..........O",
        "O..........O",
        "O...gggg...O",
        "O..gggggg..O",
        "O.WWWWWWWW.O",
        "O..........O",
        "OOOOOOOOOOOO",
    ],
    "door": [
        "..OOOOOOOO..",
        "..O......O..",
        "..O......O..",
        "..O......O..",
        "..O......O..",
        "..O....YYO..",
        "..O......O..",
        "..O......O..",
        "..O......O..",
        "..O......O..",
        "..O......O..",
        "OOOOOOOOOOOO",
    ],
    "thermometer": [
        ".....WW.....",
        "....W..W....",
        "....W..W....",
        "....W..W....",
        "....WRRW....",
        "....WRRW....",
        "....WRRW....",
        "...WRRRRW...",
        "..WRRRRRRW..",
        "..WRRRRRRW..",
        "...WRRRRW...",
        "....WWWW....",
    ],
})

ICONS.update({
    "dishwasher": [  # spray over a rack of plates
        "WWWWWWWWWWWW",
        "W.YY...g.g.W",
        "WWWWWWWWWWWW",
        "W..B..B..B.W",
        "W.B..B..B..W",
        "W..........W",
        "W.CC.CC.CC.W",
        "W.CC.CC.CC.W",
        "W.CC.CC.CC.W",
        "W.GGGGGGGG.W",
        "W..........W",
        "WWWWWWWWWWWW",
    ],
})

ICONS.update({
    "school": [  # graduation cap with its tassel
        "............",
        ".....CC.....",
        "...CCCCCC...",
        ".CCCCCCCCCC.",
        "CCCCCYCCCCCC",
        ".CCCCCYCCCC.",
        "..BCCCCYCCB.",
        "..BBBBCCYBB.",
        "..BBBBBBBYB.",
        "..BBBBBBBYB.",
        "...BBBBBBYY.",
        ".........YY.",
    ],
})

ICONS.update({
    "tree": [
        ".....YY.....",
        "....YYYY....",
        ".....gg.....",
        "....gggg....",
        "...gggggg...",
        "....gRgg....",
        "...gggggg...",
        "..gggggRgg..",
        ".gggggggggg.",
        "gggRggggggRg",
        ".....OO.....",
        ".....OO.....",
    ],
    "gift": [
        "...YY..YY...",
        "....YYYY....",
        "RRRRRYYRRRRR",
        "RRRRRYYRRRRR",
        "YYYYYYYYYYYY",
        "RRRRRYYRRRRR",
        "RRRRRYYRRRRR",
        "RRRRRYYRRRRR",
        "RRRRRYYRRRRR",
        "RRRRRYYRRRRR",
        "RRRRRYYRRRRR",
        "............",
    ],
})

ICON_SIZE = 12


def draw_icon(img: Image.Image, name: str, x: int = 1, y: int = 2) -> None:
    for j, row in enumerate(ICONS[name]):
        for i, ch in enumerate(row):
            if ch != ".":
                img.putpixel((x + i, y + j), PALETTE[ch])


def weather_icon(code: int) -> str:
    """Map a WMO weather code (Open-Meteo) to an icon name."""
    if code == 0:
        return "sun"
    if code in (1, 2):
        return "partly_cloudy"
    if code in (45, 48):
        return "fog"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if code >= 95:
        return "storm"
    if code >= 51:
        return "rain"
    return "cloud"
