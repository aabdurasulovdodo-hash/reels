#!/usr/bin/env python3
"""Reel "Kilosi qaysida arzon?": character animation drawn entirely in code.

Usage:
  python3 sigma/arzon_reel.py [draft_dir] [--dars 20]      full render -> reel.mp4 + cover.jpg
  python3 sigma/arzon_reel.py --cover-only
  python3 sigma/arzon_reel.py --stills 0,3.5,6.2 --out DIR    full-size PNG frames
  python3 sigma/arzon_reel.py --sheet 0,25,0.5 --out DIR      contact sheet (from,to,step)

Needs: pip install skia-python.  Helpers come from toti_reel.py / ot_reel.py / reel.py (untouched).
Times and strings follow ssenariy.md of the draft.  World units are screen pixels; characters have
their origin between the feet, y up is negative.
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
from ot_reel import (SR, TAU, base_bg, blinker, fill, limb, line, mix, pop, rnd, rr, spline, txt,  # noqa: E402
                     union, vgrad)
from reel import (FPS, H, MINT, NAVY_TOP, RED, VIOLET, VIOLET_LIGHT, W, WHITE, YELLOW,  # noqa: E402
                  clamp, e_back, e_inout, e_out)
from toti_reel import (INK, PINK, blend, bump, decay, draw_mouth, drop_shape, lerp, oval, poly,  # noqa: E402
                       radial, ramp, star4, tube)

DUR = 25.0
DRAFT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "drafts", "2027-01-09_qaysi_arzon_reel")
DARS = 20
CUTS = [0, 3.5, 7.5, 11.5, 16.0, 21.0, 25.0]

FUR_HI, FUR, FUR_LO = (240, 176, 112), (206, 130, 76), (150, 84, 58)
CREAM, CREAM_LO = (255, 240, 214), (240, 204, 166)
PAW, PAW_LO = (255, 190, 170), (226, 134, 124)
APRON_HI, APRON, APRON_LO = (112, 190, 255), (58, 134, 240), (36, 84, 196)
SACK_HI, SACK, SACK_LO = (255, 251, 238), (240, 226, 200), (194, 166, 156)
SEAM = (170, 138, 128)
TAG_HI, TAG_LO = (255, 230, 120), (252, 196, 52)


def clip(c, path):
    c.save()
    c.clipPath(path, True)


def path_oval(x, y, rx, ry):
    p = skia.Path()
    p.addOval(oval(x, y, rx, ry))
    return p


def rrp(x0, y0, x1, y1, r):
    p = skia.Path()
    p.addRRect(rr(x0, y0, x1, y1, r))
    return p


# ================================================================ rice bowl, tags
def bowl(c, x, y, s=1.0, k=1.0):
    """Same bowl everywhere; origin bottom centre, 96 px wide; k = amount of rice 0..1."""
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.drawOval(oval(0, 1, 40, 6), fill((8, 10, 34), 0.45, 4))
    c.drawOval(oval(0, -44, 47, 11), fill((60, 44, 140)))
    if k > 0.02:
        h = 34 * k
        heap = spline([(-41, -43), (-30, -43 - h * 0.62), (-8, -44 - h), (14, -44 - h * 0.96), (32, -43 - h * 0.55),
                       (41, -43), (0, -35)])
        c.drawPath(heap, fill(WHITE, shader=vgrad(-46 - h, -36, [WHITE, (250, 246, 236), (214, 206, 222)])))
        clip(c, heap)
        for i in range(26):
            a, b, d, *_ = rnd("rice", i)
            gx, gy = -40 + 80 * a, -40 - 36 * b * k
            q = (d - 0.5) * 2.4
            c.drawLine(gx, gy, gx + 8 * math.cos(q), gy + 8 * math.sin(q), line((186, 176, 204), 2.6, 0.65))
        c.restore()
    b = skia.Path().moveTo(-48, -45)
    b.cubicTo(-46, -14, -28, -3, -19, -3)
    b.lineTo(19, -3)
    b.cubicTo(28, -3, 46, -14, 48, -45)
    b.quadTo(0, -27, -48, -45)
    b.close()
    c.drawPath(b, fill(WHITE, shader=vgrad(-46, 0, [(92, 236, 196), MINT, (20, 150, 140)])))
    clip(c, b)
    c.drawPath(spline([(-46, -26), (0, -9), (46, -26)], False), line(WHITE, 5, 0.75))
    c.drawPath(spline([(-39, -38), (-35, -22), (-25, -10)], False), line(WHITE, 7, 0.45, 3))
    c.restore()
    c.drawRRect(rr(-19, -5, 19, 1, 3), fill((16, 120, 120)))
    c.restore()


def scribble(c, x0, x1, y, h, color, seed, n=2):
    """Unreadable tiny lines where a photo has text."""
    for j in range(n):
        yy = y + (j - (n - 1) / 2) * h
        x = x0
        i = 0
        while x < x1 - 6:
            w = 12 + 24 * rnd("scr" + seed, i + 9 * j)[0]
            c.drawLine(x, yy, min(x1, x + w), yy, line(color, h * 0.36, 0.75))
            x += w + 13
            i += 1


def tag(c, x, y, w, h, text=None, size=60, lit=0.0, color=None, rot=0.0, peg=False, cuts=0, tcolor=NAVY_TOP):
    """Price card centred on (x, y).  text None = blank, "~" = scribble."""
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    r = min(16, h * 0.24)
    if lit > 0:
        c.drawRRect(rr(-w / 2, -h / 2, w / 2, h / 2, r), line(color or YELLOW, 26, 0.75 * lit, 18))
    c.drawRRect(rr(-w / 2, -h / 2 + 5, w / 2, h / 2 + 7, r), fill((60, 26, 40), 0.45, 5))
    hi, lo = (TAG_HI, TAG_LO) if color is None else (mix(color, WHITE, 0.35), color)
    c.drawRRect(rr(-w / 2, -h / 2, w / 2, h / 2, r), fill(WHITE, shader=vgrad(-h / 2, h / 2, [hi, lo])))
    c.drawRRect(rr(-w / 2 + 3, -h / 2 + 3, w / 2 - 3, h / 2 - 3, r * 0.8), line(WHITE, 3, 0.55))
    for i in range(1, cuts + 1):
        yy = -h / 2 + h * i / (cuts + 1)
        c.drawLine(-w / 2 + 6, yy, w / 2 - 6, yy, line((160, 96, 20), 3, 0.6, dash=[9, 9]))
    if text == "~":
        scribble(c, -w * 0.32, w * 0.32, 0, h * 0.30, (120, 74, 40), "t", 2)
    elif text:
        txt(c, text, 0, 1, size, tcolor, "black" if size > 80 else "extrabold")
    if peg:
        for sx in (-1, 1):
            px = sx * (w / 2 - 22)
            c.drawRRect(rr(px - 8, -h / 2 - 19, px + 8, -h / 2 + 13, 5), fill((14, 110, 110)))
            c.drawRRect(rr(px - 8, -h / 2 - 21, px + 6, -h / 2 + 11, 5), fill(MINT))
            c.drawLine(px - 6, -h / 2 - 5, px + 4, -h / 2 - 5, line((14, 110, 110), 3))
    c.restore()


# ================================================================ sacks
SHY = dict(x=0.0, y=0.0, s=1.0, hop=0.0, sq=0.0, lean=0.0, slump=0.0, look=(0.2, -0.2), lid=0.0, happy=0.0,
           brow=(0.7, 0.8), smile=0.6, open=0.0, blush=1.0, al=((-160, -212), (-64, -262)),
           ar=((160, -212), (64, -262)), toes=1.0, bulge=0.0)
PROUD = dict(SHY, look=(-0.4, 0.0), brow=(0.5, -0.8), smile=1.0, blush=0.35, al=((-194, -238), (-146, -166)),
             ar=((194, -238), (146, -166)), toes=0.0)

FULL = [(-44, -374), (-92, -356), (-126, -300), (-136, -210), (-138, -120), (-126, -56), (-70, -40), (0, -37),
        (70, -40), (126, -56), (138, -120), (136, -210), (126, -300), (92, -356), (44, -374), (0, -378)]
FLAT = [(-30, -268), (-78, -258), (-122, -226), (-146, -170), (-158, -108), (-150, -58), (-80, -40), (0, -37),
        (80, -40), (150, -58), (158, -108), (146, -170), (126, -232), (86, -272), (40, -282), (4, -278)]


def sack_tf(c, p):
    c.translate(p["x"], p["y"])
    c.scale(p["s"], p["s"])
    c.translate(0, -p["hop"])
    c.rotate(p["lean"])
    c.scale(1 + p["sq"] * 0.6, 1 - p["sq"])


def sack_arm(c, sh, el, hand, bulge=0.0):
    nodes = [(*sh, 36), ((sh[0] + el[0]) / 2, (sh[1] + el[1]) / 2 - 10 * bulge, 36 + 30 * bulge), (*el, 34),
             ((el[0] + hand[0]) / 2, (el[1] + hand[1]) / 2, 30 + 6 * bulge), (*hand, 30)]
    a = tube(nodes)
    y0, y1 = min(sh[1], el[1], hand[1]) - 20, max(sh[1], el[1], hand[1]) + 20
    c.drawPath(a, fill((60, 30, 60), 0.35, 7))
    c.drawPath(a, line(SEAM, 5, 0.75))
    c.drawPath(a, fill(WHITE, shader=vgrad(y0, y1, [SACK_HI, SACK, mix(SACK, SACK_LO, 0.6)])))
    dx, dy = hand[0] - el[0], hand[1] - el[1]
    q = math.hypot(dx, dy) or 1
    dx, dy = dx / q, dy / q
    mitt = union(path_oval(hand[0] + dx * 6, hand[1] + dy * 6, 23, 23),
                 path_oval(hand[0] + dy * 19, hand[1] - dx * 19, 11, 11))
    c.drawPath(mitt, line(SEAM, 5, 0.8))
    c.drawPath(mitt, fill(WHITE, shader=radial(hand[0] - 6, hand[1] - 8, 40, [WHITE, SACK, SACK_LO])))
    c.drawPath(limb([(hand[0] - dx * 15 - dy * 13, hand[1] - dy * 15 + dx * 13, 7),
                     (hand[0] - dx * 15 + dy * 13, hand[1] - dy * 15 - dx * 13, 7)]), fill(VIOLET_LIGHT))


def sack(c, p, t, weight=None, price=None, front=True, glare=0.0, bowl_mid=False, arms="lr"):
    """weight: text on the printed panel, "~" scribble; price: False = no tag, None = blank tag."""
    f = p["slump"]
    s = p["s"]
    c.save()
    c.translate(p["x"], p["y"])
    c.scale(s, s)
    c.drawOval(oval(0, 4, 140 * (1 - min(p["hop"], 300) / 500), 17), fill((8, 10, 34), 0.5 * (1 - min(p["hop"], 300) / 330), 8))
    c.restore()
    c.save()
    sack_tf(c, p)
    # legs
    tw = p["toes"]
    for sx in (-1, 1):
        x = sx * (56 - 14 * tw)
        c.drawPath(limb([(sx * 56, -60, 36), (x, -24, 30)]), fill(mix(SACK, SACK_LO, 0.55)))
        d = sx * (14 - 26 * tw)
        shoe = spline([(x - 24, -26), (x + 24, -26), (x + d + 32, -12), (x + d + 32, 0), (x + d - 32, 0), (x + d - 32, -12)])
        c.drawPath(shoe, fill(WHITE, shader=vgrad(-28, 0, [VIOLET_LIGHT, VIOLET, (76, 48, 170)])))
        c.drawRRect(rr(x + d - 33, -7, x + d + 33, 2, 5), fill(WHITE, 0.9))
    pts = [lerp(a, b, f) for a, b in zip(FULL, FLAT)]
    body = spline(pts)
    ny = lerp(-374, -274, f)
    nx = 8 * f
    # neck: gathered cloth above the string
    fl = 26 * f
    top = spline([(nx - 32, ny + 8), (nx - 26, ny - 14), (nx - 58 + fl, ny - 50 + fl), (nx - 24 + fl, ny - 46 + fl * 0.6),
                  (nx + fl, ny - 62 + fl), (nx + 26 + fl * 1.4, ny - 46 + fl * 0.8), (nx + 60 + fl, ny - 48 + fl * 1.5),
                  (nx + 26, ny - 14), (nx + 32, ny + 8)])
    c.drawPath(top, line(SEAM, 5, 0.8))
    c.drawPath(top, fill(WHITE, shader=vgrad(ny - 60, ny + 8, [SACK_HI, SACK, SACK_LO])))
    for dx in (-24, -4, 20):
        c.drawLine(nx + dx * 0.6, ny - 14, nx + dx * 1.3 + fl, ny - 38 + fl * 0.7, line(SEAM, 3, 0.5))
    c.drawPath(body, line(SEAM, 6, 0.8))
    c.drawPath(body, fill(WHITE, shader=radial(-40, ny + 80, 380, [SACK_HI, SACK, mix(SACK, SACK_LO, 0.45), SACK_LO],
                                               [0, 0.45, 0.72, 1])))
    clip(c, body)
    for y in range(-372, -30, 13):                           # woven cloth
        c.drawLine(-170, y, 170, y, line(SEAM, 1.4, 0.16))
    for x in range(-156, 170, 13):
        c.drawLine(x, -390, x, -30, line(SEAM, 1.4, 0.13))
    c.drawRect(skia.Rect.MakeLTRB(-180, -62, 180, -54), fill(VIOLET, 0.75))
    c.save()
    c.translate(-13, -10)
    c.drawPath(body, line((120, 60, 110), 26, 0.30, 12))
    c.restore()
    c.drawPath(spline([(pts[11][0] + 2, -330 + 90 * f), (pts[10][0] + 2, -190), (pts[9][0] - 4, -60)], False),
               line(VIOLET_LIGHT, 11, 0.7, 6))
    for dx in (-52, -26, 30, 56):                            # folds under the string
        c.drawPath(spline([(nx + dx * 0.4, ny + 6), (nx + dx * 0.8, ny + 26), (nx + dx * 1.25, ny + 48)], False),
                   line(SEAM, 4, 0.45, 1))
    if f > 0.1:                                              # empty cloth wrinkles
        for y0, w in ((-122, 118), (-92, 130)):
            c.drawPath(spline([(-w, y0 - 8), (-w * 0.75, y0 + 6), (-w * 0.66, y0 - 6)], False), line(SEAM, 5, 0.6 * f, 1))
            c.drawPath(spline([(w, y0 - 8), (w * 0.75, y0 + 6), (w * 0.66, y0 - 6)], False), line(SEAM, 5, 0.6 * f, 1))
    c.restore()
    c.drawPath(limb([(nx - 34, ny + 2, 13), (nx, ny + 7, 15), (nx + 34, ny + 2, 13)]), fill(VIOLET))
    c.drawPath(limb([(nx - 32, ny, 4), (nx, ny + 4, 5), (nx + 32, ny, 4)]), fill(VIOLET_LIGHT))
    # printed panel with the rice picture and the weight
    pk = 1 - 0.30 * f
    c.save()
    c.translate(0, lerp(-196, -136, f))
    c.scale(1 + 0.06 * f, pk)
    c.rotate(-3 * f)
    c.drawRRect(rr(-116, -48, 116, 48, 20), fill(WHITE, shader=vgrad(-48, 48, [(140, 100, 246), VIOLET, (92, 58, 200)])))
    c.drawRRect(rr(-111, -43, 111, 43, 16), line(WHITE, 3, 0.5))
    if bowl_mid:
        bowl(c, 0, 33, 0.86 - 0.12 * f)
    else:
        bowl(c, -71, 30, 0.70)
    if glare:                                                # shiny spot beside the digit, under the glyph
        for r, a in ((30, 0.30), (17, 0.55)):
            c.drawOval(oval(-33, 21, r * 1.1, r * 0.72), fill((214, 200, 255), a * glare, 7))
    if weight == "~":
        scribble(c, -22, 92, 0, 30, WHITE, "w", 2)
    elif weight:
        txt(c, weight, 36, 0, 61, WHITE, "black")
    if glare:
        k = 0.6 + 0.4 * math.sin(t * 7)
        star4(c, -37, 33, 17 * k + 5, 0.95 * glare)
    c.restore()
    # face
    lx, ly = p["look"][0] * 9, p["look"][1] * 6
    fy = lerp(-300, -220, f)
    for sx in (-1, 1):
        c.drawOval(oval(lx + sx * 66, fy + 21 + ly, 19, 12), fill((255, 96, 110), 0.55 * p["blush"], 6))
        x, y = lx + sx * 38, fy + ly
        if p["happy"] > 0.5:
            c.drawPath(spline([(x - 15, y + 6), (x, y - 9), (x + 15, y + 6)], False), line(INK, 7.5))
        else:
            k = max(0.10, 1 - p["lid"])
            c.drawOval(oval(x, y, 11.5, 14.5 * k), fill(INK))
            if k > 0.45:
                c.drawCircle(x + 3 + p["look"][0] * 2, y - 5, 4.4, fill(WHITE))
                c.drawCircle(x - 3, y + 6, 2, fill(WHITE, 0.7))
        bu, bt = p["brow"]
        c.drawPath(spline([(x - 15, y - 24 - 8 * bu - sx * 8 * bt), (x, y - 28 - 8 * bu), (x + 15, y - 24 - 8 * bu + sx * 8 * bt)],
                          False), line((120, 80, 84), 7))
    draw_mouth(c, lx, fy + 25 + ly, p["smile"] * (1.0 if p["open"] >= 0.13 else 0.62), p["open"] * 0.55, 17)
    if price is not False and front:
        tag(c, 0, lerp(-100, -74, f), 244, 84, price, 60, peg=True)
    if front:
        dy = 86 * f
        sh = lerp(116, 128, f)
        if "l" in arms:
            sack_arm(c, (-sh, -282 + dy), *p["al"], p["bulge"])
        if "r" in arms:
            sack_arm(c, (sh, -282 + dy), *p["ar"], p["bulge"])
    c.restore()


def idle_small(t, **kw):
    b = math.sin(TAU * t / 1.25)
    p = dict(SHY, sq=0.010 * b, lean=1.2 * math.sin(TAU * t / 2.5), look=(0.45 + 0.2 * math.sin(TAU * t / 2.5), -0.3))
    p.update(kw)
    return p


def idle_big(t, **kw):
    b = math.sin(TAU * t / 1.25 + 0.0)
    p = dict(PROUD, sq=-0.010 * b, lean=0.8 * math.sin(TAU * t / 2.5))
    p.update(kw)
    return p


FLEX = dict(al=((-184, -276), (-148, -358)), ar=((184, -276), (148, -358)), bulge=1.0, happy=1.0, open=0.7)
SAD = dict(slump=1.0, look=(0.0, 0.9), brow=(0.9, 1.3), smile=-1.0, open=0.0, blush=0.3, happy=0.0,
           al=((-176, -136), (-158, -76)), ar=((176, -136), (158, -76)))


# ================================================================ Og'maxon
HAM = dict(x=0.0, y=0.0, s=1.0, hop=0.0, sq=0.0, lean=0.0, hrot=0.0, look=(0.0, 0.0), lid=0.0, happy=0.0,
           brow=(0.4, 0.0), smile=0.7, open=0.0, cheek=0.3, al=((-176, -196), (-150, -126)),
           ar=((176, -196), (150, -126)), ears=0.0, feet=0.0)
THINK = dict(al=((-66, -206), (-30, -304)), brow=(0.8, 0.7), smile=0.1)


def ham_tf(c, p):
    c.translate(p["x"], p["y"])
    c.scale(p["s"], p["s"])
    c.translate(0, -p["hop"])
    c.rotate(p["lean"])
    c.scale(1 + p["sq"] * 0.6, 1 - p["sq"])


def ham_pt(p, q):
    x, y = q[0] * (1 + p["sq"] * 0.6), q[1] * (1 - p["sq"])
    a = math.radians(p["lean"])
    return (p["x"] + p["s"] * (x * math.cos(a) - y * math.sin(a)),
            p["y"] + p["s"] * (x * math.sin(a) + y * math.cos(a) - p["hop"]))


def ham_loc(p, X, Y):
    """Screen point -> the hamster's own coordinates (lean and squash ignored)."""
    return (X - p["x"]) / p["s"], (Y - p["y"]) / p["s"] + p["hop"]


