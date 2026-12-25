"""helmet_model.py の形に、材質・骨・当たり判定を付けて、ahiru_n56_helcopter.yft.xml を書き出す(Blender + Sollumz)。
blender -b -P tools/build_heli.py -- <出力フォルダ>
原点 = ヘルメットの中(頭の中心)。乗っている人の体は、原点の下にぶら下がる。"""
import importlib
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import helmet_model as hm  # noqa: E402
import make_texture as mt  # noqa: E402

OUT = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
NAME = "ahiru_n56_helcopter"
SZ = next(k for k in bpy.context.preferences.addons.keys() if k.endswith("sollumz"))
mod = lambda p: importlib.import_module(SZ + "." + p)  # noqa: E731
SollumType, LODLevel = mod("sollumz_properties").SollumType, mod("lods").LODLevel
bh, dh, colmats = mod("tools.blenderhelper"), mod("tools.drawablehelper"), mod("ybn.collision_materials")
shader_mod, mat_mod = mod("ydr.shader_materials"), mod("ydr.operators.materials")
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

SCALE = 0.88                         # helmet_model.py の形にかける倍率
FEET = -1.74                         # 足の裏の高さ(原点から)
SEAT = (-0.02, 0.005, -0.713)        # 席の骨(実機で測って合わせる)
LODS = {LODLevel.HIGH: 1.0, LODLevel.MEDIUM: 0.35, LODLevel.LOW: 0.12, LODLevel.VERYLOW: 0.035}
SPEC, DIRT = "vehicle_generic_smallspecmap", "vehicle_genericmud_car"
SHADERS = {
    "paint1": ("vehicle_paint1.sps", {"DiffuseSampler": SPEC, "DirtSampler": DIRT, "SpecSampler": "vehicle_generic_alloy_silver_spec"}),
    "paint2": ("vehicle_paint2.sps", {"DiffuseSampler": SPEC, "DirtSampler": DIRT, "SpecSampler": "vehicle_generic_alloy_silver_spec"}),
    "parts": ("vehicle_interior2.sps", {"DiffuseSampler": "helcopter_parts", "SpecSampler": SPEC}),
    "glass": ("vehicle_vehglass.sps", {"DiffuseSampler": "helcopter_glass", "DirtSampler": "vehicle_generic_glassdirt", "SpecSampler": SPEC}),
    "lights": ("vehicle_lightsemissive.sps", {"DiffuseSampler": "helcopter_lights", "DirtSampler": DIRT, "SpecSampler": SPEC}),
    "blur": ("vehicle_blurredrotor.sps", {"DiffuseSampler": "helcopter_rotor", "SpecSampler": "helcopter_rotor"}),
}
MATS = {}
for key, (shader, tex) in SHADERS.items():
    m = shader_mod.create_shader(shader)
    m.name = f"{NAME}_{key}"
    for n in m.node_tree.nodes:
        if hasattr(n, "texture_properties"):
            n.texture_properties.embedded = False
    for sampler, t in tex.items():
        node = m.node_tree.nodes.get(sampler)
        assert node, (shader, sampler)
        img = bpy.data.images.get(t) or bpy.data.images.new(t, 4, 4)
        img.filepath = f"{t}.dds"
        node.image = img
    MATS[key] = m
SPECIAL = {"shell": "paint1", "stripe": "paint2", "glass": "glass", "tail": "lights"}


def to_game(me, names, light=0):
    """形の材質名 → ゲームの材質・UV(色のマスの真ん中)・頂点の色(ライトは透明度 = 番号)。"""
    keys = [SPECIAL.get(n, "parts") for n in names]
    slots = sorted(set(keys))
    old = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("material_index", old)
    starts = np.empty(len(me.polygons), dtype=np.int64)
    totals = starts.copy()
    me.polygons.foreach_get("loop_start", starts)
    me.polygons.foreach_get("loop_total", totals)
    me.materials.clear()
    for k in slots:
        me.materials.append(MATS[k])
    me.polygons.foreach_set("material_index", np.array([slots.index(keys[i]) for i in old], dtype=np.int32))
    cell = {i: ((mt.PARTS[n][0] + 0.5) / 4, 1 - (mt.PARTS[n][1] + 0.5) / 4) if n in mt.PARTS else (0.5, 0.5) for i, n in enumerate(names)}
    uv = np.repeat(np.array([cell[i] for i in old], dtype=np.float32), totals, axis=0)
    set_uv_color(me, uv, light)


