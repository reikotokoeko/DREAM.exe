"""Модели пяти друзей по листу персонажей. Запуск из корня проекта:

    blender -b --python tools/blender/build_characters.py            # все
    blender -b --python tools/blender/build_characters.py -- kroll   # один

Результат: assets/models/<id>.glb. Цвета лежат в вершинах (один материал на часть).

Координаты здесь игровые: X вправо, Y вверх, Z вперёд (лицом к камере).
Силуэты перенесены с листа персонажей: точки заданы в пикселях увеличенных
вырезок листа (см. Sheet), поэтому пропорции совпадают с рисунком.

Узлы, которые ждёт игра (scripts/world/character.gd):
  body, head, arm_0, arm_1, leg_0, leg_1,
  head/face_calm|face_sly|face_sad|face_dark, head/halo, head/petals, head/ear_l, head/ear_r
Имена с _glow и _lit получают в игре светящийся материал.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "models"
V = Vector


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


# ---------------------------------------------------------------- цвета
INK = rgb("170d1f")
BLACK = rgb("1d1126")
WHITE = rgb("f4eef4")
GLOVE_SHADE = rgb("cbbcd2")
RED = rgb("d5162f")
RED_D = rgb("8e0b24")
GOLD = rgb("f2b63c")


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def stains(base, spot, amount=0.55, f=17.0):
    """Пятна краски, как на 3D-референсе."""
    def color(p):
        k = math.sin(p.x * f + p.y * f * 0.6) + math.sin(p.y * f * 1.3 - p.z * f * 1.9 + p.x * f * 0.4)
        return spot if k > 2.0 - amount * 2.0 else base
    return color


# ---------------------------------------------------------------- сетка
class Part:
    """Копит вершины с цветами; в конце превращается в один объект Blender."""

    def __init__(self):
        self.v, self.f, self.c = [], [], []

    def add(self, verts, faces, color):
        n = len(self.v)
        for p in verts:
            self.v.append(V(p))
            self.c.append(color(V(p)) if callable(color) else color)
        for face in faces:
            self.f.append([n + i for i in face])

    # --- примитивы ---
    def ellipsoid(self, c, r, color, roll=0.0, seg=20, rings=12, yaw=0.0):
        m = Matrix.Rotation(yaw, 3, "Y") @ Matrix.Rotation(roll, 3, "Z")
        verts = [V(c) + m @ V((0, -r[1], 0))]
        for i in range(1, rings):
            v = math.pi * i / rings - math.pi / 2
            for j in range(seg):
                a = math.tau * j / seg
                d = V((math.cos(v) * math.sin(a) * r[0], math.sin(v) * r[1], math.cos(v) * math.cos(a) * r[2]))
                verts.append(V(c) + m @ d)
        verts.append(V(c) + m @ V((0, r[1], 0)))
        faces = []
        for j in range(seg):
            faces.append((0, 1 + (j + 1) % seg, 1 + j))
        for i in range(rings - 2):
            a, b = 1 + i * seg, 1 + (i + 1) * seg
            for j in range(seg):
                faces.append((a + j, a + (j + 1) % seg, b + (j + 1) % seg, b + j))
        last = len(verts) - 1
        a = 1 + (rings - 2) * seg
        for j in range(seg):
            faces.append((a + j, a + (j + 1) % seg, last))
        self.add(verts, faces, color)

    def tube(self, pts, radii, color, sides=12, smooth=6, caps=True, squash=1.0, wave=0.0, waves=7, hem=0.0, inner=None):
        """Труба по сглаженной ломаной. radii — по радиусу на точку.
        wave/hem — волнистый нижний край (раструбы, штанины); inner — цвет изнанки раструба."""
        path, rad = spline(pts, radii, smooth)
        n = len(path)
        tang = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
        side = tang[0].cross(V((0, 0, 1)))
        if side.length < 1e-4:
            side = tang[0].cross(V((1, 0, 0)))
        side.normalize()
        frames = []
        for t in tang:
            side = (side - t * side.dot(t)).normalized()
            frames.append((side.copy(), t.cross(side).normalized()))

        def ring(i, scale=1.0, shift=0.0):
            x, z = frames[i]
            k = i / (n - 1)
            out = []
            for j in range(sides):
                a = math.tau * j / sides
                w = math.cos(a * waves)
                edge = max(0.0, (k - 0.75) / 0.25)
                r = rad[i] * scale * (1.0 + wave * edge * w)
                d = x * math.cos(a) * r + z * math.sin(a) * r * squash
                out.append(path[i] + d + tang[i] * (shift + hem * edge * edge * max(0.0, w)))
            return out

        verts = []
        for i in range(n):
            verts += ring(i)
        faces = []
        for i in range(n - 1):
            a, b = i * sides, (i + 1) * sides
            for j in range(sides):
                faces.append((a + j, a + (j + 1) % sides, b + (j + 1) % sides, b + j))
        if caps and inner is None:
            faces.append(tuple(reversed(range(sides))))
            faces.append(tuple(range((n - 1) * sides, n * sides)))
        self.add(verts, faces, color)
        if inner is not None:
            back = max(1, int(n * 0.55))
            verts = []
            idx = list(range(n - 1, back - 1, -1))
            for i in idx:
                verts += ring(i, 0.96)
            faces = []
            for k in range(len(idx) - 1):
                a, b = k * sides, (k + 1) * sides
                for j in range(sides):
                    faces.append((a + j, b + j, b + (j + 1) % sides, a + (j + 1) % sides))
            faces.append(tuple(reversed(range((len(idx) - 1) * sides, len(idx) * sides))))
            self.add(verts, faces, inner)

    def torus(self, c, radius, thick, color, tilt=0.0, roll=0.0, seg=36, sides=8):
        m = Matrix.Rotation(roll, 3, "Z") @ Matrix.Rotation(tilt, 3, "X")
        verts = []
        for i in range(seg):
            a = math.tau * i / seg
            centre = V((math.cos(a) * radius, 0, math.sin(a) * radius))
            radial = centre.normalized()
            for j in range(sides):
                b = math.tau * j / sides
                verts.append(V(c) + m @ (centre + radial * math.cos(b) * thick + V((0, math.sin(b) * thick, 0))))
        faces = []
        for i in range(seg):
            a, b = i * sides, ((i + 1) % seg) * sides
            for j in range(sides):
                faces.append((a + j, a + (j + 1) % sides, b + (j + 1) % sides, b + j))
        self.add(verts, faces, color)

    def slab(self, outline, depth, color, z=0.0, bevel=0.02, side_color=None):
        """Выпуклая пластина из 2D-контура (x, y) с фаской; контур против часовой стрелки."""
        cx = sum(p[0] for p in outline) / len(outline)
        cy = sum(p[1] for p in outline) / len(outline)
        n = len(outline)

        def loop(inset, zz):
            out = []
            for x, y in outline:
                d = math.hypot(x - cx, y - cy)
                k = max(0.0, 1.0 - inset / max(d, 1e-4))
                out.append(V((cx + (x - cx) * k, cy + (y - cy) * k, zz)))
            return out

        h = depth / 2
        loops = [loop(bevel, z + h), loop(0.0, z + h - bevel), loop(0.0, z - h + bevel), loop(bevel, z - h)]
        verts = [p for lp in loops for p in lp]
        faces = []
        for i in range(3):
            a, b = i * n, (i + 1) * n
            for j in range(n):
                faces.append((a + j, b + j, b + (j + 1) % n, a + (j + 1) % n))
        self.add(verts, faces, side_color or color)
        self.add(loops[0] + [V((cx, cy, z + h))], [(j, (j + 1) % n, n) for j in range(n)], color)
        self.add(loops[3] + [V((cx, cy, z - h))], [((j + 1) % n, j, n) for j in range(n)], color)

    def patch(self, surf, outline, color, lift=0.004, rings=5):
        """Заплатка/деталь лица: контур (x, y) натягивается на поверхность surf(x, y, lift)."""
        cx = sum(p[0] for p in outline) / len(outline)
        cy = sum(p[1] for p in outline) / len(outline)
        dense = []
        for i, a in enumerate(outline):
            b = outline[(i + 1) % len(outline)]
            steps = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.03))
            for s in range(steps):
                dense.append((a[0] + (b[0] - a[0]) * s / steps, a[1] + (b[1] - a[1]) * s / steps))
        n = len(dense)
        verts = [surf(cx, cy, lift)]
        for r in range(1, rings + 1):
            k = r / rings
            verts += [surf(cx + (x - cx) * k, cy + (y - cy) * k, lift) for x, y in dense]
        area = sum(dense[i][0] * dense[(i + 1) % n][1] - dense[(i + 1) % n][0] * dense[i][1] for i in range(n))
        faces = []
        for j in range(n):
            faces.append((0, 1 + j, 1 + (j + 1) % n))
        for r in range(rings - 1):
            a, b = 1 + r * n, 1 + (r + 1) * n
            for j in range(n):
                faces.append((a + j, b + j, b + (j + 1) % n, a + (j + 1) % n))
        if area < 0:
            faces = [tuple(reversed(f)) for f in faces]
        self.add(verts, faces, color)

    def stroke(self, surf, pts, width, color, lift=0.008, taper=0.6):
        """Линия по поверхности (рот, брови, ресницы)."""
        path = [surf(x, y, lift) for x, y in pts]
        radii = [width] * len(path)
        radii[0] = radii[-1] = width * taper
        self.tube(path, radii, color, sides=8, smooth=8)


def spline(pts, radii, steps):
    pts = [V(p) for p in pts]
    if len(pts) == 2 or steps <= 1:
        steps = max(steps, 1)
    path, rad = [], []
    for i in range(len(pts) - 1):
        p0 = pts[max(i - 1, 0)]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        for s in range(steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            p = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            path.append(p)
            rad.append(radii[i] + (radii[i + 1] - radii[i]) * t)
    path.append(pts[-1])
    rad.append(radii[-1])
    return path, rad


def ellipse(cx, cy, rx, ry, n=24, a0=0.0, a1=math.tau, roll=0.0):
    out = []
    full = a1 - a0 >= math.tau - 1e-3
    for i in range(n if full else n + 1):
        a = a0 + (a1 - a0) * i / n
        x, y = math.cos(a) * rx, math.sin(a) * ry
        out.append((cx + x * math.cos(roll) - y * math.sin(roll), cy + x * math.sin(roll) + y * math.cos(roll)))
    return out


def arc(cx, cy, rx, ry, a0, a1, n=8):
    return [(cx + math.cos(a0 + (a1 - a0) * i / n) * rx, cy + math.sin(a0 + (a1 - a0) * i / n) * ry) for i in range(n + 1)]


def sphere_surf(c, r):
    c = V(c)

    def f(x, y, lift=0.0):
        dx, dy = x, y
        d = math.hypot(dx, dy)
        if d > r * 0.985:
            dx, dy = dx * r * 0.985 / d, dy * r * 0.985 / d
        p = V((dx, dy, math.sqrt(max(r * r - dx * dx - dy * dy, 0.0))))
        return c + p * ((r + lift) / r)

    return f


def plane_surf(c):
    c = V(c)
    return lambda x, y, lift=0.0: c + V((x, y, lift))


class Sheet:
    """Перевод пикселей вырезки листа в метры."""

    def __init__(self, cx, feet, top, height):
        self.cx, self.feet, self.k = cx, feet, height / (feet - top)

    def __call__(self, px, py, z=0.0):
        return V(((px - self.cx) * self.k, (self.feet - py) * self.k, z))

    def d(self, px):
        return px * self.k


# ---------------------------------------------------------------- объекты
def material():
    m = bpy.data.materials.get("vc")
    if m is None:
        m = bpy.data.materials.new("vc")
        m.use_nodes = True
        nt = m.node_tree
        attr = nt.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Col"
        bsdf = nt.nodes["Principled BSDF"]
        nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.6
    return m


def to_blender(p):
    return (p.x, -p.z, p.y)


def make_object(name, part, pivot, parent, smooth_angle=50.0):
    pivot = V(pivot)
    me = bpy.data.meshes.new(name)
    me.from_pydata([to_blender(p - pivot) for p in part.v], [], part.f)
    me.validate()
    colors = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for i, c in enumerate(part.c):
        colors.data[i].color = (*c, 1.0)
    bm = bmesh.new()
    bm.from_mesh(me)
    for face in bm.faces:
        face.smooth = True
    limit = math.radians(smooth_angle)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > limit:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material())
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    if parent:
        ob.parent = parent[0]
        ob.location = to_blender(pivot - parent[1])
    else:
        ob.location = to_blender(pivot)
    return (ob, pivot)


def fused(part, color, voxel=0.011, keep=900):
    """Склеивает набор примитивов в одну гладкую «пластилиновую» форму (voxel remesh)."""
    me = bpy.data.meshes.new("tmp")
    me.from_pydata([tuple(p) for p in part.v], [], part.f)
    ob = bpy.data.objects.new("tmp", me)
    bpy.context.collection.objects.link(ob)
    mod = ob.modifiers.new("remesh", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = voxel
    sm = ob.modifiers.new("smooth", "SMOOTH")
    sm.factor = 0.6
    sm.iterations = 4
    deps = bpy.context.evaluated_depsgraph_get()
    remeshed = bpy.data.meshes.new_from_object(ob.evaluated_get(deps))
    tris = sum(len(p.vertices) - 2 for p in remeshed.polygons)
    ob.modifiers.clear()
    ob.data = remeshed
    if tris > keep:
        dec = ob.modifiers.new("dec", "DECIMATE")
        dec.ratio = keep / tris
    deps = bpy.context.evaluated_depsgraph_get()
    final = bpy.data.meshes.new_from_object(ob.evaluated_get(deps))
    out = Part()
    out.add([v.co.copy() for v in final.vertices], [list(p.vertices) for p in final.polygons], color)
    bpy.data.objects.remove(ob)
    return out


def merge(into, other):
    into.add(other.v, other.f, WHITE)
    into.c[-len(other.v):] = other.c


# ---------------------------------------------------------------- общие детали
def glove(part, wrist, side, color=WHITE, size=1.0, cuff=True, slim=False):
    """Мультяшная кисть: пухлая ладонь, четыре изогнутых пальца вниз, большой палец к телу."""
    w = V(wrist)
    s = size
    p = Part()
    palm = w + V((side * 0.012, -0.085, 0.0)) * s
    p.ellipsoid(palm, (0.068 * s, 0.085 * s, 0.047 * s), color, roll=side * 0.2)
    fr = (0.0215 if slim else 0.027) * s
    for i in range(3):
        x = (i - 1) * 0.047 * s
        base = palm + V((x, -0.045 * s, 0.004))
        mid = base + V((x * 0.45 + side * 0.012 * s, -0.075 * s, 0.012 * s))
        tip = mid + V((x * 0.1 - side * 0.006 * s, -(0.055 + (0.012 if i == 1 else 0)) * s * (1.25 if slim else 1.0), 0.034 * s))
        p.tube([base, mid, tip], [fr * 1.12, fr, fr * 0.9], color, sides=10, smooth=4)
        p.ellipsoid(tip, (fr * 0.95,) * 3, color, seg=10, rings=6)
    t0 = palm + V((-side * 0.045, 0.02, 0.01)) * s
    t1 = t0 + V((-side * 0.055, -0.035, 0.02)) * s
    t2 = t1 + V((-side * 0.01, -0.052, 0.018)) * s
    p.tube([t0, t1, t2], [fr * 1.25, fr, fr * 0.85], color, sides=10, smooth=4)
    p.ellipsoid(t2, (fr * 0.9,) * 3, color, seg=10, rings=6)
    merge(part, fused(p, color, 0.008 * s, 900))
    if cuff:
        part.torus(w + V((0, -0.005, 0)), 0.05 * s, 0.026 * s, color, roll=side * 0.2, seg=24)
    for i in range(3):  # строчки на тыльной стороне
        x = (i - 1) * 0.022 * s
        part.tube([palm + V((x, 0.035 * s, 0.046 * s)), palm + V((x - side * 0.006, -0.006 * s, 0.049 * s))], [0.0045 * s] * 2, GLOVE_SHADE, sides=6, smooth=1)


def bow(part, c, width, height, color, knot=None, z_depth=0.055, tails=False):
    """Пышный бант: два лепестка-крыла с заломом и узелок."""
    c = V(c)
    for side in (-1, 1):
        p = Part()
        p.ellipsoid(c + V((side * width * 0.29, height * 0.12, 0)), (width * 0.23, height * 0.3, z_depth), color, roll=side * 0.5)
        p.ellipsoid(c + V((side * width * 0.29, -height * 0.12, 0)), (width * 0.23, height * 0.3, z_depth), color, roll=-side * 0.5)
        p.tube([c, c + V((side * width * 0.3, 0, 0))], [height * 0.11, height * 0.3], color, sides=10, smooth=1)
        merge(part, fused(p, color, 0.012, 420))
        dark = mix(color, INK, 0.3)
        for dy in (-1, 1):
            part.tube([c + V((side * width * 0.07, dy * height * 0.04, z_depth * 0.95)), c + V((side * width * 0.26, dy * height * 0.15, z_depth * 1.05))],
                      [0.008, 0.002], dark, sides=6, smooth=1)
    part.ellipsoid(c + V((0, 0, z_depth * 0.35)), (width * 0.1, height * 0.19, z_depth), knot or color, seg=14, rings=8)
    if tails:
        for side in (-1, 1):
            part.tube([c, c + V((side * width * 0.16, -height * 0.55, 0.02)), c + V((side * width * 0.22, -height * 0.95, 0.0))],
                      [0.018, 0.03, 0.008], color, sides=8, squash=0.4)


def shoe(part, c, rx, ry, rz, color, sole, yaw=0.0):
    """Крупный круглый ботинок с подошвой; носок смотрит вперёд и чуть наружу."""
    c = V(c)
    m = Matrix.Rotation(yaw, 3, "Y")
    p = Part()
    p.ellipsoid(c + m @ V((0, ry * 0.05, rz * 0.3)), (rx, ry * 0.88, rz), color, yaw=yaw)
    p.ellipsoid(c + m @ V((0, ry * 0.3, -rz * 0.2)), (rx * 0.72, ry * 0.9, rz * 0.62), color, yaw=yaw)
    merge(part, fused(p, color, 0.012, 700))
    part.ellipsoid(c + m @ V((0, -ry * 0.62, rz * 0.3)), (rx * 1.07, ry * 0.36, rz * 1.05), sole, yaw=yaw, seg=24, rings=8)


def top_hat(part, base, roll, s=1.0):
    base = V(base)
    m = Matrix.Rotation(roll, 3, "Z")
    at = lambda x, y, z=0.0: base + m @ V((x, y, z)) * s
    # поля с загнутыми краями
    part.ellipsoid(at(0, 0), (0.25 * s, 0.022 * s, 0.22 * s), BLACK, roll=roll, seg=32, rings=8)
    part.torus(at(0, 0.008), 0.232 * s, 0.016 * s, BLACK, roll=roll)
    part.tube([at(0, 0.005), at(0, 0.13), at(0, 0.30)], [0.146 * s, 0.14 * s, 0.163 * s], BLACK, sides=28, smooth=3)
    part.tube([at(0, 0.02), at(0, 0.09)], [0.153 * s, 0.151 * s], RED, sides=28, smooth=1, caps=False)
    part.ellipsoid(at(0, 0.30), (0.163 * s, 0.012 * s, 0.163 * s), mix(BLACK, WHITE, 0.08), roll=roll, seg=28, rings=6)


# ================================================================ Мистер Фэйс
def build_face(root):
    s = Sheet(222, 1096, 75, 2.55)
    body, arms, legs = Part(), [Part(), Part()], [Part(), Part()]
    hip = s(232, 556)
    # тонкий торс с суставом-узлом
    body.tube([s(232, 560), s(228, 420), s(224, 292)], [0.04, 0.034, 0.028], BLACK)
    body.ellipsoid(s(232, 550), (0.075, 0.09, 0.062), BLACK)
    body.torus(s(232, 520), 0.035, 0.014, INK)
    bow(body, s(222, 345, 0.075), s.d(128), s.d(98), RED, knot=RED_D)
    for i, side in enumerate((-1, 1)):
        px = lambda x: 226 + (x - 226) * side * -1 if side > 0 else x
        shoulder, elbow, wrist = s(px(214), 372), s(px(150), 496), s(px(106), 636)
        if side > 0:
            shoulder, elbow, wrist = s(246, 372), s(315, 498), s(362, 636)
        arms[i].tube([shoulder, elbow], [0.031, 0.029], BLACK, smooth=2)
        arms[i].ellipsoid(elbow, (0.04, 0.047, 0.04), BLACK, seg=14, rings=8)
        arms[i].tube([elbow, wrist], [0.029, 0.033], BLACK, smooth=2)
        glove(arms[i], wrist, side, size=1.22)
        h, k, a = (s(214, 560), s(180, 790), s(140, 995)) if side < 0 else (s(250, 560), s(300, 790), s(352, 995))
        legs[i].tube([h, k], [0.04, 0.032], BLACK, smooth=2)
        legs[i].ellipsoid(k, (0.044, 0.052, 0.044), BLACK, seg=14, rings=8)
        legs[i].tube([k, a], [0.032, 0.042], BLACK, smooth=2)
        legs[i].torus(a, 0.062, 0.033, RED_D, roll=side * 0.2)
        shoe(legs[i], s(108 if side < 0 else 398, 1060, 0.02), s.d(68), s.d(40), 0.19, RED, INK, yaw=side * 0.5)
    make_object("body", body, hip, root)
    for i, side in enumerate((-1, 1)):
        make_object("arm_%d" % i, arms[i], s(214 if side < 0 else 246, 372), root)
        make_object("leg_%d" % i, legs[i], s(214 if side < 0 else 250, 560), root)

    # голова крупнее, чем на листе, чтобы лицо читалось на телефоне
    c = s(226, 212)
    r = 0.245
    hp = Part()
    hp.ellipsoid(c, (r, r, r * 0.96), WHITE, seg=40, rings=26)
    hp.tube([s(224, 295), c + V((0, -r * 0.8, 0))], [0.026, 0.026], BLACK)
    top_hat(hp, c + V((-0.07, r * 0.89, -0.01)), 0.33, 1.02)
    head = make_object("head", hp, c, root)
    f = sphere_surf(c, r)

    def face(name, part):
        make_object(name, part, c, head)

    p = Part()  # обычное лицо: высокие дуги-глаза и широкая улыбка
    for side in (-1, 1):
        x = side * 0.083
        outer = arc(x, -0.012, 0.062, 0.118, math.radians(0), math.radians(180), 12)
        inner = arc(x, -0.012, 0.022, 0.066, math.radians(180), math.radians(0), 8)
        p.patch(f, outer + inner, INK)
        p.stroke(f, [(x + side * 0.05, -0.006), (x + side * 0.092, -0.028)], 0.011, INK)
    p.stroke(f, arc(0, -0.022, 0.135, 0.095, math.radians(205), math.radians(335), 12), 0.014, INK)
    p.stroke(f, [(-0.138, -0.052), (-0.112, -0.068)], 0.01, INK)
    p.stroke(f, [(0.138, -0.052), (0.112, -0.068)], 0.01, INK)
    face("face_calm", p)

    p = Part()  # хитрое: косые тёмные глаза, ухмылка
    for side in (-1, 1):
        p.patch(f, [(side * 0.022, 0.012), (side * 0.165, 0.085), (side * 0.158, 0.018), (side * 0.1, -0.012), (side * 0.04, -0.008)], INK)
        p.patch(f, ellipse(side * 0.085, 0.012, 0.017, 0.011), WHITE, lift=0.008, rings=2)
    p.stroke(f, [(-0.12, -0.075), (-0.05, -0.108), (0.04, -0.11), (0.14, -0.055)], 0.012, INK)
    face("face_sly", p)

    p = Part()  # грустное: провалы глаз с потёками, уголки вниз
    for side in (-1, 1):
        x = side * 0.082
        p.patch(f, [(x - side * 0.05, 0.085), (x - side * 0.008, 0.07), (x + side * 0.072, 0.012), (x + side * 0.06, -0.038), (x, -0.05), (x - side * 0.05, -0.02)], INK)
        for dx, length in ((-0.028, 0.07), (0.006, 0.115), (0.036, 0.05)):
            p.stroke(f, [(x + dx, -0.035), (x + dx * 1.1, -0.035 - length)], 0.009, INK, taper=0.35)
    p.stroke(f, arc(0, -0.17, 0.062, 0.05, math.radians(30), math.radians(150), 8), 0.012, INK)
    face("face_sad", p)

    p = Part()  # искажённое: пустые чёрные дуги с потёками и слишком широкая улыбка
    for side in (-1, 1):
        x = side * 0.085
        p.patch(f, arc(x, -0.005, 0.075, 0.13, 0, math.pi, 12) + [(x - 0.06, -0.035), (x, -0.052), (x + 0.06, -0.035)], INK)
        for dx, length in ((-0.04, 0.09), (-0.008, 0.15), (0.03, 0.065), (0.055, 0.04)):
            p.stroke(f, [(x + dx, -0.03), (x + dx, -0.03 - length)], 0.01, INK, taper=0.3)
    top = arc(0, -0.035, 0.175, 0.06, math.radians(195), math.radians(345), 14)
    low = arc(0, -0.035, 0.175, 0.165, math.radians(345), math.radians(195), 14)
    p.patch(f, top + low[1:-1], INK)
    for i in range(1, len(top) - 1, 2):
        x, y = top[i]
        p.patch(f, [(x - 0.014, y - 0.001), (x, y - 0.042), (x + 0.014, y - 0.001)], WHITE, lift=0.009, rings=2)
    face("face_dark", p)
    g = Part()
    for side in (-1, 1):
        g.ellipsoid(f(side * 0.085, 0.04, 0.012), (0.012, 0.012, 0.008), RED)
    make_object("red_glow", g, c, (bpy.data.objects["face_dark"], c))


# ================================================================ Визор
def build_visor(root):
    s = Sheet(215, 1100, 120, 2.5)
    case, case_d, screen = rgb("8d58b0"), rgb("5e3580"), rgb("f3e6f6")
    pale, pale_d = rgb("e6cdea"), rgb("b791c6")
    dress, lace = rgb("2c1438"), rgb("e9d8ee")
    purple_hand = rgb("6d4488")
    body, arms, legs = Part(), [Part(), Part()], [Part(), Part()]
    hip = s(225, 610)
    # шея-антенна
    body.tube([s(214, 355), s(224, 440)], [0.028, 0.03], pale)
    # приталенный лиф
    body.tube([s(222, 432), s(222, 470), s(220, 525), s(222, 575)], [0.05, 0.115, 0.078, 0.1], dress, squash=0.72, sides=18)
    for i in range(3):
        body.ellipsoid(s(222, 478 + i * 30, 0.085 - i * 0.008), (0.018, 0.018, 0.012), rgb("9a6ab8"), seg=8, rings=6)
    # пышная юбка-шорты с белыми оборками
    body.tube([s(222, 560), s(222, 600), s(222, 645)], [0.105, 0.19, 0.265], dress, squash=0.7, sides=42, wave=0.07, waves=10, inner=mix(dress, INK, 0.4))
    body.tube([s(222, 626), s(222, 668)], [0.19, 0.248], lace, squash=0.7, sides=48, wave=0.13, waves=14, hem=0.03, inner=pale_d)
    bow(body, s(220, 418, 0.09), s.d(108), s.d(74), rgb("eab54e"), knot=rgb("c8892c"), tails=True)

    for i, side in enumerate((-1, 1)):
        sh = s(200, 438) if side < 0 else s(246, 438)
        mid = s(158, 530) if side < 0 else s(288, 530)
        end = s(92, 652) if side < 0 else s(350, 655)
        # расклешённый рукав
        arms[i].tube([sh, mid, sh.lerp(end, 0.72), end], [0.038, 0.048, 0.105, 0.205], stains(pale, rgb("a672bb"), 0.4, 19),
                     squash=0.55, smooth=12, sides=40, wave=0.11, waves=6, hem=0.07, inner=rgb("8f5ca8"))
        arms[i].ellipsoid(sh, (0.055, 0.055, 0.05), pale)
        wrist = s(78, 672) if side < 0 else s(356, 682)
        arms[i].tube([end.lerp(sh, 0.25), wrist], [0.022, 0.02], purple_hand, smooth=2)
        glove(arms[i], wrist, side, color=purple_hand, size=1.02, cuff=False, slim=True)

        h = s(196, 640) if side < 0 else s(262, 640)
        knee = s(180, 838) if side < 0 else s(292, 840)
        ankle = s(155, 1018) if side < 0 else s(302, 1018)
        if side < 0:
            col = stains(pale, rgb("c46a9c"), 0.33, 23)
        else:  # «коровьи» пятна
            col = lambda p: pale if math.sin(p.y * 23 + p.x * 41) + math.sin(p.y * 37 - p.z * 53) > 0.75 else BLACK
        legs[i].tube([h, h.lerp(knee, 0.55), knee, knee.lerp(ankle, 0.55), ankle], [0.047, 0.038, 0.036, 0.07, 0.165], col, sides=26, smooth=9)
        # ботинки на толстой платформе
        fx = 148 if side < 0 else 303
        upper = pale if side < 0 else WHITE
        sole = rgb("3a1c3c")
        legs[i].ellipsoid(s(fx, 1026, 0.05), (s.d(64), s.d(44), 0.17), upper, seg=24)
        legs[i].tube([s(fx, 1036, 0.04), s(fx, 1062, 0.04), s(fx, 1098, 0.04)], [s.d(70), s.d(75), s.d(73)], sole, squash=1.25, sides=28, smooth=2)
        legs[i].torus(s(fx, 1064, 0.04), s.d(74), 0.008, mix(sole, INK, 0.4))
        bow(legs[i], s(fx, 1000, 0.21), 0.17, 0.09, rgb("8a4fae"), knot=rgb("5e3580"), z_depth=0.03)
    make_object("body", body, hip, root)
    for i, side in enumerate((-1, 1)):
        make_object("arm_%d" % i, arms[i], s(200 if side < 0 else 246, 438), root)
        make_object("leg_%d" % i, legs[i], s(196 if side < 0 else 262, 640), root)

    # голова — пузатый старый монитор
    c = s(224, 276)
    w, h, d = 0.54, 0.47, 0.32
    hp = Part()

    def rrect(wx, hy, r=0.035):
        pts = []
        for cx, cy, a in ((wx - r, hy - r, 0), (-wx + r, hy - r, 90), (-wx + r, -hy + r, 180), (wx - r, -hy + r, 270)):
            for k in range(5):
                an = math.radians(a + k * 22.5)
                pts.append((c.x + cx + math.cos(an) * r, c.y + cy + math.sin(an) * r))
        return pts

    hp.slab(rrect(w / 2, h / 2), d, case, z=c.z - 0.02, bevel=0.03, side_color=case_d)
    hp.slab(rrect(w * 0.3, h * 0.3), 0.16, case_d, z=c.z - d / 2 - 0.07, bevel=0.05)
    # рамка экрана
    for sx, sy, ex, ey in ((-1, 1, 1, 1), (-1, -1, 1, -1), (-1, -1, -1, 1), (1, -1, 1, 1)):
        hp.tube([c + V((sx * w * 0.43, sy * h * 0.41, d / 2 - 0.012)), c + V((ex * w * 0.43, ey * h * 0.41, d / 2 - 0.012))], [0.026, 0.026], case, smooth=1)
        hp.ellipsoid(c + V((sx * w * 0.43, sy * h * 0.41, d / 2 - 0.012)), (0.026,) * 3, case, seg=10, rings=6)
    for i in range(2):  # ручки сбоку
        hp.ellipsoid(c + V((w / 2 + 0.006, -0.05 - i * 0.09, 0.02)), (0.02, 0.028, 0.028), case_d)
    # наклейка-звезда и потёртости
    star = []
    for k in range(10):
        an = math.pi / 2 + k * math.pi / 5
        rr = 0.055 if k % 2 == 0 else 0.025
        star.append((-w / 2 + 0.005 + math.cos(an) * rr * 0.5, 0.06 + math.sin(an) * rr))
    hp.patch(plane_surf(c + V((0, 0, d / 2 - 0.015))), star, rgb("d99ad0"), rings=2)
    bow(hp, c + V((0.21, h / 2 + 0.035, 0.05)), 0.17, 0.12, RED, knot=RED_D, z_depth=0.035)
    hp.tube([c + V((-0.02, h / 2 - 0.01, -0.04)), c + V((-0.05, h / 2 + 0.17, -0.05))], [0.012, 0.009], pale_d)
    for sx in (-1, 1):  # усики-антенны с шариками
        a0 = c + V((sx * w * 0.36, h / 2 - 0.02, -0.05))
        a1 = a0 + V((sx * 0.07, 0.13, 0.0))
        a2 = a1 + V((sx * 0.1, 0.07, 0.0))
        hp.tube([a0, a1, a2], [0.012, 0.01, 0.008], rgb("4a2860"), sides=8)
        hp.ellipsoid(a2, (0.028,) * 3, rgb("7b4a94"), seg=10, rings=8)
        hp.ellipsoid(a1, (0.017,) * 3, rgb("7b4a94"), seg=8, rings=6)
    head = make_object("head", hp, c, root, smooth_angle=40)

    sp = Part()
    front = c + V((0, 0, d / 2 - 0.009))
    sp.patch(plane_surf(front), [(-w * 0.405, -h * 0.385), (w * 0.405, -h * 0.385), (w * 0.405, h * 0.385), (-w * 0.405, h * 0.385)], screen, lift=0.0)
    make_object("screen_lit", sp, c, head)
    f = plane_surf(front)

    def lashes(p, x, y, rx, side):
        for k, (dx, dy) in enumerate(((0.045, 0.028), (0.052, 0.004), (0.044, -0.02))):
            p.stroke(f, [(x + side * rx * 0.9, y + 0.012 - k * 0.012), (x + side * (rx * 0.9 + dx), y + 0.012 - k * 0.012 + dy)], 0.006, INK, taper=0.3)

    def lid_eye(p, x, y, rx, ry, iris_col):
        p.patch(f, ellipse(x, y, rx, ry), rgb("2c1240"), lift=0.004)
        p.patch(f, ellipse(x, y - ry * 0.08, rx * 0.74, ry * 0.76), iris_col, lift=0.007)
        p.patch(f, ellipse(x + rx * 0.2, y - ry * 0.3, rx * 0.34, ry * 0.36), rgb("2c1240"), lift=0.01, rings=3)
        p.patch(f, ellipse(x + rx * 0.3, y - ry * 0.2, rx * 0.1, ry * 0.09), WHITE, lift=0.013, rings=2)
        p.patch(f, [(x - rx, y)] + arc(x, y, rx * 1.02, ry * 1.02, math.pi, 0, 14) + [(x + rx, y)], rgb("7d4f9c"), lift=0.015)
        p.stroke(f, [(x - rx * 1.12, y + 0.004), (x, y - 0.006), (x + rx * 1.12, y + 0.004)], 0.01, INK, lift=0.02)

    p = Part()
    lid_eye(p, 0, 0.012, 0.11, 0.135, rgb("fbf0fb"))
    lashes(p, 0, 0.012, 0.11, -1)
    lashes(p, 0, 0.012, 0.11, 1)
    p.stroke(f, [(-0.035, -0.145), (0.0, -0.155), (0.035, -0.145)], 0.006, INK)
    make_object("face_calm", p, c, head)

    p = Part()  # подмигивание: половина экрана — другое лицо
    lid_eye(p, 0.075, 0.018, 0.075, 0.105, rgb("fbf0fb"))
    lashes(p, 0.075, 0.018, 0.075, 1)
    p.stroke(f, arc(-0.095, 0.0, 0.052, 0.045, math.radians(20), math.radians(160)), 0.012, INK)
    p.stroke(f, [(-0.05, -0.125), (0.01, -0.15), (0.08, -0.12)], 0.007, INK)
    make_object("face_sly", p, c, head)

    p = Part()
    lid_eye(p, 0, 0.012, 0.1, 0.115, rgb("9b86b8"))
    lashes(p, 0, 0.012, 0.1, -1)
    p.stroke(f, [(0.04, -0.09), (0.045, -0.15)], 0.009, rgb("7aa7d8"), taper=0.2)
    p.stroke(f, arc(0, -0.175, 0.04, 0.025, math.radians(30), math.radians(150)), 0.007, INK)
    make_object("face_sad", p, c, head)

    p = Part()  # искажённое: глаз во весь экран, трещины
    p.patch(f, ellipse(0, 0, 0.165, 0.15), INK, lift=0.004)
    p.patch(f, ellipse(0, -0.005, 0.07, 0.07), rgb("3a0d2c"), lift=0.009, rings=3)
    for pts in ([(-0.2, 0.17), (-0.13, 0.11), (-0.15, 0.06), (-0.09, 0.03)], [(0.2, -0.16), (0.12, -0.12), (0.13, -0.06)], [(0.2, 0.15), (0.14, 0.1)]):
        p.stroke(f, pts, 0.004, INK, lift=0.012)
    for x, length in ((-0.07, 0.05), (0.0, 0.035), (0.08, 0.06)):
        p.stroke(f, [(x, -0.13), (x, -0.13 - length)], 0.009, INK, taper=0.25)
    make_object("face_dark", p, c, head)
    g = Part()
    g.ellipsoid(front + V((0, -0.005, 0.012)), (0.024, 0.024, 0.01), RED)
    make_object("red_glow", g, c, (bpy.data.objects["face_dark"], c))

    halo = Part()
    hc = s(205, 140)
    halo.torus(hc, s.d(72), 0.022, GOLD, tilt=0.42, roll=0.1, seg=44)
    make_object("halo", halo, hc, head)


# ================================================================ Флёр
def build_fleur(root):
    s = Sheet(200, 1100, 90, 2.5)
    skin, skin_d = rgb("f4cfe0"), rgb("c4568e")
    wine, wine_d = rgb("47102f"), rgb("2a0920")
    pale, pale_d = rgb("f7cfe2"), rgb("d275a6")
    petal, petal_d = rgb("d61c4f"), rgb("8c0c34")
    body, arms, legs = Part(), [Part(), Part()], [Part(), Part()]
    hip = s(200, 590)
    # длинное тёмное туловище: плечи, узкая талия, бёдра
    body.tube([s(192, 388), s(192, 425), s(195, 490), s(202, 565), s(208, 640), s(212, 700)], [0.045, 0.098, 0.066, 0.056, 0.092, 0.05], wine, squash=0.75, sides=20)
    body.tube([s(192, 340), s(192, 392)], [0.028, 0.032], skin)
    # красный «подтёк» по боку
    body.tube([s(208, 455, 0.06), s(228, 505, 0.085), s(224, 560, 0.07), s(250, 625, 0.075), s(240, 668, 0.06)], [0.012, 0.042, 0.048, 0.038, 0.008], petal_d, squash=0.55, sides=14)
    # колокольчатая юбка спереди-слева
    body.tube([s(208, 640), s(203, 735), s(192, 810), s(180, 900)], [0.04, 0.05, 0.092, 0.205], stains(pale, rgb("de5f8e"), 0.45, 21),
              squash=0.62, smooth=12, sides=44, wave=0.13, waves=6, hem=0.075, inner=pale_d)
    # длинный лепесток-шлейф
    body.tube([s(235, 660, -0.02), s(268, 790, -0.03), s(300, 925, 0.0), s(362, 1020, 0.04), s(412, 1096, 0.08)], [0.035, 0.055, 0.105, 0.08, 0.004], lambda p: pale if p.y < 0.75 else mix(wine, pale, max(0.0, (1.15 - p.y) * 2.4)),
              squash=0.3, sides=20, smooth=10)
    bow(body, s(192, 372, 0.085), s.d(96), s.d(64), rgb("f4cfe4"), knot=pale_d, tails=True)

    for i, side in enumerate((-1, 1)):
        sh = s(166, 420) if side < 0 else s(220, 422)
        elbow = s(138, 520) if side < 0 else s(246, 515)
        end = s(72, 690) if side < 0 else s(326, 668)
        arms[i].ellipsoid(sh, (0.045, 0.045, 0.042), skin)
        arms[i].tube([sh, elbow], [0.026, 0.023], skin, smooth=2)
        arms[i].ellipsoid(elbow, (0.03, 0.034, 0.03), skin_d, seg=12, rings=8)
        arms[i].tube([elbow, elbow.lerp(end, 0.55), end], [0.03, 0.07, 0.175], stains(pale, rgb("e0709c"), 0.42, 23),
                     squash=0.55, smooth=14, sides=44, wave=0.12, waves=5, hem=0.07, inner=rgb("9c3f74"))
        wrist = s(84, 712) if side < 0 else s(322, 702)
        arms[i].tube([end.lerp(elbow, 0.3), wrist], [0.019, 0.017], skin, smooth=2)
        glove(arms[i], wrist, side, color=skin_d, size=0.98, cuff=False, slim=True)

    # ноги: правая (тёмная) сзади, левая расклешена и с острым загнутым носком
    legs[0].tube([s(192, 640), s(190, 880), s(186, 960), s(172, 1068)], [0.042, 0.033, 0.045, 0.078], pale, sides=18)
    legs[0].tube([s(172, 1062, 0.01), s(130, 1090, 0.09), s(92, 1088, 0.15), s(68, 1062, 0.17)], [0.075, 0.055, 0.028, 0.004], rgb("b02c66"), sides=14, squash=0.75)
    legs[0].tube([s(180, 1055, -0.03), s(188, 1096, -0.07)], [0.04, 0.016], rgb("b02c66"), sides=10)
    legs[1].tube([s(226, 640, -0.05), s(262, 890, -0.06), s(282, 1005, -0.05), s(290, 1080, -0.03)], [0.055, 0.045, 0.045, 0.055], wine, sides=14)
    legs[1].tube([s(290, 1080, -0.03), s(296, 1096, 0.06), s(302, 1092, 0.16)], [0.035, 0.028, 0.004], wine_d, sides=12)
    make_object("body", body, hip, root)
    for i, side in enumerate((-1, 1)):
        make_object("arm_%d" % i, arms[i], s(166 if side < 0 else 220, 421), root)
        make_object("leg_%d" % i, legs[i], s(192 if side < 0 else 226, 640), root)

    c = s(182, 250)
    r = 0.215
    hp = Part()
    hp.ellipsoid(c, (r, r, r * 0.8), rgb("f8dcea"), seg=40, rings=26)
    hp.patch(lambda x, y, l=0.0: c + V((x, y, r * 0.8 * math.sqrt(max(1 - (x * x + y * y) / r / r, 0)) + l)),
             ellipse(-0.066, 0.035, 0.105, 0.115), rgb("b4569a"), lift=0.002)

    def f(x, y, lift=0.0):  # лицо чуть приплюснуто
        d = math.hypot(x, y)
        if d > r * 0.985:
            x, y = x * r * 0.985 / d, y * r * 0.985 / d
        return c + V((x, y, r * 0.8 * math.sqrt(max(1 - (x * x + y * y) / r / r, 0)) + lift))

    hp.patch(lambda x, y, l=0.0: c + V((x, y, r * 0.8 * math.sqrt(max(1 - (x * x + y * y) / r / r, 0)) + l)),
             [(0.06, 0.13), (0.14, 0.1), (0.17, 0.0), (0.13, -0.07), (0.075, -0.035), (0.04, 0.05)], rgb("e880ac"), lift=0.0025)
    for x, y, rr in ((0.02, 0.185, 0.02), (0.06, 0.17, 0.012), (-0.035, 0.178, 0.01), (-0.15, -0.09, 0.011), (0.13, -0.11, 0.009)):
        hp.patch(f, ellipse(x, y, rr, rr * 0.6, 8), rgb("4a1540"), rings=1)
    head = make_object("head", hp, c, root)

    # венчик: шесть пышных лепестков с выемкой
    pt = Part()
    for i in range(6):
        a = math.radians(90 + i * 60)
        u, v = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0))
        half = [(0.12, 0.085), (0.2, 0.135), (0.29, 0.16), (0.36, 0.142), (0.405, 0.095), (0.41, 0.045)]
        outline = [(rr, -ww) for rr, ww in half] + [(0.368, 0.0)] + [(rr, ww) for rr, ww in reversed(half)]
        poly = [((u * rr + v * ww).x + c.x, (u * rr + v * ww).y + c.y) for rr, ww in outline]
        pt.slab(poly, 0.06, petal, z=c.z - 0.085 - (i % 2) * 0.012, bevel=0.022, side_color=petal_d)
        pt.tube([c + u * 0.19 + V((0, 0, -0.048)), c + u * 0.31 + V((0, 0, -0.05))], [0.014, 0.003], petal_d, sides=8)
    make_object("petals", pt, c + V((0, 0, -0.08)), head, smooth_angle=45)

    def big_eye(p, x, y, rx, ry):
        p.patch(f, ellipse(x, y, rx * 1.18, ry * 1.25), rgb("5a1c50"), lift=0.004)
        p.patch(f, ellipse(x, y, rx, ry), WHITE, lift=0.007)
        p.patch(f, ellipse(x + 0.006, y - 0.008, rx * 0.34, ry * 0.62), rgb("7a3a8c"), lift=0.01, rings=3)
        p.patch(f, ellipse(x + 0.01, y - 0.01, rx * 0.16, ry * 0.3), INK, lift=0.013, rings=2)
        p.patch(f, [(x - rx, y)] + arc(x, y, rx * 1.02, ry * 1.04, math.pi, 0, 12) + [(x + rx, y)], rgb("c2639f"), lift=0.015)
        p.stroke(f, [(x - rx * 1.3, y + 0.018), (x - rx * 0.6, y - 0.002), (x + rx * 0.6, y - 0.002), (x + rx * 1.15, y + 0.008)], 0.01, INK, lift=0.02)

    p = Part()
    big_eye(p, -0.072, 0.022, 0.072, 0.056)
    big_eye(p, 0.092, 0.018, 0.04, 0.038)
    p.stroke(f, [(-0.05, -0.098), (0.0, -0.118), (0.055, -0.108), (0.085, -0.082)], 0.008, INK)
    make_object("face_calm", p, c, head)

    p = Part()  # довольное: ^ ^ и широкая улыбка
    for x in (-0.078, 0.082):
        p.stroke(f, arc(x, -0.008, 0.052, 0.042, math.radians(15), math.radians(165)), 0.013, INK)
        p.stroke(f, [(x + math.copysign(0.05, x), 0.005), (x + math.copysign(0.078, x), 0.022)], 0.008, INK)
    p.stroke(f, arc(0, -0.052, 0.09, 0.06, math.radians(210), math.radians(330)), 0.01, INK)
    make_object("face_sly", p, c, head)

    p = Part()
    big_eye(p, -0.072, 0.016, 0.066, 0.046)
    p.stroke(f, arc(0.088, -0.01, 0.042, 0.03, math.radians(20), math.radians(160)), 0.01, INK)
    p.stroke(f, arc(0.0, -0.13, 0.05, 0.028, math.radians(30), math.radians(150)), 0.008, INK)
    make_object("face_sad", p, c, head)

    p = Part()  # искажённое: тёмное лицо, красные щели
    p.patch(f, ellipse(0, -0.005, r * 0.93, r * 0.9, 36), rgb("2b0b2a"), lift=0.006, rings=8)
    for side in (-1, 1):
        p.patch(f, [(side * 0.022, 0.005), (side * 0.15, 0.07), (side * 0.125, -0.012), (side * 0.07, -0.03)], INK, lift=0.012)
    p.patch(f, [(-0.085, -0.088), (-0.035, -0.072), (0.0, -0.09), (0.035, -0.072), (0.085, -0.088), (0.0, -0.13)], INK, lift=0.012)
    make_object("face_dark", p, c, head)
    g = Part()
    for side in (-1, 1):
        g.patch(f, [(side * 0.045, 0.006), (side * 0.128, 0.042), (side * 0.108, 0.0), (side * 0.075, -0.01)], rgb("ff2a4a"), lift=0.017, rings=2)
    make_object("red_glow", g, c, (bpy.data.objects["face_dark"], c))


# ================================================================ Кролл
def build_kroll(root):
    s = Sheet(215, 1095, 82, 2.45)
    fur, fur_d = rgb("dcb8e8"), rgb("ab7fc4")
    suit, suit_d = rgb("7e60ae"), rgb("594086")
    patch_c, star_c = rgb("46296a"), rgb("e3b98e")
    bow_c = rgb("eec583")
    body, arms, legs = Part(), [Part(), Part()], [Part(), Part()]
    hip = s(215, 590)

    def cloth(p):
        k = math.sin(p.x * 17 + p.y * 9) * math.sin(p.y * 13 - p.x * 7 + p.z * 11)
        return mix(suit, suit_d, 0.45 if k > 0.55 else 0.0)

    # рубашка и комбинезон
    body.tube([s(226, 345), s(226, 420)], [0.035, 0.04], fur)
    body.tube([s(228, 418), s(226, 470), s(222, 540), s(220, 600), s(220, 650)], [0.075, 0.172, 0.142, 0.175, 0.13], cloth, squash=0.68, sides=24)
    z = 0.118
    bib = [s(188, 490), s(260, 490), s(268, 565), s(180, 565)]
    body.patch(plane_surf(V((0, 0, z))), [(q.x, q.y) for q in (bib[3], bib[2], bib[1], bib[0])], suit_d, lift=0.008)
    for a, b in ((s(192, 495, z + 0.012), s(175, 425, 0.085)), (s(254, 495, z + 0.012), s(275, 425, 0.085))):
        body.tube([a, a.lerp(b, 0.5) + V((0, 0, 0.022)), b], [0.019, 0.019, 0.019], patch_c, squash=0.4, sides=10)
        body.ellipsoid(a + V((0, 0, 0.008)), (0.022, 0.022, 0.012), GOLD, seg=10, rings=6)
    body.tube([s(170, 575, 0.0), s(222, 578, 0.128), s(276, 575, 0.0)], [0.02, 0.02, 0.02], patch_c, sides=10)
    body.ellipsoid(s(222, 578, 0.142), (0.026, 0.022, 0.012), GOLD, seg=10, rings=6)
    for px in (158, 292):  # жёлтые лоскутки на плечах
        sx = 1 if px > 220 else -1
        for k, (dx, dy) in enumerate(((0, 0), (14, 28), (-4, 52))):
            body.ellipsoid(s(px + sx * dx, 446 + dy, -0.02), (0.045 - k * 0.008, 0.06 - k * 0.01, 0.03), rgb("d9a25c"), roll=sx * 0.5, seg=10, rings=6)
    bow(body, s(232, 396, 0.13), s.d(128), s.d(84), bow_c, knot=rgb("c9985a"), z_depth=0.06)

    for i, side in enumerate((-1, 1)):
        sh = s(172, 448) if side < 0 else s(284, 448)
        elbow = s(128, 545) if side < 0 else s(326, 545)
        wrist = s(92, 668) if side < 0 else s(342, 650)
        arms[i].tube([sh, elbow, sh.lerp(wrist, 0.78), wrist], [0.062, 0.078, 0.105, 0.06], stains(rgb("b48ad0"), rgb("8a3f7c"), 0.33, 25), sides=28, smooth=10)
        arms[i].torus(wrist, 0.056, 0.034, fur, roll=side * 0.35)
        glove(arms[i], wrist + V((side * 0.006, -0.02, 0)), side, color=rgb("ecdff5"), size=1.34, cuff=False)

        # широченные штанины с подворотом
        top = s(188, 610) if side < 0 else s(254, 610)
        mid = s(165, 800) if side < 0 else s(280, 800)
        low = s(127, 1018) if side < 0 else s(306, 1018)
        legs[i].tube([top, mid, top.lerp(low, 0.8), low], [0.108, 0.125, 0.16, s.d(76)], cloth, squash=0.72, sides=28)
        legs[i].tube([low + V((0, 0.055, 0)), low + V((0, -0.01, 0))], [s.d(80), s.d(83)], suit_d, squash=0.74, sides=28, smooth=1)
        shoe(legs[i], s(108 if side < 0 else 332, 1062, 0.05), s.d(74), s.d(44), 0.21, rgb("e6d8f2"), rgb("b49ccc"), yaw=side * 0.4)

    # заплатки и звезда
    def leg_front(cx, cy, depth):
        return plane_surf(s(cx, cy, depth))

    lf = leg_front(132, 915, 0.118)
    star = []
    for k in range(10):
        an = math.pi / 2 + k * math.pi / 5 + 0.15
        rr = 0.105 if k % 2 == 0 else 0.046
        star.append((math.cos(an) * rr, math.sin(an) * rr))
    legs[0].patch(lf, star, star_c, lift=0.012)
    rf = leg_front(306, 895, 0.122)
    legs[1].patch(rf, [(-0.072, -0.1), (0.07, -0.085), (0.062, 0.095), (-0.078, 0.082)], patch_c, lift=0.012)
    for x in (-0.055, -0.018, 0.02, 0.055):
        legs[1].stroke(rf, [(x, 0.092), (x + 0.008, 0.112)], 0.006, fur_d, lift=0.02)
    for i, px, py, depth, size in ((0, 185, 700, 0.097, 0.06), (1, 270, 760, 0.104, 0.052), (1, 325, 975, 0.128, 0.07), (0, 165, 985, 0.13, 0.05)):
        pts = []
        for k in range(10):
            an = math.pi / 2 + k * math.pi / 5 - 0.2 * px / 200
            rr = size if k % 2 == 0 else size * 0.45
            pts.append((math.cos(an) * rr, math.sin(an) * rr))
        legs[i].patch(leg_front(px, py, depth), pts, star_c, lift=0.008)
    legs[0].patch(leg_front(170, 780, 0.098), [(-0.045, -0.05), (0.048, -0.045), (0.04, 0.052), (-0.042, 0.045)], patch_c, lift=0.012)

    make_object("body", body, hip, root)
    for i, side in enumerate((-1, 1)):
        make_object("arm_%d" % i, arms[i], s(172 if side < 0 else 284, 448), root)
        make_object("leg_%d" % i, legs[i], s(188 if side < 0 else 254, 610), root)

    c = s(222, 268)
    r = 0.235
    hp = Part()
    hp.ellipsoid(c, (r * 1.04, r * 0.95, r * 0.93), fur, seg=40, rings=26)
    hp.tube([s(224, 322), s(228, 372)], [0.03, 0.028], fur)

    def f(x, y, lift=0.0):
        d = math.hypot(x / 1.04, y / 0.95)
        if d > r * 0.985:
            x, y = x * r * 0.985 / d, y * r * 0.985 / d
        q = max(1 - (x / (r * 1.04)) ** 2 - (y / (r * 0.95)) ** 2, 0)
        return c + V((x, y, r * 0.93 * math.sqrt(q) + lift))

    for x, y in ((0.015, 0.2), (0.032, 0.19), (0.048, 0.2)):  # швы на лбу
        hp.stroke(f, [(x - 0.012, y + 0.012), (x + 0.012, y - 0.012)], 0.004, fur_d)
    hp.tube([c + V((-0.07, r * 0.86, -0.02)), c + V((-0.12, r * 1.3, -0.03)), c + V((-0.2, r * 1.52, -0.02))], [0.03, 0.055, 0.025], fur_d, sides=12, squash=0.5)
    head = make_object("head", hp, c, root)

    def ear(name, pts, radii, pivot):
        p = Part()
        q = Part()
        path = [s(x, y, z) for x, y, z in pts]
        q.tube(path, radii, fur, sides=18, squash=0.42, smooth=8)
        q.ellipsoid(path[-1], (radii[-1], radii[-1], radii[-1] * 0.42), fur)
        merge(p, fused(q, fur, 0.012, 900))
        inner = [v + V((0, 0, radii[min(i, len(radii) - 1)] * 0.42 + 0.004)) for i, v in enumerate(path)]
        p.tube(inner[1:], [r_ * 0.42 for r_ in radii[1:]], fur_d, sides=12, squash=0.2, smooth=8)
        make_object(name, p, s(*pivot), head)

    # левое ухо свисает вдоль головы вниз, правое торчит вверх и вбок
    ear("ear_l", ((185, 215, -0.02), (115, 240, 0.01), (68, 330, 0.03), (62, 445, 0.05)), [0.052, 0.092, 0.11, 0.085], (185, 218))
    ear("ear_r", ((252, 200, -0.02), (312, 172, -0.03), (356, 215, -0.01), (366, 300, 0.02)), [0.048, 0.078, 0.092, 0.07], (252, 202))

    def button(p, x, y, rr, base, cross, lift=0.0):
        p.patch(f, ellipse(x, y, rr * 1.1, rr * 1.1), INK if base != INK else fur_d, lift=0.003 + lift)
        p.patch(f, ellipse(x, y, rr, rr), base, lift=0.007 + lift)
        for a in (math.radians(45), math.radians(135)):
            dx, dy = math.cos(a) * rr * 0.62, math.sin(a) * rr * 0.62
            p.stroke(f, [(x - dx, y - dy), (x + dx, y + dy)], 0.0145, cross, lift=0.014 + lift, taper=0.85)

    def nose(p):
        p.patch(f, ellipse(0.008, -0.048, 0.02, 0.013, 10), rgb("8b5fae"), lift=0.008, rings=2)

    p = Part()  # пуговицы: светлая с чёрным крестом и чёрная (крупнее) со светлым
    button(p, -0.082, 0.02, 0.072, WHITE, INK)
    button(p, 0.104, 0.035, 0.088, INK, fur)
    nose(p)
    p.stroke(f, [(-0.052, -0.098), (0.0, -0.118), (0.058, -0.108), (0.078, -0.09)], 0.007, INK)
    make_object("face_calm", p, c, head)

    p = Part()
    button(p, -0.082, 0.02, 0.072, WHITE, INK)
    p.patch(f, ellipse(0.1, 0.03, 0.088, 0.088), INK, lift=0.006)
    p.stroke(f, arc(0.1, -0.0, 0.052, 0.045, math.radians(20), math.radians(160)), 0.014, fur, lift=0.016)
    nose(p)
    p.stroke(f, [(-0.075, -0.09), (-0.01, -0.125), (0.07, -0.108), (0.105, -0.075)], 0.007, INK)
    make_object("face_sly", p, c, head)

    p = Part()
    button(p, -0.082, 0.015, 0.072, WHITE, INK)
    button(p, 0.104, 0.03, 0.088, INK, fur_d)
    for side, x, y in ((-1, -0.082, 0.02), (1, 0.104, 0.035)):
        p.stroke(f, [(x - side * 0.055, y + 0.115), (x + side * 0.055, y + 0.085)], 0.007, INK)
    nose(p)
    p.stroke(f, arc(0.005, -0.14, 0.045, 0.03, math.radians(30), math.radians(150)), 0.007, INK)
    make_object("face_sad", p, c, head)

    p = Part()  # искажённое: потёкшая пуговица, вырванная вторая, зашитый рот
    button(p, -0.082, 0.02, 0.072, WHITE, INK)
    for dx, length in ((-0.03, 0.06), (0.02, 0.09)):
        p.stroke(f, [(-0.082 + dx, -0.04), (-0.082 + dx, -0.04 - length)], 0.009, INK, taper=0.3)
    p.patch(f, [(0.035, 0.085), (0.075, 0.115), (0.105, 0.1), (0.15, 0.12), (0.175, 0.06), (0.19, 0.0), (0.15, -0.045), (0.11, -0.03), (0.06, -0.055), (0.025, -0.01), (0.04, 0.03)], INK, lift=0.008)
    for dx, length in ((-0.035, 0.11), (0.02, 0.07), (0.05, 0.13)):
        p.stroke(f, [(0.1 + dx, -0.025), (0.1 + dx, -0.025 - length)], 0.01, INK, taper=0.3)
    p.stroke(f, [(-0.11, -0.095), (-0.04, -0.125), (0.04, -0.115), (0.12, -0.085)], 0.006, INK)
    for k in range(7):
        x = -0.095 + k * 0.032
        y = -0.102 - 0.022 * math.sin(math.pi * (k + 0.5) / 7)
        p.stroke(f, [(x - 0.006, y + 0.025), (x + 0.006, y - 0.025)], 0.005, INK, lift=0.012)
    make_object("face_dark", p, c, head)
    g = Part()
    g.ellipsoid(f(0.108, 0.03, 0.016), (0.02, 0.02, 0.01), RED)
    make_object("red_glow", g, c, (bpy.data.objects["face_dark"], c))


# ================================================================ Тригон
def build_trigon(root):
    s = Sheet(190, 1105, 140, 2.3)
    tri_c, tri_d = rgb("f2e2f2"), rgb("c9a3d2")
    pink = rgb("ef6fb8")
    body, arms, legs = Part(), [Part(), Part()], [Part(), Part()]
    hip = s(190, 620)
    body.tube([s(186, 360), s(190, 500), s(190, 615)], [0.024, 0.026, 0.032], BLACK)
    body.ellipsoid(s(190, 618), (0.056, 0.082, 0.045), BLACK)
    body.tube([s(190, 645), s(190, 668)], [0.03, 0.004], BLACK)
    bow(body, s(190, 432, 0.065), s.d(90), s.d(72), RED, knot=RED_D, z_depth=0.042)
    for i, side in enumerate((-1, 1)):
        sh, el, wr = (s(186, 448), s(138, 558), s(104, 662)) if side < 0 else (s(196, 448), s(250, 580), s(286, 718))
        arms[i].tube([sh, el], [0.025, 0.023], BLACK, smooth=2)
        arms[i].ellipsoid(el, (0.032, 0.038, 0.032), BLACK, seg=12, rings=8)
        arms[i].tube([el, wr], [0.023, 0.025], BLACK, smooth=2)
        glove(arms[i], wr, side, size=1.18)

        h, k, a = (s(178, 640), s(146, 842), s(116, 1032)) if side < 0 else (s(202, 640), s(218, 842), s(232, 1032))
        # полосатые чулки: верх ноги чёрный, ниже — кольца
        seg_pts = [h, h.lerp(k, 0.3)]
        legs[i].tube(seg_pts, [0.028, 0.028], BLACK, smooth=1)
        chain = [h.lerp(k, 0.3), h.lerp(k, 0.65), k, k.lerp(a, 0.25), k.lerp(a, 0.5), k.lerp(a, 0.75), a]
        stripes = []
        for j in range(len(chain) - 1):
            stripes += [(chain[j], chain[j].lerp(chain[j + 1], 0.5)), (chain[j].lerp(chain[j + 1], 0.5), chain[j + 1])]
        for n, (p0, p1) in enumerate(stripes):
            legs[i].tube([p0, p1], [0.031, 0.031], WHITE if n % 2 == 0 else BLACK, sides=14, smooth=1)
        # остроносые ботинки носком наружу
        toe = V((side * 0.21, -a.y + 0.03, 0.17))
        legs[i].ellipsoid(V((a.x, 0.065, 0.02)), (0.07, 0.062, 0.095), BLACK)
        legs[i].tube([V((a.x, 0.062, 0.03)), V((a.x, 0.042, 0.0)) + V((toe.x * 0.55, 0, toe.z * 0.6)), V((a.x + toe.x, 0.035, toe.z)), V((a.x + toe.x * 1.12, 0.075, toe.z * 1.06))],
                     [0.065, 0.045, 0.018, 0.003], BLACK, sides=14, squash=0.8)
        legs[i].torus(a, 0.042, 0.018, BLACK)
    make_object("body", body, hip, root)
    for i, side in enumerate((-1, 1)):
        make_object("arm_%d" % i, arms[i], s(186 if side < 0 else 196, 448), root)
        make_object("leg_%d" % i, legs[i], s(178 if side < 0 else 202, 640), root)

    c = s(178, 312)
    hp = Part()
    corners = [s(42, 398), s(318, 357), s(168, 188)]
    hp.slab([(q.x, q.y) for q in corners], 0.14, tri_c, z=0.0, bevel=0.022, side_color=tri_d)
    hp.tube([s(166, 205), s(148, 138)], [0.013, 0.01], pink)
    head = make_object("head", hp, c, root, smooth_angle=35)
    base_f = plane_surf(c + V((0, 0, 0.071)))
    f = lambda x, y, lift=0.0: base_f(x * 1.14, y * 1.14, lift)

    def brow(p, y=0.135, tilt=0.0):
        p.stroke(f, [(-0.085, y - tilt), (-0.02, y + 0.018), (0.07, y + tilt)], 0.009, INK, taper=0.45)
        p.patch(f, ellipse(0.078, y + tilt - 0.002, 0.013, 0.013, 10), INK, rings=1)

    def mouth(p, pts):
        p.stroke(f, pts, 0.006, INK)

    def eye(p, lid, iris=rgb("8d4fa8")):
        rx, ry = 0.105, 0.092
        p.patch(f, ellipse(0, 0, rx * 1.2, ry * 1.25), rgb("a86bbd"), lift=0.002)
        p.patch(f, ellipse(0, 0, rx, ry), WHITE, lift=0.005)
        p.patch(f, ellipse(0.012, -0.012, 0.044, 0.046), iris, lift=0.008, rings=3)
        p.patch(f, ellipse(0.014, -0.015, 0.02, 0.022), INK, lift=0.011, rings=2)
        p.patch(f, ellipse(0.036, 0.0, 0.01, 0.01, 10), WHITE, lift=0.014, rings=1)
        a = math.asin(max(-0.9, min(0.9, lid)))
        cap = arc(0, 0, rx * 1.02, ry * 1.02, a, math.pi - a, 14)
        p.patch(f, cap, rgb("c592cf"), lift=0.016)
        p.stroke(f, [(-rx * 1.2, ry * lid + 0.012), (-rx * 0.6, ry * lid - 0.006), (rx * 0.6, ry * lid - 0.006), (rx * 1.2, ry * lid + 0.012)], 0.0095, INK, lift=0.022)
        p.stroke(f, arc(0, 0, rx, ry, math.radians(200), math.radians(340)), 0.007, INK, lift=0.012)

    p = Part()
    eye(p, 0.18)
    brow(p)
    mouth(p, [(-0.035, -0.148), (0.01, -0.152), (0.045, -0.142)])
    make_object("face_calm", p, c, head)

    p = Part()
    eye(p, 0.62)
    brow(p, 0.15, 0.016)
    mouth(p, [(-0.05, -0.142), (0.0, -0.158), (0.05, -0.138)])
    make_object("face_sly", p, c, head)

    p = Part()  # «ошибка»: перечёркнутый глаз
    eye(p, 0.18, rgb("9b86b8"))
    for a in (math.radians(45), math.radians(135)):
        dx, dy = math.cos(a) * 0.135, math.sin(a) * 0.135
        p.stroke(f, [(-dx, -dy), (dx, dy)], 0.021, INK, lift=0.03, taper=0.8)
    brow(p, 0.15, -0.02)
    mouth(p, [(-0.04, -0.162), (0.0, -0.148), (0.04, -0.162)])
    make_object("face_sad", p, c, head)

    p = Part()  # искажённое: чёрная дыра вместо глаза
    p.patch(f, ellipse(0, -0.005, 0.12, 0.115), INK, lift=0.004)
    p.patch(f, ellipse(0, -0.005, 0.075, 0.072), rgb("230a30"), lift=0.008, rings=3)
    for pts in ([(-0.11, 0.05), (-0.17, 0.075), (-0.2, 0.05)], [(0.1, -0.07), (0.16, -0.12)], [(0.02, 0.11), (0.0, 0.18), (0.03, 0.23)], [(-0.06, -0.11), (-0.09, -0.19)]):
        p.stroke(f, pts, 0.005, INK)
    brow(p, 0.16, 0.035)
    make_object("face_dark", p, c, head)
    g = Part()
    g.ellipsoid(c + V((0, -0.005, 0.085)), (0.018, 0.018, 0.008), RED)
    make_object("red_glow", g, c, (bpy.data.objects["face_dark"], c))

    halo = Part()
    hc = s(148, 138)
    halo.torus(hc, s.d(58), 0.011, pink, tilt=0.45, roll=0.14)
    halo.torus(hc, s.d(32), 0.006, pink, tilt=0.45, roll=0.14)
    m = Matrix.Rotation(0.14, 3, "Z") @ Matrix.Rotation(0.45, 3, "X")
    for k in range(6):
        a = math.tau * k / 6
        halo.tube([hc, hc + m @ V((math.cos(a) * s.d(55), 0, math.sin(a) * s.d(55)))], [0.005, 0.005], pink, sides=6, smooth=1)
    halo.ellipsoid(hc, (0.022, 0.022, 0.022), pink)
    make_object("halo_glow", halo, hc, head)


# ----------------------------------------------------------------
BUILDERS = {"face": build_face, "visor": build_visor, "fleur": build_fleur, "kroll": build_kroll, "trigon": build_trigon}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUT.mkdir(parents=True, exist_ok=True)
    for name in args or BUILDERS:
        random.seed(name)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        BUILDERS[name](None)
        path = OUT / (name + ".glb")
        bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_apply=False,
                                  export_animations=False, export_skins=False, export_morph=False, export_cameras=False, export_lights=False)
        tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
        print("MODEL %s: %d треугольников, %d КБ" % (name, tris, path.stat().st_size // 1024))


main()
