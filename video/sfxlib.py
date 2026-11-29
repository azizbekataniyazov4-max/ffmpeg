"""Shared sound synthesis helpers (SFX, piano, pads, reverb)."""
import subprocess
import sys

import numpy as np


SR = 48000
rng = np.random.default_rng(1)




def env_exp(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def lp(x, a):
    """one-pole lowpass, a in (0,1): smaller = darker"""
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a * (x[i] - acc)
        y[i] = acc
    return y


def lp_fast(x, cutoff):
    # FFT brickwall-ish lowpass with soft rolloff
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, len(x))


def hp_fast(x, cutoff):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (cutoff / np.maximum(f, 1)) ** 4)
    return np.fft.irfft(X, len(x))


class Bus:
    def __init__(self, n):
        self.x = np.zeros(n)

    def add(self, t, sig, g=1.0):
        i = int(t * SR)
        n = len(self.x)
        if i >= n:
            return
        j = min(n, i + len(sig))
        self.x[i:j] += sig[: j - i] * g


def reverb(x, secs=1.6, mixk=0.25, seed=5):
    r = np.random.default_rng(seed)
    n = int(secs * SR)
    ir = r.normal(0, 1, n) * np.exp(-np.arange(n) / (secs / 5 * SR))
    ir = lp_fast(ir, 5000)
    ir /= np.sqrt(np.sum(ir ** 2))
    L = len(x) + n
    nfft = 1 << (L - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[: len(x)]
    return x + y * mixk


# ------------------------------------------------------------------ sounds
def knock():
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * (95 - 30 * t) * t) * env_exp(n, 0.05)
    click = lp_fast(rng.normal(0, 1, n), 1800) * env_exp(n, 0.012)
    return (body * 0.9 + click * 0.8)


def tick():
    n = int(0.03 * SR)
    return hp_fast(rng.normal(0, 1, n), 2500) * env_exp(n, 0.003) * 0.6


def creak(dur=1.1, f0=180):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 + 120 * np.sin(2 * np.pi * 0.7 * t) + 40 * rng.normal(0, 1, n).cumsum() / np.sqrt(n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    # stick-slip pulses
    s = (np.sin(ph) > 0.95).astype(float)
    s = lp_fast(s - s.mean(), 3000)
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.7
    return s * e * 3


def boom():
    n = int(2.5 * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * (60 * np.exp(-t * 1.5) + 32) * t) * env_exp(n, 0.6)
    s += lp_fast(rng.normal(0, 1, n), 400) * env_exp(n, 0.15) * 0.6
    return s


def clink(f=2100):
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    s = sum(a * np.sin(2 * np.pi * f * k * t) * env_exp(n, d) for k, a, d in ((1, 1, 0.35), (1.58, 0.6, 0.22), (2.43, 0.45, 0.15), (3.9, 0.3, 0.08)))
    s[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
    return s * 0.5


def crackle(dur):
    n = int(dur * SR)
    s = rng.normal(0, 1, n) * (rng.random(n) < 0.02)
    s = hp_fast(s, 1500) + 0.3 * np.sin(2 * np.pi * 100 * np.arange(n) / SR) * (rng.random(n) < 0.5)
    return s * np.hanning(n) * 0.8


def ping():
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    a = np.sin(2 * np.pi * 1318.5 * t) * env_exp(n, 0.12)
    b = np.sin(2 * np.pi * 1760 * t) * env_exp(n, 0.15)
    b[: int(0.09 * SR)] = 0
    return (a + b) * 0.35


def chirp():
    n = int(rng.uniform(0.05, 0.12) * SR)
    t = np.arange(n) / SR
    f0 = rng.uniform(3000, 4500)
    f = f0 + rng.uniform(-1500, 1500) * t / t[-1]
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.hanning(n) * 0.25


def flaps(dur=1.0):
    n = int(dur * SR)
    s = lp_fast(rng.normal(0, 1, n), 1200)
    m = (np.sin(2 * np.pi * 14 * np.arange(n) / SR) > 0.3).astype(float)
    return s * lp_fast(m, 60) * np.hanning(n) * 0.5


def step():
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 70 * t) * env_exp(n, 0.03) + lp_fast(rng.normal(0, 1, n), 2500) * env_exp(n, 0.01) * 0.5)


def shutter():
    s = np.zeros(int(0.12 * SR))
    for o in (0, int(0.06 * SR)):
        n = int(0.025 * SR)
        s[o:o + n] += hp_fast(rng.normal(0, 1, n), 1500) * env_exp(n, 0.004)
    return s * 0.9


def clank():
    n = int(1.5 * SR)
    t = np.arange(n) / SR
    s = sum(np.sin(2 * np.pi * f * t) * env_exp(n, d) for f, d in ((420, 0.4), (713, 0.25), (1190, 0.12)))
    return lp_fast(s, 1500) * 0.25


def heartbeat():
    s = np.zeros(int(0.6 * SR))
    for o, g in ((0, 1.0), (int(0.22 * SR), 0.7)):
        n = int(0.18 * SR)
        t = np.arange(n) / SR
        s[o:o + n] += np.sin(2 * np.pi * 50 * t) * env_exp(n, 0.05) * g
    return s


def piano(freq, dur=3.0, vel=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for k, a in enumerate((1, 0.5, 0.28, 0.16, 0.09, 0.05), start=1):
        inh = freq * k * (1 + 0.0004 * k * k)
        s += a * np.sin(2 * np.pi * inh * t) * env_exp(n, 1.4 / (1 + 0.5 * k))
    att = int(0.004 * SR)
    s[:att] *= np.linspace(0, 1, att)
    s[-int(0.2 * SR):] *= np.linspace(1, 0, int(0.2 * SR))
    return s * vel * 0.22


def pad(freqs, dur, attack=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for f in freqs:
        for d in (-0.6, 0.0, 0.7):
            s += np.sin(2 * np.pi * (f + d) * t + rng.uniform(0, 6))
    s = lp_fast(s, 1500)
    e = np.minimum(1, t / attack) * np.minimum(1, (dur - t) / 0.8)
    return s * e / len(freqs) * 0.12


def note(name):
    names = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3, "G": -2, "G#": -1, "A": 0, "A#": 1, "B": 2}
    pc, octv = name[:-1], int(name[-1])
    return 440 * 2 ** ((names[pc] + 12 * (octv - 4)) / 12)


