# Builds the KCXO runway 14 glide slope station (kcxo_glideslope_14, 3 LODs) in Blender 3.6 with the MSFS 2024 add-on:
#   blender.exe -b --python build_glideslope.py -- <output .blend>
# Local frame: origin = ground under the centre of the checkered shelter, +Y = towards the runway 14 approach
# (true 325.6), +X = away from the runway (true 55.6). Metres. The scene XML heading is the bearing of -Y (145.6).
#
# Sources: Google Maps satellite and 3D view. Shelter size, colours, mast position and pads are measured there, the
# mast height comes from its shadow. The 3D view is too coarse for the antenna panels and the small equipment, so
# those are simplified. No textures: every material is a plain colour.
import bpy, bmesh, math, os, sys
from mathutils import Vector

BLEND = sys.argv[sys.argv.index("--") + 1]
NAME = "kcxo_glideslope_14"
BEACON_ASSET = r"D:\Airports\Models\kcxo-beacon\kcxo-beacon.blend"

SX, SY, SH = 1.525, 2.44, 3.0         # shelter half width, half length (10 x 16 ft) and height
MAST = Vector((0.0, 4.5, 0.0))        # mast centre, on the shelter's long axis
MAST_H, MAST_W = 13.9, 0.6            # height, side of the square lattice
BANDS = ((0.0, 2.4, "white"), (2.4, 4.7, "red"), (4.7, 7.0, "white"), (7.0, 9.3, "red"), (9.3, 11.7, "white"),
         (11.7, MAST_H, "red"))
ANTENNAS = (4.3, 8.6, 12.9)           # evenly spaced panels
FOOT = -0.4                           # foundations continue below ground on sloping terrain

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
HAS_MSFS = hasattr(bpy.types.Material, "msfs_material_type")

