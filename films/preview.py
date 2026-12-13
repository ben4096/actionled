"""docs/christmas.gif: every film of a theme side by side, as the panel shows them."""
import re
import sys
from pathlib import Path

from PIL import Image, ImageSequence

Z, GAP, COLS, STEP, SECONDS = 4, 8, 2, 100, 10
root = Path(__file__).resolve().parent.parent
theme = sys.argv[1] if len(sys.argv) > 1 else "christmas"
films = [[f.convert("RGB") for f in ImageSequence.Iterator(Image.open(p))]
         for p in sorted((root / "actionled/films" / theme).glob("*.screen.gif"))
         if not re.search(r"-20(2[89]|3\d)", p.name)]
w, h = 64 * Z, 16 * Z
grid = Image.new("L", (w, h), 0)
for x in range(64):
    for y in range(16):
        grid.paste(255, (x * Z, y * Z, x * Z + Z - 1, y * Z + Z - 1))
rows = -(-len(films) // COLS)
frames = []
for k in range(SECONDS * 1000 // STEP):
    sheet = Image.new("RGB", (COLS * w + (COLS + 1) * GAP, rows * h + (rows + 1) * GAP), (24, 27, 34))
    for i, film in enumerate(films):
        picture = Image.new("RGB", (w, h))
        picture.paste(film[k * STEP // 50 % len(film)].resize((w, h), Image.NEAREST), (0, 0), grid)
        sheet.paste(picture, (GAP + i % COLS * (w + GAP), GAP + i // COLS * (h + GAP)))
    frames.append(sheet)
mosaic = Image.new("RGB", (frames[0].width, frames[0].height * 8))
for i in range(8):
    mosaic.paste(frames[i * len(frames) // 8], (0, i * frames[0].height))
palette = mosaic.quantize(160, dither=Image.Dither.NONE)
out = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
target = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "docs" / f"{theme}.gif"
out[0].save(target, save_all=True, append_images=out[1:], duration=STEP, loop=0, optimize=True)
print(target, out[0].size, target.stat().st_size // 1024, "KB")
