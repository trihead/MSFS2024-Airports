# Builds the KCXO runway 14 localizer shelter (kcxo_localizer_shelter, 3 LODs) in Blender 3.6 with the MSFS 2024 add-on:
#   blender.exe -b --python build_localizer_shelter.py -- <output .blend>
# It stands by the service road south-west of the localizer antenna row, past the runway 32 end. The antenna row itself
# is a stock object that Payam placed.
# Local frame: origin = ground under the shelter centre, +Y = true 325.6, +X = true 55.6 (towards the antennas).
# Metres. The scene XML heading is the bearing of -Y (145.6).
#
# Sources: Google Maps satellite and 3D view. Size, checker pattern, door side and pads are measured there; the air
# conditioners and the small equipment beside the shelter are too blurry and are simplified. No textures.
import bpy, bmesh, math, os, sys
from mathutils import Vector

BLEND = sys.argv[sys.argv.index("--") + 1]
NAME = "kcxo_localizer_shelter"

SX, SY, SH = 1.525, 2.44, 3.0         # shelter half width, half length (10 x 16 ft) and height
FOOT = -0.4                           # foundations continue below ground on sloping terrain

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
HAS_MSFS = hasattr(bpy.types.Material, "msfs_material_type")

# ---------------------------------------------------------------- materials
def mat(name, color, rough, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    if HAS_MSFS:
        m.msfs_material_type = 'msfs_standard'
        m.msfs_base_color_factor = (*color, 1.0)
        m.msfs_roughness_factor = rough
        m.msfs_metallic_factor = metal
        m.update_tag()
        return m
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')    # previews without the add-on
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m

MAT = {
    "red": mat("KLS_Red", (0.52, 0.055, 0.03), 0.5),
    "white": mat("KLS_White", (0.78, 0.78, 0.76), 0.5),
    "steel": mat("KLS_Galvanized", (0.36, 0.38, 0.39), 0.5, 0.2),
    "grey": mat("KLS_Cabinet", (0.50, 0.52, 0.52), 0.55, 0.05),
    "dark": mat("KLS_Dark", (0.03, 0.03, 0.032), 0.6),
    "concrete": mat("KLS_Concrete", (0.42, 0.39, 0.34), 0.9),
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

    def done(self):
        for m, bm in self.bms.items():
            me = bpy.data.meshes.new(f"{self.name}_{m}")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(MAT[m])
            ob = bpy.data.objects.new(me.name, me)
            self.lod[0].objects.link(ob)
            ob.parent = self.lod[1]

# ---------------------------------------------------------------- light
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

# ---------------------------------------------------------------- shelter
def shelter(lod, li):
    """Checkered in 4 x 2 squares on the long sides and the roof, 2 x 2 on the ends."""
    p = Part(f"ls_L{li}_shelter", lod)
    ys = [-SY + SY * i / 2 for i in range(5)]
    zs, xs = (0.12, SH / 2, SH), (-SX, 0.0, SX)
    red = lambda k: "red" if k % 2 else "white"
    for j in range(4):
        for k in range(2):
            y0, y1, z0, z1 = ys[j], ys[j + 1], zs[k], zs[k + 1]
            for sx in (-1, 1):                          # the two long sides are mirrored
                x = sx * SX
                p.face(red(j + k + (sx > 0)), [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)], (sx, 0, 0))
            x0, x1 = xs[k], xs[k + 1]
            p.face(red(j + k), [(x0, y0, SH), (x1, y0, SH), (x1, y1, SH), (x0, y1, SH)], (0, 0, 1))
    for i in range(2):
        for k in range(2):
            for sy in (-1, 1):
                p.face(red(i + k + (sy < 0)), [(xs[i], sy * SY, zs[k]), (xs[i + 1], sy * SY, zs[k]),
                       (xs[i + 1], sy * SY, zs[k + 1]), (xs[i], sy * SY, zs[k + 1])], (0, sy, 0))
    p.box("concrete", -SX - 0.1, SX + 0.1, -SY - 0.1, SY + 0.1, FOOT, 0.12, skip="-z")
    # white awning above the door, on the side facing the antennas
    a0, a1, reach = 0.2, 1.8, 0.95
    p.face("white", [(SX, a0, 2.72), (SX, a1, 2.72), (SX + reach, a1, 2.42), (SX + reach, a0, 2.42)], (0.3, 0, 1))
    p.face("white", [(SX, a0, 2.67), (SX, a1, 2.67), (SX + reach, a1, 2.37), (SX + reach, a0, 2.37)], (-0.3, 0, -1))
    if li < 2:
        for y, out in ((a0, -1), (a1, 1)):
            p.face("white", [(SX, y, 2.67), (SX, y, 2.72), (SX + reach, y, 2.42), (SX + reach, y, 2.37)], (0, out, 0))
        p.face("white", [(SX + reach, a0, 2.37), (SX + reach, a1, 2.37), (SX + reach, a1, 2.42),
                         (SX + reach, a0, 2.42)], (1, 0, 0))
        d0, d1 = 0.5, 1.5
        p.box("white", SX, SX + 0.05, d0, d1, 0.14, 2.3, skip="-x")
        p.box("concrete", SX + 0.1, SX + 1.2, d0 - 0.15, d1 + 0.15, FOOT, 0.1, skip="-z")
        for x, sy, z in ((-0.76, -1, 1.4), (-0.6, 1, 0.95)):                                       # air conditioners
            y0, y1 = sorted((sy * SY, sy * (SY + 0.38)))
            p.box("grey", x - 0.4, x + 0.4, y0, y1, z, z + 0.95, skip="+y" if sy < 0 else "-y")
            y0, y1 = sorted((sy * (SY + 0.38), sy * (SY + 0.40)))
            p.box("dark", x - 0.32, x + 0.32, y0, y1, z + 0.1, z + 0.55, skip="+y" if sy < 0 else "-y")
    if li == 0:
        p.box("steel", SX + 0.05, SX + 0.11, d0 + 0.08, d0 + 0.14, 1.1, 1.22, skip="-x")          # handle
        p.box("dark", SX, SX + 0.18, d0 - 0.62, d0 - 0.4, 2.3, 2.5, skip="-x")                    # door light
        for y in (a0 + 0.06, a1 - 0.06):                                                          # awning brackets
            p.beam("steel", (SX, y, 2.05), (SX + reach - 0.1, y, 2.41), 0.04)
        for x in (-SX, SX):                                                                       # roof edge
            p.box("white", x - 0.035, x + 0.035, -SY - 0.035, SY + 0.035, SH - 0.06, SH + 0.03)
        for y in (-SY, SY):
            p.box("white", -SX + 0.035, SX - 0.035, y - 0.035, y + 0.035, SH - 0.06, SH + 0.025, skip="-x +x")
        light("ls_lt_door", 'SPOT', (SX + 0.3, d0 - 0.5, 2.25), (1.0, 0.9, 0.75), 2500, 130, False, lod)
    p.done()

# ---------------------------------------------------------------- other equipment on the site, simplified
# World offsets (east, north) from the shelter centre, turned into the local frame.
def site(e, n):
    a = math.radians(55.6)
    return Vector((e * math.sin(a) + n * math.cos(a), -e * math.cos(a) + n * math.sin(a), 0))

def equipment(lod, li):
    p = Part(f"ls_L{li}_equipment", lod)
    # slim pole, about 6 m
    at = site(-2.9, -0.55)
    p.box("concrete", -0.3, 0.3, -0.3, 0.3, FOOT, 0.08, at=at, skip="-z")
    p.beam("steel", at, at + Vector((0, 0, 6.2)), 0.09 if li < 2 else 0.14)
    if li < 2:
        p.box("grey", -0.17, 0.17, -0.13, 0.13, 1.1, 1.6, at=at)
    # pad with an electrical rack
    at = site(-1.55, -4.47)
    p.box("concrete", -0.58, 0.58, -0.98, 0.98, FOOT, 0.08, at=at, skip="-z")
    p.box("grey", -0.12, 0.12, -0.5, 0.35, 0.9, 1.8, at=at)
    if li < 2:
        for y in (-0.7, 0.6):
            p.beam("steel", at + Vector((0.16, y, 0)), at + Vector((0.16, y, 2.5 if y > 0 else 2.0)), 0.08)
        for z in (1.0, 1.7):
            p.beam("steel", at + Vector((0.16, -0.7, z)), at + Vector((0.16, 0.6, z)), 0.05)
    # pad with a low cabinet
    at = site(-2.73, -5.17)
    p.box("concrete", -0.55, 0.55, -1.0, 1.0, FOOT, 0.08, at=at, skip="-z")
    p.box("grey", -0.4, 0.4, -0.1, 0.8, 0.08, 1.1, at=at, skip="-z")
    # small cover slab at the north end of the gravel
    if li < 2:
        p.box("concrete", -0.45, 0.45, -0.35, 0.35, FOOT, 0.12, at=site(7.4, 11.5), skip="-z")
    p.done()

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
    equipment(lod, li)
    tris = sum(len(p.vertices) - 2 for o in coll.objects if o.type == 'MESH' for p in o.data.polygons)
    print(f"LOD{li:02d}: {tris} triangles")
    if li:
        coll.hide_viewport = coll.hide_render = True

bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(BLEND))
print("SAVED", BLEND)
