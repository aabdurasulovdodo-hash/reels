#!/usr/bin/env python3
"""Reel "Moykaga piyodami yoki mashinada?": character animation drawn entirely in code.

Usage:
  python3 sigma/moyka_reel.py [draft_dir] [--dars 21]      full render -> reel.mp4 + cover.jpg
  python3 sigma/moyka_reel.py --cover-only
  python3 sigma/moyka_reel.py --stills 0,3.5,6.2 --out DIR    full-size PNG frames
  python3 sigma/moyka_reel.py --sheet 0,25,0.5 --out DIR      contact sheet (from,to,step)

Needs: pip install skia-python.  Helpers come from arzon_reel.py / toti_reel.py / ot_reel.py /
reel.py (untouched).  Times and strings follow ssenariy.md of the draft.  World units are screen
pixels; characters, car and gate have their origin on the ground, y up is negative.
"""
import argparse
import math
import os
import subprocess
import sys
import tempfile
from functools import lru_cache

import numpy as np
import skia
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arzon_reel as A  # noqa: E402
import ot_reel as O  # noqa: E402
import reel as R  # noqa: E402
import toti_reel as T  # noqa: E402
from ot_reel import SR, TAU, base_bg, blinker, fill, ik, limb, line, mix, pop, rnd, rr, spline, txt, union, vgrad  # noqa: E402
from reel import DARK, FPS, H, MINT, NAVY_TOP, VIOLET, VIOLET_LIGHT, W, WHITE, YELLOW, clamp, e_back, e_inout, e_out  # noqa: E402
from toti_reel import INK, blend, bubble, bump, curve, decay, draw_mouth, lerp, oval, poly, radial, ramp, star4, tube  # noqa: E402

DUR = 25.0
DRAFT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "drafts", "2027-01-10_moyka_50_metr_reel")
DARS = 21
CUTS = [0, 3.5, 7.5, 11.5, 16.5, 21.5, 25.0]

SKIN, SKIN_LO = (246, 198, 160), (222, 146, 114)
HAIR, HAIR_HI = (52, 38, 54), (110, 84, 110)
SHIRT_HI, SHIRT, SHIRT_LO = (255, 252, 244), (238, 230, 226), (176, 160, 190)
VEST_HI, VEST, VEST_LO = (178, 136, 255), (128, 80, 232), (86, 46, 176)
GRN_HI, GRN, GRN_LO = (206, 250, 196), (150, 226, 150), (84, 172, 122)
MUD_HI, MUD, MUD_LO = (166, 116, 76), (122, 80, 54), (78, 50, 40)
GLASS_HI, GLASS_LO = (132, 176, 232), (58, 72, 150)
FOAM_LO, SKY = (178, 198, 240), (92, 190, 255)
HORIZON = 1036.0


def outline(c, path, w=4, a=0.4, color=INK):
    c.drawPath(path, line(color, w, a))


# ================================================================ the driver (inventor skeleton, other clothes)
DRV = dict(x=175.0, y=1482.0, s=0.80, hop=0.0, sq=0.0, lean=0.0, hr=(178.0, -300.0), hl=(-122.0, -186.0), hrot=0.0,
           look=(0.4, 0.0), lid=0.0, happy=0.0, brow=(0.5, 0.0), smile=1.0, open=0.0, sway=0.0,
           fl=(0.0, 0.0), fr=(0.0, 0.0), key=1.0)


def drv_arm(c, sh, hand, side):
    ln = max(86, math.dist(sh, hand) * 0.53)
    mid = max((ik(*sh, *hand, ln, ln, b) for b in (-1, 1)), key=lambda q: side * q[0] + 0.25 * q[1])
    dx, dy = hand[0] - mid[0], hand[1] - mid[1]
    q = math.hypot(dx, dy) or 1
    ux, uy = dx / q, dy / q
    cuff = (hand[0] - ux * 30, hand[1] - uy * 30)
    nodes = curve(sh, mid, cuff, (60, 56, 48))
    arm = tube(nodes)
    c.drawPath(arm, fill((40, 20, 60), 0.35, 7))
    h = union(limb([(*cuff, 34), (*hand, 48), (hand[0] + ux * 12, hand[1] + uy * 12, 42)]),
              limb([(*hand, 24), (hand[0] + ux * 8 + side * uy * 29, hand[1] + uy * 8 - side * ux * 29, 19)]))
    outline(c, h, 3, 0.45, (130, 70, 60))
    c.drawPath(h, fill(SKIN))
    c.drawPath(arm, fill(WHITE, shader=vgrad(min(sh[1], hand[1]) - 40, max(sh[1], hand[1]) + 40,
                                             [SHIRT_HI, SHIRT, mix(SHIRT, SHIRT_LO, 0.5)])))
    c.save()
    c.clipPath(arm, True)
    c.drawPath(spline([(v[0], v[1] + 23) for v in nodes], False), line(SHIRT_LO, 14, 0.6, 6))
    c.restore()
    c.drawPath(limb([(cuff[0] - ux * 10, cuff[1] - uy * 10, 51), (cuff[0] + ux * 3, cuff[1] + uy * 3, 49)]), fill(MINT))


def key_on(c, x, y, rot):
    """Ring with one car key and a mint fob, turning round the finger at (x, y)."""
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.drawCircle(0, 16, 17, line((222, 228, 250), 6))
    c.drawRRect(rr(-13, 32, 13, 62, 9), fill(INK))
    c.drawRRect(rr(-11, 34, 11, 60, 8), fill(MINT))
    p = union(skia.Path().addRect(skia.Rect.MakeLTRB(-5, 60, 5, 100)), poly([(5, 74), (15, 74), (15, 82), (5, 82)]),
              poly([(5, 88), (15, 88), (15, 97), (5, 97)]))
    outline(c, p, 5, 0.7)
    c.drawPath(p, fill((255, 226, 130)))
    c.restore()


def driver_head(c, p):
    c.save()
    c.translate(0, -322)
    c.rotate(p["hrot"])
    c.translate(0, 322)
    c.drawPath(limb([(0, -334, 56), (0, -310, 58)]), fill(SKIN_LO))
    for sx in (-1, 1):                                       # shirt collar
        c.drawPath(poly([(0, -300), (sx * 50, -330), (sx * 58, -296), (sx * 24, -278)], 7), fill(SHIRT_HI))
        c.drawPath(poly([(0, -300), (sx * 50, -330), (sx * 58, -296), (sx * 24, -278)], 7), line(SHIRT_LO, 3, 0.7))
    lx, ly = p["look"][0] * 13, p["look"][1] * 9
    hy = -424
    back = spline([(-112, hy + 26), (-122, hy - 40), (-88, hy - 106), (-10, hy - 132), (76, hy - 116), (120, hy - 48),
                   (112, hy + 26), (0, hy + 10)])
    c.drawPath(back, fill(HAIR))
    for sx in (-1, 1):
        c.drawCircle(sx * 104 - lx * 0.4, hy + 14, 23, fill(SKIN_LO))
        c.drawCircle(sx * 104 - lx * 0.4, hy + 12, 20, fill(SKIN))
    head = spline([(0, hy - 104), (72, hy - 80), (106, hy - 8), (92, hy + 60), (44, hy + 96), (0, hy + 102),
                   (-44, hy + 96), (-92, hy + 60), (-106, hy - 8), (-72, hy - 80)])
    c.drawPath(head, fill(WHITE, shader=radial(-34, hy - 30, 190, [(255, 222, 190), SKIN, (232, 164, 128)])))
    c.save()
    c.clipPath(head, True)
    c.drawPath(spline([(100, hy - 60), (110, hy + 10), (86, hy + 72), (40, hy + 104)], False), line(VIOLET_LIGHT, 10, 0.4, 6))
    # smooth side parting
    fr = skia.Path().moveTo(-130, hy + 6)
    fr.quadTo(-96, hy - 14, -84 + lx * 0.5, hy - 48)
    fr.quadTo(-72, hy - 62, -52 + lx * 0.5, hy - 72)
    fr.quadTo(20, hy - 34, 92 + lx * 0.3, hy - 40)
    fr.quadTo(106, hy - 20, 130, hy + 6)
    fr.lineTo(130, hy - 160)
    fr.lineTo(-130, hy - 160)
    fr.close()
    c.drawPath(fr, fill((120, 60, 60), 0.35, 6))
    c.drawPath(fr, fill(HAIR))
    c.restore()
    for a in (0, 1, 2):                                      # comb lines
        c.drawPath(spline([(-50 + a * 12, hy - 80 - a * 14), (16 + a * 8, hy - 76 - a * 17), (86 - a * 6, hy - 58 - a * 18)], False),
                   line(HAIR_HI, 6, 0.75 - 0.15 * a))
    for sx in (-1, 1):
        c.drawOval(oval(lx + sx * 66, hy + 42 + ly, 20, 13), fill((255, 104, 104), 0.38, 6))
        x, y = lx + sx * 42, hy + 8 + ly
        if p["happy"] > 0.5:
            c.drawPath(spline([(x - 16, y + 7), (x, y - 9), (x + 16, y + 7)], False), line(INK, 8))
        else:
            c.drawOval(oval(x, y, 11.5, 14.5 * max(0.1, 1 - p["lid"])), fill(INK))
        bu, bt = p["brow"]
        c.drawPath(spline([(x - 18, y - 30 - 10 * bu - sx * 9 * bt), (x, y - 36 - 10 * bu),
                           (x + 18, y - 30 - 10 * bu + sx * 9 * bt)], False), line(HAIR, 9))
    draw_mouth(c, lx, hy + 56 + ly, p["smile"], p["open"])
    c.restore()


def driver(c, p, t, arms=True, shade=True):
    c.save()
    c.translate(p["x"], p["y"])
    c.scale(p["s"], p["s"])
    if shade:
        c.drawOval(oval(0, 6, 122, 17), fill((8, 10, 34), 0.45 * (1 - min(150, p["hop"]) / 200), 9))
    T.inv_tf(c, p)
    for sx, (fx, fy) in ((-1, p["fl"]), (1, p["fr"])):       # straight legs that can swing
        x0, x1, y1 = sx * 42, sx * 48 + fx, -fy
        c.drawPath(limb([(x0, -140, 68), ((x0 + x1) / 2, -84 - fy * 0.5, 56), (x1, y1 - 30, 48)]),
                   fill(WHITE, shader=vgrad(-140, -20, [(72, 84, 140), (46, 54, 104)])))
        c.save()
        c.translate(x1, y1)
        c.rotate(-0.30 * fx * (1 if fy > 4 else 0))
        c.drawPath(spline([(-32, -34), (26, -36), (14 * sx + 38, -16), (14 * sx + 38, 0), (-34, 0), (-38, -16)]), fill((240, 244, 255)))
        c.drawRRect(rr(-38, -9, 14 * sx + 42, 3, 6), fill(VIOLET_LIGHT))
        c.restore()
    body = spline([(-58, -318), (0, -326), (58, -318), (98, -278), (106, -200), (102, -124), (60, -104), (0, -100),
                   (-60, -104), (-102, -124), (-106, -200), (-98, -278)])
    c.drawPath(body, fill(SHIRT_HI))
    c.save()
    c.clipPath(body, True)
    for sx in (-1, 1):                                       # open violet waistcoat over a white shirt
        v = poly([(sx * 30, -340), (sx * 150, -340), (sx * 150, -90), (sx * 10, -90), (sx * 10, -190)])
        c.drawPath(v, fill(WHITE, shader=vgrad(-330, -96, [VEST_HI, VEST, VEST_LO])))
        c.drawPath(v, line(VEST_LO, 4, 0.8))
        c.drawRRect(rr(sx * 60 - 26, -172, sx * 60 + 26, -160, 5), fill(VEST_LO))
    for y in (-178, -146, -116):
        c.drawCircle(18, y, 5, fill(YELLOW))
    c.drawPath(spline([(100, -280), (112, -200), (104, -110)], False), line(VIOLET_LIGHT, 10, 0.7, 5))
    c.restore()
    driver_head(c, p)
    if arms:
        drv_arm(c, (-82, -280), p["hl"], -1)
        drv_arm(c, (82, -280), p["hr"], 1)
        if p["key"] > 0.5:
            key_on(c, p["hr"][0] + 20, p["hr"][1] - 16, 360 * t / 0.625)
    c.restore()


