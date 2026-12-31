# Builds KCXO Hangar 6-A, 10030 Airport Rd (kcxo_hangar_6a, 3 LODs) in Blender 3.6 with the MSFS 2024 add-on:
#   blender.exe -b --python build_hangar_6a.py -- <texture folder> <output .blend>
# Local frame: origin = ground under the main roof centre, -Y = hangar doors (ramp side, faces true 127.8),
# +X = office side (north-east), +Y = road side. Metres. The scene XML heading is the bearing of -Y.
#
# Ramp side: Payam's photo. Office and road sides: Google Street View (Feb 2026). Plan: Google satellite + OSM way
# 1335780233. The south-west side is only seen at a flat angle, so its door is approximate.
import bpy, bmesh, math, os, sys
from mathutils import Vector

TEX, BLEND = sys.argv[sys.argv.index("--") + 1:][:2]
NAME = "kcxo_hangar_6a"
BEACON_ASSET = r"D:\Airports\Models\kcxo-beacon\kcxo-beacon.blend"

HX, HY = 21.15, 17.0                  # main hangar half size
EAVE, RIDGE, PARAPET = 8.25, 9.25, 0.95
BAY_X, BAY_Y = 18.35, -19.5           # lower bay with the doors, from -HX to BAY_X
BAY_EAVE, BAY_RIDGE = 7.6, 8.55
DOOR = (-17.4, 14.3, 6.6)             # x0, x1, height
PANELS = 10
WAIN = 2.44                           # grey lower wall
FOOT = -0.4                           # walls continue below ground on sloping terrain
FB = (16.4, 23.3, -23.2)              # ramp entrance block: x0, x1, front y (back = -HY)
RB = (13.55, 21.15, 19.9)             # road entrance block: x0, x1, front y (back = HY)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
HAS_MSFS = hasattr(bpy.types.Material, "msfs_material_type")

# ---------------------------------------------------------------- materials
def image(name):
    return bpy.data.images.load(os.path.join(TEX, name), check_existing=True)

