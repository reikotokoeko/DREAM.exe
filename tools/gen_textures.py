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

# Лица персонажей — это геометрия в моделях (tools/blender/build_characters.py)
INK = (24, 10, 26)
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
