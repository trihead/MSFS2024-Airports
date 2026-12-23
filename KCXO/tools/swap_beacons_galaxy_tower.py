# Replaces the red globe beacons with Payam's beacon (kcxo-beacon.blend) in the Galaxy and tower blends.
#   blender.exe -b OfficeGalaxyFBO-msfs.blend --python swap_beacons_galaxy_tower.py -- galaxy
#   blender.exe -b kcxo-tower.blend           --python swap_beacons_galaxy_tower.py -- tower
# Saves the .blend. Then exports the beacon mesh alone to <tmp>\beacon_<mode>.gltf (for glTF splicing).
import bpy, bmesh, sys, os, json
from mathutils import Vector

ASSET = r"D:\Airports\Models\kcxo-beacon\kcxo-beacon.blend"
LENS_MID = 0.288
argv = sys.argv[sys.argv.index("--") + 1:]
MODE, TMP = argv[0], argv[1]
LENS = {"galaxy": "kcxo_beacon_red", "tower": "KCXO_Beacon"}[MODE]

with bpy.data.libraries.load(ASSET, link=False) as (src, dst):
    dst.meshes = ["kcxo_beacon_lamp"]
me = dst.meshes[0]
me.name = "kcxo_beacon_lamp"
for ca in me.color_attributes:
    for d in ca.data:
        d.color = (1, 1, 1, 1)
hous = bpy.data.materials.get("kcxo_beacon_housing") or bpy.data.materials.new("kcxo_beacon_housing")
hous.use_nodes = True
hous.msfs_material_type = 'msfs_standard'
hous.msfs_base_color_factor = (0.03, 0.03, 0.03, 1.0)
hous.msfs_roughness_factor = 0.6
hous.msfs_metallic_factor = 0.0
me.materials[0] = hous
me.materials[1] = bpy.data.materials[LENS]
info = {}

if MODE == "galaxy":
    for lamp, light in (("gx_bcnlamp_1", "gx_bcn_1"), ("gx_bcnlamp_2", "gx_bcn_2"),
                        ("of_bcnlamp_1", "of_bcn_1"), ("of_bcnlamp_2", "of_bcn_2")):
        o = bpy.data.objects[lamp]; l = bpy.data.objects[light]
        old = o.data
        o.data = me
        o.location.z -= 0.4                    # old globe: r 0.4 around its origin -> base sits where the globe bottom was
        l.location = (o.location.x, o.location.y, o.location.z + LENS_MID)
        if old.users == 0:
            bpy.data.meshes.remove(old)
        info[lamp] = [o.location.z, l.location.z]
else:
    tw = bpy.data.objects["kcxo_tower_LOD00"]
    slot = [i for i, m in enumerate(tw.data.materials) if m and m.name == LENS][0]
    bm = bmesh.new(); bm.from_mesh(tw.data)
    fs = [f for f in bm.faces if f.material_index == slot]
    vs = {v for f in fs for v in f.verts}
    zmin = min(v.co.z for v in vs); cx = sum(v.co.x for v in vs) / len(vs); cy = sum(v.co.y for v in vs) / len(vs)
    info["old_beacon_faces"] = len(fs); info["old_bounds_z"] = [zmin, max(v.co.z for v in vs)]
    bmesh.ops.delete(bm, geom=fs, context='FACES_ONLY')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(tw.data); bm.free()
    o = bpy.data.objects.new("kcxo_tower_bcnlamp", me)
    for c in tw.users_collection:
        c.objects.link(o)
    o.parent = tw
    o.location = (cx, cy, zmin)
    l = bpy.data.objects["kcxo_tower_bcn"]
    l.location = (cx, cy, zmin + LENS_MID)
    info["new"] = [cx, cy, zmin, zmin + LENS_MID]
print("SWAP", json.dumps(info))
bpy.ops.wm.save_mainfile()
print("SAVED", bpy.data.filepath)

# temp export of the beacon mesh alone (origin = base bottom), for splicing into the Galaxy glTFs
if MODE == "galaxy":
    from io_scene_gltf2_msfs_2024.io.exp import msfs_export
    from io_scene_gltf2_msfs_2024.io.exp.msfs_multi_export import MSFS2024_OT_MultiExportGLTF2 as MX
    preset = bpy.context.scene.msfs_multi_exporter_settings_presets[0]
    msfs_export.Export.msfs_export_settings = preset
    t = bpy.data.objects.new("kcxo_beacon_splice", me)
    bpy.context.scene.collection.objects.link(t)
    bpy.ops.object.select_all(action='DESELECT')
    t.select_set(True); bpy.context.view_layer.objects.active = t
    os.makedirs(TMP, exist_ok=True)
    print("TMPEXPORT", MX.export_blender_3_6(None, bpy.context, os.path.join(TMP, "beacon_galaxy.gltf"), preset))