def mat(name, color, rough, metal=0.0, tex=None, norm=None, mask=False, glow=None, day=0.0, scale=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    if HAS_MSFS:
        m.msfs_material_type = 'msfs_standard'
        m.msfs_base_color_factor = (*color, 1.0)
        m.msfs_roughness_factor = rough
        m.msfs_metallic_factor = metal
        if tex:
            m.msfs_base_color_texture = image(tex)
        if norm:
            m.msfs_normal_texture = image(norm)
        if mask:
            m.msfs_alpha_mode = 'MASK'
            m.msfs_alpha_cutoff = 0.5
        if glow:
            m.msfs_emissive_factor = glow
            m.msfs_emissive_scale = scale
            m.msfs_emissive_day_multiplier = day
            m.msfs_emissive_night_multiplier = 1.0
        m.update_tag()
        return m
    # plain nodes, for previews without the add-on
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if tex:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image(tex)
        x = nt.nodes.new("ShaderNodeMixRGB")
        x.blend_type, x.inputs[0].default_value, x.inputs[2].default_value = 'MULTIPLY', 1.0, (*color, 1)
        nt.links.new(t.outputs["Color"], x.inputs[1])
        nt.links.new(x.outputs[0], b.inputs["Base Color"])
        if mask:
            nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    return m

SID = dict(tex="kcxo_hangar_siding_ALBD.png", norm="kcxo_hangar_siding_NORM.png")
MAT = {
    "siding": mat("KH6_Siding", (0.72, 0.73, 0.73), 0.55, 0.1, **SID),
    "wain": mat("KH6_Wainscot", (0.36, 0.36, 0.35), 0.7, 0.05, **SID),
    "roof": mat("KH6_Roof", (0.80, 0.82, 0.84), 0.5, 0.15, **SID),
    "blue": mat("KH6_BlueCladding", (1.0, 1.0, 1.0), 0.45, 0.1,
                tex="kcxo_h6a_blue_ALBD.png", norm="kcxo_h6a_blue_NORM.png"),
    "bluetrim": mat("KH6_BlueTrim", (0.004, 0.115, 0.31), 0.45, 0.1),
    "door": mat("KH6_HangarDoor", (0.004, 0.14, 0.335), 0.45, 0.1),
    "red": mat("KH6_Canopy", (0.42, 0.075, 0.05), 0.5, 0.05),
    "white": mat("KH6_WhiteTrim", (0.78, 0.79, 0.79), 0.45, 0.05),
    "steel": mat("KH6_Galvanized", (0.36, 0.38, 0.39), 0.5, 0.2),
    "dark": mat("KH6_Dark", (0.03, 0.03, 0.032), 0.6),
    "glass": mat("KH6_Glass", (0.012, 0.016, 0.022), 0.08, glow=(0.30, 0.23, 0.13)),
    "dglass": mat("KH6_DoorGlass", (0.012, 0.018, 0.028), 0.10, glow=(0.13, 0.11, 0.08)),
    "signs": mat("KH6_Signs", (1.0, 1.0, 1.0), 0.6, tex="kcxo_h6a_signs_ALBD.png", mask=True),
    "beacon": mat("KH6_BeaconRed", (0.6, 0.0, 0.0), 0.2, glow=(1.0, 0.0, 0.0), day=1.0, scale=30.0),
}

# ---------------------------------------------------------------- mesh helpers
class MB:
    """Collects the faces of one single-material object."""
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def face(self, pts, out, uvs=None):
        pts = [Vector(p) for p in pts]
        n = Vector((0, 0, 0))
        for a, b in zip(pts, pts[1:] + pts[:1]):
            n += a.cross(b)
        if n.dot(Vector(out)) < 0:
            pts.reverse()
            n.negate()
            uvs = uvs[::-1] if uvs else None
        f = self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        for i, l in enumerate(f.loops):
            l[self.uv].uv = uvs[i] if uvs else self.auto_uv(l.vert.co, n)
        return f

    @staticmethod
    def auto_uv(p, n):
        """Sheet-metal UVs: 4 m per tile across the ribs; v stays inside one tile of the siding texture."""
        if abs(n.z) > max(abs(n.x), abs(n.y)):
            return (p.y / 4, 0.25 + abs(p.x) / 40)
        return ((p.y if abs(n.x) > abs(n.y) else p.x) / 4, 0.12 + p.z / 14)

    def box(self, x0, x1, y0, y1, z0, z1, skip=""):
        c = {"x": (x0, x1), "y": (y0, y1), "z": (z0, z1)}
        for k, (u, v) in {"x": "yz", "y": "xz", "z": "xy"}.items():
            for s, side in ((0, "-"), (1, "+")):
                if side + k in skip.split():
                    continue
                pts = []
                for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    d = {k: c[k][s], u: c[u][a], v: c[v][b]}
                    pts.append((d["x"], d["y"], d["z"]))
                self.face(pts, [(2 * s - 1) if q == k else 0 for q in "xyz"])

    def beam(self, a, b, w):
        """Square bar from a to b."""
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        u = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))).normalized() * w / 2
        v = d.cross(u).normalized() * w / 2
        q = [u + v, u - v, -u - v, -u + v]
        for i in range(4):
            o1, o2 = q[i], q[(i + 1) % 4]
            self.face([a + o1, a + o2, b + o2, b + o1], o1 + o2)
        self.face([a + o for o in q], -d)
        self.face([b + o for o in q], d)

    def done(self, name, material, lod):
        if not self.bm.faces:
            self.bm.free()
            return None
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        me.materials.append(MAT[material])
        ob = bpy.data.objects.new(name, me)
        lod[0].objects.link(ob)
        ob.parent = lod[1]
        return ob

class Blue(MB):
    """Same, with UVs for the horizontal corrugated cladding (1.08 m per tile)."""
    @staticmethod
    def auto_uv(p, n):
        return ((p.y if abs(n.x) > abs(n.y) else p.x) / 1.08, p.z / 1.08)

class Wall:
    """A vertical wall plane from a to b (plan points, outside on the right going a->b)."""
    def __init__(self, a, b):
        self.a, b = Vector((*a, 0)), Vector((*b, 0))
        self.L = (b - self.a).length
        self.d = (b - self.a).normalized()
        self.n = Vector((self.d.y, -self.d.x, 0))

    def at(self, u, z, out=0.0):
        return self.a + self.d * u + self.n * out + Vector((0, 0, z))

    def rect(self, mb, u0, u1, z0, z1, out=0.0, uvs=None):
        mb.face([self.at(u0, z0, out), self.at(u1, z0, out), self.at(u1, z1, out), self.at(u0, z1, out)],
                self.n, uvs)

    def fill(self, mb, z0, z1, holes=(), depth=0.12, u0=0.0, u1=None):
        """Wall band z0..z1 with rectangular holes (u0, u1, z0, z1) that must not overlap along u."""
        x, end, up = u0, self.L if u1 is None else u1, Vector((0, 0, 1))
        for h0, h1, w0, w1 in sorted(holes):
            if h0 > x:
                self.rect(mb, x, h0, z0, z1)
            if w0 > z0:
                self.rect(mb, h0, h1, z0, w0)
            if w1 < z1:
                self.rect(mb, h0, h1, w1, z1)
            for p, q, out in (((h0, w0), (h0, w1), self.d), ((h1, w0), (h1, w1), -self.d),
                              ((h0, w0), (h1, w0), up), ((h0, w1), (h1, w1), -up)):
                mb.face([self.at(*p), self.at(*q), self.at(*q, -depth), self.at(*p, -depth)], out)
            x = h1
        if x < end:
            self.rect(mb, x, end, z0, z1)

    def glaze(self, glass, frame, u0, u1, z0, z1, mull=(), rails=(), out=-0.12, fw=0.06):
        self.rect(glass, u0, u1, z0, z1, out)
        if frame is None:
            return
        h = fw / 2
        for u in (u0 + h, *mull, u1 - h):
            frame.beam(self.at(u, z0, out), self.at(u, z1, out), fw)
        for z in (z0 + h, *rails, z1 - h):
            frame.beam(self.at(u0, z, out), self.at(u1, z, out), fw * 0.9)    # thinner, so crossing faces never coincide

