# -*- coding: utf-8 -*-
"""Ajabo Short: Sirli g'ola / The Log That Answers (24 s, wordless).
usage: PYTHONPATH=/tmp/pylib python3 render.py audio | video | still T [T..] | seq T0 T1 STEP [x0 y0 x1 y1] | chars | phone T | loop      (audio first, then video)
needs: pip install --target /tmp/pylib pycairo opencv-python-headless numpy ; scratch files go to /tmp/gola
Everything is a pure function of t. World units = pixels of the close view; the camera is one zoom about the fixed point (FX0, FY0).
Drawing helpers, icons, synth and pipeline come from ../2026-12-31_argimchoq/render.py."""
import sys, os, math, subprocess
import numpy as np, cairo, cv2

W, H, FPS, DUR = 1080, 1920, 30, 24.0
N = 720
D = '/tmp/gola/'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '2027-01-01_sirli_gola.mp4')
AY, RAD, GY = 1215., 115., 1330.                 # log axis, log radius, grass line
SPEC = os.environ.get('SPECLAYOUT')              # the script's original wide layout, kept only for the comparison test
LM, RM = 430., 1430. if SPEC else 1200.          # left and right mouth of the log
SW, FX0, FY0, BSC = (.51, 113.7, 1023.9, 1.) if SPEC else (.625, 58., 1060., 1.2)
KX = (LM + RM) / 2                               # knot-hole
BX0 = RM + (180 if SPEC else 185)                # bird's place
PAD = 24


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

def lingrad(y0, y1, *S):
    g = cairo.LinearGradient(0, y0, 0, y1)
    for o, col in S: g.add_color_stop_rgb(o, *hx(col))
    return g
def tuft(c, x, y, s, col, a=1., sway=0.):
    for d, l in ((-7, .7), (-2.5, 1.), (2.5, .85), (7, .65)): fill(c, lambda c: (c.new_sub_path(), c.move_to(x + d * s * .5 - 2 * s, y), c.curve_to(x + d * s * .6 - 1.5 * s, y - 8 * s * l, x + d * s + sway, y - 13 * s * l, x + d * s * 1.5 + sway * 1.6, y - 19 * s * l), c.curve_to(x + d * s * 1.1 + 1.5 * s + sway, y - 11 * s * l, x + d * s * .6 + 2 * s, y - 6 * s * l, x + d * s * .5 + 2 * s, y), c.close_path()), col, a)
def flower(c, x, y, r, col):
    line(c, [(x, y + r * 3.2), (x + r * .2, y + r * 1.6), (x, y)], hx('#5E9E58'), r * .36)
    for i in range(5): fill(c, lambda c: ell(c, x + r * .8 * math.cos(i * 1.2566 - 1.57), y + r * .8 * math.sin(i * 1.2566 - 1.57), r * .62, r * .62), col)
    fill(c, lambda c: ell(c, x, y, r * .5, r * .5), hx('#F6C04E'))
def look(fr, to): dx, dy = to[0] - fr[0], to[1] - fr[1]; q = math.hypot(dx, dy) or 1; k = min(1, q / 120); return (dx / q * k, dy / q * k)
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

# ---------- voices as rings: every event of the story hangs on these numbers
FE = [(-.10, .10, 1.), (3.20, 3.40, .62), (6.80, 7.00, 1.), (7.10, 7.30, 1.), (12.62, 12.80, .8), (18.82, 19.00, 1.), (23.90, 24.10, 1.)]      # frog: ring leaves the mouth, enters the log, size
BE = [(13.74, 13.90, .8), (18.82, 19.00, 1.)]                                                                                               # bird, wide view
FB = [.95, 4.25, 7.85, 8.15, 14.40]              # giant violet ring bursts out at the frog
BB = [13.30]                                     # giant green ring bursts out at the bird
def inside(t):                                   # rings travelling in the log: (x, kind)
    o = []
    for e, a, _ in FE:
        if a in (12.80, 19.00) or a > 24: continue
        if a <= t < a + .30: o.append((lerp(LM, RM, (t - a) / .30), 'f'))
        if a + .55 <= t < a + .85: o.append((lerp(RM, LM, (t - a - .55) / .30), 'b'))
    if 12.8 <= t < 13.3: o.append((lerp(LM, RM, (t - 12.8) / .5), 'f'))
    if 13.9 <= t < 14.4: o.append((lerp(RM, LM, (t - 13.9) / .5), 'b'))
    if 19.0 <= t < 19.5: k = (t - 19.0) / .5; o += [(lerp(LM, KX, k), 'f'), (lerp(RM, KX, k), 'b')]
    return o
def log_bulge(x, t, I=None):                     # one function for outline, glow and rumble
    b = 0.
    for r, _ in (inside(t) if I is None else I):
        e = cl((r - LM) / 90 + .35) * cl((RM - r) / 90 + .35); b += .15 * e * math.exp(-((x - r) / 88) ** 2)
    if 19.4 < t < 20.2: b += .16 * spring(t, 19.5, 3.2, 6) * math.exp(-((x - KX) / 150) ** 2) if t >= 19.5 else 0
    for T, m in [(q, LM) for q in FB] + [(q, RM) for q in BB]:
        if T <= t < T + .8: b += .10 * spring(t, T, 4.5, 6) * math.exp(-((x - m) / 90) ** 2)
    return b
def trem(t): return math.sin(2 * math.pi * 7.5 * t)          # the one shared rhythm of fear


# ---------- characters
FG, FGB, FGD, FGF = hx('#3FA58A'), hx('#F2E8C9'), hx('#1E6655'), hx('#E2B04A')
def frog(c, A):
    c.save(); c.translate(A['x'], A['y']); cr = A.get('crouch', 0.); st = A.get('neck', 0.)
    c.rotate(A.get('rot', 0.)); s = A.get('sq', 0.); c.scale(1 / math.sqrt(1 - s), 1 - s)
    yw = A.get('yaw', .7); LW = 2.6; k = (1 - .40 * cr) * (1 + .20 * st); w = (1 + .10 * cr) * (1 - .07 * st); ch = A.get('cheek', 0.)
    X = lambda x, y: (x * w, y * k)
    body = lambda c: spl(c, [X(x, y) for x, y in sym([(0, -1), (58, -2), (98, -20), (109, -66), (99, -118), (78, -158), (44, -183), (0, -190)])])
    ft = A.get('feet', (0, 0)); FEET = []
    for sd, f in zip((-1, 1), ft):
        fx, fy = sd * 82 * w + yw * 6 + f * 14, -8 - max(0, f) * 14
        FEET.append([(lambda c, a=a, l=l, fx=fx, fy=fy: ell(c, fx + l * math.cos(a), fy + 3 + l * .42 * math.sin(a), 13, 8.5)) for a, l in ((sd * .0 + (0 if sd > 0 else math.pi) - .55 * sd, 25), ((0 if sd > 0 else math.pi) + .15 * sd, 34), ((0 if sd > 0 else math.pi) + .95 * sd, 27))] + [lambda c, fx=fx, fy=fy: ell(c, fx, fy, 27, 11.5)])
    th = [(lambda c, sd=sd: ell(c, sd * 88 * w, -40 * (1 - .2 * cr), 36, 40 * (1 - .2 * cr), sd * -.25)) for sd in (-1, 1)]
    ex = [(yw * 13 + sd * 55 * w, -193 * k + 2 * abs(yw)) for sd in (-1, 1)]; big = A.get('big', 1.); br = 37 + 6 * (big - 1) / .3
    bumps = [(lambda c, x=x, y=y: ell(c, x, y, br, br * 1.03)) for x, y in ex]
    H_ = A.get('hands', ((-46, -12), (46, -12))); AR = [((sd * 76 * w, -92 * k), h, -.17 * sd, 15, 11) for sd, h in zip((-1, 1), H_)]
    outline(c, th, FGD, LW)
    for sd, F in zip((-1, 1), FEET): outline(c, F, FGD, LW); [fill(c, p, mix(FG, FGB, .22)) for p in F]
    under(c, body, AR, FG, FGD, LW, bumps)
    for sd, p in zip((-1, 1), th): shade(c, p, FG, sd * 88 * w, -40, 42, a=.07)
    for (x, y), p in zip(ex, bumps): shade(c, p, FG, x, y, 38, lt=.34, a=.08)
    shade(c, body, FG, 0, -95 * k, 122, off=(-10, -9), lt=.24)
    c.save(); c.new_path(); body(c); c.clip()
    soft(c, 0, -188 * k, 50, 26, mix(FG, (1, .97, .88), .16), 1)
    fill(c, lambda c: spl(c, [X(x + yw * 14, y) for x, y in sym([(0, 4), (46, 0), (62, -34), (58, -76), (38, -102), (0, -109)])]), FGB)
    soft(c, yw * 14 + 30, -10, 70, 36, mix(FGB, SHADE, .3), .35)
    for x, y, q in ((-40, -166, 5.5), (-27, -176, 3.6), (-54, -154, 3.4), (6, -176, 3.2), (-92, -92, 6), (-86, -110, 3.8), (-97, -72, 3.6), (93, -90, 5), (88, -108, 3.4)): fill(c, lambda c: ell(c, *X(x, y), q, q * .9), FGF, .95)
    for sd in (-1, 1): soft(c, yw * 24 + sd * 66 * w, -124 * k, 25, 16, hx('#F0906E'), .55)
    c.restore()
    # stretchy cheek pouches and mouth
    o = A.get('o', 0.); mx = lerp(yw * 24, yw * 62, max(sm(ch * 1.6), o)); my = lerp(-124 * k, -119 * k, ch)
    if ch > .16:
        fl = A.get('flap', 0.)
        for sd, R in ((1, 47), (-1, 64)) if yw > 0 else ((-1, 47), (1, 64)):
            R *= ch ** .8; q = lambda c: ell(c, mx + sd * (12 + R * .72), my + 3 + 5 * ch + fl * sd * 12, R * (1 + .10 * fl), R * .93 * (1 - .12 * fl)); cx = mx + sd * (12 + R * .72)
            a = ss(ch, .16, .42); c.push_group(); outline(c, [q], FGD, LW * .9); shade(c, q, mix(FG, hx('#D9F0C0'), .15 + .55 * ss(ch, .2, .7)), cx, my, max(R, 1), lt=.5, dk=.16, a=.09)
            soft(c, cx - R * .1, my + R * .45, R * .7, R * .4, hx('#F0A080'), .35); fill(c, lambda c: ell(c, cx - R * .36, my - R * .42, R * .2, R * .12, -.6), WHITE, .85); c.pop_group_to_source(); c.paint_with_alpha(a)
    if o > .12:
        r = 9 + 12 * o; p = lambda c: ell(c, mx, my, r * .86, r); outline(c, [lambda c: ell(c, mx, my, r * .86 + 6, r + 6)], FGD, LW * .8); fill(c, lambda c: ell(c, mx, my, r * .86 + 6, r + 6), mix(FG, hx('#D9F0C0'), .55)); fill(c, p, hx('#5A2430')); c.save(); c.new_path(); p(c); c.clip(); fill(c, lambda c: ell(c, mx, my + r * .75, r * .7, r * .5), hx('#F08A86')); c.restore()
    else: mouth(c, mx, my, lerp(46, 13, sm(ch * 1.5)) * (1 - .25 * abs(A.get('smile', .7) < 0)), A.get('smile', .7), A.get('grin', 0.) * (1 - ch), 4., FGD, A.get('wav', 0.))
    lk, op, hp = A.get('look', (0, 0)), A.get('open', 1.), A.get('happy', 0.)
    OP = A.get('open2') or (op, op)
    for (x, y), sd, op in zip(ex, (-1, 1), OP):
        x += yw * 5; y -= 1
        if hp <= .5 and op >= .16: fill(c, lambda c: ell(c, x, y, 25 * (.9 + .1 * big), 27 * min(1, op + .12) * (.9 + .1 * big)), hx('#FFF9E6'))
        c.save()
        if hp <= .5 and op >= .16: c.new_path(); ell(c, x, y, 25 * (.9 + .1 * big), 27 * min(1, op + .12) * (.9 + .1 * big)); c.clip()
        pu = lerp(1., .86, cl((big - 1.05) / .2)); eye(c, x + lk[0] * 6, y + lk[1] * 5, 15 * pu, 19.5 * pu, lk, op, hp, 1.); c.restore()
        b = A.get('brow', 0.); ba = A.get('ba', 0.)
        if b > .02: 
            for z in (0,): brow(c, x + sd * 1, y - 45 - 5 * b, 13, sd, ba, FGD, 5)
    for q, h in zip(AR, H_):                      # arms on top, with round toes
        dx, dy = h[0] - q[0][0], h[1] - q[0][1]; a0 = math.atan2(dy, dx); T = [(lambda c, a=a: ell(c, h[0] + 14 * math.cos(a0 + a), h[1] + 13 * math.sin(a0 + a), 7.6, 7.6)) for a in (-.85, 0, .85)]
        outline(c, T, FGD, LW * .9); arm(c, *q, FG, FGD, LW, pr=1.08); [fill(c, p, mix(FG, FGB, .3)) for p in T]
    c.restore()

