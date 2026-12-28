#!/usr/bin/env python3
"""Reel "Nega AI buni maqtayapti?": character animation drawn entirely in code.

Usage:
  python3 sigma/toti_reel.py [draft_dir] [--dars 19]      full render -> reel.mp4 + cover.jpg
  python3 sigma/toti_reel.py --cover-only
  python3 sigma/toti_reel.py --stills 0,3.5,6.2 --out DIR    full-size PNG frames
  python3 sigma/toti_reel.py --sheet 0,25,0.5 --out DIR      contact sheet (from,to,step)

Needs: pip install skia-python.  Drawing helpers, text and brand chrome come from ot_reel.py /
reel.py (both untouched).  Times and strings follow ssenariy.md of the draft.
World units are screen pixels; characters have their origin between the feet, y up is negative.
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
import ot_reel as O  # noqa: E402
import reel as R  # noqa: E402
from ot_reel import (SR, TAU, base_bg, blinker, col, fill, ik, limb, line, mix, pop, rnd,  # noqa: E402
                     rr, spline, text_image, txt, union, vgrad)
from reel import (DARK, FPS, H, MINT, NAVY_TOP, RED, VIOLET, VIOLET_LIGHT, W, WHITE,  # noqa: E402
                  YELLOW, clamp, e_back, e_inout, e_out)

DUR = 25.0
DRAFT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "drafts",
                     "2027-01-08_ai_xushomad_reel")
DARS = 19

INK = (38, 28, 62)
PINK = (255, 96, 150)
BLUE_HI, BLUE_MID, BLUE_LO = (112, 200, 255), (52, 146, 246), (34, 92, 206)
ORA_HI, ORA_MID, ORA_LO = (255, 200, 112), (255, 152, 62), (228, 92, 52)
ICE = (206, 240, 255)
TEA = (214, 122, 40)
CONF = [MINT, VIOLET_LIGHT, YELLOW, PINK, (112, 200, 255)]


def lerp(a, b, k):
    if isinstance(a, tuple):
        return tuple(lerp(x, y, k) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(a, str) or a is None or b is None:
        return b if k >= 0.5 else a
    return a + (b - a) * k


def blend(p, q, k):
    """Pose dictionary between p and q."""
    return {n: lerp(p[n], q[n], k) for n in p}


def ramp(t, a, b):
    """Smooth 0 -> 1 between times a and b."""
    return e_inout((t - a) / (b - a))


def bump(t, a, d):
    """0 -> 1 -> 0 over d seconds from a."""
    u = (t - a) / d
    return math.sin(math.pi * u) if 0 < u < 1 else 0.0


def decay(t, a, k=8.0, w=30.0):
    """Damped wobble that starts at time a."""
    return math.exp(-(t - a) * k) * math.sin((t - a) * w) if t >= a else 0.0


def radial(x, y, r, stops, pos=None):
    n = len(stops)
    return skia.GradientShader.MakeRadial(
        (x, y), r, [skia.Color(*[int(v) for v in s[:3]], int(255 * (s[3] if len(s) > 3 else 1)))
                    for s in stops], pos or [i / (n - 1) for i in range(n)])


def poly(pts, corner=0):
    p = skia.Path()
    p.addPoly([skia.Point(*q) for q in pts], True)
    if corner:
        out = skia.Path()
        n = len(pts)
        for i in range(n):
            a, b, d = pts[i - 1], pts[i], pts[(i + 1) % n]
            la, ld = math.dist(a, b) or 1, math.dist(b, d) or 1
            ka, kd = min(corner, la * 0.48) / la, min(corner, ld * 0.48) / ld
            s = (b[0] + (a[0] - b[0]) * ka, b[1] + (a[1] - b[1]) * ka)
            e = (b[0] + (d[0] - b[0]) * kd, b[1] + (d[1] - b[1]) * kd)
            if i == 0:
                out.moveTo(*s)
            else:
                out.lineTo(*s)
            out.quadTo(*b, *e)
        out.close()
        return out
    return p


def oval(x, y, rx, ry):
    return skia.Rect.MakeLTRB(x - rx, y - ry, x + rx, y + ry)


def shadow(c, x, y, rx, a=0.42):
    c.drawOval(oval(x, y + 6, rx, rx * 0.13), fill((8, 10, 34), a, 9))


def star4(c, x, y, r, a, color=WHITE):
    if r < 0.5 or a <= 0.01:
        return
    p = skia.Path()
    for i in range(8):
        q = r if i % 2 == 0 else r * 0.2
        an = TAU * i / 8 - math.pi / 2
        (p.lineTo if i else p.moveTo)(x + math.cos(an) * q, y + math.sin(an) * q)
    p.close()
    c.drawCircle(x, y, r * 0.7, fill(color, 0.35 * a, r * 0.4))
    c.drawPath(p, fill(color, a))


# ================================================================ To'ti-bot
BOT = dict(x=838.0, y=1400.0, s=0.90, hop=0.0, sq=0.0, lean=0.0, hl=(-40.0, -290.0), hr=(40.0, -290.0),
           look=(-0.6, -0.2), lid=0.0, happy=0.0, brow=0.0, beak=0.0, heart=0.0, lupa=0.0, sway=0.0,
           spread=0.6, blush=0.6)


def curve(a, m, b, widths, n=7):
    """Smooth arm: quadratic curve a -> b that passes close to the elbow m; widths at 0, 1/2, 1."""
    k = (2 * m[0] - (a[0] + b[0]) / 2, 2 * m[1] - (a[1] + b[1]) / 2)
    k = (lerp(m[0], k[0], 0.55), lerp(m[1], k[1], 0.55))
    out = []
    for i in range(n):
        u = i / (n - 1)
        w = lerp(widths[0], widths[1], e_inout(u * 2)) if u < 0.5 else lerp(widths[1], widths[2], e_inout(u * 2 - 1))
        out.append(((1 - u) ** 2 * a[0] + 2 * u * (1 - u) * k[0] + u * u * b[0],
                    (1 - u) ** 2 * a[1] + 2 * u * (1 - u) * k[1] + u * u * b[1], w))
    return out


def tube(nodes):
    """Like limb(), but safe for tightly bent arms (a chain of discs, winding fill, fill only)."""
    p = skia.Path()
    xs = np.linspace(0, len(nodes) - 1, 60)
    q = np.array(nodes, float)
    for u in xs:
        i = min(int(u), len(nodes) - 2)
        a, b = q[max(i - 1, 0)], q[min(i + 2, len(nodes) - 1)]
        f = u - i
        v = q[i] * (1 - f) + q[i + 1] * f
        m = 0.5 * ((2 * q[i]) + (q[i + 1] - a) * f + (2 * a - 5 * q[i] + 4 * q[i + 1] - b) * f * f
                   + (3 * q[i] - a - 3 * q[i + 1] + b) * f ** 3)
        p.addCircle(float(m[0]), float(m[1]), float(v[2]) / 2)
    return p


def wing(c, sh, hand, side, spread, grip=0.0, wrap=0.0, layer="all", stretch=0.53):
    """Curved wing with trailing feathers + three round feather fingers; side -1 screen left, +1 right.

    grip 0..1 closes the fingers around a held handle, across it in direction wrap (radians).  The prop
    is then drawn between layer="arm" and layer="fingers".  stretch > 0.5 bends the elbow more.
    """
    d = math.dist(sh, hand)
    ln = max(84, d * stretch)
    mid = max((ik(*sh, *hand, ln, ln, b) for b in (-1, 1)), key=lambda q: side * q[0] + 0.55 * q[1])
    nodes = curve(sh, mid, hand, (70, 84, 58))
    dx, dy = hand[0] - nodes[-2][0], hand[1] - nodes[-2][1]
    an = math.atan2(dy, dx)
    fingers = []
    wx, wy = math.cos(wrap), math.sin(wrap)
    row = 1 if -wy * math.cos(an) + wx * math.sin(an) > 0 else -1
    for off, le, w, j in ((-0.50, 54, 32, -row), (0.50, 54, 32, row), (0.0, 68, 36, 0)):
        a = an + off * (0.45 + spread)
        q = (hand[0] + math.cos(a) * le, hand[1] + math.sin(a) * le)
        fn = [(hand[0] - math.cos(an) * 14, hand[1] - math.sin(an) * 14, w),
              ((hand[0] + q[0]) / 2, (hand[1] + q[1]) / 2, w + 5), (*q, w - 9)]
        if grip > 0:                                         # knuckles in a row along the handle
            gx, gy = hand[0] - wy * 21 * j, hand[1] + wx * 21 * j
            fn = [lerp(f, (gx + wx * e, gy + wy * e, v), grip)
                  for f, (e, v) in zip(fn, ((-20, 27), (2, 29), (22, 24)))]
        fingers.append(limb(fn))
    if layer == "fingers":
        c.drawPath(union(*fingers), fill((40, 20, 60), 0.30, 6))
        for i, q in enumerate(fingers):
            c.drawPath(q, fill(BLUE_HI if i < 2 else mix(BLUE_HI, WHITE, 0.18)))
            c.drawPath(q, line(BLUE_LO, 3, 0.5))
        return
    arm = tube(nodes)
    # long feathers on the outer edge, pointing away from the shoulder
    trail = []
    for j, le in ((1, 74), (2, 78), (3, 72), (4, 58)):
        x, y, w = nodes[j]
        tx, ty = nodes[j + 1][0] - nodes[j - 1][0], nodes[j + 1][1] - nodes[j - 1][1]
        q = math.hypot(tx, ty) or 1
        tx, ty = tx / q, ty / q
        nx, ny = -ty * -side, tx * -side                     # outward normal
        if (nx * (mid[0] - (sh[0] + hand[0]) / 2) + ny * (mid[1] - (sh[1] + hand[1]) / 2)) < 0:
            nx, ny = -nx, -ny
        vx, vy = nx * 0.92 + tx * 0.35, ny * 0.92 + ty * 0.35
        trail.append(limb([(x, y, 46), (x + vx * le * 0.6, y + vy * le * 0.6, 46), (x + vx * le, y + vy * le, 28)]))
    ys = [sh[1], hand[1], mid[1]]
    g = vgrad(min(ys) - 50, max(ys) + 50, [BLUE_HI, BLUE_MID, BLUE_LO])
    if layer == "arm":
        fingers = []
    c.drawPath(union(*fingers, *trail), fill((40, 20, 60), 0.28, 9))
    c.drawPath(arm, fill((40, 20, 60), 0.28, 9))
    for i, q in enumerate(trail):
        c.drawPath(q, fill(mix(BLUE_LO, VIOLET, 0.15 + 0.14 * i)))
        c.drawPath(q, line(mix(BLUE_LO, INK, 0.5), 3, 0.35))
    for i, q in enumerate(fingers):
        c.drawPath(q, fill(BLUE_HI if i < 2 else mix(BLUE_HI, WHITE, 0.18)))
        c.drawPath(q, line(BLUE_LO, 3, 0.5))
    c.drawPath(arm, fill(WHITE, shader=g))
    c.save()
    c.clipPath(arm, True)
    c.drawPath(spline([(q[0] - side * 4, q[1] - 20) for q in nodes[:-1]], False), line(WHITE, 13, 0.38, 6))
    c.restore()


def heart_path(x, y, r):
    p = skia.Path()
    p.moveTo(x, y + r * 0.86)
    p.cubicTo(x - r * 1.35, y - r * 0.05, x - r * 0.72, y - r * 1.05, x, y - r * 0.36)
    p.cubicTo(x + r * 0.72, y - r * 1.05, x + r * 1.35, y - r * 0.05, x, y + r * 0.86)
    p.close()
    return p


def lamp(c, x, y, r, heart, lupa, t):
    """Round chest light: pink heart / blue magnifier / dark."""
    on = max(heart, lupa)
    gc = PINK if heart >= lupa else (90, 190, 255)
    if on > 0.01:
        c.drawCircle(x, y, r * 1.75, fill(gc, 0.55 * on, 26))
    c.drawCircle(x, y + 3, r + 9, fill((120, 50, 40), 0.55, 4))
    c.drawCircle(x, y, r + 8, fill(WHITE, shader=vgrad(y - r, y + r, [(250, 250, 255), (170, 176, 210)])))
    c.drawCircle(x, y, r, fill(WHITE, shader=radial(x, y - r * 0.2, r * 1.2, [
        mix((44, 40, 92), mix(gc, WHITE, 0.25), 0.30 * on), mix((26, 22, 62), gc, 0.35 * on)])))
    if heart > 0.02:
        k = 1 + 0.10 * math.sin(TAU * t / 0.625) * heart
        q = heart_path(x, y + 2, r * 0.62 * k)
        c.drawPath(q, fill(PINK, 0.8 * heart, 9))
        c.drawPath(q, fill(mix(PINK, WHITE, 0.18), heart))
        c.drawCircle(x - r * 0.24, y - r * 0.18, r * 0.11, fill(WHITE, 0.85 * heart))
    if lupa > 0.02:
        lc = (150, 222, 255)
        for bl, w, a in ((8, 12, 0.7), (0, 8, 1.0)):
            pt = line(lc, w, a * lupa, bl)
            c.drawCircle(x - r * 0.12, y - r * 0.12, r * 0.36, pt)
            c.drawLine(x + r * 0.16, y + r * 0.16, x + r * 0.48, y + r * 0.48, pt)
    if on < 0.05:
        c.drawCircle(x, y, r * 0.16, fill((92, 90, 150)))
    c.drawPath(spline([(x - r * 0.7, y - r * 0.28), (x - r * 0.42, y - r * 0.66), (x, y - r * 0.8)],
                      False), line(WHITE, 5, 0.55))


def bot_eye(c, x, y, p, rx=35, ry=43):
    sc = clamp(1 - p["lid"])
    if p["happy"] > 0.5:
        c.drawPath(spline([(x - 30, y + 14), (x - 17, y - 9), (x, y - 17), (x + 17, y - 9),
                           (x + 30, y + 14)], False), line(INK, 11))
        return
    if p["lid"] > 0.85:                                      # closed: smooth lid with a lash line
        c.drawOval(oval(x, y, rx, ry), fill(mix(ORA_MID, ORA_LO, 0.30)))
        c.drawPath(spline([(x - rx + 3, y + 8), (x, y + 21), (x + rx - 3, y + 8)], False), line(INK, 9))
        return
    c.drawOval(oval(x, y + 3, rx + 4, ry + 4), fill(mix(ORA_LO, INK, 0.25), 0.45, 3))
    eye = skia.Path()
    eye.addOval(oval(x, y, rx, ry))
    c.save()
    c.clipPath(eye, True)
    c.drawPath(eye, fill(WHITE, shader=vgrad(y - ry, y + ry, [(226, 230, 250), WHITE, WHITE])))
    lx, ly = p["look"]
    px, py = x + lx * 13, y + ly * 15
    c.drawOval(oval(px, py, 21, 25), fill(INK))
    c.drawOval(oval(px, py + 8, 13, 11), fill((92, 66, 170), 0.75, 3))
    c.drawCircle(px + 7, py - 9, 8, fill(WHITE))
    c.drawCircle(px - 7, py + 9, 3.6, fill(WHITE, 0.85))
    if sc < 0.98:                                        # upper lid
        ly_ = y - ry + (1 - sc) * 2 * ry
        c.drawRect(skia.Rect.MakeLTRB(x - 60, y - 70, x + 60, ly_), fill(mix(ORA_MID, ORA_LO, 0.35)))
        c.drawLine(x - 60, ly_, x + 60, ly_, line(mix(ORA_LO, INK, 0.5), 5))
    c.restore()


def bot_body_path():
    r = [(0, -582), (70, -564), (122, -500), (150, -404), (170, -285), (165, -165), (110, -78)]
    pts = r + [(0, -50)] + [(-x, y) for x, y in r[:0:-1]]
    return spline(pts)


def bot_tf(c, p):
    """Canvas transform of the bot's own coordinates (the same as inside bot())."""
    c.translate(p["x"], p["y"])
    c.scale(p["s"], p["s"])
    c.translate(0, -p["hop"])
    c.rotate(p["lean"])
    c.scale(1 + p["sq"] * 0.6, 1 - p["sq"])


