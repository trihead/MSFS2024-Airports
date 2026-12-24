# Builds the three T-hangar rows between the tower and the airport office:
#   kcxo_hangar_13 = 10290 (light roof), kcxo_hangar_14 = red roof, kcxo_hangar_15 = 10270 (patched roof, tall south unit)
#   python make_t_hangars.py <modelLib folder>
# Needs only numpy and Pillow. It writes the textures, three glTF LODs per hangar and the model XML. The GUIDs are those
# of the placeholder boxes, so the hangars keep their place in the scene and KCXO.xml does not change.
#
# Building frame (metres): origin = centre of the OSM outline on the ground, +Y = north end (true 17), +X = runway side,
# Z up. In MSFS the XML heading is the bearing of model -Y; hangar 14 is placed at 16.94 instead of 196.94, so its model
# is turned 180 degrees here (TURNED).
#
# Sizes come from OSM, everything else from Payam's Google Earth screenshots. These only show the runway side, the south
# ends and the roofs: the doors on the west sides are assumed.
import json, os, sys
import numpy as np
from PIL import Image

OUT = sys.argv[1]
TEX = os.path.join(OUT, "texture")
GUID = {13: "a4fef170-8fbb-4442-88ba-de0a3ca673de", 14: "e3287a40-d15b-4345-b059-a0aa626bfb30",
        15: "03f2b154-881d-4ae9-839b-cc15d1600f7f"}
SIZE = {13: (12.3, 102.2), 14: (12.25, 94.5), 15: (11.5, 120.9)}    # width, length
TURNED = {14}
MIN_SIZE = (20, 6, 0)
FOOT = -0.6                                                         # walls continue below sloping ground
rng = np.random.default_rng(1315)

# ================================================================ textures
XML = """<?xml version="1.0" encoding="utf-8"?>
<BitmapConfiguration>
	<BitmapSlot>{}</BitmapSlot>
	<UserFlags type="_DEFAULT">QUALITYHIGH</UserFlags>
	<ForceNoAlpha>true</ForceNoAlpha>
</BitmapConfiguration>
"""

def save(a, name, slot="MTL_BITMAP_DECAL0"):
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(f"{TEX}/{name}.png")
    with open(f"{TEX}/{name}.png.xml", "w", encoding="utf-8", newline="\n") as f:
        f.write(XML.format(slot))

def noise(h, w, cy, cx):
    """Smooth noise, about 0..1, with cells of cy x cx pixels."""
    g = rng.random((max(2, round(h / cy)) + 1, max(2, round(w / cx)) + 1)).astype(np.float32)
    return np.asarray(Image.fromarray(g).resize((w, h), Image.BICUBIC))

def mix(a, b, t):
    return a + (np.asarray(b, np.float32) - a) * t[..., None]

def ribs_normal(height, px_per_m):
    """DirectX normal map of ribs that only vary along u."""
    d = np.gradient(height, axis=1) * px_per_m
    nz = 1 / np.sqrt(1 + d * d)
    return np.dstack([(-d * nz * .5 + .5), np.full_like(d, .5), nz * .5 + .5]) * 255

# ---- roofs: 4096 x 2048 atlas, one row per slope, row top = ridge, u = metres from the south end
ATLAS_W, ATLAS_H, ROW = 4096, 2048, 320
PPM = 33.5
ROOF_ROW = {(15, "W"): 0, (15, "E"): 1, (14, "W"): 2, (14, "E"): 3, (13, "W"): 4, (13, "E"): 4, "block": 5}
RUST, DARKRED = (98, 41, 33), (112, 43, 40)
atlas = np.zeros((ATLAS_H, ATLAS_W, 3), np.float32) + 190
bump = np.zeros((ATLAS_H, ATLAS_W), np.float32)
U = np.arange(ATLAS_W, dtype=np.float32) / PPM

def ribs(pitch):
    """0 in the pan, 1 on the crest."""
    return np.clip(np.cos(2 * np.pi * U / pitch) * 1.6 + 0.1, 0, 1)[None, :]

