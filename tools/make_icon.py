"""Draw the actionLED icon: a glowing dot-matrix "A" with a notification dot.

Usage: python tools/make_icon.py   (writes docs/icon.png and actionled/static/icon.png)
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent

GRID = [
    "............",
    "....####..oo",
    "...######.oo",
    "..###..###..",
    "..##....##..",
    "..##....##..",
    "..########..",
    "..########..",
    "..##....##..",
    "..##....##..",
    "..##....##..",
    "............",
]
LIT = {"#": (0, 224, 122), "o": (255, 140, 40)}
OFF = (30, 36, 47)
BG = (17, 21, 28)


def draw(size: int = 512) -> Image.Image:
    scale = size / 512
    pitch, radius, margin = 36 * scale, 13 * scale, 40 * scale
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=int(100 * scale), fill=255)
    base.paste(Image.new("RGBA", (size, size), BG + (255,)), (0, 0), mask)

    dots = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d, g = ImageDraw.Draw(dots), ImageDraw.Draw(glow)
    for row, line in enumerate(GRID):
        for col, ch in enumerate(line):
            cx = margin + pitch * col + pitch / 2 - 2 * scale
            cy = margin + pitch * row + pitch / 2 - 2 * scale
            box = [cx - radius, cy - radius, cx + radius, cy + radius]
            if ch in LIT:
                d.ellipse(box, fill=LIT[ch] + (255,))
                big = [cx - radius * 1.8, cy - radius * 1.8, cx + radius * 1.8, cy + radius * 1.8]
                g.ellipse(big, fill=LIT[ch] + (150,))
            else:
                d.ellipse(box, fill=OFF + (255,))
    glow = glow.filter(ImageFilter.GaussianBlur(14 * scale))
    out = Image.alpha_composite(base, glow)
    out = Image.alpha_composite(out, dots)
    # keep the rounded corners clean after the glow
    clipped = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    clipped.paste(out, (0, 0), mask)
    return clipped


if __name__ == "__main__":
    draw(512).save(ROOT / "docs" / "icon.png", optimize=True)
    draw(192).save(ROOT / "actionled" / "static" / "icon.png", optimize=True)
    print("written docs/icon.png and actionled/static/icon.png")
