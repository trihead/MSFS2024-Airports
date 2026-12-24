# Exports kcxo_localizer_shelter (3 LODs) to a modelLib folder as a LibraryObject.
#   blender.exe -b kcxo-localizer-shelter.blend --python export_localizer_shelter.py -- <modelLib folder>
import bpy, json, os, sys
from io_scene_gltf2_msfs_2024.io.exp import msfs_export
from io_scene_gltf2_msfs_2024.io.exp.msfs_multi_export import MSFS2024_OT_MultiExportGLTF2 as MX

OUT = sys.argv[sys.argv.index("--") + 1]
NAME = "kcxo_localizer_shelter"
GUID = "{ec9706e9-4ae4-4e01-97d3-4afc3da5f25d}"
MINSIZE = (15, 4, 0)

presets = bpy.context.scene.msfs_multi_exporter_settings_presets
if len(presets) == 0:                    # Blender's startup scene may have no saved preset
    presets.add().name = "Default"
preset = presets[0]
# Same settings as the other KCXO hangars. use_selection keeps each LOD in its own file.
for k, v in dict(enable_msfs_extension=True, export_lights=True, export_texture_dir='texture',
                 export_keep_originals=True, use_selection=True, use_visible=False, export_yup=True,
                 export_animations=False, use_unique_id=True, export_copyright='triHead LLC',
                 export_apply=False, export_materials='EXPORT', export_normals=True,
                 export_texcoords=True, generate_texturelib=False).items():
    setattr(preset, k, v)
msfs_export.Export.msfs_export_settings = preset
for m in bpy.data.materials:             # flush the msfs_* values before the exporter reads them
    m.update_tag()
for c in bpy.data.collections:
    c.hide_viewport = False
for o in bpy.data.objects:
    o.hide_viewport = False
    o.hide_set(False)
bpy.context.view_layer.update()

for li in range(3):
    lod = bpy.data.objects[f"{NAME}_LOD{li:02d}"]
    bpy.ops.object.select_all(action='DESELECT')
    for o in (lod, *lod.children_recursive):
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod
    path = os.path.join(OUT, f"{NAME}_LOD{li:02d}.gltf")
    print("EXPORT", path, MX.export_blender_3_6(None, bpy.context, path, preset))
    g = json.load(open(path, encoding="utf-8"))
    print("  meshes", len(g["meshes"]), "lights", len(g.get("extensions", {}).get("KHR_lights_punctual", {}).get("lights", [])))
    for m in g["materials"]:
        p = m["pbrMetallicRoughness"]
        print("  ", m["name"], p.get("baseColorFactor"), "metal", p.get("metallicFactor"), "rough", p.get("roughnessFactor"),
              m.get("alphaMode"), "tex" if "baseColorTexture" in p else "")
    print("  images", [i.get("uri") for i in g.get("images", [])])

lods = "\n".join(f'\t\t<LOD minSize="{s}" ModelFile="{NAME}_LOD{i:02d}.gltf"/>' for i, s in enumerate(MINSIZE))
with open(os.path.join(OUT, NAME + ".xml"), "w", encoding="utf-8", newline="\r\n") as f:
    f.write(f'<?xml version="1.0" encoding="utf-8"?>\n<ModelInfo guid="{GUID}" version="1.1">\n\t<LODS>\n{lods}\n\t</LODS>\n</ModelInfo>\n')