def idle_drv(t, **kw):
    b = math.sin(TAU * t / 1.25)
    p = dict(DRV)
    p.update(sq=0.010 * b, hr=(182 + 2 * b, -296 - 6 * b), hl=(-120 + 2 * b, -184), lean=0.8 * math.sin(TAU * t / 2.5),
             hrot=2.5 * math.sin(TAU * t / 2.5 + 0.7), sway=0.4 * b)
    p.update(kw)
    return p


def march(ph, amp=62.0, lift=34.0):
    """Goose step: feet offsets for the two legs."""
    out = []
    for o in (0.0, 0.5):
        a = TAU * (ph + o)
        out.append((amp * math.sin(a), max(0.0, lift * math.cos(a))))
    return out


# ================================================================ the bot with movable feet
def idle_bot(t, **kw):
    b = math.sin(TAU * t / 1.25 + 0.8)
    p = dict(T.BOT, x=886.0, y=1482.0, s=0.655, lupa=1.0, heart=0.0, look=(-0.55, 0.05), brow=0.8, sq=0.010 * b, blush=0.5,
             hl=(-36.0, -300.0 - 5 * b), hr=(178.0, -166.0 + 5 * b), spread=0.2, sway=0.5 * b, lean=1.2 * math.sin(TAU * t / 2.5))
    p.update(kw)
    return p


def bot(c, p, t, feet=None, left=True):
    if feet is None:
        T.bot(c, p, t, left)
        return
    c.save()
    c.translate(p["x"], p["y"])
    c.scale(p["s"], p["s"])
    c.save()
    c.translate(0, -p["hop"])
    c.rotate(p["lean"])
    for sx, (fx, fy) in zip((-1, 1), feet):
        x0, x1, y1 = sx * 60, sx * 62 + fx, -fy
        c.drawPath(limb([(x0, -90, 26), ((x0 + x1) / 2, -50 - fy * 0.5, 22), (x1, y1 - 14, 23)]), fill((150, 156, 196)))
        c.drawPath(union(*[limb([(x1, y1 - 16, 24), (x1 + dx, y1 - 4, 20)]) for dx in (-30, 0, 30)]), fill((196, 202, 232)))
    c.restore()
    c.restore()
    c.save()                                                 # the built-in still feet are clipped away
    a = p["s"]
    c.clipRect(skia.Rect.MakeLTRB(p["x"] - 112 * a, p["y"] - (54 + p["hop"]) * a, p["x"] + 104 * a, p["y"] + 60 * a),
               skia.ClipOp.kDifference, True)
    T.bot(c, p, t, left)
    c.restore()


def foam_blob(c, x, y, r, a=1.0):
    c.drawCircle(x, y, r, fill(FOAM_LO, a))
    c.drawCircle(x - r * 0.08, y - r * 0.12, r * 0.88, fill((242, 248, 255), a))
    c.drawCircle(x - r * 0.32, y - r * 0.38, r * 0.22, fill(WHITE, a))


@lru_cache(maxsize=1)
def foam_pts():
    out = []
    for j, y in enumerate(range(-590, 10, 62)):
        half = 172 * math.sqrt(max(0.05, 1 - ((y + 270) / 345) ** 2)) + (52 if -340 < y < -120 else 0)
        n = max(2, int(half * 2 / 62))
        for i in range(n + 1):
            a, b, d, e, *_ = rnd(f"foam{j}", i)
            out.append((-half + 2 * half * i / n + 14 * (a - 0.5), y + 22 * (b - 0.5), 44 + 16 * d, e, a))
    for i, (x, y, r) in enumerate(((-34, -636, 46), (30, -648, 50), (4, -700, 38), (180, -20, 44), (-120, 0, 40), (120, 2, 42))):
        out.append((x, y, r, 0.5 + 0.08 * i, 0.4))
    return out


def foam_on_bot(c, p, t, k):
    if k <= 0:
        return
    c.save()
    T.bot_tf(c, p)
    for x, y, r, th, ph in foam_pts():
        g = e_back(clamp((k * 1.25 - th) / 0.25))
        if g > 0.02:
            foam_blob(c, x + 2.5 * math.sin(TAU * (t / 1.2 + ph)), y, r * g * (1 + 0.03 * math.sin(TAU * (t / 0.9 + ph))))
    lx = p["look"][0] * 10
    for sx in (-1, 1):
        c.drawOval(oval(lx + sx * 60, -434, 44, 51), fill((150, 172, 224), 0.8, 4))
        T.bot_eye(c, lx + sx * 60, -436, p)
    c.restore()


# ================================================================ the car: boxy, light green, no face
BODY = [(-300, -78), (-300, -238), (-272, -384), (84, -384), (140, -246), (296, -228), (302, -78)]
WINB = [(-262, -246), (-242, -358), (-104, -358), (-104, -246)]
WINF = [(-76, -246), (-76, -358), (70, -358), (114, -246)]
WHEELS = (-186, 192)
CHUNK = (214, -214, 40)


@lru_cache(maxsize=1)
def mud_blobs():
    out = [(-250, -330, 46, 34, 0.1), (-150, -372, 60, 22, 0.35), (10, -376, 58, 20, 0.2), (92, -320, 26, 40, 0.5),
           (-215, -206, 62, 40, 0.0), (-90, -190, 54, 34, 0.45), (36, -214, 46, 30, 0.15), (150, -200, 60, 34, 0.3),
           (250, -196, 44, 26, 0.55), (-290, -150, 40, 60, 0.25), (-20, -130, 70, 30, 0.6), (-160, -262, 30, 24, 0.7),
           (-90, -330, 20, 34, 0.8), (296, -110, 40, 50, 0.4), (-30, -300, 17, 13, 0.75), (-220, -300, 22, 17, 0.65)]
    return out


def blob_path(x, y, rx, ry, seed):
    pts = []
    for i in range(9):
        a, *_ = rnd(f"blob{seed}", i)
        q = 0.74 + 0.42 * a
        pts.append((x + math.cos(TAU * i / 9) * rx * q, y + math.sin(TAU * i / 9) * ry * q))
    return spline(pts)


def mud_layer(c, k, clip, clear=False):
    if k <= 0.01:
        return
    c.save()
    c.clipPath(clip, True)
    low = [(-330, -60)] + [(x, -132 - 40 * rnd("low", i)[0] + 100 * (1 - min(1, k * 1.2))) for i, x in enumerate(range(-320, 341, 44))] + [(330, -60)]
    q = spline(low)
    c.drawPath(q, fill(WHITE, shader=vgrad(-170, -70, [MUD, MUD_LO])))
    c.drawPath(q, line(MUD_HI, 5, 0.5))
    for i, (x, y, rx, ry, th) in enumerate(mud_blobs()):
        g = clamp((k * 1.4 - th * 0.9) / 0.5)
        if g <= 0 or (clear and i in (2, 3, 14)):
            continue
        b = blob_path(x, y, rx * g, ry * g, i)
        if y < -180 and rx > 40:                             # runs down in drips
            for d in (-0.4, 0.25):
                ln = (30 + 30 * rnd("run", i)[0]) * g
                b = union(b, limb([(x + d * rx * g, y, 16 * g), (x + d * rx * g, y + ry * g + ln, 13 * g)]))
        c.drawPath(b, fill(mix(MUD, MUD_LO, 0.35 * (i % 3) / 2)))
        c.save()
        c.clipPath(b, True)
        c.drawPath(blob_path(x - rx * 0.15, y - ry * 0.3, rx * 0.6 * g, ry * 0.35 * g, i), fill(MUD_HI, 0.55, 3))
        c.restore()
    c.restore()


def wheel(c, x, y, r, rot, mud):
    c.drawCircle(x, y, r, fill((26, 24, 48)))
    c.drawCircle(x, y, r - 3, line((62, 60, 100), 5))
    if mud > 0.05:
        c.drawCircle(x, y, r - 8, line(MUD, 13, clamp(mud), 0, [38, 16], 0))
    c.drawCircle(x, y, r * 0.56, fill((206, 214, 240)))
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    for i in range(5):
        c.rotate(72)
        c.drawRRect(rr(-6, -r * 0.48, 6, -r * 0.16, 5), fill((112, 120, 168)))
    c.restore()
    c.drawCircle(x, y, r * 0.14, fill((112, 120, 168)))


def car(c, x, y, s, t, mud=1.0, sag=0.0, roll=0.0, light=0.45, who=None, tilt=0.0, chunk=True, shine=0.0, hop=0.0):
    """Side view, faces right. light 0..1 = headlight; sag = how low the body hangs."""
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.drawOval(oval(0, 4, 320, 24), fill((6, 8, 30), 0.55, 10))
    c.translate(0, -hop)
    c.save()
    c.translate(0, sag)
    c.rotate(tilt)
    body = poly(BODY, 20)
    arches = union(*[skia.Path().addCircle(q, -66, 78) for q in WHEELS])
    c.drawRect(skia.Rect.MakeLTRB(-280, -130, 280, -64), fill((18, 18, 42)))
    shell = skia.Op(body, arches, skia.PathOp.kDifference_PathOp)
    c.drawPath(shell, fill(WHITE, shader=vgrad(-384, -78, [GRN_HI, GRN, GRN, GRN_LO])))
    outline(c, shell, 5, 0.45, (20, 60, 60))
    c.drawPath(spline([(-262, -374), (-90, -376), (74, -374)], False), line(WHITE, 7, 0.55))
    c.drawLine(-290, -232, 286, -222, line(WHITE, 5, 0.45))
    c.drawPath(poly([(-90, -384), (-90, -100), (-90, -100)]), line(GRN_LO, 4, 0.9))
    c.drawLine(128, -240, 118, -146, line(GRN_LO, 4, 0.9))
    c.drawRRect(rr(-76, -214, -36, -202, 6), fill((66, 130, 110)))
    c.drawRRect(rr(-262, -214, -222, -202, 6), fill((66, 130, 110)))
    for w, wx in ((WINB, 0), (WINF, 1)):                     # glass, the driver sits behind the front window
        g = poly(w, 12)
        c.drawPath(g, fill(WHITE, shader=vgrad(-358, -246, [GLASS_HI, GLASS_LO])))
        c.save()
        c.clipPath(g, True)
        if wx and who:
            q = dict(DRV, x=2.0, y=-72.0, s=0.545, key=0.0, **who)
            driver(c, q, t, False, False)
            c.drawPath(limb([(66, -262, 13), (84, -300, 13)]), fill(INK))
        c.drawPath(poly([(w[0][0] + 20, -240), (w[0][0] + 62, -366), (w[0][0] + 84, -366), (w[0][0] + 42, -240)]), fill(WHITE, 0.16))
        c.restore()
        outline(c, g, 6, 0.55, (30, 60, 80))
    c.drawRRect(rr(-318, -128, -276, -98, 8), fill((176, 186, 214)))          # plain bumpers
    c.drawRRect(rr(276, -128, 320, -98, 8), fill((176, 186, 214)))
    c.drawRRect(rr(-304, -206, -284, -152, 6), fill((255, 96, 96)))
    mud_layer(c, mud, shell, bool(who))
    if chunk and mud > 0.9:
        c.drawPath(blob_path(CHUNK[0], CHUNK[1] - 14, CHUNK[2], 24, 77), fill(MUD_LO))
        c.drawPath(blob_path(CHUNK[0] - 5, CHUNK[1] - 20, 26, 12, 78), fill(MUD_HI, 0.7))
    lc = mix((120, 126, 150), (255, 244, 176), clamp(light * 1.6))
    c.drawRRect(rr(270, -208, 303, -156, 8), fill((60, 74, 100)))
    c.drawRRect(rr(275, -203, 303, -161, 6), fill(lc))
    if light > 0.05:
        c.drawCircle(300, -182, 40 + 26 * light, fill((255, 236, 150), 0.7 * light, 20))
        beam = poly([(302, -200), (302 + 190 * light + 40, -236), (302 + 190 * light + 40, -90), (302, -164)])
        c.drawPath(beam, fill((255, 240, 170), 0.26 * light, 14))
    c.restore()
    for q in WHEELS:
        wheel(c, q, -60, 60, roll, mud)
    if shine > 0:
        for i, (sx, sy, r) in enumerate(((-250, -350, 40), (60, -400, 34), (230, -240, 38), (-120, -170, 30), (285, -90, 26))):
            k = max(0.0, math.sin(TAU * (t / 1.25 + i * 0.27)))
            star4(c, sx, sy, r * k, shine * k)
    c.restore()