BV, BVB, BVD, BVK, BVKD = hx('#8A68B5'), hx('#F4E6EE'), hx('#4E3470'), hx('#F0A54A'), hx('#A8622A')
def bird(c, A):
    """origin = ground point between the feet; roll turns the round body about its own middle, the feet stay"""
    c.save(); c.translate(A['x'], A['y']); z = BSC * A.get('scale', 1.); c.scale(z, z); LW = 2.3 / max(1, z * .8); yw = A.get('yaw', -.7); cr = A.get('crouch', 0.); s = A.get('sq', 0.); c.scale(1 / math.sqrt(1 - s), 1 - s)
    cy = -104 + 24 * cr; ts = 1 if yw <= 0 else -1; ts = A.get('tside', ts); ft = A.get('feet', (0, 0)); sit = A.get('sit', 0.); lx = A.get('lx', 0.)
    if not A.get('nolegs'):
        for sd, f in zip((-1, 1), ft):
            hx_, hy_ = sd * 25 + lx * .8, cy + 68; fx, fy = sd * 27 - 34 * sit + f * 10, -4 - max(0, f) * 12 - 34 * sit
            line(c, [(hx_, hy_), ((hx_ + fx) / 2 + 2 * sd, (hy_ + fy) / 2), (fx, fy)], BVKD, 9); line(c, [(hx_, hy_), ((hx_ + fx) / 2 + 2 * sd, (hy_ + fy) / 2), (fx, fy)], BVK, 5.4)
            for a in (-.95, 0., .95): e = (fx + 15 * math.sin(a) - 6 - 4 * sit, fy + 3 + 6 * (1 - abs(a)) - 12 * sit * (1 + a)); line(c, [(fx, fy), e], BVKD, 8.6)
            for a in (-.95, 0., .95): e = (fx + 15 * math.sin(a) - 6 - 4 * sit, fy + 3 + 6 * (1 - abs(a)) - 12 * sit * (1 + a)); line(c, [(fx, fy), e], BVK, 5)
    c.translate(lx, cy); c.rotate(A.get('roll', 0.)); wg = A.get('wag', 0.)
    # fan tail
    F = [(lambda c, a=a: (c.save(), c.translate(ts * 62, 28), c.rotate(ts * (1.0 + a + .1 * wg)), ell(c, 0, -34, 13.5, 32), c.restore())) for a in (-.42, 0, .42)]; outline(c, F, BVD, LW)
    for i, p in enumerate(F): fill(c, p, mix(BV, (WHITE, SHADE, WHITE)[i], (.16, .10, .24)[i]))
    # one curled tuft: 0 = lies flat (scared), 1 = stands up in a curl (happy)
    tf = A.get('tuft', .5); tw = A.get('twob', 0.); th = lerp(1.25, -.10, tf) * ts + .35 * tw; px, py = ts * 2, -72; q = lerp(84, 118, cl(tf)) / 16; Q = [(px, py)]; hd = []
    for i in range(16): u = i / 15; a = th + ts * lerp(.75, 5.2, cl(tf, 0, 1.3)) * u ** 1.7 + tw * .5 * u; px += q * math.sin(a); py -= q * math.cos(a); Q.append((px, py)); hd.append(a)
    hd.append(hd[-1]); wq = lambda i: lerp(10.5, 5., i / 16); LT = [(x - wq(i) * math.cos(a), y - wq(i) * math.sin(a)) for i, ((x, y), a) in enumerate(zip(Q, hd))]; RT = [(x + wq(i) * math.cos(a), y + wq(i) * math.sin(a)) for i, ((x, y), a) in enumerate(zip(Q, hd))]
    tp = lambda c: spl(c, LT + [(Q[-1][0] + 5 * math.sin(hd[-1]), Q[-1][1] - 5 * math.cos(hd[-1]))] + RT[::-1]); outline(c, [tp], BVD, LW); fill(c, tp, mix(BV, WHITE, .14))
    body = lambda c: spl(c, sym([(0, 80), (46, 71), (78, 36), (82, -8), (66, -50), (36, -74), (0, -80)]))
    outline(c, [body], BVD, LW); shade(c, body, BV, 0, 0, 86, off=(-8, -8), lt=.32)
    c.save(); c.new_path(); body(c); c.clip(); fill(c, lambda c: spl(c, [(x + yw * 16, y) for x, y in sym([(0, 90), (46, 82), (62, 40), (50, 2), (24, -6), (0, 4)])]), BVB)
    for x, y in ((-16, 48), (4, 55), (24, 48)): line(c, [(x + yw * 16 - 6, y - 5), (x + yw * 16, y + 2), (x + yw * 16 + 6, y - 5)], hx('#D3B3CC'), 2.4)
    for sd in (-1, 1): soft(c, yw * 24 + sd * 44, 6, 19, 13, hx('#F2738C'), .75)
    c.restore()
    big, op, hp, lk = A.get('big', 1.), A.get('open', 1.), A.get('happy', 0.), A.get('look', (0, 0)); OP = A.get('open2') or (op, op)
    for sd, o_ in zip((-1, 1), OP):
        ex, ey = yw * 24 + sd * 27, -18; R = 19.5 * (.55 * big + .45)
        if hp <= .5 and o_ >= .16: outline(c, [lambda c: ell(c, ex, ey, R, R * 1.08 * min(1, o_ + .1))], mix(BV, BVD, .5), 1.4); fill(c, lambda c: ell(c, ex, ey, R, R * 1.08 * min(1, o_ + .1)), hx('#FFFBF4')); 
        c.save()
        if hp <= .5 and o_ >= .16: c.new_path(); ell(c, ex, ey, R, R * 1.08 * min(1, o_ + .1)); c.clip()
        pu = lerp(1, .84, cl((big - 1.05) / .2)); eye(c, ex + lk[0] * 4.5, ey + lk[1] * 4, 11.5 * pu, 15 * pu, lk, o_, hp, 1.); c.restore()
        if A.get('brow', 0) > .02: brow(c, ex + sd * 2, ey - 30 - 5 * A['brow'], 9, sd, A.get('ba', 0.), BVD, 4)
    # beak
    bx, by = yw * 40, 6; o = A.get('o', 0.); up_ = lambda c: spl(c, [(bx - 14, by - 3), (bx + yw * 4, by - 13), (bx + 14, by - 3), (bx + yw * 15, by + 5 - 2 * o)]); lo = lambda c: spl(c, [(bx - 10, by + 1), (bx + 10, by + 1), (bx + yw * 9, by + 8 + 15 * o)])
    outline(c, [up_, lo], BVKD, LW * .9); fill(c, lo, mix(BVK, hx('#7A2A33'), cl(o * 2.5))); 
    if o > .3: fill(c, lambda c: ell(c, bx + yw * 6, by + 5 + 8 * o, 5.5, 3.6), hx('#F08A86'))
    shade(c, up_, BVK, bx, by - 5, 16, a=.05, lt=.4)
    sml = A.get('smile', 0.)
    if sml > .1:
        for sd in (-1, 1): line(c, [(bx + sd * 13, by + 1), (bx + sd * 18, by + 1.5), (bx + sd * 22, by - 2.5 * sml)], BVD, 3, cl(sml * 1.5))
    # stubby wings, angle 0 = folded, 1 = lifted
    for sd, a in zip((-1, 1), A.get('wings', (0., 0.))):
        c.save(); c.translate(sd * 72 - yw * 3, 2); c.rotate(-sd * lerp(.12, 2.5, a)); p = lambda c: spl(c, [(-11, -6), (0, -13), (13, -5), (17, 18), (10, 38), (0, 46), (-9, 38), (-15, 17)]); outline(c, [p], BVD, LW); shade(c, p, mix(BV, SHADE, .10), 0, 14, 34, a=.08)
        for x in (-5, 4): line(c, [(x, 24), (x * .8, 34)], BVD, 2.2, .5)
        c.restore()
    c.restore()

LF, LFV, LFD = hx('#6FAE5A'), hx('#A9D08A'), hx('#3C7440')
def leaf(c, bx, gy, d, h, tr=0., sway=0., low=0.):
    """broad leaf on a stem; d = 1 bends to the right. h = 0 upright, 1 = bent down over whoever sits below"""
    c.save(); c.translate(bx, gy); c.scale(d, 1); hh = h
    q = lambda a, b: (lerp(a[0], b[0], hh), lerp(a[1], b[1], hh))
    a = q((2, -150), (-34, -112)); b = q((-46, -318), (88, -372 + low)); e = q((74, -412), (240, -108 + low * .4)); sw = sway * (1 - .8 * h)
    b = (b[0] + sw * 6 + tr * 2.2, b[1] - tr * 3); e = (e[0] + sw * 14 + tr * 4, e[1] + tr * 5.5); wo, wi = lerp(88, 84, hh), lerp(88, 40, hh)      # outer and inner half width
    for w_, cc in ((14, LFD), (8.5, mix(LF, LFV, .35))): line(c, [(0, 4), q((-10, -70), (-32, -50)), a, bez(a, b, e, .08)], cc, w_)
    def pt(u, v):
        x, y = bez(a, b, e, u); dx = 2 * (1 - u) * (b[0] - a[0]) + 2 * u * (e[0] - b[0]); dy = 2 * (1 - u) * (b[1] - a[1]) + 2 * u * (e[1] - b[1]); r = math.hypot(dx, dy); w = (wi if v > 0 else wo) * math.sin(math.pi * cl(u) ** lerp(.72, .9, hh)) ** .85 * v if 0 < u < 1 else 0; return (x - dy / r * w, y + dx / r * w)
    p = lambda c: spl(c, [pt(0, 0)] + [pt(i / 16, 1) for i in range(1, 16)] + [pt(1, 0), pt(1, 0)] + [pt(i / 16, -1) for i in range(15, 0, -1)]); outline(c, [p], LFD, 2.8); m = bez(a, b, e, .5); shade(c, p, LF, m[0], m[1], 150, lt=.3, dk=.22, a=.0)
    c.save(); c.new_path(); p(c); c.clip()
    c.new_path(); U = [i / 20 for i in range(21)]; spl(c, [pt(max(.004, min(.996, u)), 0) for u in U] + [pt(max(.004, min(.996, u)), 1.15) for u in reversed(U)]); rgb(c, SHADE, .10); c.fill()
    for u in (.12, .24, .37, .50, .63, .76):
        for v in (-1, 1): line(c, [pt(u, 0), pt(min(.97, u + .07), v * .5), pt(min(.98, u + .12), v * .93)], LFV, 3, .85)
    c.restore(); line(c, [pt(max(.004, min(.985, u)), 0) for u in U], LFV, 5.5)
    c.restore()