def bot(c, p, t, left=True):
    """left=False leaves out the screen-left wing: the caller draws it later, in front of a prop."""
    c.save()
    c.translate(p["x"], p["y"])
    c.scale(p["s"], p["s"])
    lift = p["hop"]
    c.drawOval(oval(0, 6, 165 * (1 - lift / 400), 21), fill((8, 10, 34), 0.45 * (1 - lift / 260), 9))
    c.translate(0, -lift)
    c.rotate(p["lean"])
    c.scale(1 + p["sq"] * 0.6, 1 - p["sq"])
    sw = p["sway"]
    # tail feathers
    for i, (tx, ty, cc) in enumerate(((196, -30, BLUE_LO), (172, -4, VIOLET), (134, 6, BLUE_MID))):
        c.drawPath(limb([(70, -120, 44), (130 + 6 * i, -66 + 8 * i, 46), (tx + sw * 10, ty - abs(sw) * 4, 26)]),
                   fill(mix(cc, INK, 0.12)))
    # feet
    for sx in (-1, 1):
        x = sx * 62
        leg = limb([(x, -84, 26), (x, -40, 22), (x, -16, 24)])
        c.drawPath(leg, fill((150, 156, 196)))
        toes = [limb([(x, -16, 24), (x + dx, -4, 20)]) for dx in (-30, 0, 30)]
        c.drawPath(union(*toes), fill((196, 202, 232)))
    # antenna: three feathers with glowing tips
    for i, (an, ln, cc) in enumerate(((-30, 96, BLUE_MID), (32, 92, VIOLET_LIGHT), (2, 122, MINT))):
        a = math.radians(an + sw * (13 + 5 * i) - 90)
        bx = math.sin(math.radians(an)) * 20
        m = (bx + math.cos(a) * ln * 0.55, -566 + math.sin(a) * ln * 0.55)
        a2 = a + math.radians(sw * 16 + an * 0.35)
        e = (m[0] + math.cos(a2) * ln * 0.5, m[1] + math.sin(a2) * ln * 0.5)
        fe = limb([(bx, -562, 13), (*m, 36), (*e, 15)])
        c.drawPath(fe, fill(cc))
        c.drawPath(fe, line(INK, 3, 0.18))
        c.drawPath(spline([(bx, -570), m, e], False), line(WHITE, 4, 0.45))
        c.drawCircle(*e, 15, fill(mix(cc, WHITE, 0.4), 0.55, 8))
        c.drawCircle(*e, 8.5, fill(mix(cc, WHITE, 0.65)))
    # side bolts
    for sx in (-1, 1):
        c.drawRRect(rr(sx * 146 - 18, -446, sx * 146 + 18, -388, 14), fill((150, 156, 200)))
        c.drawRRect(rr(sx * 146 - 18, -446, sx * 146 + 18, -418, 14), fill((206, 212, 240)))
    # egg body
    body = bot_body_path()
    c.drawPath(body, fill(WHITE, shader=radial(-60, -440, 470, [ORA_HI, ORA_MID, ORA_MID, ORA_LO],
                                               [0, 0.42, 0.6, 1])))
    c.save()
    c.clipPath(body, True)
    c.save()
    c.translate(-16, -14)
    c.drawPath(body, line((150, 40, 80), 30, 0.38, 14))      # shade on the right and bottom edge
    c.restore()
    c.drawPath(spline([(168, -400), (180, -270), (160, -140), (110, -70)], False),
               line(VIOLET_LIGHT, 12, 0.75, 6))              # violet rim light
    belly = spline([(0, -318), (96, -280), (118, -190), (84, -92), (0, -66), (-84, -92), (-118, -190),
                    (-96, -280)])
    c.drawPath(belly, fill(WHITE, shader=vgrad(-318, -66, [(255, 232, 186), (255, 208, 150)])))
    c.drawPath(belly, line((226, 120, 64), 4, 0.5))
    for sx, sy in ((-78, -262), (78, -262), (-78, -112), (78, -112)):
        c.drawCircle(sx, sy, 5.5, fill((214, 140, 92)))
    c.drawPath(spline([(-116, -470), (-96, -520), (-50, -552)], False), line(WHITE, 16, 0.5, 6))
    c.restore()
    lamp(c, 0, -186, 49, p["heart"], p["lupa"], t)
    # face
    lx = p["look"][0] * 10
    for sx in (-1, 1):
        c.drawOval(oval(lx + sx * 108, -372, 27, 18), fill((255, 82, 104), 0.55 * p["blush"], 7))
        bot_eye(c, lx + sx * 60, -436, p)
        by = -500 - 12 * p["brow"] * (1 if sx < 0 else 0.4)
        c.drawPath(limb([(lx + sx * 82, by + 5, 9), (lx + sx * 58, by - 7, 15), (lx + sx * 34, by + 2, 9)]),
                   fill(BLUE_LO))
    o = p["beak"]
    lowb = spline([(lx - 25, -372), (lx, -366), (lx + 25, -372), (lx + 15, -346 + 24 * o),
                   (lx, -340 + 28 * o), (lx - 15, -346 + 24 * o)])
    if o > 0.05:
        c.drawPath(spline([(lx - 27, -382), (lx + 27, -382), (lx + 17, -350 + 22 * o), (lx, -342 + 24 * o),
                           (lx - 17, -350 + 22 * o)]), fill((120, 32, 62)))
        c.drawOval(oval(lx, -352 + 18 * o, 11, 8), fill((255, 110, 130)))
        lowb = spline([(lx - 22, -356 + 18 * o), (lx, -348 + 20 * o), (lx + 22, -356 + 18 * o),
                       (lx + 12, -340 + 25 * o), (lx, -335 + 27 * o), (lx - 12, -340 + 25 * o)])
    c.drawPath(lowb, fill((206, 178, 150)))
    up = spline([(lx - 34, -386), (lx - 24, -412), (lx, -420), (lx + 24, -412), (lx + 34, -386),
                 (lx + 21, -362), (lx + 3, -338), (lx - 5, -338), (lx - 21, -362)])
    c.drawPath(up, fill((90, 40, 40), 0.35, 5))
    c.drawPath(up, fill(WHITE, shader=vgrad(-420, -338, [(255, 250, 232), (255, 226, 176), (226, 176, 124)])))
    c.drawPath(spline([(lx - 16, -400), (lx, -407), (lx + 12, -402)], False), line(WHITE, 6, 0.9))
    for sx in (-1, 1):
        c.drawCircle(lx + sx * 11, -395, 2.8, fill((150, 96, 80)))
    if left:
        wing(c, (-146, -318), p["hl"], -1, p["spread"])
    wing(c, (146, -318), p["hr"], 1, p["spread"])
    c.restore()


CLAP = 0.3125                                              # seconds per clap (two per beat, 96 bpm)


def clap_phase(t):
    """Claps since frame 0; the bot claps harder after the handle has dropped (2.2 s)."""
    if t < 2.2:
        return t / CLAP
    return 2.2 / CLAP + (t - 2.2) / CLAP * (1.3 if t < 7.6 else 1.0)


def clap_pose(t, power=1.0, **kw):
    ph = clap_phase(t) if t < 7.6 else t / CLAP
    k = 0.5 - 0.5 * math.cos(TAU * ph)                      # 0 = wings touch
    ox, oy = 232 + 16 * power, -300 - 60 * power            # open wings; the path dips on the way
    hx = (1 - k) ** 2 * 60 + 2 * k * (1 - k) * 190 + k * k * ox
    hy = (1 - k) ** 2 * -262 + 2 * k * (1 - k) * -190 + k * k * oy
    p = dict(BOT)
    p.update(hl=(-hx, hy), hr=(hx, hy), spread=0.35 + 0.4 * k,
             hop=(6 + 14 * power) * k, sq=0.035 * (1 - 2 * k), sway=0.55 * math.sin(TAU * (ph - 0.22)),
             lean=1.6 * math.sin(TAU * ph / 2), heart=1.0, beak=0.55 + 0.35 * k, brow=0.6)
    p.update(kw)
    return p


def clap_marks(c, p, t):
    ph = clap_phase(t) if t < 7.6 else t / CLAP
    u = ph % 1.0
    if u > 0.36:
        return
    a = 1 - u / 0.36
    c.save()
    c.translate(p["x"], p["y"] - p["hop"])
    c.scale(p["s"], p["s"])
    for an in (-168, -142, -38, -12):
        q = math.radians(an)
        r0, r1 = 92 + 60 * u, 118 + 110 * u
        c.drawLine(math.cos(q) * r0, -300 + math.sin(q) * r0 * 0.5,
                   math.cos(q) * r1, -300 + math.sin(q) * r1 * 0.5, line(WHITE, 8, 0.9 * a))
    c.restore()


# ================================================================ the inventor
INV = dict(x=234.0, y=1400.0, s=1.0, hop=0.0, sq=0.0, lean=0.0, hr=(250.0, -462.0), hl=(-124.0, -186.0),
           hrot=0.0, look=(0.5, -0.4), lid=0.0, happy=0.0, brow=(0.5, 0.0), smile=1.0, open=0.35,
           sway=0.0, medal=0.0, palm=1.0)
SKIN, SKIN_LO = (255, 212, 176), (236, 162, 128)
HAIR, HAIR_HI = (126, 70, 66), (176, 104, 82)


def inv_arm(c, sh, hand, side, palm=0.0):
    d = math.dist(sh, hand)
    ln = max(88, d * 0.53)
    mid = ik(*sh, *hand, ln, ln, side)
    dx, dy = hand[0] - mid[0], hand[1] - mid[1]
    q = math.hypot(dx, dy) or 1
    ux, uy = dx / q, dy / q
    cuff = (hand[0] - ux * 30, hand[1] - uy * 30)
    nodes = curve(sh, mid, cuff, (62, 58, 50))
    arm = tube(nodes)
    c.drawPath(arm, fill((120, 60, 20), 0.35, 7))
    if palm > 0.5:                                           # open palm that carries something
        h = union(limb([(hand[0] - 26, hand[1] + 4, 26), (hand[0] + 4, hand[1] + 10, 34),
                        (hand[0] + 44, hand[1] - 2, 20)]),
                  limb([(hand[0] - 20, hand[1] + 6, 24), (hand[0] - 40, hand[1] - 12, 18)]),
                  limb([(cuff[0], cuff[1], 34), (hand[0], hand[1] + 10, 38)]))
    else:
        h = union(limb([(cuff[0], cuff[1], 34), (hand[0], hand[1], 50), (hand[0] + ux * 12, hand[1] + uy * 12, 44)]),
                  limb([(hand[0], hand[1], 24), (hand[0] + ux * 8 + side * uy * 30,
                                                 hand[1] + uy * 8 - side * ux * 30, 19)]))
    c.drawPath(h, line((150, 80, 60), 3, 0.45))
    c.drawPath(h, fill(SKIN))
    c.drawPath(arm, fill(WHITE, shader=vgrad(min(sh[1], hand[1]) - 40, max(sh[1], hand[1]) + 40,
                                             [(255, 226, 110), (250, 186, 56)])))
    c.save()
    c.clipPath(arm, True)
    c.drawPath(spline([(v[0], v[1] + 23) for v in nodes], False),
               line((206, 116, 34), 16, 0.55, 7))
    c.restore()
    cu = limb([(cuff[0] - ux * 12, cuff[1] - uy * 12, 54), (cuff[0] + ux * 2, cuff[1] + uy * 2, 52)])
    c.drawPath(cu, fill((240, 164, 44)))


def draw_mouth(c, x, y, smile, op, w=30):
    if op < 0.07:
        c.drawPath(spline([(x - w, y - smile * 5), (x, y + smile * 13), (x + w, y - smile * 5)], False),
                   line(INK, 8))
        return
    k = 0.75 + 0.35 * op
    if smile > 0:
        m = spline([(x - w * k, y - 8), (x, y - 3), (x + w * k, y - 8), (x + w * 0.74 * k, y + 28 * op),
                    (x, y + 14 + 34 * op), (x - w * 0.74 * k, y + 28 * op)])
    else:
        m = skia.Path()
        m.addOval(oval(x, y + 10, 14 + 9 * op, 12 + 20 * op))
    c.drawPath(m, fill((112, 32, 52)))
    c.save()
    c.clipPath(m, True)
    if smile > 0:
        c.drawRect(skia.Rect.MakeLTRB(x - 60, y - 22, x + 60, y + 5), fill(WHITE))
    c.drawOval(oval(x, y + 20 + 34 * op, 22, 18), fill((255, 116, 126)))
    c.restore()
    c.drawPath(m, line(INK, 4, 0.7))


def inventor(c, p, t, arms=True):
    """Body and head; arms can be drawn later (inventor_arms) to go in front of a prop."""
    c.save()
    c.translate(p["x"], p["y"])
    c.scale(p["s"], p["s"])
    c.drawOval(oval(0, 6, 128, 18), fill((8, 10, 34), 0.45 * (1 - p["hop"] / 200), 9))
    inv_tf(c, p)
    # legs, shoes
    for sx in (-1, 1):
        x = sx * 44
        c.drawPath(limb([(x, -140, 70), (x + sx * 3, -80, 58), (x + sx * 4, -30, 50)]),
                   fill(WHITE, shader=vgrad(-140, -20, [(92, 104, 196), (66, 74, 156)])))
        shoe = spline([(x + sx * 4 - 32, -34), (x + sx * 4 + 26, -36), (x + sx * 18 + 34, -16),
                       (x + sx * 18 + 34, 0), (x + sx * 4 - 34, 0), (x + sx * 4 - 38, -16)])
        c.drawPath(shoe, fill((240, 244, 255)))
        c.drawRRect(rr(x + sx * 4 - 38, -9, x + sx * 18 + 38, 3, 6), fill(MINT))
    # sweater
    body = spline([(-58, -318), (0, -326), (58, -318), (98, -278), (108, -200), (104, -124), (60, -104),
                   (0, -100), (-60, -104), (-104, -124), (-108, -200), (-98, -278)])
    c.drawPath(body, fill(WHITE, shader=radial(-40, -280, 260, [(255, 234, 128), (255, 206, 72),
                                                                (240, 150, 46)])))
    c.save()
    c.clipPath(body, True)
    c.drawRect(skia.Rect.MakeLTRB(-140, -128, 140, -90), fill((236, 156, 42)))
    for x in range(-96, 110, 16):
        c.drawLine(x, -124, x, -100, line((196, 112, 34), 3, 0.5))
    for y in (-212, -190):                                   # knitted zigzag
        pts = [(x, y + (9 if i % 2 else -9)) for i, x in enumerate(range(-126, 130, 18))]
        q = skia.Path().moveTo(*pts[0])
        for w in pts[1:]:
            q.lineTo(*w)
        c.drawPath(q, line((255, 246, 214) if y == -212 else (236, 140, 60), 6, 0.85))
    c.drawPath(spline([(100, -280), (112, -200), (104, -110)], False), line(VIOLET_LIGHT, 12, 0.6, 6))
    c.restore()
    if p["medal"] > 0:
        medal(c, 0, -222, p["medal"], p["sway"] * 5)
    # head
    c.save()
    c.translate(0, -322)
    c.rotate(p["hrot"])
    c.translate(0, 322)
    c.drawPath(limb([(0, -334, 58), (0, -312, 62)]), fill(SKIN_LO))
    c.drawPath(limb([(-46, -314, 26), (0, -304, 32), (46, -314, 26)]), fill((240, 164, 44)))
    lx, ly = p["look"][0] * 13, p["look"][1] * 9
    sw = p["sway"]
    hy = -424
    # back hair: spiky, moves a little later than the head
    spikes = [(196, 128), (214, 166), (226, 130), (243, 182), (256, 136), (272, 192), (286, 136),
              (300, 180), (315, 130), (329, 160), (346, 124)]
    hp = skia.Path()
    pts = []
    for i, (a, r) in enumerate(spikes):
        q = math.radians(a + (sw * 6 if i % 2 else 0))
        pts.append((math.cos(q) * r, hy + math.sin(q) * r * 0.98))
    hp.moveTo(-112, hy + 42)
    for i, q in enumerate(pts):
        if i % 2:
            b = pts[i - 1]
            hp.quadTo((b[0] + q[0]) / 2 + (6 if q[0] > 0 else -14), (b[1] + q[1]) / 2, *q)
        else:
            hp.lineTo(*q) if i else hp.lineTo(*q)
    hp.lineTo(112, hy + 42)
    hp.close()
    c.drawPath(hp, line(HAIR, 14))
    c.drawPath(hp, fill(HAIR))
    for sx in (-1, 1):
        c.drawCircle(sx * 104 - lx * 0.4, hy + 14, 24, fill(SKIN_LO))
        c.drawCircle(sx * 104 - lx * 0.4, hy + 12, 21, fill(SKIN))
        c.drawCircle(sx * 104 - lx * 0.4, hy + 14, 10, fill(SKIN_LO, 0.8))
    head = spline([(0, hy - 104), (72, hy - 80), (106, hy - 8), (90, hy + 62), (40, hy + 98), (0, hy + 104),
                   (-40, hy + 98), (-90, hy + 62), (-106, hy - 8), (-72, hy - 80)])
    c.drawPath(head, fill(WHITE, shader=radial(-34, hy - 30, 190, [(255, 230, 202), SKIN, (246, 178, 142)])))
    c.save()
    c.clipPath(head, True)
    c.drawPath(spline([(100, hy - 60), (110, hy + 10), (86, hy + 72), (40, hy + 104)], False),
               line(VIOLET_LIGHT, 10, 0.45, 6))
    # fringe: three untidy locks
    fr = skia.Path()
    fr.moveTo(-130, hy - 10)
    fr.quadTo(-88, hy - 22, -84 + lx * 0.6, hy - 44)
    fr.quadTo(-62, hy - 34, -48 + lx * 0.6, hy - 60)
    fr.quadTo(-20, hy - 40, 8 + lx * 0.6, hy - 64)
    fr.quadTo(36, hy - 46, 58 + lx * 0.6, hy - 56)
    fr.quadTo(80, hy - 30, 130, hy - 4)
    fr.lineTo(130, hy - 150)
    fr.lineTo(-130, hy - 150)
    fr.close()
    c.drawPath(fr, fill((150, 70, 60), 0.35, 7))
    c.drawPath(fr, fill(WHITE, shader=vgrad(hy - 130, hy - 30, [HAIR_HI, HAIR])))
    c.restore()
    for a, b, d in (((-70, -92), (-40, -118), (-4, -122)), ((24, -124), (54, -112), (76, -90))):
        c.drawPath(spline([(q[0], hy + q[1]) for q in (a, b, d)], False), line(HAIR_HI, 8, 0.8, 2))
    # pencil behind the ear
    c.save()
    c.translate(-104, hy - 26)
    c.rotate(-62)
    c.drawRRect(rr(-46, -8, 34, 8, 3), fill(MINT))
    c.drawPath(poly([(34, -8), (56, 0), (34, 8)]), fill((255, 226, 186)))
    c.drawPath(poly([(48, -3), (57, 0), (48, 3)]), fill(INK))
    c.drawRRect(rr(-58, -8, -44, 8, 4), fill(PINK))
    c.restore()
    # face
    for sx in (-1, 1):
        c.drawOval(oval(lx + sx * 66, hy + 40 + ly, 21, 14), fill((255, 104, 104), 0.42, 6))
        x, y = lx + sx * 42, hy + 6 + ly
        if p["happy"] > 0.5:
            c.drawPath(spline([(x - 16, y + 7), (x, y - 9), (x + 16, y + 7)], False), line(INK, 8))
        else:
            k = max(0.10, 1 - p["lid"])
            c.drawOval(oval(x, y, 11.5, 14.5 * k), fill(INK))
            if k > 0.5:
                c.drawCircle(x + 4, y - 6, 4.2, fill(WHITE))
        bu, bt = p["brow"]
        c.drawPath(spline([(x - 18, y - 32 - 12 * bu - sx * 9 * bt), (x, y - 39 - 12 * bu),
                           (x + 18, y - 32 - 12 * bu + sx * 9 * bt)], False), line(HAIR, 9))
    c.drawPath(spline([(lx * 1.3 - 7, hy + 26 + ly), (lx * 1.3 + 2, hy + 31 + ly), (lx * 1.3 + 9, hy + 25 + ly)],
                      False), line(SKIN_LO, 6))
    draw_mouth(c, lx, hy + 56 + ly, p["smile"], p["open"])
    c.restore()
    c.restore()
    if arms:
        inventor_arms(c, p)


