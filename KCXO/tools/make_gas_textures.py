# Paints clean KCXO GAS wall textures from Payam's layout templates (same UV layout).
import sys, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
src, out = sys.argv[1], sys.argv[2]
BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
random.seed(4)

def noise(w, h, base, amp):
    n = np.random.default_rng(7).normal(0, amp, (h // 4, w // 4)).astype(np.float32)
    n = np.array(Image.fromarray(n).resize((w, h), Image.BILINEAR))
    a = np.clip(np.array(base, np.float32)[None, None, :] + n[..., None], 0, 255)
    return a

def window(d, box, s):
    x0, y0, x1, y1 = box
    f = max(3, s // 2)
    d.rectangle(box, fill=(70, 72, 76))                       # frame
    gx0, gy0, gx1, gy1 = x0 + f, y0 + f, x1 - f, y1 - f
    h = gy1 - gy0
    for i in range(h):                                        # glass: sky reflection gradient
        t = i / max(1, h - 1)
        c = (int(95 - 45 * t), int(115 - 50 * t), int(135 - 50 * t))
        d.line([(gx0, gy0 + i), (gx1, gy0 + i)], fill=c)
    w = x1 - x0                                               # mullions
    nm = max(1, round(w / (s * 14)))
    for k in range(1, nm + 1):
        mx = x0 + w * k // (nm + 1)
        d.rectangle([mx - f // 2, y0, mx + f // 2, y1], fill=(70, 72, 76))
    d.rectangle([x0 - 1, y1, x1 + 1, y1 + f + 1], fill=(165, 165, 160))   # sill

def door(d, box, glass, s):
    x0, y0, x1, y1 = box
    f = max(3, s)
    d.rectangle(box, fill=(60, 62, 66))
    if glass:
        mx = (x0 + x1) // 2
        for gx0, gx1 in ((x0 + f, mx - f // 2), (mx + f // 2, x1 - f)):
            for i in range(y0 + f, y1 - f):
                t = (i - y0) / (y1 - y0)
                d.line([(gx0, i), (gx1, i)], fill=(int(70 - 35 * t), int(85 - 40 * t), int(100 - 45 * t)))
        hy = y0 + (y1 - y0) // 2
        d.rectangle([mx - 2 * f, hy, mx - f, hy + f // 2], fill=(190, 190, 190))
        d.rectangle([mx + f, hy, mx + 2 * f, hy + f // 2], fill=(190, 190, 190))
    else:
        d.rectangle([x0 + f, y0 + f, x1 - f, y1 - 1], fill=(150, 152, 150))
        hy = y0 + (y1 - y0) // 2
        d.rectangle([x1 - 4 * f, hy, x1 - 2 * f, hy + f], fill=(60, 60, 60))

def text_in(d, box, txt, col, fill_frac=0.8):
    x0, y0, x1, y1 = box
    size = int((y1 - y0) * fill_frac)
    while size > 6:
        fnt = ImageFont.truetype(BOLD, size)
        l, t, r, b = d.textbbox((0, 0), txt, font=fnt)
        if r - l <= (x1 - x0) * 0.96: break
        size -= 1
    l, t, r, b = d.textbbox((0, 0), txt, font=fnt)
    d.text(((x0 + x1 - (r - l)) / 2 - l, (y0 + y1 - (b - t)) / 2 - t), txt, font=fnt, fill=col)

# ---------------- hangar east wall (4096x1024, 64 px/m, wall below row 450)
W, H = 4096, 1024
a = noise(W, H, (214, 214, 208), 3)
for x in range(0, W, 13):                     # corrugated siding ribs every ~0.2 m
    a[:, x:x + 3] *= 0.93
    a[:, x + 3:x + 5] *= 1.03
a[450:499] = noise(W, 49, (176, 176, 173), 2)  # gutter / fascia band
a[497:499] *= 0.7
a[1012:] *= 0.8                               # dirt line at the base
img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
d = ImageDraw.Draw(img)
for b in [(70, 499, 289, 583), (1139, 499, 1345, 583), (1433, 499, 1645, 583), (1868, 499, 2068, 583),
          (2163, 499, 2362, 583), (2496, 499, 2701, 583), (2835, 499, 3047, 583), (3494, 499, 3687, 583),
          (3814, 499, 4007, 583)]:
    window(d, b, 6)
for b in [(1664, 608, 1735, 749), (1766, 608, 1850, 749)]:
    door(d, b, False, 4)
text_in(d, (441, 550, 1127, 641), "F.B.O.  123.3", (178, 22, 26), 0.75)
img.save(f"{out}/kcxo_gas_eastwall_ALBD.png")

# ---------------- FBO front (2048x1024, 115.7 px/m): white ribbed metal siding, signage as in Payam's photo
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SERIF_I = "/usr/share/fonts/truetype/freefont/FreeSerifBoldItalic.ttf"

def spaced(d, box, txt, col, font_path, fill_frac=0.9, spacing=0.12, anchor="c"):
    """Draws txt inside box with extra letter spacing (fraction of the font size)."""
    x0, y0, x1, y1 = box
    size = int((y1 - y0) * fill_frac)
    while True:
        fnt = ImageFont.truetype(font_path, size)
        widths = [d.textlength(ch, font=fnt) for ch in txt]
        total = sum(widths) + spacing * size * (len(txt) - 1)
        if total <= (x1 - x0) or size < 8: break
        size -= 1
    l, t, r, b = d.textbbox((0, 0), "H", font=fnt)
    x = x0 if anchor == "l" else (x1 - total if anchor == "r" else (x0 + x1 - total) / 2)
    y = (y0 + y1 - (b - t)) / 2 - t
    for ch, w in zip(txt, widths):
        d.text((x, y), ch, font=fnt, fill=col)
        x += w + spacing * size
    return x

def dark_window(d, box, s):
    x0, y0, x1, y1 = box
    f = max(4, s)
    d.rectangle(box, fill=(28, 28, 30))                       # black aluminium frame
    gx0, gy0, gx1, gy1 = x0 + f, y0 + f, x1 - f, y1 - f
    for i in range(gy1 - gy0):                                # dark tinted glass, sky glint at the top
        t = i / max(1, gy1 - gy0 - 1)
        c = (int(70 - 45 * t), int(78 - 48 * t), int(88 - 52 * t))
        d.line([(gx0, gy0 + i), (gx1, gy0 + i)], fill=c)
    w = x1 - x0
    nm = max(1, round(w / (s * 22)))                          # vertical mullions
    for k in range(1, nm + 1):
        mx = x0 + w * k // (nm + 1)
        d.rectangle([mx - f // 2, y0, mx + f // 2, y1], fill=(28, 28, 30))
    d.rectangle([x0 - 2, y1, x1 + 2, y1 + f], fill=(200, 200, 196))  # sill flashing

W, H = 2048, 1024
a = noise(W, H, (232, 232, 228), 3)
RIB = 27                                                       # ~0.23 m rib pitch
for x in range(0, W, RIB):
    a[:, x:x + 4] *= 0.91                                      # shadow side of the rib
    a[:, x + 4:x + 7] *= 1.04                                  # lit crest
    a[:, x + 7:x + 9] *= 0.97
a[1000:] *= 0.78                                               # base trim / dirt
img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
d = ImageDraw.Draw(img)
for b in [(192, 746, 513, 920), (589, 746, 779, 920), (1228, 746, 1434, 920), (1515, 746, 1774, 920),
          (1863, 746, 2018, 920)]:
    dark_window(d, b, 9)
# glass double door with black frame
x0, y0, x1, y1 = 854, 746, 1164, 1024
d.rectangle([x0, y0, x1, y1], fill=(22, 22, 24))
mx = (x0 + x1) // 2
for gx0, gx1 in ((x0 + 14, mx - 7), (mx + 7, x1 - 14)):
    for i in range(y0 + 40, y1 - 30):
        t = (i - y0) / (y1 - y0)
        d.line([(gx0, i), (gx1, i)], fill=(int(60 - 35 * t), int(66 - 38 * t), int(74 - 42 * t)))
d.rectangle([x0 + 14, y0 + 12, x1 - 14, y0 + 34], fill=(45, 50, 58))        # transom
d.rectangle([mx - 24, 880, mx - 14, 940], fill=(170, 170, 170))
d.rectangle([mx + 14, 880, mx + 24, 940], fill=(170, 170, 170))
# signage: big red serif lettering, then "THE F.B.O." / TERMINAL (navy) / 123.3 on one line
spaced(d, (60, 592, 1990, 704), "GENERAL  AVIATION  SERVICES", (170, 28, 36), SERIF, 0.95, 0.10)
d.line([(430, 742), (1720, 742)], fill=(30, 30, 30), width=3)                # thin rule under line 2
x = spaced(d, (440, 712, 640, 740), '"THE F.B.O."', (25, 25, 25), SERIF_I, 0.9, 0.04, "l")
x = spaced(d, (x + 20, 704, 1500, 742), "TERMINAL", (30, 55, 120), SERIF, 1.0, 0.06, "l")
spaced(d, (x + 30, 712, 1720, 740), "123.3", (25, 25, 25), SERIF, 0.9, 0.04, "l")
img.save(f"{out}/kcxo_gas_fbofront_ALBD.png")
print("ok")