def ham_arm(c, sh, el, hand, layer="all"):
    a = tube([(*sh, 60), (*el, 54), (*hand, 44)])
    dx, dy = hand[0] - el[0], hand[1] - el[1]
    q = math.hypot(dx, dy) or 1
    dx, dy = dx / q, dy / q
    paw = path_oval(hand[0] + dx * 8, hand[1] + dy * 8, 25, 25)
    toes = [path_oval(hand[0] + dx * 26 + dy * k * 14, hand[1] + dy * 26 - dx * k * 14, 9.5, 9.5) for k in (-1, 0, 1)]
    if layer != "paw":
        y0, y1 = min(sh[1], el[1], hand[1]) - 26, max(sh[1], el[1], hand[1]) + 26
        c.drawPath(a, fill((60, 20, 40), 0.35, 8))
        c.drawPath(a, line(FUR_LO, 5, 0.8))
        c.drawPath(a, fill(WHITE, shader=vgrad(y0, y1, [FUR_HI, FUR, mix(FUR, FUR_LO, 0.5)])))
    g = union(paw, *toes)
    c.drawPath(g, line(PAW_LO, 5, 0.9))
    c.drawPath(g, fill(WHITE, shader=radial(hand[0] - 5, hand[1] - 7, 40, [(255, 222, 206), PAW, PAW_LO])))


def ham_arms(c, p, which="lr", layer="all"):
    c.save()
    ham_tf(c, p)
    if "l" in which:
        ham_arm(c, (-108, -286), *p["al"], layer)
    if "r" in which:
        ham_arm(c, (108, -286), *p["ar"], layer)
    c.restore()


def net_bag(c, t):
    """String bag on the strap, by his left side (screen left)."""
    b = spline([(-186, -196), (-140, -206), (-108, -170), (-104, -110), (-140, -66), (-186, -70), (-214, -116), (-208, -168)])
    c.drawPath(b, fill((26, 40, 100), 0.55))
    for x, y, r, cc in ((-178, -108, 30, (255, 112, 92)), (-136, -112, 28, (126, 214, 104)), (-160, -150, 26, (255, 176, 64))):
        c.drawCircle(x, y, r, fill(WHITE, shader=radial(x - 9, y - 10, r * 1.5, [mix(cc, WHITE, 0.55), cc, mix(cc, INK, 0.4)])))
    clip(c, b)
    for i in range(-9, 10):
        c.drawLine(-160 + i * 24 - 90, -210, -160 + i * 24 + 90, -60, line((214, 255, 240), 3.4, 0.85))
        c.drawLine(-160 + i * 24 + 90, -210, -160 + i * 24 - 90, -60, line((214, 255, 240), 3.4, 0.85))
    c.restore()
    c.drawPath(b, line(MINT, 6))
    c.drawPath(limb([(-190, -194, 10), (-146, -206, 12), (-112, -176, 10)]), fill(MINT))


