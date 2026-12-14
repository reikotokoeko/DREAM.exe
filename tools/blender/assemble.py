"""Сборка .glb из сеток, подготовленных tools/characters/build.py.

    blender -b --python tools/blender/assemble.py -- <данные.npz> <модель.glb>

Узлы для игры: body, head (внутри face, halo, petals, ear_l, ear_r), arm_0/1, leg_0/1.
"""
import sys

import bpy
import numpy as np
from mathutils import Vector

BUDGET = {"face": 2400, "body": 2200, "head": 1400, "petals": 1800, "ear_l": 700, "ear_r": 700,
          "halo": 500, "arm_0": 1500, "arm_1": 1500, "leg_0": 1900, "leg_1": 1900}
UNDER_HEAD = ("face", "halo", "petals", "ear_l", "ear_r")


def to_blender(p):
    return (float(p[0]), float(-p[2]), float(p[1]))


def make(name, v, f, uv, pivot):
    me = bpy.data.meshes.new(name)
    me.from_pydata([to_blender(p - pivot) for p in v], [], [[int(i) for i in face] for face in f])
    layer = me.uv_layers.new(name="UVMap")
    loops = np.array([l.vertex_index for l in me.loops])
    layer.data.foreach_set("uv", uv[loops].astype(np.float32).ravel())
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    # мягко скруглить ступеньки, не уводя силуэт
    smooth = ob.modifiers.new("s", "LAPLACIANSMOOTH")
    smooth.iterations = 2
    smooth.lambda_factor = 0.35
    smooth.lambda_border = 0.0
    smooth.use_volume_preserve = True
    bpy.ops.object.modifier_apply(modifier="s")
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if tris > BUDGET[name]:
        dec = ob.modifiers.new("d", "DECIMATE")
        dec.ratio = BUDGET[name] / tris
        bpy.ops.object.modifier_apply(modifier="d")
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    data = np.load(args[0])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    nodes = sorted({k.split("/")[0] for k in data.files if not k.startswith("pivot/")})
    pivot = lambda n: data["pivot/" + n] if "pivot/" + n in data.files else np.zeros(3)
    head_pivot = pivot("head")
    head = None
    if "head" in nodes:
        head = make("head", data["head/v"], data["head/f"], data["head/uv"], head_pivot)
    else:
        head = bpy.data.objects.new("head", None)
        bpy.context.collection.objects.link(head)
    head.location = to_blender(head_pivot)
    total = 0
    for name in nodes:
        if name == "head":
            continue
        under = name in UNDER_HEAD
        own = pivot(name) if "pivot/" + name in data.files else (head_pivot if under else np.zeros(3))
        ob = make(name, data[name + "/v"], data[name + "/f"], data[name + "/uv"], own)
        if under:
            ob.parent = head
            ob.location = to_blender(own - head_pivot)
        else:
            ob.location = to_blender(own)
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            total += sum(len(p.vertices) - 2 for p in ob.data.polygons)
    bpy.ops.export_scene.gltf(filepath=args[1], export_format="GLB", export_yup=True, export_apply=False, export_normals=False,
                              export_materials="NONE", export_animations=False, export_skins=False, export_morph=False,
                              export_cameras=False, export_lights=False)
    print("MODEL %s: %d треугольников" % (args[1].split("/")[-1], total))


main()