def inv_tf(c, p):
    c.translate(0, -p["hop"])
    c.rotate(p["lean"])
    c.scale(1 + p["sq"] * 0.6, 1 - p["sq"])


def inventor_arms(c, p, which="lr"):
    c.save()
    c.translate(p["x"], p["y"])
    c.scale(p["s"], p["s"])
    inv_tf(c, p)
    if "l" in which:
        inv_arm(c, (-84, -280), p["hl"], -1 if p["hl"][1] > -300 else 1)
    if "r" in which:
        inv_arm(c, (84, -280), p["hr"], -1 if p["hr"][1] < -300 else 1, p["palm"])
    c.restore()


def hand_world(p, which="hr"):
    x, y = p[which]
    x, y = x * (1 + p["sq"] * 0.6), y * (1 - p["sq"])
    a = math.radians(p["lean"])
    return (p["x"] + p["s"] * (x * math.cos(a) - y * math.sin(a)),
            p["y"] + p["s"] * (x * math.sin(a) + y * math.cos(a) - p["hop"]))


def medal(c, x, y, k, rot=0.0):
    c.save()
    c.translate(x, y - 74)
    c.rotate(rot)
    c.scale(k, k)
    c.drawPath(poly([(-42, -8), (-22, -14), (8, 50), (-10, 52)]), fill(VIOLET))
    c.drawPath(poly([(42, -8), (22, -14), (-8, 50), (10, 52)]), fill(VIOLET_LIGHT))
    c.drawCircle(0, 80, 40, fill((130, 70, 10), 0.4, 6))
    c.drawCircle(0, 76, 38, fill(WHITE, shader=vgrad(38, 114, [(255, 240, 150), (246, 178, 40)])))
    c.drawCircle(0, 76, 29, line((200, 124, 20), 4, 0.8))
    st = []
    for i in range(10):
        r = 20 if i % 2 == 0 else 9
        a = TAU * i / 10 - math.pi / 2
        st.append((math.cos(a) * r, 76 + math.sin(a) * r))
    c.drawPath(poly(st, 3), fill(WHITE))
    c.restore()


def idle_inv(t, **kw):
    """Proud pose with the teapot on one palm; periodic (1.25 s and 2.5 s), so t may be negative."""
    b = math.sin(TAU * t / 1.25)
    p = dict(INV)
    p.update(hr=(272 + 3 * b, -468 - 7 * b), hop=0.0, sq=0.012 * b, lean=0.6 * math.sin(TAU * t / 2.5),
             hrot=-3 + 2 * math.sin(TAU * t / 2.5 + 0.6), sway=0.5 * math.sin(TAU * t / 1.25 - 0.8),
             hl=(-126 + 2 * b, -186))
    p.update(kw)
    return p


# ================================================================ ice teapot
BODY = [(-64, -230), (64, -230), (130, -188), (158, -112), (134, -36), (88, 0), (-88, 0), (-134, -36),
        (-158, -112), (-130, -188)]
INNER = [(-56, -176), (56, -176), (92, -108), (62, -40), (-62, -40), (-92, -108)]
HANDLE_N = [(-122, -178, 36), (-196, -206, 35), (-244, -138, 37), (-210, -72, 34), (-136, -56, 36)]
SPOUT_N = [(126, -84, 78), (178, -100, 58), (208, -158, 44), (238, -216, 40)]
LID = [(-80, -224), (80, -224), (62, -258), (24, -280), (-24, -280), (-62, -258)]


def ice(c, path, y0, y1, a=1.0, glow=True):
    """One translucent block of ice."""
    if glow:
        c.drawPath(path, line((120, 210, 255), 16, 0.45 * a, 14))
    c.drawPath(path, fill(WHITE, 0.74 * a, shader=vgrad(y0, y1, [(236, 251, 255), (164, 220, 255),
                                                                 (92, 168, 244), (150, 214, 255)])))
    c.save()
    c.clipPath(path, True)
    c.drawPath(path, line(WHITE, 18, 0.70 * a, 6))
    c.save()
    c.translate(-7, -9)
    c.drawPath(path, line((50, 96, 200), 14, 0.40 * a, 6))
    c.restore()
    c.restore()
    c.drawPath(path, line((238, 252, 255), 4.5, 0.95 * a))


def frost_dots(c, path, seed, box, n, a=1.0):
    c.save()
    c.clipPath(path, True)
    for i in range(n):
        u, v, r, q, *_ = rnd("frost" + seed, i)
        x, y = box[0] + u * (box[2] - box[0]), box[1] + v * v * (box[3] - box[1])
        c.drawCircle(x, y, 1.6 + 3.2 * r, fill(WHITE, (0.35 + 0.5 * q) * a))
    c.restore()


def snow_cap(c, pts, depth, seed, a=1.0):
    """Rime along an edge: bumpy white band that follows pts (left to right)."""
    n = 14
    top, bot = [], []
    seg = [math.dist(p, q) for p, q in zip(pts, pts[1:])]
    tot = sum(seg)
    for i in range(n + 1):
        d, j = tot * i / n, 0
        while j < len(seg) - 1 and d > seg[j]:
            d -= seg[j]
            j += 1
        u = d / seg[j]
        x = pts[j][0] + (pts[j + 1][0] - pts[j][0]) * u
        y = pts[j][1] + (pts[j + 1][1] - pts[j][1]) * u
        e = math.sin(math.pi * i / n) ** 0.5
        top.append((x, y - 7 * e))
        bot.append((x, y + depth * e * (0.35 + 0.9 * rnd("cap" + seed, i)[1])))
    c.drawPath(spline(top + bot[::-1]), fill(WHITE, 0.92 * a))


def icicle(c, x, y, w, ln, a=1.0):
    p = skia.Path().moveTo(x - w / 2, y - 3).lineTo(x + w / 2, y - 3)
    p.quadTo(x + w * 0.22, y + ln * 0.5, x, y + ln)
    p.quadTo(x - w * 0.22, y + ln * 0.5, x - w / 2, y - 3)
    p.close()
    c.drawPath(p, fill(WHITE, 0.92 * a, shader=vgrad(y, y + ln, [(232, 250, 255), (130, 204, 255)])))
    c.drawLine(x - w * 0.16, y, x - w * 0.04, y + ln * 0.55, line(WHITE, 2.5, 0.9 * a))


def teapot_handle(c, a=1.0):
    h = limb(HANDLE_N)
    ice(c, h, -220, -40, a)
    for q in ([(-186, -214), (-224, -196), (-246, -160)], [(-220, -104), (-196, -76), (-160, -66)]):
        c.drawPath(spline(q, False), line(WHITE, 7, 0.9 * a))
    frost_dots(c, h, "h", (-262, -224, -120, -40), 40, a)
    icicle(c, -206, -58, 16, 34, a)


def teapot_spout(c, a=1.0):
    s = limb(SPOUT_N)
    ice(c, s, -236, -40, a)
    c.drawPath(spline([(150, -106), (184, -132), (210, -190)], False), line(WHITE, 8, 0.85 * a))
    c.drawOval(oval(240, -222, 21, 10), fill((52, 104, 196), 0.85 * a))
    c.drawOval(oval(240, -222, 21, 10), line(WHITE, 4, a))
    frost_dots(c, s, "s", (130, -240, 262, -40), 40, a)
    icicle(c, 184, -72, 17, 38, a)
    icicle(c, 208, -112, 13, 26, a)


def stump(c, x, y, r, a=1.0):
    pts = []
    for i in range(9):
        q = r * (1.0 if i % 2 else 0.62)
        an = TAU * i / 9
        pts.append((x + math.cos(an) * q * 0.7, y + math.sin(an) * q))
    c.drawPath(poly(pts), fill(WHITE, 0.95 * a))
    c.drawPath(poly(pts), line((110, 180, 250), 3, a))


def teapot_lid(c, a=1.0):
    p = poly(LID, 10)
    ice(c, p, -284, -220, a)
    c.drawPath(poly([(-24, -280), (24, -280), (14, -226), (-14, -226)]), fill(WHITE, 0.30 * a))
    kn = poly([(-22, -298), (-10, -322), (12, -322), (24, -298), (12, -278), (-12, -278)], 5)
    ice(c, kn, -324, -276, a)
    c.drawPath(poly([(-10, -318), (2, -318), (-6, -296), (-16, -298)]), fill(WHITE, 0.85 * a))
    snow_cap(c, [(-70, -248), (-26, -277), (26, -277), (70, -248)], 15, "lid", a)


def teapot(c, t, handle=True, spout=True, m=0.0, lid=(0.0, 0.0, 0.0), tea=0.0, a=1.0, sparkle=1.0):
    """Origin at the middle of the base.  m = 0 frozen .. 1 melted flat, tea = level 0..1."""
    hk = max(0.03, (1 - m) ** 1.15)

    def P(x, y):
        low = 1 + y / 330                                    # the lower part spreads more
        return x * (1 + m * (0.10 + 0.42 * low)), y * hk
    body = poly([P(*q) for q in BODY], 12 + 46 * m)
    if m > 0.02:                                             # handle and spout sink with the body
        c.save()
        c.scale(1 + 0.16 * m, hk)
    if handle:
        teapot_handle(c, a * clamp(1.5 - 1.7 * m))
    if spout:
        teapot_spout(c, a * clamp(1.5 - 1.7 * m))
    if m > 0.02:
        c.restore()
    c.drawPath(body, line((120, 210, 255), 26, 0.40 * a, 22))
    ice(c, body, -232 * hk, 4, a, False)
    c.save()
    c.clipPath(body, True)
    if tea > 0.01:
        lv = -196 * tea * hk
        wv = [(x, lv + 5 * math.sin(x * 0.045 + t * 9)) for x in range(-240, 241, 24)]
        c.drawPath(poly(wv + [(240, 20), (-240, 20)]), fill(TEA, 0.86 * a))
        c.drawPath(spline(wv, False), line((255, 196, 110), 6, 0.8 * a))
    # facets
    fa = a * (1 - 0.8 * m)
    o, q = [P(*v) for v in BODY], [P(*v) for v in INNER]
    faces = [([o[0], o[1], q[1], q[0]], WHITE, 0.55), ([o[1], o[2], q[1]], WHITE, 0.16),
             ([o[2], o[3], q[2], q[1]], (58, 120, 224), 0.30), ([o[3], o[4], q[3], q[2]], (44, 92, 206), 0.42),
             ([o[4], o[5], q[3]], (44, 92, 206), 0.28), ([o[5], o[6], q[4], q[3]], (60, 120, 226), 0.40),
             ([o[6], o[7], q[4]], WHITE, 0.14), ([o[7], o[8], q[5], q[4]], (80, 150, 240), 0.22),
             ([o[8], o[9], q[0], q[5]], WHITE, 0.34), ([o[9], o[0], q[0]], WHITE, 0.52)]
    for pts, cc, k in faces:
        c.drawPath(poly(pts), fill(cc, k * fa))
    c.drawPath(poly(q), line(WHITE, 3, 0.70 * fa))
    for i, j in ((0, 0), (1, 1), (2, 1), (3, 2), (4, 3), (5, 3), (6, 4), (7, 4), (8, 5), (9, 0)):
        c.drawLine(*o[i], *q[j], line(WHITE, 2.5, 0.55 * fa))
    # trapped air bubbles and a fine crack
    for i in range(15):
        u, v, r, s, *_ = rnd("air", i)
        x, y = P(-104 + 208 * u, -34 - 150 * v)
        rad = (3 + 8 * r * r) * (1 - 0.6 * m)
        c.drawCircle(x, y, rad, fill(WHITE, 0.22 * a))
        c.drawCircle(x, y, rad, line(WHITE, 2.2, 0.85 * a))
        c.drawCircle(x - rad * 0.3, y - rad * 0.35, rad * 0.25, fill(WHITE, a))
    c.drawPath(skia.Path().moveTo(*P(98, -176)).lineTo(*P(76, -146)).lineTo(*P(88, -122)).lineTo(*P(66, -92)),
               line(WHITE, 3, 0.75 * fa))
    c.drawLine(*P(76, -146), *P(58, -142), line(WHITE, 2.5, 0.7 * fa))
    # two hard window reflections
    c.drawPath(poly([P(-108, -168), P(-84, -180), P(-100, -84), P(-122, -96)], 6), fill(WHITE, 0.88 * a))
    c.drawPath(poly([P(-74, -184), P(-64, -188), P(-78, -92), P(-88, -90)], 4), fill(WHITE, 0.65 * a))
    c.restore()
    frost_dots(c, body, "b", (-150, -232 * hk, 150, 0), 70, a * (1 - m))
    if m < 0.6:
        snow_cap(c, [P(-140, -164), P(-126, -192), P(-70, -230)], 20, "l", a * (1 - m * 1.6))
        snow_cap(c, [P(70, -230), P(126, -192), P(148, -150)], 18, "r", a * (1 - m * 1.6))
        for x, w, ln in ((-108, 18, 30), (-88, 15, 20), (92, 16, 24), (112, 19, 36)):
            icicle(c, P(x, 0)[0], -14 * hk, w * (1 - m), ln * (1 - m), a)
    if not handle and m < 0.02:
        stump(c, -128, -178, 24, a)
        stump(c, -140, -58, 24, a)
    if not spout and m < 0.02:
        stump(c, 142, -92, 38, a)
    if lid is not None:
        c.save()
        c.translate(lid[0], -230 * hk + 230 + lid[1])
        c.rotate(lid[2], 0, -230)
        teapot_lid(c, a)
        c.restore()
    for i, (x, y, r) in enumerate(((-112, -204, 30), (118, -128, 22), (-28, -290, 20), (40, -60, 18))):
        k = max(0, math.sin(TAU * (t / 1.25 + i * 0.27))) ** 3
        star4(c, *P(x, y), r * (0.35 + 0.65 * k), sparkle * a * (0.25 + 0.75 * k) * (1 - m))


def mist(c, x, y, t, a=1.0, s=1.0):
    """Cold air that sinks from the ice (period 2.5 s)."""
    for i in range(7):
        u = (t / 2.5 + i / 7) % 1.0
        q = rnd("mist", i)
        px = x + (q[0] - 0.5) * 300 * s + 26 * math.sin(TAU * (u + q[1]))
        c.drawCircle(px, y - 40 * s + 190 * u * s, (30 + 34 * u) * s,
                     fill((206, 232, 255), 0.15 * a * math.sin(math.pi * u), 16))


def puddle(c, x, y, r, t, a=1.0, tint=0.0):
    if r < 4:
        return
    pts = []
    for i in range(12):
        q = TAU * i / 12
        k = 0.86 + 0.24 * rnd("pud", i)[0]
        pts.append((x + math.cos(q) * r * k, y + math.sin(q) * r * 0.15 * k))
    p = spline(pts)
    cc = mix((132, 206, 255), (238, 166, 88), tint)
    c.drawPath(p, fill(cc, 0.35 * a, 12))
    c.drawPath(p, fill(WHITE, 0.80 * a, shader=vgrad(y - r * 0.15, y + r * 0.15, [mix(cc, WHITE, 0.45), cc,
                                                                                  mix(cc, (40, 90, 200), 0.35)])))
    c.drawPath(p, line(mix(cc, WHITE, 0.65), 3.5, 0.85 * a))
    c.drawPath(spline([(x - r * 0.58, y - r * 0.01), (x - r * 0.34, y - r * 0.068), (x - r * 0.05, y - r * 0.082)],
                      False), line(WHITE, 6, 0.8 * a))
    c.drawOval(oval(x + r * 0.45, y + r * 0.03, r * 0.13, r * 0.018), fill(WHITE, 0.6 * a))


def drop_shape(c, x, y, r, a=1.0, stretch=1.0, color=(150, 216, 255), rim=0.6):
    p = skia.Path().moveTo(x, y - r * 2.1 * stretch)
    p.cubicTo(x + r * 0.5, y - r, x + r, y - r * 0.5, x + r, y)
    p.arcTo(oval(x, y, r, r), 0, 180, False)
    p.cubicTo(x - r, y - r * 0.5, x - r * 0.5, y - r, x, y - r * 2.1 * stretch)
    p.close()
    c.drawPath(p, fill(color, 0.95 * a))
    c.drawPath(p, line(mix(color, WHITE, rim), 2.5, 0.8 * a))
    c.drawCircle(x - r * 0.3, y - r * 0.05, r * 0.26, fill(mix(color, WHITE, min(1, rim * 1.7)), a))