def hamster(c, p, t, arms="lr", bag=True, shade=True):
    c.save()
    c.translate(p["x"], p["y"])
    c.scale(p["s"], p["s"])
    if shade:
        h = min(p["hop"], 400)
        c.drawOval(oval(0, 6, 150 * (1 - h / 700), 20), fill((8, 10, 34), 0.5 * (1 - h / 440), 9))
    c.restore()
    c.save()
    ham_tf(c, p)
    for sx in (-1, 1):                                       # feet
        ft = spline([(sx * 62 - 44, -20), (sx * 62 - 20, -40), (sx * 62 + 20, -40), (sx * 62 + 44, -20), (sx * 62 + 38, 0),
                     (sx * 62 - 38, 0)])
        c.drawPath(ft, line(PAW_LO, 5))
        c.drawPath(ft, fill(WHITE, shader=vgrad(-40, 0, [(255, 216, 200), PAW, PAW_LO])))
        for k in (-1, 1):
            c.drawLine(sx * 62 + k * 13, -14, sx * 62 + k * 14, -3, line(PAW_LO, 4))
    body = spline([(0, -384), (90, -352), (142, -262), (156, -150), (128, -58), (62, -26), (0, -22), (-62, -26), (-128, -58),
                   (-156, -150), (-142, -262), (-90, -352)])
    c.drawPath(body, line(FUR_LO, 6, 0.85))
    c.drawPath(body, fill(WHITE, shader=radial(-40, -270, 300, [FUR_HI, FUR, FUR_LO])))
    clip(c, body)
    c.drawOval(oval(0, -190, 104, 176), fill(CREAM, 0.95, 5))
    # apron
    ap = spline([(-74, -308), (0, -300), (74, -308), (92, -236), (140, -206), (152, -120), (136, -56), (0, -40), (-136, -56),
                 (-152, -120), (-140, -206), (-92, -236)])
    c.drawPath(ap, fill((40, 20, 60), 0.35, 7))
    c.drawPath(ap, fill(WHITE, shader=vgrad(-310, -40, [APRON_HI, APRON, APRON_LO])))
    c.drawPath(ap, line(WHITE, 5, 0.65))
    c.drawPath(spline([(-150, -200), (0, -184), (150, -200)], False), line(APRON_LO, 13, 0.9))
    pk = spline([(-58, -156), (0, -152), (58, -156), (56, -100), (30, -80), (-30, -80), (-56, -100)])
    c.drawPath(pk, fill(mix(APRON, APRON_HI, 0.45)))
    c.drawPath(pk, line(WHITE, 4, 0.8, dash=[9, 8]))
    bowl(c, 0, -92, 0.62)
    c.drawPath(spline([(132, -300), (158, -160), (128, -54)], False), line(VIOLET_LIGHT, 13, 0.6, 7))
    c.restore()
    for sx in (-1, 1):
        c.drawPath(limb([(sx * 74, -302, 13), (sx * 94, -350, 14)]), fill(APRON_LO))
    if bag:
        c.drawPath(limb([(98, -350, 11), (0, -258, 12), (-128, -196, 11)]), fill((14, 120, 118)))
        c.drawPath(limb([(98, -353, 7), (0, -261, 8), (-128, -199, 7)]), fill(MINT))
        net_bag(c, t)
    # ---- head
    c.save()
    c.translate(0, -350)
    c.rotate(p["hrot"])
    c.translate(0, 350)
    lx, ly = p["look"][0] * 17, p["look"][1] * 10
    ck = p["cheek"]
    for sx in (-1, 1):
        ex, ey = sx * 98 - lx * 0.35, -552 + 5 * p["ears"] * sx
        c.drawCircle(ex, ey, 43, line(FUR_LO, 6, 0.85))
        c.drawCircle(ex, ey, 43, fill(WHITE, shader=vgrad(ey - 43, ey + 43, [FUR_HI, FUR_LO])))
        c.drawCircle(ex + sx * 2, ey + 3, 26, fill(WHITE, shader=vgrad(ey - 26, ey + 30, [PAW_LO, PAW])))
    head = spline([(0, -582), (84, -562), (140, -494), (150, -420), (126, -348), (66, -312), (0, -304), (-66, -312),
                   (-126, -348), (-150, -420), (-140, -494), (-84, -562)])
    chk = [path_oval(sx * (106 + 20 * ck) + lx * 0.4, -394 + ly * 0.4, 60 + 26 * ck, 58 + 20 * ck) for sx in (-1, 1)]
    c.drawPath(head, fill((40, 16, 40), 0.30, 9))
    c.drawPath(union(head, *chk), line(FUR_LO, 6, 0.85))
    c.drawPath(head, fill(WHITE, shader=radial(-40, -510, 290, [FUR_HI, FUR, mix(FUR, FUR_LO, 0.8)])))
    clip(c, head)
    st = spline([(lx * 0.8 - 17, -600), (lx * 0.8 + 17, -600), (lx + 11, -520), (lx, -478), (lx - 11, -520)])
    c.drawPath(st, fill(FUR_LO, 0.9))
    c.drawPath(spline([(lx - 96, -404), (lx - 74, -470), (lx - 34, -478), (lx, -446), (lx + 34, -478), (lx + 74, -470),
                       (lx + 96, -404), (lx + 60, -290), (lx - 60, -290)]), fill(CREAM))
    c.drawPath(spline([(-118, -494), (-84, -544), (-36, -566)], False), line(WHITE, 15, 0.45, 6))
    c.restore()
    for sx, q in zip((-1, 1), chk):
        x = sx * (106 + 20 * ck) + lx * 0.4
        c.drawPath(q, fill(WHITE, shader=radial(x - 16, -418 + ly * 0.4, 96 + 26 * ck, [WHITE, CREAM, CREAM_LO])))
        c.drawOval(oval(x + sx * 4, -384 + ly * 0.4, 27, 17), fill((255, 104, 112), 0.5, 7))
    muz = union(path_oval(lx - 23, -378 + ly, 31, 25), path_oval(lx + 23, -378 + ly, 31, 25))
    if p["open"] < 0.07:
        for sx in (-1, 1):                                   # two front teeth under the muzzle
            c.drawRRect(rr(lx + sx * 8.5 - 8, -366 + ly, lx + sx * 8.5 + 8, -338 + ly, 5), fill(WHITE))
            c.drawRRect(rr(lx + sx * 8.5 - 8, -366 + ly, lx + sx * 8.5 + 8, -338 + ly, 5), line(CREAM_LO, 3))
    else:
        draw_mouth(c, lx, -362 + ly, p["smile"], p["open"], 24)
    c.drawPath(muz, fill((150, 80, 60), 0.28, 5))
    c.drawPath(muz, fill(WHITE, shader=vgrad(-404 + ly, -352 + ly, [WHITE, CREAM])))
    sm = p["smile"]
    for sx in (-1, 1):
        c.drawPath(spline([(lx, -380 + ly), (lx + sx * 14, -365 + ly - max(0, -sm) * 4), (lx + sx * 33, -369 + ly - 9 * sm)],
                          False), line(INK, 5.5))
    ns = spline([(lx - 17, -404 + ly), (lx, -409 + ly), (lx + 17, -404 + ly), (lx, -386 + ly)])
    c.drawPath(ns, fill(PINK))
    c.drawCircle(lx - 5, -402 + ly, 4, fill(WHITE, 0.85))
    for sx in (-1, 1):
        x, y = lx + sx * 53, -446 + ly
        if p["happy"] > 0.5:
            c.drawPath(spline([(x - 21, y + 8), (x, y - 13), (x + 21, y + 8)], False), line(INK, 10))
        else:
            k = max(0.08, 1 - p["lid"])
            c.drawOval(oval(x, y, 20, 25 * k), fill(INK))
            if k > 0.4:
                qx, qy = p["look"][0] * 5, p["look"][1] * 4
                c.drawOval(oval(x + qx * 0.5, y + 10 * k, 11, 8), fill((130, 82, 60), 0.75, 3))
                c.drawCircle(x + 6 + qx * 0.6, y - 9 + qy, 7.5, fill(WHITE))
                c.drawCircle(x - 7 + qx * 0.6, y + 8 + qy, 3.4, fill(WHITE, 0.85))
        bu, bt = p["brow"]
        c.drawPath(limb([(x - 21, y - 40 - 13 * bu - sx * 9 * bt, 8), (x, y - 46 - 13 * bu, 11),
                         (x + 21, y - 40 - 13 * bu + sx * 9 * bt, 8)]), fill(FUR_LO))
    c.restore()
    c.restore()
    ham_arms(c, p, arms)


def idle_ham(t, **kw):
    """He turns his head from one sack to the other (2.5 s), cheeks breathe (1.25 s)."""
    a = math.sin(TAU * t / 2.5)
    k = math.copysign(abs(a) ** 0.75, a)
    p = dict(HAM, **THINK)
    p.update(look=(-k, 0.25 * abs(k)), hrot=-6 * k, cheek=0.45 - 0.35 * math.cos(TAU * t / 1.25), sq=0.008 * math.sin(TAU * t / 1.25),
             ears=0.8 * math.sin(TAU * t / 1.25))
    p.update(kw)
    return p


# ================================================================ AI helper: violet one-eyed cloud
def cloud(c, x, y, s, t, look=(0.0, 0.0), squint=0.0, lid=0.0, mouth=0.0, sq=0.0, tail=None, brow=0.0, smile=1.0):
    """tail = world point where the wisp leaves the phone."""
    if s < 0.02:
        return
    y = y + 7 * s * math.sin(TAU * t / 1.25)
    if tail:
        mx, my = (x + tail[0]) / 2, (y + tail[1]) / 2 + 40 * s
        w = limb([(tail[0], tail[1], 14 * s), (mx, my, 40 * s), (x, y + 40 * s, 92 * s)])
        c.drawPath(w, line(VIOLET_LIGHT, 14, 0.4, 10))
        c.drawPath(w, fill(WHITE, shader=vgrad(y, tail[1] + 1, [(150, 108, 250), (196, 170, 255)])))
    c.save()
    c.translate(x, y)
    c.scale(s * (1 + sq * 0.6), s * (1 - sq))
    wob = [3 * math.sin(TAU * t / 1.25 + i) for i in range(8)]
    lobes = [(0, 0, 96), (-76, 22, 54), (78, 20, 56), (-52, -52, 56), (22, -76, 56), (66, -42, 46), (-34, 58, 52), (38, 56, 54)]
    p = union(*[path_oval(a, b, r + w, r + w) for (a, b, r), w in zip(lobes, wob)])
    c.drawPath(p, line(VIOLET_LIGHT, 22, 0.55, 18))
    c.drawPath(p, fill(WHITE, shader=radial(-34, -50, 210, [(206, 184, 255), (150, 108, 250), (104, 62, 214)])))
    clip(c, p)
    c.save()
    c.translate(-10, -12)
    c.drawPath(p, line((64, 24, 150), 24, 0.38, 12))
    c.restore()
    c.drawPath(spline([(-88, -30), (-68, -84), (-20, -112)], False), line(WHITE, 14, 0.55, 5))
    c.restore()
    for sx in (-1, 1):
        c.drawOval(oval(sx * 72, 42, 17, 11), fill((255, 120, 180), 0.6, 5))
    c.drawOval(oval(0, -8, 57, 57), fill((60, 24, 140), 0.55, 4))
    eye = path_oval(0, -10, 53, 53)
    clip(c, eye)
    c.drawPath(eye, fill(WHITE, shader=vgrad(-64, 44, [(226, 226, 250), WHITE])))
    ix, iy = look[0] * 23, -10 + look[1] * 20
    c.drawCircle(ix, iy, 30, fill(WHITE, shader=radial(ix, iy + 10, 34, [(130, 250, 216), MINT, (16, 130, 130)])))
    c.drawCircle(ix, iy, 16, fill(INK))
    c.drawCircle(ix + 9, iy - 11, 8, fill(WHITE))
    k = max(squint, lid)
    if k > 0:
        lc = mix((150, 108, 250), (104, 62, 214), 0.35)
        yt, yb = -64 + 48 * k * 1.05, 44 - (34 * squint if lid < squint else 46 * lid)
        c.drawRect(skia.Rect.MakeLTRB(-70, -90, 70, yt), fill(lc))
        c.drawRect(skia.Rect.MakeLTRB(-70, yb, 70, 80), fill(lc))
        c.drawLine(-70, yt, 70, yt, line(INK, 6))
        c.drawLine(-70, yb, 70, yb, line(INK, 4, 0.7))
    c.restore()
    c.drawPath(limb([(-36, -80 - 6 * brow, 8), (0, -88 - 10 * brow, 12), (36, -80 + 10 * brow, 8)]), fill((70, 34, 160)))
    draw_mouth(c, 0, 66, smile, mouth, 17)
    c.restore()


# ================================================================ world, chrome
FLOOR = 1312


def jar(c, x, y, w, h, cc):
    c.drawRRect(rr(x - w / 2, y - h, x + w / 2, y, w * 0.24), fill(cc))
    c.drawRRect(rr(x - w * 0.4, y - h - 14, x + w * 0.4, y - h + 4, 6), fill(mix(cc, WHITE, 0.10)))
    c.drawRRect(rr(x - w * 0.34, y - h * 0.62, x + w * 0.34, y - h * 0.26, 6), fill(mix(cc, WHITE, 0.09)))


@lru_cache(maxsize=1)
def world_pic():
    """Dim night grocery: shelves left and right, round window glow, tiled floor (static, cached)."""
    rec = skia.PictureRecorder()
    c = rec.beginRecording(skia.Rect.MakeLTRB(-400, -200, W + 400, H + 500))
    c.drawCircle(530, 930, 430, fill(VIOLET, 0.20, 60))
    c.drawCircle(530, 930, 350, fill(WHITE, 0.60, shader=vgrad(570, 1290, [(104, 78, 206), (62, 52, 150), (34, 34, 100)])))
    c.drawCircle(530, 930, 350, line(VIOLET_LIGHT, 5, 0.22))
    for side in (0, 1):
        x0, x1 = ((-40, 150), (930, 1120))[side]
        c.drawRect(skia.Rect.MakeLTRB(x0, 700, x1, FLOOR), fill((22, 27, 74)))
        for j, y in enumerate((880, 1080, 1290)):
            for i in range(4):
                a, b, d, *_ = rnd(f"jar{side}{j}", i)
                jar(c, x0 + 30 + i * 46, y - 6, 34 + 10 * a, 66 + 60 * b, mix((36, 42, 104), (56, 42, 122), d))
            c.drawRect(skia.Rect.MakeLTRB(x0, y - 6, x1, y + 8), fill((44, 50, 118)))
    c.drawRect(skia.Rect.MakeLTRB(-400, FLOOR, W + 400, H + 500),
               fill(WHITE, shader=vgrad(FLOOR, H, [(62, 62, 150), (42, 44, 114), (22, 26, 70), (14, 18, 48)])))
    c.drawRect(skia.Rect.MakeLTRB(-400, FLOOR, W + 400, FLOOR + 5), fill(MINT, 0.45))
    c.drawOval(oval(530, 1420, 520, 74), fill(VIOLET_LIGHT, 0.20, 26))
    for i in range(-3, 13):
        x = 540 + (i - 4.5) * 150
        c.drawLine(x, FLOOR + 6, 540 + (x - 540) * 2.1, H, line((20, 24, 70), 3, 0.35))
    for y in (1356, 1420, 1512, 1640, 1810):
        c.drawLine(-400, y, W + 400, y, line((20, 24, 70), 3, 0.28))
    return rec.finishRecordingAsPicture()