def spread(a, b, n):
    """n - 1 evenly spaced values strictly between a and b."""
    return [a + (b - a) * i / n for i in range(1, n)]

FRONT = Wall((-HX, BAY_Y), (BAY_X, BAY_Y))         # u = x + HX
EAST = Wall((HX, -HY), (HX, HY))                   # u = y + HY
ROAD = Wall((HX, HY), (-HX, HY))                   # u = HX - x
WEST = Wall((-HX, HY), (-HX, BAY_Y))

# ---------------------------------------------------------------- main hangar and door bay
E_UP = [(y + HY, y + HY + 1.45, 4.65, 5.95) for y in (-16.0, -12.8, -9.4, -6.1, 7.0, 10.9, 14.0)]
E_LOW = [(y + HY, y + HY + w, 0.75, 2.0) for y, w in
         ((-14.6, 1.3), (-9.9, 1.3), (-7.1, 1.3), (-1.8, 0.8), (-0.5, 0.8), (4.0, 1.4), (11.0, 1.3), (14.0, 1.4))]
E_DOOR = (5.2 + HY, 6.3 + HY, 3.65, 6.35)
R_LOW = [(HX - x1, HX - x0, 1.05, 1.55) for x0, x1 in ((6.5, 8.8), (3.4, 5.7), (-7.4, -5.2), (-10.3, -8.1))]
R_ROLL = (HX - 1.3, HX + 2.8, 0.0, 4.15)
VENTS = (8.0, 4.2, -5.9, -11.4)

def gable(mb, y, out, x0, x1, eave, ridge):
    mb.face([(x0, y, eave), (x1, y, eave), (0, y, ridge)], (0, out, 0))

def roof_z(x, eave=EAVE, ridge=RIDGE):
    return ridge - (ridge - eave) * abs(x) / HX

