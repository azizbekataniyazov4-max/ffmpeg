"""«Я 1 января и я 31 декабря» — cartoon short with a volumetric-shaded character.

Reuses the canvas/post engine from ../render.py.
Usage: python3 render_ny.py <first_frame> <last_frame_exclusive> <out.mp4>
       python3 render_ny.py --still <t> <out.png>
"""
import functools
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import render as R  # noqa: E402
import timeline as TL  # noqa: E402
from render import W, H, FPS, Cam, mix, dim, ease, clamp01, seg01, font, subtitle  # noqa: E402

CFG = {
    "N01": {"pre": 0.4, "gaps": {}, "post": 2.4},
    "N02": {"pre": 2.6, "gaps": {}, "post": 1.3},
    "N03": {"pre": 2.2, "gaps": {}, "post": 1.6},
    "N04": {"pre": 4.0, "gaps": {}, "post": 0.7},
    "N05": {"pre": 4.0, "gaps": {}, "post": 0.0},
}
TLD = TL.build(CFG, list(CFG))
SC = {s["id"]: s for s in TLD["scenes"]}
R.SPK_COL["hero"] = (255, 196, 92)

SKIN = (255, 204, 166)
HOODIE = (236, 98, 62)
PANTS_C = (72, 82, 112)
SHOE = (246, 246, 250)
HAIR_C = (112, 70, 42)
INK = (40, 26, 30)
YEL, ORA, RED_, BLUE_, GREEN_ = (255, 212, 90), (242, 166, 90), (255, 96, 96), (141, 184, 255), (124, 242, 154)

# ---------------------------------------------------------------- lip-sync envelope
_ENV = []
for sc in TLD["scenes"]:
    for l in sc["lines"]:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", l["file"], "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True).stdout
        x = np.frombuffer(raw, np.float32)
        hop = 16000 // FPS
        rms = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2)) for i in range(0, len(x), hop)])
        rms = rms / (rms.max() + 1e-9)
        _ENV.append((l["start"], rms))


def talk_at(T):
    for st, env in _ENV:
        i = int((T - st) * FPS)
        if 0 <= i < len(env):
            return float(env[i])
    return 0.0


# ---------------------------------------------------------------- volumetric shading
LIGHT = np.array([-0.45, -0.62, 0.64])
LIGHT = LIGHT / np.linalg.norm(LIGHT)
HALF = LIGHT + np.array([0, 0, 1.0])
HALF = HALF / np.linalg.norm(HALF)


STYLE = os.environ.get("NY_STYLE", "2d")


@functools.lru_cache(maxsize=4096)
def flat_sprite(a, b, rot, col, ow, ss=2):
    """Flat 2D cel sprite: ink outline, base fill, one hard shadow, small highlight."""
    a, b = max(a, 2), max(b, 2)
    th = math.radians(rot)
    ext = int(math.ceil(max(a, b) + ow)) + 2
    n = 2 * ext * ss
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    x = (xx + 0.5) / ss - ext
    y = (yy + 0.5) / ss - ext
    c, s_ = math.cos(th), math.sin(th)

    def r_of(px, py, aa, bb):
        u = (px * c + py * s_) / aa
        v = (-px * s_ + py * c) / bb
        return np.sqrt(u * u + v * v)

    r_in = r_of(x, y, a, b)
    r_out = r_of(x, y, a + ow, b + ow)
    inside = r_in <= 1
    ink = (r_out <= 1) & ~inside
    lit = r_of(x + 0.28 * a, y + 0.34 * b, a * 1.12, b * 1.12) <= 1
    hi = r_of(x + 0.42 * a, y + 0.5 * b, a * 0.2, b * 0.13) <= 1
    base = np.array(col, np.float32)
    shade = base * 0.74 + np.array([40, 30, 90], np.float32) * 0.1
    rgb = np.where(lit[..., None], base, shade)
    rgb = np.where((hi & inside)[..., None], base * 0.4 + 255 * 0.6, rgb)
    rgb = np.where(ink[..., None], np.array([34, 22, 30], np.float32), rgb)
    alpha = (inside | ink).astype(np.float32)
    img = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    im = Image.fromarray(img, "RGBA").resize((2 * ext, 2 * ext), Image.LANCZOS)
    return im, ext


def blob_sprite(a, b, rot, col, ss=2, ow=4):
    if STYLE == "2d":
        return flat_sprite(a, b, rot, col, ow)
    return blob_sprite_3d(a, b, rot, col)


@functools.lru_cache(maxsize=4096)
def blob_sprite_3d(a, b, rot, col, ss=2):
    """Shaded ellipsoid sprite (RGBA), semi-axes a,b in px, rotated rot degrees."""
    a, b = max(a, 2), max(b, 2)
    th = math.radians(rot)
    ext = int(math.ceil(max(a, b))) + 2
    n = 2 * ext * ss
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    x = (xx + 0.5) / ss - ext
    y = (yy + 0.5) / ss - ext
    c, s = math.cos(th), math.sin(th)
    u = (x * c + y * s) / a
    v = (-x * s + y * c) / b
    r2 = u * u + v * v
    inside = r2 <= 1.0
    nz = np.sqrt(np.clip(1 - r2, 0, 1))
    # normal in local -> world
    nu, nv = u, v
    nx = nu * c - nv * s
    ny = nu * s + nv * c
    nrm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nzn = nx / nrm, ny / nrm, nz / nrm
    diff = np.clip(nx * LIGHT[0] + ny * LIGHT[1] + nzn * LIGHT[2], 0, 1)
    spec = np.clip(nx * HALF[0] + ny * HALF[1] + nzn * HALF[2], 0, 1) ** 38
    rim = (1 - nzn) ** 2.6
    base = np.array(col, np.float32)
    shadow = base * 0.42 * 0.75 + np.array([46, 52, 96], np.float32) * 0.25
    rgb = shadow[None, None, :] + (base - shadow)[None, None, :] * (diff[..., None] ** 0.9) * 1.08
    rgb += spec[..., None] * 120
    rgb += rim[..., None] * np.array([255, 200, 170], np.float32) * 0.18
    alpha = np.clip((1 - np.sqrt(r2)) * min(a, b) * ss * 0.9, 0, 1) * inside
    img = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    im = Image.fromarray(img, "RGBA").resize((2 * ext, 2 * ext), Image.LANCZOS)
    return im, ext


