# Builds the KCXO airport office (kcxo_airport_office, 3 LODs) in Blender 3.6 with the MSFS 2024 add-on:
#   blender.exe -b --python build_airport_office.py -- <texture folder> <output .blend>
# Local frame: origin = ground under the roof centre, -Y = front (street side, faces true 287.4),
# +X = ramp end, -X = carport end. Metres. In the scene XML the heading is the bearing of -Y.
#
# Roof outline, ridge, carport and shrubs: Google satellite + OSM way 1335780341.
# Front wall and heights: Payam's photo. East and south walls are guesses until there are photos.
import bpy, bmesh, math, os, random, sys
from mathutils import Vector

TEX, BLEND = sys.argv[sys.argv.index("--") + 1:][:2]
NAME = "kcxo_airport_office"

RX, RY = 12.55, 7.0                   # roof half size at the eave
WX, WY = 11.55, 6.0                   # wall half size
RIDGE_X = 5.6                         # ridge half length
Z_SOFFIT, Z_EAVE, Z_RIDGE = 2.85, 3.08, 5.95
FOOT = -0.4                           # walls continue below ground on sloping terrain
YA, YC, YR = -5.75, -5.88, -4.4       # set-back wall by the carport, curved wall, entrance recess
CARPORT = (-20.3, -13.6, -6.5, 5.9)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
HAS_MSFS = hasattr(bpy.types.Material, "msfs_material_type")