DRIPS = ((-0.62, 0.30, 11), (0.70, 0.72, 13), (0.08, 0.02, 10))     # x (of 100 px), phase, radius


def drips(c, t, x, y0, y1, a=1.0, since=-99.0, period=1.25, color=(150, 216, 255), wide=130.0):
    """Hang, fall, splash; periodic, a drop only shows if it started after `since`."""
    for dx, ph, r in DRIPS:
        n = t / period + ph
        u = n - math.floor(n)
        if t - u * period < since:
            continue
        X = x + dx * wide
        g = 3300.0
        hang = 0.55
        s = u * period - hang
        if s < 0:
            k = e_inout(u * period / hang)
            drop_shape(c, X, y0 + 8 + r * k, r * k, a, 1.0, color)
            continue
        y = y0 + 8 + r + g * s * s / 2
        if y < y1:
            drop_shape(c, X, y, r, a, 1.0 + min(0.8, s * 2.6), color)
            continue
        v = (s - math.sqrt(2 * (y1 - y0 - 8 - r) / g)) / 0.38
        if v < 1:
            c.drawOval(oval(X, y1, 14 + 54 * v, 3 + 8 * v), line(WHITE, 3.5, 0.8 * (1 - v) * a))
            for j in range(4):
                an = -math.pi * (0.2 + 0.2 * j)
                q = 52 * v
                c.drawCircle(X + math.cos(an) * q, y1 + math.sin(an) * q * 1.3 + 74 * v * v, 5.5 * (1 - v) + 1,
                             fill(mix(color, WHITE, 0.4), a))


def confetti(c, t, t0, x, y, seed, n=46, spread=1.0, floor=1436):
    """Burst at t0 from (x, y): quick out, then slow fluttering fall."""
    s = t - t0
    if s <= 0 or s > 4.6:
        return
    for i in range(n):
        a, b, d, e, f, g = rnd("conf" + seed, i)
        an = -math.pi * (0.10 + 0.80 * a)
        v = (700 + 1500 * b) * spread
        k = 3.4
        e1 = (1 - math.exp(-k * s)) / k
        px = x + math.cos(an) * v * e1 + 24 * math.sin(TAU * (s * (0.5 + 0.5 * d) + e)) * min(1, s)
        py = y + math.sin(an) * v * e1 * 1.05 + (150 + 130 * f) * max(0, s - 0.12) ** 1.15
        if py > floor + 60 * g:
            continue
        fl = math.cos(TAU * (s * (1.1 + d) + e))
        c.save()
        c.translate(px, py)
        c.rotate(360 * (e + s * (0.4 + 0.5 * f) * (1 if a > 0.5 else -1)))
        w, h = 11 + 7 * d, 18 + 10 * e
        cc = CONF[i % 5]
        if i % 3 == 0:
            c.drawOval(oval(0, 0, w * 0.7, w * 0.7 * max(0.2, abs(fl))), fill(cc))
        else:
            c.drawRRect(rr(-w / 2, -h / 2 * max(0.15, abs(fl)), w / 2, h / 2 * max(0.15, abs(fl)), 3),
                        fill(cc if fl > 0 else mix(cc, INK, 0.3)))
        c.restore()


# ================================================================ world and camera
HORIZON = 1312


def gear(c, x, y, r, n, rot, cc):
    p = skia.Path()
    for i in range(n * 4):
        q = r if i % 4 in (1, 2) else r * 0.82
        an = TAU * (i - 0.5) / (n * 4) + rot
        (p.lineTo if i else p.moveTo)(x + math.cos(an) * q, y + math.sin(an) * q)
    p.close()
    hole = skia.Path()
    hole.addCircle(x, y, r * 0.42)
    c.drawPath(skia.Op(p, hole, skia.PathOp.kDifference_PathOp), fill(cc))


def cam(c, z=1.0, gy=1400.0, fx=540.0, sx=540.0):
    """Zoom around the ground point (fx, 1400), shown at (sx, gy)."""
    c.translate(sx, gy)
    c.scale(z, z)
    c.translate(-fx, -1400)


def world(c, t):
    """Night workshop; call inside the camera transform (the sky is drawn before it)."""
    c.drawCircle(520, 900, 420, fill(VIOLET, 0.20, 60))
    c.drawCircle(520, 900, 338, fill(WHITE, 0.60, shader=vgrad(560, 1240, [
        (104, 78, 206), (62, 52, 150), (34, 34, 100)])))
    c.drawCircle(520, 900, 338, line(VIOLET_LIGHT, 5, 0.22))
    w = TAU * t / 25.0
    gear(c, 60, 1010, 150, 12, w * 2, (28, 34, 86))
    gear(c, -40, 800, 96, 9, -w * 3 + 0.2, (24, 29, 76))
    gear(c, 1046, 720, 118, 10, -w * 2, (26, 31, 80))
    gear(c, 1100, 930, 128, 11, w * 2 + 0.3, (28, 34, 86))
    c.drawRect(skia.Rect.MakeLTRB(-300, HORIZON, W + 300, H + 400),
               fill(WHITE, shader=vgrad(HORIZON, H, [(62, 62, 150), (42, 44, 114), (22, 26, 70), (14, 18, 48)])))
    c.drawRect(skia.Rect.MakeLTRB(-300, HORIZON, W + 300, HORIZON + 5), fill(MINT, 0.45))
    c.drawOval(oval(520, 1410, 520, 74), fill(VIOLET_LIGHT, 0.20, 26))
    for i in range(9):                                       # floor boards
        x = 540 + (i - 4) * 150
        c.drawLine(x, HORIZON + 6, 540 + (x - 540) * 2.1, H, line((20, 24, 70), 3, 0.35))


def chrome(c, misol=False):
    O.DARS = DARS
    im, x, y = O.chrome_img()
    c.drawImage(im, x, y)
    if misol:
        c.drawRRect(rr(332, 266, 460, 320, 27), fill(YELLOW))
        txt(c, "Misol", 396, 293, 30, NAVY_TOP, "bold")


def bubble(c, lines, box, tip, color, tcolor, size, k=1.0, root=0.3):
    """Speech bubble; tip = point of the tail, root = where along the bottom edge the tail starts."""
    x0, y0, x1, y1 = box
    bx = x0 + (x1 - x0) * root
    c.save()
    c.translate(bx, y1)
    c.scale(k, k)
    c.translate(-bx, -y1)
    p = skia.Path()
    p.addRRect(rr(x0, y0, x1, y1, 44))
    tail = skia.Path().moveTo(bx - 28, y1 - 12)
    tail.quadTo(bx - 14, (y1 + tip[1]) / 2, *tip)
    tail.quadTo(bx + 24, (y1 + tip[1]) / 2, bx + 34, y1 - 12)
    tail.close()
    p = union(p, tail)
    c.save()
    c.translate(0, 10)
    c.drawPath(p, fill((4, 6, 24), 0.5, 14))
    c.restore()
    c.drawPath(p, fill(color))
    n = len(lines)
    lh = size * 1.22
    for i, s in enumerate(lines):
        txt(c, s, (x0 + x1) / 2, (y0 + y1) / 2 + (i - (n - 1) / 2) * lh, size, tcolor, "extrabold")
    c.restore()


def typing(c, box, tip, color, t, t0):
    k = pop(t, t0, 0.22)
    bubble(c, [], box, tip, color, WHITE, 10, k, 0.62)
    if k > 0.6:
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        for i in range(3):
            u = max(0, math.sin(TAU * (t - t0) / 0.6 - i * 0.9))
            c.drawCircle(cx + (i - 1) * 46, cy - 11 * u, 13, fill(WHITE, 0.6 + 0.4 * u))


# ================================================================ "!" and "?" as an object
BANG = [(0, -600, 128), (0, -550, 126), (0, -500, 120), (0, -440, 112), (0, -380, 102), (0, -320, 92),
        (0, -262, 82), (0, -205, 74)]
QUES = [(-129, -447, 92), (-100, -549, 97), (-5, -595, 99), (94, -555, 98), (130, -460, 97), (89, -370, 95),
        (12, -292, 90), (0, -203, 84)]


def dense(nodes, n=24):
    """Catmull-Rom resampling, so that the outline of a strongly bent stroke stays round."""
    q = np.array(nodes, float)
    out = []
    for u in np.linspace(0, len(q) - 1, n):
        i = min(int(u), len(q) - 2)
        f = u - i
        a, b = q[max(i - 1, 0)], q[min(i + 2, len(q) - 1)]
        out.append(tuple(float(v) for v in 0.5 * (2 * q[i] + (q[i + 1] - a) * f
                   + (2 * a - 5 * q[i] + 4 * q[i + 1] - b) * f * f + (3 * q[i] - a - 3 * q[i + 1] + b) * f ** 3)))
    return out


def mark(c, k, color, wob=0.0, glow=0.5):
    """k = 0 exclamation mark .. 1 question mark; origin at the bottom of the dot, 660 px tall."""
    nodes = []
    for i, (a, b) in enumerate(zip(BANG, QUES)):
        q = clamp(k * 1.5 - 0.5 * i / 7 * (1 - k))          # the top end leads the bend
        arc = math.sin(math.pi * clamp(k)) * 40 * (1 - i / 7)
        nodes.append((a[0] + (b[0] - a[0]) * q + wob * (1 - i / 7) * 22, a[1] + (b[1] - a[1]) * q + arc * 0.4,
                      a[2] + (b[2] - a[2]) * q))
    st = limb(dense(nodes))
    dot = skia.Path()
    dot.addCircle(0, -58, 58)
    dk = mix(color, INK, 0.45)
    if glow:
        c.drawPath(union(st, dot), line(color, 40, 0.5 * glow, 28))
    for d in (22, 11):                                       # chunky side
        c.save()
        c.translate(d, d * 0.8)
        c.drawPath(st, fill(dk))
        c.drawPath(dot, fill(dk))
        c.restore()
    g = vgrad(-660, 0, [mix(color, WHITE, 0.35), color, mix(color, INK, 0.12)])
    for q in (st, dot):
        c.drawPath(q, fill(WHITE, shader=g))
        c.save()
        c.clipPath(q, True)
        c.save()
        c.translate(12, 12)
        c.drawPath(q, line(WHITE, 18, 0.55, 6))
        c.restore()
        c.restore()
    c.drawOval(oval(-20, -80, 15, 10), fill(WHITE, 0.8))
    return nodes


def mark_at(c, x, y, s, k, color, rot=0.0, sq=0.0, wob=0.0, glow=0.5, pivot=0.0):
    c.save()
    c.translate(x, y - pivot * s)
    c.rotate(rot)
    c.translate(0, pivot * s)
    c.scale(s * (1 + sq * 0.6), s * (1 - sq))
    n = mark(c, k, color, wob, glow)
    c.restore()
    return n


# ================================================================ scene 1
POTS = 0.92
T_HANDLE, T_SPOUT = 2.2, 6.8


def pot_xy(p):
    x, y = hand_world(p)
    return x + 6, y - 12


def broken_piece(c, t, t0, px, py, which, gy=1392):
    """Handle (or spout) falls off, spins and bursts into ice cubes on the floor."""
    s = t - t0
    if s < 0 or s > 1.6:
        return
    cx, cy = (-196, -130) if which == "handle" else (196, -140)
    side = -1 if which == "handle" else 1
    y0 = py + cy * POTS
    tf = math.sqrt(2 * (gy - 50 - y0) / 2600)
    x = px + cx * POTS + side * 34 * min(s, tf)
    if s < tf:
        c.save()
        c.translate(x, y0 + 1300 * s * s)
        c.rotate(side * 150 * s / tf)
        c.scale(POTS, POTS)
        c.translate(-cx, -cy)
        (teapot_handle if which == "handle" else teapot_spout)(c)
        c.restore()
        return
    v = s - tf
    for i in range(9):
        a, b, d, e, *_ = rnd("shard" + which, i)
        q = min(v, 0.62)
        X = x + (a - 0.5) * 560 * q
        Y = gy + 6 - (520 + 420 * b) * q + 2100 * q * q * (0.62 + 0.3 * b)
        Y = min(Y, gy + 14 + 18 * d)
        r = (13 + 15 * e) * (1 - clamp((v - 0.5) / 0.6))
        c.save()
        c.translate(X, Y - r * 0.4)
        c.rotate(360 * a + 400 * q * (d - 0.5))
        ice(c, poly([(-r, -r * 0.8), (r * 0.8, -r), (r, r * 0.8), (-r * 0.8, r)], r * 0.25), -r, r, 1, False)
        c.drawLine(-r * 0.5, -r * 0.4, r * 0.1, -r * 0.5, line(WHITE, 4, 0.9))
        c.restore()
    if v < 0.4:
        c.drawOval(oval(x, gy, 40 + 220 * v, 8 + 30 * v), line(WHITE, 5, 1 - v / 0.4))


def pot_burst(c, s, x, gy=1400):
    """The fallen teapot breaks up: cubes start inside its outline, water crowns up from the puddle."""
    for i in range(14):
        a, b, d, *_ = rnd("splash", i)
        an = -math.pi * (0.08 + 0.84 * (i + 0.5) / 14)
        v = 520 + 460 * a
        X = x + math.cos(an) * (120 + v * s)
        Y = gy + math.sin(an) * (20 + v * 1.5 * s) + 2900 * s * s
        if Y < gy + 24:
            drop_shape(c, X, Y, 8 + 8 * b, 0.95, 1.0 + 0.5 * d)
    for i in range(15):
        a, b, d, e, f, *_ = rnd("cube", i)
        row = i // 5                                         # the upper ones keep falling, the lower ones jump out
        x0, y0 = (i % 5 - 2) * (54 - 9 * row) + 44 * (a - 0.5), -30 - 60 * row - 34 * f
        X = x + x0 * (1 + (7.5 - 2 * row) * s)
        Y = min(gy + y0 + (650 * row - 420 + 300 * (b - 0.5)) * s + 2600 * s * s, gy + 4 + 22 * d)
        r = 17 + 17 * e
        c.save()
        c.translate(X, Y - r * 0.4)
        c.rotate(360 * a + 700 * s * (d - 0.5))
        ice(c, poly([(-r, -r * 0.8), (r * 0.8, -r), (r, r * 0.8), (-r * 0.8, r)], r * 0.25), -r, r, 1, False)
        c.drawLine(-r * 0.5, -r * 0.4, r * 0.1, -r * 0.5, line(WHITE, 4, 0.9))
        c.restore()


def crack_flash(c, t, t0, x, y):
    s = t - t0
    if not 0 <= s < 0.3:
        return
    for i in range(9):
        an = TAU * i / 9 + 0.2
        r = 30 + 260 * s
        c.drawLine(x + math.cos(an) * r, y + math.sin(an) * r, x + math.cos(an) * (r + 34), y + math.sin(an) * (r + 34),
                   line(WHITE, 7, 1 - s / 0.3))


def cast1_poses(t):
    ip = idle_inv(t)
    if t > T_HANDLE:                                         # notices nothing, only a small jolt
        ip["hrot"] += 4 * decay(t, T_HANDLE, 7, 26)
    ip["lid"] = blinker(t, (0.9, 2.62, 4.6, 6.35))
    bp = clap_pose(t, 1.0 if t < T_HANDLE else 1.7)
    if 1.05 < t < 2.0:                                       # throws confetti with both wings
        k = ramp(t, 1.05, 1.18) * (1 - ramp(t, 1.72, 1.98))
        w = 1 - ramp(t, 1.22, 1.32)                          # wind-up low, then up
        up = dict(bp)
        up.update(hl=(-150 - 100 * (1 - w), -200 - 330 * (1 - w)), hr=(150 + 100 * (1 - w), -200 - 330 * (1 - w)),
                  sq=0.10 * w - 0.07 * (1 - w), hop=54 * bump(t, 1.26, 0.42), spread=1.0, beak=1.0, lean=0,
                  sway=-1.2 * w + 0.9 * (1 - w))
        bp = blend(bp, up, k)
    return ip, bp


def stage1(c, t, ip, bp, handle, spout, marks=1.0, wet=1.0, since=-99.0, puddle_r=150, pot_a=1.0):
    """Shared picture of scenes 1, 2 and the end of 6."""
    px, py = pot_xy(ip)
    puddle(c, px, 1408, puddle_r + 5 * math.sin(TAU * t / 1.25), t, wet)
    inventor(c, ip, t, arms=False)
    inventor_arms(c, ip, "l")
    bot(c, bp, t)
    if marks:
        clap_marks(c, bp, t)
    mist(c, px, py, t, pot_a)
    c.save()
    c.translate(px, py)
    c.rotate(2.2 * math.sin(TAU * t / 1.25 - 0.5) + (7 * decay(t, T_HANDLE, 5, 24) if t < 3 else 0)
             - (8 * decay(t, T_SPOUT, 5, 24) if 6.7 < t < 8 else 0))
    c.scale(POTS, POTS)
    teapot(c, t, handle, spout, a=pot_a)
    c.restore()
    if wet:
        drips(c, t, px, py + 8, 1406, 1.0, since)
    inventor_arms(c, ip, "r")
    return px, py


def sc1(c, t):                                               # 0.0-3.0 the riddle
    base_bg(c, t)
    c.save()
    cam(c)
    world(c, t)
    ip, bp = cast1_poses(t)
    px, py = stage1(c, t, ip, bp, t < T_HANDLE, True)
    broken_piece(c, t, T_HANDLE, px, py, "handle")
    crack_flash(c, t, T_HANDLE, px - 122, py - 110)
    confetti(c, t, 1.3, bp["x"] - 10, 930, "a")
    confetti(c, t, 2.4, bp["x"] - 30, 960, "b", 30, 0.8)
    c.restore()
    chrome(c, True)
    txt(c, "Nega AI buni", W / 2, 398, 116, shadow=0.75)
    txt(c, "maqtayapti?", W / 2, 520, 116, MINT, shadow=0.75)


