# Textures for the KCXO airport office (kcxo_airport_office).
#   python make_airport_office_textures.py <modelLib/texture folder>
# Needs Pillow, numpy and the Liberation/Arial fonts.
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = sys.argv[1]
rng = np.random.default_rng(11)

XML = """<?xml version="1.0" encoding="utf-8"?>
<BitmapConfiguration>
	<BitmapSlot>MTL_BITMAP_DECAL0</BitmapSlot>
	<UserFlags type="_DEFAULT">QUALITYHIGH</UserFlags>
%s</BitmapConfiguration>
"""

def save(img, name, alpha=False):
    p = os.path.join(OUT, name)
    img.save(p)
    with open(p + ".xml", "w", encoding="utf-8", newline="\r\n") as f:
        f.write(XML % ("" if alpha else "\t<ForceNoAlpha>true</ForceNoAlpha>\n"))

def noise(n, cell):
    """Tileable smooth noise, about -1..1."""
    k = n // cell
    a = Image.fromarray((rng.random((k, k)) * 255).astype(np.uint8))
    big = Image.new("L", (k * 3, k * 3))
    for i in range(3):
        for j in range(3):
            big.paste(a, (i * k, j * k))
    big = big.resize((n * 3, n * 3), Image.BICUBIC).crop((n, n, 2 * n, 2 * n))
    return np.asarray(big, np.float32) / 127.5 - 1

def font(size, bold=False):
    for f in (["/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf" % ("Bold" if bold else "Regular"),
               r"C:\Windows\Fonts\%s.ttf" % ("arialbd" if bold else "arial")]):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    raise SystemExit("no font found")

# ---- wall: painted stucco, one tile = 3 x 3 m, score lines at 0.8 m and every 3 m across
N = 1024
v = noise(N, 128) * 2.5 + noise(N, 32) * 1.5 + noise(N, 4) * 2.5
rgb = np.array([196, 184, 166], np.float32)[None, None] + v[..., None]
z = 3.0 * (1 - (np.arange(N) + 0.5) / N)
rgb[np.abs(z - 0.8) < 0.008] *= 0.72
rgb[:, :5] *= 0.86
rgb[z < 0.25] *= (0.90 + 0.10 * z[z < 0.25] / 0.25)[:, None, None]      # splash-back dirt
save(Image.fromarray(rgb.clip(0, 255).astype(np.uint8)), "kcxo_office_wall_ALBD.png")

# ---- shrubs: leafy noise, 1 x 1 m
n = noise(512, 4) * 26 + noise(512, 16) * 16 + noise(512, 64) * 8
rgb = np.array([52, 70, 34], np.float32)[None, None] + n[..., None] * np.array([0.9, 1.0, 0.55])
save(Image.fromarray(rgb.clip(4, 255).astype(np.uint8)), "kcxo_office_shrub_ALBD.png")

# ---- sign: traced from the photo of the front wall (3.2 : 1)
S = 2
W, H = 1024 * S, 320 * S
m = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(m)
s = lambda *a: [x * S for x in a]
w = 30 * S
d.ellipse(s(14, 138, 184, 308), outline=255, width=w)                    # C
d.polygon(s(150, 120, 260, 120, 260, 330, 190, 330, 128, 223), fill=0)
d.ellipse(s(262, 138, 432, 308), outline=255, width=w)                   # O

def stroke(pts, w0, w1, n=400):
    """Cubic Bezier stroke with a tapering width."""
    p = np.array(pts, np.float32) * S
    for i in range(n + 1):
        t = i / n
        q = (1-t)**3*p[0] + 3*(1-t)**2*t*p[1] + 3*(1-t)*t*t*p[2] + t**3*p[3]
        r = (w0 + (w1 - w0) * t) * S / 2
        d.ellipse((q[0]-r, q[1]-r, q[0]+r, q[1]+r), fill=255)
stroke([(128, 294), (178, 280), (200, 200), (258, 144)], 30, 24)         # X, rising stroke
stroke([(290, 294), (220, 284), (160, 180), (186, 118)], 30, 18)         # X, falling stroke ...
stroke([(186, 118), (206, 66), (300, 44), (420, 36)], 18, 5)             # ... that becomes the flight path
d.polygon(s(396, 32, 470, 24, 548, 14, 556, 19, 474, 36, 402, 44), fill=255)   # aircraft
d.polygon(s(452, 28, 420, 52, 436, 52, 488, 28), fill=255)
d.polygon(s(400, 36, 388, 16, 398, 16, 416, 33), fill=255)

def smallcaps(x, base, text, big, small, bold=False):
    for ch in text:
        f = font((big if ch.isupper() else small) * S, bold)
        d.text((x * S, base * S), ch.upper(), font=f, fill=255, anchor="ls",
               stroke_width=S)
        x += f.getlength(ch.upper()) / S + 2.5
smallcaps(492, 156, "Conroe", 66, 51)
smallcaps(492, 228, "North Houston", 66, 51)
smallcaps(494, 292, "REGIONAL AIRPORT", 36, 36, True)
box = m.getbbox()
sign = Image.new("RGBA", (W, H), (16, 16, 20, 0))
if box[2] > W - 8:
    raise SystemExit("sign text runs off the texture: %s" % (box,))
sign.putalpha(m)
sign = sign.resize((2048, 1024), Image.LANCZOS)      # power of two for MSFS; the UVs squeeze it back to 3.2 : 1
save(sign, "kcxo_office_sign_ALBD.png", alpha=True)

# ---- 11A unit number
m = Image.new("L", (256, 128), 0)
ImageDraw.Draw(m).text((128, 64), "11A", font=font(110, True), fill=255, anchor="mm")
num = Image.new("RGBA", m.size, (16, 16, 20, 0)); num.putalpha(m)
save(num, "kcxo_office_number_ALBD.png", alpha=True)
