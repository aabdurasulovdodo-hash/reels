#!/usr/bin/env python3
"""Reel "Bu otning nechta oyog'i bor?": character animation drawn entirely in code.

Usage:
  python3 sigma/ot_reel.py [draft_dir] [--dars 11]     full render -> reel.mp4 + cover.jpg
  python3 sigma/ot_reel.py --cover-only
  python3 sigma/ot_reel.py --stills 0,3.5,6.2 --out DIR   full-size PNG frames
  python3 sigma/ot_reel.py --sheet 0,25,0.5 --out DIR     contact sheet (from,to,step)

Needs: pip install skia-python (vector drawing), plus whatever reel.py needs.
Fonts, brand colours, navy/violet background, music bed and limiter are imported from
reel.py / render.py (which stay untouched).  Times and strings follow ssenariy.md.
"""
import argparse
import math
import os
import random
import subprocess
import sys
import tempfile
import wave
from functools import lru_cache

import numpy as np
import skia
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reel as R  # noqa: E402
import render as rd  # noqa: E402
from reel import (CW, DARK, FPS, H, HANDLE, MINT, MUTED, NAVY_TOP, RED, SAFE_L, SAFE_R,  # noqa: E402
                  VIOLET, VIOLET_LIGHT, W, WHITE, YELLOW, clamp, e_back, e_inout, e_out)

DUR = 25.0
SR = 48000
DRAFT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "drafts",
                     "2026-12-31_besh_oyoqli_ot_reel")
DARS = 11                                 # lesson number in the pill (--dars)
TAU = 2 * math.pi


# ================================================================ small skia helpers
def col(c, a=1.0):
    return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(clamp(a) * 255 + 0.5))


def mix(a, b, k):
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))


def fill(c, a=1.0, blur=0, shader=None):
    pt = skia.Paint(AntiAlias=True, Color=col(c, a))
    if shader is not None:
        pt.setShader(shader)
        pt.setAlphaf(clamp(a))
    if blur:
        pt.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return pt


def line(c, w, a=1.0, blur=0, dash=None, phase=0):
    pt = fill(c, a, blur)
    pt.setStyle(skia.Paint.kStroke_Style)
    pt.setStrokeWidth(w)
    pt.setStrokeCap(skia.Paint.kRound_Cap)
    pt.setStrokeJoin(skia.Paint.kRound_Join)
    if dash:
        pt.setPathEffect(skia.DashPathEffect.Make(dash, phase))
    return pt


def vgrad(y0, y1, stops):
    n = len(stops)
    return skia.GradientShader.MakeLinear(
        [(0, y0), (0, y1)], [col(s) for s in stops], [i / (n - 1) for i in range(n)])


def spline(pts, closed=True, tension=0.5):
    """Catmull-Rom through pts -> skia path."""
    n = len(pts)
    path = skia.Path()
    path.moveTo(*pts[0])
    for i in range(n if closed else n - 1):
        if closed:
            p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        else:
            p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, n - 1)]
        k = tension / 3 * 2
        path.cubicTo(p1[0] + (p2[0] - p0[0]) * k / 2, p1[1] + (p2[1] - p0[1]) * k / 2,
                     p2[0] - (p3[0] - p1[0]) * k / 2, p2[1] - (p3[1] - p1[1]) * k / 2, *p2)
    if closed:
        path.close()
    return path


def union(*paths):
    out = paths[0]
    for q in paths[1:]:
        out = skia.Op(out, q, skia.PathOp.kUnion_PathOp) or out
    return out


def limb(nodes):
    """Smooth organic limb through [(x, y, width), ...]: offset outline of a spline centre line."""
    pts = []
    n = len(nodes)
    for i in range(n - 1):
        a, b, c, d = nodes[max(i - 1, 0)], nodes[i], nodes[i + 1], nodes[min(i + 2, n - 1)]
        for s in range(8):
            u = s / 8
            r = []
            for k in range(2):
                m1, m2 = (c[k] - a[k]) * 0.36, (d[k] - b[k]) * 0.36
                u2, u3 = u * u, u * u * u
                r.append((2 * u3 - 3 * u2 + 1) * b[k] + (u3 - 2 * u2 + u) * m1
                         + (-2 * u3 + 3 * u2) * c[k] + (u3 - u2) * m2)
            uu = u * u * (3 - 2 * u)
            r.append(b[2] + (c[2] - b[2]) * uu)
            pts.append(r)
    pts.append(list(nodes[-1]))
    left, right = [], []
    for i, (x, y, w) in enumerate(pts):
        x0, y0, _ = pts[max(i - 1, 0)]
        x1, y1, _ = pts[min(i + 1, len(pts) - 1)]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1
        left.append((x - dy / ln * w / 2, y + dx / ln * w / 2))
        right.append((x + dy / ln * w / 2, y - dx / ln * w / 2))
    path = skia.Path()
    path.addPoly([skia.Point(*q) for q in left + right[::-1]], True)
    path = skia.Simplify(path) or path
    for i in (0, len(pts) - 1):
        cap = skia.Path()
        cap.addCircle(pts[i][0], pts[i][1], pts[i][2] / 2)
        path = skia.Op(path, cap, skia.PathOp.kUnion_PathOp) or path
    return path


def ik(rx, ry, fx, fy, l1, l2, bend):
    """Two-bone IK: returns the middle joint; bend = +1 forward (+x), -1 backward."""
    dx, dy = fx - rx, fy - ry
    d = clamp(math.hypot(dx, dy), abs(l1 - l2) + 1, l1 + l2 - 0.5)
    a = math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1))
    base = math.atan2(dy, dx)
    ang = base - bend * a
    return rx + math.cos(ang) * l1, ry + math.sin(ang) * l1


def gait(ph, amp, lift):
    """Foot offset for one leg: stance (planted, moving back) then swing (lifted, forward)."""
    ph %= 1.0
    if ph < 0.5:
        return amp - 4 * amp * ph, 0.0, 0.0
    u = (ph - 0.5) * 2
    s = u * u * (3 - 2 * u) * 0.6 + u * 0.4
    return -amp + 2 * amp * s, lift * math.sin(math.pi * u) ** 0.9, math.sin(math.pi * u)


# ================================================================ the horse
class Coat:
    def __init__(self, hi, mid, lo, far, sock, sockf, hoof, hooff, mane, mane2, nose):
        self.__dict__.update(locals())


GOLD = Coat((255, 190, 118), (240, 153, 82), (214, 118, 58), (158, 84, 52), (255, 240, 220),
            (203, 176, 172), (92, 58, 72), (68, 44, 62), (255, 236, 205), (240, 203, 160),
            (255, 214, 176))
BLUE = Coat((150, 168, 226), (120, 138, 204), (96, 112, 180), (66, 78, 138), (206, 216, 250),
            (134, 146, 196), (40, 46, 92), (34, 40, 80), (214, 222, 252), (176, 188, 236),
            (176, 190, 236))

# leg name -> (root x, phase offset, hind?, shade 0 near .. 1 far)
LEGS = {
    "FH": (-262, 0.000, True, 1.0),       # far hind
    "NH": (-164, 0.500, True, 0.0),       # near hind
    "M": (2, 0.875, False, 0.0),          # the extra one, styled like any other near leg
    "FF": (244, 0.500, False, 1.0),       # far fore
    "NF": (168, 0.000, False, 0.0),       # near fore
}
PH0 = 0.375                               # trot phase in frame 0 and in the freeze pose
COUNT_ORDER = ["FH", "NH", "NF", "FF", "M"]   # counted in this order, the extra leg last
LEFT_RIGHT = ["FH", "NH", "M", "NF", "FF"]
T_TROT = 0.6                              # seconds per stride
AMP, LIFT = 90, 78

TORSO = [(-287, -505), (-232, -556), (-130, -562), (-20, -540), (70, -548), (130, -588),
         (196, -668), (262, -762), (322, -822), (372, -818), (412, -776), (452, -712), (494, -650),
         (512, -606), (498, -566), (462, -556), (430, -578), (398, -622), (356, -652), (318, -622),
         (298, -556), (300, -474), (288, -392), (232, -334), (120, -312), (0, -304), (-90, -326),
         (-160, -346), (-222, -334), (-280, -366), (-306, -440)]