# ================================================================ scene 2
def cam2(t):
    k = ramp(t, 3.0, 3.55)
    z = 1 + 0.08 * k + 0.012 * clamp((t - 3.6) / 3.9)
    return z, 1400 + 88 * k


def scr2(x, y, t):
    z, gy = cam2(t)
    return 540 + (x - 540) * z, gy + (y - 1400) * z


def poses2(t):
    ip, bp = cast1_poses(t)
    if 3.2 <= t < 4.3:                                       # he is talking
        ip["open"] = 0.35 + 0.45 * abs(math.sin(TAU * (t - 3.2) / 0.42)) * (1 - ramp(t, 4.1, 4.3))
        ip["brow"] = (1.0, 0.0)
        ip["hop"] = 10 * abs(math.sin(TAU * (t - 3.2) / 0.84))
    th = ramp(t, 4.05, 4.25) * (1 - ramp(t, 4.92, 5.04))     # the bot "types": wings on the chin
    if th > 0:
        q = dict(bp)
        q.update(hl=(-60, -330), hr=(110, -215), hop=0, sq=0.0, beak=0.0, look=(-0.2, -0.9), heart=0.15,
                 lean=-3, sway=0.3 * math.sin(TAU * t / 0.6))
        bp = blend(bp, q, th)
    if t < 5.0:
        bp["heart"] = 0.0 if t > 4.1 else bp["heart"]
    else:
        bp["heart"] = 1.0
        bp["sq"] -= 0.10 * decay(t, 5.0, 7, 22)
        if t < 5.8:
            bp["beak"] = 0.4 + 0.6 * abs(math.sin(TAU * (t - 5) / 0.36))
    if 5.72 < t < 6.4:                                       # throws the medal over
        k = ramp(t, 5.72, 5.86) * (1 - ramp(t, 6.12, 6.38))
        q = dict(bp)
        w = ramp(t, 5.88, 6.0)
        q.update(hl=(-216 - 20 * w, -520 + 110 * w), hr=(130, -250), lean=6 - 14 * w, hop=0, beak=0.5)
        bp = blend(bp, q, k)
    if t >= 6.12:
        ip["medal"] = 1 + 0.25 * decay(t, 6.12, 7, 24)
        ip["sq"] += 0.05 * decay(t, 6.12, 7, 24)
        ip["brow"] = (1.0, 0)
        ip["open"] = 0.6
        ip["happy"] = 1.0 if 6.2 < t < 6.7 else 0.0
    if t >= T_SPOUT - 0.15:
        bp["happy"] = 1.0
        bp["look"] = (-0.6, 0)
    if t >= T_SPOUT:                                         # now even he glances at it
        k = ramp(t, 6.98, 7.12)
        ip["look"] = (0.9, lerp(-0.4, 0.6, k))
        ip["open"] = lerp(ip["open"], 0.0, k)
        ip["smile"] = lerp(1.0, 0.2, k)
        ip["brow"] = (1.2, 0.8 * k)
        ip["happy"] = 0.0
    return ip, bp


B1_BOX, B2_BOX = (90, 348, 640, 566), (572, 580, 960, 690)


def sc2(c, t):                                               # 3.0-7.5 a statement, so: praise
    base_bg(c, t)
    z, gy = cam2(t)
    c.save()
    cam(c, z, gy)
    world(c, t)
    ip, bp = poses2(t)
    px, py = stage1(c, t, ip, bp, False, t < T_SPOUT, 1.0 if not 4.1 < t < 5.1 else 0, puddle_r=150 + 9 * (t - 3))
    broken_piece(c, t, T_HANDLE, px, py, "handle")
    broken_piece(c, t, T_SPOUT, px, py, "spout")
    crack_flash(c, t, T_SPOUT, px + 128, py - 84)
    if 5.86 <= t < 6.12:                                     # medal in flight
        u = (t - 5.86) / 0.26
        x = lerp(bp["x"] - 170, ip["x"], u)
        y = lerp(1010, 1400 - 222, u) - 260 * math.sin(math.pi * u)
        medal(c, x, y, 1.0, -200 * (1 - u))
    if 6.12 <= t < 6.6:
        u = (t - 6.12) / 0.48
        for i in range(8):
            an = TAU * i / 8
            r = 50 + 90 * e_out(u)
            star4(c, ip["x"] + math.cos(an) * r, 1222 + math.sin(an) * r, 18 * (1 - u) + 2, 1 - u, YELLOW)
    confs(c, t)
    c.restore()
    chrome(c, True)
    if t >= 3.2:
        tip = scr2(ip["x"] - 10, 800, t)
        bubble(c, ["Muz choynak", "zo‘r g‘oya-ku!"], B1_BOX, tip, WHITE, NAVY_TOP, 70,
               pop(t, 3.2) * (1 + 0.006 * math.sin((t - 3.2) * 5)), 0.2)
    tip = scr2(bp["x"] + 14, 796, t)
    if 4.2 <= t < 5.0:
        typing(c, (690, 586, 900, 690), tip, VIOLET, t, 4.2)
    elif t >= 5.0:
        bubble(c, ["Daho ekansiz!"], B2_BOX, tip, VIOLET, WHITE, 49,
               pop(t, 5.0) * (1 + 0.012 * math.sin((t - 5) * 7)), 0.66)


def confs(c, t):
    confetti(c, t, 1.3, 828, 930, "a")
    confetti(c, t, 2.4, 808, 960, "b", 30, 0.8)
    confetti(c, t, 5.02, 820, 900, "c", 34, 0.9)
    confetti(c, t, 6.12, 330, 1190, "d", 16, 0.7)
    confetti(c, t, 6.9, 820, 930, "e", 54, 1.1)


# ================================================================ scene 3
WORDX = 408


def sc3(c, t):                                               # 7.5-11.0 the turn: ! becomes ?
    base_bg(c, 7.5)
    T0 = 7.5
    z0, gy0 = cam2(T0)
    k = ramp(t, 7.62, 8.2)
    z, gy = lerp(z0, 1.0, k), lerp(gy0, 1400.0, k)
    z += 0.05 * math.exp(-(t - 7.5) * 12)
    c.save()
    cam(c, z, gy)
    world(c, T0)
    ip0, bp0 = poses2(T0 - 0.02)
    bp0["happy"] = 1.0
    # ---- poses: he is frozen until 8.4, the bot until 9.8
    ip = dict(ip0)
    qx, qy, qs, qk = 520.0, 1398.0, 0.98, 0.0
    if t < 7.85:                                             # falls out of the bubble, grows
        u = clamp((t - 7.5 + 1 / FPS) / 0.33)
        bx, by = 540 + (600 - 540) / z, 1400 + (560 - gy) / z
        qx = lerp(bx, 520.0, u)
        qy = lerp(by, 1398.0, e_out(u))
        qs = lerp(0.12, 0.98, u)
    sq = 0.16 * decay(t, 7.83, 9, 26) if t > 7.83 else -0.05
    bend = ramp(t, 8.52, 9.08)
    qk = bend + 0.10 * decay(t, 9.08, 8, 26) if t > 9.08 else bend
    rot = 0.0
    if 9.15 < t:
        u = clamp((t - 9.36) / 0.44)
        if t < 9.36:                                         # crouch before the jump
            sq = 0.14 * ramp(t, 9.15, 9.34)
        elif t < 9.80:
            sq = -0.10 * math.sin(math.pi * u)
            qx, qy = lerp(520.0, 838.0, u), lerp(1398.0, 826.0, u) - 330 * math.sin(math.pi * u) * (1 - u * 0.4)
            qs = lerp(0.98, 0.52, e_inout(u))
            rot = -360 * e_inout(u)
        else:
            s = t - 9.80
            qx, qs = 838.0, 0.52
            qy = 826 - 46 * (1 - math.exp(-5 * s)) - 60 * abs(math.sin(s * 9)) * math.exp(-5 * s)
            qy += 7 * math.sin(s * 5) * clamp(s)
            sq = 0.30 * math.exp(-s * 16)
            rot = 5 * math.sin(s * 4.5) * clamp(s * 2)
    if t >= 8.38:
        free = dict(INV)
        # world -> his hand: he holds the tip of the stroke
        tipn = mark_nodes(qk)
        hx = qx + tipn[0][0] * qs - free["x"]
        hy = qy + tipn[0][1] * qs * (1 - sq) - free["y"]
        push = bump(t, 9.14, 0.40)
        free.update(hr=(hx - 34, hy + 10), hl=(qx - free["x"] - 40, -236.0), palm=0.0,
                    look=(0.8, -0.7), lean=8 - 17 * bend, hrot=4 - 8 * bend, sway=bend * 1.2, smile=1.0, open=0.0,
                    brow=(0.0, -0.8), sq=0.05 * math.sin(math.pi * bend), medal=1.0)
        ip = blend(ip0, free, ramp(t, 8.38, 8.54))
        ip["palm"] = 0.0
        if t > 9.10:                                         # lets go, watches it fly
            w = dict(INV)
            cheer = ramp(t, 9.8, 9.95)
            w.update(hr=lerp((190.0, -330.0), (205.0, -520.0), cheer), hl=lerp((-130.0, -230.0), (-190.0, -500.0), cheer),
                     palm=0.0, look=(0.9, -0.9), lean=4.0 * push, hop=34 * abs(math.sin((t - 9.8) * 9)) * cheer
                     * math.exp(-(t - 9.8) * 1.3) if t > 9.8 else 0.0,
                     open=lerp(0.25, 0.9, cheer), brow=(1.0, 0.0), medal=1.0, sway=math.sin(t * 9) * 0.6)
            ip = blend(ip, w, ramp(t, 9.10, 9.30))
            ip["palm"] = 0.0
    bp = dict(bp0)
    if t >= 9.8:
        s = t - 9.8
        aft = dict(BOT)
        aft.update(hl=(-74, -318), hr=(126, -200), look=(0.0, -1.0) if t < 10.35 else (-0.75, -0.1), lupa=1.0,
                   heart=0.0, beak=0.0 if t > 10.0 else 0.8, brow=1.4, blush=0.4,
                   sq=0.26 * math.exp(-s * 13) + 0.05 * decay(t, 9.8, 6, 26), sway=1.1 * decay(t, 9.8, 4, 20),
                   lean=2.5 * math.sin(s * 3), happy=0.0, lid=blinker(t, (10.3,)))
        bp = blend(bp0, aft, ramp(t, 9.8, 9.92))
        bp["heart"] = clamp(1 - (t - 9.8) / 0.06)
        bp["lupa"] = 0 if t < 9.88 else (1.0 if t > 10.0 or int(t * 30) % 2 else 0.3)
        bp["happy"] = 0.0
    # ---- picture
    px, py = pot_xy(ip0)
    T_SPLASH = 10.35 + 0.5
    puddle(c, px, 1408, 190 + 46 * e_out((t - T_SPLASH + 0.02) / 0.15), T0)
    fall = clamp((t - 10.35) / 0.5)
    pot_y = py + 480 * fall ** 2

    def pot():
        if fall < 1:
            c.save()
            c.translate(px, pot_y)
            c.scale(POTS, POTS)
            teapot(c, T0, False, False, a=1 - 0.4 * fall, sparkle=0)
            c.restore()
    if t < 8.38:
        inventor(c, ip, T0)
        bot(c, bp, T0)
        pot()
    else:
        if t < 9.8:
            bot(c, bp, T0)
        pot()
    broken_piece(c, 7.48, T_SPOUT, px, py, "spout")
    c.save()
    if t > 10.35:                                            # time runs again, the paper drops
        c.translate(0, 900 * (t - 10.35) ** 2)
    if t < 11.0:
        confs(c, T0)
    c.restore()
    dark = 0.62 * e_out((t - 7.5) / 0.18) * (1 - 0.72 * ramp(t, 9.82, 10.1))
    c.drawRect(skia.Rect.MakeLTRB(-400, -900, W + 400, H + 500), fill((8, 10, 34), dark))
    if t < 9.36:
        c.drawOval(oval(qx, 1408, 150 * qs, 20), fill((4, 6, 24), 0.5, 9))
    mcol = mix(RED, MINT, ramp(t, 8.84, 8.92))
    if t >= 8.38:
        inventor(c, ip, t, arms=False)
        inventor_arms(c, ip, "l")
    if t >= 9.8:
        bot(c, bp, t)
    wob = 0.6 * math.sin((t - 8.52) * 40) * bump(t, 8.40, 0.30)
    mark_at(c, qx, qy, qs, qk, mcol, rot, sq, wob, 0.7, 330.0 if t < 9.8 else 0.0)
    if t >= 8.38:
        inventor_arms(c, ip, "r")
        if 8.5 < t < 9.12:                                   # effort marks
            hx, hy = hand_world(ip)
            for i in range(3):
                an = math.radians(-150 + 38 * i)
                r = 58 + 10 * math.sin(t * 40)
                c.drawLine(hx + math.cos(an) * r, hy + math.sin(an) * r, hx + math.cos(an) * (r + 28),
                           hy + math.sin(an) * (r + 28), line(YELLOW, 7, 0.9))
    if 9.8 <= t < 10.2:
        u = (t - 9.8) / 0.4
        for i in range(10):
            an = math.pi * (1 + (i + 0.5) / 10)
            r = 90 + 130 * e_out(u)
            c.drawLine(838 + math.cos(an) * r, 850 + math.sin(an) * r * 0.7, 838 + math.cos(an) * (r + 40 * (1 - u)),
                       850 + math.sin(an) * (r + 40 * (1 - u)) * 0.7, line(YELLOW, 9, 1 - u))
    if fall > 0.95:
        u = clamp((t - 10.85) / 0.2)
        c.drawOval(oval(px, 1406, 130 + 120 * u, 16 + 14 * u), line(WHITE, 6, 1 - u))
    if t >= T_SPLASH:                                        # the teapot bursts into cubes and water
        pot_burst(c, t - T_SPLASH, px)
    c.restore()
    fl = math.exp(-(t - 7.5) * 14)
    if fl > 0.02:
        c.drawRect(skia.Rect.MakeWH(W, H), fill(ICE, 0.42 * fl))
    chrome(c)
    if t < 8.9:
        txt(c, "Aytmang", WORDX + 8, 446, 138, RED, "black", scale=0.8 + 0.2 * pop(t, 7.5, 0.22), shadow=0.8)
    else:
        txt(c, "So‘rang", WORDX, 446, 160, MINT, "black", scale=0.75 + 0.25 * pop(t, 8.9, 0.26)
            * (1 + 0.01 * math.sin((t - 9) * 7)), shadow=0.8)


def mark_nodes(k):
    out = []
    for i, (a, b) in enumerate(zip(BANG, QUES)):
        q = clamp(k * 1.5 - 0.5 * i / 7 * (1 - k))
        arc = math.sin(math.pi * clamp(k)) * 40 * (1 - i / 7)
        out.append((a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q + arc * 0.4))
    return out


# ================================================================ scene 4
TX, TY = 512, 1132                                          # table top centre


def table(c, x=TX, y=TY):
    c.drawOval(oval(x, 1410, 190, 24), fill((8, 10, 34), 0.45, 9))
    c.drawPath(limb([(x, y + 20, 74), (x, y + 130, 46), (x, 1376, 66)]),
               fill(WHITE, shader=skia.GradientShader.MakeLinear([(x - 40, 0), (x + 40, 0)],
                                                                 [col((132, 110, 230)), col((74, 58, 160))])))
    c.drawOval(oval(x, 1392, 128, 22), fill((74, 58, 160)))
    c.drawOval(oval(x, 1386, 128, 22), fill((112, 92, 212)))
    c.drawOval(oval(x, y + 20, 222, 36), fill((66, 50, 148)))
    c.drawOval(oval(x, y, 222, 36), fill(WHITE, shader=skia.GradientShader.MakeLinear(
        [(x - 222, y), (x + 222, y)], [col((166, 146, 250)), col((108, 88, 208))])))
    c.drawOval(oval(x, y, 222, 36), line(MINT, 4, 0.55))


def jug(c, x, y, rot, k=1.0):
    """Hot-water jug, spout to the left; origin at the grip (middle of the handle)."""
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(0.82 * k, 0.82 * k)
    c.translate(0, 13)
    b = spline([(-150, -86), (-60, -92), (-50, 0), (-62, 78), (-108, 88), (-154, 78), (-168, 0)])
    lip = poly([(-150, -92), (-196, -88), (-160, -46)], 10)
    han = limb([(-62, -58, 22), (-4, -52, 24), (2, 26, 24), (-58, 48, 22)])
    c.drawPath(han, fill((206, 212, 240)))
    g = skia.GradientShader.MakeLinear([(-170, 0), (-46, 0)], [col((236, 240, 255)), col((178, 186, 226)),
                                                               col((110, 116, 176))], [0, 0.45, 1])
    c.drawPath(union(b, lip), fill(WHITE, shader=g))
    c.drawPath(spline([(-140, -60), (-148, 0), (-138, 52)], False), line(WHITE, 12, 0.8, 3))
    c.drawRRect(rr(-164, 16, -54, 38, 8), fill((255, 120, 74)))
    c.restore()


