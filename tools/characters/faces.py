"""Выражения лиц. «calm» — это сам референс; остальные дорисованы поверх него:
старые черты закрашиваются цветом кожи, новые рисуются в тех же местах.
Координаты — в пикселях вырезки персонажа (как в parts.py).
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

SS = 3
INK = (32, 8, 36)
RED = (255, 36, 78)
TEAR = (44, 14, 56)


class Canvas:
    def __init__(self, base, offset):
        self.base = base.copy()
        self.off = offset
        self.layer = Image.new("RGBA", (base.width * SS, base.height * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.layer)

    def _p(self, pts):
        return [((x - self.off[0]) * SS, (y - self.off[1]) * SS) for x, y in pts]

    def poly(self, pts, col=INK):
        self.d.polygon(self._p(pts), fill=col)

    def oval(self, cx, cy, rx, ry, col=INK):
        self.poly([(cx + math.cos(a / 48 * math.tau) * rx, cy + math.sin(a / 48 * math.tau) * ry) for a in range(48)], col)

    def line(self, pts, w, col=INK):
        q = self._p(pts)
        self.d.line(q, fill=col, width=int(w * SS), joint="curve")
        r = w * SS / 2
        for x, y in (q[0], q[-1]):
            self.d.ellipse((x - r, y - r, x + r, y + r), fill=col)

    def arc(self, cx, cy, rx, ry, a0, a1, w, col=INK):
        self.line([(cx + math.cos(math.radians(a0 + (a1 - a0) * i / 24)) * rx, cy + math.sin(math.radians(a0 + (a1 - a0) * i / 24)) * ry) for i in range(25)], w, col)

    def result(self):
        top = self.layer.resize(self.base.size, Image.LANCZOS)
        out = self.base.convert("RGBA")
        out.alpha_composite(top)
        return out.convert("RGB")


def skin_model(a, sample):
    """Гладкая модель освещения кожи: квадратичная поверхность по светлым пикселям,
    выбросы (черты лица, рамка, тени) отбрасываются."""
    ys, xs = np.nonzero(sample)
    val = a[ys, xs]
    lum = val.sum(1)
    keep = lum > np.percentile(lum, 45)
    basis = lambda x, y: np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], 1)
    sx, sy = a.shape[1], a.shape[0]
    A = basis(xs / sx, ys / sy)
    for _ in range(5):
        coef = np.linalg.lstsq(A[keep], val[keep], rcond=None)[0]
        res = np.sqrt(((A @ coef - val) ** 2).sum(1))
        keep = res < max(np.percentile(res[keep], 80) * 1.4, 6)
    yy, xx = np.mgrid[0:sy, 0:sx]
    full = basis(xx.ravel() / sx, yy.ravel() / sy) @ coef
    lo, hi = np.percentile(val[keep], 1, axis=0), np.percentile(val[keep], 99, axis=0)
    return np.clip(full.reshape(sy, sx, 3), lo, hi)


def erase(img, offset, shapes, part):
    """Убрать черты лица: на их место кладётся гладкая кожа с мягким краем."""
    m = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(m)
    for s in shapes:
        d.polygon([(x - offset[0], y - offset[1]) for x, y in s], fill=255)
    hole = ndimage.binary_dilation(np.array(m) > 0, iterations=4)
    inner = ndimage.binary_erosion(part, iterations=10)
    ring = ndimage.binary_dilation(hole, iterations=34) & ~hole & inner
    a = np.array(img).astype(np.float64)
    fill = skin_model(a, ring)
    alpha = ndimage.gaussian_filter(ndimage.binary_dilation(hole, iterations=3).astype(float), 3)
    alpha = np.maximum(alpha, hole) * ndimage.binary_dilation(inner, iterations=4)
    a = a * (1 - alpha[..., None]) + fill * alpha[..., None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def oval(cx, cy, rx, ry):
    return [(cx + math.cos(a / 32 * math.tau) * rx, cy + math.sin(a / 32 * math.tau) * ry) for a in range(32)]


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def drips(c, x, y, lengths, gap=13, w=7):
    for i, ln in enumerate(lengths):
        dx = (i - (len(lengths) - 1) / 2) * gap
        c.line([(x + dx, y), (x + dx + 1, y + ln)], w, TEAR)
        c.oval(x + dx + 1, y + ln, w * 0.65, w * 0.8, TEAR)


# ---------------------------------------------------------------- Мистер Фэйс
def face(base, off, part):
    clean = erase(base, off, [oval(252, 322, 66, 62), oval(377, 322, 66, 62), [(208, 368), (260, 395), (312, 410), (370, 398), (418, 366), (408, 420), (360, 448), (300, 455), (240, 432)]], part)
    out = {}
    c = Canvas(clean, off)
    for s, x in ((-1, 252), (1, 377)):
        c.poly([(x - s * 42, 326), (x + s * 48, 288), (x + s * 40, 345), (x, 356), (x - s * 34, 350)])
    c.line([(240, 398), (282, 424), (340, 424), (398, 384)], 15)
    out["sly"] = c.result()
    c = Canvas(clean, off)
    for s, x in ((-1, 252), (1, 377)):
        c.poly([(x - s * 36, 290), (x + s * 8, 300), (x + s * 44, 338), (x + s * 30, 362), (x - s * 8, 366), (x - s * 34, 346)])
        drips(c, x, 355, [34, 66, 26])
    c.arc(314, 456, 54, 42, 205, 335, 13)
    out["sad"] = c.result()
    c = Canvas(clean, off)
    for x in (252, 377):
        c.arc(x, 345, 36, 52, 180, 360, 26)
        c.oval(x, 338, 24, 30)
        drips(c, x, 350, [40, 80, 30])
        c.oval(x, 334, 7, 7, RED)
    top = [(214 + i * 13.5, 388 + math.sin(math.pi * i / 14) * 16) for i in range(15)]
    low = [(214 + i * 13.5, 388 + math.sin(math.pi * i / 14) * 70) for i in range(15)]
    c.poly(top + low[::-1])
    for i in range(1, 14, 2):
        x, y = top[i]
        c.poly([(x - 9, y - 1), (x, y + 24), (x + 9, y - 1)], (232, 190, 226))
    out["dark"] = c.result()
    return out


# ---------------------------------------------------------------- Визор
def visor(base, off, part):
    clean = erase(base, off, [box(196, 262, 394, 440)], part)
    out = {}
    c = Canvas(clean, off)
    c.arc(294, 332, 74, 48, 25, 155, 17)
    c.line([(228, 356), (206, 346)], 8)
    c.line([(360, 356), (384, 346)], 8)
    c.arc(294, 392, 30, 16, 20, 160, 8)
    out["sly"] = c.result()
    c = Canvas(clean, off)
    c.oval(294, 352, 68, 68, (52, 22, 74))
    c.oval(294, 366, 46, 40, (206, 160, 214))
    c.oval(298, 374, 20, 22)
    c.poly([(222, 352), (232, 300), (270, 276), (320, 276), (358, 300), (366, 352)], (96, 58, 124))
    c.line([(214, 360), (262, 348), (330, 348), (376, 362)], 12)
    drips(c, 330, 412, [26], w=9)
    out["sad"] = c.result()
    c = Canvas(clean, off)
    c.oval(296, 350, 106, 90)
    c.oval(296, 350, 50, 48, (60, 10, 42))
    c.oval(296, 350, 17, 17, RED)
    for pts in ([(178, 262), (214, 292), (206, 312), (236, 326)], [(430, 440), (398, 412), (406, 396)], [(432, 272), (396, 296)]):
        c.line(pts, 5)
    drips(c, 296, 428, [14, 26, 10], gap=34, w=8)
    out["dark"] = c.result()
    return out


# ---------------------------------------------------------------- Флёр
def fleur(base, off, part):
    features = [oval(232, 385, 80, 90), oval(372, 385, 70, 90), box(150, 380, 450, 410), box(228, 274, 280, 300), box(328, 270, 376, 298), box(268, 458, 346, 494)]
    clean = erase(base, off, features, part)
    out = {}
    c = Canvas(clean, off)
    for x in (232, 372):
        c.arc(x, 405, 52, 40, 200, 340, 12)
    c.arc(305, 445, 46, 30, 30, 150, 8)
    out["sly"] = c.result()
    c = Canvas(clean, off)
    for s, x in ((-1, 232), (1, 372)):
        c.oval(x, 388, 52, 56, (196, 92, 170))
        c.oval(x, 408, 40, 30, (232, 196, 232))
        c.oval(x + 4, 414, 13, 16)
        c.poly([(x - 56, 402), (x - 40, 342), (x, 330), (x + 40, 342), (x + 56, 402)], (178, 70, 148))
        c.line([(x - 62, 410 + (8 if s < 0 else -2)), (x + 62, 410 + (-2 if s < 0 else 8))], 11)
        c.line([(x - s * 28, 296), (x + s * 28, 312)], 9)
    c.arc(305, 496, 34, 20, 205, 335, 8)
    drips(c, 208, 428, [30], w=8)
    out["sad"] = c.result()
    c = Canvas(clean, off)
    c.oval(302, 384, 138, 128, (34, 6, 36))
    for s, x in ((-1, 232), (1, 372)):
        c.poly([(x - 62, 346 if s < 0 else 374), (x + 62, 374 if s < 0 else 346), (x + 34, 400), (x - 34, 400)], (8, 0, 10))
        c.poly([(x - 40, 364 if s < 0 else 382), (x + 40, 382 if s < 0 else 364), (x + 14, 390), (x - 14, 390)], RED)
    c.poly([(240, 450), (270, 466), (288, 450), (306, 468), (324, 450), (342, 466), (368, 448), (340, 492), (305, 500), (266, 490)], (8, 0, 10))
    out["dark"] = c.result()
    return out


# ---------------------------------------------------------------- Кролл
def kroll(base, off, part):
    left, right = oval(284, 355, 72, 72), oval(440, 335, 46, 70)
    mouth = box(306, 418, 392, 452)
    out = {}
    c = Canvas(erase(base, off, [right, mouth], part), off)
    c.oval(440, 335, 40, 62, (46, 14, 52))
    c.arc(440, 356, 28, 30, 200, 340, 12, (228, 170, 226))
    c.line([(304, 424), (330, 446), (372, 444), (404, 414)], 7)
    out["sly"] = c.result()
    c = Canvas(erase(base, off, [mouth], part), off)
    c.line([(226, 280), (300, 248)], 9)
    c.line([(408, 242), (468, 264)], 9)
    c.arc(350, 462, 34, 22, 210, 330, 7)
    drips(c, 262, 420, [34], w=8)
    out["sad"] = c.result()
    c = Canvas(erase(base, off, [right, mouth], part), off)
    c.poly([(402, 288), (426, 262), (446, 282), (474, 272), (478, 320), (494, 342), (472, 370), (478, 404), (448, 394), (424, 412), (414, 376), (392, 352), (408, 326)], (10, 0, 14))
    c.oval(440, 336, 11, 14, RED)
    drips(c, 440, 396, [50, 90, 34], gap=18, w=8)
    drips(c, 266, 416, [40, 62], gap=30, w=8)
    c.line([(282, 418), (316, 440), (356, 446), (396, 434), (420, 412)], 7)
    for i in range(7):
        x = 296 + i * 19
        y = 428 + 17 * math.sin(math.pi * (i + 0.4) / 7)
        c.line([(x - 4, y - 16), (x + 4, y + 16)], 5)
    out["dark"] = c.result()
    return out


# ---------------------------------------------------------------- Тригон
def trigon(base, off, part):
    features = [box(188, 292, 290, 330), oval(242, 395, 102, 78)]
    clean = erase(base, off, features, part)
    out = {}
    c = Canvas(clean, off)
    c.oval(242, 396, 80, 46, (232, 200, 236))
    c.oval(252, 400, 30, 30, (112, 60, 150))
    c.oval(254, 400, 14, 16)
    c.poly([(160, 396), (176, 352), (242, 340), (308, 352), (324, 396)], (128, 82, 164))
    c.line([(148, 388), (190, 398), (292, 398), (340, 384)], 13)
    c.line([(196, 322), (240, 306), (286, 296)], 11)
    out["sly"] = c.result()
    c = Canvas(clean, off)
    c.line([(186, 344), (298, 450)], 24)
    c.line([(298, 344), (186, 450)], 24)
    c.line([(196, 300), (238, 312), (284, 326)], 10)
    out["sad"] = c.result()
    c = Canvas(clean, off)
    c.oval(242, 396, 88, 80)
    c.oval(242, 396, 52, 48, (38, 6, 46))
    c.oval(242, 396, 14, 14, RED)
    for pts in ([(166, 362), (128, 344), (108, 362)], [(312, 430), (356, 462)], [(248, 316), (240, 284), (252, 258)], [(204, 466), (188, 492)]):
        c.line(pts, 6)
    out["dark"] = c.result()
    return out


def make_faces(name, base, offset, part):
    out = {"calm": base}
    out.update({"face": face, "visor": visor, "fleur": fleur, "kroll": kroll, "trigon": trigon}[name](base, offset, part))
    return out


def back_of_head(name, base, part):
    """Затылок: та же кожа (у телевизора — корпус) без черт лица."""
    a = np.array(base).astype(np.float64)
    sample = ndimage.binary_erosion(part, iterations=10)
    col = skin_model(a, sample)
    if name == "visor":
        col = col * [0.62, 0.45, 0.66]
    return Image.fromarray((col * 0.92).clip(0, 255).astype(np.uint8))