# ================================================================ the car wash
def brush(c, x, t, on, h=500, w=118):
    """Vertical roller: bristles wobble at the edges, light bands travel round it while it turns."""
    n = 44
    turn = on * 150
    edge = []
    for i in range(n + 1):
        edge.append((w / 2 + (13 if i % 2 else -4) + 4 * math.sin(on * 26 + i * 1.7), -h - 14 + h * i / n))
    p = poly([(x + a, y) for a, y in edge] + [(x - a, y) for a, y in edge[::-1]], 3)
    c.drawRect(skia.Rect.MakeLTRB(x - 9, -h - 60, x + 9, 0), fill((120, 128, 176)))
    c.drawPath(p, fill((36, 104, 226)))
    c.save()
    c.clipPath(p, True)
    for i in range(-2, 9):                                   # light spiral that climbs while the roller turns
        y = -h + i * 84 - turn % 84
        q = poly([(x - w, y + 70), (x + w, y - 14), (x + w, y + 22), (x - w, y + 106)])
        c.drawPath(q, fill((104, 192, 255)))
    for i in range(n + 1):                                   # bristles
        y = -h - 14 + h * i / n
        c.drawLine(x - w, y + 5, x + w, y - 5, line((18, 58, 168), 2.4, 0.5))
    c.drawRect(skia.Rect.MakeLTRB(x - w, -h - 40, x - w * 0.36, 10), fill((14, 30, 110), 0.35, 8))
    c.drawRect(skia.Rect.MakeLTRB(x + w * 0.24, -h - 40, x + w, 10), fill((14, 30, 110), 0.45, 8))
    c.restore()
    outline(c, p, 3, 0.4)


# ---- the building itself
def gate_back(c):
    c.drawOval(oval(0, 4, 420, 26), fill((6, 8, 30), 0.55, 10))
    c.drawRect(skia.Rect.MakeLTRB(-330, -580, 330, 0), fill(WHITE, 0.96, shader=vgrad(-580, 0, [(40, 42, 116), (62, 74, 166), (84, 110, 196)])))
    for i in range(1, 6):
        c.drawLine(-330 + i * 110, -580, -330 + i * 110, 0, line((120, 150, 230), 3, 0.22))
    for i in range(1, 5):
        c.drawLine(-330, -i * 116, 330, -i * 116, line((120, 150, 230), 3, 0.22))
    c.drawPath(poly([(-330, 0), (330, 0), (400, 34), (-400, 34)]), fill((60, 66, 150)))


def gate_front(c, t, on=0.0, inset=0.0):
    for sx in (-1, 1):
        c.save()
        brush(c, sx * (278 - inset), t, on if sx < 0 else -on + 0.7)
        c.restore()
    for sx in (-1, 1):
        q = rr(sx * 352 - 32, -590, sx * 352 + 32, 8, 10)
        c.drawRRect(q, fill(WHITE, shader=vgrad(-590, 0, [(236, 240, 255), (168, 178, 226)])))
        c.save()
        c.clipRRect(q, True)
        for j in range(6):
            y = -560 + j * 110
            c.drawPath(poly([(sx * 352 - 40, y + 40), (sx * 352 + 40, y), (sx * 352 + 40, y + 40), (sx * 352 - 40, y + 80)]), fill(MINT, 0.9))
        c.restore()
        c.drawRRect(q, line(INK, 4, 0.35))
    roof = poly([(-412, -556), (-384, -650), (384, -650), (412, -556)], 16)
    c.drawPath(roof, fill(WHITE, shader=vgrad(-650, -556, [(166, 122, 255), VIOLET, (96, 54, 196)])))
    outline(c, roof, 4, 0.4)
    c.drawRRect(rr(-396, -572, 396, -556, 8), fill(MINT))
    # picture sign: drop + bubbles, no words
    c.drawCircle(0, -676, 88, fill((92, 190, 255), 0.5, 18))
    c.drawCircle(0, -676, 80, fill(WHITE))
    c.drawCircle(0, -676, 70, fill(WHITE, shader=vgrad(-746, -606, [(60, 150, 250), (34, 84, 206)])))
    d = skia.Path().moveTo(-12, -732)
    d.cubicTo(20, -690, 26, -676, 26, -660)
    d.cubicTo(26, -636, 8, -622, -12, -622)
    d.cubicTo(-32, -622, -50, -636, -50, -660)
    d.cubicTo(-50, -676, -44, -690, -12, -732)
    c.drawPath(d, fill(WHITE))
    c.drawPath(spline([(-34, -658), (-30, -644), (-18, -637)], False), line(SKY, 6))
    for x, y, r in ((38, -696, 15), (50, -662, 9), (22, -712, 8)):
        c.drawCircle(x, y, r, line(WHITE, 5))


def spray(c, t, a, half=300, y1=0.0, hole=False):
    """Water lines from the roof."""
    if a <= 0.01:
        return
    for i in range(40):
        q = rnd("spray", i)
        u = (t * (1.7 + q[2]) + q[1]) % 1
        x, y = (q[0] * 2 - 1) * half, -556 + (556 + y1) * u
        if hole and -90 < x < 140 and -430 < y < -210:
            continue
        c.drawLine(x, y, x + 5 * (q[3] - 0.5), y + 44, line((190, 230, 255), 5, 0.65 * a))


def suds(c, t, a, n=26, half=300, h=420, hole=False):
    """Loose foam and soap bubbles in the air."""
    if a <= 0.01:
        return
    for i in range(n):
        q = rnd("suds", i)
        u = (t * (0.5 + 0.5 * q[2]) + q[1]) % 1
        x, y = (q[0] * 2 - 1) * half + 14 * math.sin(t * 5 + i), -30 - h * u
        r = (10 + 20 * q[3]) * math.sin(math.pi * u) * a
        if hole and -90 < x < 150:                           # nothing in front of the driver's face
            continue
        if i % 3:
            foam_blob(c, x, y, r)
        else:
            c.drawCircle(x, y, r * 1.2, line((206, 236, 255), 4, 0.8 * a))