def horse_leg(name, ph):
    """Geometry of one leg at trot phase ph: (leg path, sock path, hoof path, hoof centre)."""
    rx, off, hind, _ = LEGS[name]
    amp = AMP if name != "M" else AMP * 0.55
    d, up, k = gait(ph + off, amp, LIFT * (0.8 if hind else 1.0))
    root = (rx + d * 0.22, -352 if hind else -340)
    fet = (rx + d + (-6 if hind else -4) - 10 * k, -50 - up)
    if hind:
        mid = ik(*root, *fet, 170, 148, -1)
        widths = ((84, 60, 45, 34, 36) if name == "FH" else (104, 68, 47, 34, 36))
    else:
        mid = ik(*root, *fet, 158, 140, 1)
        widths = (92, 62, 43, 32, 36)
    # pastern + hoof: forward when planted, folded back while swinging
    ang = math.radians(48 + 78 * k)
    px, py = fet[0] + math.cos(ang) * 30, fet[1] + math.sin(ang) * 30
    upper = ((root[0] + mid[0]) / 2 + (4 if not hind else 3), (root[1] + mid[1]) / 2)
    leg = limb([(root[0], root[1], widths[0]), (*upper, widths[1]), (*mid, widths[2]),
                ((mid[0] + fet[0]) / 2, (mid[1] + fet[1]) / 2, widths[3]),
                (*fet, widths[4]), (px, py, 34)])
    tilt = math.radians(66 * k)
    ca, sa = math.cos(tilt), math.sin(tilt)

    def hp(u, v):
        return px + u * ca - v * sa, py + u * sa + v * ca
    hoof = skia.Path()
    hoof.moveTo(*hp(-20, 0))
    hoof.lineTo(*hp(17, -4))
    hoof.quadTo(*hp(27, 10), *hp(33, 24))
    hoof.quadTo(*hp(33, 29), *hp(28, 29))
    hoof.lineTo(*hp(-21, 29))
    hoof.quadTo(*hp(-26, 29), *hp(-25, 24))
    hoof.close()
    # white sock: lower part of the cannon
    s0 = (mid[0] * 0.42 + fet[0] * 0.58, mid[1] * 0.42 + fet[1] * 0.58)
    sock = limb([(*s0, widths[3] + 1), (*fet, widths[4] + 1), (px, py, 35)])
    return leg, sock, hoof, hp(4, 16)


def blend_shader(coat, far):
    if far:
        return vgrad(-400, 0, [coat.far, mix(coat.far, (30, 20, 50), 0.12)])
    return vgrad(-830, 0, [coat.hi, coat.mid, coat.mid, mix(coat.mid, coat.lo, 0.8), coat.lo])


def tail_path(t, amt=1.0):
    def wv(i):
        return math.sin(TAU * t / 1.2 - i * 0.9) * (4 + 5 * i) * amt
    top = [(-256, -540), (-322, -588 + wv(0.6)), (-392, -572 + wv(1.2)), (-442, -508 + wv(2)),
           (-452, -424 + wv(2.6)), (-478, -338 + wv(3.2))]
    bot = [(-418, -330 + wv(3.1)), (-374, -366 + wv(2.6)), (-346, -426 + wv(2)),
           (-334, -482 + wv(1.3)), (-306, -502 + wv(0.7)), (-262, -478)]
    return top, bot


def draw_horse(c, ph=PH0, t=0.0, coat=GOLD, extra=True, glow=None, wind=1.0, blink=0.0,
               look=0.0, detail=True):
    """Draw at local origin (between the feet, y = 0 is the ground, facing right).
    glow = {leg: (colour, strength)}."""
    glow = glow or {}
    bob = -7 * math.cos(2 * TAU * (ph - 0.12))
    names = [n for n in ("FH", "FF", "M", "NH", "NF") if extra or n != "M"]
    geo = {n: horse_leg(n, ph) for n in names}

    def paint_leg(n):
        leg, sock, hoof, _ = geo[n]
        shade = LEGS[n][3]
        far = shade > 0.5
        c.drawPath(leg, fill(WHITE, shader=blend_shader(coat, far)))
        c.drawPath(sock, fill(coat.sockf if far else coat.sock))
        if detail and not far:                       # soft shade on the back of the leg
            c.save()
            c.clipPath(leg, True)
            c.translate(-15, 0)
            c.drawPath(leg, line(mix(coat.lo, (60, 20, 60), 0.35), 9, 0.30, 3))
            c.restore()
        c.drawPath(hoof, fill(coat.hooff if far else coat.hoof))
        if n in glow and glow[n][1] > 0.01:
            gc, gs = glow[n]
            c.drawPath(leg, fill(gc, min(0.93, 1.2 * clamp(gs))))
            c.drawPath(hoof, fill(mix(gc, WHITE, 0.35), clamp(gs)))

    # glow halos go behind everything
    for n, (gc, gs) in glow.items():
        if n in geo and gs > 0.01:
            c.drawPath(union(geo[n][0], geo[n][2]), line(gc, 26, 0.55 * clamp(gs), 16))
    c.save()
    c.translate(0, bob)
    # ---- tail (cream hair, arched away from the legs)
    top, bot = tail_path(t, wind)
    tail = spline(top + bot, True)
    c.drawPath(tail, fill(WHITE, shader=vgrad(-600, -330, [coat.mane, coat.mane2])))
    if detail:
        for u in (0.33, 0.66):
            mid = [(top[i][0] * (1 - u) + bot[5 - i][0] * u, top[i][1] * (1 - u) + bot[5 - i][1] * u)
                   for i in range(6)]
            c.drawPath(spline(mid[:-1], False), line(mix(coat.mane2, coat.lo, 0.45), 4, 0.55))
    # ---- far ear
    ear = spline([(330, -806), (338, -866), (362, -902), (374, -858), (366, -806)])
    c.save()
    c.translate(22, 8)
    c.drawPath(ear, fill(coat.far))
    c.restore()
    c.restore()

    paint_leg("FH")
    paint_leg("FF")
    if extra:
        paint_leg("M")
    paint_leg("NH")
    paint_leg("NF")

    c.save()
    c.translate(0, bob)
    body = spline(TORSO)
    sh = blend_shader(coat, False)
    c.drawPath(ear, fill(WHITE, shader=sh))
    c.drawPath(spline([(342, -814), (346, -862), (360, -884), (366, -850), (360, -814)]),
               fill(coat.nose))
    c.drawPath(body, fill(WHITE, shader=sh))
    if detail:
        c.save()
        c.clipPath(body, True)
        # belly shade, back light, neck and shoulder modelling, all soft
        c.drawPath(spline([(-330, -350), (-150, -352), (40, -330), (200, -356), (300, -440),
                           (330, -280), (-330, -270)]), fill(coat.lo, 0.55, 16))
        c.drawPath(spline([(-270, -540), (-130, -548), (0, -522), (110, -545), (190, -640),
                           (260, -738)], False), line(WHITE, 26, 0.20, 12))
        c.drawPath(spline([(196, -560), (222, -480), (206, -400), (160, -345)], False),
                   line(coat.lo, 12, 0.42, 7))
        c.drawPath(spline([(-146, -520), (-112, -440), (-120, -360)], False),
                   line(coat.lo, 12, 0.42, 7))
        c.drawPath(spline([(318, -640), (352, -664), (392, -650), (420, -600)], False),
                   line(coat.lo, 16, 0.55, 8))
        c.drawCircle(-205, -470, 52, fill(WHITE, 0.13, 20))
        # muzzle
        c.drawPath(spline([(470, -690), (446, -640), (424, -590), (440, -540), (530, -540),
                           (540, -640)]), fill(coat.nose, 0.95, 5))
        # blaze
        c.drawPath(spline([(384, -806), (420, -754), (462, -690), (492, -640), (478, -640),
                           (444, -696), (404, -752)]), fill(coat.sock, 0.95))
        c.restore()
    # nostril, mouth
    c.drawOval(skia.Rect.MakeXYWH(484, -622, 13, 17), fill(coat.hoof))
    c.drawPath(spline([(502, -584), (480, -573), (450, -592)], False), line(coat.hoof, 5.5))
    # cheek
    if detail:
        c.drawCircle(400, -676, 24, fill((255, 120, 110), 0.28, 9))
    # eye
    ex, ey = 398, -738
    if blink > 0.5:
        c.drawPath(spline([(ex - 15, ey), (ex, ey + 8), (ex + 15, ey)], False), line(coat.hoof, 6))
    else:
        c.drawOval(skia.Rect.MakeXYWH(ex - 15, ey - 19, 30, 38), fill((40, 24, 44)))
        c.drawCircle(ex + 4 + look * 4, ey - 8, 6.5, fill(WHITE))
        c.drawCircle(ex - 4 + look * 4, ey + 7, 3, fill(WHITE, 0.8))
    # ---- mane: overlapping locks along the crest + forelock
    crest = [(118, -580), (160, -628), (200, -682), (238, -736), (276, -786), (314, -824)]
    for i, (x, y) in enumerate(crest):
        s = math.sin(TAU * t / 0.6 - i * 0.7) * 9 * wind
        ln = 84 + 6 * (i % 2)
        lock = spline([(x + 26, y - 14), (x - 6, y - 24), (x - 46, y - 6 + s * 0.5),
                       (x - ln, y + 34 + s), (x - ln + 18, y + 40 + s), (x - 34, y + 42 + s * 0.4),
                       (x + 14, y + 34)])
        c.drawPath(lock, fill(WHITE, shader=skia.GradientShader.MakeLinear(
            [(x + 20, y), (x - ln, y + 30)], [col(coat.mane), col(coat.mane2)])))
        if detail:
            c.drawPath(spline([(x + 6, y + 2), (x - 34, y + 14 + s * 0.4), (x - ln + 16, y + 34 + s)],
                              False), line(mix(coat.mane2, coat.lo, 0.45), 3.5, 0.5))
    s = math.sin(TAU * t / 0.6) * 5 * wind
    c.drawPath(spline([(318, -838), (352, -852), (384, -826), (402, -782 + s), (390, -768 + s),
                       (368, -790), (340, -806)]), fill(coat.mane))
    c.restore()
    return geo


