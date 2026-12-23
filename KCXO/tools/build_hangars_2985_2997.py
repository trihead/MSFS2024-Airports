# Builds KCXO hangars 2985 and 2997 Hawthorne Dr in Blender 3.6 (run headless:
#   blender.exe -b --factory-startup? NO - user prefs are needed for the MSFS add-on
#   blender.exe -b --python build_hangars_2985_2997.py
# Local frame per hangar: origin = ground centre of footprint, +Y = door (front) face,
# -Y = back wall (carports), +X = right side seen from the back.
import bpy, bmesh, math, os
from mathutils import Vector

TEX = r"E:\MSFS2024-Projects\MSFS2024-Airports-main\KCXO\PackageSources\modelLib\texture"
BLEND = r"D:\Airports\Models\kcxo-hangars-2985-2997\kcxo-hangars-2985-2997.blend"

EAVE, RIDGE, PARAPET = 10.0, 12.5, 13.0
OVH = 0.3            # roof overhang on the sides and back
PT = 0.4             # front parapet slab thickness
DOOR_H, DOOR_REC = 7.5, 0.15
BAND_Z0, BAND_Z1 = 2.6, 3.4      # translucent band across the main door
WIN_Z0, WIN_Z1 = 7.5, 8.5        # back wall translucent strip
CP_GAP, CP_DEPTH, CP_TOP, CP_FASCIA = 1.0, 6.0, 3.1, 0.4
LIGHT_COL = (1.0, 0.9, 0.75)

HANGARS = {
    "kcxo_hangar_2997": dict(W=45.0, D=36.0, bays=7, door=(-20.0, 13.0), panels=5,
                              fdoor_x=17.5, bdoor_x=-3.5, carports=[(8.0, 23.3)]),
    "kcxo_hangar_2985": dict(W=62.0, D=36.0, bays=8, door=(-22.5, 23.5), panels=8,
                              fdoor_x=-27.0, bdoor_x=-5.3, carports=[(-31.8, -9.0), (0.5, 33.5)]),
}

# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

# ---------------------------------------------------------------- materials
def load_img(name):
    p = os.path.join(TEX, name)
    img = bpy.data.images.get(name) or bpy.data.images.load(p, check_existing=True)
    return img

ALBD = load_img("kcxo_hangar_siding_ALBD.png")
NORM = load_img("kcxo_hangar_siding_NORM.png")

def make_mat(name, color, rough=0.55, metal=0.1, tex=False, double=False):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.msfs_material_type = 'msfs_standard'
    m.msfs_base_color_factor = (color[0], color[1], color[2], 1.0)
    m.msfs_roughness_factor = rough
    m.msfs_metallic_factor = metal
    if tex:
        m.msfs_base_color_texture = ALBD
        m.msfs_normal_texture = NORM
    m.msfs_double_sided = double
    m.diffuse_color = (color[0], color[1], color[2], 1.0)
    return m

MAT = {
    "siding": make_mat("KH2_Siding", (0.86, 0.87, 0.87), 0.55, 0.1, tex=True),
    "door": make_mat("KH2_Door", (0.88 * 0.86, 0.88 * 0.87, 0.88 * 0.87), 0.5, 0.15, tex=True),
    "trim": make_mat("KH2_Trim", (0.92, 0.92, 0.92), 0.5, 0.0),
    "window": make_mat("KH2_Window", (0.85, 0.82, 0.62), 0.3, 0.0),
    "seam": make_mat("KH2_Seam", (0.18, 0.18, 0.19), 0.6, 0.2),
    "cproof": make_mat("KH2_CarportRoof", (0.88, 0.89, 0.9), 0.4, 0.6, double=True),
    "post": make_mat("KH2_Post", (0.16, 0.16, 0.17), 0.45, 0.8),
    "pdoor": make_mat("KH2_PersonnelDoor", (0.72, 0.73, 0.74), 0.5, 0.2),
    "beacon": make_mat("KH2_BeaconRed", (0.6, 0.0, 0.0), 0.2, 0.0),
    "bcnhousing": make_mat("KH2_BeaconHousing", (0.03, 0.03, 0.03), 0.6, 0.0),
}
# red obstruction beacon globe: emissive, lit by day too (matches Galaxy kcxo_beacon_red, day multiplier 1)
MAT["beacon"].msfs_emissive_factor = (1.0, 0.0, 0.0)
MAT["beacon"].msfs_emissive_scale = 30.0
MAT["beacon"].msfs_emissive_day_multiplier = 1.0
MAT["beacon"].msfs_emissive_night_multiplier = 1.0
BEACON_INTENSITY = 25000.0

