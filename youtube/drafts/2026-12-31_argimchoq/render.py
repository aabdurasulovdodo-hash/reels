# -*- coding: utf-8 -*-
"""Ajabo Short: Arg'imchoq / The Seesaw (24 s, wordless).
usage: PYTHONPATH=/tmp/pylib python3 render.py audio | video | still T [T..] | seq T0 T1 STEP [x0 y0 x1 y1] | chars | loop      (audio first, then video)
needs: pip install --target /tmp/pylib pycairo opencv-python-headless numpy ; scratch files go to /tmp/argimchoq
pose(t) is a pure function of t. One angle, theta(t), places everything that touches the plank. Angles: clockwise on screen is positive."""
import sys, os, math, subprocess
import numpy as np, cairo, cv2

W, H, FPS, DUR = 1080, 1920, 30, 24.0
N = 720
D = '/tmp/argimchoq/'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '2026-12-31_argimchoq.mp4')
PX, PY, GY, HALF, TMAX = 500., 1230., 1330., 400., math.radians(14.5)
SM, G = math.sin(TMAX), 2450.
BUSH_Y, BACK_Y, CUSH_Y, HARE_Y = 1290, 1264, 1392, 1230
PAD = 24                                     # overscan of cached layers (camera dip)


# ---------- maths
def cl(x, a=0., b=1.): return max(a, min(b, x))
def sm(x): x = cl(x); return x * x * (3 - 2 * x)
def ss(t, a, b): return sm((t - a) / (b - a))
def lerp(a, b, k): return a + (b - a) * k
def mix(a, b, k): return tuple(p + (q - p) * k for p, q in zip(a, b))
def hx(s): s = s.lstrip('#'); return tuple(int(s[i:i + 2], 16) / 255 for i in (0, 2, 4))
def kf(t, *K):                               # smooth keyframes (t, v), (t, v) ...
    if t <= K[0][0]: return K[0][1]
    for (a, u), (b, v) in zip(K, K[1:]):
        if t < b: return lerp(u, v, sm((t - a) / (b - a)))
    return K[-1][1]
def hump(t, a, b): return math.sin(math.pi * cl((t - a) / (b - a))) if a < t < b else 0.
def spring(t, t0, f=4.2, d=7.): return 0. if t < t0 else math.exp(-d * (t - t0)) * math.cos(2 * math.pi * f * (t - t0))
def ring(t, t0, f=4.2, d=6.): return 0. if t < t0 else math.exp(-d * (t - t0)) * math.sin(2 * math.pi * f * (t - t0))
def cyc(t, n, ph=0.): return math.sin(2 * math.pi * (round(n * t / DUR + ph, 9) % 1))      # whole cycles per loop
def blink(t, times):                         # 1 = open
    o = 1.
    for b in times: o = min(o, cl(abs(t - b) / .085) ** 1.5)
    return o
def arc(p, q, u, h): return (lerp(p[0], q[0], u), lerp(p[1], q[1], u) - 4 * h * u * (1 - u))


# ---------- cairo helpers (path helpers add to the current path)
WHITE = (1, 1, 1); INK = hx('#2B1D22'); SHADE = hx('#3A1E3C')
def spl(c, P, closed=True):
    n = len(P); c.new_sub_path(); c.move_to(*P[0])
    for i in range(n if closed else n - 1):
        g = (lambda j: P[j % n]) if closed else (lambda j: P[max(0, min(n - 1, j))])
        a, b, d, e = g(i - 1), g(i), g(i + 1), g(i + 2)
        c.curve_to(b[0] + (d[0] - a[0]) / 6, b[1] + (d[1] - a[1]) / 6, d[0] - (e[0] - b[0]) / 6, d[1] - (e[1] - b[1]) / 6, *d)
    if closed: c.close_path()
def sym(R): return R + [(-x, y) for x, y in reversed(R) if abs(x) > .01]       # right half, bottom to top, then mirrored
def ell(c, x, y, rx, ry, rot=0.):
    c.new_sub_path(); m = c.get_matrix(); c.translate(x, y); c.rotate(rot); c.scale(max(rx, .01), max(ry, .01)); c.arc(0, 0, 1, 0, 2 * math.pi); c.set_matrix(m); c.close_path()
def bez(a, b, d, u): v = 1 - u; return (v * v * a[0] + 2 * u * v * b[0] + u * u * d[0], v * v * a[1] + 2 * u * v * b[1] + u * u * d[1])
def tube(c, a, b, d, wf, n=16):              # fat curve, wf(u) = half width
    L, R = [], []
    for i in range(n + 1):
        u = i / n; x, y = bez(a, b, d, u); dx = 2 * (1 - u) * (b[0] - a[0]) + 2 * u * (d[0] - b[0]); dy = 2 * (1 - u) * (b[1] - a[1]) + 2 * u * (d[1] - b[1])
        q = math.hypot(dx, dy) or 1.; w = wf(u); L.append((x - dy / q * w, y + dx / q * w)); R.append((x + dy / q * w, y - dx / q * w))
        if i in (0, n):
            s = -1 if i == 0 else 1; A = [(x + w * (s * math.cos(a) * dx - math.sin(a) * dy) / q, y + w * (s * math.cos(a) * dy + math.sin(a) * dx) / q) for a in (-.9, -.45, 0, .45, .9)]
            if i == 0: L = A + L
            else: L += A[::-1]
    spl(c, L + R[::-1])
def rgb(c, col, a=1.): c.set_source_rgba(*col, a)
def fill(c, path, col, a=1.): c.new_path(); path(c); rgb(c, col, a); c.fill()
def line(c, P, col, w, a=1.): c.new_path(); spl(c, P, False); rgb(c, col, a); c.set_line_width(w); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
def outline(c, paths, col, w):               # union silhouette: strokes first, fills on top
    rgb(c, col); c.set_line_width(2 * w); c.set_line_join(cairo.LINE_JOIN_ROUND)
    for p in paths: c.new_path(); p(c); c.stroke()
def shade(c, path, col, x, y, r, off=None, lt=.26, dk=.24, a=.13):
    off = off or (-r * .09, -r * .13)
    g = cairo.RadialGradient(x - r * .35, y - r * .5, r * .05, x - r * .1, y - r * .12, r * 1.3)
    g.add_color_stop_rgb(0, *mix(col, (1, .97, .88), lt)); g.add_color_stop_rgb(.5, *col); g.add_color_stop_rgb(1, *mix(col, SHADE, dk))
    c.save(); c.new_path(); path(c); c.set_source(g); c.fill_preserve(); c.clip()
    c.new_path(); c.rectangle(x - 4 * r, y - 4 * r, 8 * r, 8 * r); c.save(); c.translate(*off); path(c); c.restore()
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); rgb(c, SHADE, a); c.fill(); c.set_fill_rule(cairo.FILL_RULE_WINDING); c.restore()
def soft(c, x, y, rx, ry, col, a):           # soft radial spot
    c.save(); c.translate(x, y); c.scale(rx, ry); g = cairo.RadialGradient(0, 0, 0, 0, 0, 1); g.add_color_stop_rgba(0, *col, a); g.add_color_stop_rgba(.45, *col, a * .6); g.add_color_stop_rgba(1, *col, 0)
    c.set_source(g); c.arc(0, 0, 1, 0, 7); c.fill(); c.restore()

def arm(c, s, h, bend, w0, w1, col, ol, lw, paw=None, pr=1.25, up=0.):
    """arm from shoulder s to hand h, drawn over the body; its outline fades out at the shoulder so it grows out of the fur"""
    dx, dy = h[0] - s[0], h[1] - s[1]; q = math.hypot(dx, dy) or 1.; m = ((s[0] + h[0]) / 2 - dy * bend, (s[1] + h[1]) / 2 + dx * bend)
    path = lambda c: tube(c, s, m, h, lambda u: lerp(w0, w1, u ** .8))
    pw = lambda c: ell(c, h[0], h[1], w1 * pr, w1 * pr * .94, math.atan2(dy, dx))
    def fade(k, a0=0., f0=.12, f1=.5):
        g = cairo.LinearGradient(*s, s[0] + dx, s[1] + dy); g.add_color_stop_rgba(0, *k, a0); g.add_color_stop_rgba(f0, *k, a0); g.add_color_stop_rgba(f1, *k, 1); return g
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(2 * lw)
    for p in (path, pw): c.new_path(); p(c); c.set_source(fade(ol)); c.stroke()
    c.new_path(); path(c); c.set_source(fade(col, 0., .0, .26)); c.fill()
    c.save(); c.new_path(); path(c); c.clip(); c.new_path(); c.save(); c.translate(w1 * .45, w1 * .5); path(c); c.restore()
    c.set_source(fade(mix(col, (1, .97, .88), .13), 0., .2, .6)); c.fill(); c.restore()
    if paw:
        g = cairo.LinearGradient(*s, *h); g.add_color_stop_rgba(.48, *paw, 0); g.add_color_stop_rgba(.72, *paw, 1); c.new_path(); path(c); c.set_source(g); c.fill()
    shade(c, pw, paw or col, h[0], h[1], w1 * 1.4, lt=.2, dk=.12, a=.1)

def under(c, body, arms, col, ol, lw, extra=()):
    """union outline of body and arms, then flat arms; the body goes on top, so shoulders join without a seam"""
    P = []
    for s, h, bend, w0, w1 in arms:
        m = ((s[0] + h[0]) / 2 - (h[1] - s[1]) * bend, (s[1] + h[1]) / 2 + (h[0] - s[0]) * bend); P.append(lambda c, s=s, m=m, h=h, w0=w0, w1=w1: tube(c, s, m, h, lambda u: lerp(w0, w1, u ** .8)))
    outline(c, P + [body] + list(extra), ol, lw)
    for p in P: fill(c, p, col)

def eye(c, x, y, rx, ry, lk=(0, 0), op=1., happy=0., big=1., rim=None, skin=(1, 1, 1)):
    rx *= big; ry *= big
    if happy > .5:                           # joyful closed eye
        line(c, [(x - rx * 1.25, y + ry * .35), (x - rx * .6, y - ry * .38), (x, y - ry * .55), (x + rx * .6, y - ry * .38), (x + rx * 1.25, y + ry * .35)], INK, rx * .52); return
    if op < .16: line(c, [(x - rx * 1.2, y), (x, y + ry * .36), (x + rx * 1.2, y)], INK, rx * .46); return
    c.save(); hy = ry * op
    if rim:
        ell(c, x, y, rx * 1.3, hy * 1.2); rgb(c, rim); c.fill_preserve(); c.clip()
        ox, oy = lk[0] * rx * .42, lk[1] * hy * .3
    else: ox, oy = lk[0] * rx * .3, lk[1] * ry * .2
    c.new_path(); ell(c, x + ox, y + oy, rx, hy); g = cairo.LinearGradient(0, y - ry, 0, y + ry); g.add_color_stop_rgb(0, *INK); g.add_color_stop_rgb(.55, *INK); g.add_color_stop_rgb(1, *mix(INK, hx('#8A5A4A'), .6)); c.set_source(g); c.fill()
    if op > .4: fill(c, lambda c: ell(c, x + ox - rx * .26 + lk[0] * rx * .16, y + oy - hy * .4, rx * .36, rx * .4 * min(1, op * 1.2)), WHITE)
    c.restore()

def brow(c, x, y, w, side, ang, col, lw, curve=.28):   # ang > 0: inner end up (kind / worried), < 0: effort
    i, o = -side * w, side * w; line(c, [(x + i, y - ang * w), (x, y - w * curve), (x + o, y + ang * w)], col, lw)

def mouth(c, x, y, w, sml, grin, lw, col=INK, wav=0.):
    if grin > .08:
        def p(c): c.new_sub_path(); c.move_to(x - w, y - w * .12); c.curve_to(x - w * .4, y + w * .16, x + w * .4, y + w * .16, x + w, y - w * .12); c.curve_to(x + w * .85, y + w * 1.25 * grin, x - w * .85, y + w * 1.25 * grin, x - w, y - w * .12); c.close_path()
        c.save(); c.new_path(); p(c); rgb(c, hx('#6E2A33')); c.fill_preserve(); c.clip(); fill(c, lambda c: ell(c, x, y + w * (.35 + .62 * grin), w * .62, w * .42), hx('#F08A86')); c.restore()
        c.new_path(); p(c); rgb(c, col); c.set_line_width(lw); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    else: line(c, [(x - w, y - w * .38 * sml), (x - w * .5, y + w * (.12 * sml + wav)), (x, y + w * (.26 * sml)), (x + w * .5, y + w * (.12 * sml - wav)), (x + w, y - w * .38 * sml)], col, lw)

def clover(c, x, y, s, rot=0., col=hx('#5DB45F')):
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(s, s); line(c, [(0, 0), (.12, .55), (.02, 1.)], hx('#3E8A4B'), .14)
    for a in (-2.094, 0, 2.094):
        c.save(); c.rotate(a); p = lambda c: (c.new_sub_path(), c.move_to(0, 0), c.curve_to(-.75, -.25, -.62, -1.05, -.2, -.98), c.curve_to(-.06, -.96, 0, -.86, 0, -.8), c.curve_to(0, -.86, .06, -.96, .2, -.98), c.curve_to(.62, -1.05, .75, -.25, 0, 0), c.close_path())
        c.new_path(); p(c); rgb(c, hx('#3E8A4B')); c.set_line_width(.16); c.stroke(); fill(c, p, col); line(c, [(0, -.12), (0, -.62)], hx('#BFE8A8'), .09, .8); c.restore()
    c.restore()


# ---------- characters. Origin = middle of the bottom, y up is negative. yaw -1 looks left, +1 right.
BR, BRM, BRN, BRD = hx('#A8663F'), hx('#E3BE94'), hx('#4A2E25'), hx('#6A3A26')
NECK = -222.
def bear_mat(B):
    m = cairo.Matrix(); m.translate(B['x'], B['y']); m.rotate(B['tilt']); s = B['sq']; m.scale(1 / math.sqrt(1 - s) if s > 0 else math.sqrt(1 / (1 - s)), 1 - s); return m
def bear_head(m, B): m.translate(0, NECK + B.get('hy', 0)); m.rotate(B['ht']); m.translate(0, -NECK)
def bear_pt(B, x, y, head=False):
    m = bear_mat(B)
    if head: bear_head(m, B)
    return m.transform_point(x, y)
def bear_nose(B): return bear_pt(B, B['yaw'] * 84 - 36 * B.get('snout', 0), -279, True)      # snout: the muzzle stretches out so both eyes stay clear of the mouse

