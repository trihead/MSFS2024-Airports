# Textures for the KCXO Hangar 6-A model: blue horizontal corrugated cladding and the wall signs.
#   python make_hangar_6a_textures.py <modelLib/texture folder> <bold oblique .ttf> <bold .ttf>
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT, ITALIC, BOLD = sys.argv[1:4]
XML = """<?xml version="1.0" encoding="utf-8"?>
<BitmapConfiguration>
	<BitmapSlot>{slot}</BitmapSlot>
	<UserFlags type="_DEFAULT">QUALITYHIGH</UserFlags>
{extra}</BitmapConfiguration>
"""

def save(img, name, slot="MTL_BITMAP_DECAL0", opaque=True):
    img.save(f"{OUT}/{name}.png")
    extra = "\t<ForceNoAlpha>true</ForceNoAlpha>\n" if opaque else ""
    with open(f"{OUT}/{name}.png.xml", "w", encoding="utf-8", newline="\n") as f:
        f.write(XML.format(slot=slot, extra=extra))

# Corrugated cladding: 1 UV tile = 1.08 m = 4 rounded ribs, ribs run horizontally.
N = 256
v = np.arange(N) / N
h = np.abs(np.sin(np.pi * 4 * v)) ** 0.7
shade = 0.72 + 0.30 * h
rng = np.random.default_rng(6)
a = shade[:, None] * (1 + rng.normal(0, 0.006, (N, N)))
rgb = np.clip(a[..., None] * np.array([8, 102, 164]), 0, 255).astype(np.uint8)
save(Image.fromarray(rgb), "kcxo_h6a_blue_ALBD")
# Normal map, DirectX style (green down): the surface tilts along v only.
dh = np.gradient(np.concatenate([h, h, h]))[N:2 * N] * N * 0.035
nz = 1 / np.sqrt(1 + dh ** 2)
g = np.tile((-dh * nz * 0.5 + 0.5)[:, None], (1, N))
nrm = np.dstack([np.full((N, N), 0.5), g, np.tile((nz * 0.5 + 0.5)[:, None], (1, N))])
save(Image.fromarray((nrm * 255).astype(np.uint8)), "kcxo_h6a_blue_NORM", "MTL_BITMAP_NORMAL")

# Signs atlas, 512 x 256: ATP (top half), 6-A (lower left), 10030 (lower right).
S = Image.new("RGBA", (512, 256), (40, 40, 42, 0))
d = ImageDraw.Draw(S)

def text(box, s, font, fill):
    x0, y0, x1, y1 = box
    size = 300
    while True:
        f = ImageFont.truetype(font, size)
        l, t, r, b = d.textbbox((0, 0), s, font=f)
        if r - l <= x1 - x0 and b - t <= y1 - y0:
            break
        size -= 2
    d.text(((x0 + x1 - r - l) / 2, (y0 + y1 - b - t) / 2), s, font=f, fill=fill)

d.polygon([(34, 4), (508, 4), (478, 124), (4, 124)], fill=(176, 32, 40, 255))
text((70, 20, 442, 108), "ATP", ITALIC, (240, 240, 240, 255))
text((8, 140, 248, 248), "6-A", BOLD, (40, 40, 42, 255))
text((280, 150, 500, 238), "10030", BOLD, (40, 40, 42, 255))
save(S, "kcxo_h6a_signs_ALBD", opaque=False)
