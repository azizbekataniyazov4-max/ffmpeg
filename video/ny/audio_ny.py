"""Comedy SFX + bouncy score mixed with the hero's lines for «Я 1 января и я 31 декабря».

Usage: python3 audio_ny.py <out.wav>
"""
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sfxlib import *  # noqa: E402,F403
import render_ny as G  # noqa: E402

tl = G.TLD
DUR = tl["duration"] + 0.3
N = int(DUR * SR)
SC = {s["id"]: s for s in tl["scenes"]}


def T(sid, lt):
    return SC[sid]["start"] + lt


def tt(n):
    return np.arange(n) / SR


def pluck(freq, dur=0.6, bright=0.5):
    n = int(dur * SR)
    p = max(2, int(SR / freq))
    buf = rng.uniform(-1, 1, p)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = bright * 0.5 * (buf[i % p] + buf[(i + 1) % p]) + (1 - bright) * buf[i % p] * 0.996
    return out * 0.35


def pluck_fast(freq, dur=0.5):
    # cheap pluck: decaying harmonics
    n = int(dur * SR)
    t = tt(n)
    s = sum((0.6 ** k) * np.sin(2 * np.pi * freq * (k + 1) * t) * np.exp(-t * (6 + 4 * k)) for k in range(5))
    s[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
    return s * 0.28


def boing(f0=180, f1=520, dur=0.5):
    n = int(dur * SR)
    t = tt(n)
    f = f0 + (f1 - f0) * (1 - np.exp(-t * 18)) + 40 * np.sin(2 * np.pi * 14 * t) * np.exp(-t * 5)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.5) * 0.5


def pop(f=600):
    n = int(0.12 * SR)
    t = tt(n)
    return np.sin(2 * np.pi * (f + 900 * np.exp(-t * 60)) * t) * np.exp(-t * 40) * 0.6


def slide_whistle(f0, f1, dur):
    n = int(dur * SR)
    t = tt(n)
    f = f0 * (f1 / f0) ** (t / dur)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.05 * rng.normal(0, 1, n)
    e = np.minimum(1, t / 0.03) * np.minimum(1, (dur - t) / 0.05)
    return s * e * 0.3


def smack():
    n = int(0.3 * SR)
    t = tt(n)
    s = lp_fast(rng.normal(0, 1, n), 4000) * np.exp(-t * 40) + np.sin(2 * np.pi * 120 * t) * np.exp(-t * 25) * 0.8
    return s * 0.9


def alarm(dur):
    n = int(dur * SR)
    t = tt(n)
    s = (np.sin(2 * np.pi * 2300 * t) + 0.6 * np.sin(2 * np.pi * 3100 * t)) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 22 * t)))
    return s * 0.16


def snore(dur):
    n = int(dur * SR)
    t = tt(n)
    cyc = (t % 1.4) / 1.4
    env = np.where(cyc < 0.55, np.sin(np.pi * cyc / 0.55), 0) ** 2
    s = lp_fast(rng.normal(0, 1, n), 500) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 38 * t)))
    whistle = np.where(cyc >= 0.6, np.sin(np.pi * (cyc - 0.6) / 0.4), 0) * np.sin(2 * np.pi * (900 + 300 * cyc) * t) * 0.12
    return s * env * 0.6 + whistle


def flutter(dur):
    n = int(dur * SR)
    s = np.zeros(n)
    tcur, gap = 0.0, 0.12
    while tcur < dur:
        i = int(tcur * SR)
        k = int(0.02 * SR)
        if i + k < n:
            s[i:i + k] += hp_fast(rng.normal(0, 1, k), 1500) * env_exp(k, 0.004)
        tcur += gap
        gap = max(0.035, gap * 0.93)
    return s * 0.5


def brass(freq, dur=0.6):
    n = int(dur * SR)
    t = tt(n)
    saw = sum(np.sin(2 * np.pi * freq * k * t) / k for k in range(1, 12))
    e = np.minimum(1, t / 0.03) * np.exp(-t * 1.2) * np.minimum(1, (dur - t) / 0.08)
    return lp_fast(saw, 1400) * e * 0.35


def scratch():
    n = int(0.45 * SR)
    t = tt(n)
    f = 300 + 900 * np.abs(np.sin(2 * np.pi * 3.2 * t))
    s = lp_fast(rng.normal(0, 1, n), 2500) * np.sin(2 * np.pi * np.cumsum(f) / SR)
    return s * np.hanning(n) * 0.9


def sad_trombone():
    notes = [(note("D#3"), 0.42), (note("D3"), 0.42), (note("C#3"), 0.42), (note("C3"), 1.4)]
    out = []
    for i, (f, d) in enumerate(notes):
        n = int(d * SR)
        t = tt(n)
        vib = 1 + (0.018 * np.sin(2 * np.pi * 6 * t) * np.minimum(1, t / 0.3) if i == 3 else 0)
        ph = 2 * np.pi * np.cumsum(f * vib) / SR
        saw = sum(np.sin(k * ph) / k for k in range(1, 10))
        e = np.minimum(1, t / 0.05) * np.minimum(1, (d - t) / 0.12)
        out.append(lp_fast(saw, 1000) * e * 0.4)
    return np.concatenate(out)