def set_uv_color(me, uv, light=0):
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    for i in range(3):
        me.uv_layers.new(name=f"UVMap {i}").data.foreach_set("uv", np.asarray(uv, dtype=np.float32).ravel())
    ca = me.color_attributes.new(name="Color 1", type="BYTE_COLOR", domain="CORNER")
    ca.data.foreach_set("color", np.tile(np.array([1, 1, 0 if light else 1, light / 255 if light else 1], dtype=np.float32), len(me.loops)))
    me.update()


def lods(ob, names, light=0):
    tm = ob.modifiers.new("t", "TRIANGULATE")
    tm.min_vertices = 4
    out = {}
    for lv, r in LODS.items():
        d = None
        if r < 1:
            d = ob.modifiers.new("d", "DECIMATE")
            d.ratio = r
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
        if d:
            ob.modifiers.remove(d)
        me.transform(Matrix.Scale(SCALE, 4) @ Matrix.Translation(ob.location))
        to_game(me, names, light)
        out[lv] = me
    return out


parts = hm.build()
models = [("chassis", lods(*parts["shell"]), "chassis"), ("visor", lods(*parts["visor"]), "chassis"), ("visor_trim", lods(*parts["visor_trim"]), "chassis"),
          ("mast", lods(*parts["mast"]), "chassis"), ("taillight_l", lods(*parts["tail"], light=3), "taillight_l"),
          ("rotor_slow", lods(*parts["rotor"]), "rotor_main_slow")]


def disc(name, r, z, n=40):
    """速く回っているときの、半透明の円盤(両面)。"""
    bm = bmesh.new()
    for s in (1, -1):
        c = bm.verts.new((0, 0, z + s * 0.0004))
        ring = [bm.verts.new((r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z + s * 0.0004)) for k in range(n)]
        for k in range(n):
            bm.faces.new([c, ring[k], ring[(k + 1) % n]][::s])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MATS["blur"])
    co = np.array([me.vertices[loop.vertex_index].co[:2] for loop in me.loops])
    set_uv_color(me, co / (2 * r) + 0.5)
    return me


def cube_mesh(name, boxes, mat):
    bm = bmesh.new()
    for x0, x1, y0, y1, z0, z1 in boxes:
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return me


R, z = hm.ROTOR_R * SCALE, hm.ROTOR_Z * SCALE
models.append(("rotor_fast", disc("rotor_fast", R, z), "rotor_main_fast"))
p = hm.Part("hub_fast")                                     # 速く回っている間も見える、羽根のまん中の玉
p.lathe([(0, -0.010), (0.010, -0.010), (0.0135, -0.006), (0.0135, 0.004), (0.010, 0.011), (0.005, 0.0145), (0, 0.0155)], "metal", Matrix.Translation((0, 0, hm.ROTOR_Z)), n=28)
models.append(("hub_fast", lods(*p.done()), "rotor_main_fast"))
tiny = cube_mesh("rotor_rear", [(-0.002, 0.002, -0.052, -0.048, 0.03, 0.034)], MATS["parts"])     # 後ろの羽根(ヘリに要る骨。殻の中に隠した点)
set_uv_color(tiny, np.full((len(tiny.loops), 2), 0.125))
models.append(("rotor_rear", tiny, "rotor_rear_slow"))

