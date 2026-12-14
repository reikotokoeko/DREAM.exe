"""Кролл по 3D-кадру пользователя (главное меню, 14.12.2026).

    blender -b --python tools/blender/kroll.py

Результат: assets/models/kroll.glb + kroll_albedo.png + kroll_normal.png.

Порядок: плотная «пластилиновая» сетка (voxel remesh) со складками и швами ->
облегчённая сетка для игры -> развёртка в общий атлас -> покраска по 3D-координатам
(звёзды, пятна, строчки стоят там же, где на кадре) -> запекание теней и рельефа.

Все размеры заданы в пикселях увеличенной вырезки кадра (см. P): 1 px = 2.45 мм.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_characters import OUT, Part, ellipse, make_object, rgb, to_blender  # noqa: E402

V = Vector
K = 2.45 / 1000.0
CX, FEET = 265.0, 1085.0


def P(px, py, z=0.0):
    return V(((px - CX) * K, (FEET - py) * K, z))


def D(px):
    return px * K


# ---------------------------------------------------------------- цвета (без розового света сцены)
FUR = rgb("dcb2e0")
FUR_D = rgb("9d6aab")
SHIRT = rgb("c99ad6")
DENIM = rgb("6f5aa6")
DENIM_D = rgb("4a3a7c")
STAR = rgb("dfb08c")
WINE = rgb("8a2a60")
PAINT_BLUE = rgb("483c8c")
BOW = rgb("f7d9a6")
SHOE = rgb("fbf6f6")
SOLE = rgb("ecdfe8")
DARK = rgb("2a1434")
PINK_X = rgb("ecc0df")
INK = rgb("2b1030")

ATLAS = 2048
# часть: (u0, v0, ширина, высота) в атласе
CELLS = {
    "head": (0.00, 0.60, 0.36, 0.40),
    "ear_l": (0.36, 0.60, 0.22, 0.40),
    "ear_r": (0.58, 0.60, 0.20, 0.40),
    "body": (0.00, 0.00, 0.34, 0.60),
    "leg_0": (0.34, 0.00, 0.26, 0.60),
    "leg_1": (0.60, 0.00, 0.26, 0.60),
    "arm_0": (0.86, 0.00, 0.14, 0.60),
    "arm_1": (0.78, 0.60, 0.22, 0.40),
}


# ---------------------------------------------------------------- сетки
def new_object(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([to_blender(V(v)) for v in verts], [], faces)
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def evaluated(ob):
    deps = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(deps))
    ob.modifiers.clear()
    ob.data = me
    return ob


def clay(part, voxel=0.007, smooth=6):
    """Склеивает примитивы в одну гладкую форму."""
    ob = new_object("clay", part.v, part.f)
    m = ob.modifiers.new("r", "REMESH")
    m.mode = "VOXEL"
    m.voxel_size = voxel
    s = ob.modifiers.new("s", "SMOOTH")
    s.factor = 0.55
    s.iterations = smooth
    return evaluated(ob)


def coords(ob):
    """Вершины и нормали в игровых координатах (numpy)."""
    me = ob.data
    n = len(me.vertices)
    co = np.empty(n * 3)
    no = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", no)
    co, no = co.reshape(-1, 3), no.reshape(-1, 3)
    swap = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)
    return swap(co), swap(no)


def set_coords(ob, co):
    bl = np.stack([co[:, 0], -co[:, 2], co[:, 1]], 1)
    ob.data.vertices.foreach_set("co", bl.ravel())
    ob.data.update()


def seg_dist(p, line):
    """Расстояние от точек до ломаной и длина вдоль неё."""
    best = np.full(len(p), 1e9)
    along = np.zeros(len(p))
    run = 0.0
    for a, b in zip(line, line[1:]):
        a, b = np.array(a), np.array(b)
        ab = b - a
        l2 = max(ab @ ab, 1e-12)
        t = np.clip((p - a) @ ab / l2, 0, 1)
        d = np.linalg.norm(p - a - t[:, None] * ab, axis=1)
        m = d < best
        best[m] = d[m]
        along[m] = run + t[m] * math.sqrt(l2)
        run += math.sqrt(l2)
    return best, along


def seg_dist_xy(p, pts_px):
    """То же, но в проекции спереди: линия задана пикселями кадра."""
    line = [(P(x, y).x, P(x, y).y, 0.0) for x, y in pts_px]
    q = p.copy()
    q[:, 2] = 0.0
    return seg_dist(q, line)


def creases(ob, items):
    """items: (точки_px, ширина_м, глубина_м, сторона) — борозды-складки и швы.
    сторона: +1 спереди, -1 сзади, 0 вокруг."""
    co, no = coords(ob)
    for pts, w, depth, side in items:
        d, along = seg_dist_xy(co, pts)
        total = max(along.max(), 1e-3)
        g = np.exp(-(d / w) ** 2)
        if side:
            g *= np.clip(no[:, 2] * side * 3.0, 0, 1)
        co -= no * (g * depth)[:, None]
    set_coords(ob, co)


def rings(ob, y_px, amp, width, freq=3.0, phase=0.0):
    """Круговые складки-гармошка на высоте y."""
    co, no = coords(ob)
    y0 = P(CX, y_px).y
    env = np.exp(-((co[:, 1] - y0) / width) ** 2)
    ang = np.arctan2(co[:, 0], co[:, 2])
    wob = np.sin(ang * 3 + phase) * 0.018
    co += no * (np.sin((co[:, 1] - y0 + wob) * math.tau * freq / (width * 3)) * env * amp)[:, None]
    set_coords(ob, co)


def join(obs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    obs[0].name = name
    obs[0].data.name = name
    return obs[0]


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def shade_smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True


def make_low(high, name, budget):
    low = high.copy()
    low.data = high.data.copy()
    low.name = name
    bpy.context.collection.objects.link(low)
    d = low.modifiers.new("d", "DECIMATE")
    d.ratio = min(1.0, budget / tris(high))
    evaluated(low)
    shade_smooth(low)
    return low


def unwrap(ob, cell):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.006)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = ob.data.uv_layers.active.data
    a = np.empty(len(uv) * 2)
    uv.foreach_get("uv", a)
    a = a.reshape(-1, 2)
    a -= a.min(0)
    a /= a.max(0).max()
    u0, v0, w, h = cell
    pad = 0.004
    scale = np.array([w - pad * 2, h - pad * 2]) / a.max(0)
    a = a * scale + [u0 + pad, v0 + pad]
    uv.foreach_set("uv", a.ravel())


# ---------------------------------------------------------------- формы
def build_head():
    p = Part()
    # голова: чуть приплюснутый шар с узким подбородком
    p.ellipsoid(P(247, 240), (D(97), D(91), D(90)), FUR, seg=48, rings=32)
    p.ellipsoid(P(247, 268, 0.01), (D(79), D(65), D(80)), FUR, seg=40, rings=24)
    head = clay(p, 0.008, 4)
    # загнутое ухо на макушке: вверх, залом и длинный хвост влево
    t = Part()
    t.tube([P(214, 172, -0.02), P(204, 132, -0.03), P(188, 104, -0.04), P(160, 100, -0.05)], [D(28), D(40), D(38), D(27)], FUR, sides=24, squash=0.45, smooth=10)
    t.tube([P(176, 100, -0.05), P(132, 108, -0.07), P(98, 134, -0.08), P(82, 178, -0.09)], [D(27), D(23), D(19), D(13)], FUR, sides=16, squash=0.5, smooth=10)
    tuft = clay(t, 0.006, 4)
    creases(tuft, [([(214, 160), (190, 118), (176, 100)], 0.012, 0.012, 1), ([(188, 96), (150, 100)], 0.008, 0.008, 0)])
    neck = Part()
    neck.tube([P(255, 326), P(260, 392, 0.0)], [D(13), D(12)], FUR, sides=20)
    neck = clay(neck, 0.006, 2)
    creases(head, [
        ([(190, 306), (207, 299), (229, 303)], 0.006, 0.006, 1),      # шов под левым глазом
        ([(248, 145), (262, 175), (258, 188)], 0.005, 0.004, 1),      # шов на лбу
    ])
    return join([head, tuft, neck], "head")


def build_ear(name):
    p = Part()
    if name == "ear_l":   # большое висячее, широкое и плоское
        p.tube([P(196, 212, -0.02), P(150, 230, 0.0), P(100, 285, 0.03), P(66, 354, 0.05), P(64, 412, 0.06)],
               [D(21), D(34), D(50), D(56), D(40)], FUR, sides=32, squash=0.36, smooth=14)
        p.ellipsoid(P(64, 414, 0.06), (D(40), D(34), D(17)), FUR, roll=-0.3)
        ob = clay(p, 0.007, 8)
        creases(ob, [([(178, 205), (132, 236), (100, 290), (78, 350), (70, 392)], 0.02, 0.013, 1),
                     ([(178, 188), (158, 214)], 0.007, 0.009, 0)])
    else:                 # правое: дугой вверх-вправо и вниз
        p.tube([P(292, 164, -0.03), P(328, 150, -0.02), P(370, 176, 0.0), P(408, 228, 0.02), P(424, 286, 0.03)],
               [D(23), D(28), D(34), D(42), D(36)], FUR, sides=32, squash=0.48, smooth=14)
        p.ellipsoid(P(427, 294, 0.03), (D(33), D(31), D(18)), FUR, roll=0.4)
        p.ellipsoid(P(412, 309, 0.035), (D(19), D(17), D(14)), FUR)
        ob = clay(p, 0.007, 6)
        creases(ob, [([(318, 158), (370, 186), (402, 236), (420, 278)], 0.016, 0.014, 1),
                     ([(384, 246), (410, 262), (446, 258)], 0.007, 0.01, 1),
                     ([(396, 296), (424, 290), (452, 300)], 0.006, 0.009, 1)])
    ob.name = name
    return ob


def build_body():
    t = Part()  # рубашка: узкая грудная клетка
    t.tube([P(258, 392), P(258, 425), P(260, 480), P(260, 545), P(260, 600)],
           [D(24), D(62), D(56), D(52), D(56)], SHIRT, sides=40, squash=0.66, smooth=8)
    shirt = clay(t, 0.007, 4)
    b = Part()  # комбинезон от пояса
    b.tube([P(260, 535), P(260, 580), P(262, 625), P(262, 660)], [D(56), D(62), D(60), D(30)], DENIM, sides=40, squash=0.66, smooth=8)
    b.tube([P(260, 534), P(260, 552)], [D(60), D(61)], DENIM, sides=40, squash=0.72)
    hips = clay(b, 0.007, 3)
    creases(hips, [
        ([(204, 556), (260, 560), (318, 556)], 0.006, 0.008, 0),            # нижний шов пояса
        ([(268, 556), (270, 640), (262, 690)], 0.005, 0.007, 1),            # гульфик
        ([(286, 560), (288, 620), (272, 650)], 0.004, 0.005, 1),
        ([(210, 568), (238, 590), (228, 628)], 0.005, 0.006, 1),            # карман
        ([(312, 568), (296, 600), (314, 626)], 0.005, 0.006, 1),
    ])
    s = Part()  # лямки
    for a, m, c in (((229, 540), (228, 480), (232, 420)), ((296, 540), (298, 480), (294, 420))):
        s.tube([P(*a, D(42)), P(*m, D(45)), P(*c, D(14))], [D(9), D(9), D(9)], DENIM_D, sides=16, squash=0.42, smooth=10)
        s.ellipsoid(P(a[0], a[1], D(47)), (D(10), D(10), D(5)), DENIM_D)
    straps = clay(s, 0.0045, 1)
    c = Part()  # тёмный воротник-накидка за плечами
    c.tube([P(226, 420, -0.07), P(196, 434, -0.08), P(182, 466, -0.09)], [D(18), D(21), D(4)], rgb("3a2150"), squash=0.35, sides=16)
    c.tube([P(298, 420, -0.07), P(328, 436, -0.08), P(338, 468, -0.09)], [D(17), D(19), D(4)], rgb("3a2150"), squash=0.35, sides=16)
    cape = clay(c, 0.006, 2)
    bow = build_bow()
    return join([shirt, hips, straps, cape, bow], "body")


def scaled(ob, k, centre):
    co, _ = coords(ob)
    c = np.array(centre)
    set_coords(ob, c + (co - c) * np.array([k, k, 1.0]))


def build_bow():
    cx, cy, z = 262, 381, D(54)
    out = []
    for side in (-1, 1):
        w = Part()
        w.tube([P(cx + side * 8, cy, z), P(cx + side * 34, cy - 4, z + 0.006), P(cx + side * 56, cy - 10, z)],
               [D(12), D(31), D(34)], BOW, sides=28, squash=0.46, smooth=10)
        w.ellipsoid(P(cx + side * 54, cy - 25, z - 0.004), (D(20), D(19), D(15)), BOW)
        w.ellipsoid(P(cx + side * 53, cy + 17, z - 0.004), (D(20), D(19), D(15)), BOW)
        ob = clay(w, 0.0055, 5)
        creases(ob, [([(cx + side * 10, cy - 3), (cx + side * 34, cy - 12), (cx + side * 52, cy - 18)], 0.007, 0.011, 1),
                     ([(cx + side * 10, cy + 3), (cx + side * 32, cy + 8), (cx + side * 50, cy + 12)], 0.006, 0.009, 1)])
        out.append(ob)
    k = Part()
    k.ellipsoid(P(cx, cy, z + 0.02), (D(16), D(22), D(16)), BOW)
    out.append(clay(k, 0.005, 2))
    t = Part()  # короткий хвостик под бантом
    t.tube([P(264, 390, z), P(268, 424, z + 0.006), P(276, 450, z - 0.004)], [D(9), D(17), D(10)], BOW, squash=0.35, sides=16)
    out.append(clay(t, 0.0055, 2))
    ob = join(out, "bow")
    scaled(ob, 1.1, P(cx, cy, z))
    return ob


def glove(wrist, side, stitch=True):
    """Мягкая расслабленная кисть: пальцы чуть подогнуты, большой — вперёд."""
    w = V(wrist)
    p = Part()
    palm = w + V((side * D(2), -D(46), 0.004))
    p.tube([w + V((0, D(4), 0)), w + V((side * D(1), -D(28), 0)), palm + V((side * D(3), -D(20), 0))],
           [D(22), D(36), D(35)], FUR, sides=24, squash=0.58, smooth=8)
    xs = (-25, 0, 24) if side < 0 else (-24, 0, 25)
    for i, fx in enumerate(xs):
        outer = (fx * side) > 0
        base = palm + V((D(fx * 0.85), -D(16), 0))
        mid = base + V((D(fx * 0.32 + side * 3), -D(36 - (4 if outer else 0)), D(5)))
        tip = mid + V((D(fx * 0.02 - side * 5), -D(28 - (6 if outer else 0)), D(17)))
        p.tube([base, mid, tip], [D(15.5), D(13.5), D(11.5)], FUR, sides=14, smooth=8)
        p.ellipsoid(tip, (D(11.6),) * 3, FUR, seg=14, rings=8)
    t0 = palm + V((-side * D(22), D(10), D(6)))
    t1 = t0 + V((-side * D(22), -D(24), D(12)))
    t2 = t1 + V((-side * D(1), -D(27), D(10)))
    p.tube([t0, t1, t2], [D(18), D(14), D(10.5)], FUR, sides=14, smooth=8)
    p.ellipsoid(t2, (D(10.6),) * 3, FUR, seg=14, rings=8)
    return clay(p, 0.0042, 3)


def build_arm(i):
    side = -1 if i == 0 else 1
    a = Part()
    if side < 0:
        sh, el, puff, cuff = P(214, 428, -0.01), P(166, 510, -0.01), P(132, 588), P(124, 640, 0.01)
        hand = P(118, 662, 0.01)
    else:
        sh, el, puff, cuff = P(310, 428, -0.01), P(352, 512, -0.01), P(386, 584), P(396, 640, 0.01)
        hand = P(402, 660, 0.01)
    # пышный рукав: тонкий у плеча, пузырь перед манжетой
    a.tube([sh, sh.lerp(el, 0.5), el, el.lerp(puff, 0.55), puff, puff.lerp(cuff, 0.55), cuff],
           [D(23), D(22), D(25), D(37), D(47), D(38), D(24)], SHIRT, sides=40, smooth=10)
    sleeve = clay(a, 0.0065, 5)
    y = 612
    rings(sleeve, y, 0.008, 0.05, 3.0, i)
    mx = 130 if side < 0 else 388
    creases(sleeve, [([(mx - 34, 588), (mx - 6, 618), (mx + 4, 636)], 0.008, 0.013, 1),
                     ([(mx + 36, 572), (mx + 10, 606)], 0.007, 0.01, 1),
                     ([((sh.x / K) + CX - 6, 470), ((sh.x / K) + CX + 14, 500)], 0.008, 0.007, 1)])
    c = Part()  # двойная манжета
    axis = (cuff - puff).normalized()
    for k, (r, off) in enumerate(((36, 2), (33, 19))):
        ctr = cuff + axis * D(off)
        ring = []
        for j in range(29):
            an = math.tau * j / 28
            ring.append(ctr + V((math.cos(an) * D(r), math.cos(an) * D(r) * axis.x * -0.6, math.sin(an) * D(r) * 0.85)))
        c.tube(ring, [D(11.5)] * len(ring), SHIRT, sides=14, smooth=2)
    c.tube([cuff, cuff + axis * D(20)], [D(30), D(27)], SHIRT, sides=24)
    cuffs = clay(c, 0.0048, 2)
    g = glove(hand + axis * D(12), side)
    return join([sleeve, cuffs, g], "arm_%d" % i)


def build_leg(i):
    side = -1 if i == 0 else 1
    t = Part()
    if side < 0:
        path = [P(232, 610), P(218, 715), P(192, 815), P(164, 900), P(156, 950)]
        cuff_c = (158, 958)
        shoe_c = (146, 1040)
    else:
        path = [P(296, 610), P(312, 715), P(340, 815), P(362, 900), P(368, 950)]
        cuff_c = (366, 958)
        shoe_c = (402, 1040)
    # клёш: от бедра резко расширяется книзу
    t.tube(path, [D(42), D(48), D(64), D(84), D(88)], DENIM, sides=56, squash=0.74, smooth=14)
    leg = clay(t, 0.0075, 5)
    rings(leg, 910, 0.011, 0.062, 2.4, i * 2.0)
    cx = cuff_c[0]
    s = 1 if side < 0 else -1
    creases(leg, [
        ([(cx + 30 * s, 700), (cx + 46 * s, 790), (cx + 40 * s, 880)], 0.012, 0.009, 1),  # стрелка
        ([(cx - 70, 860), (cx - 20, 905), (cx + 30, 918)], 0.014, 0.018, 1),              # заломы у щиколотки
        ([(cx + 74, 850), (cx + 30, 880)], 0.012, 0.014, 1),
        ([(cx - 40, 790), (cx + 6, 806)], 0.012, 0.009, 1),
        ([(path[0].x / K + CX + 8 * s, 612), (path[0].x / K + CX - 30 * s, 680)], 0.008, 0.008, 1),
    ])
    parts = [leg]
    for k, (ry, rw, th) in enumerate(((944, 89, 16), (974, 90, 18))):  # два толстых подворота
        c = Part()
        ring = []
        for j in range(49):
            an = math.tau * j / 48
            tilt = math.cos(an) * 8 * side + math.sin(an * 3 + k + i) * 3
            ring.append(P(cuff_c[0] + math.cos(an) * rw, ry + tilt, math.sin(an) * D(rw) * 0.76))
        c.tube(ring, [D(th)] * len(ring), DENIM_D, sides=18, smooth=2)
        parts.append(clay(c, 0.0065, 3))
    parts.append(build_shoe(shoe_c, side))
    return join(parts, "leg_%d" % i)


SHOES = {}


def build_shoe(at, side):
    """Огромный белый кед: круглый нос, подъём, толстая подошва со швом."""
    cx, cy = at
    yaw = side * 0.34
    m = Matrix.Rotation(yaw, 3, "Y")
    base = V((P(cx, cy).x, 0.0, 0.055))
    at3 = lambda x, y, z: base + m @ V((D(x * 1.06), D(y * 1.2), D(z * 1.04)))
    u = Part()
    u.ellipsoid(at3(0, 52, 34), (D(84), D(58), D(94)), SHOE, yaw=yaw, seg=36, rings=24)
    u.ellipsoid(at3(0, 72, -20), (D(70), D(70), D(76)), SHOE, yaw=yaw, seg=30, rings=20)
    u.ellipsoid(at3(0, 34, 62), (D(76), D(42), D(70)), SHOE, yaw=yaw, seg=30, rings=20)
    upper = clay(u, 0.006, 6)
    co, no = coords(upper)
    low = co[:, 1] < D(26)
    co[low, 1] = D(26) - (D(26) - co[low, 1]) * 0.15
    set_coords(upper, co)
    # швы носка: две дуги через верх кеда
    for off in (-30, 34):
        line = [tuple(at3(off * k, y, z)) for k, y, z in ((1.6, 20, 76), (1.3, 62, 102), (1.0, 92, 70), (0.9, 108, 26), (0.9, 112, -10))]
        co, no = coords(upper)
        d, _ = seg_dist(co, line)
        co -= no * (np.exp(-(d / 0.009) ** 2) * 0.008)[:, None]
        set_coords(upper, co)
    s = Part()
    loop = []
    for j in range(41):
        an = math.tau * j / 40
        x, z = math.cos(an) * 84, math.sin(an)
        z = 14 + z * (112 if z > 0 else 86)
        loop.append(at3(x, 17, z))
    s.tube(loop, [D(17)] * len(loop), SOLE, sides=16, smooth=3)
    s.ellipsoid(at3(0, 16, 16), (D(84), D(16), D(96)), SOLE, yaw=yaw, seg=36, rings=10)
    sole = clay(s, 0.0065, 2)
    ob = join([upper, sole], "shoe")
    co, _ = coords(ob)
    SHOES[side] = BVHTree.FromPolygons([V(c) for c in co], [list(p.vertices) for p in ob.data.polygons])
    return ob


# ---------------------------------------------------------------- покраска
def noise3(p, scale, seed=0):
    q = p * scale + seed * 17.31
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)

    def h(dx, dy, dz):
        n = (i[:, 0] + dx) * 374761393 + (i[:, 1] + dy) * 668265263 + (i[:, 2] + dz) * 2147483647
        n = (n ^ (n >> 13)) * 1274126177
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0

    r = 0.0
    for dz in (0, 1):
        for dy in (0, 1):
            for dx in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                r = r + w * h(dx, dy, dz)
    return r


def blend(col, mask, colour, k=1.0):
    m = np.clip(mask * k, 0, 1)[:, None]
    col *= 1 - m
    col += np.array(colour) * m


def smooth01(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Paint:
    def __init__(self, pos, nor):
        self.p, self.n = pos, nor
        self.wx = noise3(pos, 38, 1) - 0.5
        self.wy = noise3(pos, 38, 2) - 0.5
        self.px = pos[:, 0] / K + CX + self.wx * 9
        self.py = FEET - pos[:, 1] / K + self.wy * 9
        self.front = smooth01(nor[:, 2] * 3.0 + 0.3)

    def blot(self, col, cx, cy, rx, ry, colour, alpha=1.0, ragged=0.9, side=1):
        """Пятно краски с рваным краем в координатах кадра."""
        d = np.hypot((self.px - cx) / rx, (self.py - cy) / ry)
        d += (noise3(self.p, 55, int(cx + cy)) - 0.5) * ragged + (noise3(self.p, 160, 5) - 0.5) * ragged * 0.5
        m = smooth01((1.0 - d) * 6)
        if side:
            m *= self.front
        blend(col, m, colour, alpha)

    def star(self, col, cx, cy, r, rot, colour, alpha=0.95):
        pts = []
        for k in range(10):
            a = -math.pi / 2 + k * math.pi / 5 + rot
            rr = r if k % 2 == 0 else r * 0.46
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        inside = np.zeros(len(self.px), bool)
        x, y = self.px - self.wx * 6, self.py - self.wy * 6
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            cross = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-9) + x1)
            inside ^= cross
        worn = smooth01((noise3(self.p, 90, 9) - 0.18) * 4)
        blend(col, inside * self.front * (0.75 + 0.25 * worn), colour, alpha)

    def line(self, col, pts, width_px, colour, alpha=0.8, dash=0.0, side=1):
        line = [(x, y, 0.0) for x, y in pts]
        q = np.stack([self.px, self.py, np.zeros(len(self.px))], 1)
        d, along = seg_dist(q, line)
        m = smooth01((width_px - d) / 1.2 + 0.5)
        if dash:
            m *= (np.mod(along, dash) < dash * 0.55)
        if side:
            m *= self.front
        blend(col, m, colour, alpha)


def paint(part, pos, nor):
    P_ = Paint(pos, nor)
    base = {"head": FUR, "ear_l": FUR, "ear_r": FUR, "body": SHIRT, "arm_0": SHIRT, "arm_1": SHIRT, "leg_0": DENIM, "leg_1": DENIM}[part]
    col = np.tile(np.array(base), (len(pos), 1))
    # лёгкая неоднородность, как у раскрашенной вручную игрушки
    col *= (0.93 + 0.14 * noise3(pos, 14, 3))[:, None]
    col *= (0.975 + 0.05 * noise3(pos, 120, 4))[:, None]
    y = P_.py

    if part == "head":
        P_.blot(col, 262, 160, 26, 17, FUR_D, 0.7)
        P_.blot(col, 236, 190, 40, 24, rgb("ecd0ea"), 0.7)
        P_.blot(col, 300, 296, 22, 16, FUR_D, 0.45)
        P_.blot(col, 196, 300, 16, 10, FUR_D, 0.6)
        P_.blot(col, 176, 100, 24, 30, FUR_D, 0.55, side=0)
        blend(col, smooth01((125 - P_.px) / 50 + 0.5) * (y < 190), FUR_D, 0.85)  # хвост загнутого уха темнее
        blend(col, smooth01((y - 330) / 12), FUR_D, 0.75)                      # шея
        P_.line(col, [(190, 306), (207, 299), (229, 303)], 1.6, INK, 0.75)
        for x in (195, 206, 217):
            P_.line(col, [(x, 294), (x + 3, 310)], 1.1, INK, 0.7)
        P_.line(col, [(248, 145), (262, 175), (258, 188)], 1.3, FUR_D, 0.9, dash=9)
        P_.line(col, [(167, 130), (180, 126)], 2.0, FUR_D, 0.8, side=0)
    elif part == "ear_l":
        P_.blot(col, 70, 360, 30, 44, FUR_D, 0.28)
        P_.blot(col, 130, 236, 18, 26, FUR_D, 0.3)
        P_.line(col, [(176, 204), (134, 236), (102, 290), (80, 350), (72, 390)], 1.2, FUR_D, 0.6, dash=11)
    elif part == "ear_r":
        P_.blot(col, 396, 236, 26, 34, rgb("e9c9e6"), 0.85)
        P_.blot(col, 436, 262, 14, 22, WINE, 0.55)
        P_.blot(col, 420, 306, 24, 12, FUR_D, 0.6)
        P_.line(col, [(318, 158), (370, 186), (402, 236), (420, 278)], 1.4, FUR_D, 0.8, dash=11)
    elif part == "body":
        denim = y > 533
        col[denim] = np.array(DENIM) * (0.9 + 0.2 * noise3(pos[denim], 22, 6))[:, None]
        z = pos[:, 2]
        strap = (~denim) & (seg_dist_xy(pos, [(229, 540), (222, 470), (212, 410)])[0] < D(10.5)) & (z > D(34))
        strap |= (~denim) & (seg_dist_xy(pos, [(296, 540), (302, 470), (312, 410)])[0] < D(10.5)) & (z > D(34))
        col[strap] = DENIM_D
        for cx, cy, rx, ry, a in ((228, 470, 8, 13, 0.8), (284, 452, 10, 12, 0.6), (250, 508, 7, 9, 0.7), (306, 520, 9, 16, 0.6), (240, 438, 9, 6, 0.6)):
            P_.blot(col, cx, cy, rx, ry, WINE, a)
        P_.blot(col, 298, 466, 9, 16, rgb("efcde8"), 0.9)
        P_.blot(col, 226, 610, 22, 30, PAINT_BLUE, 0.7)
        P_.blot(col, 300, 660, 20, 26, PAINT_BLUE, 0.6)
        P_.blot(col, 215, 640, 13, 20, WINE, 0.55)
        for pts in ([(204, 536), (260, 540), (318, 536)], [(204, 552), (260, 556), (318, 552)], [(276, 558), (278, 640), (268, 682)],
                    [(212, 566), (240, 590), (230, 630), (208, 626)], [(312, 568), (296, 600), (314, 628)]):
            P_.line(col, pts, 1.3, rgb("2c2056"), 0.8)
            P_.line(col, [(x + 4, yy + 1) for x, yy in pts], 0.8, rgb("a78fd0"), 0.7, dash=8)
        for bx, by, r in ((232, 547, 7), (296, 547, 7), (222, 580, 6)):
            P_.blot(col, bx, by, r, r, rgb("c58aa8"), 1.0, ragged=0.0)
            P_.blot(col, bx, by, r * 0.4, r * 0.4, DENIM_D, 1.0, ragged=0.0)
        # бант и хвостик
        bow = (z > D(36)) & (y < 458) & (y > 334) & (np.abs(P_.px - 262) < 100) & ~strap
        bow &= (y < 414) | (np.abs(P_.px - 270) < 24)
        col[bow] = np.array(BOW) * (0.93 + 0.13 * noise3(pos[bow], 30, 7))[:, None]
        cape = z < -D(24)
        cape &= (y < 500) & (np.abs(P_.px - 262) > 40)
        col[cape] = rgb("3d2456")
    elif part.startswith("arm"):
        left = part == "arm_0"
        hand = y > 668
        col[hand] = np.array(rgb("e6c4e8")) * (0.95 + 0.1 * noise3(pos[hand], 25, 8))[:, None]
        spots = (((188, 468, 12, 18), (150, 522, 15, 12), (176, 500, 7, 9), (120, 566, 11, 20), (150, 596, 9, 12), (106, 612, 8, 7), (196, 444, 8, 9))
                 if left else ((334, 470, 8, 14), (368, 556, 15, 22), (352, 532, 7, 8), (404, 604, 9, 16), (372, 618, 7, 9), (320, 440, 9, 8)))
        for cx, cy, rx, ry in spots:
            P_.blot(col, cx, cy, rx, ry, WINE, 0.82, side=0)
        if left:  # три строчки на тыльной стороне перчатки
            for x in (100, 114, 128):
                P_.line(col, [(x + 5, 686), (x, 708)], 1.7, INK, 0.95)
        else:
            for x in (402, 416, 430):
                P_.line(col, [(x - 4, 686), (x, 706)], 1.5, INK, 0.75)
        P_.line(col, [(60, 660), (200, 660)], 1.6, FUR_D, 0.6, side=0)
    else:
        left = part == "leg_0"
        tree = SHOES[-1 if left else 1]
        shoe = pos[:, 1] < D(150)
        for j in np.nonzero(shoe)[0]:
            shoe[j] = tree.find_nearest(V(pos[j]), 0.006)[0] is not None
        for k, (cx, cy, r) in enumerate(((150, 772, 22), (330, 640, 14))):
            P_.blot(col, cx, cy, r, r * 1.5, PAINT_BLUE, 0.6)
        stars = ((204, 718, 50, -0.12), (178, 884, 68, 0.16), (112, 940, 26, 0.5)) if left else ((336, 866, 74, -0.2), (388, 946, 42, 0.3), (322, 704, 24, 0.1))
        for cx, cy, r, rot in stars:
            P_.star(col, cx, cy, r, rot, STAR)
        for cx, cy, rx, ry, c, a in (((128, 862, 20, 52, WINE, .85), (140, 900, 12, 20, PAINT_BLUE, .8), (206, 800, 26, 40, PAINT_BLUE, .75),
                                      (224, 930, 22, 34, PAINT_BLUE, .7), (150, 940, 34, 16, PAINT_BLUE, .7)) if left else
                                     ((378, 790, 13, 30, WINE, .85), (316, 772, 30, 46, PAINT_BLUE, .7), (414, 902, 14, 36, WINE, .7),
                                      (318, 946, 30, 24, PAINT_BLUE, .75), (380, 990, 40, 14, PAINT_BLUE, .6))):
            P_.blot(col, cx, cy, rx, ry, c, a * 0.8, ragged=0.7)
        s = 1 if left else -1
        cx = 158 if left else 366
        P_.line(col, [(cx + 34 * s, 660), (cx + 50 * s, 790), (cx + 58 * s, 940)], 1.3, rgb("2c2056"), 0.45)
        P_.line(col, [(cx + 40 * s, 662), (cx + 56 * s, 790), (cx + 64 * s, 940)], 0.8, rgb("a78fd0"), 0.35, dash=9)
        P_.blot(col, cx + 44 * s, 800, 8, 8, rgb("3a2c6a"), 1.0, ragged=0.0)
        cuff = (y > 926) & ~shoe
        col[cuff] = col[cuff] * 0.45 + np.array(DENIM_D) * 0.55
        # кеды
        sole = pos[:, 1] < D(40)
        col[shoe] = np.array(SHOE) * (0.95 + 0.08 * noise3(pos[shoe], 20, 11))[:, None]
        col[sole] = np.array(SOLE) * (0.94 + 0.1 * noise3(pos[sole], 30, 12))[:, None]
        seam = np.exp(-((pos[:, 1] - D(40)) / D(2.2)) ** 2)
        blend(col, seam * shoe, FUR_D, 0.85)
        sx = 146 if left else 402
        for off in (-34, 30):
            arc_pts = [(sx + off * 1.3, 1062), (sx + off * 1.25, 1032), (sx + off, 1006), (sx + off * 0.45, 990)]
            d, _ = seg_dist(np.stack([P_.px, P_.py, np.zeros(len(pos))], 1), [(x, y_, 0.0) for x, y_ in arc_pts])
            blend(col, smooth01((2.6 - d) / 1.5) * shoe * ~sole * P_.front, FUR_D, 0.8)
        blend(col, smooth01((noise3(pos, 34, 13) - 0.68) * 6) * shoe * (pos[:, 1] < D(60)), rgb("b98ab0"), 0.6)
    return np.clip(col, 0, 1)


# ---------------------------------------------------------------- растеризация и запекание
def texels(low):
    """Для каждого текселя развёртки — точка и нормаль на модели."""
    me = low.data
    me.calc_loop_triangles()
    co, no = coords(low)
    uv = me.uv_layers.active.data
    idx, pos, nor = [], [], []
    for t in me.loop_triangles:
        a, b, c = (np.array(uv[l].uv) * ATLAS for l in t.loops)
        x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int) - 1
        x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1
        xs, ys = np.meshgrid(np.arange(max(x0, 0), min(x1 + 1, ATLAS)), np.arange(max(y0, 0), min(y1 + 1, ATLAS)))
        q = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
        v0, v1, v2 = b - a, c - a, q - a
        den = v0[0] * v1[1] - v1[0] * v0[1]
        if abs(den) < 1e-9:
            continue
        s = (v2[:, 0] * v1[1] - v1[0] * v2[:, 1]) / den
        u = (v0[0] * v2[:, 1] - v2[:, 0] * v0[1]) / den
        m = (s >= -0.06) & (u >= -0.06) & (s + u <= 1.06)
        if not m.any():
            continue
        s, u = s[m], u[m]
        w = np.stack([1 - s - u, s, u], 1)
        vi = list(t.vertices)
        idx.append(np.stack([ys.ravel()[m], xs.ravel()[m]], 1))
        pos.append(w @ co[vi])
        nor.append(w @ no[vi])
    idx, pos, nor = np.concatenate(idx), np.concatenate(pos), np.concatenate(nor)
    nor /= np.linalg.norm(nor, axis=1)[:, None] + 1e-9
    return idx, pos, nor


def bake_material(image):
    m = bpy.data.materials.new("bake")
    m.use_nodes = True
    node = m.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    m.node_tree.nodes.active = node
    return m


def select(active, others=()):
    bpy.ops.object.select_all(action="DESELECT")
    for o in others:
        o.select_set(True)
    active.select_set(True)
    bpy.context.view_layer.objects.active = active


def pixels(image):
    a = np.empty(ATLAS * ATLAS * 4, np.float32)
    image.pixels.foreach_get(a)
    return a.reshape(ATLAS, ATLAS, 4)


def dilate(img, filled, steps=12):
    for _ in range(steps):
        for axis, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
            src = np.roll(filled, d, axis)
            m = src & ~filled
            img[m] = np.roll(img, d, axis)[m]
            filled = filled | m
    return img


def save_png(path, rgb_array, size=1024):
    k = ATLAS // size
    small = rgb_array.reshape(size, k, size, k, 3).mean((1, 3))
    img = bpy.data.images.new(path.stem, size, size, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    out = np.ones((size, size, 4), np.float32)
    out[..., :3] = small
    img.pixels.foreach_set(out.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


# ---------------------------------------------------------------- лицо (отдельные выпуклые детали)
def head_surface(head):
    co, _ = coords(head)
    bvh = BVHTree.FromPolygons([V(c) for c in co], [list(p.vertices) for p in head.data.polygons])

    def surf(x, y, lift=0.0):
        hit = bvh.ray_cast(V((x, y, 2.0)), V((0, 0, -1)))
        if hit[0] is None:
            hit = bvh.find_nearest(V((x, y, 0.15)))
        return hit[0] + hit[1] * lift

    return surf


def surf_patch(part, surf, cx, cy, rx, ry, colour, lift, ragged=0.0, seed=0):
    out = []
    for i in range(48):
        a = math.tau * i / 48
        k = 1 + ragged * math.sin(a * 3 + seed) + ragged * 0.6 * math.sin(a * 7 + seed * 2)
        q = P(cx + math.cos(a) * rx * k, cy + math.sin(a) * ry * k)
        out.append((q.x, q.y))
    part.patch(surf, out, colour, lift=lift, rings=7)


def button(part, surf, cx, cy, r, disc, cross, light=None):
    """Выпуклая пуговица с бортиком и пришитым крестом."""
    c = surf(P(cx, cy).x, P(cx, cy).y, 0.0)
    n = (surf(P(cx, cy).x, P(cx, cy).y, 0.05) - c).normalized()
    u = V((0, 1, 0)).cross(n).normalized()
    w = n.cross(u)
    def dome(x, y, lift=0.0):
        q = c + u * x + w * y
        return surf(q.x, q.y, D(6) * max(0.0, 1 - (math.hypot(x, y) / D(r)) ** 4) + D(3) + lift)

    ring = [dome(math.cos(math.tau * i / 40) * D(r), math.sin(math.tau * i / 40) * D(r)) for i in range(41)]
    part.patch(dome, ellipse(0, 0, D(r), D(r), 40), disc, lift=0.0, rings=8)
    part.tube(ring, [D(3.4)] * len(ring), rgb("3d2048"), sides=10, smooth=2)
    if light:  # большое светлое пятно, как на правой пуговице кадра
        pts = ellipse(-D(r) * 0.2, -D(r) * 0.08, D(r) * 0.6, D(r) * 0.72, 28, roll=0.35)
        part.patch(dome, pts, light, lift=D(1.6), rings=6)
    if cross:
        arm = D(r) * 0.53
        for a, b in (((-1, 0.92), (1, -0.95)), ((-0.92, -1), (0.95, 0.96))):
            line = [dome(a[0] * arm + (b[0] - a[0]) * arm * t / 6, a[1] * arm + (b[1] - a[1]) * arm * t / 6, D(5)) for t in range(7)]
            part.tube(line, [D(5.2)] + [D(6)] * 5 + [D(5.2)], cross, sides=12, smooth=3)
            for end in (line[0], line[-1]):
                part.ellipsoid(end, (D(5.2),) * 3, cross, seg=10, rings=6)


def faces(head, head_ob):
    surf = head_surface(head)
    pivot = P(247, 240)
    lx, ly, rx, ry = 222, 259, 305, 243

    def stroke(p, pts, width, colour, lift=D(2)):
        line = [surf(P(x, y).x, P(x, y).y, lift) for x, y in pts]
        r = [D(width)] * len(line)
        r[0] = r[-1] = D(width) * 0.5
        p.tube(line, r, colour, sides=8, smooth=8)

    def nose_mouth(p, mouth):
        stroke(p, [(268, 288), (273, 286)], 2.6, INK)
        stroke(p, [(283, 285), (287, 283)], 2.2, INK)
        stroke(p, mouth, 3.0, INK)

    smile = [(236, 303), (251, 314), (270, 318), (289, 312), (303, 300)]

    def emit(name, p):
        make_object(name, p, pivot, (head_ob, pivot))

    p = Part()
    button(p, surf, lx, ly, 43, DARK, PINK_X)
    button(p, surf, rx, ry, 41, DARK, PINK_X, light=rgb("eabfdf"))
    nose_mouth(p, smile)
    stroke(p, [(298, 296), (308, 305)], 2.0, INK)
    emit("face_calm", p)

    p = Part()
    button(p, surf, lx, ly, 43, DARK, PINK_X)
    button(p, surf, rx, ry, 41, DARK, None)
    stroke(p, [(296, 252), (306, 236), (322, 232), (340, 242)], 6.5, PINK_X, D(22))
    nose_mouth(p, [(232, 302), (252, 320), (276, 322), (298, 307), (310, 290)])
    emit("face_sly", p)

    p = Part()
    button(p, surf, lx, ly, 43, DARK, PINK_X)
    button(p, surf, rx, ry, 41, DARK, PINK_X)
    stroke(p, [(190, 214), (236, 196)], 3.4, INK)
    stroke(p, [(300, 188), (344, 198)], 3.4, INK)
    nose_mouth(p, [(248, 318), (263, 307), (280, 306), (295, 315)])
    emit("face_sad", p)

    p = Part()  # искажённое: потёки, вырванная пуговица, зашитый рот
    button(p, surf, lx, ly, 43, DARK, PINK_X)
    for dx, ln in ((-14, 40), (8, 62)):
        stroke(p, [(lx + dx, ly + 40), (lx + dx + 1, ly + 40 + ln)], 4.0, INK)
    surf_patch(p, surf, rx, ry, 42, 45, rgb("0d0312"), D(2), 0.14, 2)
    for dx, ln in ((-18, 66), (6, 40), (22, 82)):
        stroke(p, [(rx + dx, ry + 34), (rx + dx + 2, ry + 34 + ln)], 4.4, rgb("0d0312"))
    stroke(p, [(208, 298), (240, 313), (270, 318), (298, 307), (316, 290)], 3.0, INK)
    for k in range(8):
        x = 219 + k * 13
        y = 304 + 14 * math.sin(math.pi * (k + 0.3) / 8.6)
        stroke(p, [(x - 3, y - 13), (x + 3, y + 13)], 2.4, INK, D(3.5))
    emit("face_dark", p)
    g = Part()
    c = surf(P(rx, ry).x, P(rx, ry).y, D(9))
    g.ellipsoid(c, (D(9), D(9), D(5)), rgb("ff1540"))
    make_object("red_glow", g, pivot, (bpy.data.objects["face_dark"], pivot))


# ---------------------------------------------------------------- сборка
PIVOTS = {
    "body": P(260, 640), "arm_0": P(214, 428), "arm_1": P(310, 428), "leg_0": P(232, 612), "leg_1": P(296, 612),
    "head": P(247, 240), "ear_l": P(188, 196), "ear_r": P(300, 162),
}
BUDGET = {"head": 3600, "ear_l": 1800, "ear_r": 1800, "body": 7500, "arm_0": 5200, "arm_1": 5200, "leg_0": 6500, "leg_1": 6500}


def move_origin(ob, pivot, parent=None):
    off = V(to_blender(pivot))
    ob.data.transform(Matrix.Translation(-off))
    ob.location = off


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    high = {"head": build_head(), "ear_l": build_ear("ear_l"), "ear_r": build_ear("ear_r"), "body": build_body(),
            "arm_0": build_arm(0), "arm_1": build_arm(1), "leg_0": build_leg(0), "leg_1": build_leg(1)}
    low = {}
    for name, ob in high.items():
        shade_smooth(ob)
        ob.name = name + "_high"
        low[name] = make_low(ob, name, BUDGET[name])
        unwrap(low[name], CELLS[name])

    albedo = np.zeros((ATLAS, ATLAS, 3), np.float32)
    filled = np.zeros((ATLAS, ATLAS), bool)
    for name, ob in low.items():
        idx, pos, nor = texels(ob)
        albedo[idx[:, 0], idx[:, 1]] = paint(name, pos, nor)
        filled[idx[:, 0], idx[:, 1]] = True

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.light_settings.distance = 0.22
    normal_img = bpy.data.images.new("n", ATLAS, ATLAS, alpha=True, float_buffer=True)
    normal_img.colorspace_settings.name = "Non-Color"
    ao_img = bpy.data.images.new("ao", ATLAS, ATLAS, alpha=True, float_buffer=True)
    ao_img.colorspace_settings.name = "Non-Color"
    normal_img.pixels.foreach_set(np.tile(np.array([0.5, 0.5, 1, 1], np.float32), ATLAS * ATLAS))
    ao_img.pixels.foreach_set(np.ones(ATLAS * ATLAS * 4, np.float32))
    mat_n, mat_ao = bake_material(normal_img), bake_material(ao_img)

    for o in high.values():
        o.hide_render = True
    for name, ob in low.items():
        # рельеф: складки и швы с плотной сетки
        ob.data.materials.clear()
        ob.data.materials.append(mat_n)
        high[name].hide_render = False
        for other in low.values():
            other.hide_render = other is not ob
        select(ob, [high[name]])
        scene.cycles.samples = 4
        bpy.ops.object.bake(type="NORMAL", use_selected_to_active=True, cage_extrusion=0.012, max_ray_distance=0.03, margin=8, use_clear=False)
        high[name].hide_render = True
        # мягкие тени в щелях (все части видны — тени под бантом, у подворотов)
        for other in low.values():
            other.hide_render = False
        ob.data.materials.clear()
        ob.data.materials.append(mat_ao)
        select(ob)
        scene.cycles.samples = 48
        bpy.ops.object.bake(type="AO", margin=8, use_clear=False)

    ao = pixels(ao_img)[..., :3].mean(2)
    shade = 0.45 + 0.55 * np.clip(ao, 0, 1) ** 1.2
    tinted = albedo * shade[..., None] + (1 - shade[..., None]) * albedo * np.array([0.25, 0.0, 0.35])
    save_png(OUT / "kroll_albedo.png", dilate(tinted.astype(np.float32), filled))
    save_png(OUT / "kroll_normal.png", pixels(normal_img)[..., :3].copy())

    total = 0
    for o in high.values():
        bpy.data.objects.remove(o)
    plain = bpy.data.materials.new("skin")
    for name, ob in low.items():
        ob.name = name
        ob.data.name = name
        ob.data.materials.clear()
        ob.data.materials.append(plain)
        total += tris(ob)
    head = low["head"]
    faces_src = head.copy()
    faces_src.data = head.data.copy()
    bpy.context.collection.objects.link(faces_src)
    move_origin(head, PIVOTS["head"])
    for name, ob in low.items():
        if name != "head":
            move_origin(ob, PIVOTS[name])
    for name in ("ear_l", "ear_r"):
        ob = low[name]
        ob.parent = head
        ob.location = V(to_blender(PIVOTS[name] - PIVOTS["head"]))
    faces(faces_src, (head, PIVOTS["head"])[0])
    bpy.data.objects.remove(faces_src)

    path = OUT / "kroll.glb"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_apply=False, export_tangents=True,
                              export_animations=False, export_skins=False, export_morph=False, export_cameras=False, export_lights=False)
    total += sum(tris(o) for o in bpy.data.objects if o.name.startswith("face_calm"))
    print("MODEL kroll: ~%d треугольников, %d КБ" % (total, path.stat().st_size // 1024))


if __name__ == "__main__":
    main()