def steam(c, x, y, t, a, n=6, s=1.0):
    for i in range(n):
        q = rnd("steam", i)
        u = (t * (0.55 + 0.25 * q[1]) + q[0]) % 1.0
        X = x + (q[2] - 0.5) * 190 * s + 30 * math.sin(TAU * (u * 0.9 + q[3]))
        c.drawCircle(X, y - 250 * u * s, (18 + 42 * u) * s, fill(WHITE, 0.30 * a * math.sin(math.pi * u) ** 0.8, 14))


def loupe(c, x, y, r, rot, p):
    """Hand magnifier with an enlarged eye in the lens."""
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.drawPath(limb([(0, r + 8, 20), (0, r + 40, 26), (0, r + 92, 24)]), fill((96, 70, 190)))
    c.restore()
    c.drawCircle(x, y, r + 10, fill((210, 216, 244)))
    lens = skia.Path()
    lens.addCircle(x, y, r)
    c.save()
    c.clipPath(lens, True)
    c.drawPath(lens, fill(ORA_MID))
    c.translate(x, y)
    c.scale(1.62, 1.62)
    c.translate(-x, -y)
    bot_eye(c, x, y, p)
    c.restore()
    c.drawPath(lens, fill((160, 220, 255), 0.18))
    c.drawPath(lens, line((120, 130, 190), 5))
    c.drawPath(spline([(x - r * 0.72, y - r * 0.2), (x - r * 0.5, y - r * 0.62), (x - r * 0.1, y - r * 0.78)], False),
               line(WHITE, 9, 0.9))


def sc4(c, t):                                               # 11.0-15.5 the same idea as a question
    base_bg(c, t)
    z = 1.0 + 0.05 * ramp(t, 11.0, 11.5) + 0.012 * clamp((t - 12) / 3)
    c.save()
    cam(c, z, 1444)
    world(c, t)
    PS = 0.82                                                # teapot scale
    m = ramp(t, 13.38, 14.36)
    tea = ramp(t, 12.85, 13.35)
    # ---- inventor
    b = math.sin(TAU * t / 1.25)
    ip = dict(INV)
    ip.update(x=190.0, hr=(150.0, -228.0 - 5 * b), hl=(-112.0, -160.0 + 4 * b), palm=0.0, sq=0.012 * b, sway=0.4 * b,
              look=(0.8, 0.1), open=0.0, smile=0.7, brow=(0.7, 0.5), hrot=5.0, lid=blinker(t, (12.35, 13.2)))
    if 11.2 <= t < 12.1:
        ip["open"] = 0.25 + 0.45 * abs(math.sin(TAU * (t - 11.2) / 0.40))
        ip["hr"] = (176.0, -300.0 + 14 * math.sin((t - 11.2) * 12))
        ip["palm"] = 1.0
    if t > 13.3:                                             # mouth opens: it is melting
        k = ramp(t, 13.4, 13.6)
        q = dict(ip)
        q.update(open=0.8, smile=-1.0, brow=(1.6, 0.0), hr=(130.0, -250.0), hl=(-120.0, -250.0), look=(0.9, 0.5), hrot=0.0)
        ip = blend(ip, q, k)
        ip["lid"] = 0.0
    if t > 14.46:                                            # slaps his forehead, laughs
        k = ramp(t, 14.46, 14.6)
        q = dict(ip)
        q.update(hr=(22.0, -474.0), hl=(-86.0, -188.0), smile=1.0, open=0.95, happy=1.0, brow=(0.8, 0.0),
                 look=(0.1, 0.0), hrot=-7.0 + 3 * math.sin((t - 14.6) * 22), hop=9 * abs(math.sin((t - 14.6) * 15)),
                 sq=0.05 * decay(t, 14.6, 8, 28) + 0.02 * math.sin((t - 14.6) * 30), lean=-1.0, sway=math.sin(t * 18) * 0.7)
        ip = blend(ip, q, k)
    # ---- bot
    if t < 12.0:                                             # still clapping out of habit
        bp = clap_pose(t, 0.7, x=884.0, heart=0.0, lupa=1.0, happy=0.0, beak=0.2)
    else:
        bp = dict(BOT, x=884.0, lupa=1.0)
    see = dict(BOT, x=884.0, lupa=1.0, hl=(-55.0, -306.0), hr=(120.0, -190.0), look=(-0.9, 0.3), brow=1.4, lean=-7.0,
               spread=0.1, sway=0.3 * math.sin(t * 5), beak=0.0)
    pour = dict(BOT, x=884.0, lupa=1.0, hl=(-196.0, -578.0), hr=(130.0, -230.0), look=(-0.9, 0.0), brow=0.6, lean=0.0,
                spread=0.1, sway=0.4 * math.sin(t * 4), beak=0.1)
    calm = dict(BOT, x=884.0, lupa=1.0, hl=(-150.0, -210.0 - 6 * b), hr=(146.0, -210.0 - 6 * b), look=(-0.8, 0.1),
                brow=0.5, lean=0.0, spread=0.7, sway=0.3 * math.sin(t * 4), sq=0.01 * b, beak=0.0)
    if t >= 12.0:
        bp = blend(clap_pose(12.0, 0.7, x=884.0, heart=0.0, lupa=1.0, beak=0.2), see, ramp(t, 12.0, 12.16))
        bp = blend(bp, pour, ramp(t, 12.52, 12.72))
        bp = blend(bp, calm, ramp(t, 13.42, 13.62))
        if 13.42 < t < 13.62:                                # swings out sideways, not through the shoulder
            bp["hl"] = (bp["hl"][0] - 90 * math.sin(math.pi * ramp(t, 13.42, 13.62)), bp["hl"][1])
    if 13.7 <= t < 14.3:
        bp["beak"] = 0.15 + 0.6 * abs(math.sin(TAU * (t - 13.7) / 0.40))
    if t > 14.7:
        bp["hl"] = lerp(bp["hl"], (-190.0, -300.0), ramp(t, 14.7, 14.85))        # a small shrug
        bp["hr"] = lerp(bp["hr"], (190.0, -300.0), ramp(t, 14.7, 14.85))
        bp["lean"] = 4 * bump(t, 14.7, 0.8)
    bp["lid"] = max(bp["lid"], blinker(t, (12.62, 13.95, 15.0)))
    # ---- picture
    inventor(c, ip, t, arms=False)
    inventor_arms(c, ip)
    front = t >= 12.0                                        # his left wing holds the props: drawn once, later
    bot(c, bp, t, left=not front)
    table(c)
    pr = 92 + 104 * m + 8 * clamp((t - 11) / 2)
    puddle(c, TX, TY + 2, pr, t, 1.0, m)
    mist(c, TX, TY - 60, t, 1 - tea)
    if m > 0.2:                                              # runs over the table edge
        for i, (dx, w) in enumerate(((-128, 24), (-52, 18), (76, 26), (146, 16))):
            ln = 190 * e_inout((m - 0.2 - 0.09 * i) / 0.6) * (0.6 + 0.4 * rnd("run", i)[0])
            if ln > 4:
                ey = TY + 38 * math.sqrt(max(0, 1 - (dx / 222) ** 2))
                c.drawPath(limb([(TX + dx, ey - 6, w + 10), (TX + dx, ey + ln * 0.5, w * 0.7), (TX + dx, ey + ln, w)]),
                           fill((238, 172, 98), 0.94))
                c.drawLine(TX + dx - w * 0.2, ey + 6, TX + dx - w * 0.2, ey + ln * 0.7, line(WHITE, 4, 0.7))
    # lid: lifted while the tea goes in, then sinks and drops with a plop
    lk = ramp(t, 12.62, 12.78) * (1 - ramp(t, 13.30, 13.44))
    lid = (-150.0 * lk, -46.0 * lk, -30.0 * lk)
    if m > 0.02:
        lid = (10 * math.sin(m * 9), 0.0, 9 * math.sin(m * 14))
    T_PLOP = 14.40
    if t < 14.52:
        c.save()
        c.translate(TX, TY + 6)
        s = PS * (0.3 + 0.7 * pop(t, 11.0, 0.35))
        c.scale(s, s)
        jig = 1.5 * math.sin(t * 34) * bump(t, 12.8, 0.9)
        c.rotate(jig)
        teapot(c, t, True, True, m, lid if t < 14.22 else None, tea, a=1 - ramp(t, 14.30, 14.52))
        c.restore()
    if t >= 14.22:                                           # lid hops off the last bit of ice and lands
        u = clamp((t - 14.22) / (T_PLOP - 14.22))
        s = t - T_PLOP
        y = TY + 6 + 224 * PS - 60 * math.sin(math.pi * u) + 6 * u
        tilt = -14 * u + (6 * decay(t, T_PLOP, 6, 24) if s > 0 else 0)
        c.save()
        c.translate(TX + 6 * u, y)
        c.rotate(tilt, 0, -224)
        c.scale(PS * (1 + (0.12 * math.exp(-max(s, 0) * 14) if s > 0 else 0)), PS)
        teapot_lid(c)
        c.restore()
        if 0 <= s < 0.5:
            for i in range(12):
                q = rnd("plop", i)
                an = -math.pi * (0.12 + 0.76 * (i + 0.5) / 12)
                v = 560 + 380 * q[0]
                X, Y = TX + math.cos(an) * v * s, TY + math.sin(an) * v * s + 1700 * s * s
                c.drawCircle(X, Y, (8 + 8 * q[1]) * (1 - s), fill((244, 184, 112), 1 - s / 0.5))
            c.drawOval(oval(TX, TY + 2, 80 + 330 * s, 12 + 46 * s), line(WHITE, 6, 1 - s / 0.5))
    if 12.70 <= t < 13.42:                                   # hot tea stream
        k0, k1 = clamp((t - 12.70) / 0.12), clamp((t - 13.30) / 0.10)
        jx, jy = bot_hand(bp, "hl")
        x0, y0 = jx - 172, jy + 14
        y1 = TY - 130
        ya, yb = lerp(y0, y1, k1), lerp(y0, y1, k0)
        if yb > ya + 2:
            pts = [(lerp(x0, TX, ((y - y0) / (y1 - y0)) ** 0.5) + 2 * math.sin(y * 0.08 - t * 30), y, 26 - 7 * (y - y0) / (y1 - y0))
                   for y in np.linspace(ya, yb, 6)]
            c.drawPath(limb(pts), fill((255, 176, 92), 0.5, 10))
            c.drawPath(limb(pts), fill(WHITE, shader=vgrad(y0, y1, [(250, 170, 80), (206, 108, 34)])))
            c.drawPath(spline([(q[0] - 5, q[1]) for q in pts], False), line((255, 232, 176), 5, 0.9))
    if front:                                                # one wing: arm, prop in the fist, fingers over it
        lk = ramp(t, 12.06, 12.2) * (1 - ramp(t, 12.46, 12.56))                  # magnifier
        jk = ramp(t, 12.55, 12.66) * (1 - ramp(t, 13.50, 13.62))                 # jug
        jrot = -25 * ramp(t, 12.60, 12.72) * (1 - ramp(t, 13.32, 13.46))
        lrot = -12.0
        wa = math.radians(lrot if t < 12.555 else 180 + jrot)
        wargs = dict(grip=min(1.0, 1.6 * max(lk, jk)), wrap=wa, stretch=0.53 + 0.09 * jk)
        sh, hl = (-146, -318), bp["hl"]

        def left_wing(layer):
            c.save()
            bot_tf(c, bp)
            wing(c, sh, hl, -1, bp["spread"], layer=layer, **wargs)
            c.restore()
        left_wing("arm")
        if lk > 0.02:
            c.save()
            bot_tf(c, bp)
            c.translate(*hl)
            c.scale(lk, lk)
            q = math.radians(lrot)
            loupe(c, 132 * math.sin(q), -132 * math.cos(q), 66, lrot, bp)
            c.restore()
        if jk > 0.02:
            jug(c, *bot_hand(bp, "hl"), jrot, jk)
        left_wing("fingers")
    st = ramp(t, 12.78, 13.0) * (1 - ramp(t, 14.6, 15.3) * 0.75)
    if st > 0:
        steam(c, TX, TY - 150 * (1 - m) - 20, t, st, 9)
    if 14.58 <= t < 14.9:
        u = (t - 14.58) / 0.32
        hx, hy = ip["x"] + 30, 1400 - 490
        for i in range(6):
            an = math.pi * (1.05 + 0.9 * i / 5)
            r = 80 + 60 * u
            c.drawLine(hx + math.cos(an) * r, hy + math.sin(an) * r, hx + math.cos(an) * (r + 30), hy + math.sin(an) * (r + 30),
                       line(YELLOW, 8, 1 - u))
    c.restore()
    chrome(c, True)

    def sp(x, y):
        return 540 + (x - 540) * z, 1444 + (y - 1400) * z
    if t >= 11.2:
        bubble(c, ["Muz choynak", "choyga yaraydimi?"], (90, 348, 752, 556), sp(ip["x"] - 6, 796), WHITE, NAVY_TOP, 64,
               pop(t, 11.2) * (1 + 0.006 * math.sin((t - 11.2) * 5)), 0.14)
    if t >= 13.7:
        bubble(c, ["Erib ketadi."], (556, 606, 960, 730), sp(bp["x"] + 4, 800), MINT, NAVY_TOP, 60,
               pop(t, 13.7) * (1 + 0.010 * math.sin((t - 13.7) * 6)), 0.72)


def bot_hand(p, which):
    x, y = p[which]
    x, y = x * (1 + p["sq"] * 0.6), y * (1 - p["sq"])
    a = math.radians(p["lean"])
    return (p["x"] + p["s"] * (x * math.cos(a) - y * math.sin(a)),
            p["y"] + p["s"] * (x * math.sin(a) + y * math.cos(a) - p["hop"]))


# ================================================================ scene 5
MX, BELT = 540, 1290                                        # machine centre, belt surface


def belt(c, x0, x1, t, run):
    c.drawRRect(rr(x0, BELT, x1, BELT + 58, 29), fill((30, 34, 88)))
    c.drawRRect(rr(x0, BELT, x1, BELT + 58, 29), line((118, 126, 206), 5))
    c.save()
    c.clipRRect(rr(x0, BELT, x1, BELT + 58, 29), True)
    off = (run * 1.0) % 64
    for i in range(-1, int((x1 - x0) / 64) + 2):
        x = x0 + i * 64 + off
        c.drawLine(x, BELT + 2, x + 14, BELT + 2, line(MINT, 8, 0.8))
        c.drawCircle(x0 + 32 + i * 64, BELT + 30, 16, fill((74, 82, 160)))
        a = run / 16 + i
        c.drawLine(x0 + 32 + i * 64, BELT + 30, x0 + 32 + i * 64 + math.cos(a) * 12, BELT + 30 + math.sin(a) * 12,
                   line((170, 178, 240), 4))
    c.restore()
    for x in (x0 + 46, x1 - 46):
        c.drawPath(limb([(x, BELT + 62, 22), (x, BELT + 116, 24)]), fill((62, 68, 142)))
        c.drawRRect(rr(x - 30, BELT + 112, x + 30, BELT + 126, 7), fill((92, 98, 178)))


CRANK = (MX + 186, 1168)


def machine_back(c):
    """Dark mouths, drawn behind the travelling objects."""
    for sx in (-1, 1):
        x = MX + sx * 150
        c.drawRRect(rr(x - 40, BELT - 188, x + 40, BELT + 20, 24), fill((112, 78, 214)))
        c.drawRRect(rr(x - 28, BELT - 174, x + 28, BELT + 4, 18), fill((24, 20, 62)))


def machine(c, t, spin, puff):
    k = 0.03 * puff * math.sin(t * 46)
    c.save()
    c.translate(MX, BELT + 40)
    c.scale(1 + k, 1 - k)
    c.translate(-MX, -BELT - 40)
    x0, x1, y0, y1 = MX - 150, MX + 150, 1094, BELT + 60
    c.drawRRect(rr(x0 + 8, y0 + 14, x1 + 8, y1 + 10, 48), fill((6, 8, 30), 0.5, 14))
    c.drawRRect(rr(x0, y0, x1, y1, 48), fill(WHITE, shader=vgrad(y0, y1, [(170, 140, 255), VIOLET, (92, 56, 196)])))
    c.save()
    c.clipRRect(rr(x0, y0, x1, y1, 48), True)
    c.drawRect(skia.Rect.MakeLTRB(x0, y1 - 48, x1, y1), fill((66, 40, 150)))
    c.drawRect(skia.Rect.MakeLTRB(x0, y1 - 54, x1, y1 - 46), fill(MINT))
    c.drawPath(spline([(x0 + 24, y0 + 90), (x0 + 28, y0 + 34), (x0 + 90, y0 + 20)], False), line(WHITE, 14, 0.55, 5))
    c.restore()
    # porthole with turning gears
    c.drawCircle(MX, 1212, 68, fill((210, 216, 246)))
    c.drawCircle(MX, 1212, 56, fill((24, 20, 66)))
    c.save()
    q = skia.Path()
    q.addCircle(MX, 1212, 56)
    c.clipPath(q, True)
    gear(c, MX - 22, 1222, 40, 9, spin, YELLOW)
    gear(c, MX + 32, 1184, 31, 7, -spin * 9 / 7 + 0.3, MINT)
    c.drawPath(spline([(MX - 42, 1196), (MX - 26, 1172), (MX, 1163)], False), line(WHITE, 8, 0.6))
    c.restore()
    for sx in (-1, 1):
        c.drawCircle(MX + sx * 122, y0 + 34, 9, fill((226, 230, 255)))
    # lights
    for i in range(3):
        on = puff > 0.1 and int(t * 9) % 3 == i
        c.drawCircle(MX - 34 + i * 34, y0 + 30, 9, fill((RED, YELLOW, MINT)[i], 1.0 if on else 0.45))
    c.restore()