def horse_silhouette(ph=PH0, t=0.0, wind=0.0, extra=True):
    """One closed outline of the whole animal (for the cut-out effect)."""
    bob = -7 * math.cos(2 * TAU * (ph - 0.12))
    top, bot = tail_path(t, wind)
    parts = [spline(TORSO), spline(top + bot),
             spline([(330, -806), (338, -866), (362, -902), (396, -850), (388, -800)])]
    for i, (x, y) in enumerate([(118, -580), (160, -628), (200, -682), (238, -736), (276, -786),
                                (314, -824)]):
        ln = 84 + 6 * (i % 2)
        parts.append(spline([(x + 26, y - 14), (x - 6, y - 24), (x - 46, y - 6), (x - ln, y + 34),
                             (x - ln + 18, y + 40), (x - 34, y + 42), (x + 14, y + 34)]))
    body = union(*parts)
    body.offset(0, bob)
    for n in LEGS:
        if extra or n != "M":
            g = horse_leg(n, ph)
            body = union(body, g[0], g[2])
    return body


# ================================================================ the rooster (exactly 3 legs)
ROO_ROOTS = [(-62, 0.52, 1.0), (0, 0.27, 0.5), (62, 0.02, 0.0)]     # x, phase, far shade


def draw_rooster(c, ph, t):
    """Local origin between the feet, facing right, about 620 tall."""
    bob = -8 * math.cos(2 * TAU * ph)
    # ---- tail plumes
    c.save()
    c.translate(0, bob)
    plumes = [((-150, -330), (-330, -330), (-372, -196), VIOLET, 48),
              ((-150, -350), (-360, -420), (-420, -262), (24, 168, 140), 54),
              ((-145, -370), (-350, -520), (-436, -366), MINT, 58),
              ((-135, -385), (-300, -610), (-402, -492), VIOLET_LIGHT, 58),
              ((-120, -395), (-220, -650), (-322, -590), MINT, 50)]
    for i, (a, b, e, cc, w) in enumerate(plumes):
        s = math.sin(TAU * t / 0.9 - i * 0.6) * 12
        nodes = []
        for k in range(7):
            u = k / 6
            x = (1 - u) ** 2 * a[0] + 2 * u * (1 - u) * b[0] + u * u * e[0]
            y = (1 - u) ** 2 * a[1] + 2 * u * (1 - u) * b[1] + u * u * e[1] + s * u * u
            nodes.append((x, y, w * (0.55 + 1.3 * u * (1 - u) + 0.1 * (1 - u)) * (1 - 0.55 * u ** 4)))
        c.drawPath(limb(nodes), fill(cc))
        c.drawPath(spline([(q[0], q[1]) for q in nodes[1:-1]], False), line(DARK, 4, 0.22))
    c.restore()
    # ---- three legs
    feet = []
    for rx, off, shade in ROO_ROOTS:
        d, up, k = gait(ph + off, 78, 70)
        root = (rx * 0.75 + d * 0.15, -262)
        ank = (rx + d - 14 * k, -26 - up)
        mid = ik(*root, *ank, 118, 138, -1)
        cc = mix((255, 196, 64), (196, 124, 52), shade * 0.85)
        thigh = mix((226, 110, 62), (150, 66, 58), shade)
        shank = limb([(*mid, 27), ((mid[0] + ank[0]) / 2, (mid[1] + ank[1]) / 2, 23), (*ank, 25)])
        ang = math.radians(75 * k)
        toes = []
        for tx, ty in ((50, 17), (24, 20), (-32, 17)):
            x = ank[0] + tx * math.cos(ang) - ty * math.sin(ang)
            y = ank[1] + tx * math.sin(ang) + ty * math.cos(ang)
            toes.append(limb([(*ank, 23), ((ank[0] + x) / 2 + 3, (ank[1] + y) / 2, 18), (x, y, 13)]))
        c.drawPath(union(shank, *toes), fill(cc))
        c.drawPath(limb([(*root, 92), ((root[0] + mid[0]) / 2, (root[1] + mid[1]) / 2, 66),
                         (mid[0], mid[1] + 4, 36)]), fill(thigh))
        feet.append(ank)
    c.save()
    c.translate(0, bob)
    # ---- body + neck in one drop shape
    body = spline([(-196, -372), (-120, -372), (-30, -376), (44, -430), (84, -512), (112, -580),
                   (160, -606), (206, -580), (214, -526), (204, -452), (196, -372), (160, -284),
                   (84, -226), (-20, -212), (-110, -246), (-176, -310)])
    c.drawPath(body, fill(WHITE, shader=vgrad(-600, -210, [(255, 176, 92), (240, 128, 66),
                                                           (206, 86, 58)])))
    c.save()
    c.clipPath(body, True)
    c.drawPath(spline([(-180, -260), (0, -250), (190, -300), (190, -190), (-180, -190)]),
               fill((130, 40, 60), 0.35, 16))
    # neck hackle
    hack = skia.Path()
    hack.moveTo(80, -620)
    hack.lineTo(230, -620)
    hack.lineTo(230, -430)
    n = 6
    for i in range(n):
        x1 = 230 - (i + 1) * 200 / n
        hack.quadTo(x1 + 24, -372 + 6 * i, x1, -430 + 3 * i)
    hack.close()
    c.drawPath(hack, fill((255, 214, 120), 0.95))
    c.restore()
    # wing
    wg = math.sin(TAU * ph * 2) * 5
    c.save()
    c.rotate(wg, 40, -350)
    wing = spline([(62, -366), (0, -384), (-80, -366), (-158, -322), (-128, -302), (-98, -288),
                   (-60, -276), (0, -270), (52, -296)])
    c.drawPath(wing, fill(WHITE, shader=vgrad(-384, -270, [(214, 92, 62), (168, 56, 62)])))
    for q in ([(30, -346), (-40, -346), (-128, -316)], [(24, -320), (-30, -316), (-90, -296)]):
        c.drawPath(spline(q, False), line((255, 190, 120), 6, 0.6))
    c.restore()
    # head: comb, beak, wattle, eye
    comb = skia.Path()
    for x, y, r in ((112, -606, 25), (146, -632, 31), (184, -618, 26)):
        comb.addCircle(x, y, r)
    head = spline([(98, -560), (120, -606), (164, -620), (204, -598), (216, -556), (196, -510),
                   (140, -500)])
    c.drawPath(comb, fill((238, 64, 84)))
    c.drawPath(spline([(192, -528), (218, -512), (222, -472), (202, -456), (184, -482)]),
               fill((238, 64, 84)))
    c.drawPath(head, fill((255, 190, 100)))
    beak = spline([(206, -586), (240, -572), (268, -552), (236, -540), (206, -532)])
    c.drawPath(beak, fill((255, 214, 90)))
    c.drawPath(spline([(210, -556), (236, -554), (262, -552)], False), line((180, 100, 40), 4))
    c.drawCircle(170, -572, 15, fill((40, 24, 44)))
    c.drawCircle(175, -578, 5.5, fill(WHITE))
    c.restore()
    return feet


# ================================================================ text (reel.py fonts -> skia)
@lru_cache(maxsize=None)
def text_image(parts, size, weight):
    """parts = ((text, colour), ...) on one line; returns (skia image at SSx, width, cap centre)."""
    f = rd.font(weight, size)
    full = "".join(s for s, _ in parts)
    tw = f.getlength(full)
    pad = int(size * rd.SS * 0.35)
    asc, desc = f.getmetrics()
    im = Image.new("RGBA", (int(tw) + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    done = ""
    for s, c in parts:
        m = Image.new("L", im.size, 0)
        R.ImageDraw.Draw(m).text((pad + f.getlength(done), pad + asc), s, font=f, fill=255,
                                 anchor="ls")
        done += s
        layer = Image.new("RGBA", im.size, tuple(int(v) for v in c) + (0,))
        layer.putalpha(m)
        im = Image.alpha_composite(im, layer)
    img = skia.Image.fromarray(np.asarray(im).copy(), colorType=skia.kRGBA_8888_ColorType)
    capc = pad + asc - 0.727 * size * rd.SS / 2
    return img, tw / rd.SS, capc / rd.SS, pad / rd.SS


SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)


def txt(c, s, x, y, size, color=WHITE, weight="extrabold", align="c", alpha=1.0, scale=1.0,
        rot=0.0, shadow=0.0):
    """y = centre of the capital letters; align c / l / r relative to x."""
    parts = s if isinstance(s, tuple) else ((s, tuple(color)),)
    img, tw, capc, pad = text_image(parts, size, weight)
    if alpha <= 0.004:
        return tw
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(scale, scale)
    x0 = {"c": -tw / 2, "l": 0, "r": -tw}[align] - pad
    dst = skia.Rect.MakeXYWH(x0, -capc, img.width() / rd.SS, img.height() / rd.SS)
    if shadow:
        pt = skia.Paint(AntiAlias=True)
        pt.setImageFilter(skia.ImageFilters.DropShadowOnly(0, 3, 12, 12, col(NAVY_TOP, shadow)))
        pt.setAlphaf(alpha)
        c.drawImageRect(img, dst, SAMP, pt)
    pt = skia.Paint(AntiAlias=True)
    pt.setAlphaf(clamp(alpha))
    c.drawImageRect(img, dst, SAMP, pt)
    c.restore()
    return tw


def rr(x0, y0, x1, y1, r):
    return skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(x0, y0, x1, y1), r, r)