# ================================================================ street
@lru_cache(maxsize=1)
def far_pic():
    """Night town skyline, wide enough for both camera positions."""
    rec = skia.PictureRecorder()
    c = rec.beginRecording(skia.Rect.MakeLTRB(-1600, 0, 3000, H))
    for i in range(44):
        a, b, d, e, *_ = rnd("house", i)
        x, w, h = -1600 + i * 104, 96 + 34 * a, 90 + 170 * b
        c.drawRect(skia.Rect.MakeLTRB(x, HORIZON - h, x + w, HORIZON + 4), fill(mix((26, 30, 84), (40, 34, 104), d)))
        for j in range(int(h // 46)):
            for m in range(3):
                if rnd(f"win{i}{j}", m)[0] > 0.62:
                    c.drawRect(skia.Rect.MakeXYWH(x + 16 + m * 28, HORIZON - h + 16 + j * 44, 13, 18), fill((255, 214, 120), 0.32))
    return rec.finishRecordingAsPicture()


def street(c, dx, far=None, t=0.0):
    """dx = how far the camera moved things to the right (0 at the car, large negative at the wash).

    far = x of the far object (car wash seen from the car, or the car seen from the wash): the side road
    runs from the parking strip to it."""
    c.drawCircle(530, 880, 420, fill(VIOLET, 0.20, 60))
    c.drawCircle(530, 880, 350, fill(WHITE, 0.60, shader=vgrad(530, 1230, [(104, 78, 206), (62, 52, 150), (34, 34, 100)])))
    c.drawCircle(530, 880, 350, line(VIOLET_LIGHT, 5, 0.22))
    c.save()
    c.translate(dx * 0.35, 0)
    c.drawPicture(far_pic())
    c.restore()
    c.drawRect(skia.Rect.MakeLTRB(0, HORIZON, W, H), fill(WHITE, shader=vgrad(HORIZON, 1560, [(48, 66, 136), (54, 58, 142), (62, 62, 150)])))
    c.drawRect(skia.Rect.MakeLTRB(0, HORIZON, W, HORIZON + 4), fill(MINT, 0.45))
    if far is not None:
        f, n = far, 540 + (far - 540) * 0.15
        l, r = [], []
        for i in range(21):
            u = i / 20
            y = HORIZON + 6 + (1650 - HORIZON) * u ** 1.5
            x = lerp(f, n, u) + 70 * math.sin(math.pi * u) * (1 if far < 540 else -1)
            w = lerp(50, 330, u ** 1.2)
            l.append((x - w, y))
            r.append((x + w, y))
        p = spline(l + r[::-1], True, 0.4)
        c.drawPath(p, fill(WHITE, shader=vgrad(HORIZON, 1560, [(42, 42, 104), (38, 38, 98)])))
        for q in (l, r):
            c.drawPath(spline(q, False), line((150, 150, 230), 4, 0.5))
        for i in range(1, 20, 2):
            m = [((l[j][0] + r[j][0]) / 2, l[j][1]) for j in (i, i + 1)]
            c.drawLine(*m[0], *m[1], line((230, 232, 255), 3 + 7 * i / 20, 0.6))
    # kerb and the main road in front
    c.drawRect(skia.Rect.MakeLTRB(0, 1560, W, 1580), fill((146, 146, 220)))
    c.drawRect(skia.Rect.MakeLTRB(0, 1578, W, 1592), fill((44, 44, 104)))
    c.drawRect(skia.Rect.MakeLTRB(0, 1590, W, H), fill(WHITE, shader=vgrad(1590, H, [(34, 36, 86), (16, 18, 50)])))
    for i in range(-1, 6):
        x = i * 260 + dx % 260
        c.drawPath(poly([(x, 1806), (x + 130, 1806), (x + 122, 1822), (x - 8, 1822)]), fill((214, 216, 255), 0.45))


def puddle(c, x, y, t, k=1.0):
    p = spline([(x - 200, y), (x - 130, y - 30), (x - 20, y - 26), (x + 90, y - 40), (x + 210, y - 14), (x + 190, y + 20),
                (x + 70, y + 26), (x - 20, y + 42), (x - 150, y + 30)])
    c.drawPath(p, fill(MUD_LO))
    c.drawPath(p, line(MUD, 6, 0.8))
    b = math.sin(TAU * t / 1.25)
    c.drawPath(spline([(x - 100 + 6 * b, y - 8), (x - 30, y - 12), (x + 40 + 6 * b, y - 8)], False), line((206, 170, 140), 5, 0.6))


def sign(c, x, y):
    """Road sign 50 m; y = its foot."""
    c.drawRRect(rr(x - 8, y - 210, x + 8, y, 4), fill((176, 184, 224)))
    c.drawRRect(rr(x - 108, y - 312, x + 108, y - 196, 22), fill((4, 6, 24), 0.4, 10))
    c.drawRRect(rr(x - 108, y - 316, x + 108, y - 200, 22), fill(WHITE))
    c.drawRRect(rr(x - 99, y - 307, x + 99, y - 209, 15), fill((38, 104, 232)))
    txt(c, "50 m", x, y - 258, 64, WHITE, "extrabold")


FARW, FARS = 440.0, 0.405                                    # the distant car wash in the car shot
CARX, CARY = 474.0, 1446.0


def far_gate(c, x, t):
    c.save()
    c.translate(x, HORIZON + 14)
    c.scale(FARS, FARS)
    gate_back(c)
    gate_front(c, t, t * 0.35)
    c.restore()


def chrome(c, misol=True, handle=True):
    A.DARS = DARS
    A.chrome(c, misol, handle)


def quiet_car(t):
    """The dirty car idles: body breathes a little on its springs."""
    return dict(sag=7 + 2.5 * math.sin(TAU * t / 1.25), light=0.42 + 0.06 * math.sin(TAU * t / 2.5))


# ================================================================ scene 1
def splat(c, x, y, u):
    """Mud on the ground after a chunk has landed; u = seconds since then."""
    k = e_out(u / 0.12)
    c.drawPath(blob_path(x, y, 52 * k, 14 * k, 91), fill(MUD_LO))
    c.drawPath(blob_path(x - 6, y - 3, 30 * k, 7 * k, 92), fill(MUD_HI, 0.6))
    if u < 0.45:
        for i in range(8):
            q = rnd("spl", i)
            vx, vy = (q[0] - 0.5) * 460, 180 + 260 * q[1]
            c.drawCircle(x + vx * u, y - vy * u + 900 * u * u, 9 * (1 - u / 0.5) + 2, fill(MUD))


def headline(c, a, b, ca=WHITE, cb=MINT, s=1.0, size=(80, 88)):
    txt(c, a, W / 2, 440, size[0], ca, scale=s)
    txt(c, b, W / 2, 562, size[1], cb, scale=s)


def drop_chunk(c, t):
    if t < 0.6:
        return
    x0, y0 = CARX + CHUNK[0], CARY + CHUNK[1] - 14
    u = t - 0.6
    y = y0 + 1500 * u * u
    x, g = x0 + 170 * u, CARY + 38
    if y < g:
        c.drawPath(blob_path(x, y, 34, 26, 77), fill(MUD_LO))
        c.drawPath(blob_path(x - 4, y - 8, 20, 10, 78), fill(MUD_HI, 0.7))
    else:
        splat(c, x0 + 170 * math.sqrt((g - y0) / 1500), g, t - 0.6 - math.sqrt((g - y0) / 1500))


def sc1(c, t, with_panel=True):                              # 0.0-3.5 the riddle
    base_bg(c, t)
    street(c, 0, FARW, t)
    far_gate(c, FARW, t)
    sign(c, 790, HORIZON + 22)
    q = quiet_car(t)
    q["sag"] -= 9 * decay(t, 0.6, 6, 22)
    car(c, CARX, CARY, 1.0, t, chunk=t < 0.6, **q)
    puddle(c, 560, 1690, t)
    p, b = idle_drv(t, lid=blinker(t, (0.9, 3.0))), idle_bot(t, lid=blinker(t, (1.1, 2.7)))
    k = ramp(t, 1.24, 1.42) * (1 - ramp(t, 1.98, 2.12))      # looks at the key
    p["look"] = lerp(p["look"], (1.0, 0.75), k)
    p["hrot"] = lerp(p["hrot"], 7.0, k)
    p["hr"] = lerp(p["hr"], (186.0, -346.0), k)
    p["brow"] = lerp(p["brow"], (1.4, 0.0), k)
    m = ramp(t, 2.06, 2.24) * (1 - ramp(t, 3.1, 3.34))       # then at his foot
    p["look"] = lerp(p["look"], (0.5, 1.5), m)
    p["hrot"] = lerp(p["hrot"], 8.0, m)
    p["brow"] = lerp(p["brow"], (1.2, 0.5), m)
    p["fr"] = (40.0 * m, 40.0 * m + 10 * m * math.sin(TAU * t / 0.4))
    p["lean"] = lerp(p["lean"], -4.0, m)
    if 0.72 < t < 1.2:
        b["look"] = (-1.0, 0.7)
        p["look"] = (1.0, 0.7)
    b["look"] = lerp(b["look"], (-1.0, 0.2), k)
    b["look"] = lerp(b["look"], (-1.0, 0.8), m)
    drop_chunk(c, t)
    driver(c, p, t)
    bot(c, b, t)
    if with_panel:
        A.panel(c, 1 - clamp((t - 0.5) / 3.0), True)
        headline(c, "Moykaga piyodami", "yoki mashinada?")
        chrome(c, True, False)


# ================================================================ scene 2
def foot_icon(c, x, y, s=1.0, color=NAVY_TOP):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    for dx, dy, r in ((-22, 14, -10), (22, -12, 10)):
        c.save()
        c.translate(dx, dy)
        c.rotate(r)
        c.drawPath(spline([(0, -26), (13, -16), (11, 2), (-11, 2), (-13, -16)]), fill(color))
        c.drawPath(spline([(-9, 8), (9, 8), (9, 22), (0, 27), (-9, 22)]), fill(color))
        c.restore()
    c.restore()


def wheel_icon(c, x, y, s=1.0, color=NAVY_TOP, rot=0.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    c.drawCircle(0, 0, 34, line(color, 10))
    c.drawCircle(0, 2, 10, fill(color))
    for a in (180, 0, 90):
        r = math.radians(a)
        c.drawLine(0, 2, math.cos(r) * 32, math.sin(r) * 32, line(color, 9))
    c.restore()


def sc2(c, t):                                               # 3.5-7.5 a hasty answer
    base_bg(c, t)
    k = e_inout((t - 3.5) / 0.55)
    z = 1 + 0.05 * k
    dx = 900 * k                                             # the far wash and its sign leave to the right
    street(c, dx * 0.4, FARW + dx, t)
    if dx < 860:
        far_gate(c, FARW + dx, t)
        sign(c, 790 + dx, HORIZON + 22)
    c.save()
    c.translate(620, 1482)
    c.scale(z, z)
    c.translate(-620, -1482)
    q = quiet_car(t)
    if t > 6.6:
        q["light"] = 0.0 if 6.82 <= t < 7.02 else (1.0 if 7.02 <= t < 7.3 else 0.35)
        q["sag"] += 12 * ramp(t, 6.6, 6.84) - 20 * decay(t, 7.02, 7, 24)
    car(c, CARX, CARY, 1.0, t, chunk=False, **q)
    splat(c, CARX + CHUNK[0] + 72, CARY + 38, 9)
    c.restore()
    puddle(c, 560, 1690, t)
    c.save()
    c.translate(620, 1482)
    c.scale(z, z)
    c.translate(-620, -1482)
    p, b = idle_drv(t, lid=blinker(t, (5.2,))), idle_bot(t, lid=blinker(t, (4.2, 5.9)), x=886 - 22 * k)
    talk = 1 - ramp(t, 4.4, 4.6)
    p["open"] = (0.35 + 0.35 * abs(math.sin(t * 13))) * talk
    p["look"] = (0.9, 0.0)
    b["look"] = (-0.95, 0.0)
    feet = None
    if t >= 4.6:                                             # typing: too quick, no thinking
        b["lupa"] = 0.0
    if t >= 5.4:
        h = pop(t, 5.4, 0.25)
        b["heart"] = clamp(h)
        b["hop"] = 34 * bump(t, 5.4, 0.35)
        g = ramp(t, 5.44, 5.7)
        b["hr"] = lerp(b["hr"], (196.0 + 8 * math.sin(t * 9), -396.0), g)       # shows the way
        b["spread"] = 0.35
        b["beak"] = (0.4 + 0.5 * abs(math.sin(t * 12))) * (1 - ramp(t, 6.4, 6.6))
        b["look"] = lerp((-0.9, 0.0), (0.9, -0.1), ramp(t, 5.9, 6.1))
        b["brow"] = 1.0
        p["happy"] = 1.0 if 5.9 < t < 6.6 else 0.0
        p["hop"] = 22 * abs(math.sin((t - 5.9) * 11)) if 5.9 < t < 6.47 else 0.0
    if t >= 6.6:
        u = t - 6.6
        go = 560 * u + 230 * u * u
        ph = u / 0.44
        p["x"] += go
        b["x"] += go * 1.05
        p["fl"], p["fr"] = march(ph)
        feet = march(ph + 0.5, 54, 30)
        p.update(lean=-4 + 3 * math.sin(TAU * ph), hop=10 * abs(math.sin(TAU * ph)), look=(1.0, -0.4), open=0.0, hrot=-3.0,
                 hl=(-128 + 26 * math.sin(TAU * ph), -200))
        b.update(lean=-3 + 4 * math.sin(TAU * ph), hop=8 * abs(math.sin(TAU * ph)), look=(0.9, -0.5), happy=0.0)
    driver(c, p, t)
    bot(c, b, t, feet)
    c.restore()
    hx = min(430, 200 + max(0, p["x"] - 175) * 0.6)
    bubble(c, [], (96, 344, 838, 668), (hx, 1000), WHITE, NAVY_TOP, 60, 1.0, 0.16)
    txt(c, "Mashinani yuvdiraman.", 467, 404, 56, NAVY_TOP, "extrabold")
    txt(c, "Moyka 50 metr.", 467, 480, 56, NAVY_TOP, "extrabold")
    for i, x in enumerate((352, 582)):
        on = bump((t - 3.5) % 1.25, 0.62 * i, 0.62) if t < 5.4 else (1.0 if i == 0 else 0.0)
        r = 52 + 5 * on
        c.drawRRect(rr(x - r * 1.5, 588 - r, x + r * 1.5, 588 + r, 30), fill(mix((226, 226, 246), MINT, on)))
        if i:
            wheel_icon(c, x, 588, 1.0, NAVY_TOP, 22 * math.sin(t * 5) * on)
        else:
            foot_icon(c, x, 588, 1.25)
    tip = (min(930, 905 + max(0, b["x"] - 886) * 0.3), 1000)
    if 4.6 <= t < 5.4:
        T.typing(c, (712, 742, 914, 836), tip, VIOLET, t, 4.6)
    elif t >= 5.4:
        bubble(c, ["Piyoda boring,", "yaqin-ku!"], (500, 700, 960, 880), tip, VIOLET, WHITE, 55, pop(t, 5.4, 0.25), 0.8)
    chrome(c)


# ================================================================ scenes 3 and 4: at the car wash
GATEY = 1470.0


def wash(c, g, t, on, inset, inside, water=0.0, foamy=0.0, hole=False):
    """Gate at screen x = g; inside() draws what stands between the brushes, in gate coordinates + g."""
    c.save()
    c.translate(g, GATEY)
    gate_back(c)
    c.restore()
    inside()
    c.save()
    c.translate(g, GATEY)
    spray(c, t, water, hole=hole)
    gate_front(c, t, on, inset)
    suds(c, t, foamy, hole=hole)
    c.restore()


def far_car(c, x, t, beep=0.0, glow=0.0, link=0.0):
    y = HORIZON + 34
    if glow > 0:                                             # lonely in a pool of light
        c.drawPath(poly([(x - 46, 660), (x + 46, 660), (x + 200, y + 10), (x - 200, y + 10)]), fill((190, 180, 255), 0.16 * glow, 12))
        c.drawOval(oval(x, y + 8, 190, 26), fill((200, 190, 255), 0.35 * glow, 8))
    if link > 0:
        c.drawRRect(rr(x - 145, y - 185, x + 145, y + 18, 26), line(MINT, 7, link))
    q = quiet_car(t)
    if beep:
        q["light"] = beep
        q["sag"] -= 14 * beep
    car(c, x, y, 0.42, t, chunk=False, hop=24 * beep, **q)
    if beep > 0.05:
        for i in range(3):
            r = 34 + 24 * i
            c.drawArc(skia.Rect.MakeLTRB(x + 150 - r, y - 82 - r, x + 150 + r, y - 82 + r), -42, 84, False, line(YELLOW, 7, beep))


def sc3(c, t):                                               # 7.5-11.5 arrived, without the car
    base_bg(c, t)
    pan = e_inout((t - 9.66) / 0.42)
    g = 560 + 330 * pan
    street(c, -1900 + 330 * pan, g - 690, t)
    arr = 1 - e_out((t - 7.5) / 0.32)
    far_car(c, g - 690, t, bump(t, 10.6, 0.34), 1.0)
    on = 0.0 if t < 8.2 else min(t, 9.2) - 8.2
    inset = 100 * ramp(t, 8.12, 8.4) * (1 - ramp(t, 9.2, 9.5))
    k = clamp((t - 8.36) / 0.8)
    b = idle_bot(t, x=g - 60 * arr, y=1492.0, s=0.72, heart=1.0, lupa=0.0, look=(-0.2, -0.3), brow=1.0, lid=blinker(t, (9.42, 10.3)))
    b.update(hl=(-178.0, -196.0), hr=(178.0, -196.0), spread=0.1)
    feet = None
    if t < 7.82:
        ph = (t - 7.5) / 0.32
        feet = march(ph * 0.75, 50 * (1 - ph * 0.4), 30)
        b["hop"] = 10 * abs(math.sin(ph * 6))
    if t < 8.2:                                              # proud
        b["sq"] = -0.05 * bump(t, 7.8, 0.4)
        b["happy"] = 1.0 if t > 7.86 else 0.0
        b["beak"] = 0.5
    elif t < 9.2:
        b["look"] = (0.9 * math.sin(t * 13), -0.1)
        b["lean"] = 5 * math.sin(t * 30)
        b["beak"] = 0.9
        b["brow"] = 1.8
        b["hl"], b["hr"] = (-196.0, -330.0 - 40 * math.sin(t * 22)), (196.0, -330.0 + 40 * math.sin(t * 22))
    else:
        b.update(look=(0.0, 0.05), sway=0.0, lean=0.0, sq=0.0)
        if t > 9.8:
            b["look"] = (-1.0, 0.0)

    def inside():
        bot(c, b, t, feet)
        foam_on_bot(c, b, t, k)

    wash(c, g, t, on * 2.4, inset, inside, bump(t, 8.2, 1.05) ** 0.5, bump(t, 8.25, 1.6) ** 0.5)
    if 9.2 < t < 9.9:                                        # one last flake falls in the silence
        u = (t - 9.2) / 0.6
        foam_blob(c, g + 118 + 10 * math.sin(u * 9), 1010 + 440 * u * u, 20)
    p = idle_drv(t, x=g - 400 - 70 * arr, y=1500.0, look=(0.9, 0.0), lid=blinker(t, (8.0, 9.4)))
    p["hl"] = (-120.0, -190.0)
    if t < 7.82:
        p["fl"], p["fr"] = march((t - 7.5) / 0.32 * 0.75 + 0.5, 50, 30)
    elif t < 8.2:
        p.update(smile=1.0, open=0.4, happy=1.0, hop=16 * bump(t, 7.84, 0.3))
    elif t < 9.6:
        s = ramp(t, 8.24, 8.4)
        p.update(open=0.75 * s, smile=-1.0, brow=(0.5 + 1.2 * s, 0.6), lean=-5 * s, look=(1.0, 0.0))
        p["hl"] = lerp((-120.0, -190.0), (-150.0, -330.0), s * (1 - ramp(t, 9.2, 9.4)))
        if t > 9.2:
            p.update(open=0.0, brow=(1.4, 0.4))
    else:
        s = ramp(t, 9.6, 9.76)
        p.update(look=(lerp(1.0, -1.3, s), 0.0), hrot=lerp(0, -8, s), open=0.0 if t < 9.78 else 0.8, smile=-1.0, brow=(1.7, 0.5))
        s2 = ramp(t, 9.85, 10.05)
        p["hl"] = lerp((-120.0, -190.0), (-206.0, -322.0 + 5 * math.sin(t * 10)), s2)
        p["hop"] = 44 * bump(t, 10.68, 0.3)
        b["hop"] = 0
    driver(c, p, t)
    if t >= 9.6:
        txt(c, "Mashina qani?", W / 2, 460, 114, YELLOW, scale=0.8 + 0.2 * pop(t, 9.6, 0.26), shadow=0.8)
    chrome(c)


def thread(c, g, t, k, a):
    """Mint string: bubble -> car -> gate, drawn progressively, with beads running towards the gate."""
    fx, fy = g - 690, HORIZON - 150
    p = skia.Path().moveTo(300, 684)
    p.cubicTo(300, 760, fx, 760, fx, fy)
    p.cubicTo(fx + 60, fy - 110, g - 480, 950, g - 366, 930)
    m = skia.PathMeasure(p, False)
    ln = m.getLength()
    out = skia.Path()
    m.getSegment(0, ln * k, out, True)
    c.drawPath(out, line(MINT, 20, 0.4 * a, 9))
    c.drawPath(out, line(MINT, 9, a))
    e = m.getPosTan(ln * k)[0]
    c.drawCircle(e.x(), e.y(), 14, fill(WHITE, a))
    if k >= 1:
        for i in range(3):
            u = 0.42 + 0.58 * ((t * 0.9 + i / 3) % 1)
            q = m.getPosTan(ln * u)[0]
            c.drawCircle(q.x(), q.y(), 10, fill(WHITE, a))
        c.drawCircle(g - 366, 930, 20, fill(MINT, a))
        c.drawCircle(g - 366, 930, 9, fill(WHITE, a))


def sc4(c, t):                                               # 11.5-16.5 the condition is written down
    base_bg(c, t)
    pan = e_inout((t - 14.95) / 0.5)
    g = 890 - 420 * pan
    street(c, -1570 - 420 * pan, g - 690, t)
    link = ramp(t, 12.75, 12.95) * (1 - ramp(t, 14.5, 14.62))
    if t < 15.3:
        far_car(c, g - 690, t, 0.7 * bump(t, 12.95, 0.4), 1.0, link)
    b = idle_bot(t, x=g + 420 * ramp(t, 15.02, 15.36), y=1492.0 + 14 * ramp(t, 15.02, 15.36), s=0.72 - 0.05 * ramp(t, 15.0, 15.36),
                 look=(-0.9, 0.0), heart=0.0, lupa=0.0, lid=blinker(t, (12.7, 13.9)))
    b["hl"], b["hr"] = (-160.0, -170.0), (166.0, -170.0)
    shake = t < 12.15
    foam = 1 - ramp(t, 11.62, 12.05)
    if shake:
        w = 1 - ramp(t, 11.95, 12.15)
        b.update(lean=11 * math.sin((t - 11.5) * 34) * w, sway=1.4 * math.sin((t - 11.5) * 34 - 1), spread=0.6, look=(0.0, 0.0),
                 lid=0.0 if foam > 0.5 else 1.0 * w)
        h = 60 * math.sin((t - 11.5) * 34) * w
        b["hl"], b["hr"] = (-190.0, -230.0 + h), (190.0, -230.0 - h)
    b["heart"] = 1.0 * ramp(t, 12.0, 12.15) * (1 - ramp(t, 13.42, 13.52))
    b["lupa"] = clamp(pop(t, 13.5, 0.25))
    if 13.5 <= t < 14.4:                                     # the penny drops
        b.update(brow=1.6, hop=22 * bump(t, 13.52, 0.3), look=lerp((-0.9, 0.0), (-0.6, -0.8), ramp(t, 13.7, 13.9)))
        b["hl"] = lerp(b["hl"], (-34.0, -304.0), ramp(t, 13.6, 13.85))
    fp = ramp(t, 14.36, 14.44) * (1 - ramp(t, 14.86, 15.05))
    if t >= 14.36:                                           # slaps its forehead, above the eyes
        b["hr"] = lerp((166.0, -170.0), (116.0, -535.0), fp)
        b["spread"] = lerp(0.2, 0.0, fp)
        b["lean"] = -7 * bump(t, 14.42, 0.4)
        b["sq"] = 0.06 * bump(t, 14.42, 0.25)
        b["beak"] = 0.4 + 0.4 * abs(math.sin(t * 12)) if t < 15.6 else 0.6
        b["brow"] = 1.4
        b["look"] = (-0.8, 0.0)
    if 15.02 <= t < 15.45:
        b["hop"] = 120 * bump(t, 15.02, 0.36)
        b["look"] = (-0.9, 0.0)
    if t > 15.95:
        b.update(happy=1.0, hop=18 * abs(math.sin(TAU * t / 1.25)))
        b["hl"], b["hr"] = (-196.0, -360.0 + 26 * math.sin(t * 14)), (196.0, -360.0 - 26 * math.sin(t * 14))
    u = clamp((t - 15.4) / 0.55)
    cx = g - 1150 * (1 - e_out(u))
    scrub = ramp(t, 15.95, 16.1)
    who = dict(look=(0.8, 0.1), happy=1.0 if t > 16.0 else 0.0, open=0.6, brow=(1.0, 0.0), smile=1.0)

    def car_in():
        car(c, cx, GATEY + 12, 0.94, t, mud=1 - 0.45 * ramp(t, 16.0, 16.5), chunk=False, roll=cx * 0.95, light=0.8, who=who,
            sag=4 + 9 * decay(t, 15.95, 7, 26), tilt=-2.0 * (1 - u) + 1.6 * decay(t, 15.9, 7, 22))

    def inside():
        if t < 15.03:
            bot(c, b, t)
            foam_on_bot(c, b, t, foam)
        if t >= 15.4:
            c.save()
            c.clipRect(skia.Rect.MakeLTRB(g - 330, 0, W + 400, H))
            car_in()
            c.restore()

    wash(c, g, t, max(0.0, t - 15.8) * 2.4, 24 * scrub * (1 + math.sin(t * 5)), inside, scrub, scrub, True)
    if t >= 15.4 and cx < g - 20:                            # the part still outside the gate is in front of the post
        c.save()
        c.clipRect(skia.Rect.MakeLTRB(-600, 0, min(g - 326, cx + 330), H))
        car_in()
        c.restore()
        for i in range(4):
            y = 1130 + 74 * i
            c.drawLine(cx - 340 - 260 * rnd("zoom", i)[0], y, cx - 330, y, line(WHITE, 6, 0.5 * (1 - u)))
    if t >= 15.03:
        bot(c, b, t)
    if 11.55 < t < 12.7:                                     # foam flies off in all directions
        for i in range(26):
            q = rnd("fly", i)
            v = t - 11.6 - 0.35 * q[0]
            if 0 < v < 0.75:
                sx = 1 if i % 2 else -1
                x, y = g + sx * (90 + (240 + 420 * q[1]) * v), 1010 + 380 * q[2] - (330 + 300 * q[3]) * v + 1300 * v * v
                foam_blob(c, x, y, (16 + 20 * q[4]) * (1 - 0.5 * v))
    if t < 15.25:
        p = idle_drv(t, x=g - 400, y=1500.0, look=(0.9, -0.1), lid=blinker(t, (12.0, 14.0)))
        p["hl"] = (-120.0, -190.0)
        if t < 12.1:
            s = 1 - ramp(t, 11.95, 12.1)
            p.update(lid=0.8 * s, open=0.0, smile=-1.0 if s > 0.5 else 1.0, lean=-5 * s, brow=(0.2, -0.4))
        elif 12.4 <= t < 14.4:
            p["open"] = 0.3 + 0.45 * abs(math.sin(t * 12)) if t < 13.6 else 0.0
            s = ramp(t, 12.6, 12.8)
            p["look"] = lerp((0.9, 0.0), (-1.0, -0.2), s * (1 - ramp(t, 13.2, 13.4)))
            p["hl"] = lerp(p["hl"], (-206.0, -330.0), s * (1 - ramp(t, 13.9, 14.1)))
            p["brow"] = (1.3, 0.0)
        elif t >= 14.4:
            p.update(happy=1.0, open=0.8)
        if t >= 14.5:
            v = t - 14.5
            p["x"] -= 700 * v + 900 * v * v
            p["fl"], p["fr"] = march(-v / 0.3, 74, 46)
            p.update(lean=-9.0, hop=20 * abs(math.sin(TAU * v / 0.3)), look=(-1.2, 0.0), happy=0.0)
        driver(c, p, t)
    if 12.4 <= t < 14.6:
        k = pop(t, 12.4, 0.26) * (1 - ramp(t, 14.5, 14.6))
        if k > 0.02:
            bubble(c, ["Mashina moykada", "bo‘lishi kerak."], (96, 498, 690, 690), (478, 1010), WHITE, NAVY_TOP, 58, k, 0.62)
    if 12.6 <= t < 14.62:
        thread(c, g, t, e_inout((t - 12.6) / 0.7), 1 - ramp(t, 14.48, 14.6))
    if t < 14.4:
        txt(c, "Shartni ham yozing:", W / 2, 416, 86, MINT, scale=0.9 + 0.1 * pop(t, 11.5, 0.24), shadow=0.8)
    else:
        bubble(c, ["Unda mashinada boring!"], (130, 348 + 180 * pan, 960, 476 + 180 * pan), (b["x"] + 6, lerp(575, 985, pan)), VIOLET, WHITE, 62,
               pop(t, 14.4, 0.25), 0.9)
    chrome(c)


# ================================================================ scene 5
def cube(c, x, y, a, kind, t, rot=0.0):
    """Block with a picture on its face: 0 = shiny car, 1 = the car inside the wash."""
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    h, d = a / 2, a * 0.16
    c.drawRRect(rr(-h, -h + 6, h + d, h + 8, 14), fill((4, 6, 24), 0.5, 9))
    c.drawPath(poly([(-h, -h), (-h + d, -h - d), (h + d, -h - d), (h, -h)], 3), fill((255, 240, 170)))
    c.drawPath(poly([(h, -h), (h + d, -h - d), (h + d, h - d), (h, h)], 3), fill((214, 150, 40)))
    face = rr(-h, -h, h, h, a * 0.09)
    c.drawRRect(face, fill(YELLOW))
    f = rr(-h + a * 0.07, -h + a * 0.07, h - a * 0.07, h - a * 0.07, a * 0.06)
    c.drawRRect(f, fill(WHITE, shader=vgrad(-h, h, [(70, 62, 170), (40, 42, 112)])))
    c.save()
    c.clipRRect(f, True)
    if kind == 0:
        car(c, 0, a * 0.27, a / 740, 0.3, mud=0.0, shine=0.0, light=0.2)
        for sx, sy, r in ((-0.30, -0.24, 0.13), (0.27, -0.16, 0.10), (0.02, -0.32, 0.08)):
            star4(c, sx * a, sy * a, r * a * (0.8 + 0.2 * math.sin(t * 6 + sx * 9)), 1.0)
    else:
        c.translate(0, a * 0.40)
        c.scale(a / 940, a / 940)
        gate_back(c)
        car(c, 0, 10, 0.86, 0.3, mud=0.0, light=0.2)
        gate_front(c, 0, 0.0)
    c.restore()
    c.restore()


def text_w(s, size):
    return O.text_image(((s, WHITE),), size, "extrabold")[1]


def slot_line(c, before, after, y, size, inner, t0, t, alpha=1.0, scale=1.0):
    """before [ slot ] after, centred at x = 525; returns the centre of the slot."""
    bs = size * 1.5
    bw = text_w("[", bs)
    gap = size * 0.26
    w = text_w(before, size) + gap + bw + inner + bw + (gap if after not in ".," else 4) + text_w(after, size)
    x = 525 - w / 2
    txt(c, before, x, y, size, WHITE, align="l", alpha=alpha)
    x += text_w(before, size) + gap
    c.drawRRect(rr(x + 6, y - inner * 0.44, x + 2 * bw + inner - 6, y + inner * 0.44, 14), fill(MINT, 0.14 * alpha))
    txt(c, "[", x, y - size * 0.02, bs, MINT, align="l", alpha=alpha)
    cx = x + bw + inner / 2
    if t < t0:
        for i in (-1, 0, 1):
            c.drawCircle(cx + i * 30, y + size * 0.28, 8, fill(MINT, alpha * (0.6 + 0.4 * math.sin(t * 7 - i))))
    x += bw + inner
    txt(c, "]", x, y - size * 0.02, bs, MINT, align="l", alpha=alpha)
    txt(c, after, x + bw + (gap if after not in ".," else 4), y, size, WHITE, align="l", alpha=alpha)
    return cx, y


def sc5(c, t):                                               # 16.5-21.5 the ready-made sentence
    base_bg(c, t)
    street(c, -1990, -220.0, t)
    Z, G = 0.80, 575.0
    TH = (17.4, 18.8)
    out = e_inout((t - 20.0) / 0.95)
    b = idle_bot(t, x=176.0, y=1500.0, s=0.62, lupa=1.0, look=(0.7, -0.6), lid=blinker(t, (17.0, 18.4, 20.9)))
    b["hl"], b["hr"] = (-150.0, -180.0), (176.0, -210.0)
    if t > 20.0:
        b.update(look=(0.9, 0.0), happy=1.0 if 20.15 < t < 21.2 else 0.0, beak=0.6, hop=26 * abs(math.sin(TAU * t / 1.25)))
        b["hl"], b["hr"] = (-196.0, -340.0), (196.0, -330.0 + 24 * math.sin(t * 13))
    c.save()
    c.translate(G, 1470)
    c.scale(Z, Z)
    work = 1 - ramp(t, 19.6, 19.95)
    gate_back(c)
    mud = 0.55 * (1 - ramp(t, 16.5, 18.6))
    who = dict(look=(0.6, 0.0), happy=1.0, open=0.5 + 0.2 * math.sin(t * 6), smile=1.0, hrot=4 * math.sin(t * 5))
    cx = 325 * out
    spin = (min(t, 19.8) - 16.5 + 0.7) * 2.4

    def cr():
        car(c, cx, 12, 0.94, t, mud=mud, chunk=False, who=who, light=0.5 + 0.4 * bump(t, 20.05, 0.5), roll=cx * 0.95,
            sag=2 + 2.5 * math.sin(TAU * t / 0.6), shine=ramp(t, 19.4, 19.8), tilt=-1.5 * bump(t, 20.0, 0.5))

    cr()
    spray(c, t, work, hole=True)
    gate_front(c, t, spin, (26 + 26 * math.sin(t * 5)) * work)
    c.save()                                                 # the nose is always in front of the right roller and post
    c.clipRect(skia.Rect.MakeLTRB(170, -500, 1400, 13))
    cr()
    c.restore()
    if work > 0.01 and t < 20.0:                             # lather on the roof and the doors, never on the window
        dn = 60 * (1 - work)
        for i in range(17):
            q = rnd("lather", i)
            foam_blob(c, -240 + i * 20 + 6 * math.sin(t * 7 + i), -366 - 20 * q[0], (20 + 16 * q[1]) * work if work > 0.3 else 0)
        for i in range(9):
            q = rnd("lather2", i)
            foam_blob(c, -240 + i * 60 + 5 * math.sin(t * 6 + i), -150 - 44 * q[0] + dn, (18 + 14 * q[1]) * work if work > 0.3 else 0)
    suds(c, t, work, hole=True)
    if out > 0.3:                                            # a few bubbles stay behind it
        suds(c, t, 0.7 * bump(t, 20.3, 1.6), 12)
    c.restore()
    # ---- the card with the sentence
    up = 88 * e_inout((t - 18.0) / 0.25)
    if t < 18.0:
        txt(c, "Tayyor jumla:", W / 2, 400, 96, MINT, scale=0.88 + 0.12 * pop(t, 16.5, 0.24), shadow=0.8)
    if t >= 16.8:
        y0 = 466 - up - 12 * (up > 0) * e_inout((t - 18.0) / 0.25)
        n = 1 + e_out((t - 18.0) / 0.25) + e_out((t - 19.4) / 0.22)
        y1 = y0 + 46 + 134 * n
        k = 0.88 + 0.12 * pop(t, 16.8, 0.24)
        fl = bump(t, 20.0, 0.7)
        k *= 1 + 0.02 * fl
        c.save()
        c.translate(525, (y0 + y1) / 2)
        c.scale(k, k)
        c.translate(-525, -(y0 + y1) / 2)
        box = rr(90, y0, 960, y1, 44)
        if fl:
            c.drawRRect(box, line(MINT, 40, 0.85 * fl, 26))
        c.drawRRect(box, fill(DARK, 0.92))
        c.drawRRect(box, fill(MINT, 0.10 * fl))
        c.drawRRect(box, line(mix(MINT, WHITE, 0.5 * fl), 5 + 5 * fl, 0.75 + 0.25 * fl))
        ya, yb, yc = y0 + 90, y0 + 90 + 134, y0 + 90 + 262
        s1 = slot_line(c, "Maqsadim:", ".", ya, 88, 128, TH[0] + 0.05, t)
        s2 = None
        if t >= 18.0:
            s2 = slot_line(c, "Buning uchun", "shart.", yb, 58, 122, TH[1] + 0.05, t, clamp((t - 18.0 + 1 / FPS) / 0.12))
        if t >= 19.4:
            txt(c, "Qanday qilay?", 525, yc, 84, YELLOW, scale=0.85 + 0.15 * pop(t, 19.4, 0.24))
        for i, (ta, sl) in enumerate(zip(TH, (s1, s2))):
            if t >= ta and sl:
                g = decay(t, ta, 9, 26)
                cube(c, sl[0] - 6, sl[1] + 5 - 10 * g, 100, i, t, 5 * g)
                u = (t - ta) / 0.45
                if 0 < u < 1:
                    for j in range(8):
                        an = TAU * j / 8 + 0.3
                        r = 74 + 60 * e_out(u)
                        star4(c, sl[0] + math.cos(an) * r, sl[1] + math.sin(an) * r, 20 * (1 - u), 1 - u, (YELLOW, MINT)[j % 2])
        c.restore()
    # ---- the bot lifts a block and throws it into the slot
    held = None
    for i, ta in enumerate(TH):
        rel = ta - 0.42
        if ta - 0.95 <= t < rel:
            w = ramp(t, ta - 0.95, ta - 0.72)
            dip = ramp(t, rel - 0.16, rel - 0.06) * (1 - ramp(t, rel - 0.06, rel))
            b["hr"] = lerp((176.0, -210.0), (212.0, -400.0 + 60 * dip), w)
            b["sq"] = 0.06 * dip
            held = (i, b["hr"], w)
        elif rel <= t < ta + 0.1:
            b["hr"] = lerp((226.0, -480.0), (176.0, -210.0), ramp(t, ta - 0.2, ta + 0.1))
            b["hop"] = 34 * bump(t, rel, 0.3)
            b["beak"] = 0.7
    bot(c, b, t)
    s = b["s"]
    if held:
        i, h, w = held
        cube(c, b["x"] + h[0] * s + 24, b["y"] + (h[1] - 60) * s - 46, 100 * e_back(w), i, t)
    for i, ta in enumerate(TH):
        rel = ta - 0.42
        if rel <= t < ta:
            u = (t - rel) / 0.42
            tgt = s1 if i == 0 else s2
            x0, y0_ = b["x"] + 226 * s + 24, b["y"] - 520 * s - 46
            x, y = lerp(x0, tgt[0] - 6, e_out(u)), lerp(y0_, tgt[1] + 5, u ** 1.4)     # comes up from below, not across the words
            cube(c, x, y, 100 + 22 * math.sin(math.pi * u), i, t, 360 * u)
    chrome(c, False)


# ================================================================ scene 6
BIKE_S = 0.92


def bike(c, x, y, roll, tilt, t):
    """Side view, rides right; three-tier cake on the rear rack."""
    c.save()
    c.translate(x, y)
    c.scale(BIKE_S, BIKE_S)
    c.drawOval(oval(-30, 4, 250, 18), fill((6, 8, 30), 0.5, 8))
    for wx in (-170, 170):
        c.drawCircle(wx, -76, 72, line((26, 24, 50), 15))
        c.drawCircle(wx, -76, 63, line((190, 198, 234), 4))
        for i in range(8):
            a = TAU * i / 8 + math.radians(roll)
            c.drawLine(wx, -76, wx + math.cos(a) * 62, -76 + math.sin(a) * 62, line((190, 198, 234), 3, 0.8))
        c.drawCircle(wx, -76, 9, fill(WHITE))
    fr = line(MINT, 15)
    for a, b in (((-170, -76), (-20, -70)), ((-20, -70), (120, -205)), ((-60, -205), (120, -205)), ((-170, -76), (-60, -205)),
                 ((-60, -230), (-20, -70)), ((170, -76), (112, -250))):
        c.drawLine(*a, *b, line((12, 80, 80), 20, 0.5))
        c.drawLine(*a, *b, fr)
    c.drawLine(112, -250, 146, -268, line((220, 226, 250), 13))
    c.drawLine(-255, -196, -80, -196, line((210, 216, 244), 12))              # rack
    c.drawLine(-236, -192, -176, -84, line((210, 216, 244), 8))
    c.save()                                                                  # cake
    c.translate(-212, -204)
    c.rotate(tilt)
    c.drawRRect(rr(-104, -12, 104, 4, 8), fill((226, 230, 250)))
    y0 = -12
    for i, (w, h, cc) in enumerate(((92, 78, (255, 168, 196)), (68, 70, (255, 244, 226)), (44, 60, (255, 168, 196)))):
        c.save()
        c.translate(0, y0)
        c.rotate(tilt * 0.45 * (i > 0))
        q = rr(-w, -h, w, 0, 14)
        c.drawRRect(q, fill(WHITE, shader=skia.GradientShader.MakeLinear([(-w, 0), (w, 0)], [
            O.col(mix(cc, WHITE, 0.35)), O.col(cc), O.col(mix(cc, (150, 70, 130), 0.35))])))
        ic = [(-w - 4, -h + 8), (0, -h - 10), (w + 4, -h + 8)]
        for j in range(5):
            ic.append((w - 4 - j * (w * 2 - 8) / 4, -h + (34 if j % 2 == 0 else 20)))
        c.drawPath(spline(ic, True, 0.4), fill(WHITE if i % 2 == 0 else (170, 110, 230)))
        for j in range(3 - (i > 1)):
            c.drawCircle((j - (1 if i < 2 else 0.5)) * w * 0.55, -h * 0.28, 7, fill(VIOLET if i % 2 == 0 else MINT))
        y = -h + 2
        c.restore()
        a = math.radians(tilt * 0.45 * (i > 0))
        c.translate(-y * math.sin(a) * 1.0, 0)
        y0 += y
    c.drawCircle(0, y0 - 16, 19, fill((232, 52, 84)))
    c.drawCircle(-6, y0 - 22, 5, fill(WHITE, 0.8))
    c.drawPath(spline([(2, y0 - 32), (8, y0 - 48), (20, y0 - 56)], False), line((60, 150, 90), 5))
    c.restore()
    c.restore()


def truck(c, x, y, t):
    c.save()
    c.translate(x, y)
    c.drawOval(oval(0, 4, 520, 26), fill((4, 6, 24), 0.6, 10))
    box = poly([(-480, -110), (-500, -430), (150, -430), (150, -110)], 18)
    c.drawPath(box, fill(WHITE, shader=vgrad(-430, -110, [(120, 82, 226), (76, 46, 170)])))
    outline(c, box, 6, 0.5)
    for i in range(5):
        c.drawLine(-420 + i * 116, -412, -416 + i * 116, -128, line((56, 34, 134), 9, 0.7))
    c.drawRect(skia.Rect.MakeLTRB(-490, -288, 150, -262), fill(MINT))
    cab = poly([(176, -90), (176, -400), (356, -400), (430, -250), (486, -232), (486, -90)], 22)
    c.drawPath(cab, fill(WHITE, shader=vgrad(-400, -90, [(236, 240, 255), (160, 170, 222)])))
    outline(c, cab, 6, 0.5)
    c.drawPath(poly([(236, -250), (236, -368), (338, -368), (392, -250)], 12), fill(WHITE, shader=vgrad(-368, -250, [GLASS_HI, GLASS_LO])))
    c.drawRect(skia.Rect.MakeLTRB(-490, -122, 486, -84), fill((34, 32, 66)))
    c.drawRRect(rr(462, -206, 490, -160, 8), fill((255, 240, 170)))
    for w in (-340, -190, 330):
        wheel(c, w, -76, 76, x * 0.75, 0.6)
    for i in range(5):
        q = rnd("tw", i)
        c.drawLine(-540 - 300 * q[0], -100 - 70 * i, -520, -100 - 70 * i, line(WHITE, 7, 0.4))
    c.restore()


def splash(c, t, t0):
    """Mud thrown up from the puddle onto the car (kept between the two faces)."""
    for i in range(54):
        q = rnd("mudfly", i)
        v = t - t0 - 0.16 * q[0]
        d = 0.24 + 0.10 * q[1]
        if v < 0 or v > d:
            continue
        u = v / d
        x0, y0 = 560 + 300 * (q[2] - 0.5), 1680
        x1, y1 = CARX - 170 + 430 * q[3], CARY - 90 - 270 * q[4]
        x, y = lerp(x0, x1, u), lerp(y0, y1, u) - 120 * 4 * u * (1 - u) * q[5]
        r = 12 + 20 * q[5]
        c.drawPath(blob_path(x, y, r, r * 1.25, i), fill(mix(MUD, MUD_LO, q[1])))


def sc6(c, t):                                               # 21.5-25.0 new riddle, then the loop
    u = t - DUR                                              # the phase of frame 0 at the end
    base_bg(c, u)
    street(c, 0, FARW, u)
    far_gate(c, FARW, u)
    TS = 24.02                                               # the wheel hits the puddle
    q = quiet_car(u)
    mud = 0.0 if t < TS + 0.14 else ramp(t, TS + 0.14, 24.42)
    q["sag"] += lerp(-7, 0, mud) + 16 * decay(t, TS + 0.2, 9, 24) * (1 - ramp(t, 24.7, 24.95))
    q["light"] = lerp(0.8, q["light"], mud)
    car(c, CARX, CARY, 1.0, u, mud=mud, shine=1 - ramp(t, TS, TS + 0.15), chunk=mud > 0.9, **q)
    puddle(c, 560, 1690, u)
    if t >= TS:
        splash(c, t, TS)
    p, b = idle_drv(u, lid=blinker(t, (22.4, 23.3))), idle_bot(u, lid=blinker(t, (22.2,)))
    settle = 1 - ramp(t, 24.68, 24.92)
    if t < 23.6:                                             # proud of the clean car, then watches the cake
        p["look"] = lerp((1.0, 0.0), (1.2, 0.1), ramp(t, 22.6, 23.0))
        p["open"] = 0.45
        p["brow"] = (1.2, 0.0)
    elif t < 24.95:
        s = settle * ramp(t, TS + 0.05, TS + 0.14)
        s0 = 1 - ramp(t, 23.6, 23.8)
        p["look"] = lerp(p["look"], (1.0, 0.3), max(s, s0))
        p["brow"] = lerp(p["brow"], (1.8, 0.5), s)
        p["open"] = 0.8 * s
        p["smile"] = -1.0 if s > 0.3 else 1.0
        p["hop"] = 30 * bump(t, TS + 0.05, 0.28)
        b["look"] = lerp(b["look"], (-1.0, 0.5), s)
        b["beak"] = 0.8 * s
        b["brow"] = lerp(b["brow"], 1.8, s)
        b["hop"] = 34 * bump(t, TS + 0.08, 0.28)
    driver(c, p, u)
    BY = 1500.0
    ride = clamp((t - 21.5) / 1.3)
    if t < 22.8:
        bx = lerp(540.0, 836.0, ride)
    else:
        v = t - 22.8
        bx = 836 + 228 * v + 900 * v * v
    tilt = 8.5 * math.sin(TAU * (t - 21.5) / 1.1 + 0.6)
    roll = bx / (72 * BIKE_S) * 180 / math.pi
    if t < 22.8:                                             # the bot pedals
        a = math.radians(roll)
        hop = (150 + 4 * math.sin(a)) / b["s"]
        b.update(x=bx - 6, y=BY - 16, hop=hop, lean=3 * math.sin(a * 0.5), look=(0.8, 0.0) if ride < 0.45 or ride > 0.8 else (-1.0, -0.1), beak=0.4,
                 sway=0.7 * math.sin(t * 8), lupa=0.0, heart=1.0, brow=1.2)
        bike(c, bx, BY, roll, tilt, t)
        px, py = -20 * BIKE_S + 6, -70 * BIKE_S + 16
        s = b["s"]
        feet = [((px + sg * 15 * math.cos(a)) / s - sx * 62, -(py + sg * 24 * math.sin(a)) / s - hop + 6) for sx, sg in ((-1, -1), (1, 1))]
        b["hr"] = ((146 * BIKE_S + 6) / s, (-268 * BIKE_S + 16) / s + hop)
        b["hl"] = (-60.0, -250.0)
        b["spread"] = 0.0
        for sg in (-1, 1):
            x1, y1 = bx - 20 * BIKE_S + sg * 15 * math.cos(a), BY - 70 * BIKE_S + sg * 24 * math.sin(a)
            c.drawLine(bx - 20 * BIKE_S, BY - 70 * BIKE_S, x1, y1, line((206, 212, 240), 9))
        bot(c, dict(b), t, feet)
    else:
        if bx < 1500:
            bike(c, bx, BY, roll, tilt, t)
        v = (t - 22.8) / 0.34
        if v < 1:                                            # hops off, lands on its frame-0 spot
            b["x"] = lerp(830.0, 886.0, e_inout(v))
            b["hop"] = lerp(150 / b["s"], 0, e_inout(v)) + 130 * 4 * v * (1 - v)
            b["hl"], b["hr"] = (-206.0, -400.0), (206.0, -400.0)
        else:
            b["sq"] += 0.10 * decay(t, 23.14, 10, 28) * settle
            k = ramp(t, 23.6, 23.85)
            wave = (200.0, -400.0 + 40 * math.sin(t * 14))
            b["hr"] = lerp(wave, b["hr"], k)
            if t < 23.7:
                b["look"] = lerp((1.0, -0.1), b["look"], k)
                b["beak"] = 0.6 * (1 - k)
        b["lupa"] = ramp(t, 23.2, 23.4)
        b["heart"] = 1 - ramp(t, 23.0, 23.2)
        bot(c, b, u)
    if 23.62 < t < 24.6:
        truck(c, 560 - 330 + (t - TS) * 3000, 1742, t)
    A.panel(c, 1.0)
    if t < 23.5 - 1e-6:
        headline(c, "Katta tortni", "velosipeddami?", WHITE, YELLOW, 0.9 + 0.1 * pop(t, 21.5, 0.22), (98, 92))
    else:
        headline(c, "Do‘stingizga", "yuboring", WHITE, MINT, 0.9 + 0.1 * pop(t, 23.5, 0.24), (104, 112))
    chrome(c, t < 23.5 - 1e-6, False)


SCENES = [(3.5, sc1), (7.5, sc2), (11.5, sc3), (16.5, sc4), (21.5, sc5), (99.0, sc6)]


def draw_frame(c, t):
    for end, fn in SCENES:
        if t < end - 1e-6:
            fn(c, t)
            return


def render_array(t):
    s = skia.Surface(W, H)
    draw_frame(s.getCanvas(), t)
    return s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, :3]


# ================================================================ sound
def make_audio(path):
    """25 s loopable bed (reel.py synth, 96 bpm = exactly 10 bars) + soft effects, -14 LUFS."""
    n = int(DUR * SR)
    bed = R.synth_music(49.0, sr=SR, bpm=96, seed=21)[20 * SR:20 * SR + n]
    bed = bed * (0.30 / np.abs(bed).max())
    # the joke needs near silence at 9.2-9.6
    dim = np.interp(np.arange(n) / SR, [0, 9.1, 9.22, 9.58, 9.75, 25], [1, 1, 0.14, 0.14, 1, 1])
    bed = bed * dim[:, None]
    fx = np.zeros((n, 2))
    g = np.random.default_rng(21)

    def put(t0, sig, a=1.0, pan=0.5):
        j = int(round(t0 * SR))
        m = min(len(sig), n - j)
        if m > 0:
            fx[j:j + m, 0] += sig[:m] * a * (1 - pan) * 2
            fx[j:j + m, 1] += sig[:m] * a * pan * 2

    def tone(freqs, d, dec, at=0.002):
        tt = np.arange(int(d * SR)) / SR
        return sum(a * np.sin(TAU * f * tt) for f, a in freqs) * np.exp(-tt * dec) * np.minimum(1, tt / at)

    def noise(d, lo, hi, env):
        m = int(d * SR)
        sp = np.fft.rfft(g.standard_normal(m))
        fr = np.fft.rfftfreq(m, 1 / SR)
        sp *= 1 / (1 + (lo / np.maximum(fr, 1)) ** 4) / (1 + (fr / hi) ** 4)
        y = np.fft.irfft(sp, m)
        return y / np.abs(y).max() * env(np.linspace(0, 1, m))

    def sweep(t0, f0, f1, d, a, dec=6.0, pan=0.5):
        tt = np.arange(int(d * SR)) / SR
        f = f0 * (f1 / f0) ** (tt / d)
        put(t0, np.sin(TAU * np.cumsum(f) / SR) * np.exp(-tt * dec) * np.minimum(1, tt / 0.004)
            * np.minimum(1, (d - tt) / 0.01), a, pan)

    def whoosh(t0, d=0.4, a=0.10, pan=0.5):
        put(t0, noise(d, 300, 2600, lambda u: np.sin(np.pi * u) ** 2), a, pan)

    def popfx(t0, f=520, a=0.13, pan=0.5):
        sweep(t0, f, f * 2.0, 0.12, a, 28, pan)

    def bell(t0, f, a=0.08, d=0.9, pan=0.5):
        put(t0, tone([(f, 1), (2 * f, 0.4), (3.01 * f, 0.15)], d, 5), a, pan)

    def thud(t0, a=0.3, pan=0.5):
        tt = np.arange(int(0.3 * SR)) / SR
        put(t0, np.sin(TAU * np.cumsum(60 + 110 * np.exp(-tt * 30)) / SR) * np.exp(-tt * 13), a, pan)

    def squelch(t0, a=0.3, pan=0.5):
        put(t0, noise(0.16, 200, 1400, lambda u: np.minimum(1, u * 30) * np.exp(-u * 6)), a, pan)
        sweep(t0, 320, 90, 0.14, a * 0.6, 12, pan)

    def horn(t0, f=520, d=0.14, a=0.12, pan=0.5):
        put(t0, tone([(f, 1), (f * 1.26, 0.8), (f * 2, 0.35), (f * 3, 0.15)], d, 3, 0.006)
            * np.minimum(1, np.linspace(d, 0, int(d * SR)) / 0.03), a, pan)

    def water(t0, d, a, pan=0.5):
        put(t0, noise(d, 900, 6500, lambda u: np.sin(np.pi * u) ** 0.5 * (0.8 + 0.2 * np.sin(u * d * 60))), a, pan)

    def steps(t0, t1, gap, a=0.12):
        for i, q in enumerate(np.arange(t0, t1, gap)):
            put(q, noise(0.05, 150, 1100, lambda u: np.exp(-u * 8)), a, 0.42 + 0.16 * (i % 2))

    for i in range(6):                                       # 1: timer ticks, mud, key, foot
        put(0.5 + i * 0.5, tone([(1250 if i % 2 else 1500, 1), (2900, 0.3)], 0.05, 70, 0.001), 0.10)
    squelch(0.98, 0.34, 0.6)
    for i in range(3):
        bell(1.36 + 0.09 * i, 2637 + 260 * i, 0.03, 0.3, 0.3)
    steps(2.3, 2.9, 0.25, 0.10)
    whoosh(3.5, 0.5, 0.11)                                   # 2
    popfx(3.52, 440, 0.12, 0.4)
    for i in range(6):
        put(4.66 + i * 0.12, tone([(880 + 80 * (i % 3), 1)], 0.05, 50, 0.001), 0.05, 0.62)
    popfx(5.4, 620, 0.14, 0.62)
    for i, f in enumerate((784, 988, 1175)):
        bell(5.44 + i * 0.06, f, 0.05, 0.7, 0.62)
    steps(6.6, 7.5, 0.22, 0.16)
    put(6.82, tone([(620, 1)], 0.06, 40, 0.001), 0.07, 0.6)
    horn(7.04, 392, 0.12, 0.07, 0.6)
    steps(7.5, 7.8, 0.14, 0.14)                              # 3
    for i, f in enumerate((784, 1047)):
        bell(7.86 + i * 0.08, f, 0.06, 0.6)
    water(8.18, 1.05, 0.17)
    tt = np.arange(int(1.0 * SR)) / SR
    put(8.2, np.sin(TAU * np.cumsum(90 + 60 * np.minimum(1, tt * 4)) / SR) * np.sin(np.pi * tt) ** 0.6 * (0.6 + 0.4 * np.sin(TAU * 11 * tt)), 0.16)
    for i in range(7):
        popfx(8.42 + i * 0.11, 500 + 90 * (i % 4), 0.06, 0.4 + 0.03 * i)
    popfx(9.42, 1300, 0.06, 0.55)
    whoosh(9.6, 0.5, 0.16, 0.4)
    popfx(9.62, 420, 0.13)
    horn(10.60, 523, 0.20, 0.16, 0.25)
    whoosh(11.5, 0.6, 0.12, 0.62)                            # 4
    for i in range(6):
        popfx(11.62 + i * 0.08, 700 + 60 * i, 0.05, 0.6)
    popfx(12.4, 460, 0.13, 0.4)
    sweep(12.62, 420, 980, 0.62, 0.08, 1.2, 0.45)
    bell(13.28, 1319, 0.07)
    for i, f in enumerate((1047, 1568)):
        bell(13.5 + i * 0.07, f, 0.08, 0.9, 0.62)
    put(14.42, noise(0.06, 500, 4500, lambda u: np.exp(-u * 8)), 0.26, 0.62)
    popfx(14.44, 560, 0.10, 0.6)
    steps(14.5, 15.0, 0.12, 0.14)
    sweep(15.02, 300, 620, 0.26, 0.09, 4, 0.6)
    whoosh(15.3, 0.65, 0.22, 0.35)
    sweep(15.35, 90, 210, 0.55, 0.16, 1.5, 0.35)
    thud(15.95, 0.26)
    water(16.0, 3.7, 0.075)
    popfx(16.5, 440, 0.12)                                   # 5
    popfx(16.8, 520, 0.12)
    for q in (17.4, 18.8):
        whoosh(q - 0.42, 0.42, 0.10, 0.4)
        thud(q, 0.26, 0.6)
        for i, f in enumerate((1047, 1319, 1568)):
            bell(q + 0.03 + i * 0.05, f, 0.06, 0.8, 0.6)
    popfx(18.0, 560, 0.10)
    popfx(19.4, 620, 0.11)
    for i, f in enumerate((1047, 1319, 1568, 2093)):
        bell(20.0 + i * 0.06, f, 0.075, 1.1)
    sweep(20.02, 80, 150, 0.8, 0.12, 2.0, 0.6)
    popfx(21.5, 440, 0.13)                                   # 6
    for i in range(2):
        bell(21.62 + i * 0.16, 2093, 0.06, 0.5, 0.55)
    for q in (21.9, 22.45):
        sweep(q, 340, 260, 0.26, 0.05, 4, 0.45)
    sweep(22.8, 320, 700, 0.18, 0.12, 6, 0.7)
    thud(23.14, 0.24, 0.7)
    whoosh(22.95, 0.5, 0.10, 0.8)
    popfx(23.5, 520, 0.12)
    tt = np.arange(int(0.9 * SR)) / SR
    put(23.6, (np.sin(TAU * 58 * tt) + 0.6 * np.sin(TAU * 87 * tt)) * np.sin(np.pi * tt / 0.9) ** 2, 0.30)
    whoosh(23.62, 0.8, 0.20)
    squelch(24.02, 0.42, 0.45)
    water(24.02, 0.4, 0.16, 0.45)
    for i in range(4):
        squelch(24.2 + i * 0.07, 0.16, 0.35 + 0.08 * i)
    x = bed + fx * 0.5
    edge = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / (0.012 * SR))
    x *= edge[:, None]
    gain, y = 0.0, x
    for _ in range(6):                                       # same method as reel.master, 48 kHz
        R.write_wav(path, y, SR)
        lufs = R.measure_lufs(path)
        if abs(-14.0 - lufs) < 0.1:
            break
        gain += -14.0 - lufs
        y, dip = R.limit_peaks(x * 10 ** (gain / 20), 10 ** (-3.0 / 20))
    print(f"audio: {lufs} LUFS, gain {gain:+.1f} dB, deepest limiting {dip:.1f} dB", flush=True)


# ================================================================ output
def cover(path):
    """Question, dirty car, driver with the key, puzzled bot, the wash and the 50 m sign; no answer."""
    s = skia.Surface(W, H)
    c = s.getCanvas()
    sc1(c, 0.0, False)
    O.DARS = DARS
    im, _, _ = O.chrome_img()
    c.save()
    c.clipRect(skia.Rect.MakeLTRB(0, 0, 330, H))
    c.drawImage(im, 0, 290)
    c.restore()
    c.drawRRect(rr(334, 290, 462, 344, 27), fill(YELLOW))
    txt(c, "Misol", 398, 317, 30, NAVY_TOP, "bold")
    txt(c, "Moykaga piyodami", W / 2, 436, 90, shadow=0.8, weight="black")
    txt(c, "yoki mashinada?", W / 2, 562, 101, MINT, shadow=0.8, weight="black")
    a = s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, :3]
    Image.fromarray(a).save(path, "JPEG", quality=93, optimize=True, subsampling=0)


