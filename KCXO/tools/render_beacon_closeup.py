# Close-up of the red roof beacon on hangar 2985 (front parapet + back gable).
#   blender.exe -b kcxo-hangars-2985-2997.blend --python render_beacon_closeup.py -- <outdir>
import bpy, math, sys, os
from mathutils import Vector
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0]
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
for c in bpy.data.collections:
    if "_LOD01" in c.name or "_LOD02" in c.name:
        c.hide_render = True
for o in bpy.data.objects:
    if o.type == "LIGHT":
        o.data.energy = 0.0
sun = bpy.data.objects.new("prev_sun", bpy.data.lights.new("prev_sun", "SUN"))
sc.collection.objects.link(sun); sun.data.energy = 4.0
sun.rotation_euler = (math.radians(50), 0, math.radians(35))
w = sc.world or bpy.data.worlds.new("World"); sc.world = w; w.use_nodes = True
next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.55, 0.65, 0.8, 1)
try:
    sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 32; sc.eevee.use_bloom = True
except TypeError:
    pass
sc.render.resolution_x, sc.render.resolution_y = 1200, 900
sc.view_settings.view_transform = 'Filmic'
cam = bpy.data.objects.new("prev_cam", bpy.data.cameras.new("prev_cam"))
sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 50
root = bpy.data.objects["kcxo_hangar_2985"].matrix_world.translation
def shot(name, target, eye):
    t = root + Vector(target); cam.location = t + Vector(eye)
    cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, name); bpy.ops.render.render(write_still=True); print("WROTE", sc.render.filepath)
shot("kcxo_hangar_2985_beacon_closeup.png", (0, 17.8, 13.35), (1.6, 2.2, 0.9))
shot("kcxo_hangar_2985_beacon_roof.png", (0, 0, 12.5), (14, 30, 9))
