"""Персонажи «1 в 1» с референса. Запуск из корня проекта:

    python3 tools/characters/build.py              # все пятеро
    python3 tools/characters/build.py kroll        # один

1. Из референса вырезается силуэт персонажа и режется на части (parts.py).
2. Каждой части даётся объём (шары, вписанные в контур; плоские — пластиной).
3. Цвет и свет берутся прямо с референса.
4. Blender (tools/blender/assemble.py) сглаживает, облегчает и пишет .glb.

Нужны numpy, scipy, Pillow и blender в PATH.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from faces import back_of_head, make_faces  # noqa: E402
from parts import CHARS, FEET, PX  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "tools/blender/ref/lineup.png"
OUT = ROOT / "assets/models"
TOP, BOTTOM = 40, 890
STEP = 4         # шаг сетки, пикселей вырезки
ATLAS_W = 1024


def poly_mask(poly, size):
    im = Image.new("1", size, 0)
    ImageDraw.Draw(im).polygon([tuple(p) for p in poly], fill=1)
    return np.array(im)


def silhouette(crop_small):
    """Всё, что заметно отличается от тёмного фона; мелкие дыры заливаются."""
    a = np.array(crop_small).astype(float)
    bg = np.median(a[:, :6].reshape(-1, 3), 0)
    big = crop_small.resize((crop_small.width * 2, crop_small.height * 2), Image.BICUBIC)
    d = np.sqrt(((np.array(big).astype(float) - bg) ** 2).sum(2))
    m = d > 13
    m = ndimage.binary_closing(m, iterations=2)
    holes = ndimage.binary_fill_holes(m) & ~m
    lab, n = ndimage.label(holes)
    sizes = ndimage.sum(holes, lab, range(1, n + 1))
    m |= np.isin(lab, 1 + np.nonzero(sizes < 700)[0])
    m = ndimage.binary_opening(m, iterations=1)
    lab, n = ndimage.label(m)
    sizes = ndimage.sum(m, lab, range(1, n + 1))
    m = np.isin(lab, 1 + np.nonzero(sizes > 300)[0])
    m[FEET + 4:] = False
    return m


def split(mask, parts):
    """Каждый пиксель силуэта — ровно одной части."""
    size = (mask.shape[1], mask.shape[0])
    label = np.full(mask.shape, -1)
    for i, part in enumerate(parts):
        label[poly_mask(part[2], size) & mask & (label < 0)] = i
    # крошки, не попавшие в разметку, достаются ближайшей части
    _, idx = ndimage.distance_transform_edt(label < 0, return_indices=True)
    near = label[idx[0], idx[1]]
    dist = ndimage.distance_transform_edt(label < 0)
    fill = mask & (label < 0) & (dist < 14)
    label[fill] = near[fill]
    # тонкие обрезки на стыках убираются из своей части и отдаются соседней
    for i in range(len(parts)):
        m = label == i
        core = ndimage.binary_opening(m, np.ones((3, 3)))
        lab, n = ndimage.label(core)
        sizes = ndimage.sum(core, lab, range(1, n + 1))
        keep = np.isin(lab, 1 + np.nonzero(sizes > 150)[0])
        core = ndimage.binary_dilation(keep, np.ones((3, 3))) & m
        label[m & ~core] = -2
    loose = label == -2
    if loose.any():
        idx = ndimage.distance_transform_edt(label < 0, return_distances=False, return_indices=True)
        label[loose] = label[idx[0], idx[1]][loose]
    # части чуть заходят друг на друга, чтобы на стыках не было щелей
    return [ndimage.binary_dilation(label == i, iterations=3) & mask for i in range(len(parts))]


def heights(m, bulge, cap):
    """Высота выпуклости в каждом пикселе части."""
    d = ndimage.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]
    if bulge == "slab":
        k = np.clip(d / 22.0, 0, 1)
        return np.sqrt(k * (2 - k)) * cap
    # объединение вписанных шаров: h² = max_q (d(q)² − |p−q|²)
    small = d[::2, ::2] * 0.5
    reach = int(small.max()) + 1
    g = small ** 2
    for axis in (0, 1):
        best = g.copy()
        for o in range(1, reach + 1):
            for s in (o, -o):
                shifted = np.roll(g, s, axis) - o * o
                if axis == 0:
                    shifted[:s if s > 0 else 0] = -1
                    if s < 0:
                        shifted[s:] = -1
                else:
                    shifted[:, :s if s > 0 else 0] = -1
                    if s < 0:
                        shifted[:, s:] = -1
                np.maximum(best, shifted, out=best)
        g = best
    h = np.sqrt(np.maximum(g, 0)) * 2.0
    h = np.array(Image.fromarray(h.astype(np.float32)).resize((m.shape[1], m.shape[0]), Image.BILINEAR))
    return np.minimum(h * bulge, cap)


def mesh(m, h):
    """Замкнутая сетка: передняя и задняя стороны, сшитые по контуру.
    Возвращает вершины (px, py, z), грани и признак «задняя»."""
    grown = ndimage.binary_dilation(m, iterations=1)
    ys, xs = np.arange(0, m.shape[0], STEP), np.arange(0, m.shape[1], STEP)
    inside = grown[np.ix_(ys, xs)]
    cell = inside[:-1, :-1] & inside[1:, :-1] & inside[:-1, 1:] & inside[1:, 1:]
    # узкие места (тонкие конечности): клетка считается, если занят её центр и 2 угла
    cy, cx = ys[:-1] + STEP // 2, xs[:-1] + STEP // 2
    corners = (inside[:-1, :-1].astype(int) + inside[1:, :-1] + inside[:-1, 1:] + inside[1:, 1:])
    cell |= grown[np.ix_(cy, cx)] & (corners >= 2)
    used = np.zeros(inside.shape, int)
    for dy in (0, 1):
        for dx in (0, 1):
            used[dy:dy + cell.shape[0], dx:dx + cell.shape[1]] += cell
    nodes = used > 0
    edge = nodes & (used < 4)
    pos = np.zeros(inside.shape + (2,))
    pos[..., 0], pos[..., 1] = np.meshgrid(xs, ys)
    # сгладить ступеньки по контуру
    for _ in range(3):
        acc = np.zeros_like(pos)
        n = np.zeros(inside.shape)
        for shift, axis in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            nb = np.roll(edge, shift, axis)
            acc += np.roll(pos, shift, axis) * nb[..., None]
            n += nb
        ok = edge & (n >= 2)
        pos[ok] = pos[ok] * 0.5 + (acc[ok] / n[ok, None]) * 0.5
    hn = h[np.ix_(ys, xs)]
    hn = np.where(edge, 0.0, np.maximum(hn, 2.0))
    verts, back = [], []
    front_id = np.full(inside.shape, -1)
    back_id = np.full(inside.shape, -1)
    for j, i in zip(*np.nonzero(nodes)):
        front_id[j, i] = len(verts)
        verts.append((pos[j, i, 0], pos[j, i, 1], hn[j, i]))
        back.append(False)
        if edge[j, i]:
            back_id[j, i] = front_id[j, i]
        else:
            back_id[j, i] = len(verts)
            verts.append((pos[j, i, 0], pos[j, i, 1], -hn[j, i]))
            back.append(True)
    faces = []
    for j, i in zip(*np.nonzero(cell)):
        a, b, c, d = (j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1)
        faces.append([front_id[a], front_id[b], front_id[c], front_id[d]])
        faces.append([back_id[d], back_id[c], back_id[b], back_id[a]])
    return np.array(verts, float), faces, np.array(back)


def bleed(rgb, m):
    """Цвета части растекаются за контур, чтобы по краям не лез фон."""
    core = ndimage.binary_erosion(m, iterations=2)
    if core.sum() < 50:
        core = m
    idx = ndimage.distance_transform_edt(~core, return_distances=False, return_indices=True)
    return rgb[idx[0], idx[1]]


def pack(boxes):
    """Простая укладка прямоугольников по полкам."""
    order = sorted(range(len(boxes)), key=lambda i: -boxes[i][1])
    place, x, y, shelf = [None] * len(boxes), 0, 0, 0
    for i in order:
        w, h = boxes[i]
        if x + w > ATLAS_W:
            x, y, shelf = 0, y + shelf, 0
        place[i] = (x, y)
        x += w
        shelf = max(shelf, h)
    return place, y + shelf


def build(name, work):
    cfg = CHARS[name]
    x0, x1 = cfg["crop"]
    src = Image.open(REF).convert("RGB").crop((x0, TOP, x1, BOTTOM))
    big = src.resize((src.width * 2, src.height * 2), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 60, 2))
    rgb = np.array(big)
    mask = silhouette(src)
    parts = cfg["parts"]
    masks = split(mask, parts)

    pieces, boxes = [], []
    for part, m in zip(parts, masks):
        node, label, _, zoff, bulge, cap = part
        if m.sum() < 80:
            print("  пусто:", name, label)
            continue
        ys, xs = np.nonzero(m)
        pad = 8
        bx0, by0 = max(xs.min() - pad, 0), max(ys.min() - pad, 0)
        bx1, by1 = min(xs.max() + pad + 1, m.shape[1]), min(ys.max() + pad + 1, m.shape[0])
        bm = m[by0:by1, bx0:bx1]
        h = heights(bm, bulge, cap)
        v, f, back = mesh(bm, h)
        tex = bleed(rgb[by0:by1, bx0:bx1], bm)
        pieces.append(dict(node=node, label=label, v=v, f=f, back=back, tex=tex, at=(bx0, by0), zoff=zoff, mask=bm))
        boxes.append((bx1 - bx0, by1 - by0) if node != "face" else (0, 0))

    # цвет затылка: средний цвет кожи/корпуса по краю головы
    face = next(p for p in pieces if p["node"] == "face")
    place, height = pack(boxes)
    height = (height + 40 + 3) // 4 * 4
    atlas = np.zeros((height, ATLAS_W, 3), np.uint8)
    for p, (ax, ay), (w, h) in zip(pieces, place, boxes):
        if p["node"] != "face":
            atlas[ay:ay + h, ax:ax + w] = p["tex"]

    OUT.mkdir(parents=True, exist_ok=True)
    fm = face["tex"]
    fw, fh = fm.shape[1], fm.shape[0]
    canvas_h = (fh * 2 + 3) // 4 * 4   # сверху лицо, снизу затылок
    offset = np.array([face["at"][0], face["at"][1]])
    back = back_of_head(name, Image.fromarray(fm), face["mask"])
    for expr, img in make_faces(name, Image.fromarray(fm), offset, face["mask"]).items():
        canvas = Image.new("RGB", (fw, canvas_h))
        canvas.paste(img, (0, 0))
        canvas.paste(back, (0, fh))
        canvas.save(OUT / ("%s_face_%s.png" % (name, expr)))
    Image.fromarray(atlas).save(OUT / ("%s_atlas.png" % name))

    nodes = {}
    for p, (ax, ay) in zip(pieces, place):
        v = p["v"]
        bx0, by0 = p["at"]
        world = np.stack([(v[:, 0] + bx0 - cfg["cx"]) * PX, (FEET - v[:, 1] - by0) * PX, (v[:, 2] + p["zoff"]) * PX], 1)
        if p["node"] == "face":
            uv = np.stack([(v[:, 0] + 0.5) / fw, (v[:, 1] + 0.5) / canvas_h], 1)
            uv[p["back"], 1] += fh / canvas_h
        else:
            uv = np.stack([(v[:, 0] + ax + 0.5) / ATLAS_W, (v[:, 1] + ay + 0.5) / height], 1)
        uv[:, 1] = 1.0 - uv[:, 1]
        n = nodes.setdefault(p["node"], dict(v=[], f=[], uv=[], count=0))
        n["f"] += [[i + n["count"] for i in face_] for face_ in p["f"]]
        n["v"].append(world)
        n["uv"].append(uv)
        n["count"] += len(v)

    data = {}
    for node, n in nodes.items():
        data[node + "/v"] = np.concatenate(n["v"])
        data[node + "/uv"] = np.concatenate(n["uv"])
        data[node + "/f"] = np.array(n["f"])
    for node, (px, py) in cfg["pivots"].items():
        data["pivot/" + node] = np.array([(px - cfg["cx"]) * PX, (FEET - py) * PX, 0.0])
    npz = work / (name + ".npz")
    np.savez(npz, **data)
    r = subprocess.run(["blender", "-b", "--python-exit-code", "1", "--python", str(ROOT / "tools/blender/assemble.py"),
                        "--", str(npz), str(OUT / (name + ".glb"))], capture_output=True, text=True)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith("MODEL") or "Error" in ln or "Traceback" in ln or "line " in ln]
    print("\n".join(lines))
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit(1)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for name in sys.argv[1:] or CHARS:
            build(name, Path(tmp))


if __name__ == "__main__":
    main()