# ================================================================ world
HX, HY, HS = 532, 1400, 0.83              # horse in frame 0: x, ground line, scale
V = 2 * AMP / (T_TROT / 2) * HS           # ground speed that matches the planted hooves (px/s)
HORIZON = 1318


@lru_cache(maxsize=1)
def bg_image():
    return skia.Image.fromarray(np.asarray(R.make_background().convert("RGBA")).copy(),
                                colorType=skia.kRGBA_8888_ColorType)


@lru_cache(maxsize=None)
def rnd(kind, i):
    g = random.Random(f"{kind}/{i}")
    return tuple(g.random() for _ in range(6))


def base_bg(c, t, stars=True):
    c.drawImage(bg_image(), 0, 0)
    if not stars:
        return
    for i in range(46):
        a, b, r, q, *_ = rnd("star", i)
        tw = 0.35 + 0.3 * math.sin(TAU * (t / (1.25 if i % 2 else 2.5) + q))
        c.drawCircle(a * W, 60 + b * 1180, 1.4 + 2.0 * r, fill((205, 210, 255), tw))


def items(kind, off, spacing, margin=200):
    """Endless row of objects: (index, x) for everything that is visible at this offset."""
    i0 = int(math.floor((off - margin) / spacing))
    i1 = int(math.ceil((off + W + margin) / spacing))
    for i in range(i0, i1 + 1):
        yield i, i * spacing + rnd(kind, i)[0] * spacing * 0.6 - off


def hills(c, off, y, amp, seed, stops):
    path = skia.Path()
    path.moveTo(-10, H)
    for x in range(-10, W + 31, 20):
        u = (x + off) / 1000
        v = math.sin(u * 5.1 + seed) * 0.55 + math.sin(u * 11.7 + seed * 2.3) * 0.3 \
            + math.sin(u * 2.3 + seed * 0.7) * 0.5
        path.lineTo(x, y - amp * v)
    path.lineTo(W + 30, H)
    path.close()
    c.drawPath(path, fill(WHITE, shader=vgrad(y - amp, y + 220, stops)))


def world(c, off, t):
    """Night meadow with parallax; off = 0 at frame 0 and at the last frame."""
    base_bg(c, t)
    c.drawCircle(560, 985, 390, fill(VIOLET, 0.20, 60))
    c.drawCircle(560, 985, 300, fill(WHITE, 0.55, shader=vgrad(690, 1290, [
        (122, 92, 226), (70, 58, 160), (40, 38, 110)])))
    hills(c, off * 0.10, 1160, 62, 1.0, [(44, 42, 116), (30, 32, 88)])
    hills(c, off * 0.25, 1240, 48, 4.0, [(40, 50, 122), (26, 34, 88)])
    for i, x in items("tree", off * 0.45, 330):          # round bushes, never post-like
        _, a, b, *_ = rnd("tree", i)
        r = 44 + 34 * a
        for dx, k in ((-0.8, 0.72), (0.75, 0.66), (0, 1.0)):
            c.drawCircle(x + dx * r, HORIZON + 8 - r * k * 0.55, r * k,
                         fill(mix((24, 78, 110), (30, 58, 118), b)))
    c.drawRect(skia.Rect.MakeLTRB(0, HORIZON, W, H),
               fill(WHITE, shader=vgrad(HORIZON, H, [(58, 62, 146), (40, 44, 112), (22, 26, 70),
                                                     (14, 18, 48)])))
    c.drawRect(skia.Rect.MakeLTRB(0, HORIZON, W, HORIZON + 5), fill(MINT, 0.45))
    for i, x in items("peb", off, 120):
        _, a, b, d, *_ = rnd("peb", i)
        y = HORIZON + 26 + a * 62
        c.drawOval(skia.Rect.MakeXYWH(x, y, 26 + 34 * b, 5 + 4 * d), fill((104, 108, 200), 0.55))
    for i, x in items("tuft", off * 1.12, 210):
        _, a, b, *_ = rnd("tuft", i)
        y = 1452 + 60 * a
        for k in (-1, 0, 1):
            c.drawPath(spline([(x + k * 7, y), (x + k * 11, y - 16), (x + k * 20, y - 28 - 8 * b)],
                              False), line(mix(MINT, (30, 60, 120), 0.45), 6, 0.8))
    for i, x in items("front", off * 1.45, 420, 400):
        _, a, b, *_ = rnd("front", i)
        c.drawOval(skia.Rect.MakeXYWH(x, 1600 + 160 * a, 260 + 160 * b, 26), fill((8, 12, 36), 0.4))


def hoof_shadow(c, a=0.34):
    c.drawOval(skia.Rect.MakeLTRB(-370, -8, 390, 26), fill((8, 10, 34), a, 9))


def dust(c, ph, period, roots, amp, speed, t, alpha=1.0):
    """Small puffs where a foot has just landed (local units, moves back with the ground)."""
    for n, (rx, off) in enumerate(roots):
        frac = (ph + off) % 1.0
        for back in (0, 1):
            age = (frac + back) * period
            if age > 0.62:
                continue
            u = age / 0.62
            for j in range(4):
                a, b, d, *_ = rnd(f"dust{n}", j)
                x = rx + amp - speed * age * 0.92 - 14 + (a - 0.5) * 44 - 34 * u * b
                y = -4 - (12 + 48 * b) * u
                c.drawCircle(x, y, 7 + 22 * u * (0.5 + d), fill((190, 180, 240),
                             0.42 * (1 - u) ** 1.4 * alpha, 3))


HORSE_ROOTS = [(LEGS[n][0], LEGS[n][1]) for n in ("FH", "NH", "FF", "NF")]


def horse_at(c, x, y, k, ph, t, dusty=1.0, **kw):
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    hoof_shadow(c)
    if dusty:
        dust(c, ph, T_TROT, HORSE_ROOTS, AMP, 2 * AMP / (T_TROT / 2), t, dusty)
    draw_horse(c, ph, t, **kw)
    c.restore()


@lru_cache(maxsize=1)
def chrome_img():
    s = R.make_chrome(DARS)
    return (skia.Image.fromarray(np.asarray(s.img).copy(), colorType=skia.kRGBA_8888_ColorType),
            s.x, s.y)


def chrome(c):
    im, x, y = chrome_img()
    c.drawImage(im, x, y)


def blinker(t, at, dur=0.13):
    return 1.0 if any(a <= t < a + dur for a in at) else 0.0


def pop(t, t0, d=0.28):
    return e_back((t - t0 + 1 / FPS) / d) if t >= t0 - 1e-6 else 0.0


# ================================================================ scenes
def head2(c, l1, l2, size=94, y=402, lh=1.12, scale=1.0, alpha=1.0):
    for i, s in enumerate((l1, l2)):
        txt(c, s, W / 2, y + i * size * lh, size, shadow=0.7, scale=scale, alpha=alpha)


def sc1(c, t):                                                     # 0.0-3.0 the question
    world(c, V * t, t)
    horse_at(c, HX, HY, HS, PH0 + t / T_TROT, t, blink=blinker(t, (1.55,)))
    chrome(c)
    head2(c, (("Bu otning ", WHITE), ("nechta", MINT)), (("oyog‘i bor?", WHITE),))
    # countdown disc in the free sky above the back
    n, u = int(t), t - int(t)
    x, y = 236, 738
    s = 1 + (0.16 * math.exp(-u * 9) if n else 0)
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.drawCircle(0, 0, 80, fill(YELLOW, 0.35, 22))
    c.drawCircle(0, 0, 74, fill(YELLOW))
    c.drawCircle(0, 0, 88, line(WHITE, 7, 0.16))
    c.drawArc(skia.Rect.MakeLTRB(-88, -88, 88, 88), -90, -360 * (1 - u), False, line(YELLOW, 7))
    txt(c, str(3 - n), 0, 0, 96, NAVY_TOP, "black")
    c.restore()


CHIPS = {"FH": (-256, -420), "NH": (-152, -388), "M": (4, -372), "NF": (150, -386),
         "FF": (246, -424)}
LIT = dict(zip(COUNT_ORDER, (3.6, 4.1, 4.6, 5.1, 5.8)))