ROT, REAR = (0, 0, z), (0, -0.05, 0.032)
BONES = [
    ("chassis", None, (0, 0, 0), True), ("bodyshell", "chassis", (0, 0, 0), False), ("seat_dside_f", "chassis", SEAT, False),
    ("tail", "chassis", (0, -0.05, 0.03), False), ("rotor_rear", "tail", REAR, True), ("rotor_rear_fast", "rotor_rear", REAR, False), ("rotor_rear_slow", "rotor_rear", REAR, False),
    ("rotor_main", "chassis", ROT, True), ("rotor_main_slow", "rotor_main", ROT, True), ("rotor_main_fast", "rotor_main", ROT, True),
    ("engine", "chassis", (0, 0, 0.16), False), ("petroltank", "chassis", (0, 0, 0.16), False), ("overheat", "chassis", (0, -0.1, 0.12), False), ("exhaust", "chassis", (0, -0.1, 0.12), False),
    ("taillight_l", "chassis", (0, -0.166 * SCALE, -0.085 * SCALE), False), ("chassis_dummy", "chassis", (0, 0, 0), True),
] + [(f"wheel_{n}", "chassis", (x * 0.2, y * 0.2, FEET + 0.09), False) for n, x, y in (("lf", -1, 1), ("rf", 1, 1), ("lr", -1, -1), ("rr", 1, -1))]     # 見えなくても、4 本ないと浮く力が出ない
arm = bpy.data.armatures.new(f"{NAME}.skel")
frag = bh.create_blender_object(SollumType.FRAGMENT, NAME, arm)
bpy.context.view_layer.objects.active = frag
bpy.ops.object.mode_set(mode="EDIT")
for n, parent, pos, _ in BONES:
    b = arm.edit_bones.new(n)
    b.head, b.tail, b.roll = pos, (pos[0], pos[1] + 0.05, pos[2]), 0
    if parent:
        b.parent = arm.edit_bones[parent]
bpy.ops.object.mode_set(mode="OBJECT")
for n, _, _, phys in BONES:
    arm.bones[n].sollumz_use_physics = phys
    dh.set_recommended_bone_properties(arm.bones[n])
draw = bh.create_empty_object(SollumType.DRAWABLE, f"{NAME}.mesh")
comp = bh.create_empty_object(SollumType.BOUND_COMPOSITE, f"{NAME}.col")
draw.parent = comp.parent = frag

for n, ms, bone in models:
    ms = ms if isinstance(ms, dict) else {lv: ms for lv in LODS}
    ob = bh.create_blender_object(SollumType.DRAWABLE_MODEL, n, ms[LODLevel.HIGH])
    for lv, me in ms.items():
        ob.sz_lods.get_lod(lv).mesh = me
    ob.parent = draw
    for m in ms[LODLevel.HIGH].materials:
        mat_mod.post_create_shader_update_object(ob, m)
    for lv in ms:
        ob.sz_lods.active_lod_level = lv
        ob.vertex_groups.clear()
        ob.vertex_groups.new(name=bone).add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    ob.sz_lods.active_lod_level = LODLevel.HIGH
    bh.add_armature_modifier(ob, frag)
    print("TRI", n, len(ms[LODLevel.HIGH].polygons))

POS = {n: Vector(q) for n, _, q, _ in BONES}
IDX = {m.name: i for i, m in enumerate(colmats.collisionmats)}
CM = colmats.create_collision_material_from_index(IDX["CAR_METAL"])


def bound(bone, boxes, mass, kind=SollumType.BOUND_GEOMETRY):
    me = cube_mesh(bone + ".col", boxes, CM)
    me.transform(Matrix.Translation(-POS[bone]))
    ob = bh.create_blender_object(kind, bone + ".col", me)
    ob.parent = comp
    bh.add_child_of_bone_constraint(ob, frag, bone)
    ob.child_properties.mass = mass


bound("chassis", [(-0.13, 0.13, -0.15, 0.15, -0.13, 0.15), (-0.20, 0.20, -0.14, 0.14, -1.45, -0.20), (-0.28, 0.28, -0.28, 0.28, FEET, FEET + 0.10)], 200.0)
bound("rotor_main", [(-0.02, 0.02, -0.02, 0.02, z - 0.03, z + 0.02)], 4.0)
bound("rotor_main_slow", [(-R, R, -0.02, 0.02, z - 0.01, z + 0.01)], 1.0)
bound("rotor_main_fast", [(-R, R, -0.02, 0.02, z - 0.01, z + 0.01)], 1.0)
bound("rotor_rear", [(-0.01, 0.01, -0.06, -0.04, 0.022, 0.042)], 1.0)
bound("chassis_dummy", [(-0.28, 0.28, -0.28, 0.28, FEET, 0.17)], 300.0, SollumType.BOUND_BOX)

bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f"{NAME}.blend"))
es = bpy.context.preferences.addons[SZ].preferences.export_settings
es.target_versions, es.target_formats, es.limit_to_selected, es.exclude_skeleton = {"GEN8"}, {"CWXML"}, True, False
bpy.ops.object.select_all(action="DESELECT")
frag.select_set(True)
bpy.context.view_layer.objects.active = frag
print("EXPORT", bpy.ops.sollumz.export_assets(directory=str(OUT)))