# ---------------------------------------------------------------- materials
def mat(name, color, rough, metal=0.0, glow=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    if HAS_MSFS:
        m.msfs_material_type = 'msfs_standard'
        m.msfs_base_color_factor = (*color, 1.0)
        m.msfs_roughness_factor = rough
        m.msfs_metallic_factor = metal
        if glow:
            m.msfs_emissive_factor = glow
            m.msfs_emissive_scale = 30.0
            m.msfs_emissive_day_multiplier = 1.0
            m.msfs_emissive_night_multiplier = 1.0
        m.update_tag()
        return m
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')    # previews without the add-on
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m

MAT = {
    "red": mat("KGS_Red", (0.52, 0.055, 0.03), 0.5),
    "white": mat("KGS_White", (0.78, 0.78, 0.76), 0.5),
    "steel": mat("KGS_Galvanized", (0.36, 0.38, 0.39), 0.5, 0.2),
    "grey": mat("KGS_Cabinet", (0.50, 0.52, 0.52), 0.55, 0.05),
    "dark": mat("KGS_Dark", (0.03, 0.03, 0.032), 0.6),
    "concrete": mat("KGS_Concrete", (0.42, 0.39, 0.34), 0.9),
    "gravel": mat("KGS_Gravel", (0.27, 0.25, 0.21), 0.95),
    "beacon": mat("KGS_BeaconRed", (0.6, 0.0, 0.0), 0.2, glow=(1.0, 0.0, 0.0)),
}

# ---------------------------------------------------------------- mesh helpers
class Part:
    """Collects faces per material and turns them into one object each."""
    def __init__(self, name, lod):
        self.name, self.lod, self.bms = name, lod, {}

    def face(self, m, pts, out):
        pts = [Vector(p) for p in pts]
        n = Vector((0, 0, 0))
        for a, b in zip(pts, pts[1:] + pts[:1]):
            n += a.cross(b)
        if n.dot(Vector(out)) < 0:
            pts.reverse()
        if m not in self.bms:
            self.bms[m] = bmesh.new()
        bm = self.bms[m]
        uv = bm.loops.layers.uv.verify()
        f = bm.faces.new([bm.verts.new(p) for p in pts])
        for l in f.loops:
            l[uv].uv = (l.vert.co.x + l.vert.co.y, l.vert.co.z + l.vert.co.y)

    def box(self, m, x0, x1, y0, y1, z0, z1, at=(0, 0, 0), rot=0.0, skip=""):
        """Box in a frame turned by rot degrees (counter-clockwise seen from above) and moved to at."""
        c, s, at = math.cos(math.radians(rot)), math.sin(math.radians(rot)), Vector(at)
        turn = lambda v: Vector((c * v[0] - s * v[1], s * v[0] + c * v[1], v[2]))
        e = ((x0, x1), (y0, y1), (z0, z1))
        for k in range(3):
            u, v = [i for i in range(3) if i != k]
            for side in (0, 1):
                if "-+"[side] + "xyz"[k] in skip.split():
                    continue
                pts = []
                for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    p = [0, 0, 0]
                    p[k], p[u], p[v] = e[k][side], e[u][a], e[v][b]
                    pts.append(turn(p) + at)
                out = [0, 0, 0]
                out[k] = 2 * side - 1
                self.face(m, pts, turn(out))

    def beam(self, m, a, b, w, caps=True):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        u = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))).normalized() * w / 2
        v = d.cross(u).normalized() * w / 2
        q = [u + v, u - v, -u - v, -u + v]
        for i in range(4):
            o1, o2 = q[i], q[(i + 1) % 4]
            self.face(m, [a + o1, a + o2, b + o2, b + o1], o1 + o2)
        if caps:
            self.face(m, [a + o for o in q], -d)
            self.face(m, [b + o for o in q], d)

    def tube(self, m, a, b, r, n):
        """Capped cylinder from a to b."""
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        u = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))).normalized()
        v = d.cross(u)
        ring = [(u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r for i in range(n)]
        for o1, o2 in zip(ring, ring[1:] + ring[:1]):
            self.face(m, [a + o1, a + o2, b + o2, b + o1], o1 + o2)
        self.face(m, [a + o for o in ring], -d)
        self.face(m, [b + o for o in ring], d)

    def done(self):
        for m, bm in self.bms.items():
            me = bpy.data.meshes.new(f"{self.name}_{m}")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(MAT[m])
            ob = bpy.data.objects.new(me.name, me)
            self.lod[0].objects.link(ob)
            ob.parent = self.lod[1]

# ---------------------------------------------------------------- shelter
def shelter(lod, li):
    """Checkered in 4 x 2 squares on the long sides and the roof, 2 x 2 on the ends."""
    p = Part(f"gs_L{li}_shelter", lod)
    ys = [-SY + SY * i / 2 for i in range(5)]
    zs, xs = (0.12, SH / 2, SH), (-SX, 0.0, SX)
    red = lambda k: "red" if k % 2 else "white"
    for j in range(4):
        for k in range(2):
            y0, y1, z0, z1 = ys[j], ys[j + 1], zs[k], zs[k + 1]
            for sx in (-1, 1):                          # the two long sides are mirrored
                x = sx * SX
                p.face(red(j + k + (sx < 0)), [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)], (sx, 0, 0))
            x0, x1 = xs[k], xs[k + 1]
            p.face(red(j + k + 1), [(x0, y0, SH), (x1, y0, SH), (x1, y1, SH), (x0, y1, SH)], (0, 0, 1))
    for i in range(2):
        for k in range(2):
            for sy in (-1, 1):
                p.face(red(i + k + (sy > 0)), [(xs[i], sy * SY, zs[k]), (xs[i + 1], sy * SY, zs[k]),
                       (xs[i + 1], sy * SY, zs[k + 1]), (xs[i], sy * SY, zs[k + 1])], (0, sy, 0))
    p.box("concrete", -SX - 0.1, SX + 0.1, -SY - 0.1, SY + 0.1, FOOT, 0.12, skip="-z")
    if li < 2:
        # white door on the runway side with its landing, two air conditioners on the south end
        d0, d1 = 0.12, 1.12
        p.box("white", -SX - 0.05, -SX, d0, d1, 0.14, 2.3, skip="+x")
        p.box("concrete", -SX - 1.6, -SX - 0.1, d0 - 0.15, d1 + 0.15, FOOT, 0.1, skip="-z")
        for x in (-0.76, 0.76):
            p.box("grey", x - 0.36, x + 0.36, -SY - 0.38, -SY, 1.35, 2.4, skip="+y")
            p.box("dark", x - 0.29, x + 0.29, -SY - 0.40, -SY - 0.38, 1.45, 1.95, skip="+y")
    if li == 0:
        p.box("steel", -SX - 0.11, -SX - 0.05, d0 + 0.08, d0 + 0.14, 1.1, 1.22, skip="+x")      # handle
        p.box("dark", -SX - 0.18, -SX, d1 + 0.12, d1 + 0.34, 2.35, 2.55, skip="+x")             # door light
        for x in (-SX, SX):                                                                       # roof edge
            p.box("white", x - 0.035, x + 0.035, -SY - 0.035, SY + 0.035, SH - 0.06, SH + 0.03)
        for y in (-SY, SY):
            p.box("white", -SX + 0.035, SX - 0.035, y - 0.035, y + 0.035, SH - 0.06, SH + 0.025, skip="-x +x")
        p.beam("steel", (0.3, SY + 0.05, 2.3), (0.3, MAST.y - MAST_W / 2, 2.3), 0.12)             # cable bridge
        p.beam("steel", (0.0, SY + 0.05, 2.3), (0.0, MAST.y - MAST_W / 2, 2.3), 0.12)
    p.done()

