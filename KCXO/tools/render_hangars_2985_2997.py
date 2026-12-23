# Renders preview PNGs of the KCXO 2985/2997 hangars (does not save the .blend).
#   blender.exe -b <blend> --python render_hangars_2985_2997.py -- <outdir> [night]
import bpy, math, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else os.path.join(os.path.dirname(bpy.data.filepath), "previews")
NIGHT = len(argv) > 1 and argv[1] == "night"
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene

# show LOD00 only
for c in bpy.data.collections:
    if "_LOD01" in c.name or "_LOD02" in c.name:
        c.hide_render = True

# ground
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, -0.01))
g = bpy.context.object
gm = bpy.data.materials.new("prev_ground"); gm.use_nodes = True
bs = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
bs.inputs["Base Color"].default_value = (0.32, 0.32, 0.3, 1); bs.inputs["Roughness"].default_value = 0.9
g.data.materials.append(gm)

# sun + sky
sun = bpy.data.objects.new("prev_sun", bpy.data.lights.new("prev_sun", "SUN"))
sc.collection.objects.link(sun)
sun.data.energy = 0.05 if NIGHT else 4.0
sun.rotation_euler = (math.radians(50), 0, math.radians(35))
w = sc.world or bpy.data.worlds.new("World"); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.02, 0.025, 0.04, 1) if NIGHT else (0.55, 0.65, 0.8, 1)
bg.inputs[1].default_value = 1.0
for o in bpy.data.objects:
    if o.type == "LIGHT" and o.name.startswith("h"):
        o.data.energy = (3000 if "door" in o.name else 800) if NIGHT else 0.0

for eng in ("BLENDER_EEVEE", "CYCLES"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
if sc.render.engine == "CYCLES":
    sc.cycles.samples = 48
else:
    sc.eevee.taa_render_samples = 32
    try:
        sc.eevee.use_soft_shadows = True
        sc.eevee.use_gtao = True
        sc.eevee.shadow_cascade_size = '4096'
    except Exception:
        pass
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
sc.view_settings.view_transform = 'Filmic'
sc.view_settings.look = 'Medium High Contrast'

cam = bpy.data.objects.new("prev_cam", bpy.data.cameras.new("prev_cam"))
sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 28

def shot(name, eye, target):
    cam.location = eye
    d = Vector(target) - Vector(eye)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("WROTE", sc.render.filepath)

R = {o.name: o.matrix_world.translation.copy() for o in bpy.data.objects if o.name in ("kcxo_hangar_2985", "kcxo_hangar_2997")}
suffix = "_night" if NIGHT else ""
for n, c in R.items():
    shot(n + "_front34" + suffix, c + Vector((-45, 70, 22)), c + Vector((0, 0, 5)))
    shot(n + "_back34" + suffix, c + Vector((45, -75, 20)), c + Vector((0, -10, 4)))
mid = (R["kcxo_hangar_2985"] + R["kcxo_hangar_2997"]) / 2
shot("kcxo_hangars_2985_2997_front" + suffix, mid + Vector((0, 110, 25)), mid + Vector((0, 0, 5)))
shot("kcxo_hangars_2985_2997_back" + suffix, mid + Vector((-20, -115, 28)), mid + Vector((0, -12, 4)))