# ---------- rings
RC = {'f': (hx('#35C98A'), hx('#D8FFE6')), 'b': (hx('#9A5FE0'), hx('#F3E2FF'))}
def ring_path(c, k, x, y, r, asp, ph=0.):
    if k == 'f': ell(c, x, y, r * asp, r); return
    n = 9; P_ = 108; c.new_sub_path()            # petal edge
    for i in range(P_): a = 2 * math.pi * i / P_; q = r * (.86 + .20 * abs(math.sin(n * a / 2 + ph)) ** .75); c.line_to(x + q * asp * math.cos(a), y + q * math.sin(a))
    c.close_path()
def vring(c, k, x, y, r, asp, a, w):
    if a <= .01: return
    col, hi = RC[k]; c.push_group(); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.new_path(); ring_path(c, k, x, y, r, asp); rgb(c, col, .10); c.fill()
    for m, q in ((2.7, .16), (1.75, .30), (1., 1.)): c.new_path(); ring_path(c, k, x, y, r, asp); rgb(c, col, q); c.set_line_width(w * m); c.stroke()
    c.new_path(); ring_path(c, k, x, y, r, asp); rgb(c, hi, .9); c.set_line_width(w * .34); c.stroke()
    c.pop_group_to_source(); c.paint_with_alpha(a)
def small_rings(c, t):
    for E, k, d in ((FE, 'f', 1), (BE, 'b', -1)):
        for e, a, z in E:
            u = round(t - e, 6)
            if not 0 <= u < a - e + .05: continue
            x0 = mouth_x(k, e); x1 = LM if d > 0 else RM; q = u / (a - e); x = lerp(x0, x1, q); r = 34 * z * lerp(.72, 1., cl(q * 2)) * (1.12 if k == 'b' else 1)
            vring(c, k, x, lerp(AY - 6, AY, cl(q)), r, .62, cl(u / .03 + .4) * (1 - ss(q, .93, 1.22)), 9 * z ** .5)
def mouth_x(k, e): return {-.10: 300., 23.90: 300., 3.20: 322., 6.80: 314., 7.10: 314., 12.62: 292., 18.82: 330.}[e] if k == 'f' else BX0 - 62
def giant_rings(c, t):
    for T, k, m, d in [(q, 'b', LM, -1) for q in FB] + [(q, 'f', RM, 1) for q in BB]:
        u = t - T
        if not 0 <= u < .62: continue
        g = 1 - (1 - cl(u / .42)) ** 2.4; r = lerp(110, 260, g); x = m + d * lerp(0, 122, g); a = cl(u / .03 + .5) * (1 - ss(u, .20, .58))
        vring(c, k, x, AY - 8 * g, r, lerp(.52, .80, g), a, 25)
        v = cl(u / .52); 
        if u > .06: vring(c, k, x - d * 34, AY, r * .66, lerp(.5, .74, g), a * .6, 13)


# ---------- the log (vector, because it bulges)
BK, BKI, MOS, BKD = hx('#8B6244'), hx('#3A2620'), hx('#7FA650'), hx('#4B3024')
_r = np.random.default_rng(12); NT = _r.uniform(-1, 1, 40); BL = [(_r.uniform(LM + 40, RM - 170), _r.uniform(-.82, .9), _r.uniform(70, 200), _r.uniform(-6, 6)) for _ in range(46)]
def log_y(x, v, t, I):
    q = (x - LM) / 40; i = int(math.floor(q)); f = sm(q - i); n = lerp(NT[i % 40], NT[(i + 1) % 40], f) * 3.2
    fl = 9 * (math.exp(-((x - LM) / 46) ** 2) + math.exp(-((x - RM) / 46) ** 2)); b = log_bulge(x, t, I)
    return AY + v * (RAD - 6 + fl + (n if v < 0 else 0)) * (1 + b * (1 if v < 0 else .55))
def mossp(c, x0, x1, t, I, dep, seed):
    X = np.linspace(x0, x1, 14); r = np.random.default_rng(seed); spl(c, [(x, log_y(x, -1, t, I) - 7 * math.sin(math.pi * i / 13) - 1) for i, x in enumerate(X)] + [(x, log_y(x, -1, t, I) + dep * math.sin(math.pi * (i + .3) / 13.6) * (.55 + .45 * (i % 2)) + 2) for i, x in reversed(list(enumerate(X)))])
def the_log(c, t):
    I = inside(t); xs = np.linspace(LM, RM, 64); body = lambda c: (c.new_sub_path(), [c.line_to(x, log_y(x, -1, t, I)) for x in xs], [c.line_to(x, log_y(x, 1, t, I)) for x in xs[::-1]], c.close_path())
    rims = [(lambda c, m=m: ell(c, m, AY, 50 * (1 + .5 * log_bulge(m, t, I)), RAD * (1.03 + .8 * log_bulge(m, t, I)))) for m in (LM, RM)]
    # knot-hole collar behind the top line
    kt = log_y(KX, -1, t, I); col = lambda c: spl(c, [(KX - 62, kt + 14), (KX - 46, kt - 12), (KX - 36, kt - 26), (KX, kt - 31), (KX + 36, kt - 26), (KX + 46, kt - 12), (KX + 62, kt + 14)])
    outline(c, [body, col] + rims, BKD, 3.4)
    g = cairo.LinearGradient(0, AY - RAD, 0, AY + RAD); [g.add_color_stop_rgb(o, *q) for o, q in ((0, mix(BK, hx('#FFD9A0'), .42)), (.22, mix(BK, hx('#FFD9A0'), .16)), (.55, BK), (1, mix(BK, SHADE, .50)))]
    c.new_path(); body(c); col(c); c.set_source(g); c.fill()
    c.save(); c.new_path(); body(c); c.clip()
    for x, v, L, w in BL:
        P_ = [(x + L * i / 4, log_y(x + L * i / 4, v, t, I) + w * math.sin(i * 1.3 + x)) for i in range(5)]; line(c, P_, BKD, 3.2, .42); line(c, [(a + 2, b + 3.4) for a, b in P_], hx('#D9A77A'), 2., .30)
    for x, v in ((RM - 300, .28), (LM + 270, .42)): 
        y = log_y(x, v, t, I)
        for q in (24, 16, 8): c.new_path(); ell(c, x, y, q * 1.25, q); rgb(c, BKD, .5); c.set_line_width(3); c.stroke()
    for x, k in I:                                # the voice glows through the bark
        q = RC[k][0]; hi = RC[k][1]; soft(c, x, AY, 150, 135, q, .85); soft(c, x, AY, 92, 100, mix(q, hi, .55), .85)
        for bx, v, L, w in BL:
            if abs(bx + L / 2 - x) < 170: line(c, [(bx + L * i / 4, log_y(bx + L * i / 4, v, t, I) + w * math.sin(i * 1.3 + bx)) for i in range(5)], hi, 4, .8 * math.exp(-((bx + L / 2 - x) / 100) ** 2))
    c.restore()
    for x0, x1, dp, s in ((LM + 118, LM + 285, 30, 1), (KX + 78, KX + 215, 26, 3), (RM - 200, RM - 112, 22, 4)):
        p = lambda c: mossp(c, x0, x1, t, I, dp, s); outline(c, [p], hx('#4F7434'), 2.4); shade(c, p, MOS, (x0 + x1) / 2, AY - RAD, (x1 - x0) / 2, lt=.3, a=0)
    # knot-hole
    fill(c, lambda c: ell(c, KX, kt - 21, 35, 10), BKI); c.new_path(); ell(c, KX, kt - 21, 35, 10); rgb(c, mix(BK, hx('#FFD9A0'), .35)); c.set_line_width(4); c.stroke()
    # mouths
    for m, sd, p in ((LM, 1, rims[0]), (RM, -1, rims[1])):
        lb = log_bulge(m, t, I); z = 1 + .5 * lb; zy = 1.03 + .8 * lb; shade(c, p, mix(BK, hx('#F1C894'), .55), m, AY, 110, lt=.25, dk=.25, a=0)
        for q in (.95,): c.new_path(); ell(c, m, AY, 50 * z * q, RAD * zy * q); rgb(c, BKD, .25); c.set_line_width(2); c.stroke()
        inn = lambda c: ell(c, m + sd * 1.5, AY + 1, 40 * z, (RAD - 15) * zy); fill(c, inn, BKI); c.save(); c.new_path(); inn(c); c.clip()
        gr = cairo.RadialGradient(m + sd * 16, AY - 6, 5, m, AY, 100); gr.add_color_stop_rgb(0, *hx('#1D110F')); gr.add_color_stop_rgb(1, *hx('#4A3128')); c.set_source(gr); c.paint()
        for x, k in I:
            d = abs(x - m)
            if d < 260: soft(c, m, AY, 80, 120, RC[k][0], .9 * (1 - d / 260) ** 1.5)
        c.restore(); c.new_path(); inn(c); rgb(c, BKD, .7); c.set_line_width(3); c.stroke()
        # two knots with mossy brows: a slightly grumpy face
        for i, (dx, r) in enumerate(((16, 17), (72, 20))):
            x = m + sd * dx; y = log_y(x, -1, t, I) + (2 if i else -3); p2 = lambda c: ell(c, x, y, r * 1.12, r); outline(c, [p2], BKD, 3); shade(c, p2, mix(BK, hx('#F1C894'), .35), x, y, r, a=0); 
            for q in (.55, .22): c.new_path(); ell(c, x, y + 2, r * q * 1.1, r * q); rgb(c, BKD, .75); c.set_line_width(3); c.stroke()
            ps = -1 if i else 1; br = lambda c: spl(c, [(x - 25, y - r * .55 - 5 * ps * sd), (x - 12, y - r * 1.22 - 3 * ps * sd), (x + 4, y - r * 1.3), (x + 17, y - r * 1.15 + 3 * ps * sd), (x + 26, y - r * .5 + 5 * ps * sd), (x + 10, y - r * .52), (x - 8, y - r * .52)]); outline(c, [br], hx('#4F7434'), 2.4); shade(c, br, MOS, x, y - r, 24, a=0)