def sc2(c, t):                                                     # 3.0-7.0 frozen, counting
    push = 0.05 * e_inout((t - 3.0) / 2.6)
    zoom = 1 + push + 0.10 * e_inout((t - 5.72) / 0.55) + 0.012 * max(0, t - 6.2)
    zoom -= 0.17 * e_inout((t - 6.72) / 0.28) if t > 6.72 else 0
    zoom += 0.035 * math.exp(-(t - 3.0) * 12)
    c.save()
    c.translate(HX + 2, 1392)
    c.scale(zoom, zoom)
    c.translate(-HX - 2, -1392)
    world(c, V * 3.0, t)
    dark = 0.42 * e_out((t - 3.0) / 0.25)
    c.drawRect(skia.Rect.MakeLTRB(-200, -200, W + 200, H + 200), fill((8, 10, 32), dark))
    # drifting motes keep the frozen moment alive
    for i in range(26):
        a, b, r, q, v, _ = rnd("mote", i)
        y = 1380 - ((b + (t - 3) * (0.05 + 0.07 * v)) % 1.0) * 780
        x = a * W + 24 * math.sin(TAU * (t * 0.35 + q))
        c.drawCircle(x, y, 3 + 5 * r, fill(VIOLET_LIGHT if i % 3 else MINT, 0.45, 2))
    glow = {}
    for n, t0 in LIT.items():
        if t >= t0:
            five = n == "M"
            pulse = 0.72 + 0.14 * math.sin(TAU * (t - t0) / 0.8)
            if five:
                pulse = 0.92 + 0.08 * math.sin(TAU * (t - t0) / 0.4)
            glow[n] = (YELLOW if five else MINT, min(1, (t - t0) / 0.07) * pulse
                       + 0.35 * math.exp(-(t - t0) * 7))
    c.save()
    c.translate(HX, HY)
    c.scale(HS, HS)
    hoof_shadow(c)
    if t >= 5.8:
        u = (t - 5.8) / 0.6
        c.drawCircle(2, -170, 60 + 260 * e_out(u), line(YELLOW, 10, 0.7 * (1 - clamp(u))))
        c.drawCircle(2, -170, 150, fill(YELLOW, 0.28 + 0.06 * math.sin(t * 15), 50))
    draw_horse(c, PH0, 3.0, glow=glow)
    for i, n in enumerate(COUNT_ORDER):
        t0 = LIT[n]
        if t < t0:
            continue
        x, y = CHIPS[n]
        five = n == "M"
        s = pop(t, t0, 0.22) * (1.32 if five else 1.0)
        c.save()
        c.translate(x, y)
        c.scale(s, s)
        c.drawCircle(0, 3, 40, fill((10, 10, 30), 0.45, 7))
        c.drawCircle(0, 0, 37, fill(YELLOW if five else MINT))
        c.drawCircle(0, 0, 37, line(WHITE, 4, 0.9))
        txt(c, str(i + 1), 0, 0, 48, NAVY_TOP, "black")
        c.restore()
    c.restore()
    c.restore()
    fl = math.exp(-(t - 3.0) * 13)
    if fl > 0.02:
        c.drawRect(skia.Rect.MakeWH(W, H), fill(WHITE, 0.34 * fl))
    chrome(c)
    if t < 5.8:
        txt(c, "Sanaymiz:", W / 2, 440, 112, scale=0.9 + 0.1 * pop(t, 3.0, 0.2), shadow=0.7)
    if t >= 6.0:
        for i in range(12):
            u = clamp((t - 6.0) / 0.7)
            a = TAU * i / 12 + 0.2
            r = 150 + 150 * e_out(u)
            c.drawCircle(W / 2 + math.cos(a) * r * 1.35, 450 + math.sin(a) * r * 0.5, 9 * (1 - u) + 1,
                         fill((MINT, YELLOW, VIOLET_LIGHT)[i % 3], 1 - u))
        txt(c, "5 ta!", W / 2, 450, 128, YELLOW, "black", scale=pop(t, 6.0, 0.3)
            * (1 + 0.02 * math.sin((t - 6) * 9)), shadow=0.7)


# ---- chat
CARD = (120, 350, 960, 1486)
PIC = (336, 474, 930, 1020)


def chat_icon(c, x, y, r):
    """Neutral assistant mark: a plain speech bubble with three dots."""
    c.drawCircle(x, y, r, fill(WHITE, shader=vgrad(y - r, y + r, [VIOLET_LIGHT, VIOLET])))
    k = r / 34
    p_ = skia.Path()
    p_.addRRect(rr(x - 18 * k, y - 15 * k, x + 18 * k, y + 10 * k, 9 * k))
    p_.addPoly([skia.Point(x - 9 * k, y + 8 * k), skia.Point(x + 3 * k, y + 8 * k),
                skia.Point(x - 9 * k, y + 19 * k)], True)
    c.drawPath(p_, fill(WHITE))
    for d in (-8, 0, 8):
        c.drawCircle(x + d * k, y - 2.5 * k, 2.6 * k, fill(VIOLET))


def sc3(c, t):                                                     # 7.0-12.0 chat example
    shake = 0.0
    if 10.0 <= t < 10.45:
        shake = math.sin((t - 10.0) * 75) * 15 * math.exp(-(t - 10.0) * 9)
    base_bg(c, t)
    c.save()
    c.translate(shake, shake * 0.4)
    k = e_inout((t - 7.0) / 0.4)
    c.save()
    c.translate(0, 60 * (1 - e_out((t - 7.0) / 0.4)))
    a = clamp((t - 7.0) / 0.2)
    c.drawRRect(rr(CARD[0], CARD[1] + 14, CARD[2], CARD[3] + 14, 40), fill((4, 6, 20), 0.5 * a, 22))
    c.drawRRect(rr(*CARD, 40), fill(R.CARD_FILL, a))
    c.drawRRect(rr(*CARD, 40), line(R.CARD_LINE, 2, a))
    # header: neutral icon + nameless placeholder bars + "Misol" tag
    chat_icon(c, 184, 408, 34)
    c.drawRRect(rr(236, 390, 420, 406, 8), fill(MUTED, 0.45))
    c.drawRRect(rr(236, 418, 350, 430, 6), fill(MUTED, 0.22))
    c.drawRect(skia.Rect.MakeLTRB(121, 456, 959, 458), fill(R.CARD_LINE, 0.8))
    # input row at the bottom (no words), blinking caret
    c.drawRRect(rr(150, 1386, 930, 1456, 35), fill(DARK, 0.75))
    if (t * 1.6) % 1 < 0.55:
        c.drawRRect(rr(184, 1404, 188, 1438, 2), fill(MINT))
    c.drawCircle(893, 1421, 25, fill(VIOLET))
    c.drawPath(spline([(893, 1431), (893, 1411)], False), line(WHITE, 4.5))
    c.drawPath(skia.Path().moveTo(884, 1419).lineTo(893, 1410).lineTo(902, 1419), line(WHITE, 4.5))
    c.restore()

    # the frozen frame shrinks into the picture bubble
    def L(a_, b_):
        return a_ + (b_ - a_) * k
    box = (L(0, PIC[0]), L(0, PIC[1]), L(W, PIC[2]), L(H, PIC[3]))
    zoomp = 1 + 0.017 * clamp(t - 7.4, 0, 3.2) + 0.03 * e_inout((t - 10.65) / 0.5)
    ks = L(1, 0.60) * zoomp
    cx, cy = L(HX, (PIC[0] + PIC[2]) / 2 - 4), L(1392, 972)
    c.save()
    c.clipRRect(rr(*box, 34 * k), True)
    c.translate(cx, cy)
    c.scale(ks, ks)
    c.translate(-HX, -1392)
    world(c, V * 3.0, t)
    c.save()
    c.translate(HX, HY)
    c.scale(HS, HS)
    hoof_shadow(c)
    glow = {}
    for t0 in (10.8, 11.4):
        if t0 <= t < t0 + 0.5:
            glow = {"M": (YELLOW, math.sin(math.pi * (t - t0) / 0.5) ** 0.6)}
            c.drawCircle(2, -170, 150, fill(YELLOW, 0.4 * glow["M"][1], 40))
    draw_horse(c, PH0, 3.0, glow=glow)
    c.restore()
    c.restore()
    c.save()
    c.clipRRect(rr(*box, 34 * k), True)
    if 7.45 <= t < 8.15:                              # light sweep over the freshly sent picture
        x = PIC[0] - 200 + 1000 * e_inout((t - 7.45) / 0.7)
        c.drawPath(skia.Path().moveTo(x, 1040).lineTo(x + 180, 460), line(WHITE, 60, 0.20, 16))
    if 8.2 <= t < 9.2:                                # scan line while the answer is "typed"
        y = PIC[1] + (PIC[3] - PIC[1]) * (0.5 - 0.5 * math.cos(TAU * (t - 8.2)))
        c.drawRect(skia.Rect.MakeLTRB(PIC[0], y - 26, PIC[2], y + 26), fill(MINT, 0.22, 14))
        c.drawRect(skia.Rect.MakeLTRB(PIC[0], y - 2, PIC[2], y + 2), fill(MINT, 0.9))
    c.restore()
    c.drawRRect(rr(*box, 34 * k), line(VIOLET_LIGHT, 4, k))
    c.drawRRect(rr(782, 378, 930, 438, 30), fill(YELLOW))
    txt(c, "Misol", 856, 408, 38, NAVY_TOP, "bold")
    # user text bubble
    if t >= 7.3:
        s = pop(t, 7.3)
        c.save()
        c.translate(930, 1080)
        c.scale(s, s)
        tw = text_image((("Nechta oyog‘i bor?", WHITE),), 50, "bold")[1]
        c.drawRRect(rr(-tw - 64, -44, 0, 44, 34), fill(VIOLET))
        txt(c, "Nechta oyog‘i bor?", -32, 0, 50, WHITE, "bold", "r")
        c.restore()
    # assistant: typing dots, then the answer
    if t >= 8.2:
        chat_icon(c, 184, 1220, 34)
        c.save()
        c.translate(238, 1266)
        if t < 9.2:
            s = pop(t, 8.2, 0.2)
            c.scale(s, s)
            c.drawRRect(rr(0, -92, 172, 0, 34), fill((44, 54, 110)))
            for i in range(3):
                u = math.sin(TAU * (t - 8.2) / 0.6 - i * 0.9)
                c.drawCircle(46 + i * 40, -46 - 9 * max(0, u), 11, fill(WHITE, 0.55 + 0.4 * max(0, u)))
        else:
            s = pop(t, 9.2, 0.3)
            if t < 10:
                s *= 1 + 0.018 * math.sin((t - 9.2) * 9)
            c.scale(s, s)
            wrong = clamp((t - 10.0) / 0.12)
            c.drawRRect(rr(0, -92, 268, 60, 40), fill(mix((44, 54, 110), (92, 34, 62), wrong)))
            c.drawRRect(rr(0, -92, 268, 60, 40), line(mix((86, 98, 170), RED, wrong), 3))
            txt(c, "4 ta", 134, -16, 100, WHITE, "extrabold")
        c.restore()
    if t >= 10.0:
        u = clamp((t - 10.0 + 1 / FPS) / 0.13)
        s = 2.3 - 1.3 * u * u
        s *= 1 + 0.02 * math.sin((t - 10.1) * 7) * clamp((t - 10.3) * 3)
        c.save()
        c.translate(732, 1250)
        c.rotate(-9)
        c.scale(s, s)
        c.drawRRect(rr(-176, -68, 176, 68, 20), fill(R.CARD_FILL, 0.92 * u))
        c.drawRRect(rr(-176, -68, 176, 68, 20), fill(RED, 0.13 * u))
        c.drawRRect(rr(-176, -68, 176, 68, 20), line(RED, 9, u))
        txt(c, "XATO", 0, 0, 100, RED, "black", alpha=u)
        c.restore()
        if t < 10.5:
            v = (t - 10.0) / 0.5
            c.drawRRect(rr(556 - 60 * v, 1182 - 60 * v, 908 + 60 * v, 1318 + 60 * v, 30),
                        line(RED, 6, 0.6 * (1 - v)))
    c.restore()
    chrome(c)


