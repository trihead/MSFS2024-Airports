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

# ---------------- FBO front (2048x1024, 115.7 px/m), stucco wall
W, H = 2048, 1024
a = noise(W, H, (224, 222, 214), 4)
a[1004:] *= 0.82
img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
d = ImageDraw.Draw(img)
for b in [(192, 746, 513, 920), (589, 746, 779, 920), (1228, 746, 1434, 920), (1515, 746, 1774, 920),
          (1863, 746, 2018, 920)]:
    window(d, b, 9)
door(d, (854, 746, 1164, 1024), True, 7)
text_in(d, (81, 595, 1967, 701), "GENERAL AVIATION SERVICES", (178, 22, 26), 0.8)
text_in(d, (409, 702, 1639, 735), "THE F.B.O. TERMINAL   123.3", (20, 40, 110), 0.85)
img.save(f"{out}/kcxo_gas_fbofront_ALBD.png")
print("ok")
