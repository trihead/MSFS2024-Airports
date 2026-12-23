# Builds a light, game-ready red obstruction beacon from Payam's
# E:\MSFS2024-Projects\3D Models Objects\beacon.blend (black base + red dome).
#   blender.exe -b "E:\MSFS2024-Projects\3D Models Objects\beacon.blend" --python make_beacon_asset.py
# Output: D:\Airports\Models\kcxo-beacon\kcxo-beacon.blend with meshes
#   kcxo_beacon_lamp     (LOD00/01)   origin = centre of the base bottom, 0.45 m tall
#   kcxo_beacon_lamp_lo  (LOD02)
# material slot 0 = housing (KCXO_BeaconHousing), slot 1 = lens (the target's red emissive beacon material)
import bpy, bmesh, os
from mathutils import Matrix

OUT = r"D:\Airports\Models\kcxo-beacon\kcxo-beacon.blend"
HEIGHT = 0.45

base = bpy.data.objects["Cylinder"]
dome = bpy.data.objects["Cylinder.001"]
for m in list(dome.modifiers):          # solidify only adds an inner shell (hidden in MSFS: opaque lens)
    dome.modifiers.remove(m)

def world_mesh(o):
    me = o.data.copy()
    me.transform(o.matrix_world)
    return me

zmin = min((base.matrix_world @ v.co).z for v in base.data.vertices)
zmax = max((dome.matrix_world @ v.co).z for v in dome.data.vertices)
s = HEIGHT / (zmax - zmin)
T = Matrix.Scale(s, 4) @ Matrix.Translation((0, 0, -zmin))

housing = bpy.data.materials.new("KCXO_BeaconHousing")
housing.use_nodes = True
housing.msfs_material_type = 'msfs_standard'
housing.msfs_base_color_factor = (0.03, 0.03, 0.03, 1.0)
housing.msfs_roughness_factor = 0.6
housing.msfs_metallic_factor = 0.0
lens = bpy.data.materials.new("KCXO_BeaconLens_placeholder")
lens.use_nodes = True
lens.msfs_material_type = 'msfs_standard'
lens.msfs_base_color_factor = (0.6, 0.0, 0.0, 1.0)
lens.msfs_emissive_factor = (1.0, 0.0, 0.0)
lens.msfs_emissive_scale = 30.0
lens.msfs_emissive_day_multiplier = 1.0

def build(name, base_ratio, dome_ratio):
    parts = []
    for src, ratio, slot in ((base, base_ratio, 0), (dome, dome_ratio, 1)):
        me = world_mesh(src)
        me.transform(T)
        ob = bpy.data.objects.new(name + "_tmp", me)
        bpy.context.scene.collection.objects.link(ob)
        dec = ob.modifiers.new("dec", 'DECIMATE')
        dec.ratio = ratio
        dg = bpy.context.evaluated_depsgraph_get()
        me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        bpy.data.objects.remove(ob)
        bm = bmesh.new(); bm.from_mesh(me2)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005 / s * s)
        me2.materials.clear()
        me2.materials.append(housing)
        me2.materials.append(lens)
        for f in bm.faces:
            f.material_index = slot
            f.smooth = True
        bm.to_mesh(me2); bm.free()
        parts.append(me2)
    bm = bmesh.new()
    for me in parts:
        bm.from_mesh(me)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out); bm.free()
    out.materials.append(housing)
    out.materials.append(lens)
    try:
        out.use_auto_smooth = True
        out.auto_smooth_angle = 0.6
    except Exception:
        pass
    ob = bpy.data.objects.new(name, out)
    bpy.context.scene.collection.objects.link(ob)
    return ob

nb, nd = len(base.data.polygons), len(dome.data.polygons)
hi = build("kcxo_beacon_lamp", min(1.0, 260.0 / nb), min(1.0, 380.0 / nd))
lo = build("kcxo_beacon_lamp_lo", min(1.0, 40.0 / nb), min(1.0, 60.0 / nd))
lo.location.x = 1.0

# lens centre height (for the light position)
dz0 = (min((dome.matrix_world @ v.co).z for v in dome.data.vertices) - zmin) * s
lens_mid = (dz0 + HEIGHT) / 2.0
hi["lens_mid"] = lens_mid
for ob in (hi, lo):
    for ca in ob.data.color_attributes:
        for d in ca.data:
            d.color = (1.0, 1.0, 1.0, 1.0)
print("mat idx", {p.material_index for p in hi.data.polygons})
print("BEACON scale %.4f faces hi %d lo %d width %.3f lens_mid %.3f" % (
    s, len(hi.data.polygons), len(lo.data.polygons), hi.dimensions.x, lens_mid))

# keep only the new objects
for o in list(bpy.data.objects):
    if o not in (hi, lo):
        bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.outliner.orphans_purge(do_recursive=True)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT)