def bear(c, B):
    yw, rel, sn = B['yaw'], math.tan(B['rel']), B.get('snout', 0.); c.save(); c.transform(bear_mat(B)); LW = 2.6
    def fx(p): x, y = p; return (x, y + x * rel * cl(1 + y / 120))
    body = lambda c: spl(c, [fx(p) for p in sym([(0, 1), (70, 1), (122, -12), (147, -62), (134, -122), (110, -172), (84, -212), (46, -236), (0, -242)])])
    feet = [(sd, 112 * sd, 112 * sd * rel - 37 + B.get('foot', (0, 0))[(sd + 1) // 2]) for sd in (-1, 1)]
    legs = [(lambda c, sd=sd, x=x, y=y: tube(c, (sd * 62, -50 + 62 * sd * rel), (sd * 92, -62 + 92 * sd * rel), (x, y), lambda u: lerp(48, 36, u))) for sd, x, y in feet]
    soles = [(lambda c, sd=sd, x=x, y=y: ell(c, x, y, 39, 42, sd * .22)) for sd, x, y in feet]
    AR = [((sd * 74, -174 - B.get('shr', 0)), B['hands'][i], B.get('bend', (.16, -.16))[i], 33, 24) for i, sd in enumerate((-1, 1))]
    under(c, body, AR, BR, BRD, LW, legs + soles)
    shade(c, body, BR, 0, -110, 165, off=(-14, -12))
    c.save(); c.new_path(); body(c); c.clip(); soft(c, yw * 10, -92, 112, 112, BRM, .75); soft(c, yw * 10, -92, 92, 92, BRM, .35)      # pale belly
    c.new_path(); c.set_line_cap(cairo.LINE_CAP_ROUND)                                                                          # crescent on one shoulder
    c.save(); c.translate(72, -188); c.rotate(.75); c.new_path(); c.arc(0, 0, 21, .15 * math.pi, .85 * math.pi); c.arc_negative(0, -9, 21.5, .80 * math.pi, .20 * math.pi); c.close_path(); rgb(c, hx('#F3DDBD')); c.fill(); c.restore()
    for x, y in ((-12, -168), (4, -160), (20, -169)): line(c, [(x - 7, y - 6), (x, y + 3), (x + 7, y - 6)], BRD, 2.4, .30)
    c.restore()
    for (sd, x, y), lg, so in zip(feet, legs, soles):
        c.new_path(); lg(c); g = cairo.LinearGradient(sd * 66, 0, sd * 112, 0); g.add_color_stop_rgba(0, *BRD, 0); g.add_color_stop_rgba(1, *BRD, .9); c.set_source(g); c.set_line_width(2 * LW); c.stroke()
        g = cairo.LinearGradient(sd * 38, 0, sd * 98, 0); g.add_color_stop_rgba(0, *BR, 0); g.add_color_stop_rgba(1, *mix(BR, (1, .97, .88), .05), 1); c.new_path(); lg(c); c.set_source(g); c.fill()
        outline(c, [so], BRD, LW); shade(c, so, BR, x, y, 46, lt=.18)
        c.save(); c.translate(x, y); c.rotate(sd * .22); fill(c, lambda c: spl(c, [(-19, 12), (-13, -4), (0, -8), (13, -4), (19, 12), (10, 27), (-10, 27)]), BRM)
        for a in (-.62, 0, .62): fill(c, lambda c: ell(c, 25 * math.sin(a), 2 - 24 * math.cos(a), 7.4, 8), BRM)
        c.restore()
    # head
    c.save(); m = c.get_matrix(); h = cairo.Matrix(); bear_head(h, B); c.transform(h); c.translate(0, -287)
    head = lambda c: spl(c, sym([(0, 74), (46, 70), (84, 46), (101, 8), (92, -38), (62, -72), (26, -86), (0, -88)]))
    ea = B.get('ear', 0.)
    ears = [(lambda c, sd=sd: ell(c, sd * 82 - yw * 8, -58 - 5 * ea, 27, 29 + 3 * ea, sd * .5)) for sd in (-1, 1)]
    mx = yw * 62 - 32 * sn; mz = lambda c: ell(c, mx, 36, 54 - 4 * abs(yw) + 5 * sn, 37)
    outline(c, [head, mz] + ears, BRD, LW)
    for sd, e in zip((-1, 1), ears): shade(c, e, BR, sd * 82 - yw * 8, -58, 32, lt=.12); fill(c, lambda c: ell(c, sd * 80 - yw * 11, -55 - 5 * ea, 15, 17, sd * .5), hx('#D99A74'))
    shade(c, head, BR, 0, -10, 112, off=(-9, -12), lt=.3)
    line(c, [(-15, -84), (-9, -101), (2, -88)], BRD, 9.4); line(c, [(0, -86), (10, -104), (14, -84)], BRD, 9.4); line(c, [(-15, -82), (-9, -100), (2, -86)], BR, 5); line(c, [(0, -84), (10, -103), (14, -82)], BR, 5); soft(c, 0, -76, 24, 15, mix(BR, (1, .97, .88), .16), 1)
    c.save(); c.new_path(); head(c); c.clip()
    for sd in (-1, 1): soft(c, yw * 34 + sd * 64, 24, 30, 21, hx('#F08A6A'), .42)
    c.restore()
    shade(c, mz, BRM, mx, 36, 58, lt=.35, dk=.14, a=.09)
    nx = yw * 84 - 36 * sn; lk, cr, bg = B['look'], B.get('cross', 0), B.get('big', 1.)
    for sd in (-1, 1):
        ex = yw * 34 + sd * (39 - 4 * abs(yw)) + 15 * sn; ey = -19
        l = (lerp(lk[0], -1.45 * sd, cr), lerp(lk[1], .9, cr))
        eye(c, ex, ey, 11.5, 15.5, l, B.get('open', 1.), B.get('happy', 0), bg, rim=hx('#FFF6E8'))
        brow(c, ex + sd * 2, ey - 31 - 9 * B.get('brow', 0) - 8 * (bg - 1), 15, sd, B.get('ba', 0.) , BRD, 7.5)
    nx, ny = yw * 84 - 36 * sn, 22
    mouth(c, yw * 70 - 32 * sn, 50, 21, B.get('smile', .8), B.get('grin', 0), 3.4, BRN)
    if B.get('grin', 0) < .08: line(c, [(yw * 80 - 35 * sn, 30), (yw * 73 - 32 * sn, 52)], BRN, 3.2)
    nose = lambda c: spl(c, [(nx - 31, ny - 9), (nx - 14, ny - 15), (nx + 14, ny - 15), (nx + 31, ny - 9), (nx + 21, ny + 8), (nx, ny + 15), (nx - 21, ny + 8)])
    c.save(); ns = B.get('nsq', 0); c.translate(nx, ny + 14); c.scale(1 + ns * .5, 1 - ns); c.translate(-nx, -ny - 14); shade(c, nose, BRN, nx, ny, 32, lt=.1, a=.2); fill(c, lambda c: ell(c, nx - 9, ny - 7, 10, 3.6, -.08), WHITE, .5); c.restore()
    c.restore()
    for i, sd in enumerate((-1, 1)):
        hd = B['hands'][i]; arm(c, *AR[i], BR, BRD, LW, pr=1.14)
        if B.get('palm', 0) > .02:
            a = cl(B['palm']); fill(c, lambda c: ell(c, hd[0] + sd * 2, hd[1] - 3, 13, 10, sd * -.3), BRM, a)
    c.restore()

def base(c, A, hgt):                         # placement shared by the small ones: feet at (x, y), rotation about the feet or the middle
    c.translate(A['x'], A['y']); mid = A.get('spin', 0.)
    if mid: c.translate(0, -hgt * .45); c.rotate(mid); c.translate(0, hgt * .45)
    c.rotate(A.get('rot', 0.)); s = A.get('sq', 0.); c.scale(1 / math.sqrt(1 - s), 1 - s)

MO, MOB, MOE, MOD = hx('#8E8AA8'), hx('#E9E2EE'), hx('#F0A9A0'), hx('#55506F')
def mouse(c, A):
    c.save(); base(c, A, 80); yw = A.get('yaw', .8); LW = 1.7; cr = A.get('crouch', 0.); hy = -53 + 13 * cr; dr = A.get('droop', 0.); hd = A.get('ht', 0.)
    # tail, 70 px, tufted. tl: 0 = lively S-curve up, 1 = hangs down
    tl, sw = A.get('tail', 0.), A.get('wag', 0.); sd = -1 if yw >= 0 else 1; sd = A.get('tside', sd)
    p0, p1, p2 = (sd * 17, -8), (sd * lerp(52, 40, tl), lerp(4, -14, tl)), (sd * lerp(38, 38, tl) + 8 * sw, lerp(-50, 46, tl) + 4 * sw)
    tp = lambda c: tube(c, p0, p1, p2, lambda u: lerp(3.6, 2.2, u)); q = bez(p0, p1, p2, .9); an = math.atan2(p2[1] - q[1], p2[0] - q[0])
    tf = lambda c: (c.save(), c.translate(*p2), c.rotate(an), spl(c, [(-5, 0), (0, -5.5), (9, -5), (17, 0), (9, 5), (0, 5.5)]), c.restore())
    outline(c, [tp, tf], MOD, LW); fill(c, tp, mix(MO, MOE, .35)); fill(c, tf, mix(MO, WHITE, .25))
    ft = A.get('feet', (0, 0))
    feet = [(lambda c, s=s, f=f: ell(c, s * 11 + yw * 4 + f * 9, -3.6 - max(0, f) * 6, 10, 5)) for s, f in zip((-1, 1), ft)]
    k = 1 - .25 * cr
    body = lambda c: spl(c, sym([(0, -2), (17, -2.5), (26, -12 * k), (24, -26 * k), (16, -40 * k), (0, -48 * k)]))
    hands = A.get('hands', ((-13, -20), (13, -20))); AR = [((s * A.get('shx', 14) + yw * 2, -32 * k), h, -.18 * s * (1 if A.get('shx', 14) < 18 else -.3), 6.5, 5) for s, h in zip((-1, 1), hands)]
    under(c, body, AR, MO, MOD, LW); shade(c, body, MO, 0, -22, 32)
    c.save(); c.new_path(); body(c); c.clip(); fill(c, lambda c: ell(c, yw * 5, -16 * k, 16, 19 * k), MOB); c.restore()
    outline(c, feet, mix(MOE, MOD, .55), LW)
    for f in feet: fill(c, f, MOE)
    def arms():
        for q in AR: arm(c, *q, MO, MOD, LW, paw=MOE, pr=1.15)
    if not A.get('armtop'): arms()
    c.save(); c.translate(0, hy + 14); c.rotate(hd); c.translate(0, -14)
    for s in (-1, 1):                        # ears: ovals, the right one folded at the tip
        c.save(); c.translate(s * 16 - yw * 3, -12); c.rotate(s * lerp(.42, 1.95, dr) + A.get('eback', 0.) * -(1 if yw >= 0 else -1) * .75 + A.get('eflop', 0.) * s)
        e = lambda c: ell(c, 0, -14, 12.5, 17); outline(c, [e], MOD, LW); shade(c, e, MO, 0, -14, 17, a=0); fill(c, lambda c: ell(c, 0, -12.5, 8, 12), MOE)
        if s == 1:
            fl = lambda c: spl(c, [(-11.5, -21), (-6, -29), (2, -31.5), (9, -28), (12, -21), (7, -13.5), (0, -14), (-6, -18)]); outline(c, [fl], MOD, 1.3); fill(c, fl, mix(MO, WHITE, .2))
        c.restore()
    head = lambda c: spl(c, sym([(0, 22), (15, 20.5), (26, 9), (26.5, -5), (17, -20), (0, -25)])); sn = lambda c: ell(c, yw * 19, 6, 12.5, 9.5)
    outline(c, [head, sn], MOD, LW); shade(c, head, MO, 0, 0, 29); shade(c, sn, mix(MO, MOB, .55), yw * 19, 6, 13, a=0, dk=.05)
    lk, bg = A.get('look', (0, 0)), A.get('big', 1.)
    for s in (-1, 1): soft(c, yw * 9 + s * 15, 7, 8, 5.5, hx('#F2879A'), .6)
    for s in (-1, 1):
        ex = yw * 8 + s * 11; eye(c, ex, -5, 5.3, 7.2, lk, A.get('open', 1.), A.get('happy', 0), bg, rim=hx('#FBF8FF') if bg > 1.12 else None)
        brow(c, ex + s, -15.5 - 3.5 * A.get('brow', 0) - 5 * (bg - 1), 5, s, A.get('ba', 0.), MOD, 2.3)
    nx = yw * 29; mouth(c, yw * 20, 11, 6, A.get('smile', .8), A.get('grin', 0), 1.6, hx('#4A3550'))
    for s in (-1, 1):
        for j in (-1, 1): line(c, [(yw * 19 + s * 8, 6 + j), (yw * 19 + s * 21, 5 + j * 4.5 + 3 * dr)], WHITE, 1., .75)
    fill(c, lambda c: ell(c, nx, 1.5, 4.6, 3.6), hx('#D9667A')); fill(c, lambda c: ell(c, nx - 1.3, .4, 1.4, 1), WHITE, .8)
    c.restore()
    if A.get('armtop'): arms()
    c.restore()

FX, FXC, FXP, FXD = hx('#E88B4A'), hx('#FFF1DC'), hx('#6B3F35'), hx('#9A4A26')
def fox_h(A): return (206 - 74 * A.get('crouch', 0.) - 22) * (1 - A.get('sq', 0.))
def fox(c, A):
    c.save(); base(c, A, 200); yw = A.get('yaw', .7); cr = A.get('crouch', 0.); LW = 2.1; k = 1 - .56 * cr; hy = -143 + 74 * cr; w = 1 + .12 * cr
    ts, tu = A.get('tside', -1 if yw >= 0 else 1), A.get('tup', .35); wg = A.get('wag', 0.)
    p0, p1 = (ts * 22, -16), (ts * lerp(104, 92, tu), lerp(12, -4, tu)); p2 = (ts * lerp(122, 78, tu) + wg * 8, lerp(-62, -128, tu) + abs(wg) * 3)
    wf = lambda u: 9 + 27 * math.sin(math.pi * min(1., u * 1.02) ** 1.25) ** .8 * (1 if u < .99 else .4)
    tl = lambda c: tube(c, p0, p1, p2, wf, 20); q0, q1, q2 = bez(p0, p1, p2, .28), bez(p0, p1, p2, .62), bez(p0, p1, p2, 1.0)
    q1 = (2 * q1[0] - .5 * (q0[0] + q2[0]), 2 * q1[1] - .5 * (q0[1] + q2[1]))
    outline(c, [tl], FXD, LW); shade(c, tl, FX, (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2, 74, off=(-6, -8))
    c.save(); c.new_path(); tl(c); c.clip(); fill(c, lambda c: tube(c, q0, q1, q2, lambda u: 2 + 11 * math.sin(math.pi * (.06 + .86 * u)) ** .8), FXC); c.restore()
    ft = A.get('feet', (0, 0))
    feet = [(lambda c, s=s, f=f: ell(c, s * 25 * w + yw * 6 + f * 14, -8 - max(0, f) * 10, 20, 9.5)) for s, f in zip((-1, 1), ft)]
    body = lambda c: spl(c, [(x * w, y * k) for x, y in sym([(0, -2), (32, -3), (47, -20), (44, -52), (33, -88), (29, -118), (18, -134), (0, -138)])])
    hands = A.get('hands', ((-24, -52), (24, -52))); AR = [((s * 21, -102 * k), h, -.2 * s, 12.5, 9.5) for s, h in zip((-1, 1), hands)]
    under(c, body, AR, FX, FXD, LW); shade(c, body, FX, 0, -66 * k, 78, off=(-7, -7))
    c.save(); c.new_path(); body(c); c.clip(); fill(c, lambda c: spl(c, [(x + yw * 6, y * k) for x, y in [(0, -10), (22, -24), (25, -55), (19, -84), (22, -112), (0, -124), (-22, -112), (-19, -84), (-25, -55), (-22, -24)]]), FXC)
    for x, y in ((-9, -84), (0, -76), (9, -84)): line(c, [(x + yw * 6 - 5, (y - 5) * k), (x + yw * 6, y * k + 2), (x + yw * 6 + 5, (y - 5) * k)], hx('#E3C49C'), 2)
    c.restore()
    outline(c, feet, hx('#43261F'), LW)
    for f in feet: shade(c, f, FXP, 0, -10, 40, a=.0)
    c.save(); c.translate(0, hy + 26); c.rotate(A.get('ht', 0.)); c.translate(0, -26)
    fo = A.get('eflop', 0.)
    for s in (-1, 1):
        c.save(); c.translate(s * 35 - yw * 4, -22); c.rotate(s * (.10 + .8 * fo)); e = lambda c: spl(c, [(-19, 8), (-15, -16), (-4, -38), (3, -41), (10, -30), (19, -8), (19, 10)]) if s > 0 else spl(c, [(19, 8), (15, -16), (4, -38), (-3, -41), (-10, -30), (-19, -8), (-19, 10)])
        outline(c, [e], FXD, LW); shade(c, e, FX, 0, -14, 28, a=0); c.save(); c.new_path(); e(c); c.clip(); soft(c, 0, -44, 26, 24, FXP, 1); c.restore()
        fill(c, lambda c: spl(c, [(-9, 6), (-6, -12), (0, -25), (7, -10), (9, 6)]), hx('#F7CDB0')); c.restore()
    head = lambda c: spl(c, sym([(0, 34), (18, 31), (38, 24), (61, 15), (55, -3), (46, -23), (24, -38), (0, -41)])); mz = lambda c: spl(c, [(yw * 24 - 24, 10), (yw * 30 - 10, 0), (yw * 30 + 10, 0), (yw * 24 + 24, 10), (yw * 28 + 15, 25), (yw * 28, 30), (yw * 28 - 15, 25)])
    outline(c, [head, mz], FXD, LW); shade(c, head, FX, 0, -4, 58, off=(-5, -7))
    c.save(); c.new_path(); head(c); c.clip()
    for s in (-1, 1): fill(c, lambda c: spl(c, [(s * 70, 2), (s * 40 + yw * 10, 0), (s * 19 + yw * 18, 10), (s * 3 + yw * 24, 26), (s * 6, 46), (s * 60, 40)]), FXC); soft(c, yw * 17 + s * 36, 11, 16, 10, hx('#F2805F'), .55)
    c.restore(); shade(c, mz, FXC, yw * 28, 14, 26, a=.0, lt=.3, dk=.08)
    for s in (-1, 1):
        ex = yw * 17 + s * 21; eye(c, ex, -8, 6.6, 9.2, A.get('look', (0, 0)), A.get('open', 1.), A.get('happy', 0), A.get('big', 1.), rim=hx('#FFF9EF')); brow(c, ex + s * 2, -25 - 6 * A.get('brow', 0), 8, s, A.get('ba', 0.), FXP, 4)
    mouth(c, yw * 30, 17, 10, A.get('smile', .8), A.get('grin', 0), 2.3, FXP); fill(c, lambda c: spl(c, [(yw * 36 - 10, 1), (yw * 36, -3), (yw * 36 + 10, 1), (yw * 36 + 4, 9), (yw * 36 - 4, 9)]), INK); fill(c, lambda c: ell(c, yw * 36 - 3, 1, 3.4, 1.8), WHITE, .6)
    if A.get('clover'): clover(c, -34 - yw * 4, -50, 15 * A['clover'], -.3)
    c.restore()
    for q in AR: arm(c, *q, FX, FXD, LW, paw=FXP, pr=1.2)
    c.restore()

HA, HAT, HAD, HAL = hx('#CDB592'), hx('#7A6248'), hx('#7C6243'), hx('#F6EBD8')
def hare_h(A): return (150 - 44 * A.get('crouch', 0.)) * (1 - A.get('sq', 0.)) - 5
def hare(c, A):
    c.save(); base(c, A, 150); yw = A.get('yaw', .7); cr = A.get('crouch', 0.); LW = 2.; k = 1 - .34 * cr; hy = -103 + 42 * cr; ts = A.get('tside', -1 if yw >= 0 else 1)
    pf = lambda c: ell(c, ts * 45, -20, 15, 14); outline(c, [pf], HAD, LW); shade(c, pf, HAL, ts * 45, -20, 17)
    ft = A.get('feet', (0, 0)); feet = [(lambda c, s=s, f=f: ell(c, s * 24 + yw * 8 + f * 16, -7 - max(0, f) * 9, 25, 8.5)) for s, f in zip((-1, 1), ft)]
    body = lambda c: spl(c, [(x, y * k) for x, y in sym([(0, -3), (28, -4), (45, -22), (46, -46), (33, -70), (0, -82)])])
    AR = [((s * 26, -60 * k), h, -.2 * s, 11, 8.5) for s, h in zip((-1, 1), A.get('hands', ((-18, -40), (18, -40))))]
    under(c, body, AR, HA, HAD, LW, feet); shade(c, body, HA, 0, -40, 54)
    c.save(); c.new_path(); body(c); c.clip(); fill(c, lambda c: ell(c, yw * 6, -36 * k, 27, 33 * k), HAL); c.restore()
    outline(c, feet, HAD, LW)
    for f in feet: shade(c, f, mix(HA, HAL, .3), 0, -10, 50, a=0)
    c.save(); c.translate(0, hy + 20); c.rotate(A.get('ht', 0.)); c.translate(0, -20); ea = A.get('ears', (-.16, .24)); eb = A.get('ebend', 0.)
    for s, L, a in ((-1, 82, ea[0]), (1, 62, ea[1])):    # unequal ears
        c.save(); c.translate(s * 17 - yw * 3, -29); c.rotate(a); p2 = (eb * 30, -L + abs(eb) * 9); p1 = (-eb * 10, -L * .55); wf = lambda u: 6 + 7.5 * math.sin(math.pi * min(1, .12 + u * .8))
        e = lambda c: tube(c, (0, 6), p1, p2, wf); outline(c, [e], HAD, LW); shade(c, e, HA, 0, -L / 2, L * .6, a=0)
        fill(c, lambda c: tube(c, (0, -4), (p1[0], p1[1]), (p2[0] * .8, p2[1] * .8), lambda u: 5.6 * math.sin(math.pi * (.15 + .75 * u))), hx('#EDB9A4'))
        c.save(); c.new_path(); e(c); c.clip(); soft(c, p2[0], p2[1] - 8, 30, 36, HAT, 1); soft(c, p2[0], p2[1] - 8, 24, 27, HAT, 1); c.restore(); c.restore()
    head = lambda c: spl(c, sym([(0, 37), (25, 34), (44, 17), (45, -6), (33, -30), (14, -41), (0, -43)])); mz = lambda c: ell(c, yw * 22, 14, 21, 15)
    outline(c, [head], HAD, LW); shade(c, head, HA, 0, 0, 48, off=(-5, -6))
    c.save(); c.new_path(); head(c); c.clip(); fill(c, mz, HAL)
    for s in (-1, 1): soft(c, yw * 15 + s * 29, 11, 13, 9, hx('#EE8878'), .6)
    c.restore()
    for s in (-1, 1): ex = yw * 14 + s * 18; eye(c, ex, -7, 6.8, 9.6, A.get('look', (0, 0)), A.get('open', 1.), A.get('happy', 0), A.get('big', 1.), rim=hx('#FFFBF2')); brow(c, ex + s * 2, -24 - 5 * A.get('brow', 0), 7, s, A.get('ba', 0.), HAT, 3.6)
    mouth(c, yw * 23, 17, 9, A.get('smile', .8), A.get('grin', 0), 2.1, hx('#5B4030')); fill(c, lambda c: spl(c, [(yw * 26 - 7, 5), (yw * 26, 2.5), (yw * 26 + 7, 5), (yw * 26, 12)]), hx('#B9655F'))
    if A.get('clover'): clover(c, 2, -46, 14 * A['clover'], .2)
    c.restore()
    for q in AR: arm(c, *q, HA, HAD, LW, pr=1.15)
    c.restore()

HG, HGF, HGD = hx('#7B5B4C'), hx('#EBCFAE'), hx('#4B332B')
def hog_h(A): return 95 * (1 - A.get('sq', 0.))
def hedgehog(c, A):
    c.save(); base(c, A, 100); yw = A.get('yaw', .7); LW = 1.9; pf = A.get('puff', 0.)
    def leaf(a, r, L, w, col):
        c.save(); c.translate(-yw * 5 + r * math.sin(a) * 1.02, -46 - r * math.cos(a) * .94); c.rotate(a); p = lambda c: (c.new_sub_path(), c.move_to(-w * .55, 6), c.curve_to(-w * 1.15, -L * .4, -w * .5, -L * .92, 0, -L), c.curve_to(w * .5, -L * .92, w * 1.15, -L * .4, w * .55, 6), c.close_path())
        outline(c, [p], HGD, 1.5); g = cairo.LinearGradient(0, 6, 0, -L); g.add_color_stop_rgb(0, *mix(col, SHADE, .35)); g.add_color_stop_rgb(.55, *col); g.add_color_stop_rgb(1, *mix(col, hx('#E8C9A0'), .5)); c.new_path(); p(c); c.set_source(g); c.fill(); c.restore()
    fill(c, lambda c: ell(c, -yw * 5, -44, 42, 41), HGD)
    for r, n, L, off in ((31, 13, 21, 0), (22, 11, 20, .5), (12, 8, 19, 0)):
        for i in range(n):
            a = lerp(-2.15, 2.15, (i + off) / (n - 1 + 2 * off)); leaf(a, r, L + 3 * pf, 8.5, mix(HG, hx('#A07A60'), .25 * ((i + (r > 25)) % 2)))
    ft = A.get('feet', (0, 0)); feet = [(lambda c, s=s, f=f: ell(c, s * 16 + yw * 5 + f * 9, -5 - max(0, f) * 7, 13, 6.5)) for s, f in zip((-1, 1), ft)]
    body = lambda c: spl(c, sym([(0, -3), (20, -4), (32, -17), (31, -36), (20, -50), (0, -54)])); hd = lambda c: spl(c, [(x + yw * 7, y - 41) for x, y in [(0, 26), (21, 22), (32, 5), (27, -14), (13, -22), (0, -14), (-13, -22), (-27, -14), (-32, 5), (-21, 22)]])
    AR = [((s * 23, -26), h, -.2 * s, 7.5, 6) for s, h in zip((-1, 1), A.get('hands', ((-16, -13), (16, -13))))]
    under(c, body, AR, HGF, HGD, LW); shade(c, body, mix(HGF, WHITE, .15), 0, -26, 38); outline(c, feet, HGD, LW)
    for f in feet: fill(c, f, mix(HGF, HG, .55))
    c.save(); c.translate(0, -18); c.rotate(A.get('ht', 0.)); c.translate(0, 18)
    for s in (-1, 1): e = lambda c: ell(c, yw * 5 + s * 27, -61, 8.5, 9); outline(c, [e], HGD, LW); fill(c, e, mix(HGF, HG, .4)); fill(c, lambda c: ell(c, yw * 5 + s * 27, -60, 4.6, 5), hx('#E8A68F'))
    outline(c, [hd], HGD, LW); shade(c, hd, HGF, yw * 7, -40, 36)
    for s in (-1, 1): soft(c, yw * 13 + s * 21, -33, 10, 7, hx('#EE8070'), .65)
    for s in (-1, 1): ex = yw * 13 + s * 13; eye(c, ex, -44, 5.4, 7.4, A.get('look', (0, 0)), A.get('open', 1.), A.get('happy', 0), A.get('big', 1.)); brow(c, ex + s, -56 - 4 * A.get('brow', 0), 5.5, s, A.get('ba', 0.), HGD, 3)
    mouth(c, yw * 18, -26, 7, A.get('smile', .8), A.get('grin', 0), 1.9, HGD); fill(c, lambda c: ell(c, yw * 21, -34.5, 6, 4.8), INK); fill(c, lambda c: ell(c, yw * 21 - 1.8, -36.2, 2, 1.3), WHITE, .75)
    if A.get('clover'): clover(c, -4, -92, 13 * A['clover'], -.15)
    c.restore()
    for q in AR: arm(c, *q, HGF, HGD, LW, pr=1.15)
    c.restore()



# ---------- scenery (cached once, PAD px of overscan)
def surf(f):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W + 2 * PAD, H + 2 * PAD); c = cairo.Context(s); c.translate(PAD, PAD); f(c); s.flush(); return s
def blur(s, sg):
    a = np.ndarray((s.get_height(), s.get_stride() // 4, 4), np.uint8, s.get_data()); a[:] = cv2.GaussianBlur(a, (0, 0), sg); s.mark_dirty(); return s
def lingrad(y0, y1, *S):
    g = cairo.LinearGradient(0, y0, 0, y1)
    for o, col in S: g.add_color_stop_rgb(o, *hx(col))
    return g
def sky(c):
    c.set_source(lingrad(0, 1180, (0, '#C3EBDD'), (.42, '#DDF3DC'), (.75, '#FDEBD0'), (1, '#FFDcC0'))); c.paint(); soft(c, 830, 700, 620, 620, hx('#FFF6D8'), .85); soft(c, 830, 700, 150, 150, hx('#FFFDF0'), .9)
def tree(c, x, y, r, col, a=1.):
    fill(c, lambda c: spl(c, [(x - r * .13, y), (x - r * .09, y - r), (x + r * .09, y - r), (x + r * .13, y)]), hx('#9A7355'), a); p = lambda c: spl(c, [(x - r * .75, y - r * .7), (x - r * .72, y - r * 1.4), (x, y - r * 2), (x + r * .72, y - r * 1.4), (x + r * .75, y - r * .7), (x, y - r * .45)]); shade(c, p, col, x, y - r * 1.2, r, lt=.3)
def tuft(c, x, y, s, col, a=1., sway=0.):
    for d, l in ((-7, .7), (-2.5, 1.), (2.5, .85), (7, .65)): fill(c, lambda c: (c.new_sub_path(), c.move_to(x + d * s * .5 - 2 * s, y), c.curve_to(x + d * s * .6 - 1.5 * s, y - 8 * s * l, x + d * s + sway, y - 13 * s * l, x + d * s * 1.5 + sway * 1.6, y - 19 * s * l), c.curve_to(x + d * s * 1.1 + 1.5 * s + sway, y - 11 * s * l, x + d * s * .6 + 2 * s, y - 6 * s * l, x + d * s * .5 + 2 * s, y), c.close_path()), col, a)
def flower(c, x, y, r, col):
    line(c, [(x, y + r * 3.2), (x + r * .2, y + r * 1.6), (x, y)], hx('#5E9E58'), r * .36)
    for i in range(5): fill(c, lambda c: ell(c, x + r * .8 * math.cos(i * 1.2566 - 1.57), y + r * .8 * math.sin(i * 1.2566 - 1.57), r * .62, r * .62), col)
    fill(c, lambda c: ell(c, x, y, r * .5, r * .5), hx('#F6C04E'))
def land(c):
    far = lambda c: (c.move_to(-60, 1130), c.curve_to(150, 960, 330, 930, 560, 1050), c.curve_to(700, 1120, 900, 1010, 1180, 1000), c.line_to(1180, 1400), c.line_to(-60, 1400), c.close_path())
    c.new_path(); far(c); c.set_source(lingrad(930, 1200, (0, '#BFE3B4'), (1, '#CDE8BF'))); c.fill()
    for x, y, r in ((226, 985, 30), (285, 975, 40), (905, 1040, 34), (958, 1030, 26)): tree(c, x, y, r, hx('#A5D3A0'))
    near = lambda c: (c.move_to(-60, 1090), c.curve_to(160, 1120, 330, 1190, 560, 1170), c.curve_to(760, 1150, 900, 1085, 1180, 1060), c.line_to(1180, 1500), c.line_to(-60, 1500), c.close_path())
    c.new_path(); near(c); c.set_source(lingrad(1070, 1260, (0, '#A9D98F'), (1, '#98CF80'))); c.fill()
    mead = lambda c: (c.move_to(-60, 1212), c.curve_to(260, 1192, 700, 1196, 1180, 1214), c.line_to(1180, H + 60), c.line_to(-60, H + 60), c.close_path())
    c.new_path(); mead(c); c.set_source(lingrad(1195, H, (0, '#9BD27C'), (.22, '#84C46A'), (.6, '#6FB35D'), (1, '#569A52'))); c.fill()
    c.save(); c.new_path(); mead(c); c.clip(); soft(c, 560, 1330, 620, 150, hx('#D8F0A0'), .42)
    r = np.random.default_rng(5)
    for i in range(330):
        x, y = r.uniform(-20, 1100), 1215 + (H + 10 - 1215) * r.uniform(0, 1) ** 1.25; k = (y - 1200) / 720; tuft(c, x, y, .55 + 1.5 * k + r.uniform(0, .3), hx('#B8E391') if r.uniform() < .45 else hx('#5C9F50'), .30 + .18 * k)
    for x, y, q, col in ((90, 1530, 13, '#FFFFFF'), (170, 1640, 15, '#FFD9E2'), (640, 1500, 12, '#FFFFFF'), (930, 1470, 13, '#FFE9A8'), (985, 1610, 16, '#FFFFFF'), (520, 1690, 15, '#FFE9A8'), (300, 1770, 17, '#FFFFFF'), (800, 1760, 17, '#FFD9E2'), (690, 1330 - 72, 6, '#FFFFFF'), (150, 1238, 6, '#FFE9A8'), (590, 1232, 5, '#FFD9E2')): flower(c, x, y, q, hx(col))
    c.restore()
def bush(c, L, seed, flowers):
    ol = hx('#3F7D4B'); r = np.random.default_rng(seed); ps = [(lambda c, x=x, y=y, q=q: ell(c, x, y, q, q * .94)) for x, y, q in L]
    outline(c, ps, ol, 3)
    for (x, y, q), p in zip(L, ps): shade(c, p, hx('#69B262'), x, y, q, lt=.24, dk=.24, a=.08)
    for x, y, q in L:
        for i in range(int(q / 6)):
            a, d = r.uniform(0, 6.28), q * .78 * math.sqrt(r.uniform()); u, v = x + d * math.cos(a), y + d * math.sin(a); s = r.uniform(9, 14)
            line(c, [(u - s, v + s * .25), (u - s * .3, v - s * .45), (u + s * .4, v - s * .3), (u + s, v + s * .35)], hx('#A7DB86') if r.uniform() < .6 else hx('#4B8E50'), 3.4, .55)
    for x, y in flowers:
        for i in range(5): fill(c, lambda c: ell(c, x + 6.5 * math.cos(i * 1.2566 - 1.57), y + 6.5 * math.sin(i * 1.2566 - 1.57), 5.2, 5.2), hx('#FFF3F0'))
        fill(c, lambda c: ell(c, x, y, 4.2, 4.2), hx('#F4B94A'))
def bushes(c):
    soft(c, 50, BUSH_Y + 4, 210, 30, hx('#2F5F3C'), .5); soft(c, 1040, BUSH_Y + 4, 210, 30, hx('#2F5F3C'), .5)
    c.save(); c.rectangle(-60, 0, W + 120, BUSH_Y); c.clip()
    bush(c, [(-20, 1175, 62), (64, 1168, 50), (-10, 1250, 70), (128, 1236, 50), (60, 1254, 58), (160, 1278, 32)], 3, ((30, 1160), (112, 1222), (52, 1246), (-2, 1206)))
    bush(c, [(1090, 1160, 66), (1016, 1172, 48), (958, 1236, 48), (1080, 1250, 70), (1016, 1256, 56), (922, 1276, 30)], 4, ((1048, 1160), (968, 1226), (1026, 1250), (1066, 1212))); c.restore()
    for x in (-10, 40, 95, 150, 188, 905, 945, 1000, 1050): tuft(c, x, BUSH_Y + 6, 1.05, hx('#7FC168'))
def cushion(c, front):                       # clover cushion, origin (320, CUSH_Y)
    ol = hx('#357A48'); r = np.random.default_rng(8)
    if not front: soft(c, 320, CUSH_Y + 26, 190, 34, hx('#2B5A38'), .55)
    L = [(200, -2, 34), (246, -13, 38), (300, -17, 40), (354, -17, 40), (404, -11, 37), (442, 0, 31)] if not front else [(192, 16, 26), (228, 20, 30), (276, 23, 32), (326, 24, 32), (376, 23, 32), (420, 19, 29), (450, 15, 22)]
    ps = [(lambda c, x=x, y=y, q=q: ell(c, x, CUSH_Y + y, q, q * .62)) for x, y, q in L]; outline(c, ps, ol, 2.6); col = hx('#57AE62') if front else hx('#4A9E58')
    for (x, y, q), p in zip(L, ps): shade(c, p, col, x, CUSH_Y + y, q, lt=.22, dk=.22, a=.05)
    P = [(x + r.uniform(-14, 14), CUSH_Y + y + r.uniform(-12, 5)) for x, y, q in L for _ in range(4)]
    for x, y in sorted(P, key=lambda p: p[1]): clover(c, x, y, r.uniform(9, 13), r.uniform(-.5, .5), hx('#74C872') if r.uniform() < .5 else hx('#63BA66'))
    if front:
        for x, y in ((215, 8), (345, 14), (428, 6)):
            for i in range(9): a = i * .698; fill(c, lambda c: ell(c, x + 6 * math.cos(a), CUSH_Y + y + 5 * math.sin(a), 3.6, 3.6), hx('#F6D3E0'))
            fill(c, lambda c: ell(c, x, CUSH_Y + y - 1, 5, 4.4), hx('#FFF2F6'))
def cloud(c, x, y, s):
    for dx, dy, r in ((-90, 12, 44), (-40, -14, 60), (28, -24, 68), (86, 6, 50), (0, 20, 60)): fill(c, lambda c: ell(c, x + dx * s, y + dy * s, r * s, r * s * .72), WHITE, 1)
C = {}
def setup():
    C['sky'] = surf(sky); a = np.ndarray((H + 2 * PAD, C['sky'].get_stride() // 4, 4), np.uint8, C['sky'].get_data()); a[..., :3] = np.clip(a[..., :3].astype(int) + np.random.default_rng(1).integers(-1, 2, a.shape[:2] + (1,)), 0, 255); C['sky'].mark_dirty()
    C['land'] = surf(land); C['bush'] = surf(bushes); C['cb'] = surf(lambda c: cushion(c, 0)); C['cf'] = surf(lambda c: cushion(c, 1))
    C['cl'] = [blur(surf(lambda c: cloud(c, 210, 420, 1.15)), 7), blur(surf(lambda c: (cloud(c, 800, 250, .9), cloud(c, 640, 690, .62))), 7)]
    C['sh'] = blur(surf(lambda c: fill(c, lambda c: ell(c, 200, 200, 100, 100), hx('#1F4A30'))), 22)
def put(c, s, dx=0., dy=0., a=1.): c.set_source_surface(s, dx - PAD, dy - PAD); c.paint_with_alpha(a)
def shadow(c, x, y, rx, ry, a, rot=0.):
    if a <= .01: return
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(rx / 100, ry / 100); c.translate(-200, -200); c.rectangle(40, 40, 320, 320); c.clip(); put(c, C['sh'], a=a); c.restore()


# ---------- physics: one angle for the plank
A0 = 2 * (300 * 2 * SM - 460 * .23) / .23 ** 2                    # the bear arrives at 460 px/s and speeds up until THUMP at 0.23
ROCK = [17.0 + 1.4 * k for k in range(3)]
def theta(t):                                                     # > 0: bear's (right) end down
    if t < .23: S = -SM + (460 * t + A0 * t * t / 2) / 300
    elif t < 16.4: S = SM - .040 * hump(t, .23, .40) - .012 * hump(t, .40, .50)
    elif t < 17.0: S = lerp(SM, -SM, cl((t - 16.4) / .52) ** 2.1) + (.026 * hump(t, 16.92, 17.0) if t > 16.92 else 0)
    elif t < 21.2:
        u = (t - 17.0) % 1.4
        if u < .68: S = lerp(-SM, SM, cl((u - .08) / .60) ** 2.)
        elif u < .87: S = SM - .022 * hump(u, .68, .80)
        else: S = lerp(SM, -SM, cl((u - .87) / .53) ** 2.)
    else: S = -SM + .022 * hump(t, 21.2, 21.33)
    return math.asin(max(-SM, min(SM, S)))
def bend(t):                                                      # the mouse's half gives a little (px at the tip, > 0 = down)
    b = 0.
    if .23 <= t < 1.6: b -= 9 * ring(t, .23, 6, 5.5)
    for x, a in ((3.3, .5), (3.9, .8), (4.5, 1.1)): b += a * ring(t, x, 9, 12)
    if 5. < t < 13.:
        k = 1 - ss(t, 9.95, 10.15); b += (2.6 * ss(t, 5.36, 5.5) + 1.8 * ss(t, 6.38, 6.5) + .9 * ss(t, 7.38, 7.5) + .5 * ss(t, 8.0, 8.1) + 2.2 * kf(t, (8.55, 0), (8.68, 1), (9.2, .9), (9.5, 0))) * k + 5 * ring(t, 10.1, 5, 6)
        for x, a in ((5.4, 3), (6.4, 2.4), (7.4, 1.2)): b += a * ring(t, x, 6, 7)
    return b
def P(s, h, t, th=None):                                          # point s px along the plank, h px above it
    th = theta(t) if th is None else th; b = bend(t) * (s / HALF) ** 2 if s < 0 else 0.; h -= b
    return PX + s * math.cos(th) + h * math.sin(th), PY + s * math.sin(th) - h * math.cos(th)

def hopping(t, H):                                                # H = (start, end, height) -> (height now, landing squash)
    h = q = 0.
    for a, b, k in H:
        if a <= t < b: u = (t - a) / (b - a); h = 4 * k * u * (1 - u); q = -.06 * abs(1 - 2 * u)
        elif b <= t < b + .4: q += .10 * math.exp(-11 * (t - b)) * math.cos(15 * (t - b))
        elif a - .12 <= t < a: q += .09 * hump(t, a - .16, a + .04)
    return h, min(.12, q)

def look(fr, to): dx, dy = to[0] - fr[0], to[1] - fr[1]; q = math.hypot(dx, dy) or 1; k = min(1, q / 120); return (dx / q * k, dy / q * k)

SH = [(13.8, 300, 240), (14.3, 240, 180), (14.8, 180, 120), (15.3, 120, 60), (15.8, 60, 14)]
def bear_s(t):
    s = 300.
    for a, p, q in SH: s = q if t >= a + .24 else lerp(p, q, sm((t - a + .04) / .28)) if t > a - .04 else s
    if t >= 16.4: s = lerp(14, 4, ss(t, 16.4, 16.5))
    for b in ROCK:
        if t >= b: s = 4 + 10 * (ss(t, b, b + .1) - ss(t, b + .68, b + .86))
    if t >= 21.2: s = 4 - 4 * ss(t, 22.4, 22.9)
    return s
def bear_xy(t):
    if t >= 23.5: x = t - 23.5; return lerp(PX, P(300, 0, t)[0], x / .5), PY - (JUMP[0] * x - JUMP[1] * x * x / 2)
    return P(bear_s(t), 0, t)
_y = PY - 300 * SM; _v = 2 * (PY - _y) / .5 + 460; JUMP = (_v, (_v + 460) / .5)                                # up 76 px in 0.5 s, touching at 460 px/s

def bear_raw(t, mxy=None):
    th = theta(t); s = bear_s(t); x, y = bear_xy(t); air = t >= 23.5; B = dict(x=x, y=y)
    side = cl(abs(s) / 200) if t < 16.4 else 0.
    if t > 23.5: side = ss(t, 23.5, 24.)
    lean = 0.
    for a, p, q in SH: lean += math.radians(3.4) * (hump(t, a - .22, a + .02) - 1.5 * hump(t, a - .02, a + .28))
    if t >= 16.4: lean += math.radians(-2.6) * ss(t, 16.35, 16.5)
    for b in ROCK: lean += math.radians(5.4) * (ss(t, b - .03, b + .16) - ss(t, b + .64, b + .86))
    if t >= 21.2: lean = math.radians(-2.6) * (1 - ss(t, 21.4, 21.9))
    lean += math.radians(4) * (cyc(t, 60) * ss(t, 22.35, 22.45) * (1 - ss(t, 22.85, 22.95)))                    # wiggle
    lean += math.radians(kf(t, (8.6, 0), (9.6, 0), (10., -3), (11.5, 0)) + kf(t, (12.3, 0), (12.8, -2), (13.4, 0)))
    if t >= 23.4: lean += math.radians(kf(t, (23.4, 0), (23.55, 7), (23.8, 4), (24.0, 0)))
    B['tilt'] = .42 * th * side + lean; B['rel'] = th - B['tilt']
    q = .010 * cyc(t, 9)                                          # breathing
    q += -.035 * (1 - ss(t, 0, .20)) if t < .3 else 0
    if t >= .23: q += .115 * spring(t, .23, 3.3, 6.5) if t < 1.6 else 0
    if t < 1.6: q += .02 * spring(t, 1.10, 4, 8)
    for a, *_ in SH: q += .05 * hump(t, a - .16, a + .02) - .035 * hump(t, a, a + .22) + .045 * hump(t, a + .2, a + .42)
    q += .03 * (hump(t, 16.9, 17.12))
    for b in ROCK: q += .035 * hump(t, b + .66, b + .9) + .035 * hump(t, b + 1.38, b + 1.58) - .02 * hump(t, b + .2, b + .66)
    if t > 23: q += kf(t, (23.05, 0), (23.38, .11), (23.46, .11), (23.56, -.09), (23.8, -.02), (24., -.035))
    B['sq'] = min(.12, q)
    # hands
    KN = ((-90, -80), (90, -80)); UP = ((-146, -272), (146, -272)); SHG = ((-150, -158), (150, -158)); OUT_ = ((-152, -190), (152, -190)); CH = ((-46, -128), (46, -128)); PRESS = ((-50, -36), (50, -36)); BACK = ((-146, -236), (146, -236))
    def mixh(*K):
        k0 = K[0][1]
        if t <= K[0][0]: return k0
        for (a, u), (b, v) in zip(K, K[1:]):
            if t < b: w = sm((t - a) / (b - a)); return tuple((lerp(p[0], r[0], w), lerp(p[1], r[1], w)) for p, r in zip(u, v))
        return K[-1][1]
    NL = ((-126, -262), (90, -80)); DOWN = ((-166, -44), (90, -80)); F1 = ((-112, -100), (90, -80)); LEANL = ((-150, -214), (146, -150)); LEANR = ((-146, -150), (150, -214))
    WAVE = ((-146, -230), (90, -90)); PNT = ((-90, -80), (150, -168))
    K = [(0, UP), (.16, BACK), (.30, OUT_), (.55, F1), (1.2, KN), (1.62, KN), (1.80, NL), (1.92, NL), (2.18, DOWN), (2.32, DOWN), (2.6, KN), (4.66, KN), (4.84, SHG), (5.12, SHG), (5.34, KN), (8.5, KN), (8.7, CH), (9.6, CH), (9.9, OUT_), (10.6, OUT_), (11.1, KN), (13.4, KN), (13.55, CH), (13.7, CH)]
    for a, *_ in SH: K += [(a - .08, PRESS), (a + .12, PRESS), (a + .25, KN)]
    K += [(16.35, KN), (16.55, LEANL), (16.98, LEANL)]
    for b in ROCK: K += [(b + .16, LEANR), (b + .66, LEANR), (b + .9, LEANL), (b + 1.38, LEANL)]
    K += [(21.4, KN), (21.6, WAVE), (22.0, WAVE), (22.2, KN), (22.9, KN), (23.1, PRESS), (23.46, PRESS), (23.62, OUT_), (23.8, UP), (24., UP)]
    h = [list(p) for p in mixh(*K)]
    if 21.4 < t < 22.2: h[0][0] += 13 * math.sin(2 * math.pi * 3.4 * (t - 21.5)) * ss(t, 21.5, 21.65) * (1 - ss(t, 21.95, 22.1))
    if B['tilt'] or 1:
        for i in (0, 1):                                          # low hands rest on the tilted plank / knees
            k = cl((h[i][1] + 180) / 100); h[i][1] += h[i][0] * math.tan(B['rel']) * k
    B['hands'] = h; B['palm'] = max(ss(t, 4.7, 4.84) - ss(t, 5.12, 5.3), 0); B['shr'] = 11 * B['palm']
    B['bend'] = (.16, -.16) if not 1.62 < t < 2.6 else (.16 + .1 * hump(t, 1.62, 2.6), -.16)
    # head
    B['yaw'] = kf(t, (0, -.85), (21.75, -.85), (22.0, .8), (22.62, .8), (22.95, -.85), (24, -.85))
    B['ht'] = math.radians(1.2 * cyc(t, 6) + kf(t, (0, 0), (.23, 0), (.34, 5), (.6, 3), (.95, 0), (1.10, 0), (1.18, -4), (1.36, 0), (1.62, 0), (1.95, 2), (2.2, -5), (2.7, -3), (3.1, 0), (4.68, 0), (4.86, 8), (5.12, 8), (5.4, 0), (8.5, 0), (8.75, -4), (9.5, -3), (10., -7), (11.4, 0), (12.45, 0), (12.85, 10), (13.35, 10), (13.5, -2), (13.75, 0), (24, 0)))
    if t >= 16.4: B['ht'] += .9 * lean * (1 if t < 21.2 else 0) if t >= 17 else .9 * lean
    B['ht'] -= .55 * B['tilt'] * (side > 0) * 1.0
    B['hy'] = 5 * hump(t, 4.7, 5.25) + (0 if t > 1.5 else 9 * spring(t, .27, 3.3, 7))
    B['nsq'] = .26 * spring(t, 1.10, 5, 9) if t < 1.7 else 0
    B['foot'] = (0, 0)
    if t < 1.2: k = -14 * (1 - ss(t, .1, .23)); B['foot'] = (k, k)
    if t > 23.5: k = -14 * ss(t, 23.5, 23.6); B['foot'] = (k, k)
    # face
    B['open'] = blink(t, (1.44, 2.86, 6.08, 7.72, 11.72, 13.0, 16.15, 21.45, 22.78)); B['snout'] = ss(t, .40, .95) - ss(t, 1.86, 2.15); B['cross'] = ss(t, 1.02, 1.14) - ss(t, 1.66, 1.8)
    B['big'] = 1 + .14 * hump(t, .3, 1.5) * (t < 1.5) + .30 * (kf(t, (13.40, 0), (13.52, 1), (13.75, .5), (14.0, 0))) + .15 * (ss(t, 9.75, 9.95) - ss(t, 10.7, 11.)) + .14 * (ss(t, 16.45, 16.7) - ss(t, 16.95, 17.05))
    B['brow'] = kf(t, (0, .7), (.25, .7), (.4, 1), (1.7, .9), (2.2, .1), (4.66, .1), (4.8, 1), (5.12, 1), (5.4, .2), (8.5, .3), (8.7, 1), (9.5, .8), (9.9, 1.2), (10.8, .4), (12.4, .2), (12.8, .6), (13.4, .6), (13.5, 1.5), (14.0, .4), (16.4, .5), (17., .8), (21.2, .6), (23, .1), (23.4, -.1), (23.6, .7), (24, .7))
    B['ba'] = kf(t, (0, .05), (3, .05), (4.66, .05), (4.8, .45), (5.15, .4), (5.5, .1), (9.7, .1), (9.95, .6), (10.9, .1), (12.4, .1), (12.8, .75), (13.38, .75), (13.48, 0), (22.9, 0), (23.2, -.4), (23.45, -.4), (23.6, .05), (24, .05))
    B['smile'] = kf(t, (0, .9), (.25, .3), (.5, .35), (1.05, .2), (1.6, .5), (2.1, .9), (4.65, .8), (4.8, .35), (5.4, .8), (9.7, .7), (9.95, -.3), (10.8, .8), (12.4, .5), (12.8, -.25), (13.4, -.25), (13.5, 1), (23.5, 1), (24, .9))
    B['grin'] = kf(t, (0, .95), (.18, .95), (.3, 0), (13.42, 0), (13.52, .8), (13.72, .55), (14.1, .25), (15.9, .25), (16.35, 0), (16.9, .4), (17.05, .9), (21.2, .9), (21.4, .5), (22.7, .3), (23.1, .3), (23.5, .95), (24, .95))
    B['happy'] = 1. if any(b + .62 < t < b + 1.02 for b in ROCK) or 21.45 < t < 21.75 else 0.
    B['ear'] = .6 * kf(t, (13.4, 0), (13.5, 1), (14, 0))
    m = mxy or (300, 1000); e = bear_pt(B, B['yaw'] * 34, -300, True); l = look(e, m)
    if 21.9 < t < 22.8: l = (lerp(l[0], .95, ss(t, 21.8, 21.95) - ss(t, 22.65, 22.8)), lerp(l[1], .35, ss(t, 21.8, 21.95) - ss(t, 22.65, 22.8)))
    B['look'] = l; return B


# ---------- friends
PILE0 = -380.
def sway(t):                                                      # lean of the pile, radians
    return math.radians(1.0 * cyc(t, 20) * ss(t, 5.4, 6.) + kf(t, (8.6, 0), (8.95, 0), (9.2, -2.2), (9.42, 2.6), (9.62, -3.2), (9.95, 7.5), (10.1, 12)))
def stack(t):                                                     # feet of fox, hare, hedgehog, mouse in the pile
    x, y = P(PILE0, 0, t); w = sway(t); q = press(t); out = [(x, y, w * .5)]
    for i, h in enumerate((184 * (1 - .06 * q - sqz(t, (6.4, 7.4, 8.0), .05)), 138 * (1 - .07 * q - sqz(t, (7.4, 8.0), .05)), 92 * (1 - .05 * q - sqz(t, (8.0,), .05)))):
        a = w * (.5 + .55 * i); x += h * math.sin(a); y -= h * math.cos(a); out.append((x, y, w * (.5 + .55 * (i + 1))))
    return out
def sqz(t, T, a): return sum(a * math.exp(-9 * (t - x)) * math.cos(22 * (t - x)) for x in T if x <= t < x + .7)
def press(t): return ss(t, 8.42, 8.58) - ss(t, 9.12, 9.4)
def fall(t, i, t0, t1, tx, ty, spin, vy=-190.):                             # slow-motion parabola from the pile to the cushion
    x, y, a = stack(t0)[i]; T = t1 - t0; u = (t - t0) / T; g = 2 * (ty - y - vy * T) / T ** 2; x1 = t - t0
    return lerp(x, tx, u ** .8), y + vy * x1 + g * x1 * x1 / 2, a * (1 - sm(u * 2)), spin * sm(u)
def bounce_back(t):                                               # friends behind hop in time with the landings
    H = [(16.92, 17.02, 0)]
    for b in ROCK: H += [(b + .30, b + .68, 40), (b + 1.02, b + 1.40, 40)]
    return H
def fsq(t, T, a=.10): return sum(a * math.exp(-8 * (t - x)) * math.cos(19 * (t - x)) for x in T if x <= t < x + .8)
RAISE = lambda k: ((-44 * k, -92 * k), (44 * k, -92 * k))
BT, BM = (17.42, 18.12, 18.82, 19.52, 20.22, 20.92), .24          # happy-eye moments
def happy_t(t): return 1. if any(b - .1 < t < b + .16 for b in BT) else 0.

def common(t, blinks, seed):
    A = dict(open=blink(t, blinks), wag=cyc(t, 12, seed), smile=.8, rot=0., sq=.012 * cyc(t, 14, seed)); hp = 0.
    if 10.95 < t < 11.45: hp = 1.
    A['happy'] = max(hp, happy_t(t), 1. if 21.5 < t < 21.75 else 0.); A['grin'] = 0.
    p = press(t)
    if p > .02: A.update(sq=.07 * p + .012 * math.sin(2 * math.pi * 9 * t) * p, ba=-.55 * p, brow=-.5 * p, open=max(.0, A['open'] * (1 - p * 1.0)), smile=.1)
    if 9.15 < t < 10.75: k = ss(t, 9.3, 9.6); A.update(big=1 + .22 * k, brow=1. * k, ba=.5 * k, smile=.8 - 1. * k)
    if 10.75 <= t < 11.8: A.update(grin=.75 * (1 - ss(t, 11.5, 11.7)), smile=1.)
    if 11.9 < t < 15.9: k = ss(t, 11.9, 12.4) - ss(t, 15.2, 15.8); A.update(ba=.55 * k, brow=.5 * k, smile=.8 - 1.0 * k)
    if 16.55 < t < 17.2: k = hump(t, 16.5, 17.3); A.update(big=1 + .25 * k, brow=k)
    if 16.9 < t < 21.9: A['grin'] = .85 * ss(t, 16.9, 17.1)
    if 21.9 <= t < 23: A['grin'] = .6
    return A
def wave_h(t, rest, up, a=9.):                                    # both hands, the right one waves
    k = ss(t, 21.2, 21.38) - ss(t, 21.85, 21.95); return (rest[0], (lerp(rest[1][0], up[0], k) + a * k * math.sin(2 * math.pi * 3.2 * (t - 21.2)), lerp(rest[1][1], up[1], k)))

def fox_raw(t, tgt):
    if t < 5.0 or t >= 22.85: return None
    A = common(t, (6.7, 8.3, 12.6, 14.05, 16.2), .1); A['yaw'] = kf(t, (11.7, .7), (12.3, -.7), (21.85, -.7), (22.0, .8)); A['tside'] = -kf(t, (11.75, 1), (12.05, -1), (21.85, -1), (22.05, 1)); A['tup'] = kf(t, (5.0, .1), (5.4, .75), (10.0, .75), (10.5, .95), (11.7, .95), (12.2, .4), (17, .45), (21.8, .4), (22., .1)); A['layer'] = 'pile'
    A['hands'] = ((-24, -52), (24, -52)); py = P(PILE0, 0, t)
    if t < 5.4: u = (t - 5.0) / .4; A['x'], A['y'] = arc((-120, 1262), P(PILE0, 0, 5.4), u, 175); A['layer'] = 'bb' if u < .42 else 'pile'; A['rot'] = lerp(-.12, .1, u); A['sq'] = -.07 * math.sin(math.pi * u); A['hands'] = ((-46, -112), (46, -112)); A['grin'] = .8; A['feet'] = (.6, -.6)
    elif t < 10.0:
        x, y, w = stack(t)[0]; A.update(x=x, y=y, rot=w); A['sq'] += fsq(t, (5.4,)) + .6 * sqz(t, (6.4, 7.4, 8.0), .05); A['grin'] = .7 * (1 - ss(t, 5.7, 6.0))
        if 6.2 < t < 9.15: A['brow'] = A.get('brow', 0) + .5
        k = ss(t, 7.3, 7.42) - ss(t, 7.78, 7.95); r = A['hands'][1]; A['hands'] = (A['hands'][0], (lerp(r[0], 62, k), lerp(r[1], -74, k)))
        k = ss(t, 9.2, 9.5); A['hands'] = tuple((lerp(a[0], s * 58, k), lerp(a[1], -100 + s * 16 * math.sin(t * 16), k)) for a, s in zip(A['hands'], (-1, 1)))
    elif t < 10.55: x, y, r, sp = fall(t, 0, 10.0, 10.55, 338, CUSH_Y, 0); A.update(x=x, y=y, rot=r + .5 * hump(t, 10.0, 10.55), hands=((-58, -104), (58, -104)), feet=(.7, -.4), layer='front')
    elif t < 11.7: A.update(x=338, y=CUSH_Y, layer='front', crouch=.24); A['sq'] += fsq(t, (10.55,), .12) + .02 * cyc(t, 168) * (10.95 < t < 11.45); A['hands'] = ((-20, -66), (20, -66))
    elif t < 12.35:                                               # ducks under the raised plank and comes up behind it
        if t < 12.0: u = sm((t - 11.7) / .3); A.update(x=lerp(338, 318, u), y=lerp(CUSH_Y, 1352, u), crouch=lerp(.24, 1, u), layer='front')
        else: u = sm((t - 12.0) / .35); A.update(x=lerp(318, 440, u), y=lerp(1352, BACK_Y, u), crouch=1 - ss(t, 12.12, 12.35), layer='back')
        A['y'] -= 9 * abs(math.sin((t - 11.7) / .65 * 3 * math.pi)); A['feet'] = (math.sin(30 * t), -math.sin(30 * t))
    elif t < 21.85:
        x = 440.; H = [(14.22, 14.5, 26), (14.62, 14.9, 26), (15.02, 15.3, 26)]
        for i, (a, b, _) in enumerate(H): x = lerp(440 + i * 111, 551 + i * 111, cl((t - a) / (b - a))) if t > a else x
        h, q = hopping(t, H + bounce_back(t)); A.update(x=x, y=lerp(BACK_Y, HARE_Y, ss(t, 14.22, 15.3)) - h, layer='bb'); A['sq'] += q; k = ss(t, 16.9, 17.1)
        A['sq'] += fsq(t, (12.72,), .05); A['hands'] = wave_h(t, tuple((lerp(s * 24, s * 50, k), lerp(-52, -100 - .3 * h, k)) for s in (-1, 1)), (64, -150)) if t < 21.2 else wave_h(t, ((-24, -52), (24, -52)) if t > 21.4 else tuple((lerp(s * 50, s * 24, ss(t, 21.2, 21.4)), lerp(-100, -52, ss(t, 21.2, 21.4))) for s in (-1, 1)), (64, -150))
    else: u = t - 21.85; ph = u * 2 * math.pi * 3.4; A.update(x=773 + 640 * u * min(1, u / .15 + .3), y=HARE_Y - 15 * abs(math.sin(ph)), layer='bb', rot=.07, feet=(1.2 * math.sin(ph), -1.2 * math.sin(ph)), hands=((-24 + 9 * math.sin(ph), -56), (24 + 9 * math.sin(ph), -56)))
    A['eflop'] = .95 * (ss(t, 6.36, 6.42) - ss(t, 9.95, 10.15)) + .55 * ss(t, 12.68, 12.76)
    if t > 10.5: A['clover'] = ss(t, 10.55, 10.65)
    A['look'] = look((A['x'], A['y'] - 150), tgt); return A

def hare_raw(t, tgt):
    if t < 5.95 or t >= 22.7: return None
    A = common(t, (7.0, 8.2, 12.75, 14.5, 15.95), .4); A['yaw'] = kf(t, (5.95, .7), (21.85, .7), (22.0, -.8)); A['tside'] = kf(t, (21.85, -1), (22.05, 1)); A['layer'] = 'pile'; E = (-.16, .24); FL = (-1.25, 1.35)
    A['hands'] = ((-18, -40), (18, -40)); ek = 0.; top = lambda q: stack(q)[1]
    if t < 6.4: u = (t - 5.95) / .45; p = top(6.4); A['x'], A['y'] = arc((-90, 1262), p[:2], u, 150); A['layer'] = 'bb' if u < .3 else 'pile'; A['rot'] = lerp(.2, 0, u); A['sq'] = -.08 * math.sin(math.pi * u); A['hands'] = ((-42, -72), (42, -72)); A['grin'] = .8; A['feet'] = (.5, -.5); A['ebend'] = lerp(-1, .6, u)
    elif t < 9.95:
        x, y, w = top(t); A.update(x=x, y=y, rot=w); A['sq'] += fsq(t, (6.4,)) + .6 * sqz(t, (7.4, 8.0), .05); ek = ss(t, 7.1, 7.32); A['ebend'] = .5 * ek * 1 + .4 * ring(t, 6.4, 4, 6)
        k = ss(t, 9.2, 9.5); A['hands'] = tuple((lerp(a[0], s * 52, k), lerp(a[1], -66 - s * 14 * math.sin(t * 17), k)) for a, s in zip(A['hands'], (-1, 1)))
    elif t < 10.7: x, y, r, sp = fall(t, 1, 9.95, 10.7, 226, CUSH_Y, 0); A.update(x=x, y=y, rot=r - .45 * hump(t, 9.95, 10.7), hands=((-50, -72), (50, -72)), feet=(.8, -.5), layer='front'); ek = 1 - .9 * ss(t, 10., 10.3); A['ebend'] = .3
    elif t < 11.75: A.update(x=226, y=CUSH_Y, layer='front'); A['sq'] += fsq(t, (10.7,), .12) + .02 * cyc(t, 168, .3) * (10.95 < t < 11.45); ek = .1 + .5 * abs(ring(t, 10.7, 3, 5)); A['ebend'] = .8 * ring(t, 10.7, 3, 5)
    elif t < 12.4:
        if t < 12.05: u = sm((t - 11.75) / .3); A.update(x=lerp(226, 250, u), y=lerp(CUSH_Y, 1348, u), crouch=u, layer='front'); ek = 1.18 * u
        else: u = sm((t - 12.05) / .35); A.update(x=lerp(250, 246, u), y=lerp(1348, HARE_Y, u), crouch=1 - ss(t, 12.18, 12.4), layer='back'); ek = 1.18 * (1 - ss(t, 12.18, 12.4))
        A['y'] -= 9 * abs(math.sin((t - 11.75) / .65 * 3 * math.pi)); A['feet'] = (.6 * math.sin(30 * t), -.6 * math.sin(30 * t))
    elif t < 21.85:
        h, q = hopping(t, bounce_back(t)); k = ss(t, 16.9, 17.1); A.update(x=246, y=HARE_Y - h * 1.1, layer='bb'); A['sq'] += q; A['ebend'] = -5 * q * k; ek = .35 * (ss(t, 12.6, 13.) - ss(t, 14.4, 15.6))
        up = tuple((lerp(s * 18, s * 42, k), lerp(-40, -72 - .2 * h, k)) for s in (-1, 1)); A['hands'] = up if t < 21.2 else wave_h(t, tuple((lerp(s * 42, s * 18, ss(t, 21.2, 21.4)), lerp(-72, -40, ss(t, 21.2, 21.4))) for s in (-1, 1)), (54, -96))
    else: u = t - 21.85; ph = u * 2 * math.pi * 2.6; A.update(x=246 - 520 * u * min(1, u / .15 + .3), y=HARE_Y - 34 * abs(math.sin(ph)), layer='bb', rot=-.08, hands=((-30, -46), (12, -46)), feet=(.8 * math.sin(ph), .8 * math.sin(ph)), ebend=.5 * math.sin(ph * 2)); ek = .3
    A['ears'] = (lerp(E[0], FL[0], ek), lerp(E[1], FL[1], ek))
    if t > 10.65: A['clover'] = ss(t, 10.7, 10.8)
    A['look'] = look((A['x'], A['y'] - 105), tgt); return A

def hog_raw(t, tgt, F):
    if t < 6.95 or t >= 22.85: return None
    A = common(t, (7.85, 9.0, 12.9, 14.2, 15.6), .7); A['yaw'] = kf(t, (11.7, .7), (12.7, -.7), (21.85, -.7), (22.0, .8)); A['layer'] = 'pile'; A['puff'] = press(t) + .8 * (ss(t, 9.4, 9.6) - ss(t, 10.9, 11.1))
    if t < 7.4: u = (t - 6.95) / .45; p = stack(7.4)[2]; A['x'], A['y'] = arc((-80, 1262), p[:2], u, 120); A['layer'] = 'bb' if u < .22 else 'pile'; A['spin'] = 2 * math.pi * sm(u); A['sq'] = -.05 * math.sin(math.pi * u); A['grin'] = .8
    elif t < 9.9:
        x, y, w = stack(t)[2]; A.update(x=x, y=y, rot=w); A['sq'] += fsq(t, (7.4,)) + .6 * sqz(t, (8.0,), .05); k = ss(t, 9.2, 9.5); A['hands'] = tuple((s * lerp(16, 42, k), lerp(-13, -36 + s * 9 * math.sin(t * 18), k)) for s in (-1, 1))
    elif t < 10.85: x, y, r, sp = fall(t, 2, 9.9, 10.85, 432, CUSH_Y, 2 * math.pi); A.update(x=x, y=y, rot=r, spin=sp, layer='front', hands=((-40, -30), (40, -30)))
    elif t < 11.98: A.update(x=432, y=CUSH_Y, layer='front'); A['sq'] += fsq(t, (10.85,), .12) + .02 * cyc(t, 168, .6) * (10.95 < t < 11.45)
    elif t < 12.3: u = sm((t - 11.98) / .32); A.update(x=lerp(432, 372, u), y=lerp(CUSH_Y, 1338, u) - 8 * abs(math.sin(u * 2 * math.pi)), layer='front' if t < 12.29 else 'back', feet=(math.sin(32 * t), -math.sin(32 * t)))
    else:
        w = F.get('rot', 0.); hh = fox_h(F); fx, fy = F['x'] + hh * math.sin(w) + F['yaw'] * -3, F['y'] - hh * math.cos(w); lag = 0.
        if t < 12.72: u = (t - 12.3) / .42; A['x'], A['y'] = arc((372, 1338), (fx, fy), u, 90); A['layer'] = 'back'; A['spin'] = 2 * math.pi * sm(u)
        else:
            for a, b, k in bounce_back(t):                        # follow-through: leaves the fox's head a little and lands later
                if b - .10 <= t < b + .16: lag = max(lag, 12 * hump(t, b - .10, b + .16) * (k > 0))
            A.update(x=fx, y=fy - lag, rot=w, layer='bb'); A['sq'] += fsq(t, (12.72,)) * .8; k = ss(t, 16.9, 17.1)
            if t < 21.2: A['hands'] = tuple((s * lerp(16, 40, k), lerp(-13, -44, k)) for s in (-1, 1))
            else: A['hands'] = wave_h(t, tuple((s * lerp(40, 16, ss(t, 21.2, 21.4)), lerp(-44, -13, ss(t, 21.2, 21.4))) for s in (-1, 1)), (44, -62), 7)
    if t > 10.8: A['clover'] = ss(t, 10.85, 10.95)
    A['look'] = look((A['x'], A['y'] - 45), tgt); return A


# ---------- mouse
MS = -380.; NOSE_T = 1.10
JH = [(3.3, 25), (3.9, 58), (4.5, 92)]
JUMPS = [(b - 2 * math.sqrt(2 * h / G), b, h) for b, h in JH]
def nose_at(t): return bear_nose(bear_pose(t))
FL0 = P(MS, 0, .23)
def mouse_raw(t):
    A = dict(yaw=.8, wag=cyc(t, 24), open=blink(t, (1.54, 2.9, 5.6, 6.9, 12.2, 13.1, 14.55, 15.62, 21.5, 22.3)), layer='plank'); th = theta(t); A['smile'] = .8; H = ((-13, -20), (13, -20)); A['hands'] = H; WIDE = ((-37, -42), (37, -42)); g = lambda k: tuple((lerp(a[0], b[0], k), lerp(a[1], b[1], k)) for a, b in zip(H, WIDE))
    def on(s, h=0.): x, y = P(s, h, t); A.update(x=x, y=y, rot=.55 * th if abs(s) > 60 else 0.)
    if t < .23:
        on(MS); k = ss(t, .02, .23); A.update(crouch=.9 - .2 * k, eback=1., grin=.7, ba=-.25, sq=.03 + .06 * hump(t, 0, .23), hands=g(.25), tail=.15, big=1 + .1 * k, look=(.7, -.2), brow=0.)
    elif t < NOSE_T:                                              # true parabola, g = 2450
        e = nose_at(NOSE_T); T = NOSE_T - .23; u = t - .23; vx = (e[0] - FL0[0]) / T; vy = (e[1] - FL0[1]) / T - G * T / 2; v = vy + G * u; k = u / T
        A.update(x=FL0[0] + vx * u, y=FL0[1] + vy * u + G * u * u / 2, rot=.30 * math.atan2(vx, -v) * (1 - ss(t, .9, 1.08)), sq=-.12 * abs(v) / 1300 * (1 - ss(t, 1.0, 1.1)), hands=g(ss(t, .23, .36)), armtop=1, grin=.95, big=1.18, brow=1, eback=lerp(.8, -.5, ss(t, .4, .95)), feet=(.7 * (1 - ss(t, 1., 1.1)), -.7 * (1 - ss(t, 1., 1.1))), tail=lerp(1., .0, ss(t, .35, .8)), crouch=.7 * (1 - ss(t, .23, .33)))
    elif t < 1.80:
        x, y = nose_at(t); k = 1 - ss(t, 1.12, 1.3); A.update(x=x, y=y, rot=.04 * cyc(t, 40) * k, sq=.12 * spring(t, 1.10, 5, 8), hands=g(k), armtop=1 if k > .3 else 0, grin=.9 * (1 - ss(t, 1.25, 1.4)), big=1 + .18 * k, brow=1 - .5 * ss(t, 1.3, 1.7), look=(.5, 1), eback=.4 * ring(t, 1.10, 4, 6))
    elif t < 2.30:
        def hand(q): B = bear_pose(q); h = B['hands'][0]; return bear_pt(B, h[0] - 3, h[1] - 25)
        if t < 1.92: u = (t - 1.8) / .12; A['x'], A['y'] = arc(nose_at(t), hand(t), u, 16)
        elif t < 2.18: A['x'], A['y'] = hand(t); A['eback'] = -.5 * hump(t, 1.95, 2.2)
        else: u = (t - 2.18) / .12; A['x'], A['y'] = arc(hand(t), P(122, 0, t), u, 14)
        A.update(yaw=lerp(.8, -.8, ss(t, 1.8, 2.0)), rot=0, look=(-.5, .6), grin=.3)
    elif t < 3.0:
        u = (t - 2.30) / .70; s = lerp(122, MS, sm(u) * .45 + u * .55); ph = 2 * math.pi * 6.5 * (t - 2.3); on(s, 5 * abs(math.sin(ph))); A.update(yaw=-.8, feet=(1.5 * math.sin(ph), -1.5 * math.sin(ph)), hands=((-13 + 8 * math.sin(ph), -20), (13 + 8 * math.sin(ph), -20)), tail=.12, grin=.5, eback=.5 + .15 * math.sin(2 * ph)); A['rot'] = th * .9 - .13
    elif t < 5.12:
        h, q = hopping(t, JUMPS); on(MS, h); A['yaw'] = lerp(-.8, .8, ss(t, 3.0, 3.1)); k = max(hump(t, a - .12, b + .1) for a, b, _ in JUMPS); j = ss(t, 4.6, 4.7); A.update(sq=q + .01, hands=g(k), armtop=1 if k > .3 else 0, eback=-.3 * k, ba=-.5 * (1 - j) * ss(t, 3.1, 3.2) + .4 * j, brow=.1 * (1 - j) + .7 * j, smile=lerp(.5, -.35, j), crouch=.35 * max(hump(t, b - .02, b + .18) for a, b, _ in JUMPS), tail=.25 * k)
        A['look'] = (.25, 1.) if 4.55 < t < 4.78 else (.8, -.15) if t >= 4.78 else (.5, .2); A['ht'] = .16 * (ss(t, 4.55, 4.62) - ss(t, 4.76, 4.86)); A['big'] = 1 + .1 * j
        if t > 5.0: A['yaw'] = lerp(.8, -.7, ss(t, 5.0, 5.1)); A['big'] = 1.12
    elif t < 7.43:
        h, q = hopping(t, [(5.12, 5.38, 30)]); s = lerp(MS, -262, cl((t - 5.12) / .26)); on(s, h + 14 * hump(t, 6.45, 6.72) + 14 * hump(t, 7.05, 7.3)); k = max(hump(t, 5.12, 5.9), hump(t, 6.0, 6.8), hump(t, 7.0, 7.45)); A.update(sq=q, yaw=kf(t, (5.12, -.7), (5.9, -.7), (6.05, -.7)), look=(-.6, -.75), grin=.75 * k + .1, hands=g(k * .9), armtop=1 if k > .35 else 0, brow=.8)
    elif t < 8.0:
        fp = stack(t)[0]; paw = (fp[0] + 62, fp[1] - 74 - 11)
        if t < 7.60: A['x'], A['y'] = arc(P(-262, 0, t), paw, (t - 7.43) / .17, 22)
        elif t < 7.70: A['x'], A['y'] = paw; A['crouch'] = .6 * hump(t, 7.58, 7.72)
        else: u = (t - 7.70) / .30; A['x'], A['y'] = arc(paw, stack(t)[3][:2], u, 95); A['x'] += 78 * math.sin(math.pi * u) ** 1.; A['sq'] = -.09 * math.sin(math.pi * u); A['spin'] = 0
        A.update(hands=g(.8), armtop=1, grin=.8, look=(-.3, -.9), yaw=lerp(-.5, .8, ss(t, 7.8, 8.0)), tail=.5)
    elif t < 9.85:
        x, y, w = stack(t)[3]; p = press(t); k = ss(t, 9.2, 9.45); A.update(x=x, y=y, rot=w, sq=min(.12, .1 * spring(t, 8.0, 4, 8) + .1 * p), crouch=.5 * p, grin=.75 * (1 - ss(t, 8.35, 8.5)), ba=-.6 * p + .5 * k, brow=.8 * k, smile=.7 - 1.2 * k, big=1 + .3 * k, hands=tuple((a[0], a[1] - s * 8 * k * math.sin(t * 19)) for a, s in zip(g(max(k, hump(t, 7.7, 8.5) if t < 8.5 else 0)), (-1, 1))), armtop=1 if max(k, hump(t, 7.7, 8.5)) > .35 else 0, look=(.7, .6)); A['open'] = min(A['open'], 1 - p)
    elif t < 11.45:                                               # falls slowly, catches the plank's edge, pulls itself up
        hs = -364.; gx, gy = P(hs, -76, t)
        if t < 10.5: x, y, r, sp = fall(t, 3, 9.85, 10.5, gx, gy, 0, -760.); u = (t - 9.85) / .65; A.update(x=x - 34 * math.sin(math.pi * u), y=y, rot=r * (1 - u), hands=tuple((lerp(a[0], b[0], ss(u, .65, 1)), lerp(a[1], b[1], ss(u, .65, 1))) for a, b in zip(WIDE, ((-30, -79), (30, -79)))), armtop=1, shx=14 + 9 * ss(u, .4, .9), yaw=lerp(.8, .15, u), crouch=.4 * u, big=1.35, brow=1, ba=.5, smile=-.2, tail=.9, layer='hang', feet=(.6 * math.sin(20 * t), -.6 * math.sin(20 * t)))
        else:
            up = kf(t, (10.95, 0), (11.08, -.07), (11.38, 1.12), (11.45, 1)); x, y = P(lerp(hs, MS, cl(up)), -76 + 76 * up, t); hy = -78 * (1 - up) - 14 * up if up < .8 else -20; k = ss(up, .72, 1.0)
            sw = .22 * math.exp(-2.6 * (t - 10.5)) * math.sin(2 * math.pi * 1.6 * (t - 10.5)); A.update(x=x + 0, y=y, rot=th * .55 * k, hands=((lerp(-30, -13, k), lerp(max(-79, -76 * (1 - up) - 2), -20, k)), (lerp(30, 13, k), lerp(max(-79, -76 * (1 - up) - 2), -20, k))), armtop=1 if k < .5 else 0, shx=lerp(23, 14, k), yaw=lerp(.15, .8, k), crouch=.4 * (1 - k), big=lerp(1.25, 1., ss(t, 10.9, 11.2)), brow=1 - ss(t, 10.9, 11.2), ba=lerp(.5, -.5, ss(t, 10.9, 11.1)) * (1 - k), smile=.2 + .4 * k, tail=1 - .8 * k, layer='hang', feet=(.8 * math.sin(14 * t) * (1 - k), -.8 * math.sin(14 * t) * (1 - k)))
            cx, cy = P(hs, 0, t); A['x'] = cx + (A['x'] - cx) * math.cos(sw) - (A['y'] - cy) * math.sin(sw); A['y'] = cy + (A['x'] - cx) * math.sin(sw) * 0 + (A['y'] - cy) * math.cos(sw); A['rot'] += sw
    elif t < 16.4:
        on(MS); lift = sum(ss(t, a + .02, a + .2) for a, *_ in SH) / 5; d = ss(t, 11.75, 12.4) * (1 - .92 * lift); k = d
        A.update(droop=d + .06 * sum(ring(t, a + .1, 4, 8) for a, *_ in SH), tail=d, crouch=.35 * d, ba=.75 * d, brow=.4 * d + .5 * lift, smile=.6 - 1.35 * d, ht=.13 * d, hands=((lerp(-13, -8, d), lerp(-20, -13, d)), (lerp(13, 8, d), lerp(-20, -13, d))), sq=.025 * d + .012 * cyc(t, 9), big=1 + .16 * ss(t, 15.8, 16.1), look=(lerp(.7, .2, ss(t, 11.8, 12.2) - ss(t, 13.75, 13.95)), .9 * (ss(t, 11.8, 12.2) - ss(t, 13.75, 13.95)) - .05), wag=.4 * cyc(t, 24))
        A['open'] = min(A['open'], 1 - .28 * (ss(t, 11.9, 12.4) - ss(t, 13.7, 13.9)))
    elif t < 17.0:
        u = ss(t, 16.42, 16.62); on(MS, 0); A.update(big=1 + .16 + .34 * u, brow=.5 + .8 * u, smile=.55, grin=.75 * u, hands=g(u * .85), armtop=1 if u > .3 else 0, droop=.08 * (1 - u), eback=-.25 * u, look=(.6, -.35), sq=-.07 * hump(t, 16.5, 16.92) + .10 * hump(t, 16.9, 17.1), tail=.7 * hump(t, 16.45, 17.0), ba=.2)
    elif t < 21.2:
        HP = [(b + .66, b + .66 + .39, 46) for b in ROCK]; h, q = hopping(t, HP); u = (t - 17.0) % 1.4; on(MS, h); fl = hump(u, .0, .7) - hump(u, .72, 1.4); k = .75 + .25 * abs(fl)
        A.update(sq=max(-.1, min(.12, q + .09 * hump(u, 1.36, 1.54) * 1 + (.09 * hump(u, -.04, .14) if u < .14 and t > 17.5 else 0) - .05 * hump(u, .15, .66))), grin=.95, hands=g(k), armtop=1, brow=.8, big=1 + .22 * (1 - ss(t, 17.0, 17.4)), happy=1. if .56 < u < 1.0 and t > 17.4 else 0., eback=-.25 * fl, tail=.5 - .5 * fl, look=(.7, -.1), feet=(.5 * (h > 2), -.5 * (h > 2)))
    else:
        on(MS); w = ss(t, 21.25, 21.4) - ss(t, 21.95, 22.1); b = ss(t, 22.4, 22.9); q = ss(t, 23.5, 23.95); A.update(sq=.09 * hump(t, 21.16, 21.36) * (t < 21.4) + .03 * b + .02 * cyc(t, 96) * ss(t, 22.95, 23.05) * (1 - ss(t, 23.6, 23.8)), crouch=.9 * b, eback=b, ba=-.25 * b, grin=lerp(.95, .7, b), brow=.5 * (1 - b), look=(.7, -.2), tail=.0 + .15 * b, yaw=.8)
        A['hands'] = g(.25 * b); r = A['hands'][1]; A['hands'] = (A['hands'][0], (lerp(r[0], 38, w), lerp(r[1], -46 + 7 * math.sin(2 * math.pi * 3.4 * t), w))); A['armtop'] = 1 if w > .35 else 0
        A['hands'] = tuple((lerp(a[0], c_[0], 1 - ss(t, 21.2, 21.35)), lerp(a[1], c_[1], 1 - ss(t, 21.2, 21.35))) for a, c_ in zip(A['hands'], g(.75)))
        if t < 21.27: A['armtop'] = 1
    return A


# No pops: limbs and faces are averaged over +-0.05 s (still a pure function of t); positions and squash stay exact.
DEFV = dict(big=1., open=1., shx=14.)
SMOOTH = ('hands', 'grin', 'smile', 'brow', 'ba', 'big', 'tail', 'yaw', 'crouch', 'tup', 'tside', 'eflop', 'eback', 'ebend', 'ears', 'ht', 'droop', 'shx', 'feet', 'puff', 'palm', 'foot')
def smooth(fn, t):
    A = fn(t)
    if A is None: return None
    A = dict(A); S = [q for q in (fn(round(t + d, 6) % DUR) for d in (-.05, -.025, .025, .05)) if q] + [A]; n = len(S)
    for k in SMOOTH:
        if not any(k in q for q in S): continue
        if k in ('tside', 'ears', 'hands', 'feet', 'foot') and not all(k in q for q in S):
            if k != 'feet': continue
            v = [q.get(k, (0, 0)) for q in S]
        else: v = [q.get(k, DEFV.get(k, 0.)) for q in S]
        f = lambda v: round(sum(v) / n, 7) if not isinstance(v[0], (tuple, list)) else tuple(f(z) for z in zip(*v))
        A[k] = f(v)
    return A
def bear_pose(t, mxy=None): return smooth(lambda q: bear_raw(q, mxy), t)
def fox_pose(t, tgt): return smooth(lambda q: fox_raw(q, tgt), t)
def hare_pose(t, tgt): return smooth(lambda q: hare_raw(q, tgt), t)
def hog_pose(t, tgt, F): return smooth(lambda q: hog_raw(q, tgt, F or fox_raw(q, tgt)), t)
def mouse_pose(t): return smooth(mouse_raw, t)


# ---------- scene parts
def plank_path(c, t, th, h0, h1):
    S = [(-HALF + 9 + (2 * HALF - 18) * i / 24) for i in range(25)]
    top = [P(s, h0, t, th) for s in S]; bot = [P(s, h1, t, th) for s in S]; mid = (h0 + h1) / 2
    spl(c, [P(-HALF, mid + (h0 - mid) * .5, t, th)] + top + [P(HALF, mid + (h0 - mid) * .5, t, th), P(HALF, mid - (h0 - mid) * .5, t, th)] + bot[::-1] + [P(-HALF, mid - (h0 - mid) * .5, t, th)])
def plank(c, t, th):
    p = lambda c: plank_path(c, t, th, 0, -24); outline(c, [p], hx('#8A5426'), 2.6)
    c.save(); c.new_path(); p(c); c.clip(); c.save(); c.translate(PX, PY); c.rotate(th); g = cairo.LinearGradient(0, -2, 0, 26); g.add_color_stop_rgb(0, *hx('#F0C27C')); g.add_color_stop_rgb(.28, *hx('#D9A35B')); g.add_color_stop_rgb(1, *hx('#B87E3E')); c.set_source(g); c.rectangle(-460, -40, 920, 100); c.fill(); c.restore()
    for h, a, col in ((-8.5, .4, '#A56F33'), (-15, .35, '#A56F33'), (-2.6, .5, '#FCE0A8')): line(c, [P(s, h + (1.4 * math.sin(s * .021 + h) if h < -3 else 0), t, th) for s in range(-385, 386, 35)], hx(col), 1.8, a)
    for s in (-330, -110, 150, 344): x, y = P(s, -12, t, th); c.save(); c.translate(x, y); c.rotate(th); c.new_path(); ell(c, 0, 0, 13, 3.6); rgb(c, hx('#A56F33'), .55); c.set_line_width(1.6); c.stroke(); fill(c, lambda c: ell(c, 0, 0, 5, 1.6), hx('#A56F33'), .6); c.restore()
    for s in (-388, 388): line(c, [P(s, -4, t, th), P(s, -12, t, th), P(s, -20, t, th)], hx('#A56F33'), 2.2, .5)
    c.restore()
TEAL, TEALD = hx('#3F8F8C'), hx('#22595A')
def stand(c):
    p = lambda c: spl(c, [(PX - 84, 1352), (PX - 78, 1338), (PX - 50, 1298), (PX - 21, 1246), (PX, 1232), (PX + 21, 1246), (PX + 50, 1298), (PX + 78, 1338), (PX + 84, 1352), (PX + 60, 1358), (PX, 1358), (PX - 60, 1358)])
    outline(c, [p], TEALD, 2.6); shade(c, p, TEAL, PX, 1310, 84, off=(-9, -7)); q = lambda c: spl(c, [(PX - 36, 1336), (PX - 16, 1300), (PX, 1280), (PX + 16, 1300), (PX + 36, 1336), (PX, 1338)]); fill(c, q, mix(TEAL, SHADE, .28)); line(c, [(PX - 34, 1337), (PX, 1339.5), (PX + 34, 1337)], mix(TEAL, WHITE, .4), 3, .7)
def pin(c, th):
    q = lambda c: ell(c, PX, PY + 9, 17, 17); outline(c, [q], TEALD, 2.4); shade(c, q, TEAL, PX, PY + 9, 18, lt=.4); fill(c, lambda c: ell(c, PX, PY + 9, 6.5, 6.5), mix(TEAL, WHITE, .55)); c.save(); c.translate(PX, PY + 9); c.rotate(th); line(c, [(-4, 0), (4, 0)], TEALD, 2); c.restore()

def puff(c, t, t0, x, y, s, n=7, col=WHITE, dur=.55, up=.5, seed=0):
    u = (t - t0) / dur
    if not 0 <= u < 1: return
    e = 1 - (1 - u) ** 2.4; c.push_group()
    for i in range(n):
        a = math.pi * (i + .5) / n; r = s * (.45 + .75 * e) * (1 + .18 * math.sin(i * 2.4 + seed)); q = s * .24 * (1 - .75 * u) * (1 + .3 * math.sin(i * 1.7 + seed))
        fill(c, lambda c: ell(c, x + r * 1.35 * math.cos(a), y - r * up * math.sin(a), q, q * .9), mix(col, hx('#C9B98A'), .22))
        fill(c, lambda c: ell(c, x + r * 1.35 * math.cos(a) - q * .1, y - r * up * math.sin(a) - q * .14, q * .88, q * .78), col)
    c.pop_group_to_source(); c.paint_with_alpha(.85 * (1 - u) ** 1.2)
def leaves(c, t, t0, x, y, n, seed, sp=300.):                     # clover leaves thrown up by a soft landing
    u = t - t0
    if not 0 <= u < .95: return
    r = np.random.default_rng(seed)
    for i in range(n):
        a = r.uniform(.15, .85) * math.pi; v = sp * r.uniform(.6, 1.1); w = r.uniform(-5, 5); q = r.uniform(7, 11); clover(c, x + v * math.cos(a) * u * .9, y - v * math.sin(a) * u + 420 * u * u, q * cl((.95 - u) / .3), w * u + i, hx('#74C872'))
def stars(c, t, t0, x, y, R, n=6, dur=.6):
    u = (t - t0) / dur
    if not 0 <= u < 1: return
    for i in range(n):
        a = -math.pi * (.08 + .84 * i / (n - 1)); r = R * (1 + .32 * (1 - (1 - u) ** 2)); q = 22 * math.sin(math.pi * u) * (1 if i % 2 else .7); px, py = x + r * math.cos(a), y + r * math.sin(a)
        fill(c, lambda c: spl(c, [(px + (q if k % 2 == 0 else q * .32) * math.cos(k * math.pi / 4), py + (q if k % 2 == 0 else q * .32) * math.sin(k * math.pi / 4)) for k in range(8)]), hx('#FFD25E'))
def notes_marks(c, t):                                            # small effort marks when the mouse stamps
    for (b, h), k in zip(JH, (.6, .8, 1.)):
        u = (t - b) / .28
        if 0 <= u < 1:
            x, y = P(MS, 0, t)
            for a in (-2.75, -2.45, -.7, -.4): d = 34 + 26 * k * u; line(c, [(x + d * math.cos(a), y + 6 + d * math.sin(a)), (x + (d + 13 * k * (1 - u)) * math.cos(a), y + 6 + (d + 13 * k * (1 - u)) * math.sin(a))], WHITE, 3.4, .9 * (1 - u))


# ---------- reminder icons (no lettering, no logo)
def icon_env(t, a, b): return ss(t, a, a + .16), 1 - ss(t, b - .28, b)
def pop(u): return 1 + .22 * math.exp(-7 * u) * math.sin(15 * u) - math.exp(-16 * u) if u > 0 else 0.
def bell_icon(c, t, a, b, d, swings):
    if not a <= t < b: return
    s = max(.01, pop(t - a)) * d / 130; al = 1 - ss(t, b - .28, b); c.push_group(); c.save(); c.translate(540, 230); c.scale(s, s)
    soft(c, 0, 12, 84, 82, hx('#5A3040'), .5); g = cairo.RadialGradient(-20, -28, 5, 0, 0, 68); g.add_color_stop_rgb(0, *hx('#FF7468')); g.add_color_stop_rgb(1, *hx('#E0323C')); fill(c, lambda c: ell(c, 0, 0, 65, 65), hx('#FFFFFF')); c.new_path(); ell(c, 0, 0, 59.5, 59.5); c.set_source(g); c.fill()
    u = cl((t - a - .35) / (.52 * swings)); w = .42 * math.sin(2 * math.pi * swings * u) * (1 - .45 * u) if 0 < u < 1 else 0.
    c.translate(0, -30); c.rotate(w); c.save(); c.rotate(-1.7 * w); fill(c, lambda c: ell(c, 0, 58, 9.5, 9.5), WHITE); c.restore()
    fill(c, lambda c: ell(c, 0, -5, 6, 6), WHITE)
    c.new_path(); c.move_to(-37, 51); c.curve_to(-26, 40, -27, 29, -25, 18); c.curve_to(-23, 1, -11, -4, 0, -4); c.curve_to(11, -4, 23, 1, 25, 18); c.curve_to(27, 29, 26, 40, 37, 51); c.close_path(); rgb(c, WHITE); c.fill_preserve(); c.set_line_width(5); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    c.restore(); c.pop_group_to_source(); c.paint_with_alpha(al)
def like_icon(c, t, a, b):
    if not a <= t < b: return
    f = ss(t, a + .55, a + .85); s = max(.01, pop(t - a)) * (1 + .16 * hump(t, a + .6, a + .95)) * 1.12; al = 1 - ss(t, b - .28, b)
    def hand(c):
        c.new_sub_path(); c.move_to(-24, 54); c.curve_to(-27, 54, -28, 52, -28, 49); c.line_to(-28, -3); c.curve_to(-28, -7, -26, -9, -24, -12); c.curve_to(-12, -26, -7, -36, -7, -50); c.curve_to(-7, -62, 13, -62, 15, -44); c.curve_to(16, -34, 13, -24, 10, -14)
        c.line_to(42, -14); c.curve_to(57, -14, 59, 4, 49, 9); c.curve_to(56, 14, 54, 26, 45, 28); c.curve_to(49, 34, 46, 43, 38, 44); c.curve_to(39, 50, 34, 54, 27, 54); c.close_path()
    cuff = lambda c: (c.new_sub_path(), c.arc(-44, 0, 8, math.pi, 1.5 * math.pi), c.arc(-41, 0, 8, 1.5 * math.pi, 2 * math.pi), c.arc(-41, 47, 8, 0, .5 * math.pi), c.arc(-44, 47, 8, .5 * math.pi, math.pi), c.close_path())
    c.push_group(); c.save(); c.translate(540, 232); c.scale(s, s); c.rotate(-.14 * hump(t, a + .5, a + 1.0)); soft(c, 0, 10, 88, 84, hx('#7A5030'), .32); ink = hx('#5B4436')
    outline(c, [hand, cuff], ink, 5.5)
    for p in (hand, cuff):
        fill(c, p, WHITE); c.save(); c.new_path(); p(c); c.clip(); g = cairo.LinearGradient(0, -60, 0, 56); g.add_color_stop_rgb(0, *hx('#FFD166')); g.add_color_stop_rgb(1, *hx('#F6A21E')); y = lerp(62, -66, f); c.rectangle(-70, y, 140, 140); c.set_source(g); c.fill(); c.restore()
    for y in (10, 28): line(c, [(26, y + (0 if y == 10 else 1)), (46, y)], ink, 3.4, .75)
    c.restore(); c.pop_group_to_source(); c.paint_with_alpha(al)


# ---------- frame
def frame(t):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s); th = theta(t)
    if .23 <= t < 1.2: c.translate(0, 6 * math.exp(-9 * (t - .23)) * math.cos(17 * (t - .23)))
    M = mouse_pose(t); mc = (M['x'], M['y'] - 45); B = bear_pose(t, mc); bh = bear_pt(B, B['yaw'] * 40, -280, True)
    tgt = bh if t < 9.6 or 16.4 < t < 21.2 else mc if t < 21.25 else ((bh[0] + mc[0]) / 2, bh[1])
    if 12.4 < t < 13.7: tgt = mc
    elif 13.7 <= t < 16.4: tgt = bh
    F = fox_pose(t, tgt); R = hare_pose(t, tgt); Q = hog_pose(t, tgt, F); FR = [(fox, F), (hare, R), (hedgehog, Q)]
    put(c, C['sky']); put(c, C['cl'][0], 26 * cyc(t, 1)); put(c, C['cl'][1], 20 * cyc(t, 1, .3)); put(c, C['land'])
    def draw(L):
        for f, A in FR:
            if A and A['layer'] in L: f(c, A)
    for f, A in FR:
        if A and A['layer'] in ('bb', 'back') and (f is not hedgehog or t < 12.5): gy = HARE_Y if f is hare else lerp(BACK_Y, HARE_Y, ss(t, 14.22, 15.3)); k = cl(1 - (gy - A['y']) / 200) if t > 11 else 0; shadow(c, A['x'], max(A['y'], gy) + 1, 62 if f is fox else 52, 13, .55 * k)
    draw(('bb',)); put(c, C['bush']); draw(('back',))
    # ground shadows of the seesaw
    shadow(c, PX, 1356, 128, 17, .75)
    for e in (-1, 1):
        for i, sx in enumerate((365, 250, 140)):
            x, y = P(e * sx, -24, t, th); k = cl((y - 1080) / 275); shadow(c, x, 1358 - 2 * i, 78, lerp(20, 9, k), lerp(.2, .62, k ** 2))
    stand(c); plank(c, t, th); pin(c, th)
    if M['layer'] == 'plank' and not .23 <= t < 2.4 and abs(t - 7.7) > .32: x, y = P((M['x'] - PX) / math.cos(th), -1, t); shadow(c, x, y, 26, 4, .5 * cl(1 - (y - M['y']) / 60), th)
    draw(('pile',))
    # the bear's contact shadow on the plank, then the bear, then a mouse that may stand on its nose or paw
    bs = bear_s(t) if t < 23.5 else (B['x'] - PX) / math.cos(th); x, y = P(bs, -1, t); shadow(c, x, y + 2, 150, 9, .55 * cl(1 - (y - B['y'] - 1) / 170), th)
    if M['layer'] != 'hang' and t >= 5.12 and t < 9.85: mouse(c, M); bear(c, B)
    else:
        bear(c, B)
        if M['layer'] != 'hang': mouse(c, M)
    for x, y, q, sd in ((78, 1366, 1.25, 0), (112, 1369, 1.05, 1), (152, 1367, 1.2, 2), (842, 1367, 1.2, 3), (886, 1370, 1.05, 4), (926, 1366, 1.25, 5), (430, 1366, 1.0, 6), (574, 1366, 1.0, 7), (506, 1369, .9, 8)):
        hit = 5 * ring(t, .23, 5, 6) * (sd in (3, 4, 5)) if t < 2 else 0; tuft(c, x, y, q, hx('#79BC62'), 1, 2.2 * cyc(t, 8, sd * .17) + hit); tuft(c, x + 9, y + 3, q * .8, hx('#94D07A'), 1, 2.2 * cyc(t, 8, sd * .17 + .06) + hit)
    ks = sum(.16 * math.exp(-8 * (t - x)) * math.cos(17 * (t - x)) for x in (10.55, 10.7, 10.85) if x <= t < x + .9)
    def cush(k): c.save(); c.translate(320, CUSH_Y + 40); c.scale(1 + .25 * ks, 1 - ks); c.translate(-320, -CUSH_Y - 40); put(c, C[k]); c.restore()
    cush('cb')
    if t >= 9.8: [f(c, A) for f, A in FR if A and A['layer'] == 'front']
    cush('cf')
    for x, tx in ((226, 10.7), (338, 10.55), (432, 10.85)): puff(c, t, tx, x, CUSH_Y - 6, 62, 7, hx('#F4FFE4'), .6, .7, tx); leaves(c, t, tx, x, CUSH_Y - 14, 6, int(tx * 100))
    if M['layer'] == 'hang': mouse(c, M)
    notes_marks(c, t)
    puff(c, t, .23, 800, 1352, 150, 11, hx('#FFF8E2'), .62, .42); leaves(c, t, .23, 860, 1345, 5, 7, 260)
    if 13.4 <= t < 14.1: stars(c, t, 13.42, *bear_pt(B, -6, -300, True), 142, 7, .62)
    for x, e in [(16.92, -1)] + [(b + .68, 1) for b in ROCK] + [(b + 1.4, -1) for b in ROCK]: puff(c, t, x, PX + e * 382, 1354, 52, 6, hx('#FFF8E2'), .42, .5, x)
    c.identity_matrix(); bell_icon(c, t, 7.2, 9.2, 130, 2); like_icon(c, t, 17.6, 19.4); bell_icon(c, t, 21.2, 22.9, 110, 1)
    s.flush(); a = np.ndarray((H, s.get_stride() // 4, 4), np.uint8, s.get_data()); return a[:, :W, 2::-1].copy()


if __name__ == '__main__' and sys.argv[1] == 'chars':
    os.makedirs(D, exist_ok=True); s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1900, 1500); c = cairo.Context(s); c.set_source_rgb(.80, .91, .80); c.paint(); c.scale(1.7, 1.7)
    BB = dict(x=200, y=400, tilt=0, sq=0, ht=0, yaw=-.85, rel=0, look=(-.8, -.3), hands=((-88, -78), (88, -78)), smile=.8)
    bear(c, BB); bear(c, dict(BB, x=560, rel=.25, yaw=-.2, grin=1, happy=1, hands=((-150, -285), (150, -285)), ht=.08, brow=.6))
    fox(c, dict(x=130, y=700, yaw=.7)); hare(c, dict(x=290, y=700, yaw=.7)); hedgehog(c, dict(x=410, y=700, yaw=.7)); mouse(c, dict(x=520, y=700, yaw=.8))
    fox(c, dict(x=640, y=700, yaw=-.7, crouch=.4, happy=1, grin=1, clover=1)); bear(c, dict(BB, x=930, y=400, cross=1, brow=.5, smile=.3, palm=1, shr=12, hands=((-152, -160), (152, -160)), ba=.3))
    hare(c, dict(x=800, y=700, yaw=-.7, crouch=.6, clover=1, ears=(-1.1, 1.1), ebend=.5)); hedgehog(c, dict(x=910, y=700, yaw=0, grin=1, happy=1, clover=1))
    c.save(); c.translate(0, 860); c.scale(1.9, 1.9)
    for i, a in enumerate((dict(), dict(droop=1, tail=1, ba=.6, smile=-.7, ht=.12, look=(0, .8), brow=.3, hands=((-9, -12), (9, -12))), dict(big=1.45, brow=1, grin=.8, armtop=1, hands=((-34, -42), (36, -42))), dict(crouch=1, eback=1, grin=.6, ba=-.3), dict(happy=1, grin=1, armtop=1, hands=((-37, -42), (37, -42)), yaw=-.8))):
        mouse(c, dict(dict(x=50 + 100 * i, y=0, yaw=.8), **a))
    c.restore(); s.write_to_png(D + 'chars.png'); sys.exit()

# ---------- sound: everything synthesised, circular buffer, so tails wrap onto the start
def audio():
    import wave, re
    SR = 48000; n = int(SR * DUR); r = np.random.default_rng(3); dry = np.zeros((2, n)); wet = np.zeros((2, n)); m = lambda k: 440 * 2 ** ((k - 69) / 12); ax = lambda L: np.arange(int(L * SR)) / SR
    def put(sig, at, pan=0., g=1., rv=.35):
        i = (int(round(at * SR)) + np.arange(len(sig))) % n
        for ch, p in ((0, math.cos((pan + 1) * math.pi / 4)), (1, math.sin((pan + 1) * math.pi / 4))): np.add.at(dry[ch], i, sig * g * p); np.add.at(wet[ch], i, sig * g * p * rv)
    def filt(x, lo, hi, o=2):
        F = np.fft.rfft(x); f = np.maximum(np.fft.rfftfreq(len(x), 1 / SR), 1); return np.fft.irfft(F / (1 + (f / hi) ** (2 * o)) / (1 + (lo / f) ** (2 * o)), len(x))
    ed = lambda x, L, a=.004, b=.03: np.minimum(x / a, 1) * np.clip((L - x) / b, 0, 1)
    def noise(L, lo, hi): y = filt(r.standard_normal(int(L * SR)), lo, hi); return y / (np.abs(y).max() + 1e-9)
    def pluck(k, L=1.1, br=1.): x = ax(L); f = m(k); return sum(a * np.sin(2 * np.pi * f * h * x) * np.exp(-x * d) for h, a, d in ((1, 1, 5), (2, .5 * br, 8), (3, .28 * br, 11), (4, .14 * br, 16), (5, .07 * br, 22))) * ed(x, L, .003)
    def marimba(k, L=.8): x = ax(L); f = m(k); return (np.sin(2 * np.pi * f * x) * np.exp(-x * 7) + .32 * np.sin(2 * np.pi * f * 3.93 * x) * np.exp(-x * 24) + .10 * np.sin(2 * np.pi * f * 9.2 * x) * np.exp(-x * 60)) * ed(x, L, .002)
    def bell(k, L=2.4): x = ax(L); f = m(k); return sum(a * np.sin(2 * np.pi * f * h * x) * np.exp(-x * d) for h, a, d in ((1, 1, 2.2), (2.01, .45, 3.4), (3.02, .2, 5), (4.2, .1, 8))) * ed(x, L, .003, .2)
    def sweep(f, L, vib=0., a=.03, b=.06): x = ax(L); fr = f(x / L) * (1 + vib * np.sin(2 * np.pi * 6.5 * x)); ph = 2 * np.pi * np.cumsum(fr) / SR; return (np.sin(ph) + .12 * np.sin(2 * ph) + .05 * np.sin(3 * ph)) * ed(x, L, a, b)
    def thump(f0, f1, L, d): x = ax(L); return np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-x * 28)) / SR) * np.exp(-x * d) * ed(x, L, .002)
    def wood(f, L=.12, d=45): x = ax(L); return (np.sin(2 * np.pi * f * x) + .4 * np.sin(2 * np.pi * f * 2.71 * x) * np.exp(-x * 50) + .22 * noise(L, 800, 5000) * np.exp(-x * 160)) * np.exp(-x * d) * ed(x, L, .0015)
    def flump(L=.3): x = ax(L); return (noise(L, 90, 700) * np.exp(-x * 17) * .8 + thump(150, 80, L, 18) * .7) * ed(x, L, .008)
    def poof(L=.45): x = ax(L); return (noise(L, 250, 2600) * np.exp(-x * 11) + .5 * thump(170, 95, L, 16)) * ed(x, L, .014, .1)
    def creak(f, L, a=.6):                    # stick-slip: a pulse train through two wooden resonances
        x = ax(L); ph = np.cumsum(f(x / L) * (1 + .05 * np.sin(2 * np.pi * 7 * x))) / SR; pu = (np.diff(np.floor(ph), prepend=0) > 0).astype(float) * r.uniform(.6, 1, len(x)); y = filt(pu, 380, 1050, 1) + .7 * filt(pu, 1250, 2300, 2); return y / np.abs(y).max() * ed(x, L, .06, .12) * a
    # breeze and a few distant birds
    F = np.fft.rfft(r.standard_normal(n)); f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 1)
    for ch in (0, 1): a = np.fft.irfft(np.fft.rfft(r.standard_normal(n)) / (1 + (f / 650) ** 2) / (1 + (180 / f) ** 2), n); a /= a.std(); t = np.arange(n) / SR; dry[ch] += a * .0045 * (1 + .4 * np.sin(2 * np.pi * (2 * t / DUR + .25 * ch)) + 1.5 * np.exp(-((t - 12.6) / .8) ** 2))
    for at, k, pan in ((2.75, 98, .7), (6.0, 100, -.7), (12.15, 97, .6), (15.0, 100, .75), (22.55, 98, -.6)):
        for j in range(3): put(sweep(lambda u: m(k) * (1 + .13 * np.sin(np.pi * u)), .07, 0, .02, .03), at + .13 * j, pan, .012, 1.6)
    # 1 flump, THUMP, slide whistle, boop
    put(flump(), 0., .35, .34); put(thump(150, 47, .7, 7.5), .23, .3, .95, .25); put(noise(.18, 60, 900) * np.exp(-ax(.18) * 28), .23, .3, .40); put(wood(190, .16, 30), .23, .1, .3)
    put(sweep(lambda u: 520 + 1050 * np.sin(np.pi * .5 * np.minimum(1, u * 1.9)) - 420 * np.clip(u - .55, 0, 1) ** 1.2 * 2, .85, .012, .02, .12), .25, -.1, .15, .5)
    put(sweep(lambda u: 640 + 330 * u, .13, 0, .006, .06), 1.10, .3, .30); put(pluck(88, .5, .4), 1.11, .3, .08)
    # 2 blinks, paw lift, patter
    put(wood(1250, .07, 80), 1.44, .35, .15); put(wood(1680, .07, 80), 1.54, .25, .13); put(sweep(lambda u: 520 - 230 * u, .32, .01), 1.90, .3, .07)
    for i in range(9): put(wood(900 + 45 * i + (60 if i % 2 else 0), .06, 85), 2.33 + .077 * i, .15 - .09 * i, .10)
    # 3 tik tik tik, silent beat, kind little shrug
    for (b, _), g, fq in zip(JH, (.16, .25, .37), (620, 560, 500)): put(wood(fq, .14, 38), b, -.6, g); put(sweep(lambda u: 420 + 380 * u, .11), b - .25, -.6, .035)
    put(pluck(55, .7, .5), 4.78, .3, .12); put(pluck(52, .8, .5), 4.98, .3, .12)
    # 4 friends: rising plucks, landing pats, creak, held breath
    for at, k, pan in ((5.4, 60, -.5), (6.4, 64, -.5), (7.4, 67, -.5), (8.0, 72, -.5)):
        put(sweep(lambda u: m(k) * (.8 + .7 * u), .26, 0, .05, .1), at - .30, pan, .05); put(pluck(k, 1.2), at, pan, .30, .6); put(pluck(k + 7, 1.0, .5), at + .12, pan * .5, .12, .6); put(flump(.2), at, pan, .15)
        put(creak(lambda u: 34 + 16 * u, .30), at + .08, -.4, .09)
    for i, k in enumerate((48, 52, 55)): put(pluck(k, .6, .6), 5.65 + i * 1.0, .15, .12)
    put(creak(lambda u: 26 + 40 * u, .85), 8.44, -.45, .22); x = ax(.75); put(noise(.75, 500, 2200) * np.sin(np.pi * x / .75) ** 2, 8.42, -.4, .055)
    put(bell(84), 7.45, 0, .13, 1.); put(bell(91), 7.46, 0, .05, 1.)            # bell reminder: one ding
    # 5 wobble, three poofs, giggles, pull-up
    put(sweep(lambda u: 330 + 60 * np.sin(2 * np.pi * (2.2 * u + 2.6 * u * u)) * (.4 + u), .75, 0, .1, .1), 9.18, -.4, .10); put(sweep(lambda u: 760 - 400 * u ** 1.3, .62, .02, .05, .1), 9.93, -.2, .10)
    for at, pan in ((10.55, -.3), (10.70, -.5), (10.85, -.15)): put(poof(), at, pan, .30)
    put(wood(700, .1, 50), 10.5, -.65, .12)
    for i, (k, pan) in enumerate(((79, -.3), (83, -.5), (81, -.15), (84, -.3), (86, -.5), (83, -.15))): put(sweep(lambda u: m(k) * (1 + .16 * np.sin(np.pi * u)), .075, 0, .015, .03), 10.98 + .085 * i, pan, .055)
    put(sweep(lambda u: 420 + 330 * u, .28), 11.08, -.65, .06); put(wood(780, .08, 60), 11.44, -.65, .12)
    # 6 two falling notes
    put(pluck(67, 1.6, .5), 12.0, -.45, .24, 1.); put(pluck(63, 2.0, .5), 12.65, -.4, .24, 1.); put(sweep(lambda u: 250 + 60 * u, .3, .01, .08, .12), 12.95, .35, .055)
    # 7 idea chime and five rising shups
    for i, k in enumerate((79, 83, 86)): put(bell(k, 1.4), 13.42 + .07 * i, .35, .08, 1.)
    for i, (a, p_, q_) in enumerate(SH): x = ax(.24); put(noise(.24, 350 + 60 * i, 1500 + 260 * i) * np.sin(np.pi * np.clip(x / .22, 0, 1)) ** .8, a - .02, .3 - .07 * i, .11); put(wood(m(55 + (0, 2, 4, 7, 9)[i]) * 1.0, .24, 17), a + .17, .3 - .07 * i, .40); put(pluck(67 + (0, 2, 4, 7, 9)[i], .6, .6), a + .18, -.4, .07)
    # 8 creak, tup, bright chime
    put(creak(lambda u: 22 + 78 * u ** 1.3, .54), 16.39, 0, .30); put(sweep(lambda u: 330 + 520 * u ** 1.5, .5, .01, .12, .05), 16.41, -.2, .08)
    for i, k in enumerate((79, 84, 88, 91)): put(bell(k, 1.8), 16.94 + .045 * i, -.3 + .2 * i, .085, 1.)
    tup = lambda: thump(190, 88, .3, 17) + .45 * wood(330, .3, 32)
    land = [(16.92, -.6)] + [(b + .68, .6) for b in ROCK] + [(b + 1.4, -.6) for b in ROCK]
    for a, pan in land: put(tup(), a, pan, .36)
    # 9 marimba: 12 beats of 0.35 s, chords C F G C, last one opens to the end
    CH = ((60, 64, 67, 72), (65, 69, 72, 77), (67, 71, 74, 79)); MEL = (72, 76, 79, 76, 77, 81, 84, 81, 79, 83, 86, 83)
    for i in range(12):
        a = 17.0 + .35 * i; h = CH[i // 4]; put(marimba(MEL[i]), a, .25, .22, .5); put(marimba(MEL[i] - (5 if i % 2 else 0), .5), a + .175, -.2, .10, .5)
        put(marimba(h[i % 4 if i % 2 else 0] - 12), a, -.25, .24, .4)
        if i % 2 == 0: put(thump(120, 52, .3, 14), a, 0, .30, .15)
        else: x = ax(.07); put(noise(.07, 5000, 12000) * np.exp(-x * 70), a, .2, .035)
    x = ax(.09); put(sweep(lambda u: 500 + 700 * u, .09, 0, .005, .04), 18.17, 0, .14); put(bell(88, 1.), 18.22, 0, .04)      # like: one pop
    # 10 music thins out, second bell, steps, wiggle, drum roll
    for a, k, g in ((21.2, 72, .24), (21.55, 67, .18), (21.9, 64, .14), (22.25, 60, .11)): put(marimba(k, 1.), a, .1, g, .7)
    put(marimba(48, 1.), 21.2, -.2, .22); put(bell(84), 21.52, 0, .11, 1.); put(bell(91), 21.53, 0, .04, 1.)
    for i in range(7): put(wood(480 + 90 * (i % 2), .07, 70), 21.92 + .11 * i, .5 + .05 * i, .07 * (1 - i / 9)); put(wood(620, .07, 70), 21.97 + .19 * i, -.5 - .05 * i, .05 * (1 - i / 9)) if i < 4 else None
    for i in range(3): put(wood(300 + 30 * i, .12, 35), 22.45 + .15 * i, 0, .13)
    for i in range(17): a = 22.92 + .034 * i; q = i / 16; put(noise(.05, 300, 3500) * np.exp(-ax(.05) * 85) + .5 * thump(230, 170, .05, 60), a, .06 * (-1) ** i, .05 + .16 * q ** 1.4)
    # 11 push-off and whee, cut by the flump at the loop
    put(thump(170, 80, .25, 18), 23.5, 0, .30); put(sweep(lambda u: 620 + 900 * np.sin(np.pi * .5 * np.minimum(1, u * 1.5)) - 260 * np.clip(u - .67, 0, 1), .49, .018, .03, .02), 23.51, .15, .20, .3)
    # small room, circular
    L = int(1.6 * SR); x = np.arange(L) / SR; out = np.zeros((2, n))
    for ch in (0, 1): ir = np.zeros(n); no = filt(r.standard_normal(L) * np.exp(-x * 4.6) * np.minimum(x / .012, 1), 250, 4200, 1); ir[:L] = no / np.sqrt((no ** 2).sum()); out[ch] = dry[ch] + .42 * np.fft.irfft(np.fft.rfft(wet[ch]) * np.fft.rfft(ir), n)
    F = np.fft.rfft(out, axis=1); fq = np.fft.rfftfreq(n, 1 / SR); out = np.fft.irfft(F * (fq ** 2 / (fq ** 2 + 34 ** 2)) / (1 + (fq / 13000) ** 4), n, axis=1); out /= np.abs(out).max(); g = 1.; cap = .70
    e = np.abs(out).max(0); k = int(.06 * SR); w_ = np.hanning(2 * k + 1); w_ /= w_.sum()
    env = np.sqrt(np.maximum(np.fft.irfft(np.fft.rfft(e ** 2) * np.fft.rfft(np.roll(np.pad(w_, (0, n - len(w_))), -k)), n), 1e-9)); comp = (np.maximum(env, .05) / .05) ** -.38; out *= comp; out /= np.abs(out).max()     # gentle circular levelling
    for it in range(12):
        y = np.tanh(out * g / cap) * cap
        with wave.open(D + 'audio.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y.T * 32767).round().astype('<i2').tobytes())
        e = subprocess.run(['ffmpeg', '-hide_banner', '-i', D + 'audio.wav', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
        I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1]); TP = re.findall(r'Peak:\s+(-?[\d.]+)', e)[-1]; print('LUFS', I, 'TP', TP, 'gain', round(g, 3))
        if abs(I + 16) < .15: break
        g *= 10 ** ((-16 - I) / 20)
    k = int(.5 * SR); print('loop step', np.abs(y[:, 0] - y[:, -1]), 'max step', np.abs(np.diff(y)).max()); print('rms per 0.5 s', [round(20 * math.log10(np.sqrt((y[:, i:i + k] ** 2).mean()) + 1e-9)) for i in range(0, n, k)])


def fr(i): return frame(i / FPS)
def _pool(i): return fr(i).tobytes()
if __name__ == '__main__':
    mode = sys.argv[1]; os.makedirs(D, exist_ok=True); cv2.setNumThreads(1)
    if mode == 'audio': audio(); sys.exit()
    import time; T0 = time.time(); setup(); print('setup', round(time.time() - T0, 1), flush=True); T0 = time.time()
    if mode == 'still':
        L = [float(a) for a in sys.argv[2:]]; ims = [frame(a) for a in L]
        for a, im in zip(L, ims): cv2.imwrite(D + 's_%05.2f.png' % a, im[..., ::-1])
        print('s/frame', (time.time() - T0) / len(L)); q = [cv2.resize(im[480:1500], (540, 510), interpolation=cv2.INTER_AREA) for im in ims]; q += [q[0] * 0] * (-len(q) % 3)
        cv2.imwrite(D + 'stills.png', np.vstack([np.hstack(q[i:i + 3]) for i in range(0, len(q), 3)])[..., ::-1])
    if mode == 'seq':                                            # seq T0 T1 STEP [x0 y0 x1 y1]: cropped strip for checking motion
        a, b, st = map(float, sys.argv[2:5]); x0, y0, x1, y1 = map(int, sys.argv[5:9]) if len(sys.argv) > 8 else (0, 480, 1080, 1480); q = [cv2.resize(frame(v)[y0:y1, x0:x1], None, fx=390 / (x1 - x0), fy=390 / (x1 - x0), interpolation=cv2.INTER_AREA) for v in np.arange(a, b, st)]; q += [q[0] * 0] * (-len(q) % 5)
        cv2.imwrite(D + 'seq.png', np.vstack([np.hstack(q[i:i + 5]) for i in range(0, len(q), 5)])[..., ::-1])
    if mode == 'loop':
        a, b = fr(0), fr(N)
        def dif(x, y): return {k: (x[k], y.get(k)) for k in x if x[k] != y.get(k)}
        print(dif(bear_pose(0.), bear_pose(24.)), dif(mouse_pose(0.), mouse_pose(24.)), theta(0.), theta(24.)); ys, xs = np.nonzero((a != b).any(-1)); print(len(ys), [f(v) for v in (xs, ys) for f in (min, max)] if len(ys) else ''); print('frame 720 == frame 0:', bool((a == b).all()), 'max diff', int(np.abs(a.astype(int) - b).max()))
    if mode == 'video':
        import multiprocessing as mp, shutil
        tmp = D + 'tmp_video.mp4'; p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', D + 'audio.wav', '-map', '0:v', '-map', '1:a',
            '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-maxrate', '14M', '-bufsize', '28M', '-g', '60', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
            '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-t', '24', '-movflags', '+faststart', tmp], stdin=subprocess.PIPE)
        with mp.get_context('fork').Pool(2) as pool:
            for i in range(0, N, 24):
                for b in pool.map(_pool, range(i, min(N, i + 24)), chunksize=2): p.stdin.write(b)
                if i % 120 == 0: print(i, round(time.time() - T0), flush=True)
        p.stdin.close(); assert p.wait() == 0; shutil.move(tmp, OUT); print('DONE', round(time.time() - T0), flush=True)