# ---------------------------------------------------------------- antenna mast
def mast(lod, li):
    p = Part(f"gs_L{li}_mast", lod)
    h = MAST_W / 2
    corner = [MAST + Vector(c) for c in ((-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0))]
    p.box("concrete", -1.15, 1.15, -1.15, 1.15, FOOT, 0.08, at=MAST, skip="-z")
    chord, lace, bays = ((0.07, 0.035, 4), (0.09, 0.06, 2), (0.14, 0.1, 1))[li]
    for z0, z1, m in BANDS:
        for c in corner:
            p.beam(m, c + Vector((0, 0, z0)), c + Vector((0, 0, z1)), chord, caps=z1 == MAST_H)
        for b in range(bays):
            a0, a1 = z0 + (z1 - z0) * b / bays, z0 + (z1 - z0) * (b + 1) / bays
            for i in range(4):
                c0, c1 = corner[i], corner[(i + 1) % 4]
                if (b + i) % 2:
                    c0, c1 = c1, c0
                p.beam(m, c0 + Vector((0, 0, a0)), c1 + Vector((0, 0, a1)), lace, caps=False)
                if li == 0:
                    p.beam(m, c0 + Vector((0, 0, a1)), c1 + Vector((0, 0, a1)), lace, caps=False)
    # antenna panels on the approach side
    for z in ANTENNAS:
        y = MAST.y + h
        p.box("red", -0.75, 0.75, y + 0.12, y + 0.42, z - 0.24, z + 0.24)
        if li < 2:
            p.box("white", -0.69, 0.69, y + 0.42, y + 0.47, z - 0.18, z + 0.18, skip="-y")
            for x in (-h, h):
                p.beam("steel", (x, y, z), (x, y + 0.14, z), 0.08)
    if li == 0:
        for i in range(int(MAST_H / 0.35)):                                                       # ladder
            z = 0.4 + i * 0.35
            if z < MAST_H - 0.3:
                p.beam("steel", (-0.2, MAST.y - h - 0.12, z), (0.2, MAST.y - h - 0.12, z), 0.025, caps=False)
        for x in (-0.2, 0.2):
            p.beam("steel", (x, MAST.y - h - 0.12, 0.1), (x, MAST.y - h - 0.12, MAST_H - 0.3), 0.04)
        p.beam("dark", (0.0, MAST.y - h + 0.06, 2.3), (0.0, MAST.y - h + 0.06, 13.0), 0.07)       # cables
    p.beam("steel", (-0.45, MAST.y, MAST_H), (0.45, MAST.y, MAST_H), 0.09)                        # light bracket
    p.done()

