#!/usr/bin/env python3
"""Синтезирует всю музыку и звуки игры — собственные ассеты, без сторонних лицензий."""
import os
import wave
import numpy as np

OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "audio")
os.makedirs(OUT, exist_ok=True)
SR = 22050
rng = np.random.default_rng(404)


def save(name, x, peak=0.8):
    x = x / (np.max(np.abs(x)) + 1e-9) * peak
    with wave.open(f"{OUT}/{name}.wav", "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def t(sec):
    return np.arange(int(sec * SR)) / SR


def env(x, attack=0.005, release=0.05):
    n = len(x)
    a, r = min(n, max(1, int(attack * SR))), min(n, max(1, int(release * SR)))
    e = np.ones(n)
    e[:a] = np.linspace(0, 1, a)
    e[-r:] *= np.linspace(1, 0, r)
    return x * e


def lowpass(x, cutoff):
    """Фильтр в частотной области: бесшовен для зацикленных кусков."""
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(f / (1 + (fr / cutoff) ** 4), len(x))


def bandpass(x, lo, hi):
    return lowpass(x, hi) - lowpass(x, lo)


def add(buf, start, sig):
    """Добавить сигнал с переносом хвоста в начало — петля без щелчка."""
    i = int(start * SR) % len(buf)
    idx = (np.arange(len(sig)) + i) % len(buf)
    np.add.at(buf, idx, sig)


def note(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def bell(freq, dur, decay=3.0):
    x = t(dur)
    s = np.sin(2 * np.pi * freq * x) + 0.35 * np.sin(2 * np.pi * freq * 2.0 * x) * np.exp(-x * 4) \
        + 0.15 * np.sin(2 * np.pi * freq * 3.01 * x) * np.exp(-x * 8)
    return env(s * np.exp(-x * decay), 0.006, 0.1)


def pad(freq, dur):
    x = t(dur)
    s = sum(np.sin(2 * np.pi * freq * d * x) for d in (0.997, 1.0, 1.004)) / 3
    return env(s, dur * 0.3, dur * 0.4)


# Тревожный дрон
dur = 16.0
x = t(dur)
drone = sum(np.sin(2 * np.pi * (round(f * dur) / dur) * x) * a for f, a in ((55, 1), (58.3, .7), (110.4, .25), (164, .08)))
drone *= 0.75 + 0.25 * np.sin(2 * np.pi * x / 8)
drone += bandpass(rng.standard_normal(len(x)), 200, 500) * 0.5
save("drone", drone, 0.5)

# Воздух цирка: гул и далёкие колокольчики
dur = 20.0
x = t(dur)
wind = bandpass(rng.standard_normal(len(x)), 100, 500)
wind *= 0.6 + 0.4 * np.sin(2 * np.pi * x / 10)
wind = wind / np.max(np.abs(wind)) * 0.3
amb = wind.copy()
for _ in range(14):
    add(amb, rng.uniform(0, dur), bell(note(int(rng.choice([84, 88, 91, 96]))), 2.0, 2.5) * 0.06)
save("ambient_day", amb, 0.4)
save("ambient_wind", wind, 0.4)


# Шаги
def step(lo, hi, dur, knock=0.0):
    x = t(dur)
    s = bandpass(rng.standard_normal(len(x)), lo, hi) * np.exp(-x * 30)
    if knock:
        s += np.sin(2 * np.pi * knock * x) * np.exp(-x * 45) * 0.7 * np.max(np.abs(s))
    return env(s, 0.004, 0.03)


# Интерфейс и взаимодействия
save("ui_click", bell(880, 0.12, 30), 0.35)
save("pickup", np.concatenate([bell(note(76), 0.09, 14), bell(note(83), 0.5, 7)]), 0.45)
save("quest", np.concatenate([bell(note(72), 0.12, 8), bell(note(76), 0.12, 8), bell(note(79), 0.8, 4)]), 0.5)
x = t(0.9)
creak = np.sin(2 * np.pi * np.cumsum(180 + 90 * np.sin(2 * np.pi * 2.2 * x) + 25 * rng.standard_normal(len(x))) / SR)
save("door", env(lowpass(creak * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 34 * x))), 1600), 0.05, 0.25), 0.4)
save("church_bell", bell(196, 4.5, 0.8) + bell(196 * 2.4, 4.5, 1.6) * 0.3, 0.7)
g = rng.standard_normal(int(0.45 * SR))
hold = np.repeat(g[::90], 90)[:len(g)]
gx = t(len(g) / SR)[:len(g)]
glitch = hold * (np.sin(2 * np.pi * 13 * gx) > -0.2) + np.sign(np.sin(2 * np.pi * 620 * gx)) * 0.4 * (gx % 0.11 < 0.04)
save("glitch", env(glitch, 0.002, 0.03), 0.4)
x = t(1.4)
save("heartbeat", (np.sin(2 * np.pi * 52 * x) * (np.exp(-((x - .1) / .05) ** 2) + 0.7 * np.exp(-((x - .42) / .05) ** 2))), 0.8)