def hangar(lod, li):
    s, w, g, dg, wt, st, dk = (MB() for _ in range(7))
    fine = li == 0
    fr = wt if fine else None
    # office side
    EAST.fill(w, FOOT, WAIN, E_LOW if li < 2 else ())
    EAST.fill(s, WAIN, EAVE, [*E_UP, E_DOOR] if li < 2 else ())
    # road side
    if li < 2:
        roll_low, roll_up = (*R_ROLL[:3], WAIN), (*R_ROLL[:2], WAIN, R_ROLL[3])
        ROAD.fill(w, FOOT, WAIN, [*R_LOW, roll_low])
        ROAD.fill(s, WAIN, EAVE, [roll_up])
        for h in [*E_UP, *E_LOW]:
            EAST.glaze(g, dk if fine else None, *h, fw=0.05)
        EAST.glaze(g, fr, *E_DOOR, rails=(5.8,), fw=0.09)
        for h in R_LOW:
            ROAD.glaze(g, dk if fine else None, *h, fw=0.05)
        ROAD.rect(wt, *R_ROLL, out=-0.12)
        if fine:
            for z in spread(0, R_ROLL[3], 9):
                st.beam(ROAD.at(R_ROLL[0], z, -0.115), ROAD.at(R_ROLL[1], z, -0.115), 0.025)
    else:
        ROAD.fill(w, FOOT, WAIN)
        ROAD.fill(s, WAIN, EAVE)
        ROAD.rect(wt, *R_ROLL, out=0.03)
    gable(s, HY, 1, -HX, HX, EAVE, RIDGE)
    # south-west side, one plane for hangar and bay
    WEST.fill(s, FOOT, BAY_EAVE)
    WEST.fill(s, BAY_EAVE, EAVE, u1=2 * HY)
    # front gable wall of the hangar, standing above both roofs as a parapet
    t = 0.35
    for y, out in ((-HY, -1), (-HY + t, 1)):
        low = FOOT if out < 0 else EAVE - 0.05
        for a, b in ((-HX, 0), (0, HX)):
            s.face([(a, y, low), (b, y, low), (b, y, roof_z(b) + PARAPET), (a, y, roof_z(a) + PARAPET)], (0, out, 0))
    for sx in (-1, 1):
        s.face([(sx * HX, -HY, EAVE), (sx * HX, -HY + t, EAVE), (sx * HX, -HY + t, EAVE + PARAPET),
                (sx * HX, -HY, EAVE + PARAPET)], (sx, 0, 0))
        wt.face([(0, -HY - 0.08, RIDGE + PARAPET + 0.02), (0, -HY + t + 0.08, RIDGE + PARAPET + 0.02),
                 (sx * HX, -HY + t + 0.08, EAVE + PARAPET + 0.02), (sx * HX, -HY - 0.08, EAVE + PARAPET + 0.02)],
                (0, 0, 1))
    # roofs
    r = MB()
    o = 0.2
    for sx in (-1, 1):
        x = sx * (HX + o)
        r.face([(0, -HY + t, RIDGE), (0, HY + o, RIDGE), (x, HY + o, roof_z(x)), (x, -HY + t, roof_z(x))], (0, 0, 1))
    zb = lambda x: roof_z(x, BAY_EAVE, BAY_RIDGE)
    e = 0.06
    for x in (-HX - e, BAY_X + e):
        r.face([(0, BAY_Y - e, BAY_RIDGE), (0, -HY, BAY_RIDGE), (x, -HY, zb(x)), (x, BAY_Y - e, zb(x))], (0, 0, 1))
    r.done(f"h6a_L{li}_roof", "roof", lod)
    # door bay: front wall with the opening, end walls, wall above the eave
    op = (DOOR[0] + HX, DOOR[1] + HX, FOOT, DOOR[2])
    FRONT.fill(s, FOOT, BAY_EAVE, [op], depth=0.55)
    s.face([(-HX, BAY_Y, BAY_EAVE), (BAY_X, BAY_Y, BAY_EAVE), (BAY_X, BAY_Y, zb(BAY_X)), (0, BAY_Y, BAY_RIDGE)],
           (0, -1, 0))
    s.face([(BAY_X, BAY_Y, FOOT), (BAY_X, -HY, FOOT), (BAY_X, -HY, zb(BAY_X)), (BAY_X, BAY_Y, zb(BAY_X))], (1, 0, 0))
    doors(lod, li, dg, fr)
    # trim
    if li < 2:
        for sx in (-1, 1):                                              # eave gutters
            wt.box(*sorted((sx * HX, sx * (HX + o))), -HY + t, HY + o, EAVE - 0.22, EAVE + 0.02)
            a, b = (sx * (HX + o), HY + o, roof_z(HX + o) - 0.1), (0, HY + o, RIDGE - 0.1)
            wt.beam(a, b, 0.2)
        for x in (-HX - e, BAY_X + e):
            wt.beam((x, BAY_Y - e, zb(x) - 0.05), (0, BAY_Y - e, BAY_RIDGE - 0.05), 0.12)
            wt.beam((x, BAY_Y - e, zb(x) - 0.05), (x, -HY, zb(x) - 0.05), 0.12)
        wt.beam((0, -HY + t, RIDGE + 0.03), (0, HY + o, RIDGE + 0.03), 0.3)    # ridge cap
        for y in (-16.8, -10.5, -3.4, 3.5, 10.4, 16.8):                 # downspouts
            wt.box(HX, HX + 0.12, y - 0.07, y + 0.07, 0.0, EAVE - 0.2, "-x -z")
        for y in (-15.0, -8.5, -2.0, 4.5, 11.0, 16.8):
            wt.box(-HX - 0.12, -HX, y - 0.07, y + 0.07, 0.0, EAVE - 0.2, "+x -z")
        # hooded wall fans on the road side
        for x in VENTS:
            x0, x1, y1 = x - 0.62, x + 0.62, HY + 0.75
            for sx, xx in ((-1, x0), (1, x1)):
                st.face([(xx, HY, 4.55), (xx, HY, 5.65), (xx, y1, 5.05), (xx, y1, 4.55)], (sx, 0, 0))
            st.face([(x0, HY, 5.65), (x1, HY, 5.65), (x1, y1, 5.05), (x0, y1, 5.05)], (0, 0.5, 1))
            st.face([(x0, y1, 4.8), (x1, y1, 4.8), (x1, y1, 5.05), (x0, y1, 5.05)], (0, 1, 0))
            dk.face([(x0, HY + 0.3, 4.55), (x1, HY + 0.3, 4.55), (x1, y1, 4.8), (x0, y1, 4.8)], (0, 0.5, -1))
        # south-west side: walk door with a small awning near the road end (approximate)
        wt.box(-HX - 0.05, -HX, 13.4, 14.4, 0.0, 2.15, "+x -z")
        st.face([(-HX, 13.0, 2.7), (-HX, 14.8, 2.7), (-HX - 1.2, 14.8, 2.4), (-HX - 1.2, 13.0, 2.4)], (0, 0, 1))
        st.face([(-HX, 13.0, 2.65), (-HX, 14.8, 2.65), (-HX - 1.2, 14.8, 2.35), (-HX - 1.2, 13.0, 2.35)], (0, 0, -1))
    s.done(f"h6a_L{li}_siding", "siding", lod)
    w.done(f"h6a_L{li}_wainscot", "wain", lod)
    g.done(f"h6a_L{li}_glass", "glass", lod)
    dg.done(f"h6a_L{li}_doorglass", "dglass", lod)
    wt.done(f"h6a_L{li}_trim", "white", lod)
    st.done(f"h6a_L{li}_steel", "steel", lod)
    dk.done(f"h6a_L{li}_dark", "dark", lod)

