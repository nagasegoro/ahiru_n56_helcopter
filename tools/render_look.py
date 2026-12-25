"""形の確認の絵(Cycles)。blender -b -P tools/render_look.py -- <出力フォルダ>"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import helmet_model as hm  # noqa: E402

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
parts = hm.build()
parts["rotor"][0].rotation_euler.z = math.radians(25)
tot = 0
for n, (o, _) in parts.items():
    t = sum(len(p.vertices) - 2 for p in o.data.polygons)
    tot += t
    print("TRI", n, t)
bpy.context.view_layer.update()
pts = [o.matrix_world @ v.co for o, _ in parts.values() for v in o.data.vertices]
print("TRI total", tot, "SIZE", [round(max(p[i] for p in pts) - min(p[i] for p in pts), 3) for i in range(3)], "zmin", round(min(p.z for p in pts), 3))
sc = bpy.context.scene
bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, -0.145))
g = bpy.data.materials.new("g")
g.use_nodes = True
next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.42, 0.45, 0.48, 1)
bpy.context.object.data.materials.append(g)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.62, 0.70, 0.80, 1)
bg.inputs[1].default_value = 0.55
for loc, e, s in (((0.9, 1.1, 1.4), 22, 0.7), ((-1.3, 0.6, 0.7), 9, 0.9), ((0.2, -1.4, 1.0), 12, 0.6)):
    L = bpy.data.lights.new("l", "AREA")
    L.energy, L.size = e, s
    lo = bpy.data.objects.new("l", L)
    lo.location = loc
    lo.rotation_euler = (Vector((0, 0, 0.03)) - lo.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(lo)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 70
sc.render.engine = "CYCLES"
sc.cycles.samples = 20
sc.cycles.transparent_max_bounces = 16
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "Standard"
sc.render.resolution_x, sc.render.resolution_y = 640, 600
T = Vector((0, 0, 0.045))
only = sys.argv[sys.argv.index("--") + 2:]
for n, d in {"front34": (-0.95, 0.85, 0.25), "front": (0, 1.3, 0.12), "side": (-1.3, 0.0, 0.10), "rear34": (-0.8, -0.95, 0.45), "top": (0.02, -0.25, 1.3), "low": (0.6, 1.1, -0.02)}.items():
    if only and n not in only:
        continue
    cam.location = T + Vector(d).normalized() * 1.25
    cam.rotation_euler = (T - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(out / f"{n}.png")
    bpy.ops.render.render(write_still=True)