# ---------- цирк ----------
def waltz(wrong=False):
    beat = 0.42
    bars = 32
    buf = np.zeros(int(bars * 3 * beat * SR))
    chords = [[48, 64, 67], [48, 64, 67], [43, 62, 65], [43, 62, 65], [41, 65, 69], [48, 64, 67], [43, 62, 67], [48, 64, 67]]
    tune = [(76, 79, 84), (83, 79, 76), (74, 77, 83), (81, 77, 74), (81, 84, 89), (88, 84, 79), (86, 83, 79), (84, 0, 0),
            (88, 0, 84), (86, 84, 83), (83, 0, 79), (81, 79, 77), (81, 0, 84), (79, 0, 76), (77, 74, 71), (72, 0, 0)]
    for bar in range(bars):
        ch = chords[bar % 8]
        add(buf, bar * 3 * beat, pad(note(ch[0] - 12), beat * 1.1) * 0.35)
        for k in (1, 2):
            for m in ch[1:]:
                add(buf, (bar * 3 + k) * beat, bell(note(m), 0.35, 11) * 0.07)
        for k, m in enumerate(tune[bar % 16]):
            if m:
                f = note(m)
                if wrong and rng.random() < 0.35:
                    f *= 2 ** (rng.choice([-1.0, -0.5, 0.5]) / 12)
                add(buf, (bar * 3 + k) * beat, bell(f, 0.9, 5) * 0.2)
    return buf


save("music_day", waltz(), 0.5)
save("music_wrong", lowpass(waltz(True), 1700), 0.45)


def sweep(f0, f1, dur):
    x = t(dur)
    f = np.linspace(f0, f1, len(x))
    return env(np.sin(2 * np.pi * np.cumsum(f) / SR), 0.01, dur * 0.5)


save("jump", sweep(260, 620, 0.2), 0.3)
save("boing", sweep(700, 180, 0.45), 0.35)
for i, m in enumerate((60, 64, 67, 72)):
    save(f"pad{i}", bell(note(m), 0.8, 4), 0.55)
save("fail", np.concatenate([sweep(300, 240, 0.25), sweep(230, 150, 0.45)]), 0.4)
for i in range(3):
    save(f"step_tile{i}", step(500, 3500, 0.12, 190 + i * 25), 0.35)
def voice(f0):
    x = t(0.07)
    s = np.sin(2 * np.pi * f0 * x) + 0.45 * np.sin(4 * np.pi * f0 * x) + 0.2 * np.sin(6 * np.pi * f0 * x)
    return env(s, 0.012, 0.03)


for name, f in (("face", 250), ("visor", 520), ("fleur", 400), ("kroll", 170), ("trigon", 700), ("hero", 290), ("core", 80)):
    save(f"voice_{name}", voice(f), 0.3)
print("audio:", len(os.listdir(OUT)))