def _seg(job):
    global DARS
    i0, i1, path, DARS = job
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
           "-crf", "18", "-pix_fmt", "yuv420p", "-vf", "scale=out_color_matrix=bt709:out_range=tv",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-color_range", "tv", path]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(i0, i1):
        pr.stdin.write(render_array(i / FPS).tobytes())
    pr.stdin.close()
    if pr.wait():
        raise SystemExit("ffmpeg failed")
    print(f"frames {i0}-{i1} done", flush=True)
    return path


def render_video(draft):
    from multiprocessing import get_context
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        make_audio(wav)
        cuts = [int(round(q * FPS)) for q in CUTS]
        jobs = [(a, b, os.path.join(tmp, f"s{a:04d}.mp4"), DARS) for a, b in zip(cuts, cuts[1:])]
        with get_context("spawn").Pool(os.cpu_count()) as pool:
            parts = pool.map(_seg, jobs, chunksize=1)
        lst = os.path.join(tmp, "l.txt")
        with open(lst, "w") as fh:
            fh.writelines(f"file '{q}'\n" for q in parts)
        out = os.path.join(tmp, "out.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                        "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "160k", "-ar", str(SR), "-ac", "2", "-t", "25", "-movflags",
                        "+faststart", out], check=True)
        dst = os.path.join(draft, "reel.mp4")
        subprocess.run(["cp", out, dst], check=True)
    print("final:", R.measure_loudness(dst), "(LUFS, dBTP)", os.path.getsize(dst) / 1e6, "MB")