def world(c):
    c.drawPicture(world_pic())


def chrome(c, misol=True, handle=True):
    O.DARS = DARS
    im, x, y = O.chrome_img()
    c.save()
    if not handle:
        c.clipRect(skia.Rect.MakeLTRB(0, 0, 330, H))
    c.drawImage(im, x, y)
    c.restore()
    if misol:
        c.drawRRect(rr(334, 266, 462, 320, 27), fill(YELLOW))
        txt(c, "Misol", 398, 293, 30, NAVY_TOP, "bold")


PANEL = (120, 352, 960, 650)


def rr_ring(box, r, k):
    """Part 0..k of a rounded rectangle outline, from the top middle, clockwise."""
    x0, y0, x1, y1 = box
    p = skia.Path().moveTo((x0 + x1) / 2, y0)
    p.lineTo(x1 - r, y0)
    p.arcTo(skia.Rect.MakeLTRB(x1 - 2 * r, y0, x1, y0 + 2 * r), -90, 90, False)
    p.lineTo(x1, y1 - r)
    p.arcTo(skia.Rect.MakeLTRB(x1 - 2 * r, y1 - 2 * r, x1, y1), 0, 90, False)
    p.lineTo(x0 + r, y1)
    p.arcTo(skia.Rect.MakeLTRB(x0, y1 - 2 * r, x0 + 2 * r, y1), 90, 90, False)
    p.lineTo(x0, y0 + r)
    p.arcTo(skia.Rect.MakeLTRB(x0, y0, x0 + 2 * r, y0 + 2 * r), 180, 90, False)
    p.lineTo((x0 + x1) / 2, y0)
    m = skia.PathMeasure(p, False)
    out = skia.Path()
    ln = m.getLength()
    m.getSegment(ln * (1 - k), ln, out, True)
    e = m.getPosTan(ln * (1 - k))
    return out, (e[0].x(), e[0].y())


def panel(c, k=1.0, knob=False):
    c.drawRRect(rr(*PANEL, 60), fill((10, 14, 40), 0.72))
    c.drawRRect(rr(*PANEL, 60), line((74, 72, 160), 12, 0.9))
    if k > 0.004:
        cc = MINT if k > 0.34 else mix(RED, YELLOW, clamp(k / 0.34))
        ring, e = rr_ring(PANEL, 60, k)
        c.drawPath(ring, line(cc, 24, 0.35, 12))
        c.drawPath(ring, line(cc, 12))
        if knob and k < 0.999:
            c.drawCircle(*e, 15, fill(WHITE))


# ================================================================ scene 1
SX, SS = 252.0, 0.94                                        # small sack
BX, BS = 778.0, 1.27                                        # big sack
MXH, HMS = 476.0, 1.10                                      # hamster
GY = 1452.0


def place1(ham, sm, bg):
    ham.update(x=MXH, y=GY - 24, s=HMS)
    sm.update(x=SX, y=GY, s=SS)
    bg.update(x=BX, y=GY, s=BS)
    return ham, sm, bg


def stage1(c, t, ham, sm, bg, wt, pr):
    hamster(c, ham, t)
    sack(c, sm, t, wt[0], pr[0])
    sack(c, bg, t, wt[1], pr[1])


def flex_lines(c, p, u):
    c.save()
    sack_tf(c, p)
    for sx in (-1, 1):
        for i in range(3):
            an = math.radians(-90 + sx * (8 + 30 * i))
            r = 44 + 22 * u
            x, y = sx * 148, -364
            c.drawLine(x + math.cos(an) * r, y + math.sin(an) * r, x + math.cos(an) * (r + 20), y + math.sin(an) * (r + 20),
                       line(YELLOW, 7, 1 - u))
    c.restore()


def sc1(c, t):                                               # 0.0-3.5 the riddle
    base_bg(c, t)
    world(c)
    ham, sm, bg = place1(idle_ham(t), idle_small(t), idle_big(t))
    ham["lid"] = blinker(t, (1.0, 2.9))
    sm["lid"] = blinker(t, (0.7, 2.1))
    k = ramp(t, 1.08, 1.24) * (1 - ramp(t, 2.12, 2.28))
    if k > 0:
        ham["lean"] -= 4 * k                                 # makes room for the muscles
        ham["look"] = lerp(ham["look"], (0.9, 0.2), k)
        ham["hrot"] = lerp(ham["hrot"], -4.0, k)
        q = dict(bg, **FLEX)
        q["bulge"] = 0.75 + 0.25 * math.sin((t - 1.2) * 14)
        q["sq"] = -0.03 + 0.05 * decay(t, 1.22, 7, 24)
        bg = blend(bg, q, k)
    # nudge: the arm goes in front of the apron, below both number panels it never passes
    n = ramp(t, 2.24, 2.42) * (1 - ramp(t, 2.62, 2.84))
    w = bump(t, 2.10, 0.28)
    if t > 2.05:
        q = dict(bg, al=((-196, -300), (-254, -292)), lean=-6.0, look=(-1.0, 0.1), brow=(0.3, -1.0), smile=1.0)
        bg = blend(bg, q, n)
        bg["lean"] += 5 * w
        push = decay(t, 2.40, 4.5, 15)
        sm["lean"] -= 11 * push
        sm["x"] -= 12 * bump(t, 2.40, 0.5)
        if 2.40 < t < 3.2:
            sm.update(brow=(1.4, 1.0), look=(0.9, -0.3), open=0.6, smile=-1.0)
    stage1(c, t, ham, sm, bg, ("2 kg", "5 kg"), ("30 000", "80 000"))
    if 1.22 <= t < 1.62:
        flex_lines(c, bg, (t - 1.22) / 0.4)
    panel(c, 1 - clamp((t - 0.5) / 3.0), True)
    txt(c, "Kilosi qaysida", W / 2, 440, 112)
    txt(c, "arzon?", W / 2, 566, 122, MINT)
    chrome(c, True, False)


# ================================================================ scene 2
CT = 1092                                                    # front edge of the counter top
SW, SH = 240, 66                                             # one strip = 1 kg
AX, AY = 240, 1300                                           # tag columns: centre x, first strip centre y
BX2, BY2 = 840, 1172
BOWLS = ([(186, CT - 6), (292, CT - 6)], [(750, CT - 46), (850, CT - 46), (700, CT - 6), (800, CT - 6), (900, CT - 6)])
S2 = (240.0, 0.90, 800.0, 1.13, CT - 66.0)                   # small x, scale, big x, scale, ground
HX2, HY2, HS2 = 506.0, 1486.0, 0.77


def counter(c):
    c.drawRect(skia.Rect.MakeLTRB(-60, CT, W + 60, 1500), fill(WHITE, shader=vgrad(CT, 1500, [
        (92, 74, 186), (64, 54, 148), (40, 38, 106)])))
    for x in range(-40, W + 80, 120):
        c.drawLine(x, CT + 30, x, 1500, line((38, 32, 100), 4, 0.55))
    c.drawRect(skia.Rect.MakeLTRB(-60, 1482, W + 60, 1512), fill((26, 28, 80)))
    c.drawPath(poly([(-60, CT - 100), (W + 60, CT - 100), (W + 60, CT), (-60, CT)]),
               fill(WHITE, shader=vgrad(CT - 100, CT, [(110, 92, 206), (150, 130, 240)])))
    c.drawRRect(rr(-80, CT - 2, W + 80, CT + 26, 10), fill(WHITE, shader=vgrad(CT, CT + 26, [(186, 168, 255), (118, 98, 214)])))
    c.drawRect(skia.Rect.MakeLTRB(-60, CT + 1, W + 60, CT + 5), fill(WHITE, 0.6))
    c.drawRect(skia.Rect.MakeLTRB(-60, CT + 26, W + 60, CT + 40), fill((20, 16, 60), 0.30, 5))


def scissors(c, x, y, rot, op, s=1.0):
    """Origin at the pivot, blades point to +x; op 0 closed .. 1 open."""
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    for sg in (-1, 1):
        c.save()
        c.rotate(sg * (3 + 20 * op))
        bl = skia.Path().moveTo(-10, -8 * sg).lineTo(96, 0).lineTo(100, 4 * sg).quadTo(50, 15 * sg, -10, 9 * sg).close()
        c.drawPath(bl, fill((40, 20, 60), 0.35, 4))
        c.drawPath(bl, fill(WHITE, shader=vgrad(-14, 14, [WHITE, (190, 200, 232)])))
        c.drawPath(bl, line((120, 128, 176), 2.5))
        c.drawPath(limb([(-8, 0, 15), (-34, -8 * sg, 13)]), fill(RED))
        c.drawOval(oval(-58, -17 * sg, 27, 18), line(mix(RED, INK, 0.35), 14))
        c.drawOval(oval(-58, -17 * sg - 1, 27, 18), line(RED, 10))
        c.restore()
    c.drawCircle(0, 0, 7, fill((220, 226, 250)))
    c.drawCircle(0, 0, 3, fill((110, 116, 160)))
    c.restore()


def strip_y(col, i, sep):
    n, y0 = (2, AY) if col == 0 else (5, BY2)
    return y0 + i * (SH + 4 * sep)


def snip_marks(c, x, y, u):
    for i in range(6):
        an = TAU * i / 6 + 0.3
        r = 22 + 46 * u
        c.drawLine(x + math.cos(an) * r, y + math.sin(an) * r, x + math.cos(an) * (r + 22), y + math.sin(an) * (r + 22),
                   line(WHITE, 6, 1 - u))


BCUTS = (5.50, 5.60, 5.70, 5.80)


def tags2(c, t, green=0.0, only=False):
    """Both price tags of scenes 2 and 3 with their cut strips and, from 6.8, the two big cards."""
    k = ramp(t, 6.78, 7.12)
    for j, (x, y0, n, big, one, tc, li) in enumerate(((AX, AY, 2, "30 000", "15 000", 4.5, 0),
                                                      (BX2, BY2, 5, "80 000", "16 000", 5.8, 2))):
        h = n * SH
        if t < tc:
            tag(c, x, y0 - SH / 2 + h / 2, SW, h, big, 56)
            if j == 1:                                       # notches made by the scissors
                for i, tt in enumerate(BCUTS[:3]):
                    if t >= tt:
                        yy = y0 + SH / 2 + i * SH
                        for a, b in ((-SW / 2 - 2, -SW / 2 + 42),):
                            c.drawLine(x + a, yy, x + b, yy, line((92, 74, 186), 5))
            continue
        sep = 1.0 + 0.8 * decay(t, tc, 9, 30)
        a = 1 - ramp(t, 6.78, 7.0)
        for i in range(n):
            if i != li and a > 0.02:
                c.saveLayerAlpha(None, int(255 * a))
                tag(c, x + 6 * decay(t, tc + 0.02 * i, 8, 30), strip_y(j, i, sep), SW, SH, None)
                c.restore()
        cx, cy = lerp((x, strip_y(j, li, sep)), ((320, 1362), (760, 1362))[j], k)
        w, hh = lerp(SW, 396, k), lerp(SH, 150, k)
        sz = lerp(56, 98, k) * (1 + 0.10 * bump(t, tc, 0.35))
        # size steps keep the glyph cache small
        gcol = mix(TAG_LO, MINT, green) if j == 0 else None
        lit = 0.65 + 0.35 * math.sin(TAU * t / 1.25)
        c.save()
        c.translate(cx, cy)
        z = 1 + (0.08 * bump(t, 7.5, 0.4) if j == 0 else 0)
        c.scale(z, z)
        tag(c, 0, 0, w, hh, None, lit=lit if (j == 0 or green < 0.5) else 0.0, color=gcol if green > 0 else None)
        q = sz / 98
        c.scale(q, q)
        txt(c, one, 0, 1, 98, NAVY_TOP, "extrabold")
        c.restore()


def cut_pivot(n):
    """Scissors at cut n (0..3) of the right tag: pivot x, y, angle, paw point; the tip meets the tag edge."""
    rot = lerp(-40.0, 4.0, n / 3)
    a = math.radians(rot)
    x, y = 727 - 100 * math.cos(a), BY2 + SH / 2 + SH * n - 100 * math.sin(a)
    return x, y, rot, (x - 52 * math.cos(a), y - 52 * math.sin(a))


