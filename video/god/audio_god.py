"""Mix SFX + score with the voice lines for video 2 («один год»).

Usage: python3 audio_god.py <out.wav>
"""
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sfxlib import *  # noqa: E402,F403
import render_god as G  # noqa: E402

tl = G.TLD
DUR = tl["duration"] + 0.2
N = int(DUR * SR)
SC = {s["id"]: s for s in tl["scenes"]}


def T(sid, lt):
    return SC[sid]["start"] + lt


def buzz(dur=0.45):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.sign(np.sin(2 * np.pi * 160 * t)) * (0.5 + 0.5 * np.sin(2 * np.pi * 30 * t))
    return lp_fast(s, 900) * np.hanning(n) * 0.35


def whoosh(dur=0.25):
    n = int(dur * SR)
    s = rng.normal(0, 1, n)
    X = np.fft.rfft(s)
    f = np.fft.rfftfreq(n, 1 / SR)
    X *= np.exp(-((f - 2500) / 1500) ** 2)
    return np.fft.irfft(X, n) * np.hanning(n) * 1.2


def ringback():
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    s = (np.sin(2 * np.pi * 425 * t)) * (t < 0.7)
    return s * 0.18


def applause(dur):
    n = int(dur * SR)
    s = np.zeros(n)
    for _ in range(int(dur * 120)):
        i = rng.integers(0, n - 2000)
        k = int(rng.uniform(0.004, 0.01) * SR)
        s[i:i + k] += hp_fast(rng.normal(0, 1, k), 800) * env_exp(k, 0.002) * rng.uniform(0.3, 1)
    e = np.minimum(1, np.arange(n) / (0.3 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.8 * SR))
    return s * e * 0.5


sfx, mus, amb = Bus(N), Bus(N), Bus(N)
prog = [["A2", "E3", "A3", "C4", "E4", "C4"], ["F2", "C3", "F3", "A3", "C4", "A3"], ["C3", "G3", "C4", "E4", "G4", "E4"], ["G2", "D3", "G3", "B3", "D4", "B3"]]


def arps(start, end, step=0.5, vel=0.8, ramp=0.0):
    tt, i = start, 0
    while tt < end - 0.1:
        ch = prog[(i // 6) % 4]
        q = (tt - start) / max(0.1, end - start)
        mus.add(tt, piano(note(ch[i % 6]), 2.4, (vel + ramp * q) * (1.0 if i % 6 == 0 else 0.7)))
        tt += step
        i += 1


# Y01: phone buzz, ticks, room tone
for b in (0.15, 0.95):
    sfx.add(T("Y01", b), buzz(), 0.9)
for k in np.arange(1.0, SC["Y01"]["end"], 1.0):
    sfx.add(k, tick(), 0.3)
amb.add(0, lp_fast(rng.normal(0, 1, int(SC["Y01"]["end"] * SR)), 300) * 0.05)
# Y02: boom
sfx.add(T("Y02", 0.0), reverb(np.concatenate([boom(), np.zeros(SR)]), 2.5, 0.6), 0.8)
# Y03: accelerating clock + swipes + pings, lazy piano
y3 = SC["Y03"]
tt = y3["start"]
gap = 0.7
while tt < y3["end"]:
    sfx.add(tt, tick(), 0.45)
    tt += gap
    gap = max(0.12, gap * 0.9)
for k in np.arange(0.5, y3["end"] - y3["start"], 0.9):
    sfx.add(T("Y03", k), whoosh(), 0.35)
for k in (1.6, 3.4, 5.6):
    sfx.add(T("Y03", k), ping(), 0.35)
arps(y3["start"], y3["end"], 0.6, 0.55)
# Y04: silence, heartbeat on 100, soft notes on the grid
y4 = SC["Y04"]
for k in np.arange(1.2, 3.6, 0.9):
    sfx.add(T("Y04", k), heartbeat(), 0.5)
sfx.add(T("Y04", 1.2), boom()[: int(0.8 * SR)] * np.linspace(1, 0, int(0.8 * SR)), 0.5)
for i, nm in enumerate(["A3", "E4", "C4", "A4", "G4", "E4", "C4", "A3", "F3", "C4", "E4", "A4"]):
    mus.add(T("Y04", 1.8 + i * 0.75), piano(note(nm), 3.0, 0.7))
# Y05: rising music + action sounds
y5 = SC["Y05"]
arps(y5["start"], y5["end"], 0.25, 0.5, 0.45)
mus.add(y5["start"], pad([note("A2"), note("E3"), note("C4")], y5["end"] - y5["start"] + 0.5, 2.0), 1.0)
cuts = [l["start"] - 0.15 for l in y5["lines"]]
for k in (0.4, 1.9):
    sfx.add(cuts[0] + k * 0.7, reverb(clank(), 1.2, 0.4), 0.45)
sfx.add(cuts[1] + 0.05, ringback(), 0.8)
sfx.add(cuts[3] + 0.5, step() * 0.6, 0.5)
sfx.add(cuts[4], applause(y5["end"] - cuts[4] + 0.6), 0.9)
# Y06: quiet, sparkle when the timer breaks, final chord
y6 = SC["Y06"]
for i in range(10):
    sfx.add(y6["lines"][0]["start"] + 0.5 + i * 0.05, chirp() * 0.6, 0.4)
L6 = y6["lines"][-1]
mus.add(y6["start"], pad([note("A2"), note("E3"), note("A3")], L6["end"] - y6["start"] + 0.5, 1.5), 0.8)
mus.add(L6["end"] + 0.1, sum(piano(note(nm), 5.0, 0.9) for nm in ("F2", "C3", "A3", "C4", "E4", "A4")), 0.8)

# voices
vo = Bus(N)
for sc in tl["scenes"]:
    for l in sc["lines"]:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", l["file"], "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
        vo.add(l["start"], np.frombuffer(raw, dtype=np.float32).astype(np.float64))
vox = reverb(vo.x, 0.9, 0.08, seed=11)
env = np.convolve(np.abs(vo.x), np.ones(int(0.25 * SR)) / int(0.25 * SR), mode="same")
duck = 1 - 0.55 * np.clip(env / 0.03, 0, 1)
mix = vox + reverb(mus.x, 2.2, 0.35, seed=3) * duck * 0.55 + reverb(sfx.x, 1.2, 0.18, seed=9) * 0.7 + amb.x * 0.8
mix[-int(0.5 * SR):] *= np.linspace(1, 0, int(0.5 * SR))
mix = mix / max(1e-9, np.max(np.abs(mix))) * 0.89
stereo = np.stack([mix, mix], axis=1).astype(np.float32)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                "-af", "loudnorm=I=-14:TP=-1.0:LRA=11", "-ar", str(SR), sys.argv[1]], input=stereo.tobytes(), check=True)
print("audio", round(DUR, 2), "s ->", sys.argv[1])