# ---- brain
def draw_brain(c, t):
    """Local origin in the middle, about 540 x 420."""
    lobes = [(-170, 40, 98), (-196, -46, 88), (-120, -120, 96), (-20, -146, 98), (86, -130, 96),
             (172, -70, 92), (204, 20, 86), (150, 92, 88), (30, 112, 92), (-84, 104, 88)]
    path = None
    for x, y, r in lobes:
        q = skia.Path()
        q.addCircle(x, y, r)
        path = q if path is None else union(path, q)
    q = skia.Path()
    q.addOval(skia.Rect.MakeLTRB(-200, -140, 210, 130))
    path = union(path, q)
    c.drawPath(path, fill(VIOLET, 0.5, 34))
    c.drawPath(path, fill(WHITE, shader=vgrad(-240, 200, [(206, 186, 255), (160, 128, 246),
                                                          (116, 82, 220)])))
    c.save()
    c.clipPath(path, True)
    c.translate(0, -14)
    c.drawPath(path, line((84, 52, 178), 16, 0.35, 8))
    c.restore()
    fold = line((104, 70, 206), 9, 0.75)
    for q in ([(-262, -20), (-214, -14), (-196, 24), (-222, 62)],
              [(-196, -118), (-160, -92), (-166, -48), (-206, -30)],
              [(-84, -206), (-78, -168), (-112, -142), (-152, -152)],
              [(10, -236), (22, -194), (-8, -164), (-40, -168)],
              [(130, -214), (116, -176), (140, -146), (178, -150)],
              [(256, -78), (216, -66), (200, -30), (222, 4)],
              [(280, 40), (238, 46), (220, 80)],
              [(-150, 176), (-140, 140), (-168, 112)]):
        c.drawPath(spline(q, False), fold)
    # window that will hold the memorised answer
    c.drawCircle(0, -28, 108, fill((58, 34, 140), 0.55, 8))
    c.drawCircle(0, -28, 100, fill((24, 20, 74)))
    c.drawCircle(0, -28, 100, line((214, 200, 255), 7))
    if t >= 12.6:
        s = pop(t, 12.6, 0.3) * (1 + 0.03 * math.sin((t - 12.6) * 8))
        c.drawCircle(0, -28, 70, fill(YELLOW, 0.28, 24))
        txt(c, "4", 0, -28, 148, YELLOW, "black", scale=max(s, 0.01))
    # closed eyes: it is not looking
    for sx in (-1, 1):
        x = sx * 58
        c.drawPath(spline([(x - 24, 118), (x, 131), (x + 24, 118)], False), line((44, 24, 92), 9))
        for d in (-15, 0, 15):
            c.drawPath(skia.Path().moveTo(x + d, 128).lineTo(x + d * 1.35, 141),
                       line((44, 24, 92), 6))
    c.drawPath(spline([(-12, 156), (0, 161), (12, 156)], False), line((44, 24, 92), 7))


def draw_lock(c, t):
    """Padlock: shackle hangs open, snaps shut at 13.9."""
    shut = e_out((t - 13.84) / 0.06) if t < 13.9 else 1.0
    c.save()
    c.translate(0, -34 * (1 - shut))
    c.save()
    c.rotate(24 * (1 - shut), 34, -36)
    c.drawPath(skia.Path().moveTo(-34, -30).lineTo(-34, -66).arcTo(
        skia.Rect.MakeLTRB(-34, -104, 34, -36), 180, 180, False).lineTo(34, 10),
        line((222, 226, 250), 17))
    c.restore()
    c.restore()
    c.drawRRect(rr(-62, -40, 62, 64, 20), fill(WHITE, shader=vgrad(-40, 64, [(255, 226, 120),
                                                                              (240, 176, 48)])))
    c.drawCircle(0, 2, 13, fill((90, 56, 30)))
    c.drawRRect(rr(-6, 4, 6, 36, 5), fill((90, 56, 30)))


BX, BY = 548, 790


def sc4(c, t):                                                     # 12.0-16.0 the reason
    base_bg(c, t)
    c.drawCircle(BX, BY, 330, fill(VIOLET, 0.18, 70))
    # a steady shower of ordinary FOUR-legged horses into the top of the brain
    step, life = 0.30, 2.0
    j0 = int((t - life) / step) - 1
    for j in range(j0, int(t / step) + 2):
        u = (t - j * step) / life
        if not 0 <= u <= 1:
            continue
        a, b, q, v, *_ = rnd("pour", j)
        side = -1 if j % 2 else 1
        x0, y0 = BX + side * 660, 700 + 330 * a
        x2, y2 = BX + side * (30 + 120 * b), BY - 120
        x1, y1 = BX + side * (340 + 50 * q), 540
        w0, w1, w2 = (1 - u) ** 2, 2 * u * (1 - u), u * u
        x, y = w0 * x0 + w1 * x1 + w2 * x2, w0 * y0 + w1 * y1 + w2 * y2
        k = 0.235 * (1 - 0.62 * clamp((u - 0.55) / 0.45) ** 1.5)
        c.save()
        c.translate(x, y + 60)
        c.rotate(-side * (-16 + 40 * u))
        c.scale(k * -side, k)
        draw_horse(c, PH0 + t / 0.5 + v, t, coat=BLUE, extra=False, detail=False)
        c.restore()
    c.save()
    c.translate(BX, BY)
    s = 1 + 0.014 * math.sin(t * TAU / 0.42)
    if t >= 13.9:
        s += 0.07 * math.exp(-(t - 13.9) * 9) * math.cos((t - 13.9) * 34)
    c.scale(s, 2 - s)
    draw_brain(c, t)
    if t >= 13.0:
        c.save()
        c.translate(196, 128 + 10 * (1 - pop(t, 13.0, 0.3)))
        q = pop(t, 13.0, 0.3) * 1.12
        c.scale(q, q)
        if t < 13.9:
            c.rotate(5 * math.sin((t - 13) * 11))
        draw_lock(c, t)
        c.restore()
        if 13.9 <= t < 14.4:
            u = (t - 13.9) / 0.5
            for i in range(8):
                an = TAU * i / 8
                c.drawLine(196 + math.cos(an) * (92 + 40 * u), 128 + math.sin(an) * (92 + 40 * u),
                           196 + math.cos(an) * (112 + 60 * u), 128 + math.sin(an) * (112 + 60 * u),
                           line(YELLOW, 7, 1 - u))
    c.restore()
    # the five-legged one stands aside, unnoticed
    c.drawOval(skia.Rect.MakeLTRB(150, 1346, 640, 1412), fill(VIOLET_LIGHT, 0.22, 12))
    hop = abs(math.sin(TAU * (t - 12) / 1.6)) ** 6 * 16
    k = 0.405
    c.save()
    c.translate(388, 1382)
    c.scale(k, k)
    hoof_shadow(c)
    c.translate(0, -hop)
    draw_horse(c, PH0, t * 0.6, blink=blinker(t, (12.9, 14.6, 15.4)), look=0.6)
    c.restore()
    chrome(c)
    if t < 13.9:
        if t >= 12.2:
            txt(c, "AI qaramadi.", W / 2, 420, 112, scale=0.8 + 0.2 * pop(t, 12.2, 0.22), shadow=0.8)
    else:
        txt(c, "Eslab aytdi.", W / 2, 420, 112, YELLOW, scale=0.8 + 0.2 * pop(t, 13.9, 0.22),
            shadow=0.8)
    txt(c, "2025-yil tadqiqoti, 5 model", W / 2, 1452, 46, (206, 212, 238), "semibold")