def ham2(t):
    """Hamster of scene 2: cuts the left tag at 4.5, tosses the scissors over, zips down the right one."""
    p = dict(HAM, x=HX2, y=HY2, s=HS2, cheek=0.35 + 0.15 * math.sin(TAU * t / 1.25), sq=0.008 * math.sin(TAU * t / 1.25))
    rest_l, rest_r = ((-170, -210), (-104, -150)), ((170, -210), (104, -150))
    yA = AY + SH / 2                                          # cut line of the left tag
    sc = None
    if t < 5.0:
        x = lerp(484, 461, clamp((t - 4.47) / 0.06))         # the blades enter only at the cut itself
        x = lerp(x, 484, ramp(t, 4.58, 4.74))
        hl = ham_loc(p, x + 34, yA + 2)
        p.update(al=((-172, -205), hl), ar=rest_r, look=(-0.9, 0.5), hrot=4, brow=(0.7, -0.3))
        op = 0.35 + 0.65 * abs(math.sin((t - 3.5) * 7)) if t < 4.2 else (1 - ramp(t, 4.40, 4.5)) * 1.0 + 0.5 * ramp(t, 4.7, 4.9)
        sc = (x - 18, yA, 180, op)
    elif t < 5.3:
        u = (t - 5.0) / 0.3                                  # tossed over the belly, blades swing downwards
        a, b = (466, yA), cut_pivot(0.0)
        x, y = lerp(a[0], b[0], u), lerp(a[1], b[1], u) + 60 * math.sin(math.pi * u)
        l0, r1 = ham_loc(p, 500, yA + 2), ham_loc(p, *b[3])
        p.update(al=blend(dict(q=((-172, -205), l0)), dict(q=rest_l), e_inout(u))["q"],
                 ar=blend(dict(q=rest_r), dict(q=((172, -205), r1)), e_inout(u))["q"],
                 look=(lerp(-0.8, 0.8, u), 0.5), happy=0.0, open=0.4, smile=1.0)
        sc = (x, y, 180 + (b[2] - 180) * u, 0.2)
    else:
        p.update(ar=rest_r, al=rest_l, look=(0.9, 0.5), hrot=-4, brow=(0.7, -0.3), smile=0.7)
        if t > 5.86:
            p.update(open=0.8, happy=1.0, smile=1.0, hop=26 * bump(t, 5.92, 0.36))
        n = float(np.interp(t, [5.3, 5.5, 5.6, 5.7, 5.8], [0, 0, 1, 2, 3]))
        x, cy, rot, grip = cut_pivot(n)
        p["ar"] = ((172, lerp(-205, -170, n / 3)), ham_loc(p, *grip))
        ph = [q for q in BCUTS if t <= q]
        op = clamp((ph[0] - t) / 0.09) if ph and t > 5.4 else (0.8 if t < 5.5 else 0.3)
        sc = (x, cy, rot, op)
    if t > 6.55:                                             # both paws take the cards by the top edge
        k = ramp(t, 6.6, 7.02)
        q = dict(HAM, x=HX2, y=HY2, s=HS2, al=((-196, -206), (-146, -322 + 0)), ar=((196, -206), (146, -322)),
                 look=(0.8 * math.sin(TAU * (t - 6.9) / 1.0), 0.6), cheek=0.8, brow=(0.9, 0.2), sq=p["sq"], open=0.0)
        q["al"] = ((-176, -214), ham_loc(q, 400, 1286))
        q["ar"] = ((176, -214), ham_loc(q, 622, 1286))
        p = blend(p, q, k)
        p["happy"] = 0.0 if t > 6.7 else p["happy"]
        if sc and k < 0.5:
            sc = (sc[0], sc[1] + 1200 * (t - 6.55) ** 2, sc[2] + 300 * (t - 6.55), 0.2)
        else:
            sc = None
    return p, sc


def sc2(c, t):                                               # 3.5-7.5 price of one kilo
    base_bg(c, t)
    world(c)
    sx, ss, bx, bs, gy = S2
    fa, fb = ramp(t, 4.52, 4.95), ramp(t, 5.82, 6.3)
    sm = idle_small(t, x=sx, y=gy, s=ss, look=(0.1, 0.9 if t > 4.4 else 0.2), lid=blinker(t, (4.0, 6.4)))
    bg = idle_big(t, x=bx, y=gy, s=bs, look=(-0.2, 0.9 if t > 5.3 else 0.2), lid=blinker(t, (4.3, 6.9)))
    if t > 4.5:
        sm.update(open=0.5 * (1 - ramp(t, 5.0, 5.2)), sq=0.05 * decay(t, 4.5, 6, 24) + sm["sq"])
    if t > 5.8:
        bg.update(brow=(1.2, 0.6), smile=-0.6, open=0.5 * (1 - ramp(t, 6.5, 6.7)), sq=0.05 * decay(t, 5.8, 6, 24) + bg["sq"])
    counter(c)
    sack(c, sm, t, "2 kg", False)
    sack(c, bg, t, "5 kg", False)
    for j, (f, tc) in enumerate(((fa, 4.5), (fb, 5.8))):
        for i, (x, y) in enumerate(BOWLS[j]):
            v = clamp((t - tc - 0.05 * i) / 0.32)
            bowl(c, x, y, 1.0, e_back(v, 1.2) if t >= tc else 0.0)
            if 0 < v < 1:                                    # a few grains hop above the heap
                for g in range(5):
                    a, b, *_ = rnd("grain", i * 7 + g)
                    s = v * 0.32
                    c.drawOval(oval(x + (a - 0.5) * 150 * s * 2, y - 70 - 240 * s + 900 * s * s - 14 * b, 4.5, 3), fill(WHITE, 1 - v ** 3))
    p, sc = ham2(t)
    front = t > 6.6
    hamster(c, p, t, "lr", bag=False, shade=False)
    tags2(c, t)
    if front:                                                # only the paws lie over the card edges
        ham_arms(c, p, "lr", "paw")
    if sc:
        scissors(c, *sc, 1.0)
        if t < 5.0 or t > 5.28:                              # the paw closes over the handles
            ham_arms(c, p, "l" if t < 5.0 else "r", "paw")
    for tt, x, y in ((4.5, 424, AY + SH / 2), *((q, 656, BY2 + SH / 2 + i * SH) for i, q in enumerate(BCUTS))):
        u = (t - tt) / 0.25
        if 0 <= u < 1:
            snip_marks(c, x, y, u)
    txt(c, "1 kilosi-chi?", W / 2, 412, 124, WHITE, shadow=0.75, scale=0.9 + 0.1 * pop(t, 3.5, 0.24))
    chrome(c)


# ================================================================ scene 3
def stamp(c, t, t0):
    s = t - t0 + 1 / FPS
    k = 1 + 0.35 * math.exp(-s * 22)
    c.save()
    c.translate(W / 2, 444)
    c.rotate(-3)
    c.scale(k, k)
    box = rr(-396, -86, 396, 86, 30)
    c.drawRRect(box, fill(MINT, 0.30, 24))
    c.drawRRect(box, fill((10, 40, 50), 0.94))
    c.drawRRect(box, line(MINT, 12))
    c.drawRRect(rr(-378, -68, 378, 68, 20), line(MINT, 4, 0.7))
    txt(c, "Kichigi arzon!", 0, 0, 98, MINT, "black")
    c.restore()


def puff_cloud(c, x, y, s, dr=1, a=1.0):
    if not 0 <= s < 0.9:
        return
    for i in range(12):
        q = rnd("air", i)
        an = -math.pi / 2 + (q[0] - 0.5) * 1.5 + 0.5 * dr
        d = (150 + 220 * q[1]) * e_out(s / 0.9)
        c.drawCircle(x + math.cos(an) * d, y + math.sin(an) * d, (14 + 26 * q[2]) * (0.6 + s), fill(WHITE, 0.55 * a * (1 - s / 0.9), 6))


def sc3(c, t):                                               # 7.5-11.5 the answer
    if t < 9.2:
        base_bg(c, t)
        q = math.exp(-(t - 7.5) * 11)
        c.save()
        c.translate(13 * q * math.sin((t - 7.5) * 75), 17 * q * math.cos((t - 7.5) * 62))
        world(c)
        sx, ss, bx, bs, gy = S2
        sm = idle_small(t, x=sx, y=gy, s=ss, happy=1.0, open=0.7, smile=1.0, al=((-178, -300), (-168, -384)),
                        ar=((178, -300), (168, -384)), hop=34 * abs(math.sin((t - 7.5) * 6.4)) * (1 - ramp(t, 8.5, 9.1)),
                        toes=0.2)
        bg = idle_big(t, x=bx, y=gy, s=bs, look=(-1.0, 0.1), brow=(1.3, 0.8), smile=-1.0, open=0.35)
        if t > 8.3:
            k = ramp(t, 8.3, 8.72)
            bg = blend(bg, dict(bg, **SAD), k)
            bg["sq"] = 0.07 * decay(t, 8.6, 6, 22) - 0.05 * bump(t, 8.22, 0.16)
        counter(c)
        sack(c, sm, t, None, False, bowl_mid=True)
        sack(c, bg, t, None, False, bowl_mid=True)
        puff_cloud(c, bx + 20, gy - 390 * bs + 110 * bs * ramp(t, 8.3, 8.72), t - 8.3)
        p, _ = ham2(7.45)
        p.update(cheek=0.4, happy=1.0 if t < 8.3 else 0.0, open=0.9 if t < 8.3 else 0.45, smile=1.0 if t < 8.3 else -1.0,
                 look=(-0.7, 0.0) if t < 8.3 else (0.9, -0.5), brow=(1.1, 0.0), hrot=3 if t < 8.3 else -5,
                 lid=blinker(t, (8.8,)))
        hamster(c, p, t, "lr", bag=False, shade=False)
        tags2(c, t, green=1.0)
        ham_arms(c, p, "lr", "paw")
        if t < 8.1:
            u = (t - 7.5) / 0.6
            for i in range(10):
                an = TAU * i / 10
                star4(c, 320 + math.cos(an) * (226 + 60 * e_out(u)), 1262 + math.sin(an) * (104 + 60 * e_out(u)) + 100, 22 * (1 - u) + 2, 1 - u,
                      (YELLOW, MINT)[i % 2])
        c.restore()
        stamp(c, t, 7.5)
        chrome(c)
        return
    # ---- floor shot: he lifts the small one, then comforts the big one
    base_bg(c, t)
    world(c)
    up = e_back((t - 9.2 + 1 / FPS) / 0.30, 1.4)
    b = math.sin(TAU * t / 1.25)
    x = 340 + 36 * ramp(t, 10.1, 10.45)
    p = dict(HAM, x=x, y=1452.0, s=0.86, happy=1.0, open=0.9, smile=1.0, cheek=0.25, brow=(1.0, 0.0),
             hop=18 * abs(math.sin((t - 9.2) * 7)) * (1 - ramp(t, 9.9, 10.1)), sq=0.03 * decay(t, 9.45, 6, 22))
    ly = lerp(-250, -614, up)
    p["al"] = ((-206, lerp(-250, -420, up)), (-121, ly - 10))
    p["ar"] = ((206, lerp(-250, -420, up)), (121, ly - 10))
    bg = idle_big(t, x=782.0, y=1452.0, s=1.22)
    bg = blend(bg, dict(bg, **SAD), 1.0)
    bg["lid"] = blinker(t, (9.7, 11.0))
    if t > 10.4:                                             # sniff, shoulders down
        bg["sq"] = 0.05 * decay(t, 10.4, 4, 16) + 0.012 * b
        bg["look"] = (0.0, 0.9)
    if t > 10.0:
        k = ramp(t, 10.05, 10.4)
        pat = abs(math.sin((t - 10.55) * TAU / 0.72)) if t > 10.55 else 0.0
        hx, hy = ham_loc(p, 664, 1158 - 38 * pat)
        q = dict(p, happy=0.0, open=0.0, smile=0.5, look=(1.0, 0.1), hrot=4.0, brow=(0.9, 0.9), hop=0.0,
                 ar=(((hx + 108) / 2, hy - 28), (hx, hy)))
        p = blend(p, q, k)
        p["happy"] = 0.0 if t > 10.2 else 1.0
        p["lid"] = blinker(t, (10.9,))
        if t > 10.6:
            bg["smile"] = lerp(-1.0, 0.15, ramp(t, 10.7, 11.2))
            bg["look"] = lerp((0.0, 0.9), (-1.0, -0.1), ramp(t, 10.7, 10.95))
            bg["sq"] += 0.018 * (1 - pat)
    sack(c, bg, t, None, None, bowl_mid=True)
    hx, hy = ham_pt(p, (0, ly + 24))
    sm = idle_small(t, x=hx, y=hy, s=0.72, happy=1.0 if t < 10.3 else 0.0, open=0.7 if t < 10.3 else 0.0, smile=1.0,
                    look=(0.9, 0.9), lean=2.5 * math.sin(TAU * t / 1.25), toes=0.2,
                    al=((-178, -300), (-168, -384)), ar=((178, -300), (168, -384)))
    if t > 10.0:
        k = ramp(t, 10.0, 10.3)
        sm = blend(sm, dict(sm, al=SHY["al"], ar=SHY["ar"]), k)
    hamster(c, p, t, "", True)
    c.save()
    c.clipRect(skia.Rect.MakeLTRB(0, 0, W, H))
    sack(c, sm, t, None, None, bowl_mid=True)
    c.restore()
    ham_arms(c, p)
    if t > 10.6:
        for i in range(2):
            u = ((t - 10.6) / 0.9 + i * 0.5) % 1.0
            if t - 10.6 > i * 0.45:
                x, y = 690 + 46 * i + 12 * math.sin(u * 6), 1110 - 90 * u
                h = skia.Path().moveTo(x, y + 16).cubicTo(x - 30, y - 2, x - 14, y - 24, x, y - 8)
                h.cubicTo(x + 14, y - 24, x + 30, y - 2, x, y + 16)
                c.drawPath(h, fill(PINK, math.sin(math.pi * u)))
    s = 0.9 + 0.1 * pop(t, 9.2, 0.24)
    txt(c, "Kattasi doim ham", W / 2, 398, 96, WHITE, scale=s, shadow=0.75)
    txt(c, "arzon emas", W / 2, 508, 110, YELLOW, scale=s, shadow=0.75)
    chrome(c)