# ---------------------------------------------------------------- other equipment on the site, simplified
# World offsets (east, north) from the shelter centre, turned into the local frame.
def site(e, n):
    a = math.radians(55.6)
    return Vector((e * math.sin(a) + n * math.cos(a), -e * math.cos(a) + n * math.sin(a), 0))

EAST = 55.6 - 90                       # local rotation of a box whose x axis points true east

def equipment(lod, li):
    p = Part(f"gs_L{li}_equipment", lod)
    # slim twin pole, about 7.5 m
    at = site(6.6, -1.8)
    p.box("concrete", -0.45, 0.45, -0.45, 0.45, FOOT, 0.1, at=at, skip="-z")
    for x in (-0.16, 0.16):
        p.beam("steel", at + Vector((x, 0, 0.1)), at + Vector((x * 0.6, 0, 7.5)), 0.08 if li < 2 else 0.12)
    if li < 2:
        p.box("grey", -0.3, 0.3, -0.2, 0.2, 0.6, 1.5, at=at)
        for z in (2.5, 4.5, 6.5):
            p.beam("steel", at + Vector((-0.15, 0, z)), at + Vector((0.15, 0, z)), 0.05)
    # equipment rack on its own pad
    at = site(9.9, 1.1)
    p.box("concrete", -0.75, 0.75, -1.3, 1.3, FOOT, 0.08, at=at, skip="-z")
    if li < 2:
        for y in (-0.8, 0.8):
            p.beam("steel", at + Vector((0, y, 0)), at + Vector((0, y, 2.1)), 0.09)
        for z in (1.0, 1.9):
            p.beam("steel", at + Vector((0, -0.8, z)), at + Vector((0, 0.8, z)), 0.07)
    p.box("grey", 0.05, 0.35, -0.65, 0.05, 0.8, 1.9, at=at)
    p.box("white", 0.05, 0.3, 0.2, 0.65, 1.1, 1.8, at=at)
    # low framed gravel beds with instrument posts
    for e, n, rot, hx, hy, posts in ((4.4, -6.0, 0.0, 1.05, 1.3, 2), (6.3, -9.5, 0.0, 1.05, 2.2, 1),
                                     (11.3, -10.0, EAST, 3.5, 1.3, 5)):
        at = site(e, n)
        p.box("gravel", -hx, hx, -hy, hy, FOOT, 0.06, at=at, rot=rot, skip="-z")
        if li == 2:
            continue
        w = 0.1
        for s in (-1, 1):
            p.box("concrete", *sorted((s * hx, s * (hx - w))), -hy, hy, 0.0, 0.2, at=at, rot=rot, skip="-z")
            p.box("concrete", -hx + w, hx - w, *sorted((s * hy, s * (hy - w))), 0.0, 0.2, at=at, rot=rot, skip="-z -x +x")
        for i in range(posts):
            x, y = (-hx + 2 * hx * (i + 1) / (posts + 1), hy * 0.45) if hx > hy else \
                   (0.35, -hy + 2 * hy * (i + 1) / (posts + 1))
            p.box("steel", x - 0.04, x + 0.04, y - 0.04, y + 0.04, 0.0, 1.5, at=at, rot=rot, skip="-z")
            p.box("white", x - 0.13, x + 0.13, y - 0.1, y + 0.1, 1.25, 1.65, at=at, rot=rot)
    # white instrument drum on a pedestal
    at = site(7.8, -10.3)
    p.tube("steel", at + Vector((0, 0, 0)), at + Vector((0, 0, 0.75)), 0.22, 12 if li == 0 else 6)
    p.tube("white", at + Vector((0, 0, 0.75)), at + Vector((0, 0, 1.8)), 0.55, 20 if li == 0 else 8)
    # standby power: electrical panel, engine generator, white tank with guard posts
    at = site(11.2, 12.0)
    p.box("concrete", -0.75, 0.75, -0.75, 0.75, FOOT, 0.08, at=at, skip="-z")
    p.box("grey", -0.5, 0.5, -0.12, 0.12, 0.6, 1.8, at=at)
    if li < 2:
        for x in (-0.42, 0.42):
            p.beam("steel", at + Vector((x, 0.17, 0)), at + Vector((x, 0.17, 1.95)), 0.08)
    at = site(12.7, 16.1)
    p.box("concrete", -0.65, 0.65, -0.95, 0.95, FOOT, 0.1, at=at, skip="-z")
    p.box("white", -0.48, 0.48, -0.78, 0.78, 0.1, 1.3, at=at, skip="-z")
    if li < 2:
        p.box("dark", 0.48, 0.49, -0.55, 0.1, 0.4, 1.0, at=at, skip="-x")
    at = site(14.2, 14.2)
    d = Vector((math.cos(math.radians(EAST + 33)), math.sin(math.radians(EAST + 33)), 0))
    q = Vector((-d.y, d.x, 0))
    up = Vector((0, 0, 0.75))
    p.tube("white", at - d * 0.95 + up, at + d * 0.95 + up, 0.42, 16 if li == 0 else 8)
    if li < 2:
        for s in (-1, 1):
            p.tube("white", at + d * s * 0.95 + up, at + d * s * 1.12 + up, 0.27, 16 if li == 0 else 8)
            p.beam("concrete", at + d * s * 0.6 - q * 0.35 + Vector((0, 0, 0.18)),
                   at + d * s * 0.6 + q * 0.35 + Vector((0, 0, 0.18)), 0.36)
        p.box("steel", -0.12, 0.12, -0.12, 0.12, 1.12, 1.35, at=at)
        for s in (-1, 1):
            for t in (-1, 1):
                c = at + d * s * 1.6 + q * t * 0.95
                p.tube("dark", c, c + Vector((0, 0, 1.1)), 0.06, 8)
    p.done()