def patch(row, m0, m1, kind, v0=0.0, v1=1.0):
    y0, y1 = int((row + v0) * ROW), int((row + v1) * ROW)
    x0, x1 = max(0, round(m0 * PPM)), min(ATLAS_W, round(m1 * PPM))
    h, w = y1 - y0, x1 - x0
    rib = np.repeat((ribs(0.30) if kind in ("metal", "light", "white") else ribs(0.65))[:, x0:x1], h, 0)
    streak = noise(h, w, 90, 5) * .6 + noise(h, w, 30, 4) * .4       # runs down the slope
    cloud = noise(h, w, 70, 110)
    fine = noise(h, w, 3, 3)
    c = np.zeros((h, w, 3), np.float32)
    if kind == "metal":
        c += np.array((172, 183, 192)) + rng.uniform(-7, 7)
        c = mix(c, (128, 138, 146), np.clip(streak - .55, 0, 1) * .8) + (cloud[..., None] - .5) * 14
    elif kind == "light":
        c += (190, 199, 199)
        c = mix(c, (142, 150, 148), np.clip(streak - .5, 0, 1) * .8) + (cloud[..., None] - .5) * 18
    elif kind == "white":
        c += (222, 224, 222)
        c = mix(c, (165, 160, 150), np.clip(streak - .55, 0, 1))
    elif kind == "red":
        c += DARKRED
        c = mix(c, (150, 78, 66), rib * (.16 + .6 * np.clip(streak - .45, 0, 1)))
        c += (cloud[..., None] - .5) * 22
    elif kind == "striped":                                          # paint left on the crests only
        c += RUST
        c = mix(c, (150, 74, 52), np.clip(cloud * 1.1 - .1, 0, 1))
        c = mix(c, (205, 170, 148), np.clip(rib * 1.3 - .2, 0, 1) * np.clip(.35 + streak * .9, 0, 1))
    else:                                                            # "peelNN": white paint peeling off rust
        share = int(kind[4:]) / 100                                  # share of rust
        f = noise(h, w, 60, 6) * .4 + noise(h, w, 16, 3) * .35 + cloud * .5 - rib * .3
        t = np.quantile(f, 1 - share)
        c += (208, 208, 203)
        c = mix(c, (150, 92, 74), np.clip((f - t) * 18 + 1.2, 0, 1) * .8)
        c = mix(c, np.array(RUST) + (12, 2, 2), np.clip((f - t) * 22, 0, 1))
    c *= (.93 + .10 * rib + (fine - .5) * .08)[..., None]
    # sheet laps across the slope and a dirty eave
    v = np.linspace(v0, v1, h)[:, None]
    lap = np.exp(-((v - .52) * ROW / 1.6) ** 2)
    c *= (1 - .22 * lap - .16 * np.clip((v - .93) / .07, 0, 1))[..., None]
    atlas[y0:y1, x0:x1] = c
    bump[y0:y1, x0:x1] = rib * (.022 if kind in ("metal", "light", "white") else .04)

def px(points, x0, scale):
    """Patch limits read off the top-down screenshot (pixels) to metres from the south end."""
    return [((a - x0) / scale, (b - x0) / scale, k) for a, b, k in points]

R15 = {"W": [(75, 286, "metal"), (286, 352, "peel55"), (352, 481, "metal"), (481, 566, "peel85"), (566, 610, "metal"),
             (610, 823, "peel60"), (823, 900, "metal")],
       "E": [(75, 288, "metal"), (288, 374, "peel55"), (374, 507, "metal"), (507, 546, "peel35"), (546, 634, "metal"),
             (634, 638, "red"), (638, 644, "white"), (644, 780, "peel68"), (780, 789, "white"), (789, 805, "peel60"),
             (805, 900, "metal")]}
R14 = {"W": [(170, 270, "striped"), (270, 390, "red"), (390, 523, "striped"), (523, 542, "red"), (542, 546, "striped"),
             (546, 616, "red"), (616, 720, "striped"), (720, 815, "red")],
       "E": [(170, 246, "red"), (246, 252, "striped"), (252, 564, "red"), (564, 815, "striped")]}
for s in "WE":
    for a, b, k in px(R15[s], 75, 6.74):
        patch(ROOF_ROW[15, s], a, b, k)
    for a, b, k in px(R14[s], 176, 6.667):
        patch(ROOF_ROW[14, s], a, b, k)