def crank(c, a):
    x, y = CRANK
    hx, hy = x + math.cos(a) * 42, y + math.sin(a) * 42
    c.drawRRect(rr(x - 46, y - 18, x + 8, y + 18, 10), fill((150, 156, 206)))
    c.drawCircle(x, y, 22, fill((210, 216, 246)))
    c.drawPath(limb([(x, y, 20), (hx, hy, 18)]), fill((230, 234, 255)))
    c.drawCircle(hx, hy, 19, fill(YELLOW))
    c.drawCircle(hx - 5, hy - 6, 6, fill(WHITE, 0.8))
    return hx, hy


IN5 = (17.0, 19.4)


def item_x(t, t0):
    """Travel of one object: slides in, is inside for a moment, comes out at t0 + 1.2."""
    s = t - t0
    if s < 0.85:
        return lerp(-120, MX - 20, e_inout(s / 0.85) * 0.75 + s / 0.85 * 0.25)
    if s < 1.12:
        return MX
    u = s - 1.12
    if u < 0.45:
        return lerp(MX + 20, 872, e_out(u / 0.45))
    return 872


def sc5(c, t):                                               # 15.5-21.0 the ready-made sentence
    base_bg(c, t)
    slide = 1 - e_back((t - 15.5) / 0.75, 0.9)               # everything is pushed in from the right
    run = max(0, t - 16.7) * 330
    spin = max(0, t - 16.5) * 4.2
    puff = sum(bump(t, q + 0.70, 0.55) for q in IN5)
    c.save()
    cam(c, 1.0, 1400)
    world(c, t)
    b = math.sin(TAU * t / 1.25)
    ca = spin * 1.6 - 1.2
    dx = 760 * slide
    # inventor feeds from the left
    ip = dict(INV)
    ip.update(x=168.0 + 28 * (1 - ramp(t, 15.6, 16.2)), y=1362.0, palm=0.0, look=(0.9, 0.3), open=0.25, brow=(0.7, 0),
              hr=(132.0, -240.0), hl=(-118.0, -180.0), sq=0.014 * b, sway=0.4 * b, lid=blinker(t, (16.2, 18.9)), hrot=3.0)
    for q in IN5:
        k = bump(t, q - 0.05, 0.62)
        ip["hr"] = lerp(ip["hr"], (196.0, -190.0), k)
        ip["lean"] += 7 * k
    for q in IN5:
        if q + 1.15 < t < q + 1.75:                          # small cheer when it comes out
            k = bump(t, q + 1.15, 0.6)
            ip["hop"] = 26 * abs(math.sin((t - q) * 10)) * k
            ip["open"] = 0.9
            ip["hl"] = lerp(ip["hl"], (-140.0, -520.0), k)
            ip["hr"] = lerp(ip["hr"], (150.0, -520.0), k)
            ip["happy"] = 1.0
    inventor(c, ip, t)
    # bot behind the machine, right wing on the crank
    cx, cy = CRANK[0] + math.cos(ca) * 42, CRANK[1] + math.sin(ca) * 42
    bp = dict(BOT, x=MX - 6 + dx, y=1350.0, s=0.94, lupa=1.0, hop=5 * abs(math.sin(ca)), beak=0.25, brow=0.6,
              sway=0.5 * math.sin(ca - 0.8), look=(0.15, -0.1), lean=2.5 * math.sin(ca), blush=0.7,
              lid=blinker(t, (16.4, 17.9, 20.1)))
    if t < 16.3:
        bp["lean"] = -9 * slide
        bp["look"] = (-0.8, 0.0)
        bp["hop"] = 16 * abs(math.sin(t * 15)) * clamp(slide * 3)
    for q in IN5:
        if q < t < q + 0.9:
            bp["look"] = (-0.9, 0.5)
        elif q + 1.1 < t < q + 1.75:
            bp["look"] = (0.9, 0.5)
            bp["happy"] = 1.0 if t > q + 1.25 else 0.0
            bp["beak"] = 0.8
    if t > 20.25:
        bp["look"] = (0.0, -1.0) if t < 20.7 else (0.0, 0.0)
    s = bp["s"]
    bp["hr"] = ((cx + dx - bp["x"] - 12) / s, (cy - bp["y"] - 22) / s)
    bp["hl"] = (-34.0, -272.0)
    bp["spread"] = 0.15
    c.save()
    c.clipRect(skia.Rect.MakeLTRB(-400, 0, W + 400, BELT + 50))   # feet stay hidden behind the machine
    bot(c, bp, t)
    c.restore()
    c.save()
    c.translate(dx, 0)
    machine_back(c)
    c.restore()
    belt(c, 60 + dx, MX - 120 + dx, t, run)
    belt(c, MX + 120 + dx, 1010 + dx, t, run)
    for q in IN5:
        if t < q:
            continue
        s_ = t - q
        x = item_x(t, q)
        first = q == IN5[0]
        if first and t > 19.55:                              # makes room for the next one
            x += 420 * e_inout((t - 19.55) / 0.5)
        k = 0.0 if s_ < 1.0 else 1.0
        cc = RED if k == 0 else MINT
        hop, sq, rot = 0.0, 0.0, 0.0
        if s_ >= 1.12:
            u = s_ - 1.12
            hop = 74 * abs(math.sin(math.pi * u / 0.45)) if u < 0.45 else 26 * bump(u, 0.45, 0.28)
            sq = 0.18 * decay(s_, 1.57, 8, 24) - (0.10 if u < 0.3 else 0)
            rot = 9 * decay(s_, 1.12, 4, 14) + 3 * math.sin(t * 6)
        else:
            rot = 3 * math.sin(t * 17)
        c.save()
        if s_ < 0.9:
            c.clipRect(skia.Rect.MakeLTRB(-200, 0, MX - 100, H))
        elif s_ < 1.4:
            c.clipRect(skia.Rect.MakeLTRB(MX + 100, 0, W + 600, H))
        if x < W + 200:
            c.drawOval(oval(x + dx, BELT + 2, 46, 8), fill((4, 6, 24), 0.5, 4))
            mark_at(c, x + dx, BELT - 2 - hop, 0.285, k, cc, rot, sq, 0, 0.55)
        c.restore()
    c.save()
    c.translate(dx, 0)
    machine(c, t, spin, puff)
    crank(c, ca)
    c.restore()
    # wing tip over the crank knob
    c.save()
    c.translate(bp["x"], bp["y"] - bp["hop"])
    c.rotate(bp["lean"])
    c.scale(s, s)
    wing(c, (150, -322), bp["hr"], 1, 0.0)
    c.restore()
    if puff > 0.05:
        for i in range(5):
            q = rnd("puff", i)
            u = (t * 1.5 + q[0]) % 1
            c.drawCircle(MX - 100 + (q[1] - 0.5) * 60, 1060 - 130 * u, 12 + 24 * u, fill(WHITE, 0.4 * puff * (1 - u), 8))
    for q in IN5:
        u = (t - q - 1.2) / 0.5
        if 0 < u < 1:
            for i in range(8):
                an = TAU * i / 8 + 0.3
                r = 90 + 90 * e_out(u)
                star4(c, 860 + math.cos(an) * r, 1190 + math.sin(an) * r, 20 * (1 - u) + 2, 1 - u, (YELLOW, MINT)[i % 2])
    c.restore()
    chrome(c)
    # ---- the sentence in its frame
    if t < 17.0:
        s = 0.8 + 0.2 * pop(t, 15.5, 0.24)
        txt(c, "Tayyor jumla:", W / 2, 520, 118, WHITE, scale=s, shadow=0.7)
        u = e_out((t - 15.65) / 0.4)
        c.drawRRect(rr(540 - 300 * u, 612, 540 + 300 * u, 624, 6), fill(MINT))
    else:
        k = 0.9 + 0.1 * pop(t, 17.0, 0.26)
        fl = bump(t, 20.3, 0.62)
        k *= 1 + 0.025 * fl
        c.save()
        c.translate(525, 530)
        c.scale(k, k)
        c.translate(-525, -530)
        box = rr(90, 350, 960, 712, 44)
        if fl:
            c.drawRRect(box, line(MINT, 40, 0.85 * fl, 26))
        c.drawRRect(box, fill(DARK, 0.88))
        c.drawRRect(box, fill(MINT, 0.10 * fl))
        c.drawRRect(box, line(mix(MINT, WHITE, 0.5 * fl), 5 + 5 * fl, 0.75 + 0.25 * fl))
        txt(c, (("Gapimni ", WHITE), ("savolga", MINT)), 525, 420, 92)
        txt(c, "aylantir,", 525, 528, 92)
        if t >= 18.2:
            txt(c, "keyin javob ber.", 525, 638, 92, YELLOW, scale=0.85 + 0.15 * pop(t, 18.2, 0.24))
        c.restore()


# ================================================================ scene 6
def flame(c, x, y, h, t, a=1.0):
    c.drawCircle(x, y - h * 0.4, h * 1.1, fill((255, 130, 40), 0.30 * a, 50))
    for k, cc, w in ((1.0, (255, 104, 48), 92), (0.74, (255, 168, 52), 64), (0.44, (255, 236, 140), 36)):
        for i, dx in enumerate((-58, 0, 58)):
            hh = h * k * (0.72 if dx else 1.0) * (1 + 0.14 * math.sin(t * 19 + i * 2.1) + 0.08 * math.sin(t * 31 + i))
            sx = 12 * math.sin(t * 13 + i * 1.7) * k
            p = skia.Path().moveTo(x + dx * k - w / 2 * 0.8, y - 10)
            p.cubicTo(x + dx * k - w * 0.75, y - hh * 0.45, x + dx * k - w * 0.05 + sx, y - hh * 0.55, x + dx * k + sx, y - hh)
            p.cubicTo(x + dx * k + w * 0.15 + sx, y - hh * 0.6, x + dx * k + w * 0.75, y - hh * 0.4, x + dx * k + w / 2 * 0.8, y - 10)
            p.quadTo(x + dx * k, y + 14, x + dx * k - w / 2 * 0.8, y - 10)
            p.close()
            c.drawPath(p, fill(cc, a * (0.92 if k == 1 else 1)))


def logs(c, x, y, a=1.0):
    for r, dx, cc in ((-9, -6, (112, 66, 62)), (10, 8, (142, 86, 72))):
        c.save()
        c.translate(x + dx, y - 12)
        c.rotate(r)
        c.drawRRect(rr(-120, -17, 120, 17, 16), fill(cc, a))
        c.drawOval(oval(112, 0, 10, 16), fill((220, 170, 126), a))
        c.restore()


CH_HI, CH_MID, CH_LO = (176, 104, 66), (124, 66, 44), (78, 38, 34)


def choc_pan(c, d, t):
    """Chocolate frying pan; origin at the grip (left), dish to the right; d = 0 firm .. 1 running."""
    def P(x, y):
        k = max(0, (x - 40) / 380)
        return x, y + d * 120 * k ** 1.8
    ox, rx, ry = 236, 172, 46
    rim = [P(ox + math.cos(TAU * i / 20) * rx, math.sin(TAU * i / 20) * ry) for i in range(20)]
    low = [P(ox + math.cos(TAU * i / 20) * rx * 0.82, 62 + math.sin(TAU * i / 20) * ry * 0.72) for i in range(20)]
    hull = union(spline(rim), spline(low), poly([rim[10], rim[0], low[0], low[10]]))
    han = limb([(-34, -4, 34), (30, 0, 36), (*P(92, 8), 44)])
    c.drawPath(han, fill(WHITE, shader=vgrad(-26, 30, [CH_HI, CH_MID, CH_LO])))
    c.drawLine(-24, -10, 60, -8, line((236, 176, 130), 6, 0.7))
    c.drawCircle(-22, -3, 7, fill(CH_LO))
    # drips
    for i, (x, w, r) in enumerate(((112, 24, 0.5), (176, 30, 0.95), (246, 26, 0.7), (318, 34, 1.2), (374, 24, 0.85))):
        ln = 150 * d * r
        a, b = P(x, 58 if i not in (0, 4) else 34)
        if ln > 6:
            q = limb([(a, b - 12, w + 12), (a, b + ln * 0.55, w * 0.6), (a, b + ln, w)])
            c.drawPath(q, fill(CH_MID))
            c.drawLine(a - w * 0.2, b, a - w * 0.2, b + ln * 0.8, line((236, 176, 130), 4, 0.7))
    y0 = min(q[1] for q in rim)
    y1 = max(q[1] for q in low)
    c.drawPath(hull, fill(WHITE, shader=vgrad(y0, y1, [CH_HI, CH_MID, CH_LO])))
    c.save()
    c.clipPath(hull, True)
    c.drawPath(spline([P(ox - 150, 34), P(ox - 90, 62), P(ox, 74), P(ox + 90, 62), P(ox + 150, 34)], False),
               line((236, 170, 124), 11, 0.55, 5))
    c.drawPath(spline([P(ox - 138, 80), P(ox, 108), P(ox + 138, 80)], False), line(CH_LO, 20, 0.8, 9))
    c.restore()
    inner = spline([P(ox + math.cos(TAU * i / 20) * (rx - 17), 3 + math.sin(TAU * i / 20) * (ry - 11)) for i in range(20)])
    c.drawPath(spline(rim), fill(WHITE, shader=vgrad(y0, y0 + 92, [(206, 134, 92), CH_HI, CH_MID])))
    c.drawPath(inner, fill(WHITE, shader=vgrad(y0, y0 + 92, [CH_LO, (104, 54, 40)])))
    c.save()
    c.clipPath(inner, True)
    for r, (ya, yb) in enumerate(((-33, -3), (3, 35))):        # bevelled pieces of a chocolate bar
        for i in range(-3, 3):
            ka, kb = 47 + ya * 0.10, 47 + yb * 0.10
            q = [P(ox + i * ka + 4, ya), P(ox + (i + 1) * ka - 4, ya), P(ox + (i + 1) * kb - 4, yb), P(ox + i * kb + 4, yb)]
            c.drawPath(poly(q, 6), fill((146, 82, 56)))
            c.drawLine(q[0][0] + 5, q[0][1] + 4, q[1][0] - 5, q[1][1] + 4, line((222, 156, 112), 4, 0.9))
            c.drawLine(q[3][0] + 5, q[3][1] - 3, q[2][0] - 5, q[2][1] - 3, line((58, 26, 28), 4, 0.7))
    c.restore()
    c.drawPath(spline([P(ox - 150, -16), P(ox - 100, -36), P(ox - 20, -44)], False), line((255, 214, 176), 7, 0.85))


def fridge(c, x, y, k, door, t):
    """Small fridge (origin bottom centre); door 0 closed .. 1 open."""
    c.save()
    c.translate(x, y)
    c.scale(0.7 + 0.3 * k, k)
    w, h = 190, 560
    c.drawOval(oval(0, 6, w + 20, 22), fill((8, 10, 34), 0.45, 9))
    c.drawRRect(rr(-w, -h, w, -8, 46), fill(WHITE, shader=skia.GradientShader.MakeLinear(
        [(-w, 0), (w, 0)], [col((236, 242, 255)), col((156, 170, 220))])))
    c.drawRRect(rr(-w + 24, -h + 26, w - 24, -36, 28), fill(WHITE, shader=vgrad(-h, 0, [(176, 232, 255), (92, 160, 236)])))
    if door > 0.02:
        c.drawRRect(rr(-w + 24, -h + 26, w - 24, -36, 28), fill(WHITE, 0.55 * door, 14))
        for yy in (-150,):
            c.drawRRect(rr(-w + 30, yy, w - 30, yy + 12, 6), fill((226, 244, 255)))
        for i in range(8):                                   # frost at the ceiling
            icicle(c, -w + 48 + i * 40, -h + 28, 24, 30 + 34 * rnd("fr", i)[0])
    dw = 2 * w * math.cos(door * 1.75)
    if dw > 6:
        c.drawRRect(rr(w - dw, -h, w, -8, min(46, dw / 2)), fill(WHITE, shader=skia.GradientShader.MakeLinear(
            [(w - dw, 0), (w, 0)], [col(WHITE), col((196, 206, 244))])))
        c.drawRRect(rr(w - dw + 26 * dw / 380, -380, w - dw + 46 * dw / 380, -230, 9), fill(VIOLET))
    else:
        c.drawRRect(rr(w - 4, -h, w - dw * 0.55, -8, 14), fill((150, 162, 216)))
        c.drawRRect(rr(w - 4, -h, w + 10, -8, 6), fill((236, 242, 255)))
    c.restore()