def doors(lod, li, glass, frame):
    """Ten sliding panels on two tracks, each with a 4 x 3 window above and a 4 x 1 window below."""
    p, tr = MB(), MB()
    pw = (DOOR[1] - DOOR[0]) / PANELS
    for i in range(PANELS):
        x0, x1 = DOOR[0] + i * pw, DOOR[0] + (i + 1) * pw
        back = 0.24 if i % 2 else 0.42
        y = BAY_Y + back
        if li == 2:
            p.face([(x0, y, FOOT), (x1, y, FOOT), (x1, y, DOOR[2]), (x0, y, DOOR[2])], (0, -1, 0))
        else:
            p.box(x0, x1, y, y + 0.12, FOOT, DOOR[2], "+y -z +z")
        a, b = x0 + 0.27 + HX, x1 - 0.27 + HX
        for z0, z1, rows in ((4.05, 5.75, 3), (1.3, 1.8, 1)):
            FRONT.glaze(glass, frame, a, b, z0, z1, spread(a, b, 4), spread(z0, z1, rows), out=-back + 0.015, fw=0.05)
        if li == 0:                                                     # panel edge stiles
            for x in (x0 + 0.06, x1 - 0.06):
                tr.box(x - 0.05, x + 0.05, y - 0.05, y, 0.0, DOOR[2], "+y -z +z")
    p.done(f"h6a_L{li}_doors", "door", lod)
    tr.done(f"h6a_L{li}_doorstiles", "bluetrim", lod)

# ---------------------------------------------------------------- blue entrance blocks
def canopy(mb, wall, u0, u1, z, reach, lift):
    """Red flat canopy on a wall, hung from two raking rods."""
    c = [wall.at(u, z0, o) for z0 in (z, z + 0.32) for u, o in ((u0, 0), (u1, 0), (u1, reach), (u0, reach))]
    n, d, up = wall.n, wall.d, Vector((0, 0, 1))
    for idx, out in (((0, 1, 2, 3), -up), ((4, 5, 6, 7), up), ((2, 3, 7, 6), n), ((1, 2, 6, 5), d), ((0, 3, 7, 4), -d)):
        mb.face([c[i] for i in idx], out)
    if lift:
        for u in (u0 + 0.35, u1 - 0.35):
            mb.beam(wall.at(u, z + lift, 0.02), wall.at(u, z + 0.3, reach - 0.2), 0.09)

def storefront(wall, glass, frame, u0, d0, d1, u1, top, transom):
    """Glazing with a double door between d0 and d1, plus a transom strip above the canopy."""
    mid = (d0 + d1) / 2
    wall.glaze(glass, frame, u0, d0, 0.0, top, rails=(0.75,), fw=0.08)
    wall.glaze(glass, frame, d0, d1, 0.0, top, mull=(mid,), rails=(0.12,), fw=0.13)
    wall.glaze(glass, frame, d1, u1, 0.0, top, rails=(0.75,), fw=0.08)
    if transom:
        wall.glaze(glass, frame, u0, u1, *transom, mull=(d0, d1), fw=0.08)