patch(ROOF_ROW[14, "E"], (560 - 176) / 6.667, (563.6 - 176) / 6.667, "white", .08, .6)
patch(ROOF_ROW[13, "W"], 0, 104, "light")
patch(ROOF_ROW["block"], 0, 40, "red")                               # west slope at u 0, east slope at u 20 m
# pale fastener rows on the newer sheets of 15
for s, a, b in (("W", 352, 453), ("E", 374, 420), ("W", 823, 900), ("E", 805, 900)):
    y = ROOF_ROW[15, s] * ROW
    xa, xb = (int((q - 75) / 6.74 * PPM) for q in (a, b))
    for v in (.27, .52, .77):
        q = atlas[y + int(v * ROW):y + int(v * ROW) + 3, xa:xb]
        q += (225 - q) * .6
save(atlas, "kcxo_thangar_roofs_ALBD")
half = np.asarray(Image.fromarray(bump).resize((ATLAS_W // 2, ATLAS_H // 2), Image.BOX))
save(ribs_normal(half, PPM / 2), "kcxo_thangar_roofs_NORM", "MTL_BITMAP_NORMAL")

# ---- walls: white ribbed sheet, 20 m x one wall height, tiles along u
W, H = 2048, 512
TILE = 20.0
u = np.arange(W) / W * TILE
rib = np.repeat(np.clip(np.abs(((u / .3125) % 1) - .5) * 8 - 2.6, 0, 1)[None, :], H, 0).astype(np.float32)
rib = 1 - rib                                                        # narrow raised ribs, 64 per tile
v = np.linspace(0, 1, H, dtype=np.float32)[:, None]                  # 0 = eave, 1 = ground

def tiled(cy, cx):
    """Noise that repeats along u: the last 200 pixels fade into what comes before the first one."""
    n = noise(H, W + 200, cy, cx)
    t = np.linspace(0, 1, 200, dtype=np.float32)[None, :]
    out = n[:, 200:].copy()
    out[:, -200:] = out[:, -200:] * (1 - t) + n[:, :200] * t
    return out

wall = np.zeros((H, W, 3), np.float32) + (214, 217, 216)
st, cl = tiled(160, 9), tiled(120, 160)
wall += (cl[..., None] - .5) * 16
wall = mix(wall, (150, 146, 138), np.clip(st - .55, 0, 1) * 1.1 * (1 - v * .5))
wall = mix(wall, (128, 118, 104), np.clip((v - .80 - .10 * (tiled(500, 40) - .5)) / .2, 0, 1) ** 1.4 * .75)     # splash dirt
rust = np.clip(tiled(420, 12) - .80, 0, 1) * 4
wall = mix(wall, (138, 78, 50), np.clip(rust * (np.clip(1 - v * 2.2, 0, 1) + np.clip(v * 4 - 3.1, 0, 1)), 0, .7))
wall *= (.95 + .07 * rib)[..., None]
save(wall, "kcxo_thangar_wall_ALBD")
save(ribs_normal(rib * .018, W / TILE), "kcxo_thangar_wall_NORM", "MTL_BITMAP_NORMAL")

# ================================================================ materials
def lin(r, g, b):
    return [round(((q / 255 + .055) / 1.055) ** 2.4 if q > 10 else q / 255 / 12.92, 4) for q in (r, g, b)] + [1]

MATS = {  # base colour factor, metallic, roughness, texture
    "roof": ([1, 1, 1, 1], .1, .6, "roofs"),
    "white": (lin(250, 252, 252), .05, .55, "wall"),                 # 10290 and the red-roof row
    "grey": (lin(218, 224, 230), .1, .6, "wall"),                    # 10270, duller sheets
    "slate": (lin(92, 99, 108), .1, .6, "wall"),                     # big doors of the tall unit
    "trim": (lin(222, 224, 223), .05, .5, None),
    "rusty": (lin(118, 52, 42), .1, .8, None),
    "shade": (lin(70, 72, 74), .1, .8, None),                        # tracks, inside of the open bay
    "maroon": (lin(96, 32, 38), .0, .5, None),
    "steel": (lin(140, 146, 150), .2, .5, None),
    "floor": (lin(140, 138, 132), .0, .9, None),
}

# ================================================================ mesh building
class Mesh:
    def __init__(self):
        self.parts = {}

    def quad(self, mat, pts, out, uv=None):
        p = np.array(pts, float)
        n = np.cross(p[1] - p[0], p[2] - p[0])
        uv = np.zeros((len(p), 2)) if uv is None else np.array(uv, float)
        if n @ np.array(out, float) < 0:
            p, uv, n = p[::-1], uv[::-1], -n
        P, N, T, I = self.parts.setdefault(mat, ([], [], [], []))
        k = len(P)
        P += list(p)
        N += [n / np.linalg.norm(n)] * len(p)
        T += list(uv)
        for i in range(1, len(p) - 1):
            I += [k, k + i, k + i + 1]

    def box(self, mat, x0, x1, y0, y1, z0, z1, skip=""):
        c = {"x": (x0, x1), "y": (y0, y1), "z": (z0, z1)}
        for a, (p, q) in {"x": "yz", "y": "xz", "z": "xy"}.items():
            for s in (0, 1):
                if "-+"[s] + a in skip.split():
                    continue
                pts = [[{a: c[a][s], p: c[p][i], q: c[q][j]}[k] for k in "xyz"] for i, j in ((0, 0), (1, 0), (1, 1), (0, 1))]
                self.quad(mat, pts, [(2 * s - 1) * (k == a) for k in "xyz"])

    def wall(self, mat, a, b, z0, z1, out, top=None, shift=0.0, ztop=None):
        """Upright sheet from plan point a to b; top = heights at a and b if sloping, ztop = height that maps to v 0."""
        a, b = np.array(a, float), np.array(b, float)
        L = np.linalg.norm(b - a)
        ta, tb = top or (z1, z1)
        zt = ztop or max(ta, tb)
        V = lambda z: min(.998, max(.002, 1 - z / zt))
        self.quad(mat, [(*a, z0), (*b, z0), (*b, tb), (*a, ta)], (*out, 0),
                  [(shift / TILE, V(z0)), ((shift + L) / TILE, V(z0)), ((shift + L) / TILE, V(tb)), (shift / TILE, V(ta))])

def slope(m, row, length, u0, x_ridge, z_ridge, x_eave, z_eave, y0, y1, y_origin, thick):
    """One roof slope. u follows the length so that every patch sits where it is in the screenshot."""
    pad = .008
    vt, vb = (row + pad) * ROW / ATLAS_H, (row + 1 - pad) * ROW / ATLAS_H
    U = lambda y: (min(max(y - y_origin, .05), length - .05) + u0) * PPM / ATLAS_W
    m.quad("roof", [(x_ridge, y0, z_ridge), (x_ridge, y1, z_ridge), (x_eave, y1, z_eave), (x_eave, y0, z_eave)], (0, 0, 1),
           [(U(y0), vt), (U(y1), vt), (U(y1), vb), (U(y0), vb)])
    if thick:                                                       # underside, so the overhang is not paper thin
        t = .07
        m.quad("shade", [(x_ridge, y0, z_ridge - t), (x_ridge, y1, z_ridge - t), (x_eave, y1, z_eave - t),
                         (x_eave, y0, z_eave - t)], (0, 0, -1))
        s = np.sign(x_eave - x_ridge)
        m.quad("trim", [(x_eave, y0, z_eave - t), (x_eave, y1, z_eave - t), (x_eave, y1, z_eave), (x_eave, y0, z_eave)], (s, 0, 0))

def gable_roof(m, no, x0, x1, y0, y1, eave, ridge, lod, rows, us, over=.28, over_n=None):
    xm = (x0 + x1) / 2
    drop = (ridge - eave) * over / (x1 - xm)
    ya, yb = y0 - over, y1 + (over if over_n is None else over_n)
    for s, xe in (("W", x0 - over), ("E", x1 + over)):
        slope(m, rows[s], y1 - y0, us[s], xm, ridge + .06, xe, eave - drop + .06, ya, yb, y0, lod < 2)
        if lod < 2:                                                 # gable trim
            for y, d in ((ya, -1), (yb, 1)):
                z = [(xm, ridge + .07), (xe, eave - drop + .07)]
                m.quad("trim", [(z[0][0], y + d * .02, z[0][1]), (z[1][0], y + d * .02, z[1][1]),
                                (z[1][0], y + d * .02, z[1][1] - .2), (z[0][0], y + d * .02, z[0][1] - .2)], (0, d, 0))

def gable_wall(m, mat, y, out, x0, x1, eave, ridge, z0=FOOT):
    xm = (x0 + x1) / 2
    m.wall(mat, (x0, y), (xm, y), z0, 0, (0, out), (eave, ridge), 1.0, ridge)
    m.wall(mat, (xm, y), (x1, y), z0, 0, (0, out), (ridge, eave), 1.0 + xm - x0, ridge)

def door_row(m, mat, x, side, y0, edges, eave, lod, posts):
    """Sliding door leaves on a long side; edges are metres from y0. Neighbouring leaves hang on separate tracks."""
    head = eave - .42
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        back = .10 if i % 2 else .22
        xf = x - side * back
        shift = float(rng.uniform(0, TILE)) // .3125 * .3125
        m.wall(mat, (xf, y0 + a), (xf, y0 + b), FOOT, head, (side, 0), shift=shift, ztop=eave)
        if lod:
            continue
        for y in (y0 + a, y0 + b):                                  # leaf edges step in and out
            m.quad("shade", [(xf, y, 0), (xf - side * .12, y, 0), (xf - side * .12, y, head), (xf, y, head)],
                   (0, 1 if y > y0 + a else -1, 0))
        ym = y0 + a + .28
        m.box("steel", *sorted((xf, xf + side * .05)), ym, ym + .05, 1.0, 1.35)     # pull handle
        if posts:
            m.box(posts, *sorted((x - side * .2, x + side * .03)), y0 + a - .07, y0 + a + .07, FOOT, head)
    a, b = y0 + edges[0], y0 + edges[-1]
    m.wall(mat, (x, a), (x, b), head, eave, (side, 0), ztop=eave * 1.3)                             # header above the doors
    m.quad("shade", [(x, a, head), (x, b, head), (x - side * .3, b, head), (x - side * .3, a, head)], (0, 0, -1))
    if lod == 0:
        m.box("steel", *sorted((x, x + side * .09)), a, b, head - .10, head + .04)                 # track cover
    if lod < 2:
        for y, d in ((a, 1), (b, -1)):                              # jambs
            m.quad(mat, [(x, y, FOOT), (x - side * .3, y, FOOT), (x - side * .3, y, head), (x, y, head)], (0, d, 0))

def long_side(m, mat, x, side, y0, y1, eave):
    m.wall(mat, (x, y0), (x, y1), FOOT, eave, (side, 0), shift=float(rng.uniform(0, 9)))

def walk_door(m, mat, x, side, y0, w=.95, h=2.1):
    m.box("trim", *sorted((x - side * .02, x + side * .05)), y0 - .09, y0 + w + .09, 0, h + .09)
    m.box(mat, *sorted((x, x + side * .075)), y0, y0 + w, .03, h)
    m.box("steel", *sorted((x, x + side * .13)), y0 + w - .16, y0 + w - .1, .98, 1.08)

def end_door(m, mat, y, x0, w=.95, h=2.1):
    m.box("trim", x0 - .09, x0 + w + .09, y - .05, y + .02, 0, h + .09)
    m.box(mat, x0, x0 + w, y - .075, y, .03, h)

def steps(a, n, w):
    return [a + i * w for i in range(n + 1)]

def h13(lod):
    m = Mesh()
    w, L = SIZE[13]
    x, y0, y1 = w / 2, -L / 2, L / 2
    eave, ridge = 3.9, 4.75
    # runway side: closed wall, 12 leaves, open bay at the north end
    d0, dw, o1 = 15.4, 6.2, L - .35
    o0 = d0 + 12 * dw
    long_side(m, "white", x, 1, y0, y0 + d0, eave)
    door_row(m, "white", x, 1, y0, steps(d0, 12, dw), eave, lod, "trim")
    if lod < 2:
        a, b, back, head = y0 + o0, y0 + o1, -x + .4, eave - .42
        m.wall("white", (x, a), (x, y1), head, eave, (1, 0), ztop=eave * 1.3)
        m.wall("white", (x, b), (x, y1), FOOT, head, (1, 0), ztop=eave)
        for p, q, out in (((x, a), (back, a), (0, 1)), ((back, a), (back, b), (1, 0)), ((back, b), (x, b), (0, -1))):
            m.quad("shade", [(*p, FOOT), (*q, FOOT), (*q, eave), (*p, eave)], (*out, 0))
        m.quad("shade", [(x, a, eave - .02), (x, b, eave - .02), (back, b, eave - .02), (back, a, eave - .02)], (0, 0, -1))
        m.quad("floor", [(x, a, .03), (x, b, .03), (back, b, .03), (back, a, .03)], (0, 0, 1))
        if lod == 0:
            for y in np.linspace(a, b, 5)[1:-1]:                    # frame posts and roof beams inside
                m.box("steel", back, back + .18, y - .08, y + .08, 0, eave)
                m.box("steel", back, x - .3, y - .06, y + .06, eave - .28, eave - .03)
    else:
        m.quad("shade", [(x, y0 + o0, FOOT), (x, y1, FOOT), (x, y1, eave), (x, y0 + o0, eave)], (1, 0, 0))
    # west side: five doors where the taxi stubs meet the building
    at = 0.0
    for c in (12.7, 30.6, 48.5, 66.5, 84.4):
        long_side(m, "white", -x, -1, y0 + at, y0 + c - dw, eave)
        door_row(m, "white", -x, -1, y0, [c - dw, c, c + dw], eave, lod, None)
        at = c + dw
    long_side(m, "white", -x, -1, y0 + at, y1, eave)
    gable_wall(m, "white", y0, -1, -x, x, eave, ridge)
    gable_wall(m, "white", y1, 1, -x, x, eave, ridge)
    if lod < 2:
        walk_door(m, "maroon", x, 1, y0 + 3.1)
    if lod == 0:
        m.box("shade", 1.9, 2.7, y0 - .06, y0, 1.2, 1.7)            # vent on the south end
        m.box("trim", -.05, .05, y0 - .04, y0, 0, ridge - .1)
        m.box("steel", x, x + .06, y0 + 6.5, y0 + 7.0, 1.3, 1.55)
    r = {s: ROOF_ROW[13, s] for s in "WE"}
    gable_roof(m, 13, -x, x, y0, y1, eave, ridge, lod, r, {"W": 0, "E": 0})
    return m

def h14(lod):
    m = Mesh()
    w, L = SIZE[14]
    x, y0, y1 = w / 2, -L / 2, L / 2
    eave, ridge = 3.9, 4.85
    edges = steps(0.25, 14, 6.1) + [L - .25]
    for s in (1, -1):
        door_row(m, "white", s * x, s, y0, edges, eave, lod, "trim")
        for a, b in ((y0, y0 + .25), (y1 - .25, y1)):
            long_side(m, "white", s * x, s, a, b, eave)
    gable_wall(m, "white", y0, -1, -x, x, eave, ridge)
    gable_wall(m, "white", y1, 1, -x, x, eave, ridge)
    if lod < 2:
        end_door(m, "shade", y0, -x + .9)
    if lod == 0:
        m.box("trim", -.05, .05, y0 - .04, y0, 0, ridge - .1)
    r = {s: ROOF_ROW[14, s] for s in "WE"}
    gable_roof(m, 14, -x, x, y0, y1, eave, ridge, lod, r, {"W": 0, "E": 0})
    # wide ridge cap: new white sheet with a rusty gap, old rusty cap on the north part
    f = lambda q: y0 + (q - 176) / 6.667
    for a, b, mat in ((y0 - .28, f(503), "trim"), (f(503), f(514), "rusty"), (f(514), f(680), "trim"),
                      (f(680), y1 + .28, "rusty")):
        hw = .45 if mat == "trim" else .3
        z = lambda q: ridge + .115 - (ridge - eave) * q / x
        for s in (-1, 1):
            m.quad(mat, [(0, a, z(0)), (0, b, z(0)), (s * hw, b, z(hw)), (s * hw, a, z(hw))], (0, 0, 1))
    return m

def h15(lod):
    m = Mesh()
    w, L = SIZE[15]
    x, y0, y1 = w / 2, -L / 2, L / 2
    eave, ridge = 3.9, 4.95
    yb = y0 + 16.0                                                  # tall unit y0..yb, standing 0.9 m proud on the runway side
    bx0, bx1, beave, bridge = -x, x + .9, 5.35, 7.15
    # row
    long_side(m, "grey", x, 1, yb, yb + 9.6, eave)
    n = 15
    edges = steps(9.6, n, (L - 16.0 - 9.6 - .2) / n)
    door_row(m, "grey", x, 1, yb, edges, eave, lod, None)
    long_side(m, "grey", x, 1, y1 - .2, y1, eave)
    long_side(m, "grey", -x, -1, yb, yb + 9.6, eave)
    door_row(m, "grey", -x, -1, yb, edges, eave, lod, None)
    long_side(m, "grey", -x, -1, y1 - .2, y1, eave)
    gable_wall(m, "grey", y1, 1, -x, x, eave, ridge)
    r = {s: ROOF_ROW[15, s] for s in "WE"}
    xm, drop = 0, (ridge - eave) * .28 / x
    for s, xe in (("W", -x - .28), ("E", x + .28)):
        slope(m, r[s], L, 0, xm, ridge + .06, xe, eave - drop + .06, yb, y1 + .28, y0, lod < 2)
        if lod < 2:
            m.quad("trim", [(xm, y1 + .3, ridge + .07), (xe, y1 + .3, eave - drop + .07), (xe, y1 + .3, eave - drop - .13),
                            (xm, y1 + .3, ridge - .13)], (0, 1, 0))
    if lod < 2:                                                     # narrow ridge cap, pale on the new sheets
        f = lambda q: y0 + (q - 75) / 6.74
        for a, b, mat in ((yb, f(288), "trim"), (f(288), f(374), "rusty"), (f(374), f(481), "trim"), (f(481), f(546), "rusty"),
                          (f(546), f(638), "trim"), (f(638), f(805), "rusty"), (f(805), y1 + .28, "trim")):
            z = lambda q: ridge + .11 - (ridge - eave) * q / x
            for s in (-1, 1):
                m.quad(mat, [(0, a, z(0)), (0, b, z(0)), (s * .2, b, z(.2)), (s * .2, a, z(.2))], (0, 0, 1))
        m.box("trim", x, x + .07, yb + 1.9, yb + 4.5, 2.75, 3.6)    # white board beside the tall unit
        walk_door(m, "steel", x, 1, yb + 7.6)
    # tall unit
    long_side(m, "white", bx0, -1, y0, yb, beave)
    gable_wall(m, "white", y0, -1, bx0, bx1, beave, bridge)
    gable_wall(m, "white", yb, 1, bx0, bx1, beave, bridge)
    da, db, dh = y0 + .55, yb - .55, 4.6
    m.wall("white", (bx1, y0), (bx1, da), FOOT, beave, (1, 0))
    m.wall("white", (bx1, db), (bx1, yb), FOOT, beave, (1, 0))
    m.wall("white", (bx1, da), (bx1, db), dh, beave, (1, 0), ztop=beave * 1.4)
    ym = (da + db) / 2
    for i, (a, b) in enumerate(((da, ym + .1), (ym - .1, db))):     # two sliding leaves that overlap in the middle
        xf = bx1 - (.14 if i else .30)
        m.wall("slate", (xf, a), (xf, b), FOOT, dh, (1, 0), shift=i * 7.5, ztop=dh)
    if lod < 2:
        m.quad("shade", [(bx1, da, dh), (bx1, db, dh), (bx1 - .4, db, dh), (bx1 - .4, da, dh)], (0, 0, -1))
        for y, d in ((da, 1), (db, -1)):
            m.quad("white", [(bx1, y, FOOT), (bx1 - .4, y, FOOT), (bx1 - .4, y, dh), (bx1, y, dh)], (0, d, 0))
        m.box("steel", bx1 - .15, bx1 - .08, ym - .16, ym - .04, FOOT, dh)
        m.box("steel", bx1, bx1 + .1, da - .2, db + .2, dh - .05, dh + .12)
    k = ROOF_ROW["block"]
    gable_roof(m, 15, bx0, bx1, y0, yb, beave, bridge, lod, {"W": k, "E": k}, {"W": 0, "E": 20}, over=.3, over_n=.15)
    if lod < 2:
        xm = (bx0 + bx1) / 2
        for s in (-1, 1):
            d = (bridge - beave) * .25 / (bx1 - xm)
            m.quad("rusty", [(xm, y0 - .3, bridge + .12), (xm, yb + .15, bridge + .12), (xm + s * .25, yb + .15, bridge + .12 - d),
                             (xm + s * .25, y0 - .3, bridge + .12 - d)], (0, 0, 1))
    return m

# ================================================================ glTF
def write(no, lod, mesh):
    name = f"kcxo_hangar_{no}_LOD{lod:02d}"
    flip = -1 if no in TURNED else 1
    blob, views, acc = bytearray(), [], []

    def add(a, kind, target, ctype, **extra):
        while len(blob) % 4:
            blob.append(0)
        raw = a.tobytes()
        views.append({"buffer": 0, "byteLength": len(raw), "byteOffset": len(blob), "target": target})
        blob.extend(raw)
        acc.append({"bufferView": len(views) - 1, "componentType": ctype, "count": len(a), **extra, "type": kind})
        return len(acc) - 1

    images, materials, prims = [], [], []
    for mat, (P, N, T, I) in mesh.parts.items():
        color, metal, rough, tex = MATS[mat]
        md = {"alphaMode": "OPAQUE", "doubleSided": True, "emissiveFactor": [0, 0, 0], "extras": {}, "name": f"KCXO_TH_{mat}",
              "pbrMetallicRoughness": {"baseColorFactor": color, "metallicFactor": metal, "roughnessFactor": rough}}
        if tex:
            for kind in ("NORM", "ALBD"):
                f = f"kcxo_thangar_{tex}_{kind}.png"
                if f not in images:
                    images.append(f)
                if kind == "NORM":
                    md["normalTexture"] = {"index": images.index(f), "scale": 1}
                else:
                    md["pbrMetallicRoughness"]["baseColorTexture"] = {"index": images.index(f)}
        materials.append(md)
        # building frame -> glTF (Y up)
        conv = lambda a: np.array([(flip * q[0], q[2], -flip * q[1]) for q in a], "<f4")
        p = conv(P)
        prims.append({"attributes": {
            "COLOR_0": add(np.full((len(P), 4), 65535, "<u2"), "VEC4", 34962, 5123, normalized=True),
            "POSITION": add(p, "VEC3", 34962, 5126, max=p.max(0).tolist(), min=p.min(0).tolist()),
            "NORMAL": add(conv(N), "VEC3", 34962, 5126),
            "TEXCOORD_0": add(np.array(T, "<f4"), "VEC2", 34962, 5126)},
            "indices": add(np.array(I, "<u2"), "SCALAR", 34963, 5123), "material": len(materials) - 1})
    g = {"asset": {"extensions": {"ASOBO_normal_map_convention": {"tangent_space_convention": "DirectX"}},
                   "generator": "KCXO make_t_hangars.py", "version": "2.0"},
         "extensionsUsed": ["ASOBO_normal_map_convention", "ASOBO_unique_id"],
         "scene": 0, "scenes": [{"name": "Scene", "nodes": [0]}],
         "nodes": [{"extensions": {"ASOBO_unique_id": {"id": name}}, "mesh": 0, "name": name}],
         "materials": materials, "meshes": [{"name": name, "primitives": prims}],
         "textures": [{"sampler": 0, "source": i} for i in range(len(images))],
         "images": [{"mimeType": "image/png", "name": f, "uri": f"texture/{f}"} for f in images],
         "accessors": acc, "bufferViews": views, "samplers": [{"magFilter": 9729, "minFilter": 9987}],
         "buffers": [{"byteLength": len(blob), "uri": f"{name}.bin"}]}
    with open(f"{OUT}/{name}.bin", "wb") as f:
        f.write(blob)
    with open(f"{OUT}/{name}.gltf", "w", encoding="utf-8", newline="\n") as f:
        json.dump(g, f, indent="\t")
    print(name, sum(len(q[3]) for q in mesh.parts.values()) // 3, "triangles")

for no, build in ((13, h13), (14, h14), (15, h15)):
    for lod in range(3):
        write(no, lod, build(lod))
    with open(f"{OUT}/kcxo_hangar_{no}.xml", "w", encoding="utf-8", newline="\n") as f:
        f.write(f'<?xml version="1.0" encoding="utf-8"?>\n<ModelInfo guid="{{{GUID[no]}}}" version="1.1">\n\t<LODS>\n')
        for lod, size in enumerate(MIN_SIZE):
            f.write(f'\t\t<LOD minSize="{size}" ModelFile="kcxo_hangar_{no}_LOD{lod:02d}.gltf"/>\n')
        f.write("\t</LODS>\n</ModelInfo>\n")
