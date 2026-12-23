# Exports kcxo_hangar_2985 / kcxo_hangar_2997 (3 LODs each) to modelLib as LibraryObjects.
#   blender.exe -b kcxo-hangars-2985-2997.blend --python export_hangars_2985_2997.py
import bpy, os, uuid, json
from io_scene_gltf2_msfs_2024.io.exp import msfs_export
from io_scene_gltf2_msfs_2024.io.exp.msfs_multi_export import MSFS2024_OT_MultiExportGLTF2 as MX

OUT = r"E:\MSFS2024-Projects\MSFS2024-Airports-main\KCXO\PackageSources\modelLib"
MINSIZE = {0: 20, 1: 6, 2: 0}
sc = bpy.context.scene
preset = sc.msfs_multi_exporter_settings_presets[0]
msfs_export.Export.msfs_export_settings = preset

def unhide(lc):
    lc.exclude = False
    lc.hide_viewport = False
    for ch in lc.children:
        unhide(ch)
unhide(bpy.context.view_layer.layer_collection)
for o in bpy.data.objects:
    o.hide_viewport = False
    o.hide_set(False)
    o.hide_select = False

guids = {}
for name in ("kcxo_hangar_2985", "kcxo_hangar_2997"):
    root = bpy.data.objects[name]
    loc, rot = root.location.copy(), root.rotation_euler.copy()
    root.location = (0, 0, 0); root.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    for li in range(3):
        lod = bpy.data.objects[f"{name}_LOD{li:02d}"]
        bpy.ops.object.select_all(action='DESELECT')
        lod.select_set(True)
        for ch in lod.children_recursive:
            ch.select_set(True)
        bpy.context.view_layer.objects.active = lod
        path = os.path.join(OUT, f"{name}_LOD{li:02d}.gltf")
        res = MX.export_blender_3_6(None, bpy.context, path, preset)
        print("EXPORT", path, res, len(bpy.context.selected_objects))
    root.location, root.rotation_euler = loc, rot
    xml = os.path.join(OUT, name + ".xml")
    g = None
    if os.path.exists(xml):      # keep an existing GUID on re-export
        import re
        m = re.search(r'guid="(\{[^}]+\})"', open(xml, encoding="utf-8").read())
        g = m.group(1) if m else None
    g = g or "{" + str(uuid.uuid4()) + "}"
    guids[name] = g
    lods = "\n".join(f'\t\t<LOD minSize="{MINSIZE[i]}" ModelFile="{name}_LOD{i:02d}.gltf"/>' for i in range(3))
    with open(xml, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(f'<?xml version="1.0" encoding="utf-8"?>\n<ModelInfo guid="{g}" version="1.1">\n\t<LODS>\n{lods}\n\t</LODS>\n</ModelInfo>\n')
    print("XML", xml, g)

# leave the file with LOD00 visible only
for lc in bpy.context.view_layer.layer_collection.children:
    for ch in lc.children:
        if ch.name.endswith("_LOD01") or ch.name.endswith("_LOD02"):
            ch.hide_viewport = True
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.wm.save_mainfile()
print("GUIDS", json.dumps(guids))