# ================================================================ scene 4
PH = (250, 742, 830, 1640)                                   # phone outline
SCR = (276, 800, 804, 1614)


def photo(c, w, h, t=0.0):
    """The picture he takes: both sacks with their tags, all lettering is tiny scribble; origin top left."""
    c.save()
    c.clipRRect(rr(0, 0, w, h, 26), True)
    c.scale(w / 500, w / 500)
    hh = h * 500 / w
    c.drawRect(skia.Rect.MakeWH(500, hh), fill(WHITE, shader=vgrad(0, hh, [(126, 150, 236), (92, 92, 204), (74, 58, 170)])))
    c.drawCircle(250, hh * 0.52, 190, fill(WHITE, 0.16, 20))
    c.drawRect(skia.Rect.MakeLTRB(0, hh - 62, 500, hh), fill((186, 168, 255)))
    c.drawRect(skia.Rect.MakeLTRB(0, hh - 62, 500, hh - 56), fill(WHITE, 0.6))
    f = lerp(0.60, 1.0, clamp((hh - 305) / 225))             # both sacks always fit the picture
    sack(c, dict(SHY, x=250 - 118 * lerp(0.86, 1, f), y=hh - 30, s=0.70 * f, look=(0.0, 0.0), smile=0.8), 0, "~", "~")
    sack(c, dict(PROUD, x=250 + 106 * f, y=hh - 30, s=0.93 * f, look=(0.0, 0.0), al=((-160, -210), (-142, -140)),
                 ar=((160, -210), (142, -140))), 0, "~", "~")
    c.restore()


def phone_body(c):
    x0, y0, x1, y1 = PH
    c.drawRRect(rr(x0 + 6, y0 + 16, x1 + 14, y1, 70), fill((4, 6, 24), 0.55, 20))
    c.drawRRect(rr(x0, y0, x1, y1, 70), fill(WHITE, shader=skia.GradientShader.MakeLinear(
        [(x0, y0), (x1, y1)], [O.col((92, 100, 180)), O.col((44, 48, 110)), O.col((26, 28, 74))])))
    c.drawRRect(rr(x0 + 5, y0 + 5, x1 - 5, y1 - 5, 66), line((176, 184, 250), 4, 0.6))
    c.drawRRect(rr(x0 + 15, y0 + 15, x1 - 15, y1 - 15, 56), fill((10, 12, 34)))
    c.drawRRect(rr(500, 768, 580, 782, 7), fill((52, 58, 120)))


def corners(c, x0, y0, x1, y1, ln, k, color=WHITE):
    for sx, sy, x, y in ((1, 1, x0, y0), (-1, 1, x1, y0), (1, -1, x0, y1), (-1, -1, x1, y1)):
        c.drawPath(skia.Path().moveTo(x, y + sy * ln).lineTo(x, y).lineTo(x + sx * ln, y), line(color, 9, k))


PIC4 = (300, 850, 780, 1146)                                 # photo in the chat


def sc4(c, t):                                               # 11.5-16.0 ask the AI
    base_bg(c, t)
    world(c)
    b = math.sin(TAU * t / 1.25)
    T_FL, T_CHAT = 12.6, 13.2
    rise = 260 * (1 - e_back((t - 11.5 + 0.10) / 0.36, 1.1))
    # ---- hamster peeks over his phone
    p = dict(HAM, x=540.0, y=1160.0 + rise * 0.6, s=0.95, look=(0.0, 0.75), cheek=0.35 + 0.15 * b, sq=0.008 * b, brow=(0.9, 0.0),
             lid=blinker(t, (12.1, 14.3, 15.6)), ears=b)
    if T_FL - 0.35 < t < T_FL + 0.25:                        # one eye shut, taking aim
        p["brow"] = (0.2, -0.6)
        p["cheek"] = 0.7
    if t > 14.8:
        p["look"] = (0.9, 0.6)
        p["brow"] = (1.3, 0.0)
    p["al"] = ((-330, -90), (-306, -20))
    p["ar"] = ((330, -90), (306, -20))
    hamster(c, p, t, "", bag=False, shade=False)
    c.save()
    c.translate(0, rise + 44)
    phone_body(c)
    c.save()
    c.clipRRect(rr(*SCR, 34), True)
    x0, y0, x1, y1 = SCR
    if t < T_CHAT:
        c.save()
        c.translate(x0, y0)
        photo(c, x1 - x0, 560, t)
        c.restore()
        c.drawRect(skia.Rect.MakeLTRB(x0, 1360, x1, y1), fill((14, 16, 42)))
        k = ramp(t, 11.9, 12.4)
        g = lerp(0, 26, k)
        corners(c, x0 + 26 + g * 0.4, 826 + g * 0.4, x1 - 26 - g * 0.4, 1334 - g * 0.4, 58, 0.95, mix(WHITE, MINT, k))
        press = bump(t, T_FL - 0.12, 0.26)
        c.drawCircle(540, 1432, 50, line(WHITE, 8))
        c.drawCircle(540, 1432, 37 - 7 * press, fill(WHITE))
        fl = 0 if t < T_FL else math.exp(-(t - T_FL) * 7)
        if fl > 0.02:
            c.drawRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), fill(WHITE, fl))
    else:
        c.drawRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), fill(WHITE, shader=vgrad(y0, y1, [(30, 32, 84), (20, 22, 60)])))
        c.drawRRect(rr(x0 + 24, 1412, x1 - 24, 1474, 31), fill((46, 50, 116)))        # empty input line, no text
        c.drawCircle(x1 - 56, 1443, 22, fill(VIOLET))
        c.drawPath(poly([(x1 - 64, 1454), (x1 - 56, 1430), (x1 - 48, 1454), (x1 - 56, 1448)], 2), fill(WHITE))
        u = e_inout((t - T_CHAT + 1 / FPS) / 0.42)
        px0, py0, px1, py1 = lerp((x0, y0, x1, y0 + 560), PIC4, u)
        c.save()
        cx, cy = (px0 + px1) / 2, (py0 + py1) / 2
        c.translate(cx, cy)
        c.rotate(-7 * math.sin(math.pi * u))
        c.translate(-cx, -cy)
        c.drawRRect(rr(px0 - 8, py0 - 8, px1 + 8, py1 + 8, 32), fill(WHITE))
        c.translate(px0, py0)
        photo(c, px1 - px0, py1 - py0, t)
        c.restore()
        if t >= 14.8:                                        # reading beam, left to right
            v = clamp((t - 14.85) / 1.0)
            sx = lerp(PIC4[0] + 20, PIC4[2] - 20, e_inout(v))
            a = 1 - ramp(t, 15.86, 15.98) * 0.6
            c.save()
            c.clipRRect(rr(*PIC4, 26), True)
            c.drawRect(skia.Rect.MakeLTRB(sx - 40, PIC4[1], sx + 40, PIC4[3]), fill(MINT, 0.28 * a, 12))
            c.drawLine(sx, PIC4[1], sx, PIC4[3], line(MINT, 7, a))
            c.restore()
        if t >= 13.9:
            k = pop(t, 13.9, 0.26)
            c.save()
            c.translate(770, 1390)
            c.scale(k, k)
            c.translate(-770, -1390)
            bx = union(rrp(312, 1182, 780, 1392, 40), poly([(720, 1380), (780, 1330), (794, 1402)], 6))
            c.drawPath(bx, fill(WHITE))
            txt(c, "Qaysi birining", 546, 1238, 60, NAVY_TOP, "extrabold")
            txt(c, "kilosi arzon?", 546, 1324, 60, NAVY_TOP, "extrabold")
            c.restore()
    c.restore()
    c.restore()
    ham_arms(c, dict(p, y=p["y"] + rise * 0.4), "lr", "paw")
    if t >= 14.45:                                           # the helper swells out of the phone edge
        k = e_back((t - 14.45) / 0.36, 1.3)
        v = clamp((t - 14.85) / 1.0)
        cx, cy = lerp((790, 1050), (848, 806), e_out((t - 14.45) / 0.4))
        lookx = lerp(-1.0, -0.1, e_inout(v))
        cloud(c, cx, cy, 0.86 * k, t, (lookx, 0.95), lid=blinker(t, (14.75,)), brow=0.4, tail=(796, 976))
    if t < T_CHAT:
        s = 0.9 + 0.1 * pop(t, 11.5, 0.24)
        txt(c, "Ikkala narxni", W / 2, 392, 108, scale=s, shadow=0.75)
        txt(c, "suratga oling", W / 2, 508, 108, MINT, scale=s, shadow=0.75)
        fl = 0 if t < T_FL else 0.85 * math.exp(-(t - T_FL) * 9)
        if fl > 0.02:
            c.drawRect(skia.Rect.MakeWH(W, H), fill(WHITE, fl))
    else:
        txt(c, "AI’dan so‘rang:", W / 2, 432, 110, scale=0.9 + 0.1 * pop(t, T_CHAT, 0.24), shadow=0.75)
    chrome(c)


# ================================================================ scene 5
def calc_matrix():
    m = skia.Matrix()
    m.setPolyToPoly([skia.Point(*q) for q in ((0, 0), (400, 0), (400, 400), (0, 400))],
                    [skia.Point(*q) for q in ((262, 900), (818, 900), (980, 1476), (100, 1476))])
    return m


def key_rect(cx, cy):
    return 18 + cx * 93, 14 + cy * 96, 18 + cx * 93 + 83, 14 + cy * 96 + 80


KEYC = ((92, 104, 206), (112, 126, 232))
#          landing time, key column, row
HOPS = [(18.62, 0, 2), (18.98, 1, 3), (19.30, 2, 2), (19.62, 1, 2), (19.92, 2, 3), (20.20, 3, 3)]


def key_xy(m, cx, cy):
    x0, y0, x1, y1 = key_rect(cx, cy)
    q = m.mapXY((x0 + x1) / 2, y0 + (y1 - y0) * 0.62)
    return q.x(), q.y()