def ramp_block(lod, li):
    x0, x1, yf = FB
    zl, zr = 5.8, 6.15                                 # front screen wall, slightly higher at the outer end
    b, t, g, f, r, w = Blue(), MB(), MB(), MB(), MB(), MB()
    fr = f if li == 0 else None
    front = Wall((x0, yf), (x1, yf))
    split, W = 2.45, x1 - x0
    low, trans = (0.9, 5.8, FOOT, 2.3), (0.9, 5.8, 2.68, 3.62)
    side = Wall((x1, yf), (x1, -HY))
    slow, strans = (1.3, 3.1, FOOT, 2.3), (1.3, 3.1, 2.68, 3.62)
    if li < 2:
        front.fill(b, FOOT, split, [low])
        front.fill(b, split, zl, [trans])
        side.fill(b, FOOT, split, [slow])
        side.fill(b, split, 4.3, [strans])
        storefront(front, g, fr, 0.9, 2.4, 4.25, 5.8, 2.3, (2.68, 3.62))
        for z0, z1 in ((0.0, 2.3), (2.68, 3.62)):
            side.glaze(g, fr, 1.3, 3.1, z0, z1, mull=(1.9, 2.5), rails=(0.75,) if z0 == 0 else (), fw=0.08)
    else:
        front.fill(b, FOOT, zl)
        side.fill(b, FOOT, 4.3)
        front.rect(g, 0.9, 5.8, 0.0, 3.62, out=0.03)
        side.rect(g, 1.3, 3.1, 0.0, 3.62, out=0.03)
    th = 0.3
    b.face([(x0, yf, zl), (x1, yf, zl), (x1, yf, zr)], (0, -1, 0))
    b.face([(x0, yf + th, FOOT), (x1, yf + th, FOOT), (x1, yf + th, zr), (x0, yf + th, zl)], (0, 1, 0))
    b.face([(x1, yf, 4.3), (x1, yf + th, 4.3), (x1, yf + th, zr), (x1, yf, zr)], (1, 0, 0))
    rise = lambda x: 5.0 - 0.7 * (x - x0) / W          # roof falls towards the office side
    b.face([(x0, yf, FOOT), (x0, -HY, FOOT), (x0, -HY, 5.0), (x0, yf + th, 5.0), (x0, yf + th, zl), (x0, yf, zl)],
           (-1, 0, 0))
    b.face([(x1, -HY, FOOT), (HX, -HY, FOOT), (HX, -HY, rise(HX)), (x1, -HY, 4.3)], (0, 1, 0))
    t.face([(x0 - 0.04, yf - 0.05, zl + 0.03), (x1 + 0.04, yf - 0.05, zr + 0.03),
            (x1 + 0.04, yf + th + 0.05, zr + 0.03), (x0 - 0.04, yf + th + 0.05, zl + 0.03)], (0, 0, 1))
    r.face([(x0, yf + th, 5.0), (x1 + 0.15, yf + th, 4.29), (x1 + 0.15, -HY + 0.1, 4.29), (x0, -HY + 0.1, 5.0)], (0, 0, 1))
    if li < 2:
        t.box(x1, x1 + 0.17, yf + th, -HY + 0.1, 4.1, 4.3)
        for x, z in ((x0, zl), (x1, zr)):
            t.box(x - 0.09, x + 0.09, yf - 0.03, yf + 0.12, 0.0, z)
        t.box(x1 - 0.12, x1 + 0.03, -HY - 0.12, -HY + 0.03, 0.0, 4.2)
        canopy(w, front, -0.35, 6.35, 2.36, 1.25, 1.35 if li == 0 else 0)
        canopy(w, side, 0.35, 4.1, 2.36, 1.7, 1.35 if li == 0 else 0)
    for mb, part, m in ((b, "cladding", "blue"), (t, "trim", "bluetrim"), (g, "glass", "glass"),
                        (f, "frames", "white"), (r, "roof", "roof"), (w, "canopies", "red")):
        mb.done(f"h6a_L{li}_ramp_{part}", m, lod)