# ---------------------------------------------------------------- mesh helpers
class MB:
    """Collects faces for one mesh object (single material)."""
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def quad(self, pts, out=None):
        if out is not None:
            a, b, c = Vector(pts[0]), Vector(pts[1]), Vector(pts[2])
            n = (b - a).cross(c - a)
            if n.length < 1e-9 and len(pts) > 3:
                n = (Vector(pts[2]) - a).cross(Vector(pts[3]) - a)
            if n.dot(Vector(out)) < 0:
                pts = list(pts)[::-1]
        vs = [self.bm.verts.new(p) for p in pts]
        f = self.bm.faces.new(vs)
        return f

    def poly(self, pts, out=None):
        return self.quad(pts, out)

    def box(self, x0, x1, y0, y1, z0, z1, skip=()):
        p = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
             (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        faces = {
            "-z": (3, 2, 1, 0), "+z": (4, 5, 6, 7), "-y": (0, 1, 5, 4),
            "+y": (2, 3, 7, 6), "-x": (3, 0, 4, 7), "+x": (1, 2, 6, 5)}
        cen = Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        for k, idx in faces.items():
            if k in skip:
                continue
            pts = [p[i] for i in idx]
            fc = sum((Vector(q) for q in pts), Vector()) / 4.0
            self.quad(pts, fc - cen)

    def finish(self, name, mat, parent, coll):
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bm.normal_update()
        for f in bm.faces:
            n = f.normal
            if abs(n.z) > 0.7:
                for l in f.loops:
                    co = l.vert.co
                    l[self.uv].uv = (co.y / 4.0, co.x / 4.0)
            else:
                t = Vector((0, 0, 1)).cross(n)
                if t.length < 1e-6:
                    t = Vector((1, 0, 0))
                t.normalize()
                for l in f.loops:
                    co = l.vert.co
                    l[self.uv].uv = (co.dot(t) / 4.0, co.z / 4.0)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = False
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        ob.parent = parent
        return ob

def empty(name, coll, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = 'PLAIN_AXES'
    e.empty_display_size = 3
    coll.objects.link(e)
    e.parent = parent
    return e

def spot(name, loc, tilt_deg, intensity, cone, coll, parent):
    ld = bpy.data.lights.new(name, 'SPOT')
    ld.color = LIGHT_COL
    ld.energy = intensity / 10.0
    ld.spot_size = math.radians(cone)
    ld.spot_blend = 1.0
    try:
        ld.msfs_light_type = 'streetLight'
    except Exception as e:
        print("light type", e)
    lp = ld.msfs_light_properties
    lp.msfs_light_use_temperature = False
    lp.msfs_light_color = LIGHT_COL
    lp.msfs_light_intensity = intensity
    lp.msfs_light_cone_angle = cone
    lp.msfs_light_day_night_cycle = True
    lp.msfs_light_daytime_intensity = 0.0
    lp.msfs_light_flare_only = False
    lp.msfs_light_lens_flare = False
    ob = bpy.data.objects.new(name, ld)
    coll.objects.link(ob)
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler = (math.radians(tilt_deg), 0, 0)   # +tilt leans the beam toward +Y
    return ob

def roof_z(x, W, ext=OVH):
    """Top-of-roof height at local x (ridge along Y at x=0)."""
    slope = (RIDGE - EAVE) / (W / 2.0)
    return RIDGE - slope * abs(x)

# ---------------------------------------------------------------- body pieces
def body(mb, W, D, with_door_hole=True, door=None, lod=0):
    hw, hd = W / 2.0, D / 2.0
    yf = hd               # front face of the parapet slab
    yi = hd - PT          # inner face of the parapet slab / end of side walls & roof
    yb = -hd
    for s in (-1, 1):     # side walls
        x = s * hw
        mb.quad([(x, yi, 0), (x, yb, 0), (x, yb, EAVE), (x, yi, EAVE)], (s, 0, 0))
    mb.poly([(hw, yb, 0), (-hw, yb, 0), (-hw, yb, EAVE), (0, yb, RIDGE), (hw, yb, EAVE)], (0, -1, 0))
    # parapet slab: sides, top, inner face
    for s in (-1, 1):
        x = s * hw
        mb.quad([(x, yf, 0), (x, yi, 0), (x, yi, PARAPET), (x, yf, PARAPET)], (s, 0, 0))
    mb.quad([(-hw, yi, PARAPET), (hw, yi, PARAPET), (hw, yf, PARAPET), (-hw, yf, PARAPET)], (0, 0, 1))
    mb.quad([(hw, yi, 0), (-hw, yi, 0), (-hw, yi, PARAPET), (hw, yi, PARAPET)], (0, -1, 0))
    F = (0, 1, 0)
    if with_door_hole and door:
        d0, d1 = door
        mb.quad([(-hw, yf, 0), (d0, yf, 0), (d0, yf, DOOR_H), (-hw, yf, DOOR_H)], F)
        mb.quad([(d1, yf, 0), (hw, yf, 0), (hw, yf, DOOR_H), (d1, yf, DOOR_H)], F)
        mb.quad([(-hw, yf, DOOR_H), (hw, yf, DOOR_H), (hw, yf, PARAPET), (-hw, yf, PARAPET)], F)
        yr = yf - DOOR_REC
        mb.quad([(d0, yr, 0), (d0, yf, 0), (d0, yf, DOOR_H), (d0, yr, DOOR_H)], (1, 0, 0))
        mb.quad([(d1, yf, 0), (d1, yr, 0), (d1, yr, DOOR_H), (d1, yf, DOOR_H)], (-1, 0, 0))
        mb.quad([(d0, yr, DOOR_H), (d0, yf, DOOR_H), (d1, yf, DOOR_H), (d1, yr, DOOR_H)], (0, 0, -1))
    else:
        mb.quad([(-hw, yf, 0), (hw, yf, 0), (hw, yf, PARAPET), (-hw, yf, PARAPET)], F)
    # roof
    xo = hw + OVH
    zo = roof_z(xo, W)
    y0r, y1r = yb - OVH, yi
    th = 0.25
    for s in (-1, 1):
        xe = s * xo
        mb.quad([(0, y0r, RIDGE), (xe, y0r, zo), (xe, y1r, zo), (0, y1r, RIDGE)], (s * 0.1, 0, 1))
        if lod < 2:
            mb.quad([(0, y0r, RIDGE - th), (xe, y0r, zo - th), (xe, y1r, zo - th), (0, y1r, RIDGE - th)], (0, 0, -1))
            mb.quad([(xe, y0r, zo - th), (xe, y1r, zo - th), (xe, y1r, zo), (xe, y0r, zo)], (s, 0, 0))
            mb.quad([(0, y0r, RIDGE - th), (xe, y0r, zo - th), (xe, y0r, zo), (0, y0r, RIDGE)], (0, -1, 0))

def carport_roof(mb, x0, x1, D, lod=0):
    hd = D / 2.0
    yn, yf = -(hd + CP_GAP), -(hd + CP_GAP + CP_DEPTH)
    zn, zf = CP_TOP, CP_TOP - 0.15          # slight slope away from the building
    bn, bf = zn - CP_FASCIA, zf - CP_FASCIA
    mb.quad([(x0, yf, zf), (x1, yf, zf), (x1, yn, zn), (x0, yn, zn)], (0, 0, 1))
    if lod >= 2:
        return
    mb.quad([(x0, yn, bn), (x1, yn, bn), (x1, yf, bf), (x0, yf, bf)], (0, 0, -1))
    mb.quad([(x0, yf, bf), (x1, yf, bf), (x1, yf, zf), (x0, yf, zf)], (0, -1, 0))
    mb.quad([(x1, yn, bn), (x0, yn, bn), (x0, yn, zn), (x1, yn, zn)], (0, 1, 0))
    mb.quad([(x0, yn, bn), (x0, yf, bf), (x0, yf, zf), (x0, yn, zn)], (-1, 0, 0))
    mb.quad([(x1, yf, bf), (x1, yn, bn), (x1, yn, zn), (x1, yf, zf)], (1, 0, 0))

def carport_posts(mb, x0, x1, D):
    hd = D / 2.0
    L = x1 - x0
    n = max(2, math.ceil((L - 0.6) / 6.0) + 1)
    xs = [x0 + 0.3 + i * (L - 0.6) / (n - 1) for i in range(n)]
    for yc, ztop in ((-(hd + CP_GAP + 0.3), CP_TOP - CP_FASCIA),
                     (-(hd + CP_GAP + CP_DEPTH - 0.3), CP_TOP - 0.15 - CP_FASCIA)):
        for x in xs:
            mb.box(x - 0.1, x + 0.1, yc - 0.1, yc + 0.1, 0.0, ztop + 0.02, skip=("-z",))

# ---------------------------------------------------------------- build one hangar
BEACON_ASSET = r"D:\Airports\Models\kcxo-beacon\kcxo-beacon.blend"   # Payam's beacon, made game-ready
BEACON_LENS_MID = 0.288     # lens centre above the base bottom (asset is 0.45 m tall, 0.35 m wide)
_bcn_cache = {}

def beacon_mesh(lo):
    key = "kcxo_beacon_lamp_lo" if lo else "kcxo_beacon_lamp"
    if key not in _bcn_cache:
        with bpy.data.libraries.load(BEACON_ASSET, link=False) as (src, dst):
            dst.meshes = [key]
        me = dst.meshes[0]
        for ca in me.color_attributes:          # vertex colours multiply the base colour in MSFS: force white
            for d in ca.data:
                d.color = (1.0, 1.0, 1.0, 1.0)
        me.materials[0] = MAT["bcnhousing"]     # replace in place: clearing slots would reset face indices
        me.materials[1] = MAT["beacon"]
        _bcn_cache[key] = me
    return _bcn_cache[key]

def beacons(name, W, D, coll, parent, lod):
    """Steady red beacons on both ends of the ridge (front parapet top, back gable peak). Always on."""
    hd = D / 2.0
    bases = [(0.0, hd - PT / 2, PARAPET + 0.12), (0.0, -hd - 0.1, RIDGE)]
    for i, (x, y, z) in enumerate(bases):
        ob = bpy.data.objects.new(f"{name}_bcnlamp_{i}", beacon_mesh(lod > 0))
        coll.objects.link(ob); ob.parent = parent; ob.location = (x, y, z)
        ld = bpy.data.lights.new(f"{name}_bcn_{i}", 'POINT')
        ld.color = (1.0, 0.0, 0.0); ld.energy = 200
        ld.msfs_light_type = 'streetLight'
        lp = ld.msfs_light_properties
        lp.msfs_light_use_temperature = False
        lp.msfs_light_color = (1.0, 0.0, 0.0)
        lp.msfs_light_intensity = BEACON_INTENSITY
        lp.msfs_light_cone_angle = 360.0
        lp.msfs_light_day_night_cycle = False
        lp.msfs_light_daytime_intensity = BEACON_INTENSITY   # always on: same strength by day
        lp.msfs_light_lens_flare = True
        lp.msfs_light_flare_only = False
        lo = bpy.data.objects.new(f"{name}_bcn_{i}", ld)
        coll.objects.link(lo); lo.parent = parent; lo.location = (x, y, z + BEACON_LENS_MID)

def build(name, P):
    W, D = P["W"], P["D"]
    hw, hd = W / 2.0, D / 2.0
    d0, d1 = P["door"]
    coll = bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    root = empty(name, coll)
    lods = []
    for li in range(3):
        c = bpy.data.collections.new(f"{name}_LOD{li:02d}")
        coll.children.link(c)
        e = empty(f"{name}_LOD{li:02d}", c, root)
        lods.append((c, e))
    tag = name.split("_")[-1]

    # ---------------- LOD00
    c, e = lods[0]
    mb = MB(); body(mb, W, D, True, (d0, d1), 0); mb.finish(f"h{tag}_L0_body", MAT["siding"], e, c)
    # door panels (recessed)
    yr = hd - DOOR_REC
    n = P["panels"]; pw = (d1 - d0) / n
    mb = MB()
    for i in range(n):
        a, b = d0 + i * pw, d0 + (i + 1) * pw
        mb.quad([(a, yr, 0), (b, yr, 0), (b, yr, DOOR_H), (a, yr, DOOR_H)], (0, 1, 0))
    mb.finish(f"h{tag}_L0_door", MAT["door"], e, c)
    # seams + band
    mb = MB()
    for i in range(1, n):
        x = d0 + i * pw
        mb.box(x - 0.06, x + 0.06, yr, yr + 0.03, 0.0, DOOR_H, skip=("-y", "-z"))
    mb.finish(f"h{tag}_L0_seams", MAT["seam"], e, c)
    mb = MB()
    mb.box(d0, d1, yr, yr + 0.04, BAND_Z0, BAND_Z1, skip=("-y",))
    yb = -hd
    # back translucent strip: 3 m segments, 1 m gaps, centred
    k = int((W - 2.0 + 1.0) // 4.0)
    span = k * 3.0 + (k - 1) * 1.0
    xs = -span / 2.0
    for i in range(k):
        a = xs + i * 4.0
        mb.box(a, a + 3.0, yb - 0.04, yb, WIN_Z0, WIN_Z1, skip=("+y",))
    mb.finish(f"h{tag}_L0_windows", MAT["window"], e, c)
    # trims: pilasters on the side walls, corner trims, door header
    mb = MB()
    bays = P["bays"]
    side_len = D - PT
    for s in (-1, 1):
        x = s * hw
        for i in range(bays + 1):
            y = -hd + i * side_len / bays
            y = min(max(y, -hd + 0.125), hd - PT - 0.125)
            if s > 0:
                mb.box(x, x + 0.12, y - 0.125, y + 0.125, 0, EAVE, skip=("-x", "-z"))
            else:
                mb.box(x - 0.12, x, y - 0.125, y + 0.125, 0, EAVE, skip=("+x", "-z"))
        # back corners on the back face
        mb.box(s * hw - (0.25 if s > 0 else 0), s * hw + (0 if s > 0 else 0.25), yb - 0.12, yb, 0, EAVE,
               skip=("+y", "-z"))
        # front corners on the parapet face
        mb.box(s * hw - (0.25 if s > 0 else 0), s * hw + (0 if s > 0 else 0.25), hd, hd + 0.12, 0, PARAPET,
               skip=("-y", "-z"))
        # eave gutter
        xo = s * (hw + OVH)
        zo = roof_z(abs(xo), W)
        g0, g1 = (xo - 0.18, xo) if s > 0 else (xo, xo + 0.18)
        g0, g1 = (xo, xo + 0.18) if s > 0 else (xo - 0.18, xo)
        mb.box(g0, g1, yb - OVH, hd - PT, zo - 0.3, zo - 0.02, skip=())
    # parapet cap and door header
    mb.box(-hw - 0.05, hw + 0.05, hd - PT - 0.05, hd + 0.17, PARAPET, PARAPET + 0.12, skip=("-z",))
    mb.box(d0 - 0.2, d1 + 0.2, hd, hd + 0.12, DOOR_H, DOOR_H + 0.35, skip=("-y",))
    mb.finish(f"h{tag}_L0_trim", MAT["trim"], e, c)
    # personnel doors
    mb = MB()
    fx, bx = P["fdoor_x"], P["bdoor_x"]
    mb.box(fx - 0.5, fx + 0.5, hd, hd + 0.05, 0, 2.1, skip=("-y", "-z"))
    mb.box(bx - 0.5, bx + 0.5, yb - 0.05, yb, 0, 2.1, skip=("+y", "-z"))
    mb.finish(f"h{tag}_L0_pdoors", MAT["pdoor"], e, c)
    # carports
    mb = MB()
    for x0, x1 in P["carports"]:
        carport_roof(mb, x0, x1, D, 0)
    mb.finish(f"h{tag}_L0_carport", MAT["cproof"], e, c)
    mb = MB()
    for x0, x1 in P["carports"]:
        carport_posts(mb, x0, x1, D)
    mb.finish(f"h{tag}_L0_posts", MAT["post"], e, c)
    # lights
    dw = d1 - d0
    for i, f in enumerate((0.25, 0.75)):
        spot(f"h{tag}_lt_door_{i}", (d0 + f * dw, hd + 0.35, 8.5), 35, 15000, 120, c, e)
    j = 0
    for x0, x1 in P["carports"]:
        for f in (0.25, 0.75):
            spot(f"h{tag}_lt_carport_{j}", (x0 + f * (x1 - x0), -(hd + CP_GAP + CP_DEPTH / 2), CP_TOP - CP_FASCIA - 0.1),
                 0, 6000, 140, c, e)
            j += 1

    beacons(f"h{tag}_L0", W, D, c, e, 0)

    # ---------------- LOD01
    c, e = lods[1]
    mb = MB(); body(mb, W, D, False, None, 1); mb.finish(f"h{tag}_L1_body", MAT["siding"], e, c)
    mb = MB()
    mb.quad([(d0, hd + 0.03, 0), (d1, hd + 0.03, 0), (d1, hd + 0.03, DOOR_H), (d0, hd + 0.03, DOOR_H)], (0, 1, 0))
    mb.finish(f"h{tag}_L1_door", MAT["door"], e, c)
    mb = MB()
    mb.quad([(d0, hd + 0.06, BAND_Z0), (d1, hd + 0.06, BAND_Z0), (d1, hd + 0.06, BAND_Z1), (d0, hd + 0.06, BAND_Z1)], (0, 1, 0))
    mb.quad([(span / 2, yb - 0.04, WIN_Z0), (-span / 2, yb - 0.04, WIN_Z0), (-span / 2, yb - 0.04, WIN_Z1), (span / 2, yb - 0.04, WIN_Z1)], (0, -1, 0))
    mb.finish(f"h{tag}_L1_windows", MAT["window"], e, c)
    mb = MB()
    for x0, x1 in P["carports"]:
        carport_roof(mb, x0, x1, D, 1)
    mb.finish(f"h{tag}_L1_carport", MAT["cproof"], e, c)
    mb = MB()
    for x0, x1 in P["carports"]:
        carport_posts(mb, x0, x1, D)
    mb.finish(f"h{tag}_L1_posts", MAT["post"], e, c)
    beacons(f"h{tag}_L1", W, D, c, e, 1)

    # ---------------- LOD02
    c, e = lods[2]
    mb = MB(); body(mb, W, D, False, None, 2)
    mb.finish(f"h{tag}_L2_body", MAT["siding"], e, c)
    mb = MB()
    mb.quad([(d0, hd + 0.03, 0), (d1, hd + 0.03, 0), (d1, hd + 0.03, DOOR_H), (d0, hd + 0.03, DOOR_H)], (0, 1, 0))
    mb.finish(f"h{tag}_L2_door", MAT["door"], e, c)
    mb = MB()
    for x0, x1 in P["carports"]:
        carport_roof(mb, x0, x1, D, 2)
    mb.finish(f"h{tag}_L2_carport", MAT["cproof"], e, c)
    beacons(f"h{tag}_L2", W, D, c, e, 2)
    return root

roots = {n: build(n, p) for n, p in HANGARS.items()}
# Lay them out as on the ground (2997 west/left seen from the back, 2985 east), 55.1 m apart.
roots["kcxo_hangar_2997"].location = (-27.55, 0, 0)
roots["kcxo_hangar_2985"].location = (27.55, -0.0, 0)

# export preset (copied from the settings used for the other KCXO hangars)
if len(scene.msfs_multi_exporter_settings_presets) == 0:
    p = scene.msfs_multi_exporter_settings_presets.add()
    p.name = "Default"
p = scene.msfs_multi_exporter_settings_presets[0]
for k, v in dict(enable_msfs_extension=True, export_lights=True, export_texture_dir='texture',
                 export_keep_originals=True, use_selection=True, use_visible=False, export_yup=True,
                 export_animations=False, use_unique_id=True, export_copyright='triHead LLC',
                 export_apply=False, export_materials='EXPORT', export_normals=True,
                 export_texcoords=True, generate_texturelib=False).items():
    try:
        setattr(p, k, v)
    except Exception as ex:
        print("preset", k, ex)

os.makedirs(os.path.dirname(BLEND), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("SAVED", BLEND, len(bpy.data.objects))
