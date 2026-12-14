#!/usr/bin/env python3
"""Все текстуры игры (цирк DREAM.exe) — собственные, нарисованы кодом."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "textures")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(2027)


def save(img, name):
    img.save(f"{OUT}/{name}.png", optimize=True)


def noise(n, cells):
    g = (rng.random((cells, cells)) * 255).astype(np.uint8)
    t = Image.fromarray(np.tile(g, (3, 3))).resize((n * 3, n * 3), Image.BICUBIC)
    return np.array(t.crop((n, n, n * 2, n * 2)), float) / 255


def grey(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGB")


# Мягкий «пластилиновый» шум для всех крашеных поверхностей
save(grey(232 + (noise(256, 16) - 0.5) * 30 + (noise(256, 64) - 0.5) * 14), "plastic")
# Ткань с крапинами и заплатками
a = 225 + (noise(256, 128) - 0.5) * 46 + (noise(256, 8) - 0.5) * 40
save(grey(a), "fabric")
# Шахматный пол (2x2 клетки на тайл)
img = Image.new("RGB", (256, 256), (244, 236, 232))
d = ImageDraw.Draw(img)
d.rectangle([0, 0, 127, 127], fill=(46, 18, 52))
d.rectangle([128, 128, 255, 255], fill=(46, 18, 52))
arr = np.array(img, float) * (0.93 + 0.14 * noise(256, 12))[..., None]
save(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), "checker")


def star_points(cx, cy, r, inner=0.45, rot=-90):
    return [(cx + np.cos(np.radians(rot + i * 36)) * r * (1 if i % 2 == 0 else inner),
             cy + np.sin(np.radians(rot + i * 36)) * r * (1 if i % 2 == 0 else inner)) for i in range(10)]


# Кубики со звёздами
img = Image.new("RGB", (256, 256), (228, 228, 228))
d = ImageDraw.Draw(img)
d.rectangle([10, 10, 245, 245], outline=(255, 255, 255), width=10)
d.polygon(star_points(128, 132, 62), fill=(255, 255, 255))
save(img, "block")


# Картины в коридоре
def painting(name, bg, fg, kind):
    img = Image.new("RGB", (256, 320), bg)
    d = ImageDraw.Draw(img)
    if kind == "spiral":
        pts = [(128 + np.cos(t) * t * 6.2, 160 + np.sin(t) * t * 6.2) for t in np.linspace(0, 19, 700)]
        d.line(pts, fill=fg, width=13, joint="curve")
    elif kind == "star":
        for i, r in enumerate(range(130, 10, -26)):
            d.polygon(star_points(128, 160, r), fill=fg if i % 2 else (250, 210, 90))
    elif kind == "friends":
        for i, x in enumerate((38, 83, 128, 173, 218)):
            d.line([(x, 200), (x, 270)], fill=fg, width=6)
            d.ellipse([x - 18, 165, x + 18, 201], fill=fg)
        d.ellipse([108, 70, 148, 110], outline=fg, width=4)
    else:  # mother: окно больничной палаты
        d.rectangle([40, 50, 216, 270], fill=(212, 226, 232))
        d.rectangle([60, 200, 196, 240], fill=(240, 240, 240))
        d.ellipse([70, 172, 104, 206], fill=(190, 150, 130))
        d.line([(128, 50), (128, 190)], fill=(150, 170, 180), width=5)
        d.line([(170, 120), (170, 200)], fill=(90, 90, 100), width=4)
        d.rectangle([158, 110, 184, 134], fill=(140, 200, 220))
    save(img, name)


painting("paint_spiral", (40, 16, 56), (150, 90, 190), "spiral")
painting("paint_star", (110, 24, 50), (220, 70, 90), "star")
painting("paint_friends", (60, 40, 110), (245, 235, 225), "friends")
painting("paint_mother", (30, 24, 40), (255, 255, 255), "mother")


# Экран с помехами
a = (rng.random((96, 128)) * 200 + 30)
a[::4] *= 0.55
save(Image.fromarray(a.astype(np.uint8)).convert("RGB").resize((256, 192), Image.NEAREST), "static")

# Гигантский глаз
S = 768
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)


def almond(cy, h):
    xs = np.linspace(40, S - 40, 80)
    k = np.sin((xs - 40) / (S - 80) * np.pi)
    return [(x, cy - h * v) for x, v in zip(xs, k)] + [(x, cy + h * v) for x, v in zip(xs[::-1], k[::-1])]


d.polygon(almond(S / 2, 230), fill=(34, 6, 30, 255))
d.polygon(almond(S / 2, 196), fill=(236, 214, 224, 255))
for _ in range(60):
    x = rng.uniform(90, S - 90)
    d.line([(x, S / 2 + rng.uniform(-90, 90)), (S / 2, S / 2)], fill=(190, 60, 90, 130), width=2)
d.ellipse([S / 2 - 160, S / 2 - 160, S / 2 + 160, S / 2 + 160], fill=(150, 30, 70, 255))
for i in range(90):
    an = i / 90 * np.pi * 2
    d.line([(S / 2 + np.cos(an) * 80, S / 2 + np.sin(an) * 80), (S / 2 + np.cos(an) * 155, S / 2 + np.sin(an) * 155)], fill=(210, 70, 100, 255), width=4)
d.ellipse([S / 2 - 82, S / 2 - 82, S / 2 + 82, S / 2 + 82], fill=(12, 2, 10, 255))
d.ellipse([S / 2 + 20, S / 2 - 70, S / 2 + 64, S / 2 - 28], fill=(255, 255, 255, 255))
save(img, "giant_eye")

# ---------- лица персонажей ----------
INK = (24, 10, 26)
W, H = 1024, 512


def sphere_face(name, skin, draw, blotch=None):
    """Лицо на развёртке сферы: рисуем по центру и переносим на U=0 (перед)."""
    base = np.ones((H, W, 3)) * np.array(skin, float)
    base *= (0.94 + 0.1 * np.array(Image.fromarray((noise(256, 14) * 255).astype(np.uint8)).resize((W, H)), float) / 255)[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")
    if blotch:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        for box, col in blotch:
            od.ellipse(box, fill=col)
        img.alpha_composite(ov.filter(ImageFilter.GaussianBlur(6)))
    draw(ImageDraw.Draw(img), W // 2)
    arr = np.roll(np.array(img.convert("RGB")), W // 2, axis=1)
    save(Image.fromarray(arr), name)


def arc(d, box, a0, a1, width=13, fill=INK):
    d.arc(box, a0, a1, fill=fill, width=width)


# Мистер Фэйс: пять выражений
def face_happy(d, c):
    for s in (-1, 1):
        x = c + s * 58
        arc(d, [x - 46, 190, x + 46, 272], 195, 345, 26)
    arc(d, [c - 110, 210, c + 110, 376], 20, 160, 22)
    for s in (-1, 1):
        d.line([(c + s * 90, 340), (c + s * 118, 322)], fill=INK, width=16)


def face_sly(d, c):
    for s in (-1, 1):
        x = c + s * 58
        d.chord([x - 34, 200, x + 34, 258], 0, 180, fill=INK)
        d.line([(x - s * 40, 228), (x + s * 40, 200)], fill=INK, width=13)
    arc(d, [c - 80, 240, c + 80, 352], 25, 155, 14)


def face_sad(d, c):
    for s in (-1, 1):
        x = c + s * 58
        d.ellipse([x - 22, 214, x + 22, 260], fill=INK)
        for dx, ln in ((-12, 120), (6, 165), (16, 90)):
            d.line([(x + dx, 250), (x + dx, 250 + ln)], fill=INK, width=9)
        d.line([(x - s * 36, 176), (x + s * 26, 200)], fill=INK, width=12)
    arc(d, [c - 70, 318, c + 70, 410], 205, 335, 14)


def face_hollow(d, c):
    for s in (-1, 1):
        x = c + s * 62
        d.ellipse([x - 42, 186, x + 42, 286], fill=INK)
        d.ellipse([x - 6, 230, x + 6, 242], fill=(255, 60, 60))
    d.chord([c - 130, 210, c + 130, 396], 10, 170, fill=INK)
    for i in range(-5, 6):
        x = c + i * 22
        d.polygon([(x - 9, 318), (x + 9, 318), (x, 350)], fill=(235, 225, 225))


for nm, fn in (("happy", face_happy), ("sly", face_sly), ("sad", face_sad), ("hollow", face_hollow)):
    sphere_face(f"face_mr_{nm}", (246, 242, 240), fn)


# Флёр
def fleur(mode):
    def draw(d, c):
        for s in (-1, 1):
            x = c + s * 62
            if mode == "evil":
                d.ellipse([x - 42, 204, x + 42, 262], fill=INK)
                d.ellipse([x - 16, 220, x + 16, 250], fill=(255, 40, 60))
                d.line([(x + s * 50, 180), (x - s * 36, 214)], fill=INK, width=15)
            elif mode == "happy":
                arc(d, [x - 36, 206, x + 36, 268], 195, 345, 14)
            else:
                d.ellipse([x - 40, 200, x + 40, 268], fill=(250, 244, 246), outline=INK, width=8)
                d.ellipse([x - 16, 228, x + 16, 262], fill=(70, 20, 50))
                d.ellipse([x - 4, 234, x + 6, 244], fill=(255, 255, 255))
                d.chord([x - 42, 196, x + 42, 270], 180, 360, fill=(218, 120, 160))
                d.line([(x - 44, 233), (x + 44, 233)], fill=INK, width=10)
                d.line([(x + s * 40, 232), (x + s * 58, 220)], fill=INK, width=8)
        if mode == "evil":
            d.chord([c - 70, 290, c + 70, 370], 10, 170, fill=INK)
        else:
            arc(d, [c - 52, 260, c + 56, 340], 30, 145, 10)
    return draw


for m in ("calm", "happy", "evil"):
    sphere_face(f"face_fleur_{m}", (240, 172, 196) if m != "evil" else (130, 40, 70), fleur(m),
                blotch=[([360, 180, 470, 300], (205, 80, 140, 150))])


# Кролл: пуговичные крестики
def kroll(mode):
    def draw(d, c):
        for s in (-1, 1):
            x = c + s * 66
            r = 52
            d.ellipse([x - r, 232 - r, x + r, 232 + r], fill=INK if mode != "torn" or s < 0 else (10, 0, 6))
            if mode != "torn" or s < 0:
                for k in (-1, 1):
                    d.line([(x - 26, 232 - 26 * k), (x + 26, 232 + 26 * k)], fill=(232, 220, 236), width=14)
            else:
                d.ellipse([x - 9, 223, x + 9, 241], fill=(255, 50, 80))
        d.polygon([(c - 14, 298), (c + 14, 298), (c, 314)], fill=(150, 80, 150))
        if mode == "torn":
            d.line([(c - 110, 356), (c + 110, 356)], fill=INK, width=8)
            for i in range(-5, 6):
                d.line([(c + i * 20, 338), (c + i * 20, 376)], fill=INK, width=6)
        else:
            arc(d, [c - 46, 292, c, 346], 20, 160, 9)
            arc(d, [c, 292, c + 46, 346], 20, 160, 9)
        for x in range(c - 4, c + 6, 5):
            for y in range(120, 176, 18):
                d.line([(x - 12, y), (x + 12, y)], fill=(140, 110, 160), width=4)
    return draw


for m in ("calm", "torn"):
    sphere_face(f"face_kroll_{m}", (206, 184, 232), kroll(m), blotch=[([590, 140, 660, 230], (150, 120, 190, 180))])


# Один глаз с прозрачностью — для монитора Визора и треугольника Тригона
def eye(name, mode, bg=None):
    S = 512
    img = Image.new("RGBA", (S, S), bg if bg else (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if mode == "cross":
        for k in (-1, 1):
            d.line([(150, 256 - 106 * k), (362, 256 + 106 * k)], fill=INK, width=48)
    elif mode == "void":
        d.ellipse([120, 120, 392, 392], fill=INK)
        d.ellipse([240, 240, 272, 272], fill=(255, 50, 60))
    else:
        d.ellipse([106, 130, 406, 382], fill=(250, 246, 246), outline=INK, width=20)
        r = 74 if mode != "wide" else 40
        d.ellipse([256 - r, 262 - r, 256 + r, 262 + r], fill=(48, 16, 60))
        d.ellipse([272, 222, 304, 254], fill=(255, 255, 255))
        if mode == "calm":
            d.chord([104, 124, 408, 388], 180, 360, fill=(150, 90, 150))
            d.line([(100, 256), (412, 256)], fill=INK, width=20)
        for i, x in enumerate((120, 160, 400)):
            d.line([(x, 190 + i % 2 * 12), (x - 34 if x < 256 else x + 36, 148)], fill=INK, width=14)
        d.arc([96, 74, 416, 250], 215, 325, fill=INK, width=18)
    save(img, name)


for m in ("calm", "wide", "cross", "void"):
    eye(f"eye_{m}", m)
    eye(f"screen_{m}", m, (234, 222, 232, 255))

# Иконка: Мистер Фэйс на шахматном фоне
ic = Image.new("RGB", (432, 432), (80, 20, 90))
d = ImageDraw.Draw(ic)
for i in range(8):
    for j in range(8):
        if (i + j) % 2:
            d.rectangle([i * 54, j * 54, i * 54 + 53, j * 54 + 53], fill=(130, 30, 110))
d.ellipse([96, 130, 336, 370], fill=(248, 244, 242))
for s in (-1, 1):
    d.arc([216 + s * 46 - 30, 196, 216 + s * 46 + 30, 258], 195, 345, fill=INK, width=14)
d.arc([140, 220, 292, 330], 20, 160, fill=INK, width=14)
d.rectangle([150, 48, 282, 148], fill=(18, 10, 20))
d.rectangle([118, 138, 314, 158], fill=(18, 10, 20))
d.rectangle([150, 112, 282, 138], fill=(196, 30, 52))
d.polygon([(216, 372), (130, 336), (130, 420)], fill=(214, 34, 58))
d.polygon([(216, 372), (302, 336), (302, 420)], fill=(214, 34, 58))
d.ellipse([196, 354, 236, 394], fill=(170, 20, 44))
save(ic, "icon")
print("textures:", len(os.listdir(OUT)))