def main():
    global DARS
    ap = argparse.ArgumentParser()
    ap.add_argument("draft", nargs="?", default=DRAFT)
    ap.add_argument("--dars", type=int, default=DARS)
    ap.add_argument("--cover-only", action="store_true")
    ap.add_argument("--stills")
    ap.add_argument("--sheet")
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    DARS = a.dars
    if a.stills:
        for v in a.stills.split(","):
            Image.fromarray(render_array(float(v))).save(os.path.join(a.out, f"f{float(v):05.2f}.png"))
        return
    if a.sheet:
        t0, t1, st = (float(v) for v in a.sheet.split(","))
        ts = np.arange(t0, t1 - 1e-6, st)
        cw, ch, nc = 360, 640, 5
        im = Image.new("RGB", (cw * nc, ch * math.ceil(len(ts) / nc)))
        for i, v in enumerate(ts):
            f = Image.fromarray(render_array(round(v * FPS) / FPS)).resize((cw, ch), Image.LANCZOS)
            im.paste(f, (i % nc * cw, i // nc * ch))
        im.save(os.path.join(a.out, f"sheet_{t0:g}_{t1:g}.png"))
        return
    cover(os.path.join(a.draft, "cover.jpg"))
    if not a.cover_only:
        render_video(a.draft)


if __name__ == "__main__":
    main()