class Layer:
    """2x supersampled RGBA layer for crisp, anti-aliased character drawing (screen coords)."""
    SS = 2

    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0 = int(x0), int(y0)
        self.w, self.h = max(1, int(x1 - x0)), max(1, int(y1 - y0))
        self.img = Image.new("RGBA", (self.w * self.SS, self.h * self.SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def L(self, x, y):
        return ((x - self.x0) * self.SS, (y - self.y0) * self.SS)

    def blob(self, x, y, a, b, rot, col):
        q = lambda v: max(2, int(round(v * self.SS / 2)) * 2 / self.SS * self.SS)  # quantize for cache hits
        aa, bb = q(a), q(b)
        sp, ext = blob_sprite(int(aa), int(bb), int(round(rot / 3) * 3) % 360, col, ow=7)
        px, py = self.L(x, y)
        self.img.alpha_composite(sp, (int(px - ext), int(py - ext)))

    def capsule(self, p0, p1, r, col):
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        ang = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
        self.blob(mx, my, L / 2 + r * 0.75, r, ang, col)

    def ell(self, x, y, rx, ry, fill=None, outline=None, width=0):
        a, b = self.L(x - rx, y - ry), self.L(x + rx, y + ry)
        self.d.ellipse([a[0], a[1], b[0], b[1]], fill=fill, outline=outline, width=int(width * self.SS))

    def overlay(self, draw_fn, x0, y0, x1, y1):
        """Draw translucent shapes on a patch and alpha-composite it (PIL does not blend on RGBA)."""
        a, b = self.L(x0, y0), self.L(x1, y1)
        ax, ay = int(max(0, a[0])), int(max(0, a[1]))
        bx, by = int(min(self.img.width, b[0])), int(min(self.img.height, b[1]))
        if bx <= ax or by <= ay:
            return
        patch = Image.new("RGBA", (bx - ax, by - ay), (0, 0, 0, 0))
        draw_fn(ImageDraw.Draw(patch), ax, ay)
        self.img.alpha_composite(patch, (ax, ay))

    def ell_a(self, x, y, rx, ry, rgba):
        def f(d, ox, oy):
            a, b = self.L(x - rx, y - ry), self.L(x + rx, y + ry)
            d.ellipse([a[0] - ox, a[1] - oy, b[0] - ox, b[1] - oy], fill=rgba)
        self.overlay(f, x - rx, y - ry, x + rx, y + ry)

    def chord_a(self, x, y, rx, ry, a0, a1, rgba):
        def f(d, ox, oy):
            a, b = self.L(x - rx, y - ry), self.L(x + rx, y + ry)
            d.chord([a[0] - ox, a[1] - oy, b[0] - ox, b[1] - oy], a0, a1, fill=rgba)
        self.overlay(f, x - rx, y - ry, x + rx, y + ry)

    def poly(self, pts, fill):
        self.d.polygon([self.L(*p) for p in pts], fill=fill)

    def line(self, pts, col, w):
        P = [self.L(*p) for p in pts]
        ww = int(w * self.SS)
        self.d.line(P, fill=col, width=ww, joint="curve")
        for x, y in (P[0], P[-1]):
            self.d.ellipse([x - ww / 2, y - ww / 2, x + ww / 2, y + ww / 2], fill=col)

    def arc(self, x, y, r, a0, a1, col, w):
        a, b = self.L(x - r, y - r), self.L(x + r, y + r)
        self.d.arc([a[0], a[1], b[0], b[1]], a0, a1, fill=col, width=int(w * self.SS))

    def chord(self, x, y, rx, ry, a0, a1, fill):
        a, b = self.L(x - rx, y - ry), self.L(x + rx, y + ry)
        self.d.chord([a[0], a[1], b[0], b[1]], a0, a1, fill=fill)

    def paste_to(self, cv):
        im = self.img.resize((self.w, self.h), Image.LANCZOS)
        cv.img.paste(im, (self.x0, self.y0), im)


# ---------------------------------------------------------------- the hero
def rot(p, c, deg):
    th = math.radians(deg)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * math.cos(th) - y * math.sin(th), c[1] + x * math.sin(th) + y * math.cos(th))


def dirv(a):
    r = math.radians(a)
    return (math.sin(r), math.cos(r))


DEFAULT_POSE = dict(tilt=0, head=0, la=-20, le=-10, ra=20, re=10, ll=-6, lk=0, rl=6, rk=0, sit=False, rstretch=1.0)
DEFAULT_EXPR = dict(lidL=0.0, lidR=0.0, look=(0, 0), brow=0.0, browL=None, browR=None, mouth="smile", open=0.0,
                    pupil=1.0, blush=0.35, stubble=0.0, sweat=0.0, phone=False, phone_hand="r", thumb=False, finger=False)


def hero(cv, hip, s, pose=None, expr=None, shadow=True, blanket=None):
    """Draw the hero. hip in world coords, s = scale. Returns dict of screen points."""
    P = dict(DEFAULT_POSE, **(pose or {}))
    E = dict(DEFAULT_EXPR, **(expr or {}))
    hx, hy = cv.cam.p(*hip)
    s = cv.cam.s(s)
    tilt = P["tilt"]
    c = (hx, hy)

    def Lp(x, y):  # local (relative to hip, y up negative) -> screen
        return rot((hx + x * s, hy + y * s), c, tilt)

    body = Lp(0, -100)
    head_c = Lp(0, -352)
    head_c = rot(head_c, body, P["head"] * 0.4)
    hr = 128 * s
    fs = 1.0  # face scale
    lay = Layer(hx - 560 * s, hy - 640 * s, hx + 560 * s, hy + 360 * s)
    # ground shadow
    if shadow and not P["sit"]:
        cv.ellipse(hip[0], hip[1] + 228 * s / cv.cam.z, 150 * s / cv.cam.z, 26 * s / cv.cam.z, fill=(0, 0, 0), alpha=70)

    def limb(base, a1, a2, l1, l2, r, col, end_col, end_r, end_ab=None):
        v1 = dirv(a1 - tilt)  # limb angles live in the body frame (body rotates by tilt)
        j = (base[0] + v1[0] * l1 * s, base[1] + v1[1] * l1 * s)
        v2 = dirv(a1 + a2 - tilt)
        e = (j[0] + v2[0] * l2 * s, j[1] + v2[1] * l2 * s)
        if STYLE == "2d":
            lay.line([base, j, e], (34, 22, 30, 255), 2 * r * s + 7)
            lay.line([base, j, e], (*col, 255), 2 * r * s)
            lay.line([(base[0] - 4 * s, base[1] + r * s * 0.5), (j[0] - 4 * s, j[1] + r * s * 0.5)], (*dim(col, 0.78), 255), r * s * 0.7)
        else:
            lay.capsule(base, j, r * s, col)
            lay.capsule(j, e, r * s * 0.95, col)
            lay.blob(j[0], j[1], r * s * 1.02, r * s * 1.02, 0, col)
        if end_ab:
            lay.blob(e[0] + v2[0] * 10 * s, e[1] + v2[1] * 6 * s, end_ab[0] * s, end_ab[1] * s, (a1 + a2 + tilt) * 0 + 0, end_col)
        else:
            lay.blob(e[0], e[1], end_r * s, end_r * s, 0, end_col)
        return j, e

    # legs
    if P["sit"]:
        pass
    for side, a, k in ((-1, P["ll"], P["lk"]), (1, P["rl"], P["rk"])):
        limb(Lp(side * 30, -14), a, k, 80, 74, 27, PANTS_C, SHOE, 0, end_ab=(36, 21))
    # torso: clean rounded hoodie (capsule) with waistband, zip line, hood collar
    # chibi torso: narrow shoulders, soft round belly (pear shape)
    torso = []
    for i in range(48):
        u = i / 48 * 2 * math.pi
        yy = -105 - 95 * math.cos(u)
        top = (yy - -200) / 190  # 0 at shoulders .. 1 at hips
        ww = 50 + 26 * math.sin(min(1, max(0, top)) * math.pi * 0.62)
        torso.append(Lp(ww * math.sin(u), yy))
    tc = Lp(0, -105)
    lay.poly([(tc[0] + (x - tc[0]) * 1.0 + (3.5 if x > tc[0] else -3.5), tc[1] + (y - tc[1]) + (3.5 if y > tc[1] else -3.5)) for x, y in torso], (*INK, 255))
    lay.poly(torso, (*HOODIE, 255))
    sh0, sh1 = Lp(-38, -50), Lp(-32, -150)
    lay.line([sh0, sh1], (*dim(HOODIE, 0.86), 255), 30 * s)
    wb0, wb1 = Lp(-62, -16), Lp(62, -16)
    lay.line([wb0, wb1], (*INK, 255), 26 * s + 6)
    lay.line([wb0, wb1], (*dim(HOODIE, 0.8), 255), 26 * s)
    lay.line([Lp(0, -196), Lp(0, -24)], (*dim(HOODIE, 0.62), 255), 4 * s)
    pk0, pk1 = Lp(-34, -64), Lp(34, -64)
    lay.line([pk0, pk1], (*INK, 255), 34 * s + 5)
    lay.line([pk0, pk1], (*dim(HOODIE, 0.9), 255), 34 * s)
    # neck + hood collar
    n0, n1 = Lp(0, -196), Lp(0, -246)
    lay.line([n0, n1], (*INK, 255), 30 * s + 6)
    lay.line([n0, n1], (*dim(SKIN, 0.86), 255), 30 * s)
    hood = Lp(0, -200)
    lay.blob(hood[0], hood[1], 64 * s, 20 * s, tilt, dim(HOODIE, 0.78))
    for side in (-1, 1):
        a0, a1 = Lp(side * 14, -195), Lp(side * 16, -158)
        lay.line([a0, a1], (250, 240, 236, 255), 5 * s)
    # head
    hrot = tilt + P["head"]
    def H(dx, dy):
        return rot((head_c[0] + dx * s, head_c[1] + dy * s), head_c, hrot)
    for side in (-1, 1):  # ears: big, sticking out at cheek level
        ex, ey = H(side * 122, 22)
        lay.blob(ex, ey, 24 * s, 36 * s, hrot + side * 12, SKIN)
        ix, iy = H(side * 124, 24)
        lay.ell_a(ix, iy, 10 * s, 18 * s, (*dim(SKIN, 0.78), 255))
    # chibi head: round dome on top, wide soft cheeks/jaw, flattish bottom
    def head_pts(grow=0.0):
        pts = []
        for i in range(72):
            u = i / 72 * 2 * math.pi
            cu, su = math.cos(u), math.sin(u)
            if cu >= 0:  # lower half: squarer
                n = 2.7
                a, b = 120 + grow, 104 + grow
            else:
                n = 2.0
                a, b = 116 + grow, 136 + grow
            x = a * math.copysign(abs(su) ** (2 / n), su)
            y = b * math.copysign(abs(cu) ** (2 / n), cu)
            pts.append(H(x, y))
        return pts
    lay.poly(head_pts(4.5 / max(s, 0.05)), (*INK, 255))
    lay.poly(head_pts(), (*SKIN, 255))
    # neat short haircut sized for the big head
    cx, cy = H(4, -82)
    lay.blob(cx, cy, 124 * s, 70 * s, hrot - 4, HAIR_C)
    fx, fy = H(-34, -94)
    lay.blob(fx, fy, 88 * s, 30 * s, hrot - 14, HAIR_C)
    qx, qy = H(58, -100)
    lay.blob(qx, qy, 62 * s, 40 * s, hrot + 24, HAIR_C)
    for side in (-1, 1):
        sx, sy = H(side * 112, -46)
        lay.blob(sx, sy, 11 * s, 28 * s, hrot, HAIR_C)
    face(lay, H(0, 20), hr, s * fs, hrot, E)
    if blanket:
        blanket(lay, s)
    # arms on top
    hands = {}
    for side, a, e, key in ((-1, P["la"], P["le"], "l"), (1, P["ra"], P["re"], "r")):
        sh = Lp(side * 56, -180)
        k = P["rstretch"] if key == "r" else 1.0
        j, hnd = limb(sh, a, e, 84 * k, 78 * k, 18 / (k ** 0.35), HOODIE, SKIN, 19)
        hands[key] = hnd
    if E["phone"]:
        hx2, hy2 = hands[E["phone_hand"]]
        lay.poly([(hx2 - 34 * s, hy2 - 70 * s), (hx2 + 34 * s, hy2 - 70 * s), (hx2 + 34 * s, hy2 + 40 * s), (hx2 - 34 * s, hy2 + 40 * s)], (24, 26, 36, 255))
        lay.poly([(hx2 - 28 * s, hy2 - 62 * s), (hx2 + 28 * s, hy2 - 62 * s), (hx2 + 28 * s, hy2 + 32 * s), (hx2 - 28 * s, hy2 + 32 * s)], (110, 170, 255, 255))
        lay.blob(hx2, hy2 + 10 * s, 30 * s, 30 * s, 0, SKIN)
        cv.gcircle(*cv_inv(cv, hx2, hy2), 120 * s / cv.cam.z, (110, 170, 255), 0.18 if STYLE == "2d" else 0.5)
    if E["thumb"]:
        hx2, hy2 = hands["r"]
        lay.blob(hx2 + 4 * s, hy2 - 38 * s, 13 * s, 26 * s, 0, SKIN)
    if E["finger"]:
        hx2, hy2 = hands["r"]
        lay.blob(hx2 + 2 * s, hy2 - 42 * s, 11 * s, 30 * s, 0, SKIN)
    lay.paste_to(cv)
    return dict(head=head_c, hr=hr, hands=hands, body=body)


def cv_inv(cv, x, y):
    return ((x - W / 2 - cv.cam.sx) / cv.cam.z + cv.cam.cx, (y - H / 2 - cv.cam.sy) / cv.cam.z + cv.cam.cy)


def face(lay, hc, hr, s, hrot, E):
    def F(dx, dy):
        return rot((hc[0] + dx * s, hc[1] + dy * s), hc, hrot)

    # blush
    if E["blush"] > 0:
        for side in (-1, 1):
            x, y = F(side * 78, 40)
            lay.ell_a(x, y, 26 * s, 15 * s, (255, 120, 130, int(110 * E["blush"])))
    if E["stubble"] > 0:
        rs = np.random.RandomState(3)
        for _ in range(70):
            u, v = rs.uniform(-1, 1), rs.uniform(0, 1)
            if u * u + v * v > 1:
                continue
            x, y = F(u * 86, 50 + v * 46)
            lay.ell_a(x, y, 2.6 * s, 2.6 * s, (90, 58, 44, int(200 * E["stubble"])))
    # eyes
    lx, ly = E["look"]
    for side, lid in ((-1, E["lidL"]), (1, E["lidR"])):
        ex, ey = F(side * 46, -12)
        rx, ry = 24 * s * (1 + 0.2 * (E["pupil"] - 1)), 29 * s * (1 + 0.3 * (E["pupil"] - 1))
        lay.ell(ex, ey, rx, ry, fill=(255, 255, 255, 255), outline=(*INK, 255), width=3 * s)
        pr = 14 * s * min(1.2, E["pupil"]) if E["pupil"] >= 1 else 14 * s * E["pupil"]
        px, py = ex + lx * rx * 0.42, ey + ly * ry * 0.4
        lay.ell(px, py, pr * 1.05, pr * 1.12, fill=(58, 38, 28, 255))
        lay.ell(px, py, pr * 0.6, pr * 0.64, fill=(16, 10, 10, 255))
        lay.ell(px - pr * 0.4, py - pr * 0.5, pr * 0.34, pr * 0.34, fill=(255, 255, 255, 255))
        if lid > 0:  # eyelid: the top segment of the eye, cut by the lid line
            k = max(-0.999, min(0.999, -1 + 2 * lid))
            ph = math.degrees(math.asin(k))
            a1, a2 = 180 - ph, 360 + ph
            if lid >= 0.999:
                a1, a2 = 0, 360
            lay.chord(ex, ey, rx + 4 * s, ry + 4 * s, a1, a2, (*SKIN, 255))
            yl = ey + k * (ry + 4 * s)
            xl = math.sqrt(max(0.0, 1 - k * k)) * (rx + 4 * s)
            lay.line([(ex - xl, yl), (ex + xl, yl)], (*INK, 255), 4 * s)
        # brows
        b = E["browL"] if side == -1 and E["browL"] is not None else (E["browR"] if side == 1 and E["browR"] is not None else E["brow"])
        # brow: +1 = raised/surprised, -1 = angry/determined
        inner_y = -64 + (-14 * b) + (8 if b < 0 else 0) * -b
        outer_y = -66 + (-10 * b) - (10 if b < 0 else 0) * -b
        p0 = F(side * 20, inner_y - 8 * max(0, -b) * -1 + 10 * max(0, -b))
        p1 = F(side * 74, outer_y - 10 * max(0, -b))
        lay.line([p0, p1], (*dim(HAIR_C, 0.55), 255), 9 * s)
    # nose: small clean hook
    lay.arc(*F(4, 14), 12 * s, 20, 140, (*dim(SKIN, 0.62), 255), 5 * s)
    # mouth
    mx, my = F(0, 66)
    m, o = E["mouth"], E["open"]
    if o > 0.06 or m in ("o", "shock"):
        oo = max(o, 0.5 if m in ("o", "shock") else 0)
        w = (32 if m in ("o", "shock") else 44) * s
        hgt = (8 + 30 * oo) * s
        lay.ell(mx, my + hgt * 0.3, w * (0.8 if m in ("o", "shock") else 1), hgt, fill=(*INK, 255))
        lay.ell(mx, my + hgt * 0.75, w * 0.55, hgt * 0.42, fill=(230, 100, 110, 255))
        if m != "shock":
            lay.chord(mx, my + hgt * 0.3, w * 0.8, hgt, 200, 340, (255, 255, 255, 255))
    elif m == "smile":
        lay.arc(mx, my - 26 * s, 44 * s, 25, 155, (*INK, 255), 7 * s)
    elif m == "grin":
        lay.chord(mx, my - 22 * s, 56 * s, 46 * s, 10, 170, (*INK, 255))
        lay.chord(mx, my - 22 * s, 48 * s, 30 * s, 15, 165, (255, 255, 255, 255))
    elif m == "flat":
        lay.line([F(-26, 70), F(26, 70)], (*INK, 255), 7 * s)
    elif m == "sleepy":
        lay.arc(mx, my + 24 * s, 24 * s, 200, 340, (*INK, 255), 6 * s)
    if E["sweat"] > 0:
        x, y = F(110, -70)
        lay.blob(x, y + 20 * s * E["sweat"], 12 * s, 18 * s, 0, (150, 210, 255))


def blink(t, period=3.1, off=0.0):
    q = (t + off) % period
    return 1.0 if q < 0.12 else 0.0


# ---------------------------------------------------------------- sets
def vgrad(cv, x0, y0, x1, y1, c0, c1, n=24):
    for k in range(n):
        cv.rect(x0, y0 + (y1 - y0) * k / n, x1, y0 + (y1 - y0) * (k + 1) / n + 1, fill=mix(c0, c1, k / (n - 1)))


def shaded(cv, x, y, a, b, col, rotd=0):
    sx, sy = cv.cam.p(x, y)
    sp, ext = blob_sprite(max(2, int(cv.cam.s(a))), max(2, int(cv.cam.s(b))), int(rotd) % 360, col)
    cv.img.paste(sp, (int(sx - ext), int(sy - ext)), sp)


def tree(cv, x, y, t, scale=1.0):
    cv.ellipse(x, y + 30, 230 * scale, 30 * scale, fill=(0, 0, 0), alpha=70)
    cv.rect(x - 30 * scale, y - 60 * scale, x + 30 * scale, y + 20 * scale, fill=(110, 70, 44))
    layers = [(y - 40, 250, 230), (y - 230, 200, 210), (y - 400, 150, 180), (y - 540, 100, 150)]
    for i, (yy, w, h) in enumerate(layers):
        yy = y + (yy - y) * scale
        w, h = w * scale, h * scale
        cv.poly([(x - w, yy), (x + w, yy), (x, yy - h)], fill=(30, 110, 70))
        cv.poly([(x - w, yy), (x - w * 0.15, yy), (x, yy - h)], fill=(22, 86, 56))
        cv.poly([(x + w * 0.05, yy), (x + w, yy), (x, yy - h)], fill=(44, 140, 88))
    random.seed(4)
    cols = [(255, 80, 90), (255, 212, 90), (120, 180, 255), (255, 150, 220), (130, 240, 160)]
    for i in range(26):
        yy = y - random.uniform(60, 640) * scale
        span = (1 - (y - yy) / (720 * scale)) * 230 * scale
        xx = x + random.uniform(-span, span) * 0.85
        c = cols[i % len(cols)]
        if i % 2:
            shaded(cv, xx, yy, 18 * scale, 18 * scale, c)
        on = 0.5 + 0.5 * math.sin(t * 4 + i * 1.7)
        cv.circle(xx, yy, 6 * scale, fill=mix(c, (255, 255, 255), 0.5))
        cv.gcircle(xx, yy, 26 * scale, c, 0.5 + 0.6 * on)
    random.seed()
    sx, sy = x, y - 720 * scale
    pts = [(sx + math.cos(math.radians(-90 + k * 36)) * (40 if k % 2 == 0 else 17) * scale,
            sy + math.sin(math.radians(-90 + k * 36)) * (40 if k % 2 == 0 else 17) * scale) for k in range(10)]
    cv.poly(pts, fill=(255, 214, 90))
    cv.gcircle(sx, sy, 110 * scale, (255, 200, 90), 1.0 + 0.3 * math.sin(t * 3))


def gift(cv, x, y, w, h, col, rib):
    cv.ellipse(x + w / 2, y + 4, w * 0.6, 14, fill=(0, 0, 0), alpha=60)
    cv.rect(x, y - h, x + w, y, fill=col, r=8)
    cv.rect(x, y - h, x + w * 0.25, y, fill=dim(col, 0.8), r=8)
    cv.rect(x + w / 2 - 10, y - h, x + w / 2 + 10, y, fill=rib)
    cv.rect(x - 6, y - h - 10, x + w + 6, y - h + 16, fill=dim(col, 1.1), r=6)
    cv.ellipse(x + w / 2 - 24, y - h - 18, 24, 14, outline=rib, width=8)
    cv.ellipse(x + w / 2 + 24, y - h - 18, 24, 14, outline=rib, width=8)


def snow(cv, t, n=60, x0=0, x1=W, y0=0, y1=H, seed=1):
    random.seed(seed)
    for i in range(n):
        x = random.uniform(x0, x1)
        sp = random.uniform(40, 110)
        y = y0 + (random.uniform(0, 1) * (y1 - y0) + t * sp) % (y1 - y0)
        cv.circle(x + math.sin(t * 1.5 + i) * 10, y, random.uniform(3, 7), fill=(255, 255, 255), alpha=200)
    random.seed()


def living_room(cv, t, festive=1.0):
    vgrad(cv, -600, -400, 1700, 1380, (40, 34, 80), (84, 54, 96))
    # wallpaper dots
    for i in range(-6, 18):
        for j in range(0, 16):
            cv.circle(i * 90 + (45 if j % 2 else 0), j * 90, 5, fill=(110, 80, 130), alpha=120)
    # window with snowy night
    cv.rect(640, 260, 1000, 760, fill=(22, 18, 40), r=14)
    vgrad(cv, 656, 276, 984, 744, (20, 30, 76), (60, 70, 140), 10)
    snow(cv, t, 26, 656, 984, 276, 744, seed=8)
    cv.line([(820, 276), (820, 744)], (22, 18, 40), 12, caps=False)
    cv.line([(656, 510), (984, 510)], (22, 18, 40), 12, caps=False)
    # garland across the top
    if festive > 0:
        pts = [(x, 120 + 50 * math.sin(x / 1080 * math.pi * 2.0) ** 2) for x in range(-200, 1300, 20)]
        cv.line(pts, (30, 100, 60), 14)
        for k, (x, y) in enumerate(pts[::3]):
            c = [(255, 80, 90), (255, 212, 90), (120, 180, 255), (130, 240, 160)][k % 4]
            on = 0.5 + 0.5 * math.sin(t * 5 + k * 1.3)
            cv.circle(x, y + 16, 9, fill=mix(c, (255, 255, 255), 0.4 * on))
            cv.gcircle(x, y + 16, 30, c, 0.4 + 0.6 * on)
    # floor
    vgrad(cv, -600, 1380, 1700, 2400, (120, 76, 54), (70, 42, 34), 10)
    for i in range(-8, 20):
        cv.line([(i * 140, 1380), (i * 140 - 160, 2400)], (96, 60, 44), 4, caps=False)
    cv.ellipse(560, 1640, 520, 110, fill=(150, 50, 70), alpha=200)
    cv.ellipse(560, 1640, 450, 85, fill=(180, 70, 90), alpha=160)


def couch(cv, dusty=0.0):
    shaded(cv, 520, 1290, 470, 150, (70, 120, 190))
    shaded(cv, 520, 1430, 480, 90, (60, 106, 172))
    shaded(cv, 90, 1340, 90, 150, (64, 112, 180))
    shaded(cv, 960, 1340, 90, 150, (64, 112, 180))
    cv.rect(110, 1500, 140, 1560, fill=(40, 30, 30))
    cv.rect(900, 1500, 930, 1560, fill=(40, 30, 30))


def books(cv, x, y, cob=1.0):
    cols = [(200, 70, 70), (70, 130, 200), (240, 190, 80), (90, 170, 110)]
    for i in range(4):
        cv.rect(x - 90 + (i % 2) * 8, y - (i + 1) * 34, x + 90 - (i % 2) * 6, y - i * 34 - 2, fill=cols[i], r=6)
        cv.rect(x - 86 + (i % 2) * 8, y - (i + 1) * 34 + 6, x + 70 - (i % 2) * 6, y - (i + 1) * 34 + 12, fill=(250, 245, 235), alpha=200)
    if cob > 0:
        cx, cy = x + 90, y - 136
        for k in range(5):
            cv.line([(cx, cy), (cx - 60 + k * 30, cy + 70)], (230, 230, 240), 2, alpha=int(170 * cob))
        for r in (20, 40, 60):
            cv.arc(cx, cy, r, 100, 170, (230, 230, 240), 2, alpha=int(150 * cob))


def sports(cv, x, y):
    # dumbbell + sneakers + folded jersey
    cv.ellipse(x, y + 8, 120, 16, fill=(0, 0, 0), alpha=60)
    cv.rect(x - 70, y - 14, x + 70, y - 2, fill=(160, 160, 170))
    shaded(cv, x - 80, y - 8, 22, 40, (60, 60, 70))
    shaded(cv, x + 80, y - 8, 22, 40, (60, 60, 70))
    shaded(cv, x + 230, y - 20, 70, 26, (240, 240, 248))
    cv.rect(x + 160, y - 14, x + 300, y, fill=(255, 90, 90), r=6)
    cv.rect(x - 290, y - 50, x - 140, y, fill=(80, 200, 140), r=10)
    cv.wtext(x - 215, y - 25, "SPORT", 26, (20, 60, 40), name="display8")


def goals_paper(cv, x, y, rotd=-8, crumpled=False):
    pts = [(-110, -150), (110, -150), (110, 150), (-110, 150)]
    P = [rot((x + px, y + py), (x, y), rotd) for px, py in pts]
    cv.poly(P, fill=(250, 248, 236))
    cv.wtext(*rot((x, y - 110), (x, y), rotd), "ЦЕЛИ 2027", 30, (200, 60, 60), name="display8")
    for k in range(5):
        a = rot((x - 80, y - 60 + k * 44), (x, y), rotd)
        b = rot((x + 80, y - 60 + k * 44), (x, y), rotd)
        cv.rect(a[0] - 14, a[1] - 12, a[0] + 6, a[1] + 8, outline=(80, 80, 100), width=3)
        cv.line([(a[0] + 20, a[1]), b], (150, 150, 170), 5)


def calendar_page(cv, day, month, year="2027", flip=0.0, col=(225, 60, 70)):
    """Big wall-calendar page, centred; flip 0..1 tears the page upward."""
    x, y = 540, 900
    cv.rect(x - 330, y - 400, x + 330, y + 400, fill=(36, 30, 50), r=40)
    dy = -900 * ease(flip) ** 1.5
    rr = 8 * flip
    a = 255
    cv.rect(x - 300, y - 370 + dy, x + 300, y + 370 + dy, fill=(252, 250, 244), r=30, alpha=a)
    cv.rect(x - 300, y - 370 + dy, x + 300, y - 190 + dy, fill=col, r=30, alpha=a)
    cv.rect(x - 300, y - 220 + dy, x + 300, y - 190 + dy, fill=col, alpha=a)
    for k in range(6):
        cv.circle(x - 225 + k * 90, y - 370 + dy, 18, fill=(60, 56, 70))
    cv.wtext(x, y - 280 + dy, month, 76, (255, 255, 255), name="display")
    cv.wtext(x, y + 40 + dy, str(day), 360, (40, 34, 50), name="display")
    cv.wtext(x, y + 290 + dy, year, 70, (150, 140, 160), name="display8")


def chip(cv, x, y, text, a, col=(255, 255, 255), check=False, scale=1.0):
    if a <= 0:
        return
    f = font("display8", int(52 * scale))
    tw = cv.d.textlength(text, font=f)
    w2 = tw / 2 + 60 * scale + 30 * scale
    box = [x - w2, y - 46 * scale, x + w2, y + 46 * scale]
    cv.d.rounded_rectangle([box[0] + 6, box[1] + 10, box[2] + 6, box[3] + 10], radius=30 * scale, fill=(0, 0, 0, int(80 * a)))
    cv.d.rounded_rectangle(box, radius=30 * scale, fill=(255, 255, 255, int(240 * a)))
    bx = box[0] + 30 * scale
    cv.d.rounded_rectangle([bx, y - 20 * scale, bx + 40 * scale, y + 20 * scale], radius=8 * scale, outline=(60, 60, 80, int(255 * a)), width=int(5 * scale))
    if check:
        cv.d.line([(bx + 8 * scale, y), (bx + 18 * scale, y + 12 * scale), (bx + 36 * scale, y - 16 * scale)], fill=(40, 180, 90, int(255 * a)), width=int(7 * scale))
    cv.text((bx + 60 * scale, y + 2), text, f, (40, 34, 50), anchor="lm", alpha=int(255 * a))


def laugh_emoji(cv, x, y, r, t):
    cv.circle(x, y + 6, r, fill=(0, 0, 0), alpha=60)
    sx, sy = cv.cam.p(x, y)
    sp, ext = blob_sprite(int(r), int(r), 0, (255, 204, 60))
    cv.img.paste(sp, (int(sx - ext), int(sy - ext)), sp)
    for o in (-1, 1):  # squeezed laughing eyes
        cv.arc(x + o * r * 0.38, y - r * 0.18, r * 0.2, 200, 340, (90, 56, 20), r * 0.09)
    cv.d.chord([sx - r * 0.6, sy - r * 0.05, sx + r * 0.6, sy + r * 0.75], 0, 180, fill=(110, 50, 30))
    cv.d.chord([sx - r * 0.45, sy - r * 0.05, sx + r * 0.45, sy + r * 0.3], 0, 180, fill=(255, 255, 255))
    for o in (-1, 1):  # tears
        drop = (t * 2.5) % 1
        cv.ellipse(x + o * r * 0.85, y + r * 0.05 + drop * r * 0.5, r * 0.15, r * 0.24, fill=(110, 190, 255))


# ================================================================ SCENES
def scene_N01(cv, t, sc, fi):
    T = t + sc["start"]
    L = sc["lines"][0]
    l0, l1 = L["start"] - sc["start"], L["end"] - sc["start"]
    z = 0.95 + 0.05 * ease(seg01(t, 0, 1.2))
    punch = 0.12 * ease(seg01(t, l0 + 0.15, l0 + 0.35))
    cv.cam = Cam(560, 1180, z + punch)
    living_room(cv, t)
    tree(cv, 210, 1440, t, 1.0)
    gift(cv, 330, 1480, 140, 110, (90, 160, 230), (255, 230, 120))
    gift(cv, 40, 1500, 160, 90, (230, 80, 90), (255, 255, 255))
    gift(cv, 820, 1490, 120, 100, (130, 210, 150), (230, 70, 80))
    # hero: confident, fist up on «новую жизнь»
    up = ease(seg01(t, l0 + 1.4, l0 + 1.8))
    o = talk_at(T)
    hero(cv, (600, 1450), 1.05,
         pose=dict(ra=20 + 150 * up, re=10 - 25 * up, la=-35, le=-70, head=-4),
         expr=dict(brow=-0.6 if t < l1 else 0.3, mouth="grin" if o < 0.08 else "open", open=o, look=(0.1, 0.05),
                   lidL=blink(t), lidR=blink(t)))
    if 0 < t - l0 - 1.45 < 0.4:
        q = (t - l0 - 1.45) / 0.4
        cv.circle(800, 760, 80 + 200 * q, outline=(255, 230, 150), width=10, alpha=int(200 * (1 - q)))
    # plans pop in one by one
    items = ["Спорт каждый день", "Читать книги", "Учить английский", "Меньше телефона", "Стать успешным"]
    for i, it in enumerate(items):
        st = l1 - 0.2 + i * 0.42
        a = ease(seg01(t, st, st + 0.18))
        bounce = 1 + 0.12 * math.sin(seg01(t, st, st + 0.3) * math.pi)
        cv_cam = cv.cam
        chip(cv, W / 2, 170 + i * 120, it, a, scale=0.9 * bounce)
    subtitle(cv, T, sc["lines"])


def scene_N02(cv, t, sc, fi):
    T = t + sc["start"]
    L = sc["lines"][0]
    l0, l1 = L["start"] - sc["start"], L["end"] - sc["start"]
    if t < 0.9:  # -------- calendar: 1 January
        cv.cam = Cam(540, 960, 1.05 - 0.05 * ease(t / 0.9))
        vgrad(cv, -100, -100, 1200, 2100, (30, 26, 60), (60, 40, 80))
        snow(cv, t, 50, seed=3)
        calendar_page(cv, 1, "ЯНВАРЬ")
        if t < 0.15:
            cv.d.rectangle([0, 0, W, H], fill=(255, 255, 255, int(200 * (1 - t / 0.15))))
    elif t < 1.9:  # -------- alarm clock ringing, shaking
        lt = t - 0.9
        sh = math.sin(lt * 70) * 12
        cv.cam = Cam(540, 960, 1.0, sx=sh, sy=abs(sh) * 0.3)
        vgrad(cv, -100, -100, 1200, 2100, (40, 50, 90), (90, 80, 120))
        cv.rect(-100, 1250, 1200, 2100, fill=(120, 80, 60))
        shaded(cv, 540, 940, 300, 300, (230, 70, 80))
        cv.circle(540, 940, 240, fill=(252, 250, 244))
        cv.wtext(540, 950, "07:00", 140, (40, 34, 50))
        for o in (-1, 1):
            shaded(cv, 540 + o * 200, 640, 90, 70, (250, 200, 70), o * 20)
            cv.line([(540 + o * 230, 1200), (540 + o * 300, 1280)], (60, 50, 60), 22)
        cv.line([(540, 620), (540, 660)], (60, 50, 60), 20)
        for k in range(3):
            q = (lt * 3 + k / 3) % 1
            for o in (-1, 1):
                cv.arc(540, 800, 340 + q * 120, 200 if o < 0 else 300, 240 if o < 0 else 340, (255, 255, 255), 10, alpha=int(255 * (1 - q)))
    else:  # -------- in bed: one eye opens, smacks the alarm, «начну завтра»
        lt = t - 1.9
        cv.cam = Cam(600, 1150, 1.15 + 0.03 * lt)
        vgrad(cv, -300, -300, 1400, 2300, (52, 62, 104), (96, 86, 126))
        cv.rect(700, 200, 1060, 640, fill=(30, 30, 50), r=12)
        vgrad(cv, 714, 214, 1046, 626, (200, 214, 240), (255, 236, 210), 8)
        cv.poly([(714, 214), (1046, 214), (700, 1600), (200, 1600)], fill=(255, 240, 210), alpha=28)
        # bed
        shaded(cv, 520, 1320, 560, 130, (240, 236, 246))
        shaded(cv, 300, 1210, 190, 80, (250, 250, 255))  # pillow
        # nightstand + alarm
        cv.rect(850, 1100, 1080, 1500, fill=(120, 80, 60), r=10)
        smack = seg01(lt, 0.55, 0.65)
        ring = lt < 0.6
        sh = math.sin(lt * 70) * 6 if ring else 0
        shaded(cv, 960 + sh, 1030 + 18 * ease(smack) * (1 if smack < 1 else 0.6), 74, 70 - 20 * smack, (230, 70, 80))
        cv.circle(960 + sh, 1030, 52, fill=(252, 250, 244))
        cv.wtext(960 + sh, 1032, "07:00", 30, (40, 34, 50))
        # hero lying: head on pillow, body under blanket
        open_r = 1 - ease(seg01(lt, 0.15, 0.3))
        if lt > l1 - 1.9 + 0.3:
            open_r = ease(seg01(lt, l1 - 1.9 + 0.3, l1 - 1.9 + 0.6))
        reach = math.sin(math.pi * seg01(lt, 0.4, 0.95))
        o = talk_at(T)

        def blanket(lay, s):
            hx, hy = cv.cam.p(690, 1250)
            sp, ext = blob_sprite(int(cv.cam.s(300)), int(cv.cam.s(130)), 0, (90, 130, 220))
            lay.img.alpha_composite(sp.resize((sp.width * 2, sp.height * 2)), (int((hx - lay.x0 - ext) * 2), int((hy - lay.y0 - ext) * 2)))
            for k in range(6):
                x = hx - cv.cam.s(230) + k * cv.cam.s(90)
                lay.ell_a(x, hy - cv.cam.s(40) + (k % 2) * 30, cv.cam.s(26), cv.cam.s(26), (255, 255, 255, 90))
        hero(cv, (650, 1200), 0.92,
             pose=dict(tilt=-90, head=60, ra=5 + 22 * reach, re=-5 * reach, la=-12, le=0, ll=-4, rl=4, rstretch=1 + 2.0 * reach),
             expr=dict(lidL=1.0, lidR=open_r if lt < 1.0 else (0.55 if lt < l1 - 1.9 + 0.3 else open_r), look=(1, -0.2),
                       brow=-0.2, mouth="sleepy" if o < 0.08 else "open", open=o * 0.7, blush=0.5),
             shadow=False, blanket=blanket)
        if smack > 0 and smack < 1:
            cv.circle(960, 1000, 60 + 140 * smack, outline=(255, 255, 255), width=8, alpha=int(220 * (1 - smack)))
        if lt > l1 - 1.9 + 0.5:  # Zzz
            for k in range(3):
                q = ((lt - (l1 - 1.9 + 0.5)) * 0.8 + k * 0.33) % 1
                sx, sy = cv.cam.p(380 + q * 160 + k * 20, 1000 - q * 380)
                cv.text((sx, sy), "Z", font("display", int(60 + 40 * k)), (255, 255, 255), alpha=int(255 * math.sin(q * math.pi)))
    subtitle(cv, T, sc["lines"])


def couch_scene(cv, t, T, days_later=False, look=(0.3, 0.6), expr_extra=None, pose_extra=None):
    living_room(cv, t, festive=0.0 if days_later else 1.0)
    couch(cv)
    books(cv, 140, 1640, cob=1.0)
    sports(cv, 720, 1700)
    goals_paper(cv, 420, 1760, rotd=-12)
    # chips bag + crumbs
    shaded(cv, 930, 1640, 70, 50, (240, 180, 60), 20)
    for k in range(7):
        cv.circle(820 + k * 30, 1690 + (k % 2) * 14, 7, fill=(240, 190, 90))
    o = talk_at(T)
    E = dict(look=look, lidL=0.35 + blink(t) * 0.65, lidR=0.35 + blink(t) * 0.65, mouth="smile" if o < 0.08 else "open", open=o,
             phone=True, phone_hand="l", brow=0.0)
    if expr_extra:
        E.update(expr_extra)
    Pz = dict(tilt=-62, head=40, la=150, le=40, ra=40, re=30, ll=-30, lk=-30, rl=-15, rk=-50)
    if pose_extra:
        Pz.update(pose_extra)
    for key in ("la", "ra", "ll", "rl"):  # couch poses were authored in screen space
        Pz[key] += 2 * Pz["tilt"]
    return hero(cv, (560, 1330), 0.9, pose=Pz, expr=E, shadow=False)


def scene_N03(cv, t, sc, fi):
    T = t + sc["start"]
    L = sc["lines"][0]
    l0 = L["start"] - sc["start"]
    days = [(2, 0.0), (3, 0.45), (4, 0.85), (5, 1.2)]
    if t < 2.0:  # -------- quick calendar cuts
        k = max(i for i, (_, st) in enumerate(days) if t >= st)
        d, st = days[k]
        lt = t - st
        cv.cam = Cam(540, 960, 1.0 + 0.08 * (1 - ease(seg01(lt, 0, 0.2))))
        vgrad(cv, -100, -100, 1200, 2100, (30, 26, 60), (60, 40, 80))
        calendar_page(cv, d, "ЯНВАРЬ")
        if d == 5:
            a = ease(seg01(lt, 0.15, 0.3))
            s = 1.6 - 0.6 * a
            sx, sy = 540, 1300
            box = [sx - 250 * s, sy - 60 * s, sx + 250 * s, sy + 60 * s]
            cv.d.rounded_rectangle(box, radius=16, outline=(*RED_, int(255 * a)), width=int(10 * s))
            cv.text((sx, sy), "УЖЕ 5-Е!", font("display", int(80 * s)), RED_, alpha=int(255 * a))
    else:  # -------- couch: phone, untouched stuff around
        lt = t - 2.0
        cv.cam = Cam(500, 1260, 1.12 + 0.03 * lt)
        talk = l0 - 0.1 <= t <= L["end"] - sc["start"]
        finger = talk or t > L["end"] - sc["start"]
        couch_scene(cv, t, T, days_later=True, look=(0.6, -0.3) if finger else (0.3, 0.6),
                    expr_extra=dict(finger=finger, brow=0.6 if finger else 0, lidL=0.1 if finger else None, lidR=0.1 if finger else None) if finger else None,
                    pose_extra=dict(ra=-160 + 20 * math.sin(lt * 6) if finger else 40, re=-20 if finger else 30))
        if t < 2.25:
            cv.d.rectangle([0, 0, W, H], fill=(255, 255, 255, int(160 * (1 - (t - 2.0) / 0.25))))
    subtitle(cv, T, sc["lines"])


MONTHS = ["ФЕВРАЛЬ", "МАРТ", "АПРЕЛЬ", "МАЙ", "ИЮНЬ", "ИЮЛЬ", "АВГУСТ", "СЕНТЯБРЬ", "ОКТЯБРЬ", "НОЯБРЬ", "ДЕКАБРЬ"]


def scene_N04(cv, t, sc, fi):
    T = t + sc["start"]
    L = sc["lines"][0]
    l0 = L["start"] - sc["start"]
    if t < 1.9:  # -------- months fly by
        q = t / 1.9
        idx = min(len(MONTHS) - 1, int(len(MONTHS) * q ** 0.8))
        lt = (len(MONTHS) * q ** 0.8) % 1
        cv.cam = Cam(540, 960, 1.0)
        vgrad(cv, -100, -100, 1200, 2100, (30, 26, 60), (60, 40, 80))
        nxt = MONTHS[min(idx + 1, len(MONTHS) - 1)]
        calendar_page(cv, random.randint(1, 28), nxt, col=(90, 120, 220))
        calendar_page(cv, random.randint(1, 28), MONTHS[idx], flip=lt, col=(90, 120, 220))
        for k in range(6):  # speed lines
            y = (k * 330 + t * 2400) % 2000
            cv.line([(30, y), (30, y + 160)], (255, 255, 255), 6, alpha=80)
            cv.line([(1050, y + 100), (1050, y + 260)], (255, 255, 255), 6, alpha=80)
    elif t < 2.7:  # -------- slam: 31 December 2027
        lt = t - 1.9
        s = 1.25 - 0.25 * ease(seg01(lt, 0, 0.15))
        sh = math.sin(lt * 60) * 14 * (1 - seg01(lt, 0.1, 0.5))
        cv.cam = Cam(540, 960, s, sx=sh)
        vgrad(cv, -300, -300, 1400, 2300, (40, 20, 40), (90, 30, 60))
        calendar_page(cv, 31, "ДЕКАБРЬ")
        if lt < 0.12:
            cv.d.rectangle([0, 0, W, H], fill=(255, 255, 255, int(220 * (1 - lt / 0.12))))
    else:  # -------- same couch, a year later: look at calendar, then at us
        lt = t - 2.7
        turn = ease(seg01(lt, 0.2, 0.5))
        to_cam = ease(seg01(lt, 0.9, 1.1))
        zoom = 0.92 + 0.6 * ease(seg01(lt, 1.05, 1.5))
        cv.cam = Cam(520 - 90 * to_cam, 1180 - 140 * ease(seg01(lt, 1.05, 1.5)), zoom + 0.15)
        # small calendar on the wall
        couch_scene(cv, t, T, days_later=True,
                    look=(1.0 * turn * (1 - to_cam), -0.6 * turn * (1 - to_cam)),
                    expr_extra=dict(stubble=1.0, pupil=1.0 + 0.5 * to_cam, lidL=0, lidR=0, brow=0.2 + 0.8 * to_cam,
                                    mouth="shock" if to_cam > 0.5 and talk_at(T) < 0.08 else ("open" if talk_at(T) >= 0.08 else "flat"),
                                    sweat=to_cam, phone=True),
                    pose_extra=dict(head=40 - 30 * to_cam))
        if lt < 1.05:
            cv.rect(760, 820, 960, 1060, fill=(252, 250, 244), r=10)
            cv.rect(760, 820, 960, 880, fill=(225, 60, 70), r=10)
            cv.wtext(860, 850, "ДЕК", 34, (255, 255, 255))
            cv.wtext(860, 970, "31", 90, (40, 34, 50))
        cv.d.rectangle([0, 0, W, H], fill=(0, 0, 0, 0))
    subtitle(cv, T, sc["lines"])


def scene_N05(cv, t, sc, fi):
    T = t + sc["start"]
    cv.cam = Cam(460, 1070, 1.55 + 0.04 * t)
    couch_scene(cv, t + 10, T, days_later=True, look=(0, 0),
                expr_extra=dict(stubble=1.0, pupil=1.5, lidL=0, lidR=0, brow=1.0, mouth="shock", sweat=1.0, phone=True),
                pose_extra=dict(head=10))
    a = ease(seg01(t, 0.15, 0.5))
    cv.d.rectangle([0, 0, W, H], fill=(10, 8, 20, int(110 * a)))
    rows = [("НЕ ПОВТОРЯЙ", (255, 255, 255)), ("ЭТУ ОШИБКУ", (255, 255, 255)), ("В 2027 ГОДУ", YEL)]
    for i, (r, c) in enumerate(rows):
        ai = ease(seg01(t, 0.2 + i * 0.18, 0.45 + i * 0.18))
        s = 1 + 0.25 * (1 - ai)
        cv.text((W / 2, 230 + i * 125), r, font("display", int(108 * s)), c, alpha=int(255 * ai), stroke=7, stroke_fill=(20, 10, 30))
    ae = ease(seg01(t, 0.9, 1.2))
    if ae > 0:
        cv.cam = Cam(540, 960, 1.0)
        bob = math.sin(t * 9) * 8
        laugh_emoji(cv, 540, 660 + bob, 90 * ae, t)


R.SCENES = {"N01": scene_N01, "N02": scene_N02, "N03": scene_N03, "N04": scene_N04, "N05": scene_N05}
R.TLD = TLD

# cartoon look: lighter grain/vignette
_finish = R.finish
R.finish = lambda cv, fi, glow_k=1.0, grain=5.0, fade=1.0: _finish(cv, fi, glow_k=glow_k * (0.35 if STYLE == "2d" else 0.8), grain=(0.0 if STYLE == "2d" else 2.0), fade=fade)

if __name__ == "__main__":
    R.main()