# ---------- scenery: cached once at world scale, big enough for the wide view
BX, BY, BW, BH = -170, -760, 2260 if SPEC else 2020, 3560
def blur(s, sg):
    a = np.ndarray((s.get_height(), s.get_stride() // 4, 4), np.uint8, s.get_data()); a[:] = cv2.GaussianBlur(a, (0, 0), sg); s.mark_dirty(); return s
def big(f, sg=0):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, BW, BH); c = cairo.Context(s); c.translate(-BX, -BY); f(c); s.flush()
    if sg: blur(s, sg)
    return s
def sky(c):
    c.set_source(lingrad(-500, 1240, (0, '#A9C98A'), (.28, '#CFE0A0'), (.62, '#FBEDBB'), (.86, '#FFE2A6'), (1, '#F6D391'))); c.paint(); soft(c, 760, 820, 900, 760, hx('#FFF7D6'), .95); soft(c, 760, 830, 330, 330, hx('#FFFDF0'), .8)
def trunks(c, seed, n, w0, w1, col, a):
    r = np.random.default_rng(seed)
    for i in range(n):
        x = BX + BW * (i + r.uniform(.15, .85)) / n; w = r.uniform(w0, w1); l = r.uniform(-30, 30)
        fill(c, lambda c: spl(c, [(x - w * 1.5, 1330), (x - w * .6, 1180), (x - w * .5 + l * .5, 500), (x - w * .45 + l, -800), (x + w * .45 + l, -800), (x + w * .5 + l * .5, 500), (x + w * .6, 1180), (x + w * 1.5, 1330)]), col, a)
def canopy(c, seed, n, y0, y1, cols, q0, q1, a):
    r = np.random.default_rng(seed)
    for i in range(n): x = r.uniform(BX, BX + BW); e = abs(x - 760) / 900; y = r.uniform(y0, y1) + 230 * e ** 2; q = r.uniform(q0, q1); fill(c, lambda c: ell(c, x, y, q * 1.2, q, r.uniform(-1, 1)), hx(cols[r.integers(len(cols))]), a)
def bushline(c, seed, y, cols, q0, q1, a):
    r = np.random.default_rng(seed)
    for i in range(70): x = BX + BW * i / 70 + r.uniform(-20, 20); q = r.uniform(q0, q1); fill(c, lambda c: ell(c, x, y - q * .3 - 50 * abs(math.sin(x * .004 + seed)), q, q * .85), hx(cols[r.integers(len(cols))]), a)
def shafts(c):
    for x, w, a in ((260, 120, .30), (620, 70, .24), (900, 170, .30), (1330, 100, .22)):
        g = cairo.LinearGradient(0, -300, 0, 1250); g.add_color_stop_rgba(0, 1, .97, .80, a); g.add_color_stop_rgba(1, 1, .95, .75, 0); c.new_path(); c.move_to(x + 420, -400); c.line_to(x + 420 + w, -400); c.line_to(x - 60 + w * 2.2, 1260); c.line_to(x - 60, 1260); c.close_path(); c.set_source(g); c.fill()
def meadow(c):
    p = lambda c: (c.move_to(BX, 1206), c.curve_to(300, 1188, 900, 1192, BX + BW, 1206), c.line_to(BX + BW, BY + BH), c.line_to(BX, BY + BH), c.close_path())
    c.new_path(); p(c); c.set_source(lingrad(1190, 2500, (0, '#C9CF77'), (.09, '#A3C264'), (.28, '#7FAE55'), (.55, '#5F9449'), (1, '#40733E'))); c.fill(); c.save(); c.new_path(); p(c); c.clip(); soft(c, 800, 1350, 900, 150, hx('#F6E79A'), .50)
    r = np.random.default_rng(5)
    for i in range(950):
        x = r.uniform(BX, BX + BW); y = 1212 + 1500 * r.uniform(0, 1) ** 1.5; k = (y - 1212) / 900; tuft(c, x, y, .6 + 1.7 * k + r.uniform(0, .3), hx('#C6DC86') if r.uniform() < .42 else hx('#4F8742'), .28 + .15 * min(1, k))
    for i in range(46):                           # clover patches
        x = r.uniform(BX, BX + BW); y = 1420 + 1200 * r.uniform(0, 1) ** 1.3; k = (y - 1300) / 900
        for j in range(5): clover(c, x + r.uniform(-60, 60) * (.6 + k), y + r.uniform(-16, 16), (9 + 11 * k) * r.uniform(.8, 1.2), r.uniform(-.5, .5), hx('#6FB45C') if j % 2 else hx('#82C268'))
    for i in range(30):
        x = r.uniform(BX, BX + BW); y = 1440 + 1150 * r.uniform(0, 1) ** 1.2; k = (y - 1300) / 900; flower(c, x, y, 9 + 10 * k, hx(('#FFFFFF', '#FFF0C2', '#FFFFFF', '#FFD9C4')[i % 4]))
    c.restore()
C = {}
def setup():
    def far(c):
        sky(c)
    a = big(far); b = big(lambda c: trunks(c, 3, 15, 34, 62, hx('#D9C48A'), .75), 11); d = big(lambda c: (trunks(c, 9, 7, 62, 104, hx('#A98F5C'), .72), canopy(c, 4, 170, -760, 330, ('#8FB765', '#A9C96F', '#C9DB85', '#7DA85C'), 70, 130, .75)), 9)
    e = big(lambda c: (bushline(c, 2, 1205, ('#C4D27C', '#B4C96F', '#D5DB8C'), 60, 105, .9),), 8); f = big(shafts, 14)
    c = cairo.Context(a)
    for s in (b, d, e, f): c.set_source_surface(s, 0, 0); c.paint()
    a.flush(); q = np.ndarray((BH, a.get_stride() // 4, 4), np.uint8, a.get_data()); q[..., :3] = np.clip(q[..., :3].astype(int) + np.random.default_rng(1).integers(-1, 2, q.shape[:2] + (1,)), 0, 255); a.mark_dirty(); C['back'] = a; C['mead'] = big(meadow)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 420, 420); c = cairo.Context(s); fill(c, lambda c: ell(c, 210, 210, 100, 100), hx('#22422A')); s.flush(); C['sh'] = blur(s, 22)
    C['hole'] = tunnel_bg()
def shadow(c, x, y, rx, ry, a):
    if a <= .01: return
    c.save(); c.translate(x, y); c.scale(rx / 100, ry / 100); c.set_source_surface(C['sh'], -210, -210); c.paint_with_alpha(a); c.restore()
def fern(c, x, y, s, t, ph, col=hx('#6FA24F')):
    for j, (a, L) in enumerate(((-1.05, .8), (-.52, 1.), (.02, 1.12), (.55, .98), (1.08, .78))):
        a += .035 * cyc(t, 7, ph + j * .13); L *= 190 * s; p0, p1 = (x, y), (x + L * .55 * math.sin(a * .6), y - L * .75 * math.cos(a * .6)); p2 = (x + L * math.sin(a * 1.25), y - L * .86 * math.cos(a * 1.1)); cc = mix(col, (hx('#D8E08A'), hx('#3F7A45'))[j % 2], .22)
        line(c, [bez(p0, p1, p2, u / 6) for u in range(7)], mix(cc, SHADE, .2), 3.4 * s)
        for i in range(2, 13):
            u = i / 13; q = bez(p0, p1, p2, u); q2 = bez(p0, p1, p2, u + .03); an = math.atan2(q2[1] - q[1], q2[0] - q[0]); l = 30 * s * math.sin(math.pi * (.12 + .86 * u)) ** .8
            for v in (-1, 1): fill(c, lambda c: ell(c, q[0] + l * .8 * math.cos(an + v * 1.05), q[1] + l * .8 * math.sin(an + v * 1.05), l * .85, 5.4 * s, an + v * 1.05), cc)

# ---------- shot 7: a look through the log
TX, TY, TR = 540, 985, 300
def tunnel_bg():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W + 2 * PAD, H + 2 * PAD); c = cairo.Context(s); c.translate(PAD, PAD); c.set_source_rgb(*hx('#160C0B')); c.paint(); r = np.random.default_rng(6)
    R = np.geomspace(1230, TR, 15)
    for i, q in enumerate(R):
        u = i / 14; col = mix(hx('#1A0F0D'), hx('#7C5236'), u ** 1.7); P_ = []
        for j in range(26): a = 2 * math.pi * j / 26; z = q * (1 + (.022 * r.uniform(-1, 1) if i < 14 else .006 * r.uniform(-1, 1))); P_.append((lerp(540, TX, u) + z * math.cos(a), lerp(1010, TY, u) + z * math.sin(a)))
        p = lambda c: spl(c, P_); fill(c, p, col); c.save(); c.new_path(); p(c); c.clip(); g = cairo.LinearGradient(0, TY - q, 0, TY + q); g.add_color_stop_rgba(0, 0, 0, 0, .28); g.add_color_stop_rgba(.55, 0, 0, 0, 0); g.add_color_stop_rgba(1, *hx('#FFD28A'), .05 + .22 * u); c.set_source(g); c.paint(); c.restore()
        if i < 14:
            for j in range(16): a = r.uniform(0, 6.28); z0 = q * .985; z1 = R[i + 1] * .93; line(c, [(TX + z0 * math.cos(a), TY + z0 * math.sin(a)), (TX + (z0 + z1) / 2 * math.cos(a + .012), TY + (z0 + z1) / 2 * math.sin(a + .012)), (TX + z1 * math.cos(a), TY + z1 * math.sin(a))], mix(col, (0, 0, 0), .4), 2 + 3 * (1 - u), .5)
    for x, y, z in ((250, 1330, 1.), (330, 1395, .8), (800, 1380, .9)): fill(c, lambda c: ell(c, x, y, 46 * z, 15 * z, -.3), hx('#5E7A3C'), .55)      # moss on the floor
    soft(c, TX, TY, TR * 1.75, TR * 1.75, hx('#FFE3A0'), .55); s.flush(); return s
def shot7(c, t):
    dx, dy = 5 * math.sin(2 * math.pi * (t - 16) / 2.2), 4 * math.sin(2 * math.pi * (t - 16) / 1.1); c.set_source_rgb(*hx('#160C0B')); c.paint(); c.set_source_surface(C['hole'], dx * .4 - PAD, dy * .4 - PAD); c.paint()
    c.translate(dx, dy); disc = lambda c: ell(c, TX, TY, TR, TR * .985); c.save(); c.new_path(); disc(c); c.clip(); c.set_source(lingrad(TY - TR, TY + TR, (0, '#FFF4CC'), (.62, '#FFE9B0'), (.70, '#C9D67E'), (1, '#8FBA5C'))); c.paint()
    soft(c, TX, TY - 60, 330, 300, WHITE, .7)
    e = cl((t - 16.10) / .5); ox = 1 - (1 - e) ** 3; sh = kf(t, (16.55, 0), (17.2, 0), (17.42, -16), (17.62, 5), (17.8, 0)); g = ss(t, 17.36, 17.52)
    x = lerp(TX + 640, TX, ox) - 14 * hump(t, 16.42, 16.72); y = TY + 106 + sh; k = ss(t, 16.2, 16.62)
    rl = lerp(-.34, -.10, k) + .10 * kf(t, (16.6, 0), (16.95, 1), (17.3, .2), (17.5, 1.4), (17.85, .4), (18.2, 1.1))
    bird(c, dict(x=x, y=y + 104 * 2.7, scale=2.7 / BSC, yaw=lerp(-.25, 0, g), nolegs=1, roll=rl, tside=1, tuft=kf(t, (17.30, .0), (17.44, 1.25), (17.56, .85), (17.7, 1.0)), twob=1.1 * globals()['ring'](t, 17.42, 3.2, 5), big=lerp(1.26, 1.1, g), open=blink(t, (16.84, 17.06)), look=(0, lerp(-.15, 0, g)), o=.95 * g, smile=1.3 * g, wings=(.15 + .5 * g, .15 + .5 * g), sq=-.05 * hump(t, 17.36, 17.6)))
    c.restore(); c.new_path(); disc(c); rgb(c, hx('#FFE7A8'), .85); c.set_line_width(7); c.stroke(); c.new_path(); disc(c); rgb(c, hx('#FFF7D8'), .22); c.set_line_width(24); c.stroke()


# ---------- acting
def hopping(t, H):                                                # H = (start, end, height) -> (height now, squash)
    h = q = 0.
    for a, b, k in H:
        if a <= t < b: u = (t - a) / (b - a); h = 4 * k * u * (1 - u); q = -.07 * abs(1 - 2 * u)
        elif b <= t < b + .4: q += .13 * math.exp(-10 * (t - b)) * math.cos(15 * (t - b))
        elif a - .12 <= t < a: q += .10 * hump(t, a - .16, a + .04)
    return h, min(.17, q)
def mixh(t, K):
    if t <= K[0][0]: return K[0][1]
    for (a, u), (b, v) in zip(K, K[1:]):
        if t < b: w = sm((t - a) / (b - a)); return tuple((lerp(p[0], q[0], w), lerp(p[1], q[1], w)) for p, q in zip(u, v))
    return K[-1][1]
def bang(t, T, f=5., d=6.): return sum(spring(t, x, f, d) for x in T if x <= t < x + 1.)
LAUGH = [(18.24 + .19 * i, 18.24 + .19 * (i + 1), 13) for i in range(2)]
JOY = [(19.62 + .46 * i, 19.62 + .46 * i + .36, h) for i, h in enumerate((62, 50, 44, 34))]

def cheeks(t):
    v = 0.
    for e, a, z in FE:
        q = round(t - e, 6); L = .62 if e > 23 or e < 0 else .30 if e not in (7.10,) else .14; v = max(v, z ** .6 * ss(q, -L, -.03) * (1 - ss(q, .10, .34)))
    v = max(v, .22 * (ss(t, 23.05, 23.2)) * (t > 23) * (1 if t < 24.2 else 0))
    if t < .5: v = max(v, .22 * (1 - ss(t, .2, .45)))
    return v
def opening(t): return max(ss(round(t - e, 6), -.03, .02) * (1 - ss(round(t - e, 6), .13, .30)) * z for e, a, z in FE)
def fear(t): return max(ss(t, 5.0, 5.15) * (1 - ss(t, 6.05, 6.25)), ss(t, 9.2, 9.35) * (1 - ss(t, 12.3, 12.45)))
def frog_leaf(t): return max(ss(t, 4.62, 4.95) - ss(t, 6.35, 6.72), ss(t, 9.02, 9.26) - ss(t, 12.42, 12.72))
def bird_leaf(t): return max(1 - ss(t, 13.28, 13.44), ss(t, 21.78, 22.02))

def frog_raw(t):
    A = {}; bw = bang(t, FB); fr = fear(t)
    x = kf(t, (0, 232), (.95, 232), (1.12, 188), (2.95, 190), (3.17, 252), (3.6, 248), (4.25, 244))
    if t >= 4.25: x = lerp(244, 176, cl((t - 4.25) / .62)) if t < 4.9 else kf(t, (4.9, 176), (6.2, 176), (6.62, 246), (7.85, 246), (7.97, 220), (8.15, 220), (8.29, 192), (9.0, 190), (9.2, 174), (12.3, 174), (12.56, 222), (13.0, 222), (13.5, 232), (14.4, 236), (14.56, 184), (14.95, 190), (15.25, 236), (15.9, 286), (18.2, 250), (18.21, 250), (21.6, 250), (22.5, 232), (24, 232))
    if t >= 16.2: x = kf(t, (21.5, 250), (22.3, 232))
    h, q = hopping(t, [(4.27, 4.87, 128), (6.38, 6.60, 24), (7.87, 7.99, 16), (8.17, 8.31, 16), (9.02, 9.2, 26), (14.42, 14.58, 16)] + LAUGH + [(b, e, k * .95) for b, e, k in JOY])
    A.update(x=x, y=1338 - h); inh = max(ss(round(t - e, 6), -.5 if e not in (7.10,) else -.12, -.05) * (1 - ss(round(t - e, 6), -.03, .10)) * z for e, _, z in FE)
    call = max(hump(round(t - e, 6), -.06, .34) * z for e, _, z in FE)
    q += .010 * cyc(t, 12) + .07 * bw - .035 * inh + .055 * call
    for b in (.95, 7.85, 8.15, 14.40): q += .06 * hump(t, b, b + .22)
    if t > 22.9: q += .016 * math.sin(2 * math.pi * 7 * (t - 22.95)) * (ss(t, 22.92, 23.) - ss(t, 23.2, 23.3))
    A['sq'] = max(-.16, min(.18, q)); A['x'] += 3.2 * trem(t) * fr
    A['cheek'] = cheeks(t); A['o'] = max(opening(t), .85 * kf(t, (4.25, 0), (4.33, 1), (4.75, .8), (4.92, 0)), .7 * kf(t, (14.4, 0), (14.46, 1), (14.8, 0))); A['flap'] = sum(math.exp(-4 * (t - b)) * math.sin(2 * math.pi * 7 * (t - b)) for b in FB if b <= t < b + .8)
    if .95 <= t < 1.5: A['cheek'] = max(A['cheek'], .62 * (1 - ss(t, 1.2, 1.48)) * ss(t, .95, .99))
    if 7.85 <= t < 8.75: A['cheek'] = max(A['cheek'], .55 * (1 - ss(t, 8.45, 8.7)) * ss(t, 7.85, 7.89))
    if 14.4 <= t < 14.9: A['cheek'] = max(A['cheek'], .5 * (1 - ss(t, 14.6, 14.85)) * ss(t, 14.4, 14.44))
    if 2.76 < t < 3.0: A['cheek'] = max(A['cheek'], .55 * hump(t, 2.72, 3.04))
    r = kf(t, (0, -.03), (.10, .05), (.35, .02), (.95, 0), (1.03, -.24), (1.22, -.10), (1.6, -.03), (2.1, -.03), (2.3, .05), (2.5, .02), (2.72, -.13), (2.95, -.12), (3.12, .10), (3.5, .06), (4.25, .02), (4.5, -.12), (4.9, .03), (6.2, 0), (6.35, .06), (6.7, .03), (7.0, .08), (7.8, .05), (7.93, -.22), (8.1, -.10), (8.23, -.24), (8.5, -.06), (9.2, .02), (12.4, .02), (12.6, .08), (13.2, .03), (14.38, .04), (14.5, -.22), (14.8, -.04), (15.2, .0), (15.75, .27), (16.1, .27))
    if t >= 16.2: r = kf(t, (18.2, 0), (18.7, -.05), (18.86, .10), (19.2, .02), (19.5, -.08), (21.3, 0), (21.9, .05), (22.5, .03), (22.9, 0), (23.2, .03), (23.75, -.07), (23.87, -.07), (24., -.03))
    if t >= 19.6 and t < 21.4: r += .07 * math.sin(2 * math.pi * (t - 19.62) / .92) * (1 - ss(t, 21.1, 21.4))
    A['rot'] = r
    A['crouch'] = max(fr * .92, .75 * (ss(t, 4.95, 5.1) - ss(t, 6.05, 6.35)), .35 * (ss(t, 15.4, 15.8) if t < 16.5 else 0), .30 * hump(t, 2.95, 3.6)) + .10 * hump(t, 23.0, 23.6)
    A['neck'] = max(kf(t, (6.45, 0), (6.75, .75), (7.35, .85), (7.8, .5), (7.9, 0)), kf(t, (23.4, 0), (23.86, .35), (24, .28), (24.3, .1), (24.6, 0)) if t > 20 else kf(t, (0, .28), (.3, .1), (.6, 0)), .3 * (ss(t, 18.6, 18.82) - ss(t, 19.0, 19.2)))
    A['yaw'] = kf(t, (0, .8), (1.0, .8), (1.15, .45), (2.0, .45), (2.35, .55), (2.75, .7), (3.1, .8), (4.25, .8), (4.45, .2), (5.1, .5), (6.2, .7), (6.6, .8), (7.85, .8), (8.0, .35), (8.7, .3), (8.95, .6), (9.3, .5), (12.3, .7), (12.6, .8), (14.4, .75), (14.55, .4), (14.9, .5), (15.1, .75), (16, .9), (18.2, .55), (18.7, .8), (19.3, .7), (19.6, .4), (21.3, .4), (21.6, .8), (22.4, .75), (22.65, .1), (23.1, .1), (23.35, .75), (23.6, .8), (24, .8))
    REST = ((-46, -12), (46, -12)); BEL = ((-60, -12), (66, -12)); SC = ((-112, -158), (116, -158)); FLY = ((-138, -196), (138, -196)); HOLD = ((-20, -76), (34, -76)); THR = ((-46, -12), (26, -84)); UP = ((-128, -214), (128, -214)); CV = ((4, -92), (56, -94)); LEAN = ((-40, -14), (84, -34)); BACK = ((-112, -44), (112, -44))
    K = [(0, BEL), (.3, BEL), (.55, REST), (.94, REST), (1.02, SC), (1.3, BACK), (1.65, REST), (2.05, REST), (2.25, THR), (2.5, THR), (2.75, REST), (3.0, REST), (3.15, LEAN), (3.7, LEAN), (3.9, REST), (4.26, REST), (4.38, FLY), (4.75, FLY), (4.95, HOLD), (6.2, HOLD), (6.5, REST), (6.72, BEL), (7.4, BEL), (7.84, REST), (7.92, SC), (8.45, SC), (8.8, REST), (9.0, REST), (9.2, HOLD), (12.35, HOLD), (12.56, BEL), (13.0, BEL), (13.3, REST), (14.38, REST), (14.48, SC), (14.75, BACK), (15.1, REST), (15.7, LEAN), (17, LEAN), (18.0, BEL), (18.6, BEL), (19.2, BEL), (19.45, BEL), (19.62, UP), (21.0, UP), (21.35, REST), (22.75, REST), (22.98, CV), (23.25, CV), (23.5, BEL), (24, BEL)]
    A['hands'] = mixh(t, K)
    if A['crouch'] > .1: A['hands'] = tuple((a, lerp(b, b * .72, A['crouch'])) for a, b in A['hands'])
    A['feet'] = (.8 * (h > 8), .8 * (h > 8))
    bl = [1.80, 2.62, 3.95, 5.62, 6.9 + .75, 8.6, 9.75, 10.9, 12.15, 13.1, 15.0, 19.25, 21.7, 22.55, 23.45]; op = blink(t, bl); op = min(op, 1 - .97 * hump(t, 1.66, 1.98) ** .5 if 1.66 < t < 1.98 else 1)
    A['open'] = op; e1 = ss(t, 5.98, 6.12) - ss(t, 6.22, 6.34); A['open2'] = (op * (1 - .86 * e1), op) if e1 > .01 else None            # one eye out first
    w = max(kf(t, (.95, 0), (1.03, 1), (2.0, .9), (2.4, .3), (3.1, .1), (4.2, .2), (4.27, 1), (5.9, .9), (6.7, .2), (7.8, .2), (7.88, 1), (8.8, .9), (12.3, .8), (12.7, .2), (13.25, .2), (13.4, .7), (14.3, .5), (14.42, 1), (15.0, .6), (15.6, .5), (16.2, 0)), 0.)
    A['big'] = 1 + .30 * w; A['brow'] = max(w, .55 * (ss(t, 19.5, 19.6) - ss(t, 21.3, 21.5)), .5 * hump(t, 2.6, 3.1)); A['ba'] = .55 * w * (1 if t < 15 else .4)
    if t > 23.5 or t < .5: A['brow'] = max(A['brow'], .35 * (ss(t, 23.5, 23.8) if t > 12 else 1 - ss(t, .2, .45)))
    A['smile'] = kf(t, (0, .8), (.6, .75), (.95, .3), (1.05, -.75), (2.2, -.4), (2.7, .1), (3.1, .4), (4.2, .1), (4.28, -.8), (6.2, -.5), (6.6, .3), (7.7, .3), (7.88, -.8), (9.3, -.75), (12.4, -.5), (12.7, .2), (13.4, -.2), (14.35, .1), (14.45, -.8), (15.0, -.2), (16.1, .2), (18.2, 1), (24, .9))
    A['wav'] = .28 * fr * trem(t + .03) + .12 * (ss(t, 1.05, 1.2) - ss(t, 2.0, 2.2))
    A['grin'] = kf(t, (18.19, 0), (18.2, .95), (18.55, .9), (18.68, 0), (19.45, 0), (19.55, 1), (21.2, .95), (21.6, .4), (22.6, .3), (22.95, .5), (23.2, .4), (23.35, 0))
    A['happy'] = 1. if 18.2 <= t < 18.58 or any(a + .02 < t < b + .06 for a, b, _ in JOY[1:]) or 22.96 < t < 23.24 else 0.
    A['look'] = mixh(t, [(0, ((.9, .15),)), (.9, ((.9, .1),)), (1.02, ((.8, .1),)), (2.06, ((.8, .1),)), (2.2, ((.35, 1.),)), (2.46, ((.35, 1.),)), (2.56, ((.95, .2),)), (4.2, ((.95, .2),)), (4.4, ((.5, .6),)), (4.95, ((.8, .2),)), (7.8, ((.95, .1),)), (8.0, ((.6, .1),)), (8.38, ((0, 0),)), (8.75, ((0, 0),)), (8.92, ((.95, .1),)), (12.3, ((.9, .1),)), (14.4, ((1, .1),)), (15.1, ((1., .05),)), (15.5, ((1, .4),)), (16.2, ((1, .6),)), (18.2, ((1, 0),)), (19.1, ((1, 0),)), (19.45, ((.95, -.4),)), (19.6, ((.9, -.8),)), (20.2, ((.9, -.8),)), (20.6, ((1, .0),)), (22.45, ((1, .0),)), (22.6, ((0, 0),)), (23.3, ((0, 0),)), (23.45, ((.9, .15),)), (24, ((.9, .15),))])[0]
    return A

def bird_raw(t):
    A = {}; fr = 1 - ss(t, 12.62, 12.85) if t < 13 else 0.; R = RM
    hid = BX0 + 78 if not SPEC else BX0 + 74
    x = kf(t, (12.6, hid), (12.95, hid - 14), (13.28, hid - 14), (13.46, hid + 26), (13.62, hid + 22), (14.45, hid + 20), (14.75, BX0 + 20), (15.25, BX0 - 6), (15.85, BX0 - 62), (17, BX0 - 62)) if t < 17 else kf(t, (18, BX0), (21.75, BX0), (22.0, hid))
    h, q = hopping(t, [(13.30, 13.46, 22), (14.52, 14.74, 30), (21.78, 22.0, 24)] + [(a + .05, b + .05, k * .9) for a, b, k in LAUGH] + [(a + .07, b + .07, k) for a, b, k in JOY])
    A.update(x=x + 3.2 * trem(t) * fr, y=1340 - h); st = ss(t, 13.34, 13.46) - ss(t, 14.46, 14.62)
    call = max(hump(round(t - e, 6), -.05, .26) for e, _, _ in BE); inh = max(ss(t, e - .24, e - .04) * (1 - ss(t, e - .02, e + .08)) for e, _, _ in BE)
    q += .010 * cyc(t, 14, .3) + .07 * bang(t, BB) + .05 * call - .05 * inh + .08 * hump(t, 13.44, 13.66)
    A['sq'] = max(-.14, min(.17, q)); A['sit'] = st; A['crouch'] = max(.95 * (1 - ss(t, 12.7, 12.95)) if t < 13.3 else 0, 1.15 * st, .50 * (ss(t, 15.4, 15.8) if t < 17 else 0), .95 * ss(t, 21.85, 22.05))
    A['roll'] = kf(t, (13.28, 0), (13.42, .42), (13.62, .26), (13.74, .16), (13.9, .22), (14.4, .20), (14.62, 0), (15.2, 0), (15.34, .06), (15.8, -.30), (16.05, -.30)) if t < 17 else .06 * math.sin(2 * math.pi * (t - 19.7) / .92) * (ss(t, 19.7, 19.8) - ss(t, 21.2, 21.4))
    A['yaw'] = kf(t, (10, -.75), (14.9, -.75), (15.2, -.8), (15.8, -.95), (16.1, -.95), (18.2, -.6), (18.7, -.8), (19.6, -.5), (21.3, -.5), (21.45, -.35), (21.8, -.4)); A['tside'] = 1
    A['tuft'] = kf(t, (13.28, 0.), (13.36, .5), (13.6, .0), (14.5, .1), (15.2, .45), (16, .5), (18.2, 1.), (24, 1.)); A['twob'] = bang(t, BB + [18.3, 19.7, 20.2, 20.6, 21.1], 3.5, 6) + .25 * trem(t) * fr
    A['o'] = max(call, .75 * hump(t, 13.30, 13.62), .9 * (kf(t, (18.2, 1), (18.5, .8), (18.62, 0), (19.45, 0), (19.6, 1), (21.2, .8), (21.4, .3), (21.8, .3)) if t > 18 else 0))
    A['smile'] = kf(t, (18.19, 0), (18.2, 1)); A['happy'] = 1. if 18.2 <= t < 18.58 or any(a + .09 < t < b + .13 for a, b, _ in JOY[1:]) else 0.
    w = kf(t, (12.6, .95), (12.9, .8), (13.28, 1.), (14.2, .95), (15., .6), (16.1, .4), (17, 0)); A['big'] = 1 + .34 * w; A['brow'] = max(.9 * w * (t < 14.9), .4 * (t > 18)); A['ba'] = .7 * w
    op = blink(t, (10.9, 12.15, 13.12, 14.12, 15.02, 19.25, 21.2)); wk = ss(t, 21.44, 21.52) - ss(t, 21.72, 21.8); A['open'] = op; A['open2'] = (op * (1 - wk), op) if wk > .01 else None
    k = fr; fl = .30 * abs(math.sin(2 * math.pi * 4 * t)) * (ss(t, 13.3, 13.36) - ss(t, 14.55, 14.7)); up = (ss(t, 19.55, 19.65) - ss(t, 21.2, 21.4)) * (.75 + .2 * math.sin(2 * math.pi * 4.35 * t)); lg = .22 * abs(math.sin(2 * math.pi * 5.2 * t)) * (ss(t, 18.1, 18.2) - ss(t, 18.58, 18.7))
    A['wings'] = (max(.62 * k + .04 * trem(t) * k, fl + .5 * (ss(t, 13.3, 13.36) - ss(t, 13.7, 14.0)), up, lg, .62 * ss(t, 21.9, 22.05)),) * 2
    A['look'] = mixh(t, [(12.6, ((-.95, .1),)), (13.3, ((-1, .1),)), (15.2, ((-1, .1),)), (15.5, ((-1, .3),)), (18.2, ((-1, 0),)), (19.1, ((-1, 0),)), (19.5, ((-.9, -.8),)), (20.2, ((-.9, -.8),)), (20.6, ((-1, 0),)), (21.25, ((-1, 0),)), (21.4, ((-.1, .05),)), (21.8, ((-.1, .05),)), (21.95, ((-1, 0),))])[0]
    A['wag'] = trem(t) * .7 * k + .8 * cyc(t, 60) * (t > 18); A['feet'] = (.6 * (h > 6), .6 * (h > 6)); A['lx'] = -20 * ss(t, 15.4, 15.8) if t < 17 else 0.
    if 15.3 < t < 15.85: w = math.sin(2 * math.pi * (t - 15.3) / .275); A['feet'] = (.55 * max(0, w), .55 * max(0, -w))      # little steps up to the log
    return A

SMOOTH = ('hands', 'grin', 'smile', 'brow', 'ba', 'big', 'yaw', 'crouch', 'neck', 'tuft', 'wings', 'sit', 'feet', 'lx', 'look', 'o', 'cheek')
CUTS = (16.0, 18.2)
def smooth(fn, t):                               # limbs and faces averaged over +-0.04 s, never across a hard cut
    A = dict(fn(t)); S = [A]
    for d in (-.04, -.02, .02, .04):
        if not any((t < q - 1e-6) != (t + d < q - 1e-6) for q in CUTS): S.append(fn(round(t + d, 6) % DUR))
    n = len(S)
    for k in SMOOTH:
        if k in A:
            v = [q[k] for q in S]; f = lambda v: round(sum(v) / n, 7) if not isinstance(v[0], (tuple, list)) else tuple(f(z) for z in zip(*v)); A[k] = f(v)
    return A


# ---------- camera and frame
def cam(t): return math.exp(round(ss(t, 10.6, 11.8) - ss(t, 21.7, 22.9), 9) * math.log(SW))
def petals(c, t):
    u = t - 19.5
    if not 0 <= u < 2.0: return
    r = np.random.default_rng(21); y0 = AY - RAD - 34
    for i in range(54):
        k = 'fb'[i % 2]; a = r.uniform(-1.0, 1.0); v = r.uniform(700, 1650) * (1 - .25 * abs(a)); w = r.uniform(-5, 5); q = r.uniform(16, 27); ph = r.uniform(0, 6.28); z = r.uniform(1.65, 1.95); e = (1 - math.exp(-2.6 * u)) / 2.6
        x = KX + v * math.sin(a) * e * 1.05 + 26 * math.sin(3.2 * u + ph) * cl(u); y = y0 - v * math.cos(a) * e * .80 + 105 * u * u; al = cl((z - u) / .4)
        if al <= 0: continue
        c.save(); c.translate(x, y); c.rotate(w * u + ph); c.scale(1, .55 + .45 * abs(math.sin(4 * u + ph))); q *= min(1, .4 + u * 5)
        if k == 'f': c.new_path(); ell(c, 0, 0, q * .85, q * .85); rgb(c, RC['f'][0], al); c.set_line_width(q * .55); c.stroke()
        else: p = lambda c: spl(c, [(0, q * 1.15), (-q * .8, 0), (-q * .45, -q), (0, -q * .72), (q * .45, -q), (q * .8, 0)]); fill(c, p, mix(RC['b'][0], WHITE, .12), al); line(c, [(0, q * .7), (0, -q * .2)], WHITE, 2.4, .6 * al)
        c.restore()
    if u < .5:
        g = 1 - (1 - u / .5) ** 2.2; al = 1 - ss(u, .18, .5)
        for k, r_, dy in (('f', 70, 0), ('b', 52, -34)): c.save(); c.translate(KX, y0 - 190 * g + dy); c.scale(1, .55); vring(c, k, 0, 0, r_ + 190 * g, 1., al, 20); c.restore()
def drops(c, t, t0, x, y, n, seed, sp, col=None):               # little leaves blown off by a giant voice
    u = t - t0
    if not 0 <= u < 1.0: return
    r = np.random.default_rng(seed); d = -1 if x < KX else 1
    for i in range(n):
        a = r.uniform(-.5, .75); v = sp * r.uniform(.5, 1.15); e = (1 - math.exp(-3 * u)) / 3; px = x + d * v * math.cos(a) * e; py = y - r.uniform(-60, 90) - v * math.sin(a) * e + 190 * u * u; q = r.uniform(9, 14) * cl((1 - u) / .35); an = r.uniform(0, 6) + r.uniform(-9, 9) * u
        c.save(); c.translate(px, py); c.rotate(an); p = lambda c: (c.new_sub_path(), c.move_to(-q * 1.3, 0), c.curve_to(-q * .4, -q * .9, q * .6, -q * .8, q * 1.3, 0), c.curve_to(q * .6, q * .8, -q * .4, q * .9, -q * 1.3, 0), c.close_path()); fill(c, p, hx(('#8DBB5A', '#D7A94A', '#6FA24F', '#E0C46A')[i % 4])); line(c, [(-q, 0), (q, 0)], WHITE, 1.4, .4); c.restore()
def motes(c, t):                                 # drifting light spots, whole cycles per loop
    r = np.random.default_rng(31)
    for i in range(26): n = int(r.integers(1, 3)); x, y, q, p = r.uniform(20, 1060), r.uniform(420, 1300), r.uniform(4, 11), r.uniform(0, 1); soft(c, x + 40 * cyc(t, n, p), y + 26 * cyc(t, n + 1, p * .7), q * 1.8, q * 1.8, hx('#FFF6C8'), .30 + .25 * cyc(t, 3 + n, p))
def frame(t):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s)
    if 16.0 - 1e-6 <= t < 18.2 - 1e-6: shot7(c, t)
    else:
        z = cam(t); sh = sum(6 * math.exp(-8 * (t - b)) * math.cos(2 * math.pi * 6 * (t - b)) for b in FB + BB if b <= t < b + .8); zb = z ** .62
        def view(z): c.identity_matrix(); c.translate(0, round(sh, 4)); c.translate(FX0, FY0); c.scale(z, z); c.translate(-FX0, -FY0)
        view(zb); c.set_source_surface(C['back'], BX, BY); c.paint(); view(z); c.set_source_surface(C['mead'], BX, BY); c.paint()
        gust = sum(ring(t, b, 2.6, 3.2) for b in FB if b <= t < b + 1.6); gb = sum(ring(t, b, 2.6, 3.2) for b in BB if b <= t < b + 1.6)
        for x, y, q, ph in ((610, 1206, .92, .1), (880, 1202, .8, .4), (1085, 1206, .86, .7)): fern(c, x, y, q, t, ph, hx('#8DB35F'))
        if z < .999: fern(c, 1560, 1262, .8, t, .2, hx('#9ABB66')); 
        F = smooth(frog_raw, t); wide = z < .9995
        shadow(c, KX, GY + 2, (RM - LM) / 2 + 66, 24, .85); lh = frog_leaf(t); fr = fear(t); L = lambda: leaf(c, 80, GY + 2, 1, lh, trem(t) * fr, cyc(t, 6) - 2.6 * gust, 46 * 0)
        shadow(c, F['x'], GY + 4, 116 - .3 * min(130, 1338 - F['y']), 15, .75 * cl(1.15 - (1338 - F['y']) / 170))
        if lh < .34: L()
        the_log(c, t); c.save(); c.rectangle(BX, BY, BW, GY + 14 - BY); c.clip(); giant_rings(c, t); c.restore()      # behind the actors, so faces stay readable
        for b, x in ((4.87, 176), (8.0, 222), (8.31, 184), (9.2, 174), (1.0, 230)): puff(c, t, b, x, GY + 6, 88, 7, hx('#FFF6DA'), .45, .4, b)
        if wide: [puff(c, t, b, x, GY + 6, 84, 7, hx('#FFF6DA'), .45, .4, b) for b, x in ((13.47, BX0 + 104), (22.0, BX0 + 78))]
        B = None
        if wide:
            B = smooth(bird_raw, t); bl = bird_leaf(t); btr = trem(t) * ((1 - ss(t, 12.7, 13.)) if t < 13.3 else .35 * ss(t, 22.05, 22.2)); LB = lambda: leaf(c, BX0 + (164 if not SPEC else 150), GY + 2, -1, bl, btr, cyc(t, 6, .3) - 2.6 * gb)
            shadow(c, B['x'], GY + 5, 86 * BSC, 13, .7 * cl(1.15 - (1340 - B['y']) / 170))
            if bl < .34: LB()
            bird(c, B)
            if bl >= .34: LB()
        frog(c, F)
        if lh >= .34: L()
        c.save(); c.rectangle(BX, BY, BW, GY + 14 - BY); c.clip(); small_rings(c, t); c.restore(); petals(c, t)
        for i, b in enumerate(FB): drops(c, t, b, LM - 60, AY + 20, 11 if i != 3 else 6, 40 + i, 900)
        if wide: [drops(c, t, b, RM + 60, AY + 20, 10, 50, 800) for b in BB]
        for x, q, ph in ((36, 1.15, 0), (78, 1.3, .2), (388, 1.0, .3), (462, 1.25, .5), (548, .95, .1), (655, 1.2, .6), (742, 1.0, .8), (850, 1.25, .35), (946, 1.05, .15), (1030, 1.2, .55), (1120, 1.0, .9), (1192, 1.25, .05), (BX0 + 160, 1.25, .45), (BX0 + 200, 1.05, .75)): tuft(c, x, GY + 14, q, hx('#7FAE4F'), 1, 2.4 * cyc(t, 8, ph) - 5 * (gust if x < 700 else gb)); tuft(c, x + 11, GY + 17, q * .8, hx('#A9CC6C'), 1, 2.4 * cyc(t, 8, ph + .06) - 5 * (gust if x < 700 else gb))
        c.identity_matrix(); motes(c, t)
        g = cairo.LinearGradient(0, 1500, 0, 1920); g.add_color_stop_rgba(0, .10, .22, .12, 0); g.add_color_stop_rgba(1, .10, .22, .12, .34); c.set_source(g); c.rectangle(0, 1500, W, 420); c.fill()
    c.identity_matrix(); bell_icon(c, t, 8.75, 10.4, 130, 2); like_icon(c, t, 19.9, 21.6); bell_icon(c, t, 21.9, 23.3, 110, 1)
    s.flush(); a = np.ndarray((H, s.get_stride() // 4, 4), np.uint8, s.get_data()); return a[:, :W, 2::-1].copy()


if __name__ == '__main__' and sys.argv[1] == 'chars':
    os.makedirs(D, exist_ok=True); s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1800, 1250); c = cairo.Context(s); c.set_source_rgb(.93, .92, .74); c.paint(); c.scale(1.35, 1.35)
    R0 = ((-46, -12), (46, -12)); q = dict(yaw=.75, hands=R0, look=(.8, .1))
    for i, a in enumerate((dict(smile=.8), dict(cheek=1, o=1, brow=.35, hands=((-60, -12), (66, -12))), dict(big=1.3, brow=1, ba=.5, smile=-.8, hands=((-124, -150), (124, -150))), dict(happy=1, grin=1, yaw=.3, brow=.5, hands=((-128, -214), (128, -214))))): frog(c, dict(q, x=170 + 320 * i, y=330, **a))
    frog(c, dict(q, x=170, y=640, crouch=.92, big=1.3, brow=1, ba=.5, smile=-.7, hands=((-20, -58), (34, -58)))); leaf(c, 74, 640, 1, 1)
    leaf(c, 420, 640, 1, 0)
    globals()['BSC'] = 1.35
    for i, a in enumerate((dict(tuft=.5), dict(tuft=0, big=1.34, brow=.9, ba=.7, wings=(.6, .6)), dict(tuft=1, o=1, smile=1, happy=1, wings=(.8, .8)), dict(tuft=1, smile=1, open2=(0, 1), o=.3))): bird(c, dict(dict(x=640 + 220 * i, y=640, yaw=-.7, look=(-.8, .1)), **a))
    bird(c, dict(x=170, y=890, yaw=-.75, sit=1, crouch=1.1, roll=.3, big=1.3, o=1, tuft=0)); bird(c, dict(x=480, y=890, yaw=-.75, roll=-2.5, crouch=.5, tuft=.5)); bird(c, dict(x=760, y=890, crouch=.95, big=1.34, brow=.9, ba=.7, wings=(.6, .6), tuft=0, look=(-1, 0))); leaf(c, 854, 890, -1, 1)
    s.write_to_png(D + 'chars.png'); sys.exit()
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
    for ch in (0, 1): a = np.fft.irfft(np.fft.rfft(r.standard_normal(n)) / (1 + (f / 650) ** 2) / (1 + (180 / f) ** 2), n); a /= a.std(); t = np.arange(n) / SR; dry[ch] += a * .0045 * (1 + .4 * np.sin(2 * np.pi * (2 * t / DUR + .25 * ch)))
    for at, k, pan in ((2.1, 98, .7), (5.75, 100, .6), (9.9, 97, .7), (15.2, 100, -.7), (21.4, 98, -.6)):
        for j in range(3): put(sweep(lambda u: m(k) * (1 + .13 * np.sin(np.pi * u)), .07, 0, .02, .03), at + .13 * j, pan, .012, 1.6)
    # ---- voices
    def krr(L, f, g=26., vib=.10):            # soft croak: a purring tone, pulses per second = g
        x = ax(L); fr = f * (1 + vib * np.sin(np.pi * x / L)); ph = 2 * np.pi * np.cumsum(fr) / SR; am = (.5 + .5 * np.sin(2 * np.pi * g * x - 1.5)) ** 1.6; am = .16 + .84 * am
        return sum(a * np.sin(h * ph) for h, a in ((1, 1), (2, .62), (3, .38), (4, .16), (5, .08))) * am * ed(x, L, .015, .06) * .6
    def pip(L, f, up=.35): x = ax(L); ph = 2 * np.pi * np.cumsum(f * (1 + up * np.sin(np.pi * np.minimum(1, x / L * 1.15)))) / SR; return (np.sin(ph) + .22 * np.sin(2 * ph) + .06 * np.sin(3 * ph)) * ed(x, L, .008, .05)
    def bwoom(f0, L=1.05, violet=True):       # round tuba-like note, 30 ms attack, with a 200-400 Hz body for phone speakers
        x = ax(L); fr = f0 * (1 + .10 * np.exp(-x * 14) - .05 * np.clip(x / L, 0, 1)) * (1 + .010 * np.sin(2 * np.pi * 5.2 * x) * np.clip(x / .3, 0, 1)); ph = 2 * np.pi * np.cumsum(fr) / SR
        y = sum(a * np.sin(h * ph + .3 * h) * np.exp(-x * d) for h, a, d in ((1, 1, 2.6), (2, .85, 2.9), (3, .75, 3.4), (4, .55, 4.2), (5, .30, 5.4), (6, .17, 7), (7, .08, 9)))
        y += .22 * filt(r.standard_normal(len(x)), 180, 700) * np.exp(-x * 12) + (.18 * np.sin(8 * ph) * np.exp(-x * 9) if violet else 0); return y * np.clip(x / .030, 0, 1) ** 1.5 * np.clip((L - x) / .25, 0, 1) * .42
    def rumble(a, x0, x1, T, g=.30):          # hollow noise that follows log_bulge: same times, same direction
        L = T + .16; x = ax(L); u = np.clip(x / T, 0, 1); y = filt(r.standard_normal(len(x)), 110, 420) ; y /= np.abs(y).max(); y = y * (.6 + .4 * np.sin(2 * np.pi * 17 * x)) + .35 * np.sin(2 * np.pi * np.cumsum(150 + 90 * u) / SR); y *= np.sin(np.pi * np.clip(x / L, 0, 1)) ** .7
        pn = lerp(x0, x1, .5); k = 8; m_ = len(y) // k
        for j in range(k): w = np.interp(np.arange(len(y)), [(j - .5) * m_, (j + .5) * m_, (j + 1.5) * m_], [0, 1, 0]) if 0 < j < k - 1 else np.interp(np.arange(len(y)), [(j - .5) * m_, (j + .5) * m_, (j + 1.5) * m_], [1 if j == 0 else 0, 1, 1 if j == k - 1 else 0]); put(y * w, a, lerp(x0, x1, j / (k - 1)), g, .5)
    for e, a, z in FE:
        if e < 0: continue                    # the call at 23.90 wraps onto the start
        put(krr(.30 if z == 1 else .20, 262 if z == 1 else 330), e, -.4 if e < 12 or e > 23 else -.55, .36 * z)
        if a in (12.80, 19.00): continue
        b = a % DUR; rumble(b, -.2, .8, .34); rumble(b + .53, .8, -.2, .34, .34)
    rumble(12.8, -.6, .6, .5); rumble(13.9, .6, -.6, .5); rumble(19.0, -.6, 0, .5, .24); rumble(19.0, .6, 0, .5, .24)
    for e, a, z in BE: put(pip(.17, 1046 if e > 18 else 1250), e, .55, .20)
    for T in FB: put(bwoom(98 if T != 8.15 else 110, .95 if T != 7.85 else .5), T, -.25, .98 if T not in (7.85, 8.15) else .86, .25)
    for T in BB: put(bwoom(82.4, .95, False), T, .3, .95, .25)
    for T in FB + BB: put(noise(.55, 1500, 6000) * np.exp(-ax(.55) * 7) * np.minimum(ax(.55) / .05, 1), T + .03, -.4 if T != 13.30 else .4, .055)        # leaves
    # 1-2 slide back, blink, questioning krr with the mouth shut
    put(noise(.22, 300, 2000) * np.sin(np.pi * ax(.22) / .22), .98, -.4, .10); put(wood(1250, .07, 80), 1.80, -.3, .17); put(wood(1250, .06, 90), 2.62, -.3, .05)
    x = ax(.26); put(krr(.26, 300, 24, .28), 2.78, -.35, .17)
    put(pluck(60, .7, .5), 2.16, -.2, .10); put(pluck(63, .8, .5), 2.50, -.2, .10)
    # 3 boing, landing, rustle
    def boing(L=.62): x = ax(L); return np.sin(2 * np.pi * np.cumsum((210 + 330 * (x / L) ** .8) * (1 + .16 * np.exp(-x * 4) * np.sin(2 * np.pi * 13 * x))) / SR) * np.exp(-x * 2.6) * ed(x, L, .008, .12)
    put(boing(), 4.29, -.35, .28); put(flump(), 4.87, -.45, .34)
    def shaker(a, b, hi, g, pan):             # leaf shiver on the shared 7.5 Hz rhythm
        k0 = int(math.ceil(a * 15)); 
        for k in range(k0, int(b * 15)): q = min(1, (k / 15 - a) / .15 + .3, (b - k / 15) / .2 + .2); put(noise(.055, 2600 * hi, 7500 * hi) * np.exp(-ax(.055) * 60) * np.minimum(ax(.055) / .006, 1), k / 15, pan, g * q * (1 if k % 2 else .62), .2)
    shaker(5.02, 6.2, 1., .13, -.45); shaker(9.25, 12.35, 1., .11, -.5); shaker(11.0, 12.8, 1.65, .10, .6)
    put(noise(.3, 900, 4500) * np.sin(np.pi * ax(.3) / .3) ** 2, 4.66, -.5, .09); put(noise(.3, 900, 4500) * np.sin(np.pi * ax(.3) / .3) ** 2, 6.38, -.5, .07); put(noise(.3, 900, 4500) * np.sin(np.pi * ax(.3) / .3) ** 2, 9.03, -.5, .09); put(flump(.2), 6.60, -.4, .12)
    # 3-4 tiptoe music: soft low plucks, stops before the reveal
    for i, k in enumerate((48, 55, 51, 55, 48, 55, 51, 54)): put(pluck(k, .5, .7), 5.3 + .30 * i, .1 * (-1) ** i, .17, .6) if 5.3 + .30 * i < 6.75 else None
    for i, k in enumerate((60, 63, 66)): put(pluck(k, .5, .6), 3.56 + .20 * i, .1, .10, .6)
    put(flump(.2), 8.0, -.4, .20); put(flump(.2), 8.31, -.5, .20)
    for i in range(5): put(wood(700 + 60 * (i % 2), .06, 80), 8.86 + .07 * i, -.35 - .03 * i, .11)
    put(bell(84), 9.12, 0, .13, 1.); put(bell(91), 9.13, 0, .045, 1.)
    for i, k in enumerate((48, 51, 55, 51, 48)): put(pluck(k, .6, .7), 9.35 + .30 * i, .1 * (-1) ** i, .17 - .015 * i, .6)
    # 5 the reveal: thin air, a slow rising line, chime
    for i, k in enumerate((67, 71, 74)): put(pluck(k, 1.2, .4), 10.75 + .30 * i, -.3 + .3 * i, .10, 1.)
    for i, k in enumerate((79, 84, 88)): put(bell(k, 2.2), 11.80 + .06 * i, .5, .13, 1.)
    # 6 tumble, blinks, a silent beat, two little steps
    put(flump(.3), 13.46, .5, .30); put(sweep(lambda u: 900 - 380 * u, .16), 13.32, .5, .07)
    put(flump(.2), 14.58, -.5, .20); put(flump(.2), 14.74, .5, .10); put(wood(1250, .07, 80), 15.0, -.4, .13); put(wood(1700, .07, 80), 15.06, .4, .11)
    for i, (a, p_) in enumerate(((15.42, -.3), (15.50, .3), (15.64, -.25), (15.72, .25))): put(wood(520 + 170 * (i % 2), .07, 70), a, p_, .10)
    # 7 inside the log: breath, blink ticks, two warm notes
    x = ax(2.1); put(noise(2.1, 120, 520) * np.sin(np.pi * x / 2.1) ** .7 * (.6 + .4 * np.sin(2 * np.pi * x / 1.1)), 16.03, 0, .075, 1.); put(sweep(lambda u: 520 + 260 * u, .22, 0, .04, .1), 16.20, .1, .05, 1.)
    put(wood(1700, .07, 80), 16.84, 0, .19, .9); put(wood(1700, .07, 80), 17.06, 0, .17, .9); put(sweep(lambda u: 420 + 700 * u, .13), 17.36, 0, .09)
    for a, k in ((17.45, 76), (17.72, 81)): put(bell(k, 2.), a, 0, .22, 1.); put(marimba(k - 12, 1.), a, 0, .24, .8)
    # 8 giggles, one chord, pop and sparkle, marimba
    for i in range(3): put(krr(.10, 330 + 30 * (i % 2), 30), 18.22 + .13 * i, -.5, .20); put(pip(.075, 1050 + 160 * (i % 2)), 18.29 + .13 * i, .5, .10)
    put(krr(.16, 262), 19.02, -.4, .0); x = ax(.5)
    put(wood(420, .16, 26), 19.50, 0, .5); put(sweep(lambda u: 300 + 900 * u, .12, 0, .004, .05), 19.50, 0, .22); put(thump(150, 70, .3, 14), 19.5, 0, .4)
    for i, k in enumerate((84, 88, 91, 96, 93, 100, 96, 91)): put(bell(k, 1.3), 19.56 + .085 * i, .5 * (-1) ** i, .075 * (1 - .06 * i), 1.)
    S_ = .23; MEL = (72, 76, 79, 76, 81, 79, 76, 74, 72, 76, 79, 84); BASS = (48, 55, 53, 55, 48, 55)
    for i in range(10): a = 19.62 + S_ * i; put(marimba(MEL[i]), a, .2, .30, .5)
    for i in range(5): a = 19.62 + 2 * S_ * i; put(marimba(BASS[i]), a, -.2, .34, .4); put(thump(120, 56, .25, 15), a, 0, .22, .1)
    for i, (a, b, _) in enumerate(JOY): put(flump(.18), b, -.5, .13); put(flump(.16), b + .07, .5, .10); put(krr(.09, 350, 30), a + .05, -.5, .10); put(pip(.07, 1200), a + .16, .5, .06)
    put(sweep(lambda u: 520 + 640 * u, .09, 0, .005, .04), 20.47, 0, .12)       # like: one pop
    # 9 thins out: wink, duck, whoosh of the camera, second bell
    put(bell(88, 1.2), 21.50, .5, .08, 1.); put(noise(.25, 1200, 5000) * np.sin(np.pi * ax(.25) / .25) ** 2, 21.84, .6, .07); put(flump(.18), 22.0, .6, .12)
    for a, k, g in ((21.92, 72, .24), (22.15, 67, .18), (22.38, 64, .15), (22.61, 60, .13)): put(marimba(k, .9), a, .1, g, .7)
    put(bell(84), 22.26, 0, .10, 1.); put(bell(91), 22.27, 0, .035, 1.)
    for i in range(26): a = 22.92 + .036 * i; q = i / 25; put(noise(.05, 300, 3500) * np.exp(-ax(.05) * 85) + .5 * thump(230, 170, .05, 60), a, .06 * (-1) ** i, .04 + .10 * q ** 1.4)
    # 10 giggle, long breath in, rubber stretch
    for i in range(3): put(krr(.09, 340 + 35 * (i % 2), 30), 22.97 + .10 * i, -.4, .15)
    x = ax(.58); put(noise(.58, 700, 3800) * (x / .58) ** 1.2 * np.clip((.58 - x) / .04, 0, 1), 23.28, -.4, .13); x = ax(.5); y = np.sin(2 * np.pi * np.cumsum((260 + 420 * (x / .5) ** 1.4) * (1 + .05 * np.sin(2 * np.pi * 19 * x))) / SR); put((y + .3 * np.sign(y) * y ** 2) * np.sin(np.pi * x / .5) ** .6, 23.38, -.35, .075)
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
    if mode == 'still':                                          # full frames plus a sheet at phone width (360 px)
        L = [float(a) for a in sys.argv[2:]]; ims = [frame(a) for a in L]
        for a, im in zip(L, ims): cv2.imwrite(D + 's_%05.2f.png' % a, im[..., ::-1])
        print('s/frame', (time.time() - T0) / len(L)); q = [cv2.resize(im, (360, 640), interpolation=cv2.INTER_AREA) for im in ims]; q += [q[0] * 0] * (-len(q) % 5 if len(q) > 5 else 0); m = min(5, len(q))
        cv2.imwrite(D + 'stills.png', np.vstack([np.hstack(q[i:i + m]) for i in range(0, len(q), m)])[..., ::-1])
    if mode == 'seq':                                            # seq T0 T1 STEP [x0 y0 x1 y1]: cropped strip for checking motion
        a, b, st = map(float, sys.argv[2:5]); x0, y0, x1, y1 = map(int, sys.argv[5:9]) if len(sys.argv) > 8 else (0, 700, 1080, 1420); q = [cv2.resize(frame(round(v, 5))[y0:y1, x0:x1], None, fx=390 / (x1 - x0), fy=390 / (x1 - x0), interpolation=cv2.INTER_AREA) for v in np.arange(a, b, st)]; q += [q[0] * 0] * (-len(q) % 5)
        cv2.imwrite(D + 'seq.png', np.vstack([np.hstack(q[i:i + 5]) for i in range(0, len(q), 5)])[..., ::-1])
    if mode == 'loop':
        a, b, p, z = fr(0), fr(N), fr(N - 1), fr(1); print('frame 720 == frame 0:', bool((a == b).all()), 'max diff', int(np.abs(a.astype(int) - b).max()))
        d = lambda x, y: round(float(np.abs(x.astype(int) - y).mean()), 3); print('mean abs difference 718-719, 719-0, 0-1, 1-2:', d(fr(N - 2), p), d(p, a), d(a, z), d(z, fr(2)))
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