def road_block(lod, li):
    x0, x1, yf = RB
    eave, ridge, xm = 4.1, 5.4, (x0 + x1) / 2
    b, t, g, f, r, w = Blue(), MB(), MB(), MB(), MB(), MB()
    fr = f if li == 0 else None
    front = Wall((x1, yf), (x0, yf))                   # u = x1 - x
    if li < 2:
        front.fill(b, FOOT, eave, [(1.5, 6.4, FOOT, 2.3)])
        storefront(front, g, fr, 1.5, 3.0, 4.85, 6.4, 2.3, None)
        canopy(w, front, 0.8, 7.0, 2.36, 1.25, 1.3 if li == 0 else 0)
    else:
        front.fill(b, FOOT, eave)
        front.rect(g, 1.5, 6.4, 0.0, 2.3, out=0.03)
    b.face([(x0, yf, eave), (x1, yf, eave), (xm, yf, ridge)], (0, 1, 0))
    Wall((x1, HY), (x1, yf)).fill(b, FOOT, eave)
    Wall((x0, yf), (x0, HY)).fill(b, FOOT, eave)
    o = 0.2
    drop = (ridge - eave) * o / (x1 - xm)
    for x in (x0 - o, x1 + o):
        r.face([(xm, HY, ridge + 0.03), (xm, yf + o, ridge + 0.03), (x, yf + o, eave - drop + 0.03),
                (x, HY, eave - drop + 0.03)], (0, 0, 1))
        if li < 2:
            t.beam((x, yf + o, eave - drop - 0.06), (xm, yf + o, ridge - 0.06), 0.18)
            t.beam((x, yf + o, eave - drop - 0.06), (x, HY, eave - drop - 0.06), 0.18)
    if li < 2:
        for x in (x0, x1):
            t.box(x - 0.09, x + 0.09, yf - 0.1, yf + 0.03, 0.0, eave)
    for mb, part, m in ((b, "cladding", "blue"), (t, "trim", "bluetrim"), (g, "glass", "glass"),
                        (f, "frames", "white"), (r, "roof", "roof"), (w, "canopy", "red")):
        mb.done(f"h6a_L{li}_road_{part}", m, lod)

# ---------------------------------------------------------------- outside stair, signs, lights
def stair(lod, li):
    """Galvanized stair on the office side: landing at the upstairs door, one flight down towards the road."""
    m = MB()
    x0, x1 = HX + 0.12, HX + 1.35
    y0, y1, y2, top = 4.3, 7.3, 12.4, 3.62
    m.box(x0, x1, y0, y1, top - 0.12, top)
    if li == 0:
        n = 19
        for i in range(1, n):
            y, z = y1 + (y2 - y1) * i / n, top - top * i / n
            m.box(x0 + 0.05, x1 - 0.05, y - 0.15, y + 0.13, z - 0.04, z)
    for x in (x0 + 0.03, x1 - 0.03):
        a, b = Vector((x, y1, top - 0.1)), Vector((x, y2, 0.0))
        side = Vector((0.03, 0, 0))
        dz = Vector((0, 0, 0.15))
        for sx in (-1, 1):
            m.face([a + side * sx - dz, a + side * sx + dz, b + side * sx + dz, b + side * sx - dz], (sx, 0, 0))
        for h in (0.55, 1.05) if li == 0 else (1.05,):                  # hand rails
            up = Vector((0, 0, h + 0.1))
            m.beam(a + up, b + up, 0.05)
            if x > HX + 1:
                m.beam((x, y0, top + h), (x, y1, top + h), 0.05)
        if li == 0:
            for k in range(6):
                q = a.lerp(b, k / 5)
                m.beam(q, q + Vector((0, 0, 1.15)), 0.05)
            m.beam((x, y0, 0), (x, y0, top + 1.05), 0.09)
            m.beam((x, y1, 0), (x, y1, top), 0.09)
    for h in (0.55, 1.05):
        m.beam((x0, y0, top + h), (x1, y0, top + h), 0.05)
    m.done(f"h6a_L{li}_stair", "steel", lod)

def signs(lod, li):
    m = MB()
    atp = [(0.0, 0.5), (1.0, 0.5), (1.0, 1.0), (0.0, 1.0)]
    ROAD.rect(m, HX - 0.1, HX + 2.7, 6.75, 7.45, 0.05, atp)
    EAST.rect(m, -1.3 + HY, 1.0 + HY, 6.35, 6.93, 0.05, atp)
    ROAD.rect(m, HX + 18.0, HX + 19.6, 6.4, 7.15, 0.03, [(0, 0), (0.5, 0), (0.5, 0.5), (0, 0.5)])
    ROAD.rect(m, HX + 0.35, HX + 1.15, 4.25, 4.6, 0.03, [(0.5, 0), (1, 0), (1, 0.5), (0.5, 0.5)])
    m.done(f"h6a_L{li}_signs", "signs", lod)

def light(name, kind, loc, col, intensity, cone, always, lod):
    ld = bpy.data.lights.new(name, kind)
    ld.color, ld.energy = col, min(intensity / 10.0, 500)
    if kind == 'SPOT':
        ld.spot_size, ld.spot_blend = math.radians(cone), 1.0
    if HAS_MSFS:
        ld.msfs_light_type = 'streetLight'
        lp = ld.msfs_light_properties
        lp.msfs_light_use_temperature = False
        lp.msfs_light_color = col
        lp.msfs_light_intensity = intensity
        lp.msfs_light_cone_angle = cone
        lp.msfs_light_day_night_cycle = not always
        lp.msfs_light_daytime_intensity = intensity if always else 0.0
        lp.msfs_light_flare_only = False
        lp.msfs_light_lens_flare = always
    ob = bpy.data.objects.new(name, ld)
    lod[0].objects.link(ob)
    ob.parent = lod[1]
    ob.location = loc