def calculator(c, t, dx=0.0):
    ok = clamp((t - 20.2 + 1 / FPS) / 0.10) if t >= 20.2 - 1e-6 else 0.0
    c.save()
    c.translate(dx, 0)
    m = calc_matrix()
    c.drawOval(oval(540, 1492, 480, 40), fill((4, 6, 24), 0.6, 18))
    # display, standing at the far end
    sc = poly([(272, 690), (808, 690), (824, 906), (256, 906)], 44)
    if ok:
        c.drawPath(sc, line(MINT, 50, 0.8 * ok, 34))
    c.drawPath(sc, fill(WHITE, shader=vgrad(690, 906, [(164, 140, 255), VIOLET, (84, 54, 190)])))
    c.drawPath(sc, line((206, 190, 255), 5, 0.8))
    d = poly([(306, 716), (774, 716), (786, 876), (294, 876)], 26)
    c.drawPath(d, fill(WHITE, shader=vgrad(716, 876, [mix((16, 34, 64), (24, 150, 120), ok), mix((26, 58, 84), MINT, ok * 0.8)])))
    clip(c, d)
    c.drawPath(poly([(330, 700), (430, 700), (370, 900), (270, 900)]), fill(WHITE, 0.08))
    if ok:
        k = pop(t, 20.2, 0.3)
        c.save()
        c.translate(540, 796)
        c.scale(k, k)
        ch = skia.Path().moveTo(-62, 2).lineTo(-18, 46).lineTo(66, -48)
        c.drawPath(ch, line((8, 60, 60), 40, 0.4, 6))
        c.drawPath(ch, line(WHITE, 32))
        c.restore()
    c.restore()
    # keyboard slab in perspective
    side = poly([(100, 1476), (980, 1476), (968, 1530), (112, 1530)], 14)
    c.drawPath(side, fill(WHITE, shader=vgrad(1470, 1530, [(84, 54, 190), (48, 32, 120)])))
    c.save()
    c.concat(m)
    c.drawRRect(rr(-4, -10, 404, 404, 22), fill(WHITE, shader=vgrad(0, 400, [(120, 84, 232), VIOLET, (150, 116, 250)])))
    c.drawRRect(rr(2, -4, 398, 398, 18), line(WHITE, 2.5, 0.45))
    for cy in range(4):
        for cx in range(4):
            x0, y0, x1, y1 = key_rect(cx, cy)
            pr = 0.0
            for i, (ht, a, bb) in enumerate(HOPS):
                if (a, bb) == (cx, cy):
                    en = HOPS[i + 1][0] - 0.26 if i + 1 < len(HOPS) else 99
                    pr = max(pr, clamp((t - ht + 0.03) / 0.04) * (1 - clamp((t - en) / 0.1)))
            base = MINT if (cx, cy) == (3, 3) else (YELLOW if cx == 3 else KEYC[(cx + cy) % 2])
            hh = 13 * (1 - 0.8 * pr)
            c.drawRRect(rr(x0 - 2, y0 + 4, x1 + 2, y1 + 5, 14), fill((40, 22, 110), 0.55, 3))
            c.drawRRect(rr(x0, y0, x1, y1, 13), fill(mix(base, INK, 0.45)))
            top = rr(x0, y0 - hh, x1, y1 - hh, 13)
            cc = mix(base, WHITE, 0.40 * pr)
            c.drawRRect(top, fill(WHITE, shader=vgrad(y0 - hh, y1 - hh, [mix(cc, WHITE, 0.32), cc])))
            c.drawRRect(rr(x0 + 5, y0 - hh + 4, x1 - 5, y0 - hh + 18, 7), fill(WHITE, 0.28))
    c.restore()
    c.restore()
    return m


def sc5a(c, t):
    """Photo close-up and the wrong reading."""
    dx = 0.0
    j = 0.0
    if t >= 17.2:
        j = 0.35 + math.exp(-(t - 17.2) * 5)
    qx, qy = 6 * j * math.sin(t * 61), 5 * j * math.sin(t * 53 + 1)
    # ---- photo card with the big sack
    s0 = pop(t, 16.0, 0.26)
    c.save()
    c.translate(dx + qx, qy)
    c.translate(340, 1020)
    c.rotate(-2.5)
    c.scale(0.9 + 0.1 * s0, 0.9 + 0.1 * s0)
    c.drawRRect(rr(-226, -300, 226, 340, 34), fill((4, 6, 24), 0.5, 18))
    c.drawRRect(rr(-226, -308, 226, 330, 34), fill(WHITE, shader=vgrad(-308, 330, [WHITE, (222, 224, 246)])))
    c.save()
    c.clipRRect(rr(-208, -290, 208, 312, 22), True)
    c.drawRect(skia.Rect.MakeLTRB(-220, -300, 220, 330), fill(WHITE, shader=vgrad(-300, 330, [(126, 150, 236), (92, 92, 204), (74, 58, 170)])))
    c.drawRect(skia.Rect.MakeLTRB(-220, 250, 220, 330), fill((186, 168, 255)))
    sack(c, dict(PROUD, x=0.0, y=350.0, s=1.66, look=(0.6, 0.1), brow=(0.8, 0.0), smile=0.7,
                 lid=blinker(t, (16.9, 18.0))), t, "5 kg", "~", front=True, glare=1.0, arms="")
    c.restore()
    c.restore()
    # ---- helper with its bubble
    sqn = ramp(t, 16.15, 16.35) * (1 - ramp(t, 17.2, 17.3))
    cx, cy = 780, 1180
    look = (-1.0, -0.15) if t < 17.25 else (0.2, -0.9)
    cloud(c, cx + qx * 0.6, cy, 1.12, t, look, squint=0.62 * sqn, mouth=0.4 + 0.3 * math.sin(t * 26) if 16.4 < t < 16.95 else (0.5 if t > 17.2 else 0.0),
          brow=0.9, sq=0.06 * decay(t, 17.2, 7, 24), smile=1.0 if t < 17.2 else -1.0, lid=blinker(t, (17.75,)))
    if t > 17.25:                                            # sweat drop
        u = ((t - 17.25) / 0.7) % 1.0
        drop_shape(c, 886, 1090 + 60 * u, 12, 1 - u ** 3)
    if t >= 16.4:
        k = pop(t, 16.4, 0.24)
        c.save()
        c.translate(qx * 0.8, qy)
        c.translate(770, 1030)
        c.scale(k, k)
        c.translate(-770, -1030)
        q = union(rrp(620, 768, 960, 958, 52), poly([(730, 940), (812, 940), (776, 1026)], 8))
        c.drawPath(q, fill((4, 6, 24), 0.45, 14))
        c.drawPath(q, fill(WHITE))
        txt(c, "6 kg", 790, 864, 128, NAVY_TOP, "black")
        c.restore()
    if t >= 17.2:                                            # red rings joined by a line; digits stay free
        k = e_out((t - 17.2 + 1 / FPS) / 0.18)
        a, b = R5, R6
        a = (a[0] + qx, a[1] + qy)
        b = (b[0] + qx * 0.8, b[1] + qy)
        for q, ra in ((a, (50, 66)), (b, (57, 74))):
            c.drawPath(path_oval(*q, *ra), line(RED, 18, 0.35 * k, 8))
            c.drawPath(path_oval(*q, *ra), line(RED, 8, k))
        # the link runs between the face and the panel, clear of "kg"
        ln = spline([(a[0] + 22, a[1] - 60), (a[0] + 90, a[1] - 98), (a[0] + 200, a[1] - 104), (b[0] - 100, b[1] + 62),
                     (b[0] - 44, b[1] + 48)], False)
        c.drawPath(ln, line(RED, 20, 0.35 * k, 9))
        c.drawPath(ln, line(RED, 9, k))
    if 17.2 <= t < 18.6 - 1e-6:
        s = 0.86 + 0.14 * pop(t, 17.2, 0.24)
        txt(c, "AI adashishi", W / 2, 412, 124, WHITE, scale=s, shadow=0.75)
        txt(c, "mumkin!", W / 2, 548, 124, RED, scale=s, shadow=0.75)


R5, R6 = (322.0, 1045.0), (703.0, 864.0)


def sc5b(c, t):
    dx = 1100 * (1 - e_out((t - 18.6 + 1 / FPS) / 0.30))
    m = calculator(c, t, dx)
    # ---- hamster hops from key to key
    pts = [(ht, *key_xy(m, a, b)) for ht, a, b in HOPS]
    i = max([k for k, q in enumerate(pts) if q[0] <= t + 1e-6] or [0])
    t0, x, y = pts[i]
    sc = 0.60
    p = dict(HAM, s=sc, cheek=0.3, happy=0.0, open=0.6, smile=1.0, brow=(1.0, 0.0), look=(0.6, 0.3))
    hop, sq = 0.0, 0.10 * decay(t, t0, 12, 30)
    if i + 1 < len(pts):
        t1, x1, y1 = pts[i + 1]
        st = t1 - 0.26
        if t > st:
            u = (t - st) / 0.26
            x, y = lerp(x, x1, u), lerp(y, y1, u)
            hop = 84 * 4 * u * (1 - u) / sc
            sq = -0.07 * math.sin(math.pi * u)
            p["look"] = (clamp((x1 - x) / 100, -1, 1), 0.7)
    al = clamp(hop / 90)
    p["al"] = (lerp((-176, -200), (-196, -330), al), lerp((-164, -130), (-214, -410), al))
    p["ar"] = (lerp((176, -200), (196, -330), al), lerp((164, -130), (214, -410), al))
    if t > 20.24:                                            # triumph
        k = ramp(t, 20.24, 20.4)
        p.update(happy=1.0, open=0.9, al=lerp(p["al"], ((-196, -340), (-206, -424)), k), ar=lerp(p["ar"], ((196, -340), (206, -424)), k))
        hop = 40 * abs(math.sin((t - 20.3) * 8.5)) if t > 20.3 else 0
    p.update(x=x + dx, y=y - 8, hop=hop, sq=sq)
    hamster(c, p, t, "lr", bag=False)
    if 20.2 <= t < 20.9:
        u = (t - 20.2) / 0.7
        for k in range(14):
            an = TAU * k / 14
            star4(c, 540 + math.cos(an) * (300 + 170 * e_out(u)), 796 + math.sin(an) * (130 + 120 * e_out(u)), 24 * (1 - u) + 2, 1 - u,
                  (YELLOW, MINT, WHITE)[k % 3])
    s = 0.86 + 0.14 * pop(t, 18.6, 0.26)
    txt(c, "O‘zingiz ham", W / 2, 412, 130, WHITE, scale=s, shadow=0.75)
    txt(c, "hisoblang", W / 2, 560, 150, MINT, scale=s, shadow=0.75)


def sc5(c, t):                                               # 16.0-21.0 check it yourself
    base_bg(c, t)
    world(c)
    if t < 18.9:                                             # at 18.6 everything is pushed out to the left
        c.save()
        c.translate(-1100 * e_out((t - 18.6 + 1 / FPS) / 0.30), 0)
        sc5a(c, t)
        c.restore()
    if t >= 18.6 - 1e-6:
        sc5b(c, t)
    chrome(c)


# ================================================================ scene 6
EGGS = [(255, 226, 190), (250, 212, 170), (255, 234, 206)]


def egg(c, x, y, i, peek=0.0, look=0.0, blink=0.0):
    p = skia.Path().moveTo(x, y - 50)
    p.cubicTo(x + 25, y - 50, x + 36, y - 14, x + 36, y + 6)
    p.cubicTo(x + 36, y + 30, x + 20, y + 40, x, y + 40)
    p.cubicTo(x - 20, y + 40, x - 36, y + 30, x - 36, y + 6)
    p.cubicTo(x - 36, y - 14, x - 25, y - 50, x, y - 50)
    p.close()
    cc = EGGS[i % 3]
    c.drawPath(p, line((168, 100, 84), 5, 0.8))
    c.drawPath(p, fill(WHITE, shader=radial(x - 12, y - 18, 78, [WHITE, cc, mix(cc, (196, 112, 96), 0.65)])))
    c.drawOval(oval(x - 13, y - 24, 7, 11), fill(WHITE, 0.8))
    if peek > 0.02:                                          # a hole in the shell with one eye
        n = 9
        h = poly([(x + 2 + math.cos(TAU * k / n) * (24 if k % 2 else 19) * peek,
                   y - 6 + math.sin(TAU * k / n) * (22 if k % 2 else 17) * peek) for k in range(n)])
        c.drawPath(h, fill((46, 26, 60)))
        c.drawPath(h, line((168, 100, 84), 3))
        k = peek * (1 - blink)
        if k > 0.1:
            c.drawOval(oval(x + 2, y - 6, 14 * peek, 14 * k), fill(WHITE))
            c.drawOval(oval(x + 2 + look * 5, y - 5, 7.5 * peek, 8 * k), fill(INK))
            c.drawCircle(x + 5 + look * 5, y - 8, 2.6, fill(WHITE))


EGW = 88