# ---- solution
PANEL = (120, 604, 960, 1436)


@lru_cache(maxsize=2)
def sil():
    return horse_silhouette(PH0, 0.0, 0.0)


def checker(c, t):
    x0, y0, x1, y1 = PANEL
    c.drawRect(skia.Rect.MakeLTRB(*PANEL), fill((24, 31, 74)))
    q, sh = 60, (t * 26) % 120
    pt = fill((33, 42, 94))
    for iy in range(-2, 15):
        for ix in range(-2, 16):
            if (ix + iy) % 2 == 0:
                c.drawRect(skia.Rect.MakeXYWH(x0 + ix * q + sh, y0 + iy * q + sh, q, q), pt)
    c.drawRect(skia.Rect.MakeLTRB(*PANEL), fill(WHITE, 0.5, shader=skia.GradientShader.MakeRadial(
        (540, 1030), 520, [col(VIOLET, 0.55), col(VIOLET, 0.0)])))


def draw_hand(c):
    """Pointing hand, fingertip at the local origin, pointing up."""
    skin, dk = (255, 214, 176), (214, 150, 118)
    hand = union(limb([(0, 17, 32), (0, 66, 36), (2, 120, 42)]),
                 limb([(36, 98, 34), (36, 130, 38)]), limb([(66, 108, 32), (64, 138, 36)]),
                 limb([(-38, 142, 32), (-22, 172, 40), (10, 190, 50)]))
    pal = skia.Path()
    pal.addRRect(rr(-20, 108, 84, 206, 34))
    hand = union(hand, pal)
    c.drawPath(hand, line(NAVY_TOP, 12, 0.55, 5))
    c.drawPath(hand, fill(skin))
    c.drawPath(skia.Path().moveTo(20, 112).lineTo(20, 142), line(dk, 5))
    c.drawPath(skia.Path().moveTo(52, 116).lineTo(52, 144), line(dk, 5))
    c.drawRRect(rr(-10, 5, 10, 26, 9), fill((255, 240, 226)))
    c.drawRRect(rr(-26, 196, 90, 236, 12), fill(MINT))


TAPS = [20.5 + 0.25 * i for i in range(5)]


def sc5(c, t):                                                     # 16.0-22.0 what may help
    base_bg(c, t)
    grow = e_inout((t - 17.2) / 0.45)
    k = 0.70 + 0.10 * grow
    hx, hy = 530 + 4 * grow, 1372 + 14 * grow
    tail_t = t if t > 17.1 else 0.0
    wind = e_inout((t - 17.1) / 0.5)
    c.save()
    c.clipRRect(rr(*PANEL, 40), True)
    checker(c, t)
    c.restore()
    c.drawRRect(rr(*PANEL, 40), line(R.CARD_LINE, 3))

    def horse_tf():
        c.translate(hx, hy)
        c.scale(k, k)
    # background sheet with a horse-shaped hole, swings on one corner and drops
    fall = t - 16.62
    if fall < 0.85:
        c.save()
        if fall > 0:
            c.translate(0, 1500 * fall ** 2 * 1.25)
            c.rotate(-19 * e_inout(fall / 0.7), 200, 700)
        c.saveLayer()
        c.save()
        c.clipRRect(rr(*PANEL, 40), True)
        c.save()
        c.translate(108, 260)
        c.scale(0.82, 0.82)
        world(c, 640, t)
        c.restore()
        c.restore()
        if fall > -0.02:
            horse_tf()
            pt = fill(WHITE)
            pt.setBlendMode(skia.BlendMode.kDstOut)
            c.drawPath(sil(), pt)
        c.restore()
        c.drawRRect(rr(*PANEL, 40), line(MINT, 4, 0.6 if fall > 0 else 0))
        c.restore()
    c.save()
    horse_tf()
    hoof_shadow(c, 0.30)
    glow = {}
    if t >= 20.3:
        for n, t0 in zip(LEFT_RIGHT, TAPS):
            if t >= t0:
                lv = 0.62 + 0.45 * math.exp(-(t - t0) * 8)
                if t > 21.72:
                    lv = 0.8 + 0.2 * math.sin((t - 21.72) * 22)
                glow[n] = (MINT, lv)
    # marching cut line around the horse
    if t < 17.0:
        a = clamp((t - 16.02) / 0.1) * clamp((17.0 - t) / 0.2)
        pm = skia.PathMeasure(sil(), False)
        if t < 16.62:
            seg = skia.Path()
            pm.getSegment(0, pm.getLength() * clamp((t - 16.0) / 0.55), seg, True)
        else:
            seg = sil()
        c.drawPath(seg, line(WHITE, 20, a * 0.95))
        c.drawPath(seg, line(MINT, 9, a, dash=[26, 20], phase=-t * 160))
    draw_horse(c, PH0, tail_t, wind=wind * 0.8, glow=glow,
               blink=blinker(t, (17.75, 19.3, 20.9)))
    c.restore()
    if 17.2 <= t < 17.75:
        u = (t - 17.2) / 0.55
        c.drawRRect(rr(120 + 30 * (1 - u), 604 + 30 * (1 - u), 960 - 30 * (1 - u),
                       1436 - 30 * (1 - u), 40), line(MINT, 7, 1 - u))
    # pointing hand below the hooves
    if t >= 20.35:
        geo = [horse_leg(n, PH0)[3] for n in LEFT_RIGHT]
        xs = [hx + g[0] * k for g in geo]
        ys = [hy + g[1] * k + 22 for g in geo]
        i = 0
        while i < 4 and t >= TAPS[i + 1] - 0.13:
            i += 1
        if i == 0:
            u = e_out((t - 20.35) / 0.15)
            x, y = xs[0], ys[0] + 200 * (1 - u)
        else:
            u = e_inout((t - (TAPS[i] - 0.13)) / 0.13)
            x, y = xs[i - 1] + (xs[i] - xs[i - 1]) * u, ys[i - 1] + (ys[i] - ys[i - 1]) * u
        near = min(abs(t - q) for q in TAPS)
        y += 16 * clamp(near / 0.11) + (10 * math.sin((t - 21.6) * 14) if t > 21.65 else 0)
        c.save()
        c.translate(x, y)
        c.rotate(-6)
        c.scale(0.76, 0.76)
        draw_hand(c)
        c.restore()
    chrome(c)
    if t < 20.3:
        txt(c, "Yordam berishi mumkin:", W / 2, 382, 56, MINT, "bold")
        if 16.3 <= t < 18.2:
            txt(c, "Fonni olib tashlang", W / 2, 496, 82, scale=0.85 + 0.15 * pop(t, 16.3, 0.24),
                shadow=0.7)
        if t >= 18.2:
            s = 0.94 + 0.06 * pop(t, 18.2, 0.2)
            c.save()
            c.translate(W / 2, 500)
            c.scale(s, s)
            c.drawRRect(rr(-420, -66, 420, 66, 34), fill(DARK))
            c.drawRRect(rr(-420, -66, 420, 66, 34), line(MINT, 4, 0.75 + 0.25 * math.sin(t * 7)))
            full = "Taxmin qilma. Bittalab sana."
            n = int(math.ceil(clamp((t - 18.2 + 1 / FPS) / 0.6) * len(full)))
            tw = txt(c, full[:n], -390, 0, 50, WHITE, "semibold", "l")
            if n < len(full) or (t * 1.7) % 1 < 0.55:
                c.drawRRect(rr(-384 + tw, -28, -379 + tw, 28, 2), fill(MINT))
            c.restore()
    else:
        s = 0.8 + 0.2 * pop(t, 20.3, 0.26)
        txt(c, "O‘zingiz ham", W / 2, 388, 124, scale=s, shadow=0.7)
        txt(c, "sanang", W / 2, 512, 124, YELLOW, scale=s, shadow=0.7)


# ---- rooster
SLOW0, SLOW1 = 22.4, 24.0                 # all three rooster legs clearly apart
SLOWM = (SLOW0 + SLOW1) / 2


def slow(t):
    """World speed factor in the last scene: slow motion 22.4-24.0."""
    lo = 0.075
    if t < SLOW0:
        return 1 - (1 - lo) * e_inout((t - SLOW0 + 0.2) / 0.2)
    if t < SLOW1:
        return lo
    return lo + (1 - lo) * e_inout((t - SLOW1) / 0.2)


@lru_cache(maxsize=1)
def slow_table():
    g = np.arange(22.0, 25.0 + 1e-9, 0.002)
    s = np.array([slow(v) for v in g])
    cum = np.concatenate([[0], np.cumsum((s[1:] + s[:-1]) / 2 * 0.002)])
    return g, cum


def slow_int(a, b):
    g, cum = slow_table()
    return float(np.interp(b, g, cum) - np.interp(a, g, cum))


RS, T_ROO = 0.94, 0.52