def sc6(c, t):                                               # 21.0-25.0 a new idea, then the loop
    u = t - 25.0
    base_bg(c, u)
    c.save()
    cam(c)
    world(c, u)
    FX = 505
    ip = idle_inv(u)
    ip["lid"] = blinker(t, (21.6, 23.15))
    final = dict(ip)
    droop = 0.10 + 0.90 * ramp(t, 21.45, 22.9)
    cook = dict(INV)
    cook.update(hr=(86.0, -250.0), hl=(-126.0, -186.0), palm=0.0, look=(0.8, 0.3), open=0.5, brow=(0.9, 0),
                sq=0.014 * math.sin(TAU * t / 0.625), sway=0.4 * math.sin(t * 8), hrot=3.0, lid=ip["lid"])
    if t > 21.9:                                             # smile fades as the pan sags
        q = ramp(t, 21.9, 22.1) * (1 - ramp(t, 22.95, 23.05))
        cook["open"] = lerp(0.5, 0.0, q)
        cook["smile"] = lerp(1.0, -0.3, q)
        cook["brow"] = (0.9 + 0.5 * q, 0.9 * q)
        cook["look"] = (0.9, 0.7)
    toss = clamp((t - 23.0) / 0.34)
    if t < 23.5:
        cook["hr"] = lerp((86.0, -250.0), (-40.0, -330.0), e_inout(toss)) if toss < 0.6 else \
            lerp((0.0, -300.0), (60.0, -240.0), ramp(t, 23.2, 23.4))
        cook["lean"] = -9 * math.sin(math.pi * toss)
    # reaching into the fridge, then lifting the new teapot
    reach = ramp(t, 23.36, 23.54)
    liftk = e_inout((t - 23.62) / 0.42)
    pose = cook
    if t >= 23.36:
        r = dict(cook, hr=(232.0, -190.0), palm=1.0, lean=5.0, look=(0.9, 0.4), open=0.4, smile=1.0, brow=(1.0, 0), hrot=4.0)
        pose = blend(cook, r, reach)
        if t >= 23.62:
            pose = blend(r, final, liftk)
            pose["hr"] = (lerp(232.0, final["hr"][0], liftk), lerp(-190.0, final["hr"][1], e_back((t - 23.62) / 0.5, 1.2)))
        pose["palm"] = 1.0 if t > 23.45 else 0.0
    # bot: watches, glances at us, then the heart is back and it claps again
    watch = dict(BOT, hl=(-96.0, -300.0), hr=(128.0, -205.0), look=(-0.9, 0.35), lupa=1.0, brow=0.9, spread=0.2,
                 sway=0.35 * math.sin(t * 4), sq=0.012 * math.sin(TAU * t / 1.25), lean=-2.0)
    if 22.2 <= t < 22.95:
        watch.update(look=(0.05, 0.0), brow=2.2, lid=max(0.30, blinker(t, (22.55,))), lean=2.5, sway=0.8 * decay(t, 22.2, 4, 18))
        watch["sq"] = 0.05 * decay(t, 22.2, 8, 26)
    cl = clap_pose(u)
    bp = blend(watch, cl, ramp(t, 23.86, 24.02))
    bp["heart"] = 0.0 if t < 24.0 else (1.0 if t > 24.1 or int(t * 30) % 2 else 0.35)
    bp["lupa"] = clamp((24.0 - t) / 0.05)
    if 24.0 <= t < 24.6:
        bp["sq"] += 0.09 * decay(t, 24.0, 8, 24)
    fire = 1 - ramp(t, 23.0, 23.16)
    # ---- picture
    px, py = pot_xy(pose)
    fk = pop(t, 23.04, 0.26) if t < 23.92 else 1 - ramp(t, 23.94, 24.16)
    fsx = FX + 20
    c.save()
    if t >= 23.04:                                           # the fire place stays behind the fridge
        c.clipRect(skia.Rect.MakeLTRB(-200, 0, W + 200, 1394))
    if t < 24.2:
        logs(c, FX + 26, 1410, fire) if fire > 0.02 else None
    if fire > 0.02:
        flame(c, FX + 26, 1398, 168 * (0.4 + 0.6 * fire) * min(1, 0.5 + (t - 21) * 3), t, fire)
    if 23.0 < t < 23.7:
        steam(c, FX + 26, 1390, t, 1 - (t - 23.0) / 0.7, 6, 0.8)
    c.restore()
    if t >= 23.04 and fk > 0.02:
        fridge(c, fsx, 1404, max(0.02, fk), ramp(t, 23.26, 23.44) * (1 - ramp(t, 23.86, 23.98)), t)
    pk = ramp(t, 24.10, 24.85)
    puddle(c, px, 1408, (150 + 5 * math.sin(TAU * u / 1.25)) * pk, u, pk)
    inventor(c, pose, t if t < 23.6 else u, arms=False)
    inventor_arms(c, pose, "l")
    bot(c, bp, u)
    if t >= 24.02:
        clap_marks(c, bp, u)
    if t < 23.36:                                            # the pan, later thrown aside to the left
        hx, hy = hand_world(pose)
        c.save()
        if toss < 0.35:
            c.translate(hx, hy)
            c.rotate(-20 * e_inout(toss / 0.35))
        else:
            v = (toss - 0.35) / 0.65
            c.translate(lerp(hx, -520, v), hy - 220 * math.sin(math.pi * v * 0.8))
            c.rotate(-20 - 150 * v)
        choc_pan(c, droop, t)
        c.restore()
        if toss <= 0 and droop > 0.3:                        # loose chocolate drops into the fire
            for i in range(3):
                q = ((t - 21.8) * 1.3 + i / 3) % 1.0
                drop_shape(c, hx + 170 + 90 * i, hy + 130 + 130 * droop + 95 * q * q, 11, clamp(4 - 4 * q) * clamp((t - 21.8) * 4),
                           1.3, CH_MID, 0.22)
            steam(c, FX + 40, 1330, t, 0.5 * clamp((t - 21.9) * 3), 5, 0.8)
    if t >= 23.27:
        c.save()
        if t < 23.62:                                        # still on the shelf, the hand slides under it
            hx, hy = hand_world(dict(pose, hr=(232.0, -190.0)))
            px, py = lerp((fsx, 1252.0), (hx + 6, hy - 12), reach)
            dw = 380 * math.cos(1.75 * ramp(t, 23.26, 23.44))
            if dw > 0:                                       # only what the opening door uncovers
                c.clipRect(skia.Rect.MakeLTRB(0, 0, fsx + (190 - dw) * (0.7 + 0.3 * fk), H), True)
        mist(c, px, py, u, 1.0)
        c.save()
        c.translate(px, py)
        c.rotate(2.2 * math.sin(TAU * u / 1.25 - 0.5))
        k = POTS * lerp(0.66, 1.0, liftk)
        c.scale(k, k)
        teapot(c, u, True, True)
        c.restore()
        c.restore()
        drips(c, u, px, py + 8, 1406, 1.0, 24.05 - 25.0)
    inventor_arms(c, pose, "r")
    c.restore()
    chrome(c)
    if t < 23.0:
        txt(c, "Shokolad", W / 2, 398, 120, scale=0.86 + 0.14 * pop(t, 21.0, 0.22), shadow=0.75)
        txt(c, "tova-chi?", W / 2, 522, 120, YELLOW, scale=0.86 + 0.14 * pop(t, 21.0, 0.22), shadow=0.75)
    else:
        s = pop(t, 23.0, 0.28) * (1 + 0.012 * math.sin((t - 23.0) * 8))
        c.save()
        c.translate(W / 2, 454)
        c.scale(s, s)
        c.drawRRect(rr(-420, -112, 420, 112, 60), fill(MINT, 0.35, 22))
        c.drawRRect(rr(-420, -112, 420, 112, 60), fill(MINT))
        txt(c, "Do‘stingizga", -372, -46, 82, NAVY_TOP, "extrabold", "l")
        txt(c, "yuboring", -372, 48, 82, NAVY_TOP, "extrabold", "l")
        d = 7 * math.sin((t - 23.0) * 8)
        c.translate(296 + d, 0 - d * 0.6)
        c.scale(2.3, 2.3)
        c.drawPath(skia.Path().moveTo(-27, -6).lineTo(25, -24).lineTo(8, 27).lineTo(-3, 6).close(), fill(NAVY_TOP))
        c.drawLine(-3, 6, 25, -24, line(MINT, 3.5))
        c.restore()


SCENES = [(3.0, sc1), (7.5, sc2), (11.0, sc3), (15.5, sc4), (21.0, sc5), (99.0, sc6)]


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
    bed = R.synth_music(49.0, sr=SR, bpm=96)[20 * SR:20 * SR + n]
    bed = bed * (0.30 / np.abs(bed).max())
    dim = np.interp(np.arange(n) / SR, [0, 7.46, 7.52, 9.7, 9.95, 25], [1, 1, 0.42, 0.55, 1, 1])
    bed = bed * dim[:, None]                                 # the frozen moment is quieter
    fx = np.zeros((n, 2))
    g = np.random.default_rng(19)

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

    def whoosh(t0, d=0.4, a=0.10):
        put(t0, noise(d, 300, 2600, lambda u: np.sin(np.pi * u) ** 2), a)

    def popfx(t0, f=520, a=0.13, pan=0.5):
        sweep(t0, f, f * 2.0, 0.12, a, 28, pan)

    def bell(t0, f, a=0.08, d=0.9, pan=0.5):
        put(t0, tone([(f, 1), (2 * f, 0.4), (3.01 * f, 0.15)], d, 5), a, pan)

    def thud(t0, a=0.3):
        tt = np.arange(int(0.3 * SR)) / SR
        put(t0, np.sin(TAU * np.cumsum(60 + 110 * np.exp(-tt * 30)) / SR) * np.exp(-tt * 13), a)

    def clap(t0, a):                                         # soft feathery clap
        put(t0, noise(0.075, 700, 2600, lambda u: np.exp(-u * 7) * np.minimum(1, u * 30)), a, 0.66)

    def crack(t0, pan=0.4):
        for k, (dt, a) in enumerate(((0, 0.30), (0.03, 0.18), (0.075, 0.12))):
            put(t0 + dt, noise(0.05, 1800, 7000, lambda u: np.exp(-u * 10)), a, pan)
            put(t0 + dt, tone([(2300 + 500 * k, 1), (3900 + 300 * k, 0.6)], 0.12, 40, 0.001), a * 0.4, pan)

    def smash(t0, pan=0.45):
        for i in range(9):
            put(t0 + 0.018 * i * (1 + g.random()), tone([(2000 + 3000 * g.random(), 1)], 0.16, 26, 0.001),
                0.055, pan + 0.1 * (g.random() - 0.5))
        put(t0, noise(0.12, 1500, 7000, lambda u: np.exp(-u * 7)), 0.10, pan)

    def plip(t0, a=0.05, pan=0.47):
        sweep(t0, 700, 1500, 0.07, a, 34, pan)

    def babble(t0, d, f, a, pan):                            # wordless little voice
        for i in range(int(d / 0.105)):
            f1 = f * (1 + 0.28 * g.random())
            sweep(t0 + i * 0.105, f1, f1 * (1.12 if i % 2 else 0.9), 0.085, a, 9, pan)

    # claps: whole numbers of the clap phase
    ts = np.arange(0, 7.5, 0.001)
    ph = np.array([clap_phase(v) for v in ts])
    for i in range(int(ph[-1]) + 1):
        t0 = float(np.interp(i, ph, ts))
        if 1.05 < t0 < 1.95 or 4.05 < t0 < 5.05 or 5.75 < t0 < 6.35:
            continue
        clap(t0, 0.11 if t0 < 2.2 else 0.15)
    for t0 in (11.25, 11.5625, 11.875, 24.0625, 24.375, 24.6875):
        clap(t0, 0.07 if t0 < 12 else 0.11)
    # drips hitting the puddle
    fall = 0.55 + math.sqrt(2 * 465 / 3300)
    for _, pz, _ in DRIPS:
        for k in range(-1, 22):
            t0 = (k - pz) * 1.25 + fall
            if 0 <= t0 < 7.45 or t0 > 24.95:
                plip(t0)
    # scene 1-2
    popfx(1.3, 420, 0.20, 0.62)
    put(1.3, noise(0.5, 2500, 8000, lambda u: np.exp(-u * 5)), 0.07, 0.6)
    crack(2.2)
    smash(2.2 + 0.62)
    whoosh(2.95, 0.5, 0.08)
    popfx(3.2, 440, 0.13, 0.4)
    babble(3.22, 0.95, 330, 0.050, 0.38)
    popfx(4.2, 560, 0.08, 0.62)
    for i in range(4):
        put(4.28 + i * 0.18, tone([(820, 1)], 0.06, 60, 0.001), 0.05, 0.62)
    popfx(5.0, 620, 0.13, 0.62)
    babble(5.03, 0.72, 620, 0.045, 0.64)
    for i, f in enumerate((784, 988, 1175)):
        bell(5.02 + i * 0.05, f, 0.05, 0.7, 0.6)
    whoosh(5.84, 0.3, 0.10)
    for f in (1319, 1976):
        bell(6.12, f, 0.08, 1.0, 0.4)
    crack(6.8, 0.55)
    popfx(6.9, 420, 0.12, 0.62)
    smash(6.8 + 0.60, 0.55)
    # scene 3: freeze, bend, tick
    sweep(7.5, 900, 90, 0.5, 0.17, 4)
    put(7.5, tone([(1568, 1), (2350, 0.6), (3136, 0.3)], 1.1, 4), 0.05)
    thud(7.83, 0.42)
    for i in range(9):                                       # rubbery creak
        sweep(8.52 + i * 0.062, 210 + 34 * i, 260 + 40 * i, 0.055, 0.085, 6, 0.45)
    for i, f in enumerate((523, 659, 784)):
        bell(8.9 + i * 0.05, f, 0.06)
    sweep(9.34, 300, 1100, 0.40, 0.09, 2.5, 0.55)
    put(9.8, tone([(1750, 1), (2630, 0.6), (4100, 0.25)], 0.25, 22, 0.001), 0.26, 0.6)
    put(9.8, tone([(420, 1)], 0.1, 40, 0.001), 0.16, 0.6)
    for i, f in enumerate((880, 1109, 1319)):
        bell(9.92 + i * 0.07, f, 0.05, 0.9, 0.6)
    put(10.84, noise(0.3, 400, 3000, lambda u: np.exp(-u * 6)), 0.13)
    # scene 4: tea and melting
    bell(11.0, 1760, 0.04, 0.8)
    popfx(11.2, 440, 0.13, 0.4)
    babble(11.22, 0.88, 330, 0.050, 0.38)
    popfx(12.08, 700, 0.08, 0.62)
    pour = noise(0.72, 500, 3200, lambda u: np.minimum(1, u * 9) * np.minimum(1, (1 - u) * 7))
    put(12.72, pour, 0.12, 0.5)
    for i in range(12):
        sweep(12.80 + i * 0.05, 380 + 28 * i + 60 * g.random(), 560 + 30 * i, 0.05, 0.045, 14, 0.5)
    sweep(13.4, 560, 170, 0.95, 0.075, 1.2)
    put(13.4, noise(1.1, 1800, 6500, lambda u: np.sin(np.pi * u) * 0.8), 0.045)
    popfx(13.7, 620, 0.13, 0.62)
    babble(13.72, 0.55, 600, 0.045, 0.64)
    put(14.40, noise(0.28, 250, 1800, lambda u: np.exp(-u * 6)), 0.26)
    sweep(14.40, 330, 120, 0.16, 0.22, 14)
    put(14.58, noise(0.06, 500, 2500, lambda u: np.exp(-u * 8)), 0.22, 0.38)
    for i in range(6):
        sweep(14.72 + i * 0.115, 420 - 14 * i, 330 - 12 * i, 0.075, 0.060, 10, 0.38)
    # scene 5: the machine
    whoosh(15.5, 0.6, 0.12)
    thud(16.2, 0.2)
    for i in range(24):                                      # crank ratchet
        t0 = 16.6 + i * 0.178
        put(t0, tone([(980 if i % 2 else 820, 1), (2100, 0.3)], 0.045, 80, 0.001), 0.045, 0.56)
    popfx(17.0, 500, 0.10)
    popfx(18.2, 700, 0.12, 0.6)
    for q in IN5:
        sweep(q + 0.72, 160, 260, 0.42, 0.10, 2)
        for i, f in enumerate((1047, 1319, 1568)):
            bell(q + 1.16 + i * 0.045, f, 0.06, 0.8, 0.62)
    for i, f in enumerate((1319, 1568, 2093, 2637)):
        bell(20.3 + i * 0.05, f, 0.05, 1.0)
    # scene 6
    popfx(21.0, 420, 0.12)
    put(21.0, noise(2.05, 300, 1500, lambda u: (0.7 + 0.3 * np.sin(u * 160)) * np.minimum(1, (1 - u) * 14)), 0.030)
    for i in range(7):
        plip(21.9 + i * 0.17, 0.035, 0.5)
    sweep(22.2, 520, 430, 0.22, 0.08, 6, 0.62)
    whoosh(22.98, 0.36, 0.14)
    popfx(23.0, 600, 0.12)
    thud(23.26, 0.16)
    put(23.28, noise(0.45, 3000, 9000, lambda u: np.sin(np.pi * u) ** 2), 0.05)
    whoosh(23.6, 0.42, 0.08)
    for i, f in enumerate((1568, 2093, 2637)):
        bell(23.98 + i * 0.05, f, 0.04, 0.9)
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
    """Hook + big melting ice teapot + clapping bot; everything sits inside the central 3:4 crop."""
    s = skia.Surface(W, H)
    c = s.getCanvas()
    base_bg(c, 0.4)
    c.save()
    c.translate(0, -10)
    world(c, 0.0)
    bp = clap_pose(0.0, 1.5, x=846.0, y=1424.0, s=0.98)
    bot(c, bp, 0.0)
    clap_marks(c, bp, 0.03)
    puddle(c, 372, 1436, 330, 0.0)
    mist(c, 372, 1330, 0.3, 1.0, 1.3)
    c.save()
    c.translate(372, 1430)
    c.rotate(-3)
    c.scale(1.32, 1.32)
    teapot(c, 0.33, True, True, 0.0)
    c.restore()
    for x, y, r in ((694, 1262, 15), (98, 1392, 12), (655, 1352, 11)):
        drop_shape(c, x, y, r, 1.0, 1.2)
    c.restore()
    O.DARS = DARS
    im, x, _ = O.chrome_img()
    c.drawImage(im, x, 300)
    txt(c, "Nega AI buni", W / 2, 452, 130, shadow=0.8, weight="black")
    txt(c, "maqtayapti?", W / 2, 598, 130, MINT, shadow=0.8, weight="black")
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
        cuts = [0, 90, 225, 330, 465, 630, nf]               # scene cuts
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