def carton(c, x, y, cols, label, price, t, peek=False):
    """Open egg box, 2 rows; origin: bottom centre of the box."""
    w = cols * EGW / 2 + 18
    lid = poly([(x - w + 8, y - 286), (x + w - 8, y - 286), (x + w, y - 170), (x - w, y - 170)], 24)
    c.drawPath(lid, fill((4, 6, 24), 0.4, 10))
    c.drawPath(lid, fill(WHITE, shader=vgrad(y - 290, y - 170, [(132, 116, 226), (98, 82, 196)])))
    c.drawPath(lid, line((186, 172, 255), 5, 0.8))
    txt(c, label, x, y - 236, 74, WHITE, "black")
    c.drawRRect(rr(x - w, y - 176, x + w, y - 20, 22), fill((52, 40, 130)))
    i = 0
    for row in range(2):
        for k in range(cols):
            ex, ey = x + (k - (cols - 1) / 2) * EGW, y - 136 + row * 66
            pk = 0.0
            if peek and row == 1 and k == 1:
                pk = ramp(t, 22.3, 22.42)
            egg(c, ex, ey, i, pk, math.sin((t - 22.4) * 6) if pk else 0, blinker(t, (22.95,)))
            i += 1
        yy = y - 100 + row * 66                              # scalloped holder in front of each row
        q = skia.Path().moveTo(x - w, yy + 60)
        q.lineTo(x - w, yy - 14)
        for k in range(cols):
            xa = x + (k - (cols - 1) / 2) * EGW
            q.quadTo(xa - EGW / 2, yy - 18, xa - EGW / 2 + 8, yy - 8) if k else q.lineTo(xa - EGW / 2 + 8, yy - 8)
            q.quadTo(xa, yy + 30, xa + EGW / 2 - 8, yy - 8)
        q.lineTo(x + w, yy - 14)
        q.lineTo(x + w, yy + 60)
        q.close()
        if row == 0:
            c.save()
            c.clipRect(skia.Rect.MakeLTRB(x - w, y - 300, x + w, y - 30))
        c.drawPath(q, fill(WHITE, shader=vgrad(yy - 20, yy + 60, [(176, 160, 250), (122, 104, 222), (96, 78, 196)])))
        c.drawPath(q, line((206, 196, 255), 3, 0.6))
        if row == 0:
            c.restore()
    c.drawRRect(rr(x - w, y - 22, x + w, y, 14), fill((84, 66, 180)))
    tag(c, x, y + 40, 250, 86, price, 64)


def cart(c, x, y, roll):
    """Flat trolley: y = floor."""
    c.drawOval(oval(x, y + 4, 440, 18), fill((4, 6, 24), 0.5, 9))
    for wx in (x - 330, x + 330):
        c.drawCircle(wx, y - 26, 28, fill((26, 28, 70)))
        c.drawCircle(wx, y - 26, 28, line((150, 158, 220), 7))
        for k in range(3):
            a = roll + k * math.pi / 3
            c.drawLine(wx - math.cos(a) * 20, y - 26 - math.sin(a) * 20, wx + math.cos(a) * 20, y - 26 + math.sin(a) * 20, line((150, 158, 220), 4))
    c.drawRRect(rr(x - 424, y - 84, x + 424, y - 46, 18), fill(WHITE, shader=vgrad(y - 84, y - 46, [(94, 244, 208), MINT, (16, 146, 136)])))
    c.drawRRect(rr(x - 410, y - 79, x + 410, y - 72, 4), fill(WHITE, 0.6))


def jump_in(t, t0, t1, x0, x1, h):
    """(x, hop, squash) of a jump that lands at t1."""
    u = clamp((t - t0) / (t1 - t0))
    fade = 1 - ramp(t, 24.75, 24.97)
    return (lerp(x0, x1, u), h * 4 * u * (1 - u), 0.10 * decay(t, t1, 11, 30) * fade if u >= 1 else -0.06 * math.sin(math.pi * u))


def sc6(c, t):                                               # 21.0-25.0 new riddle, then the loop
    u = t - 25.0                                             # same phase as frame 0 at the end
    base_bg(c, u)
    world(c)
    ham, sm, bg = place1(idle_ham(u), idle_small(u), idle_big(u))
    CY = 1470.0
    away = max(0.0, t - 23.8 + 1 / FPS)
    cdx = 5200 * away * away
    if t < 24.3:                                             # he stands behind the boxes, on the trolley
        up = 1 - ramp(t, 23.94, 24.16)
        ham["hop"] = 78 * up + 50 * bump(t, 23.92, 0.26)
        if t > 23.8:
            ham.update(look=(0.9, 0.1), hrot=5.0)
            f = ramp(t, 24.1, 24.3)
            i0 = idle_ham(u)
            ham["look"], ham["hrot"] = lerp((0.9, 0.1), i0["look"], f), lerp(5.0, i0["hrot"], f)
    hamster(c, ham, u)
    if 0.0 < cdx < 1100 or t < 23.8:
        cart(c, 540 + cdx, CY, cdx / 28)
        carton(c, 268 + cdx, CY - 84 - 52, 3, "6 ta", "9 000", t)
        carton(c, 726 + cdx, CY - 84 - 52, 5, "10 ta", "14 000", t, True)
        if cdx > 30:
            for i in range(4):
                q = rnd("wind", i)
                y = 1180 + 70 * i
                c.drawLine(60 + cdx * 0.5 - 200 * q[0], y, 60 + cdx * 0.8, y, line(WHITE, 6, 0.5 * (1 - cdx / 1100)))
    if t >= 24.06:
        sx, hop, sq = jump_in(t, 24.06, 24.44, -260, SX, 230)
        sm.update(x=sx, hop=hop / SS)
        sm["sq"] += sq
        sack(c, sm, u, None, None)
    if t >= 24.2:
        bx, hop, sq = jump_in(t, 24.2, 24.58, 1420, BX, 200)
        bg.update(x=bx, hop=hop / BS)
        bg["sq"] += sq
        sack(c, bg, u, None, None)
        for x0, tl in ((SX, 24.44), (BX, 24.58)):
            v = (t - tl) / 0.3
            if 0 < v < 1:
                for sg in (-1, 1):
                    c.drawOval(oval(x0 + sg * (110 + 70 * v), GY - 4 - 14 * v, 26 + 18 * v, 13 + 8 * v), fill((190, 190, 255), 0.45 * (1 - v), 6))
    panel(c, 1.0)
    if t < 23.8 - 1e-6:
        txt(c, "Bunda-chi?", W / 2, 501, 134, YELLOW, scale=0.88 + 0.12 * pop(t, 21.0, 0.24))
    else:
        s = 0.88 + 0.12 * pop(t, 23.8, 0.26)
        txt(c, "Do‘stingizga", W / 2, 440, 112, WHITE, scale=s)
        txt(c, "yuboring", W / 2, 566, 122, MINT, scale=s)
    chrome(c, t < 23.8 - 1e-6, False)


SCENES = [(3.5, sc1), (7.5, sc2), (11.5, sc3), (16.0, sc4), (21.0, sc5), (99.0, sc6)]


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
    bed = R.synth_music(49.0, sr=SR, bpm=96, seed=20)[20 * SR:20 * SR + n]
    bed = bed * (0.30 / np.abs(bed).max())
    dim = np.interp(np.arange(n) / SR, [0, 7.4, 7.5, 7.9, 8.2, 25], [1, 1, 0.55, 0.6, 1, 1])
    bed = bed * dim[:, None]
    fx = np.zeros((n, 2))
    g = np.random.default_rng(20)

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

    def snip(t0, pan):                                       # "chiq": two short metallic clicks
        for dt, f, a in ((0, 3100, 0.20), (0.045, 4300, 0.26)):
            put(t0 - 0.045 + dt, noise(0.035, 2500, 9000, lambda u: np.exp(-u * 9)), a, pan)
            put(t0 - 0.045 + dt, tone([(f, 1), (f * 1.51, 0.5)], 0.09, 55, 0.001), a * 0.4, pan)

    def rice(t0, d, a, pan):
        put(t0, noise(d, 3000, 9000, lambda u: np.sin(np.pi * u) ** 0.7 * (0.7 + 0.3 * np.sin(u * 90))), a, pan)

    # scene 1: timer ticks, flex, nudge
    for i in range(6):
        put(0.5 + i * 0.5, tone([(1250 if i % 2 else 1500, 1), (2900, 0.3)], 0.05, 70, 0.001), 0.10)
    for i in range(3):
        sweep(1.10 + i * 0.10, 170 + 40 * i, 230 + 50 * i, 0.09, 0.12, 6, 0.66)
    bell(1.24, 1568, 0.05, 0.6, 0.66)
    whoosh(2.22, 0.24, 0.10, 0.45)
    sweep(2.40, 520, 260, 0.22, 0.14, 7, 0.32)
    # scene 2
    popfx(3.5, 440, 0.12)
    for t0 in (3.72, 4.05):
        snip(t0, 0.42)
    snip(4.5, 0.36)
    rice(4.52, 0.42, 0.09, 0.32)
    bell(4.54, 1047, 0.07, 0.8, 0.36)
    whoosh(5.0, 0.3, 0.07)
    for q in BCUTS:
        snip(q, 0.62)
    rice(5.82, 0.5, 0.11, 0.68)
    bell(5.84, 988, 0.07, 0.8, 0.64)
    whoosh(6.74, 0.38, 0.08)
    # scene 3: stamp, puff, lift, pat
    thud(7.5, 0.60)
    put(7.5, noise(0.10, 300, 3000, lambda u: np.exp(-u * 7)), 0.30)
    for i, f in enumerate((784, 988, 1175, 1568)):
        bell(7.54 + i * 0.055, f, 0.06, 0.9)
    put(8.3, noise(0.55, 700, 4200, lambda u: np.minimum(1, u * 20) * np.exp(-u * 3.6)), 0.20, 0.66)
    sweep(8.32, 420, 120, 0.5, 0.10, 2.4, 0.66)
    whoosh(9.18, 0.3, 0.12, 0.38)
    popfx(9.3, 520, 0.12, 0.38)
    sweep(10.40, 420, 300, 0.32, 0.08, 4, 0.66)
    for i in range(3):
        put(10.55 + 0.36 * i, noise(0.06, 300, 1500, lambda u: np.exp(-u * 8)), 0.15, 0.58)
    # scene 4: shutter, flight, question, reading
    whoosh(11.5, 0.34, 0.09)
    for f in (1760, 1760):
        put(12.25 if f else 0, tone([(f, 1)], 0.07, 30, 0.001), 0.035)
    put(12.58, noise(0.04, 1500, 8000, lambda u: np.exp(-u * 8)), 0.26)
    put(12.66, noise(0.06, 1200, 6000, lambda u: np.exp(-u * 8)), 0.20)
    whoosh(13.2, 0.42, 0.10)
    popfx(13.9, 620, 0.13, 0.55)
    sweep(14.45, 300, 760, 0.30, 0.10, 4, 0.66)
    for i in range(11):
        put(14.86 + i * 0.09, tone([(900 + 60 * i, 1)], 0.05, 50, 0.001), 0.045, 0.40 + 0.02 * i)
    # scene 5
    popfx(16.0, 460, 0.10, 0.4)
    sweep(16.4, 560, 700, 0.12, 0.10, 8, 0.64)
    sweep(16.54, 640, 520, 0.14, 0.09, 8, 0.64)
    for i, f in enumerate((233, 196)):
        put(17.2 + i * 0.17, tone([(f, 1), (f * 2, 0.5), (f * 3, 0.35), (f * 4, 0.15)], 0.24, 9, 0.004), 0.16)
    whoosh(18.55, 0.4, 0.13)
    for i, (ht, _, _) in enumerate(HOPS[1:]):
        popfx(ht, 420 + 70 * i, 0.12)
        thud(ht, 0.14)
    for i, f in enumerate((1047, 1319, 1568, 2093)):
        bell(20.2 + i * 0.05, f, 0.075, 1.0)
    # scene 6
    popfx(21.0, 440, 0.13)
    put(22.3, noise(0.05, 1800, 7000, lambda u: np.exp(-u * 9)), 0.16, 0.6)
    popfx(22.38, 900, 0.08, 0.6)
    popfx(22.95, 1100, 0.04, 0.6)
    whoosh(23.8, 0.5, 0.14, 0.62)
    thud(24.18, 0.16)
    thud(24.44, 0.30, 0.36)
    thud(24.58, 0.36, 0.64)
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
    """Question, both sacks with weights and prices, the puzzled hamster between them; no answer."""
    s = skia.Surface(W, H)
    c = s.getCanvas()
    base_bg(c, 0.4)
    world(c)
    ham, sm, bg = place1(idle_ham(0.0), idle_small(0.3), idle_big(0.0))
    ham.update(cheek=0.95, look=(0.75, 0.15), hrot=-5.0, brow=(1.0, 0.9))
    bg.update(look=(-0.9, 0.0))
    stage1(c, 0.0, ham, sm, bg, ("2 kg", "5 kg"), ("30 000", "80 000"))
    O.DARS = DARS
    im, x, _ = O.chrome_img()
    c.save()
    c.clipRect(skia.Rect.MakeLTRB(0, 0, 330, H))
    c.drawImage(im, x, 300)
    c.restore()
    c.drawRRect(rr(334, 300, 462, 354, 27), fill(YELLOW))
    txt(c, "Misol", 398, 327, 30, NAVY_TOP, "bold")
    txt(c, "Kilosi qaysida", W / 2, 452, 116, shadow=0.8, weight="black")
    txt(c, "arzon?", W / 2, 604, 160, MINT, shadow=0.8, weight="black")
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