def sc6(c, t):                                                     # 22.0-25.0 next puzzle + loop
    u = t - 25.0
    world(c, -V * slow_int(t, 25.0), u)
    ph = (slow_int(SLOWM, t) if t >= SLOWM else -slow_int(t, SLOWM)) / T_ROO
    if t < SLOW1:
        x = 430 + 100 * e_out((t - 22.0) / 0.6) + 34 * (t - 22.0) / 2.0
    else:
        q = (t - SLOW1) / 0.46
        x = 564 + 8 * q + 950 * q ** 1.9
    if x < 1520:
        c.save()
        c.translate(x, HY)
        c.scale(RS, RS)
        c.drawOval(skia.Rect.MakeLTRB(-190, -8, 210, 24), fill((8, 10, 34), 0.36, 9))
        dust(c, ph, T_ROO, [(r[0], r[1]) for r in ROO_ROOTS], 78, 600, t, 0.8)
        draw_rooster(c, ph, t)
        c.restore()
    if t >= 24.3:
        q = clamp((t - 24.36) / 0.64)
        x = HX - 1060 * (1 - q) ** 2.2
        horse_at(c, x, HY, HS, PH0 + u / T_TROT, u)
    chrome(c)
    txt(c, "Bunda-chi?", W / 2, 420, 132, YELLOW, scale=0.86 + 0.14 * pop(t, 22.0, 0.22), shadow=0.7)
    if t >= 22.8:
        s = pop(t, 22.8, 0.3) * (1 + 0.014 * math.sin((t - 22.8) * 8))
        c.save()
        c.translate(W / 2, 584)
        c.scale(s, s)
        tw = text_image((("Do‘stingizga yuboring", NAVY_TOP),), 54, "bold")[1]
        half = (tw + 70 + 80) / 2
        c.drawRRect(rr(-half, -52, half, 52, 52), fill(MINT, 0.35, 16))
        c.drawRRect(rr(-half, -52, half, 52, 52), fill(MINT))
        txt(c, "Do‘stingizga yuboring", -half + 40, 0, 54, NAVY_TOP, "bold", "l")
        dx = 4 * math.sin((t - 22.8) * 8)
        c.translate(half - 62 + dx, -dx * 0.6)
        c.drawPath(skia.Path().moveTo(-27, -6).lineTo(25, -24).lineTo(8, 27).lineTo(-3, 6).close(),
                   fill(NAVY_TOP))
        c.drawLine(-3, 6, 25, -24, line(MINT, 4))
        c.restore()


SCENES = [(3.0, sc1), (7.0, sc2), (12.0, sc3), (16.0, sc4), (22.0, sc5), (99.0, sc6)]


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
    """25 s loopable bed (reel.py synth, 96 bpm = exactly 10 bars) + quiet effects, -14 LUFS."""
    n = int(DUR * SR)
    bed = R.synth_music(49.0, sr=SR, bpm=96)[20 * SR:20 * SR + n]
    bed = bed * (0.30 / np.abs(bed).max())
    fx = np.zeros((n, 2))
    g = np.random.default_rng(4)

    def put(t0, sig, a=1.0, pan=0.5):
        j = int(round(t0 * SR))
        m = min(len(sig), n - j)
        if m > 0:
            fx[j:j + m, 0] += sig[:m] * a * (1 - pan) * 2
            fx[j:j + m, 1] += sig[:m] * a * pan * 2

    def tone(freqs, d, decay, at=0.002):
        tt = np.arange(int(d * SR)) / SR
        s = sum(a * np.sin(TAU * f * tt) for f, a in freqs)
        return s * np.exp(-tt * decay) * np.minimum(1, tt / at)

    def noise(d, lo, hi, env):
        m = int(d * SR)
        sp = np.fft.rfft(g.standard_normal(m))
        fr = np.fft.rfftfreq(m, 1 / SR)
        sp *= 1 / (1 + (lo / np.maximum(fr, 1)) ** 4) / (1 + (fr / hi) ** 4)
        s = np.fft.irfft(sp, m)
        return s / np.abs(s).max() * env(np.linspace(0, 1, m))

    def whoosh(t0, d=0.4, a=0.10):
        put(t0, noise(d, 300, 2600, lambda u: np.sin(np.pi * u) ** 2), a)

    def tick(t0, f=1250, a=0.13):
        put(t0, tone([(f, 1), (f * 2.32, 0.35)], 0.09, 60, 0.001), a)

    def popfx(t0, f=520, a=0.13):
        tt = np.arange(int(0.12 * SR)) / SR
        put(t0, np.sin(TAU * np.cumsum(f * (1 + 1.1 * tt / 0.12)) / SR) * np.exp(-tt * 30)
            * np.minimum(1, tt / 0.003), a)

    def bell(t0, f, a=0.09, d=0.9):
        put(t0, tone([(f, 1), (2 * f, 0.4), (3.01 * f, 0.15)], d, 5), a)

    def clop(t0, a, f=300, pan=0.5):
        put(t0, tone([(f, 1), (f * 1.9, 0.5)], 0.07, 70, 0.001)
            + 0.3 * noise(int(0.07 * SR) / SR, 500, 2500, lambda u: np.exp(-u * 9)), a, pan)

    def thud(t0, a=0.4):
        tt = np.arange(int(0.35 * SR)) / SR
        put(t0, np.sin(TAU * np.cumsum(60 + 110 * np.exp(-tt * 30)) / SR) * np.exp(-tt * 12), a)
        put(t0, noise(0.08, 200, 1800, lambda u: np.exp(-u * 7)), a * 0.45)

    # trot: touchdowns at every half stride (leg phase offsets as in the drawing)
    for lo, hi, base in ((0.0, 3.0, 0.0), (24.45, 25.0, 25.0)):
        for m in range(-3, 12):
            for off, f in ((0.0, 290), (0.5, 340), (0.125, 380)):
                tt = base + (m - off - PH0) * T_TROT
                if lo <= tt < hi - 0.02:
                    clop(tt, 0.075 if off != 0.125 else 0.04, f, 0.42 + 0.16 * (off > 0.2))
    gt, cum = slow_table()                                   # rooster steps
    phs = (cum - np.interp(SLOWM, gt, cum)) / T_ROO
    for _, off, _ in ROO_ROOTS:
        fl = np.floor(phs + off)
        for i in np.nonzero(np.diff(fl) > 0)[0]:
            if gt[i] < 24.42:
                clop(gt[i], 0.05, 620)
    for i in range(3):
        tick(float(i), 1100)
    whoosh(2.86, 0.22, 0.10)
    thud(3.0, 0.22)
    for i, n_ in enumerate(COUNT_ORDER[:4]):
        tick(LIT[n_], 1250, 0.17)
        bell(LIT[n_], (523, 587, 659, 784)[i], 0.05, 0.5)
    for f in (1047, 1319):
        bell(5.8, f, 0.09)
    for i, f in enumerate((784, 988, 1175, 1568)):
        bell(6.0 + i * 0.045, f, 0.05)
    whoosh(6.85, 0.5)
    popfx(7.3, 480)
    for i in range(4):
        tick(8.28 + i * 0.24, 700, 0.035)
    popfx(9.2, 620)
    thud(10.0, 0.42)
    put(10.0, tone([(196, 1), (185, 0.9)], 0.35, 9), 0.09)
    bell(10.8, 1175, 0.06)
    bell(11.4, 1175, 0.06)
    whoosh(11.85, 0.35, 0.08)
    for j in range(16):                                      # horses dropping into the brain
        popfx(12.05 + j * 0.24, 300 + 40 * (j % 4), 0.03)
    popfx(12.6, 700)
    tick(13.9, 2100, 0.20)
    tick(13.94, 1500, 0.16)
    thud(13.9, 0.14)
    for i in range(6):                                       # scissors-like cut line
        tick(16.05 + i * 0.09, 2600, 0.035)
    whoosh(16.6, 0.75, 0.13)
    popfx(17.2, 420, 0.10)
    for i in range(14):
        tick(18.2 + i * 0.043, 1500 + 240 * (i % 3), 0.045)
    thud(20.3, 0.20)
    for i, q in enumerate(TAPS):
        tick(q, 1250, 0.15)
        bell(q, (523, 587, 659, 784, 1047)[i], 0.05, 0.5)
    popfx(22.0, 420, 0.10)
    popfx(22.8, 600)
    whoosh(23.98, 0.5, 0.10)
    x = bed + fx * 0.5
    edge = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / (0.012 * SR))
    x *= edge[:, None]
    gain, y = 0.0, x
    for _ in range(5):                                       # same method as reel.master, 48 kHz
        R.write_wav(path, y, SR)
        lufs = R.measure_lufs(path)
        if abs(-14.0 - lufs) < 0.1:
            break
        gain += -14.0 - lufs
        y, dip = R.limit_peaks(x * 10 ** (gain / 20), 10 ** (-3.0 / 20))
    print(f"audio: {lufs} LUFS, gain {gain:+.1f} dB, deepest limiting {dip:.1f} dB", flush=True)


# ================================================================ output
def cover(path):
    s = skia.Surface(W, H)
    c = s.getCanvas()
    world(c, 640, 0.4)
    horse_at(c, HX, HY + 40, HS, PH0, 0.0)
    chrome_y = 262
    im, x, _ = chrome_img()
    c.drawImage(im, x, chrome_y)
    txt(c, (("Nechta", YELLOW),), W / 2, 442, 176, shadow=0.8, weight="black")
    txt(c, "oyog‘i bor?", W / 2, 604, 138, shadow=0.8, weight="black")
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
    nf = int(DUR * FPS)
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        make_audio(wav)
        cuts = [0, 90, 210, 360, 480, 660, nf]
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
        cw, ch, nc = 270, 480, 6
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