# ---------------------------------------------------------------- materials
def mat(name, color, rough, metal=0.0, tex=None, mask=False, night=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    img = None
    if tex:
        img = bpy.data.images.load(os.path.join(TEX, tex), check_existing=True)
        if not HAS_MSFS:                                     # plain nodes for previews without the add-on
            t = m.node_tree.nodes.new("ShaderNodeTexImage")
            t.image = img
            m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
            if mask:
                m.node_tree.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    if HAS_MSFS:
        m.msfs_material_type = 'msfs_standard'
        m.msfs_base_color_factor = (*color, 1.0) if not tex else (1, 1, 1, 1)
        m.msfs_roughness_factor = rough
        m.msfs_metallic_factor = metal
        if img:
            m.msfs_base_color_texture = img
        if mask:
            m.msfs_alpha_mode = 'MASK'
            m.msfs_alpha_cutoff = 0.5
        if night:                                            # lit from inside after dark
            m.msfs_emissive_factor = night
            m.msfs_emissive_scale = 1.0
            m.msfs_emissive_day_multiplier = 0.0
            m.msfs_emissive_night_multiplier = 1.0
        m.update_tag()
    return m

MAT = {
    "wall": mat("KAO_Wall", (0.55, 0.48, 0.38), 0.85, tex="kcxo_office_wall_ALBD.png"),
    "roof": mat("KAO_Roof", (0.022, 0.135, 0.105), 0.45, 0.1),
    "trim": mat("KAO_Trim", (0.008, 0.045, 0.040), 0.45, 0.1),
    "soffit": mat("KAO_Soffit", (0.50, 0.46, 0.40), 0.8),
    "glass": mat("KAO_Glass", (0.012, 0.014, 0.018), 0.08, 0.0, night=(0.30, 0.22, 0.12)),
    "frame": mat("KAO_Frame", (0.018, 0.016, 0.016), 0.4, 0.2),
    "column": mat("KAO_Column", (0.30, 0.30, 0.30), 0.6),
    "door": mat("KAO_ServiceDoor", (0.32, 0.28, 0.22), 0.6),
    "concrete": mat("KAO_Concrete", (0.42, 0.39, 0.34), 0.9),
    "cproof": mat("KAO_CarportRoof", (0.035, 0.12, 0.115), 0.5, 0.1),
    "post": mat("KAO_Post", (0.25, 0.27, 0.27), 0.5, 0.2),
    "shrub": mat("KAO_Shrub", (0.04, 0.06, 0.02), 0.95, tex="kcxo_office_shrub_ALBD.png"),
    "sign": mat("KAO_Sign", (0.01, 0.01, 0.01), 0.6, tex="kcxo_office_sign_ALBD.png", mask=True),
    "number": mat("KAO_Number", (0.01, 0.01, 0.01), 0.6, tex="kcxo_office_number_ALBD.png", mask=True),
}

# ---------------------------------------------------------------- mesh helpers
class MB:
    """Collects the faces of one single-material object."""
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def face(self, pts, out, uvs=None, tile=3.0):
        pts = [Vector(p) for p in pts]
        n = Vector((0, 0, 0))
        for a, b in zip(pts, pts[1:] + pts[:1]):
            n += a.cross(b)
        if n.dot(Vector(out)) < 0:
            pts.reverse()
            uvs = uvs[::-1] if uvs else None
        f = self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        ax = 0 if abs(n.x) < abs(n.y) else 1
        for i, l in enumerate(f.loops):
            p = l.vert.co
            if uvs:
                l[self.uv].uv = uvs[i]
            elif abs(n.z) > max(abs(n.x), abs(n.y)):
                l[self.uv].uv = (p.x / tile, p.y / tile)
            else:
                l[self.uv].uv = (p[ax] / tile, p.z / tile)
        return f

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

    def done(self, name, material, lod, smooth=False):
        coll, parent = lod
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        me.materials.append(MAT[material])
        for p in me.polygons:
            p.use_smooth = smooth
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        ob.parent = parent
        return ob

# ---------------------------------------------------------------- walls
def wall(mb, a, b, z0=FOOT, z1=Z_SOFFIT, holes=(), depth=0.12):
    """Wall from a to b (plan points, outside on the right going a->b) with rectangular holes
    (u0, u1, z0, z1), u = distance from a. Returns (origin, direction, outward) for fittings."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    d = (b - a).normalized()
    L = (b - a).length
    n = Vector((d.y, -d.x, 0))
    up = Vector((0, 0, 1))
    P = lambda u, z, back=0.0: a + d * u + up * z - n * back
    q = lambda u0, u1, w0, w1: mb.face([P(u0, w0), P(u1, w0), P(u1, w1), P(u0, w1)], n)
    x = 0.0
    for u0, u1, w0, w1 in sorted(holes):
        if u0 > x:
            q(x, u0, z0, z1)
        if w0 > z0:
            q(u0, u1, z0, w0)
        if w1 < z1:
            q(u0, u1, w1, z1)
        mb.face([P(u0, w0), P(u0, w1), P(u0, w1, depth), P(u0, w0, depth)], d)
        mb.face([P(u1, w0), P(u1, w1), P(u1, w1, depth), P(u1, w0, depth)], -d)
        mb.face([P(u0, w0), P(u1, w0), P(u1, w0, depth), P(u0, w0, depth)], up)
        mb.face([P(u0, w1), P(u1, w1), P(u1, w1, depth), P(u0, w1, depth)], -up)
        x = u1
    if x < L:
        q(x, L, z0, z1)
    return a, d, n

def glazing(glass, frame, ref, u0, u1, z0, z1, mull=(), rails=(), depth=0.12, fw=0.06, detail=True):
    a, d, n = ref
    up = Vector((0, 0, 1))
    P = lambda u, z, back: a + d * u + up * z - n * back
    glass.face([P(u0, z0, depth), P(u1, z0, depth), P(u1, z1, depth), P(u0, z1, depth)], n)
    if not detail:
        return
    h = fw / 2
    for u in [u0 + h, *mull, u1 - h]:
        frame.beam(P(u, z0, depth), P(u, z1, depth), fw)
    for z in [z0 + h, *rails, z1 - h]:
        frame.beam(P(u0, z, depth), P(u1, z, depth), fw)

def curve():
    """Plan points of the curved wall, from the front into the entrance recess."""
    r = 1.48
    cx = 1.9 - r
    return [(-1.55, YC)] + [(cx + r * math.sin(t), YC + r * (1 - math.cos(t)))
                            for t in (math.radians(90 * i / 12) for i in range(13))]

SOUTH_WIN = [(1.0, 3.4, 0.8, 2.45), (8.6, 11.0, 0.8, 2.45)]
SOUTH_DOOR = (5.05, 6.95, 0.0, 2.3)
EAST_WIN = [(2.0, 3.8, 0.9, 2.3), (6.0, 7.8, 0.9, 2.3), (15.3, 17.1, 0.9, 2.3), (19.3, 21.1, 0.9, 2.3)]
EAST_DOOR = (11.3, 12.3, 0.0, 2.15)

def body(lod, li):
    w, g, f = MB(), MB(), MB()
    full = li == 0
    # front, carport end to ramp end
    wall(w, (-WX, YA), (-7.05, YA))
    wall(w, (-7.05, YA), (-7.05, -WY))
    hi = [(1.0, 2.5, 2.04, 2.72), (2.9, 4.4, 2.04, 2.72)]
    ref = wall(w, (-7.05, -WY), (-1.55, -WY), holes=hi)
    for h in hi:
        glazing(g, f, ref, *h, detail=full)
    wall(w, (-1.55, -WY), (-1.55, YC))
    pts = curve() if li < 2 else [(-1.55, YC), (0.42, YC), (1.9, YR)]
    cw = MB()
    run = 0.0
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a, b)
        n = (b[1] - a[1], -(b[0] - a[0]), 0)
        u0, u1 = run / 3, (run + L) / 3
        q = [(*a, FOOT), (*b, FOOT), (*b, Z_SOFFIT), (*a, Z_SOFFIT)]
        cw.face(q, n, uvs=[(u0, FOOT / 3), (u1, FOOT / 3), (u1, Z_SOFFIT / 3), (u0, Z_SOFFIT / 3)])
        run += L
    bmesh.ops.remove_doubles(cw.bm, verts=cw.bm.verts, dist=0.001)
    cw.done(f"kao_L{li}_curve", "wall", lod, smooth=True)
    # entrance recess: doors with sidelights, then a full-height window
    ref = (Vector((1.9, YR, 0)), Vector((1, 0, 0)), Vector((0, -1, 0)))
    glazing(g, f, ref, 0.0, 2.0, 0.0, Z_SOFFIT, mull=(0.42, 1.42), rails=(2.2,), depth=0, fw=0.07, detail=full)
    glazing(g, f, ref, 2.0, 4.75, 0.0, Z_SOFFIT, mull=(0.0 + 3.35,), rails=(0.55,), depth=0, fw=0.07, detail=full)
    wall(w, (6.65, YR), (6.65, -WY))
    big = (1.25, 3.95, 0.62, 2.62)
    ref = wall(w, (6.65, -WY), (WX, -WY), holes=[big])
    glazing(g, f, ref, *big, detail=full)
    # ramp end (guess: double glass door on the walkway to the ramp, a window each side)
    ref = wall(w, (WX, -WY), (WX, WY), holes=[*SOUTH_WIN, SOUTH_DOOR])
    for h in SOUTH_WIN:
        glazing(g, f, ref, *h, mull=((h[0] + h[1]) / 2,), detail=full)
    glazing(g, f, ref, *SOUTH_DOOR, mull=(6.0,), detail=full)
    # runway side (guess: four windows and a service door)
    ref = wall(w, (WX, WY), (-WX, WY), holes=[*EAST_WIN, EAST_DOOR])
    for h in EAST_WIN:
        glazing(g, f, ref, *h, mull=((h[0] + h[1]) / 2,), detail=full)
    d = MB()
    d.box(WX - EAST_DOOR[1], WX - EAST_DOOR[0], WY - 0.2, WY - 0.1, 0, 2.15, "-y -z")
    # carport end: service door
    wall(w, (-WX, WY), (-WX, YA))
    d.box(-WX - 0.04, -WX, -0.5, 0.5, 0, 2.1, "+x -z")
    w.done(f"kao_L{li}_walls", "wall", lod)
    g.done(f"kao_L{li}_glass", "glass", lod)
    d.done(f"kao_L{li}_doors", "door", lod)
    if full:
        f.box(3.07, 3.10, YR - 0.10, YR - 0.05, 0.95, 1.45)      # door pull
        f.done(f"kao_L{li}_frames", "frame", lod)
    else:
        f.bm.free()

def slab_and_column(lod, li):
    c = MB()
    c.box(1.2, 6.65, -7.5, YR, FOOT, 0.03, "-z +y")
    c.box(1.2, 3.9, -7.9, -7.5, FOOT, -0.1, "-z +y")
    c.done(f"kao_L{li}_slab", "concrete", lod)
    m = MB()
    n, r = (16 if li == 0 else 8), 0.17
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p, q = (4.0 + r * math.cos(a), -5.85 + r * math.sin(a)), (4.0 + r * math.cos(b), -5.85 + r * math.sin(b))
        mid = (a + b) / 2
        m.face([(*p, 0), (*q, 0), (*q, Z_SOFFIT), (*p, Z_SOFFIT)], (math.cos(mid), math.sin(mid), 0))
    bmesh.ops.remove_doubles(m.bm, verts=m.bm.verts, dist=0.001)
    m.done(f"kao_L{li}_column", "column", lod, smooth=True)

# ---------------------------------------------------------------- roof
def roof(lod, li):
    r = MB()
    E = Z_EAVE
    A, B, C, D = (-RX, -RY, E), (RX, -RY, E), (RX, RY, E), (-RX, RY, E)
    R0, R1 = (-RIDGE_X, 0, Z_RIDGE), (RIDGE_X, 0, Z_RIDGE)
    up = (0, 0, 1)
    r.face([A, B, R1, R0], up)
    r.face([C, D, R0, R1], up)
    r.face([B, C, R1], up)
    r.face([D, A, R0], up)
    if li == 0:                                 # standing seams, 0.41 m apart
        h, t = 0.045, 0.02
        hip = RX - RIDGE_X
        n = int(2 * RX / 0.41)
        for i in range(1, n):
            x = -RX + 2 * RX * i / n
            k = min(1.0, (RX - abs(x)) / hip)   # how far up the slope this seam runs
            for s in (-1, 1):
                a = Vector((x, s * RY, E))
                b = Vector((x, s * RY * (1 - k), E + (Z_RIDGE - E) * k))
                seam(r, a, b, Vector((t, 0, 0)), h, (0, s, 1))
        n = int(2 * RY / 0.41)
        for i in range(1, n):
            y = -RY + 2 * RY * i / n
            k = 1 - abs(y) / RY
            for s in (-1, 1):
                a = Vector((s * RX, y, E))
                b = Vector((s * (RX - hip * k), y, E + (Z_RIDGE - E) * k))
                seam(r, a, b, Vector((0, t, 0)), h, (s, 0, 1))
        for a, b in ((A, R0), (D, R0), (B, R1), (C, R1), (R0, R1)):    # hip and ridge caps
            r.beam(Vector(a) + Vector((0, 0, 0.02)), Vector(b) + Vector((0, 0, 0.02)), 0.16)
    r.done(f"kao_L{li}_roof", "roof", lod)
    # gutter / fascia and soffit
    t = MB()
    g = 0.12 if li < 2 else 0.0
    X, Y = RX + g, RY + g
    for s in (-1, 1):
        t.face([(-X, s * Y, Z_SOFFIT), (X, s * Y, Z_SOFFIT), (X, s * Y, E), (-X, s * Y, E)], (0, s, 0))
        t.face([(s * X, -Y, Z_SOFFIT), (s * X, Y, Z_SOFFIT), (s * X, Y, E), (s * X, -Y, E)], (s, 0, 0))
        if g:
            t.face([(-X, s * Y, E), (X, s * Y, E), (RX, s * RY, E), (-RX, s * RY, E)], up)
            t.face([(s * X, -Y, E), (s * X, Y, E), (s * RX, RY, E), (s * RX, -RY, E)], up)
    if li < 2:                                  # downspouts at the four corners
        for sx in (-1, 1):
            for sy, yw in ((-1, YA if sx < 0 else -WY), (1, WY)):
                xw = sx * (WX - 0.35)
                yo = yw + sy * 0.06
                t.beam((xw, sy * RY, Z_SOFFIT + 0.02), (xw, yo, Z_SOFFIT - 0.4), 0.09)
                t.beam((xw, yo, Z_SOFFIT - 0.38), (xw, yo, 0.05), 0.09)
    t.done(f"kao_L{li}_trim", "trim", lod)
    s = MB()
    s.face([(-X, -Y, Z_SOFFIT), (X, -Y, Z_SOFFIT), (X, Y, Z_SOFFIT), (-X, Y, Z_SOFFIT)], (0, 0, -1))
    s.done(f"kao_L{li}_soffit", "soffit", lod)

def seam(mb, a, b, side, h, out):
    """Thin raised rib on the roof from a to b."""
    n = (b - a).cross(side).normalized()
    if n.z < 0:
        n = -n
    top = n * h
    mb.face([a - side + top, a + side + top, b + side + top, b - side + top], n)
    mb.face([a + side, a + side + top, b + side + top, b + side], side)
    mb.face([a - side, a - side + top, b - side + top, b - side], -side)
    mb.face([a - side, a + side, a + side + top, a - side + top], (a - b))

def carport(lod, li):
    x0, x1, y0, y1 = CARPORT
    zt, th = 2.95, 0.24
    r = MB()
    r.box(x0, x1, y0, y1, zt - th, zt)
    if li == 0:
        for i in range(1, 30):
            y = y0 + (y1 - y0) * i / 30
            r.box(x0, x1, y - 0.02, y + 0.02, zt, zt + 0.04, "-z")
    r.done(f"kao_L{li}_carport", "cproof", lod)
    if li < 2:
        p = MB()
        for x in (x0 + 0.35, x1 - 0.35):
            for y in (y0 + 0.35, (y0 + y1) / 2, y1 - 0.35):
                p.box(x - 0.06, x + 0.06, y - 0.06, y + 0.06, FOOT, zt - th, "-z +z")
        p.done(f"kao_L{li}_posts", "post", lod)

# ---------------------------------------------------------------- planting and signs
def shrubs(lod, li):
    rnd = random.Random(4)
    row = [(-11.6 + i * 0.93, -6.75, 0.47, 0.88) for i in range(14)]            # clipped hedge, front left
    row += [(2.9 + i * 1.55, -8.75, r, h) for i, (r, h) in
            enumerate(((0.62, 1.1), (0.52, 0.98), (0.64, 1.1), (0.52, 0.95), (0.70, 1.05)))]
    row += [(6.6, -6.9, 0.6, 1.12), (7.7, -6.8, 0.48, 0.95), (9.3, -6.8, 0.52, 0.92),
            (10.4, -6.8, 0.6, 0.95), (11.6, -6.75, 0.68, 1.1), (12.35, -6.0, 0.6, 1.1)]
    row += [(-2.0 + i * 1.15, 7.9, 0.55, 0.95) for i in range(4)]               # runway side, by the walk
    mb = MB()
    for x, y, r, h in row:
        if li == 2:
            mb.box(x - r * 0.8, x + r * 0.8, y - r * 0.8, y + r * 0.8, 0, h * 0.95, "-z")
            continue
        tmp = bmesh.new()
        bmesh.ops.create_icosphere(tmp, subdivisions=3 if li == 0 else 1, radius=1.0)
        jit = {v.index: 1 + rnd.uniform(-0.05, 0.05) * (li == 0) for v in tmp.verts}
        new = {}
        for v in tmp.verts:
            q = v.co * jit[v.index]
            new[v.index] = mb.bm.verts.new((x + q.x * r, y + q.y * r, h * 0.46 + q.z * h * 0.54))
        for f in tmp.faces:
            nf = mb.bm.faces.new([new[v.index] for v in f.verts])
            nrm = f.normal
            ax = max(range(3), key=lambda i: abs(nrm[i]))
            u, w = [i for i in range(3) if i != ax]
            for l in nf.loops:
                l[mb.uv].uv = (l.vert.co[u], l.vert.co[w])
        tmp.free()
    mb.done(f"kao_L{li}_shrubs", "shrub", lod, smooth=li < 2)

def decal(name, material, x0, x1, z0, z1, y, lod):
    m = MB()
    m.face([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], (0, -1, 0), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    m.done(name, material, lod)

def spot(name, loc, intensity, cone, lod):
    """Warm night-only downlight."""
    col = (1.0, 0.9, 0.75)
    ld = bpy.data.lights.new(name, 'SPOT')
    ld.color, ld.energy = col, intensity / 10.0
    ld.spot_size, ld.spot_blend = math.radians(cone), 1.0
    if HAS_MSFS:
        ld.msfs_light_type = 'streetLight'
        lp = ld.msfs_light_properties
        lp.msfs_light_use_temperature = False
        lp.msfs_light_color = col
        lp.msfs_light_intensity = intensity
        lp.msfs_light_cone_angle = cone
        lp.msfs_light_day_night_cycle = True
        lp.msfs_light_daytime_intensity = 0.0
        lp.msfs_light_flare_only = False
        lp.msfs_light_lens_flare = False
    ob = bpy.data.objects.new(name, ld)
    lod[0].objects.link(ob)
    ob.parent = lod[1]
    ob.location = loc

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
    body(lod, li)
    slab_and_column(lod, li)
    roof(lod, li)
    carport(lod, li)
    shrubs(lod, li)
    if li < 2:
        decal(f"kao_L{li}_sign", "sign", -5.05, -1.95, 0.98, 1.95, -WY - 0.02, lod)
        decal(f"kao_L{li}_number", "number", -10.95, -10.15, 2.2, 2.6, YA - 0.02, lod)
    if li == 0:
        spot("kao_lt_entrance", (3.2, -5.6, Z_SOFFIT - 0.05), 4000, 130, lod)
        spot("kao_lt_ramp", (WX + 0.5, 0, Z_SOFFIT - 0.05), 3000, 130, lod)
        spot("kao_lt_carport", (-17.0, -0.3, 2.65), 4000, 140, lod)
    tris = sum(len(p.vertices) - 2 for o in coll.objects if o.type == 'MESH' for p in o.data.polygons)
    print(f"LOD{li:02d}: {tris} triangles")
    if li:
        coll.hide_viewport = True

bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(BLEND))
print("SAVED", BLEND)