# wall packs seen in the photo and on Street View: wall, distance along it, height
PACKS = [(EAST, HY - 14.2, 7.3), (EAST, HY + 0.2, 7.3), (EAST, HY + 12.6, 7.3), (ROAD, HX - 17.3, 7.4),
         (ROAD, HX + 16.9, 7.4), (FRONT, HX - 17.0, 6.95), (FRONT, HX + 12.6, 7.15)]

def fixtures(lod, li):
    m = MB()
    for wall, u, z in PACKS:
        a, b = wall.at(u - 0.18, z, 0.0), wall.at(u + 0.18, z + 0.22, 0.32)
        m.box(*sorted((a.x, b.x)), *sorted((a.y, b.y)), a.z, b.z)
    # gooseneck barn light above the doors
    g = [(-3.8, BAY_Y, 7.45), (-3.8, BAY_Y - 0.55, 7.75), (-3.8, BAY_Y - 0.9, 7.45)]
    for a, b in zip(g, g[1:]):
        m.beam(a, b, 0.07)
    m.box(-4.08, -3.52, BAY_Y - 1.18, BAY_Y - 0.62, 7.2, 7.45)
    m.done(f"h6a_L{li}_fixtures", "dark", lod)
    if li:
        return
    warm = (1.0, 0.9, 0.75)
    for i, (wall, u, z) in enumerate(PACKS):
        light(f"h6a_lt_pack{i}", 'SPOT', wall.at(u, z - 0.05, 0.4), warm, 6000, 130, False, lod)
    light("h6a_lt_barn", 'SPOT', (-3.8, BAY_Y - 0.9, 7.15), warm, 9000, 130, False, lod)
    light("h6a_lt_ramp_entry", 'SPOT', (19.7, FB[2] - 0.6, 2.3), warm, 2500, 130, False, lod)
    light("h6a_lt_road_entry", 'SPOT', (17.3, RB[2] + 0.6, 2.3), warm, 2500, 130, False, lod)

def beacons(lod, li):
    """Red obstruction beacons on both ends of the ridge, on day and night like the other KCXO buildings."""
    me = None
    if HAS_MSFS and os.path.exists(BEACON_ASSET):
        key = "kcxo_beacon_lamp" if li == 0 else "kcxo_beacon_lamp_lo"
        with bpy.data.libraries.load(BEACON_ASSET, link=False) as (_, dst):
            dst.meshes = [key]
        me = dst.meshes[0]
        for ca in me.color_attributes:                  # vertex colours tint the material in MSFS: force white
            for d in ca.data:
                d.color = (1.0, 1.0, 1.0, 1.0)
        me.materials[0], me.materials[1] = MAT["dark"], MAT["beacon"]
    for i, (y, z) in enumerate(((-HY + 0.17, RIDGE + PARAPET + 0.02), (HY - 0.2, RIDGE + 0.15))):
        if me:
            ob = bpy.data.objects.new(f"h6a_L{li}_beacon{i}", me)
            lod[0].objects.link(ob)
            ob.parent = lod[1]
            ob.location = (0, y, z)
        else:
            m = MB()
            m.box(-0.13, 0.13, y - 0.13, y + 0.13, z, z + 0.42, "-z")
            m.done(f"h6a_L{li}_beacon{i}", "beacon", lod)
        if li == 0:
            light(f"h6a_bcn{i}", 'POINT', (0, y, z + 0.288), (1.0, 0.0, 0.0), 25000.0, 360.0, True, lod)

# ---------------------------------------------------------------- build
top = bpy.data.collections.new(NAME)
scene.collection.children.link(top)
root = bpy.data.objects.new(NAME, None)
top.objects.link(root)
for li in range(3):
    coll = bpy.data.collections.new(f"{NAME}_LOD{li:02d}")
    top.children.link(coll)
    e = bpy.data.objects.new(f"{NAME}_LOD{li:02d}", None)
    coll.objects.link(e)
    e.parent = root
    lod = (coll, e)
    hangar(lod, li)
    ramp_block(lod, li)
    road_block(lod, li)
    beacons(lod, li)
    if li < 2:
        stair(lod, li)
        signs(lod, li)
        fixtures(lod, li)
    tris = sum(len(p.vertices) - 2 for o in coll.objects if o.type == 'MESH' for p in o.data.polygons)
    print(f"LOD{li:02d}: {tris} triangles")
    if li:
        coll.hide_viewport = coll.hide_render = True

bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(BLEND))
print("SAVED", BLEND)