# ---------------------------------------------------------------- lights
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

def lights(lod, li):
    """Two red obstruction lights on the mast (always on, like the other KCXO buildings) and a night light at the door."""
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
    for i, x in enumerate((-0.4, 0.4)):
        z = MAST_H + 0.045
        if me:
            ob = bpy.data.objects.new(f"gs_L{li}_beacon{i}", me)
            lod[0].objects.link(ob)
            ob.parent = lod[1]
            ob.location = (x, MAST.y, z)
        else:
            p = Part(f"gs_L{li}_beacon{i}", lod)
            p.tube("beacon", (x, MAST.y, z), (x, MAST.y, z + 0.4), 0.12, 10)
            p.done()
        if li == 0:
            light(f"gs_bcn{i}", 'POINT', (x, MAST.y, z + 0.288), (1.0, 0.0, 0.0), 25000.0, 360.0, True, lod)
    if li == 0:
        light("gs_lt_door", 'SPOT', (-SX - 0.25, 1.35, 2.35), (1.0, 0.9, 0.75), 2500, 130, False, lod)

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
    shelter(lod, li)
    mast(lod, li)
    equipment(lod, li)
    lights(lod, li)
    tris = sum(len(p.vertices) - 2 for o in coll.objects if o.type == 'MESH' for p in o.data.polygons)
    print(f"LOD{li:02d}: {tris} triangles")
    if li:
        coll.hide_viewport = coll.hide_render = True

bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(BLEND))
print("SAVED", BLEND)
