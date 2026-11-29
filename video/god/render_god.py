"""Scenes for video 2: «Что если тебе остался один год?».

Reuses the drawing engine from ../render.py.
Usage: python3 render_god.py <first_frame> <last_frame_exclusive> <out.mp4>
       python3 render_god.py --still <t> <out.png>
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import render as R  # noqa: E402
import timeline as TL  # noqa: E402
from render import (BG, FG, MUTED, YELLOW, GREEN, RED, ORANGE, BLUE, PINK, WARM, MOON, SCREEN, SHIRT, PANTS,  # noqa: E402
                    W, H, FPS, Cam, mix, dim, ease, clamp01, seg01, font, figure, draw_medal, subtitle, STAND, SIT,
                    run_pose, gym, hexagon)

CFG = {
    "Y01": {"pre": 1.4, "gaps": {0: 0.6}, "post": 0.9},
    "Y02": {"pre": 0.5, "gaps": {}, "post": 0.9},
    "Y03": {"pre": 0.6, "gaps": {0: 0.5, 1: 0.6}, "post": 0.9},
    "Y04": {"pre": 1.6, "gaps": {0: 0.5, 1: 0.6}, "post": 1.0},
    "Y05": {"pre": 0.4, "gaps": {0: 0.8, 1: 0.3, 2: 0.7, 3: 0.8}, "post": 1.8},
    "Y06": {"pre": 0.8, "gaps": {0: 0.7}, "post": 3.4},
}
MOM_SHIRT = (242, 138, 192)
FRIEND_SHIRT = (141, 184, 255)
HAIR = (70, 44, 34)
R.SPK_COL["mom"] = PINK


def build():
    return TL.build(CFG, list(CFG))


TLD = build()
SC = {s["id"]: s for s in TLD["scenes"]}


def lt_line(sc, i, key="start"):
    return sc["lines"][i][key] - sc["start"]


# ---------------------------------------------------------------- the countdown chip
def plural_days(n):
    n = abs(int(n))
    if 11 <= n % 100 <= 14:
        return "ДНЕЙ"
    if n % 10 == 1:
        return "ДЕНЬ"
    if 2 <= n % 10 <= 4:
        return "ДНЯ"
    return "ДНЕЙ"


def days_at(T):
    """Days left on the timer at absolute time T (None = chip hidden)."""
    y1, y3, y4, y5, y6 = SC["Y01"], SC["Y03"], SC["Y04"], SC["Y05"], SC["Y06"]
    show = y1["lines"][0]["end"] - 0.9
    if T < show:
        return None
    if T < y1["end"]:
        return 365
    if T < y3["start"]:
        return None  # title card
    if T < y3["end"]:
        q = (T - y3["start"]) / (y3["end"] - y3["start"])
        return 365 - 245 * q ** 1.6
    if T < y4["start"] + 1.2:
        q = (T - y4["start"]) / 1.2
        return 120 - 20 * ease(q)
    if T < y5["start"]:
        return 100
    if T < y6["start"]:
        q = (T - y5["start"]) / (y5["end"] - y5["start"])
        return 99 - 59 * q
    return 40


def timer_chip(cv, T, x=W / 2, y=150, scale=1.0, alpha=1.0, col=None, pop=1.0):
    d = days_at(T)
    if d is None or alpha <= 0:
        return
    n = int(math.ceil(d - 1e-6))
    if col is None:
        col = RED if n <= 100 and T < SC["Y05"]["start"] else FG
    s = scale * (0.6 + 0.4 * ease(pop)) if pop < 1 else scale
    a = alpha * ease(pop)
    fnum, flab = font("display", int(92 * s)), font("display8", int(34 * s))
    num = str(n)
    lab = plural_days(n)
    tw = cv.d.textlength(num, font=fnum) + 24 * s + cv.d.textlength(lab, font=flab)
    w2, h2 = tw / 2 + 40 * s, 66 * s
    box = [x - w2, y - h2, x + w2, y + h2]
    cv.d.rounded_rectangle(box, radius=28 * s, fill=(10, 12, 24, int(215 * a)), outline=(*col, int(255 * a)), width=max(2, int(5 * s)))
    cv.gd.rounded_rectangle([b / R.GS for b in box], radius=7 * s, outline=dim(col, 0.8 * a), width=3)
    x0 = x - tw / 2
    cv.d.text((x0, y + 4 * s), num, font=fnum, fill=(*col, int(255 * a)), anchor="lm")
    cv.d.text((x0 + cv.d.textlength(num, font=fnum) + 24 * s, y + 10 * s), lab, font=flab, fill=(*dim(col, 0.85), int(255 * a)), anchor="lm")
    # small clock icon dot blinking
    if int(T * 2) % 2 == 0:
        cv.d.ellipse([box[0] + 16 * s, y - 6 * s, box[0] + 28 * s, y + 6 * s], fill=(*col, int(200 * a)))


def hair(cv, info, h):
    hx, hy = info["head"]
    r = info["r"]
    cx, cy = cv.cam.p(hx, hy)
    rr = cv.cam.s(r * 1.12)
    cv.d.chord([cx - rr, cy - rr, cx + rr, cy + rr], 180, 360, fill=(*HAIR, 255))
    for o in (-1, 1):
        cv.line([(hx + o * r * 0.95, hy - r * 0.2), (hx + o * r * 1.05, hy + r * 1.3)], HAIR, r * 0.5)


# ---------------------------------------------------------------- sets
def bedroom(cv, t, light=0.6):
    cv.rect(-600, -400, 1700, 2400, fill=mix((26, 28, 50), (70, 62, 80), light * 0.6))
    # window with morning light
    cv.rect(640, 380, 980, 860, fill=(12, 12, 22))
    for k in range(8):
        cv.rect(652, 392 + k * 58, 968, 392 + (k + 1) * 58, fill=mix((120, 150, 210), (255, 214, 170), k / 7))
    cv.line([(810, 392), (810, 848)], (12, 12, 22), 10, caps=False)
    shaft = [(652, 392), (968, 392), (560, 1500), (-100, 1500)]
    cv.poly(shaft, fill=(255, 220, 180), alpha=int(30 * light))
    cv.gpoly(shaft, (255, 200, 150), 0.10 * light)
    cv.rect(-600, 1330, 1700, 2400, fill=(30, 26, 40))
    # bed
    cv.rect(-200, 1130, 760, 1250, fill=(64, 70, 120), r=20)
    cv.rect(-200, 1080, 760, 1140, fill=(230, 228, 240), r=24)
    cv.rect(-200, 1250, 760, 1330, fill=(40, 34, 54))
    cv.rect(-240, 900, -180, 1330, fill=(50, 42, 62))


def living_room(cv, t, sky_k, lamp=0.0):
    sky = mix((10, 14, 36), (150, 196, 255), sky_k)
    wall = mix((24, 26, 46), (70, 72, 100), sky_k * 0.7)
    cv.rect(-600, -400, 1700, 2400, fill=wall)
    cv.rect(560, 360, 960, 820, fill=(10, 10, 20))
    for k in range(8):
        cv.rect(572, 372 + k * 55, 948, 372 + (k + 1) * 55, fill=mix(sky, mix(sky, (255, 200, 160), 0.4 * (1 - abs(sky_k - 0.5) * 2)), k / 7))
    if sky_k > 0.5:
        cv.circle(860, 460, 34, fill=(255, 236, 170), alpha=int(255 * (sky_k - 0.5) * 2))
    else:
        cv.circle(860, 460, 26, fill=(220, 228, 255), alpha=int(255 * (0.5 - sky_k) * 2))
    cv.line([(760, 372), (760, 808)], (10, 10, 20), 10, caps=False)
    cv.rect(-600, 1330, 1700, 2400, fill=mix((18, 18, 30), (50, 48, 64), sky_k * 0.6))
    # couch
    cv.rect(-60, 1000, 640, 1120, fill=(120, 56, 66), r=40)
    cv.rect(-60, 1100, 640, 1220, fill=(140, 66, 76), r=30)
    cv.rect(-100, 1050, 0, 1260, fill=(110, 50, 60), r=30)
    cv.rect(580, 1050, 680, 1260, fill=(110, 50, 60), r=30)
    cv.rect(0, 1260, 30, 1330, fill=(30, 20, 20))
    cv.rect(560, 1260, 590, 1330, fill=(30, 20, 20))


def calendar(cv, x, y, n, t, flying):
    cv.rect(x - 90, y - 110, x + 90, y + 110, fill=(240, 238, 246), r=10)
    cv.rect(x - 90, y - 110, x + 90, y - 60, fill=(220, 70, 80), r=10)
    cv.rect(x - 90, y - 75, x + 90, y - 60, fill=(220, 70, 80))
    cv.wtext(x, y + 20, str(n), 92, (30, 30, 44))
    for k, (ph, sd) in enumerate(flying):
        q = (t * 2.2 + ph) % 1.0
        px = x + q * 420 * (1 if sd else -0.6)
        py = y - q * 380 + math.sin(q * 9) * 30
        ang = q * 6
        w, h = 70, 80
        pts = [(px + math.cos(ang) * w - math.sin(ang) * h, py + math.sin(ang) * w * 0.5 + math.cos(ang) * h * 0.4),
               (px - math.cos(ang) * w - math.sin(ang) * h, py - math.sin(ang) * w * 0.5 + math.cos(ang) * h * 0.4),
               (px - math.cos(ang) * w + math.sin(ang) * h, py - math.sin(ang) * w * 0.5 - math.cos(ang) * h * 0.4),
               (px + math.cos(ang) * w + math.sin(ang) * h, py + math.sin(ang) * w * 0.5 - math.cos(ang) * h * 0.4)]
        cv.poly(pts, fill=(235, 232, 242), alpha=int(220 * (1 - q)))


def face_closeup(cv, t, talk, lids=0.0, glow=None, gaze=(0.0, 0.0)):
    cv.rect(-200, -200, 1300, 2300, fill=(20, 22, 40))
    cv.ellipse(540, 1720, 520, 300, fill=FG)
    cv.poly([(345, 1500), (735, 1500), (880, 2200), (200, 2200)], fill=SHIRT)
    cv.ellipse(540, 1490, 140, 90, fill=FG)
    cv.rect(490, 1260, 590, 1460, fill=FG)
    cv.circle(540, 1000, 360, fill=(60, 64, 100))
    cv.circle(540, 1000, 350, fill=FG)
    if glow:
        cv.circle(540, 1000, 350, fill=glow, alpha=50)
        cv.gcircle(540, 1200, 300, glow, 0.35)
    for o in (-1, 1):
        ex = 540 + o * 125
        cv.ellipse(ex, 990, 44, 52, fill=(250, 250, 255))
        cv.circle(ex + gaze[0] * 14, 1000 + gaze[1] * 14, 24, fill=(18, 18, 28))
        if lids > 0:
            cv.rect(ex - 50, 932, ex + 50, 932 + 112 * lids, fill=FG)
            cv.line([(ex - 48, 932 + 112 * lids), (ex + 48, 932 + 112 * lids)], (60, 60, 80), 6)
    mo = abs(math.sin(t * 18)) * 18 if talk else 0
    cv.ellipse(540, 1170, 70, 8 + mo, fill=(30, 26, 40))


def podium(cv, t):
    cv.rect(-600, -400, 1700, 2400, fill=(12, 12, 22))
    for k, x in enumerate((240, 840)):
        beam = [(x - 40, -300), (x + 40, -300), (540 + 360 * (1 if k else -1) * 0.2 + 260, 1500), (540 + 360 * (1 if k else -1) * 0.2 - 260, 1500)]
        cv.poly(beam, fill=(255, 240, 200), alpha=26)
        cv.gpoly(beam, WARM, 0.12)
    cv.rect(-600, 1500, 1700, 2400, fill=(24, 22, 34))
    for x0, x1, top, num, col in ((140, 400, 1290, "2", (180, 186, 200)), (400, 680, 1180, "1", (242, 193, 78)), (680, 940, 1350, "3", (200, 130, 80))):
        cv.rect(x0, top, x1, 1500, fill=(46, 44, 64), outline=(80, 78, 100), width=6)
        cv.wtext((x0 + x1) / 2, top + 90, num, 110, col)
    random.seed(12)
    for i in range(70):
        x = random.uniform(-100, 1180)
        sp = random.uniform(160, 320)
        y = (random.uniform(-200, 1600) + t * sp) % 1900 - 200
        c = random.choice([YELLOW, PINK, BLUE, GREEN, ORANGE])
        a = t * random.uniform(3, 7) + i
        cv.poly([(x + math.cos(a) * 14, y + math.sin(a) * 6), (x - math.cos(a) * 14, y - math.sin(a) * 6),
                 (x - math.cos(a) * 14, y - math.sin(a) * 6 + 12), (x + math.cos(a) * 14, y + math.sin(a) * 6 + 12)], fill=c)
    random.seed()


def heart(cv, x, y, s, col, alpha=255):
    pts = []
    for k in range(40):
        a = k / 40 * 2 * math.pi
        hx = 16 * math.sin(a) ** 3
        hy = -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))
        pts.append((x + hx * s, y + hy * s))
    cv.poly(pts, fill=col, alpha=alpha)
    cv.gpoly(pts, col, 0.6 * alpha / 255)


# ================================================================ SCENES
def scene_Y01(cv, t, sc, fi):
    T = t + sc["start"]
    L = sc["lines"][0]
    cut = lt_line(sc, 0) + 1.4
    if t < cut:  # -------- phone buzzing on the pillow
        cv.cam = Cam(540, 1230, 1.0 + 0.04 * t)
        cv.rect(-200, -200, 1300, 2600, fill=(34, 36, 60))
        cv.poly([(-200, 300), (500, 300), (1300, 1600), (400, 1800)], fill=(255, 220, 180), alpha=22)
        cv.gpoly([(-200, 300), (500, 300), (1300, 1600), (400, 1800)], (255, 200, 150), 0.07)
        cv.ellipse(540, 1450, 700, 330, fill=(214, 212, 230))
        cv.ellipse(540, 1420, 640, 280, fill=(232, 230, 244))
        buzz = 0.0
        for b0 in (0.15, 0.95):
            if b0 <= t < b0 + 0.45:
                buzz = 1.0
        bx = random.uniform(-1, 1) * 8 * buzz
        ph = [(310 + bx, 1230), (770 + bx, 1230), (820 + bx, 1560), (260 + bx, 1560)]
        cv.poly([(q[0], q[1] + 16) for q in ph], fill=(0, 0, 0), alpha=110)
        cv.poly(ph, fill=(18, 20, 28))
        scr = [(326 + bx, 1246), (754 + bx, 1246), (802 + bx, 1546), (278 + bx, 1546)]
        on = clamp01((t - 0.1) / 0.1)
        cv.poly(scr, fill=mix((14, 16, 22), (40, 26, 36), on))
        if on > 0:
            cv.gpoly(scr, (255, 90, 90), 0.4 * on)
            px, py = cv.cam.p(540 + bx, 1370)
            cv.d.text((px, py), "365", font=font("display", int(cv.cam.s(170))), fill=(255, 235, 235, int(255 * on)), anchor="mm")
            cv.d.text((px, py + cv.cam.s(125)), "ДНЕЙ ОСТАЛОСЬ", font=font("display8", int(cv.cam.s(44))), fill=(255, 150, 150, int(230 * on)), anchor="mm")
        if buzz:
            for k in range(3):
                rr = 330 + k * 40 + (t * 400) % 40
                cv.arc(540 + bx, 1390, rr, 200, 240, (255, 255, 255), 5, alpha=90)
                cv.arc(540 + bx, 1390, rr, 300, 340, (255, 255, 255), 5, alpha=90)
    elif t >= lt_line(sc, 1) - 0.2:  # -------- close-up: confused face lit red by the phone
        lt = t - lt_line(sc, 1) + 0.2
        cv.cam = Cam(540, 960, 1.0 + 0.03 * lt)
        face_closeup(cv, t, talk=False, lids=0.0, glow=(255, 90, 90), gaze=(0.2 * math.sin(lt * 1.5), 0.9))
    else:  # -------- you sit up on the bed and stare at the phone
        lt = t - cut
        cv.cam = Cam(500, 1020, 1.25 + 0.03 * lt)
        bedroom(cv, t)
        up = ease(seg01(lt, 0, 0.6))
        figure(cv, (380, 1100), 600, facing=1,
               pose=dict(SIT, lean=-14 + 24 * up, head=-18 * up, ra=110 - 30 * up, re=40, la=20, le=40, lt=88, lk=-80, rt=90, rk=-90),
               kind="hero", phone=True, phone_glow=0.9, face={"gaze": (0.4, 1)})
    pop = seg01(t, lt_line(sc, 0, "end") - 0.9, lt_line(sc, 0, "end") - 0.55)
    timer_chip(cv, T, pop=pop if pop < 1 else 1.0)
    subtitle(cv, T, sc["lines"])


def scene_Y02(cv, t, sc, fi):
    cv.cam = Cam(540, 960, 1.0 + 0.02 * t)
    cv.rect(-100, -100, 1200, 2100, fill=(10, 10, 20))
    cv.gcircle(540, 900, 520, (90, 40, 30), 0.8)
    left = 1 - ease(seg01(t, 0.0, 3.0)) * 0.92
    cv.arc(540, 900, 360, -90, 270, (40, 40, 60), 26)
    cv.arc(540, 900, 360, -90, -90 + 360 * left, ORANGE, 26)
    hit = seg01(t, 0, 0.45)
    s = 1.12 - 0.12 * ease(hit)
    a = ease(hit)
    for i, r in enumerate(["ЧТО ЕСЛИ", "ТЕБЕ ОСТАЛСЯ"]):
        cv.text((W / 2, 720 + i * 132 * s), r, font("display", int(108 * s)), FG, alpha=int(255 * a), stroke=4, stroke_fill=(8, 8, 16))
    cv.text((W / 2, 1060), "ОДИН ГОД?", font("display", int(150 * s)), ORANGE, alpha=int(255 * a), stroke=6, stroke_fill=(30, 12, 0))
    cv.gd.text((W / 2 / R.GS, 1060 / R.GS), "ОДИН ГОД?", font=font("display", int(150 * s / R.GS)), fill=dim(ORANGE, 0.8 * a), anchor="mm")
    if t < 0.12:
        cv.d.rectangle([0, 0, W, H], fill=(255, 230, 200, int(180 * (1 - t / 0.12))))


def scene_Y03(cv, t, sc, fi):
    T = t + sc["start"]
    h0, h1 = lt_line(sc, 1) - 0.25, lt_line(sc, 1, "end") + 0.35
    speed = 0.6 + 2.2 * t / (sc["end"] - sc["start"])
    phase = 0.6 * t + 0.5 * speed * t
    sky_k = 0.5 + 0.5 * math.sin(phase * 2.4)
    if h0 <= t < h1:  # -------- close-up: lazy eyes, «Ещё успею»
        cv.cam = Cam(540, 960, 1.0 + 0.03 * (t - h0))
        face_closeup(cv, t, talk=lt_line(sc, 1) <= t <= lt_line(sc, 1, "end"), lids=0.45, glow=SCREEN, gaze=(0, 0.8))
    else:  # -------- on the couch, days flying past
        cv.cam = Cam(470, 1040, 0.95 + 0.01 * t)
        living_room(cv, t, sky_k)
        d = days_at(T) or 365
        calendar(cv, 140, 650, int(math.ceil(d)), t, [(0.0, 1), (0.33, 0), (0.66, 1)] if t > 0.4 else [])
        info = figure(cv, (300, 1110), 560, facing=1,
                      pose=dict(lean=-62, head=10, lt=84, lk=-6, rt=90, rk=-14, ra=118, re=48, la=30, le=30),
                      kind="hero", phone=True, phone_glow=1.0, face={"gaze": (0.3, 1)})
        # swipe flicks on the screen
        if int(t * 3) % 2 == 0:
            hx, hy = info["rh"]
            cv.gcircle(hx, hy - 30, 40, SCREEN, 0.6)
    timer_chip(cv, T)
    subtitle(cv, T, sc["lines"])


def scene_Y04(cv, t, sc, fi):
    T = t + sc["start"]
    l0 = lt_line(sc, 0)
    b_end, c_end = lt_line(sc, 1) - 0.15, lt_line(sc, 2) - 0.15
    if t < l0 - 0.05:  # -------- the timer itself, ticking to 100, going red
        cv.cam = Cam(540, 960, 1.0)
        cv.rect(-100, -100, 1200, 2100, fill=(8, 8, 16))
        red = days_at(T) <= 100.5
        beat = max(0, math.sin((t - 1.2) * 7)) if red else 0
        if red:
            cv.gcircle(540, 900, 420, RED, 0.25 + 0.35 * beat)
        timer_chip(cv, T, x=540, y=900, scale=2.6 + 0.08 * beat, col=RED if red else FG)
    elif t < b_end:  # -------- dusty bag in the corner
        lt = t - l0
        cv.cam = Cam(540, 1100, 1.12 + 0.04 * lt)
        cv.rect(-200, -200, 1300, 2300, fill=(24, 24 , 40))
        cv.rect(-200, 1420, 1300, 2300, fill=(18, 16, 28))
        cv.line([(-200, 1420), (1300, 1420)], (50, 50, 70), 4)
        for k in range(5):
            cv.line([(-200, 300 + k * 30), (40 + k * 30, -200)], (90, 90, 110), 2, alpha=120)
        cv.rect(150, 1040, 830, 1430, fill=(40, 44, 70), outline=(70, 74, 100), width=8, r=90)
        cv.arc(490, 1040, 180, 180, 360, (60, 64, 90), 22)
        cv.wtext(490, 1290, "21", 120, (170, 170, 180))
        cv.rect(150, 1040, 830, 1430, fill=(160, 150, 130), alpha=40, r=90)
        random.seed(5)
        for i in range(40):
            x = random.uniform(100, 900)
            y = random.uniform(500, 1400) - (lt * random.uniform(20, 60))
            cv.circle(x + math.sin(lt * 2 + i) * 10, y, random.uniform(2, 5), fill=(255, 240, 210), alpha=150)
        random.seed()
        cv.gcircle(700, 700, 360, (255, 220, 180), 0.12)
    elif t < c_end:  # -------- photo of you and mom on the shelf
        lt = t - b_end
        cv.cam = Cam(540, 980, 1.2 + 0.05 * lt)
        cv.rect(-200, -200, 1300, 2300, fill=(36, 30, 40))
        cv.rect(-200, 1300, 1300, 1360, fill=(90, 62, 44))
        cv.rect(200, 560, 880, 1300, fill=(150, 110, 60), r=10)
        cv.rect(240, 600, 840, 1260, fill=mix((120, 170, 220), (255, 210, 160), 0.55))
        cv.rect(240, 1050, 840, 1260, fill=(90, 150, 90))
        figure(cv, (430, 1000), 380, facing=1, pose=dict(STAND, ra=60, re=10), kind="hero", face={"gaze": (0, 0)}, number=True)
        m = figure(cv, (650, 1010), 340, facing=-1, pose=dict(STAND, ra=60, re=10), kind="hero", shirt=MOM_SHIRT, number=False, face={"gaze": (0, 0)})
        hair(cv, m, 340)
        cv.rect(240, 600, 840, 1260, fill=(255, 230, 190), alpha=30)
        cv.gcircle(540, 900, 380, WARM, 0.18)
    else:  # -------- 52 weeks grid
        lt = t - c_end
        cv.cam = Cam(540, 960, 1.0)
        cv.rect(-100, -100, 1200, 2100, fill=(10, 12, 24))
        cv.text((W / 2, 520), "52 НЕДЕЛИ", font("display", 110), FG, stroke=4, stroke_fill=(6, 6, 12))
        left = 14
        cols, size, gap = 13, 62, 12
        x0 = W / 2 - (cols * size + (cols - 1) * gap) / 2
        for i in range(52):
            r_, c_ = divmod(i, cols)
            x = x0 + c_ * (size + gap)
            y = 640 + r_ * (size + gap)
            appear = seg01(lt, i * 0.025, i * 0.025 + 0.2)
            used = i < 52 - left
            if used:
                col, a = (64, 66, 86), 255
            else:
                col, a = ORANGE, 255
            s2 = size * (0.6 + 0.4 * ease(appear))
            cx, cy = x + size / 2, y + size / 2
            cv.d.rounded_rectangle([cx - s2 / 2, cy - s2 / 2, cx + s2 / 2, cy + s2 / 2], radius=10, fill=(*col, int(a * appear)))
            if not used:
                cv.gd.rounded_rectangle([(cx - s2 / 2) / R.GS, (cy - s2 / 2) / R.GS, (cx + s2 / 2) / R.GS, (cy + s2 / 2) / R.GS], radius=2,
                                        fill=dim(ORANGE, 0.5 * appear * (0.7 + 0.3 * math.sin(lt * 5 + i))))
        a2 = ease(seg01(lt, 1.6, 2.0))
        cv.text((W / 2, 1010), f"ОСТАЛОСЬ {left}", font("display8", 72), ORANGE, alpha=int(255 * a2))
    if t >= l0 - 0.05:
        timer_chip(cv, T)
    subtitle(cv, T, sc["lines"])


def scene_Y05(cv, t, sc, fi):
    T = t + sc["start"]
    starts = [lt_line(sc, i) - 0.15 for i in (0, 1, 3, 4)]
    k = max(i for i in range(4) if t >= starts[i] or i == 0)
    lt = t - starts[k]
    if k == 0:  # -------- gym: squats with a barbell
        cv.cam = Cam(80, 860, 0.95 + 0.03 * lt)
        gym(cv, t)
        sq = 0.5 - 0.5 * math.cos(lt * 4.2)
        hy = 1180 + 120 * sq
        info = figure(cv, (300, hy), 640, facing=1,
                      pose=dict(lean=18 * sq + 4, head=-10 * sq, lt=-10 + 95 * sq, lk=-5 - 120 * sq, rt=-5 + 95 * sq, rk=-120 * sq, ra=-75, re=-105, la=-85, le=-95),
                      kind="hero", headphones=True, face={"gaze": (1, 0)})
        nx, ny = info["rh"]
        cv.line([(nx - 330, ny + 6), (nx + 330, ny + 6)], (200, 200, 210), 14)
        for o in (-1, 1):
            cv.rect(nx + o * 270 - 22, ny - 90, nx + o * 270 + 22, ny + 100, fill=(40, 40, 50), r=10)
            cv.rect(nx + o * 310 - 16, ny - 70, nx + o * 310 + 16, ny + 80, fill=(200, 50, 60), r=8)
    elif k == 1:  # -------- phone call with mom, split screen
        cv.cam = Cam(540, 960, 1.0)
        cv.rect(-100, -100, 540, 2100, fill=(30, 34, 64))
        cv.rect(540, -100, 1200, 2100, fill=(70, 40, 60))
        cv.rect(-100, 1330, 540, 2100, fill=(22, 24, 44))
        cv.rect(540, 1330, 1200, 2100, fill=(50, 28, 44))
        cv.rect(530, -100, 550, 2100, fill=(10, 10, 20))
        figure(cv, (270, 1060), 600, facing=1, pose=dict(STAND, ra=170, re=-150, la=10, le=10, head=-4), kind="hero", phone=True,
               headphones=True, face={"gaze": (1, -0.2)})
        m = figure(cv, (810, 1075), 570, facing=-1, pose=dict(STAND, ra=170, re=-150, la=10, le=10, head=-4), kind="hero",
                   shirt=MOM_SHIRT, number=False, phone=True, face={"gaze": (-1, -0.2)})
        hair(cv, m, 570)
        p = ease(seg01(lt, 0.25, 0.6))
        heart(cv, 540, 760, 6 * p + 0.6 * math.sin(lt * 9) * p, (255, 90, 120), int(255 * p))
    elif k == 2:  # -------- making up with a friend
        cv.cam = Cam(540, 1000, 1.05 + 0.03 * lt)
        for kk in range(16):
            cv.rect(-100, -100 + kk * 80, 1200, -20 + kk * 80, fill=mix((120, 170, 230), (255, 214, 170), kk / 15))
        for x, h in ((-80, 520), (160, 420), (420, 600), (700, 460), (930, 560)):
            cv.rect(x, 1300 - h, x + 220, 1300, fill=(80, 84, 120))
        cv.rect(-100, 1300, 1200, 2100, fill=(60, 60, 76))
        come = ease(seg01(lt, 0, 0.5))
        shake = math.sin(lt * 14) * 6 * seg01(lt, 0.5, 0.7)
        figure(cv, (300 + 120 * come, 1050), 560, facing=1, pose=dict(STAND, ra=70 + shake, re=10, la=8), kind="hero", headphones=True,
               face={"gaze": (1, 0)})
        figure(cv, (780 - 120 * come, 1050), 560, facing=-1, pose=dict(STAND, ra=70 - shake, re=10, la=8, head=4), kind="hero",
               shirt=FRIEND_SHIRT, number=False, face={"gaze": (-1, 0)})
        cv.gcircle(540, 900, 160, WARM, 0.3 * come)
    else:  # -------- podium, arms up; the timer no longer matters
        cv.cam = Cam(540, 1000, 1.0 + 0.04 * lt)
        podium(cv, t)
        figure(cv, (540, 920), 520, facing=1, pose=dict(STAND, ra=-140, re=0, la=140, le=0, head=-8), kind="hero", medal=True,
               headphones=True, face={"gaze": (0, -1)})
    # the chip keeps going, small and fading
    timer_chip(cv, T, x=W - 170, y=110, scale=0.6, alpha=0.85 if k < 3 else 0.85 * (1 - ease(seg01(lt, 0.3, 1.2))), col=MUTED)
    subtitle(cv, T, sc["lines"])


def scene_Y06(cv, t, sc, fi):
    T = t + sc["start"]
    l_end = lt_line(sc, 1, "end")
    smile0, smile1 = lt_line(sc, 0) + 1.9, lt_line(sc, 1) - 0.2
    if smile0 <= t < smile1:  # -------- close-up: you smile at the sunrise
        lt = t - smile0
        cv.cam = Cam(540, 960, 1.0 + 0.03 * lt)
        face_closeup(cv, t, talk=False, glow=(255, 180, 110), gaze=(0, -0.3))
        cv.rect(440, 1150, 640, 1200, fill=FG)
        cv.arc(540, 1120, 90, 30, 150, (30, 26, 40), 16)
        subtitle(cv, T, sc["lines"])
        return
    cv.cam = Cam(540, 1000, 1.0 + 0.02 * t)
    for kk in range(16):
        cv.rect(-100, -100 + kk * 80, 1200, -20 + kk * 80, fill=mix((40, 40, 90), (255, 190, 130), kk / 15))
    cv.gcircle(540, 1230, 260, (255, 170, 100), 0.45)
    cv.circle(540, 1250, 120, fill=(255, 214, 160))
    cv.rect(-100, 1240, 1200, 2100, fill=(26, 22, 40))
    # window frame
    cv.rect(-100, -100, 90, 2100, fill=(16, 14, 26))
    cv.rect(990, -100, 1200, 2100, fill=(16, 14, 26))
    cv.rect(-100, 1240, 1200, 1300, fill=(16, 14, 26))
    figure(cv, (540, 1520), 820, facing=1, pose=dict(STAND, ra=5, la=-5, le=5, re=5), kind="hero", sil=0.9, number=False,
           rim=(255, 200, 150), headphones=True)
    # the chip dissolves into pixels
    d0 = lt_line(sc, 0) + 0.5
    if t < d0:
        timer_chip(cv, T, x=W / 2, y=150)
    else:
        q = seg01(t, d0, d0 + 1.4)
        random.seed(99)
        for i in range(140):
            x = W / 2 + random.uniform(-200, 200)
            y = 150 + random.uniform(-60, 60)
            vx, vy = random.uniform(-260, 260), random.uniform(-200, 120)
            s = random.uniform(6, 16)
            a = int(255 * (1 - q))
            if a > 0:
                px, py = x + vx * q * 1.6, y + vy * q * 1.6 - 120 * q * q
                cv.d.rectangle([px, py, px + s, py + s], fill=(*FG, a))
        random.seed()
    tt = t - l_end - 0.1
    if tt > 0:
        a = ease(tt / 0.5)
        cv.d.rectangle([0, 0, W, H], fill=(6, 7, 14, int(170 * a)))
        k_ = 1 - 0.8 * a
        cv.glow = cv.glow.point(lambda v: int(v * k_))
        cv.gd = R.ImageDraw.Draw(cv.glow, "RGBA")
        rows = ["ЧТО ТЫ", "СДЕЛАЕШЬ", "СЕГОДНЯ?"]
        for i, r in enumerate(rows):
            f = font("display", 128 if i < 2 else 150)
            cv.text((W / 2, 690 + i * 160 + (1 - a) * 40), r, f, FG if i < 2 else YELLOW, alpha=int(255 * a), stroke=5, stroke_fill=(8, 8, 16))
        a2 = ease((tt - 0.5) / 0.5)
        if a2 > 0:
            f = font("display8", 64)
            txt = "НАПИШИ В КОММЕНТАРИЯХ"
            tw = cv.d.textlength(txt, font=f)
            box = [W / 2 - tw / 2 - 46, 1260, W / 2 + tw / 2 + 46, 1370]
            cv.d.rounded_rectangle(box, radius=26, fill=(12, 14, 26, int(220 * a2)), outline=(*ORANGE, int(255 * a2)), width=6)
            cv.gd.rounded_rectangle([b / R.GS for b in box], radius=6, outline=dim(ORANGE, a2), width=3)
            cv.text((W / 2, 1316), txt, f, ORANGE, alpha=int(255 * a2))
    else:
        subtitle(cv, T, sc["lines"])


R.SCENES = {"Y01": scene_Y01, "Y02": scene_Y02, "Y03": scene_Y03, "Y04": scene_Y04, "Y05": scene_Y05, "Y06": scene_Y06}
R.TLD = TLD

if __name__ == "__main__":
    R.main()