def bells(dur):
    n = int(dur * SR)
    s = np.zeros(n)
    for k in range(int(dur * 8)):
        i = int(k / 8 * SR)
        m = int(0.08 * SR)
        if i + m < n:
            s[i:i + m] += hp_fast(rng.normal(0, 1, m), 5000) * env_exp(m, 0.02) * (1.0 if k % 2 == 0 else 0.6)
    return s * 0.25


sfx, mus = Bus(N), Bus(N)
PROG = [("C4", "E4", "G4"), ("G3", "B3", "D4"), ("A3", "C4", "E4"), ("F3", "A3", "C4")]


def bouncy(start, end, step=0.25, vel=1.0, bass=True):
    t0, i = start, 0
    while t0 < end - 0.05:
        ch = PROG[(i // 8) % 4]
        nm = ch[[0, 1, 2, 1][i % 4]]
        mus.add(t0, pluck_fast(note(nm) * 2, 0.4), vel * (1.0 if i % 4 == 0 else 0.7))
        if bass and i % 4 == 0:
            mus.add(t0, pluck_fast(note(ch[0]) / 2, 0.7), vel * 1.2)
        t0 += step
        i += 1


n1 = SC["N01"]
L1 = n1["lines"][0]
bouncy(n1["start"], n1["end"])
sfx.add(n1["start"], bells(n1["end"] - n1["start"]), 0.6)
sfx.add(L1["start"] + 1.4, boing(), 0.7)
for i in range(5):
    sfx.add(L1["end"] - 0.2 - G.SC["N01"]["start"] * 0 + i * 0.42, pop(500 + i * 120), 0.8)

n2 = SC["N02"]
sfx.add(T("N02", 0.0), reverb(np.concatenate([lp_fast(rng.normal(0, 1, int(0.3 * SR)), 3000) * np.hanning(int(0.3 * SR)), np.zeros(SR // 2)]), 0.8, 0.3), 0.5)
sfx.add(T("N02", 0.9), alarm(1.6), 1.0)
sfx.add(T("N02", 1.9 + 0.4), slide_whistle(500, 1700, 0.25), 0.8)
sfx.add(T("N02", 1.9 + 0.6), smack(), 1.0)
L2 = n2["lines"][0]
sfx.add(L2["end"] + 0.4, snore(n2["end"] - L2["end"]), 0.8)
bouncy(T("N02", 2.7), n2["end"], step=0.5, vel=0.55, bass=False)

n3 = SC["N03"]
for st in (0.0, 0.45, 0.85, 1.2):
    sfx.add(T("N03", st), lp_fast(rng.normal(0, 1, int(0.25 * SR)), 2500) * np.hanning(int(0.25 * SR)) * 0.8)
sfx.add(T("N03", 1.35), smack() * 0.7 + 0, 0.8)
sfx.add(T("N03", 1.38), pluck_fast(note("E5"), 0.6), 1.2)
bouncy(T("N03", 2.0), n3["end"], step=0.5, vel=0.5, bass=True)
for k in (2.6, 3.4, 4.6):
    sfx.add(T("N03", k), pop(1400) * 0.3)

n4 = SC["N04"]
sfx.add(n4["start"], flutter(1.9), 1.0)
sfx.add(n4["start"] + 0.2, slide_whistle(400, 1500, 1.6), 0.5)
sfx.add(T("N04", 1.9), boom()[: int(1.2 * SR)] * np.linspace(1, 0, int(1.2 * SR)), 1.0)
for i, (f, d) in enumerate(((note("C3"), 0.35), (note("C3"), 0.35), (note("F#2"), 1.2))):
    sfx.add(T("N04", 1.95 + i * 0.32), brass(f, d), 0.9)
sfx.add(T("N04", 2.7 + 0.9), scratch(), 1.0)

n5 = SC["N05"]
sfx.add(T("N05", 0.2), sad_trombone(), 1.0)

vo = Bus(N)
for sc in tl["scenes"]:
    for l in sc["lines"]:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", l["file"], "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
        vo.add(l["start"], np.frombuffer(raw, dtype=np.float32).astype(np.float64))
vox = reverb(vo.x, 0.6, 0.06, seed=11)
env = np.convolve(np.abs(vo.x), np.ones(int(0.2 * SR)) / int(0.2 * SR), mode="same")
duck = 1 - 0.6 * np.clip(env / 0.03, 0, 1)
mix = vox + reverb(mus.x, 1.2, 0.2, seed=3) * duck * 0.45 + reverb(sfx.x, 0.8, 0.12, seed=9) * duck ** 0.5 * 0.75
mix[-int(0.4 * SR):] *= np.linspace(1, 0, int(0.4 * SR))
mix = mix / max(1e-9, np.max(np.abs(mix))) * 0.89
stereo = np.stack([mix, mix], axis=1).astype(np.float32)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                "-af", "loudnorm=I=-14:TP=-1.0:LRA=11", "-ar", str(SR), sys.argv[1]], input=stereo.tobytes(), check=True)
print("audio", round(DUR, 2), "s ->", sys.argv[1])
