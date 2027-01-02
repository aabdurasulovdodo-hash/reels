# -*- coding: utf-8 -*-
"""Ajabo Short: Shamol va Quyosh / Wind and Sun (18 s, wordless loop).
usage: PYTHONPATH=/tmp/py python3 render.py audio | video | still T [T..] | seq T0 T1 STEP [x0 y0 x1 y1] | loop      (audio first, then video)
Every pose is a pure function of t. wind(t) moves grass, wool, flower, cape and leaves; heat(t) moves colour, wilting and sweat.
The cape is ONE grid of points P[u][v] (u: collar -> hem, v: back edge -> front edge); its shapes are blended, so it is never doubled."""
import sys, os, math, subprocess
import numpy as np, cairo, cv2

W, H, FPS, DUR = 1080, 1920, 30, 18.0
N = 540
D = '/tmp/mont/'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '2027-01-07_shamol_quyosh.mp4')
GY = 1330
PAD = 52                                     # overscan of cached layers (camera)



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


def surf(f):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W + 2 * PAD, H + 2 * PAD); c = cairo.Context(s); c.translate(PAD, PAD); f(c); s.flush(); return s
def blur(s, sg):
    a = np.ndarray((s.get_height(), s.get_stride() // 4, 4), np.uint8, s.get_data()); a[:] = cv2.GaussianBlur(a, (0, 0), sg); s.mark_dirty(); return s
def lingrad(y0, y1, *S):
    g = cairo.LinearGradient(0, y0, 0, y1)
    for o, col in S: g.add_color_stop_rgb(o, *hx(col))
    return g
def tree(c, x, y, r, col, a=1.):
    fill(c, lambda c: spl(c, [(x - r * .13, y), (x - r * .09, y - r), (x + r * .09, y - r), (x + r * .13, y)]), hx('#9A7355'), a); p = lambda c: spl(c, [(x - r * .75, y - r * .7), (x - r * .72, y - r * 1.4), (x, y - r * 2), (x + r * .72, y - r * 1.4), (x + r * .75, y - r * .7), (x, y - r * .45)]); shade(c, p, col, x, y - r * 1.2, r, lt=.3)
def tuft(c, x, y, s, col, a=1., sway=0.):
    for d, l in ((-7, .7), (-2.5, 1.), (2.5, .85), (7, .65)): fill(c, lambda c: (c.new_sub_path(), c.move_to(x + d * s * .5 - 2 * s, y), c.curve_to(x + d * s * .6 - 1.5 * s, y - 8 * s * l, x + d * s + sway, y - 13 * s * l, x + d * s * 1.5 + sway * 1.6, y - 19 * s * l), c.curve_to(x + d * s * 1.1 + 1.5 * s + sway, y - 11 * s * l, x + d * s * .6 + 2 * s, y - 6 * s * l, x + d * s * .5 + 2 * s, y), c.close_path()), col, a)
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
# ---------- scenery
def sky(stops, glow):
    def f(c): c.set_source(lingrad(0, 1180, *zip((0, .42, .75, 1), stops))); c.paint(); soft(c, 745, 600, 700, 700, hx(glow), .8)
    return f
def land(c):
    far = lambda c: (c.move_to(-60, 1130), c.curve_to(150, 960, 330, 930, 560, 1050), c.curve_to(700, 1120, 900, 1010, 1180, 1000), c.line_to(1180, 1400), c.line_to(-60, 1400), c.close_path())
    c.new_path(); far(c); c.set_source(lingrad(930, 1200, (0, '#B4DFB2'), (1, '#C8E6BC'))); c.fill()
    for x, y, r in ((560, 1046, 26), (620, 1070, 20), (905, 1040, 34), (958, 1030, 26)): tree(c, x, y, r, hx('#9CCF9C'))
    near = lambda c: (c.move_to(-60, 1090), c.curve_to(160, 1120, 330, 1190, 560, 1170), c.curve_to(760, 1150, 900, 1085, 1180, 1060), c.line_to(1180, 1500), c.line_to(-60, 1500), c.close_path())
    c.new_path(); near(c); c.set_source(lingrad(1070, 1260, (0, '#A3D68C'), (1, '#93CC7D'))); c.fill()
    mead = lambda c: (c.move_to(-60, 1212), c.curve_to(260, 1192, 700, 1196, 1180, 1214), c.line_to(1180, H + 60), c.line_to(-60, H + 60), c.close_path())
    c.new_path(); mead(c); c.set_source(lingrad(1195, H, (0, '#9BD27C'), (.22, '#84C46A'), (.6, '#6FB35D'), (1, '#569A52'))); c.fill()
    c.save(); c.new_path(); mead(c); c.clip(); soft(c, 540, 1340, 640, 170, hx('#D8F0A0'), .45); soft(c, 250, 1640, 420, 120, hx('#A9DB80'), .25); soft(c, 860, 1560, 380, 100, hx('#A9DB80'), .25)
    r = np.random.default_rng(5)
    for i in range(210):
        x, y = r.uniform(-20, 1100), 1215 + (H + 10 - 1215) * r.uniform(0, 1) ** 1.25; k = (y - 1200) / 720; tuft(c, x, y, .5 + 1.2 * k + r.uniform(0, .3), hx('#B8E391') if r.uniform() < .45 else hx('#5C9F50'), .22 + .12 * k)
    c.restore()
def bushes(c):
    c.translate(0, -52); soft(c, 50, 1294, 210, 30, hx('#2F5F3C'), .5); soft(c, 1040, 1294, 190, 30, hx('#2F5F3C'), .5)
    c.save(); c.rectangle(-60, 0, W + 120, 1290); c.clip()
    bush(c, [(-20, 1175, 62), (64, 1168, 50), (-10, 1250, 70), (128, 1236, 50), (60, 1254, 58), (160, 1278, 32)], 3, ())
    bush(c, [(1100, 1170, 62), (1036, 1190, 44), (1090, 1250, 66), (1030, 1262, 46), (976, 1280, 26)], 4, ()); c.restore()
    for x in (-10, 40, 95, 150, 188, 975, 1010, 1050): tuft(c, x, 1296, 1.05, hx('#7FC168'))
def cloud(c, x, y, s, a=1.):
    for dx, dy, r in ((-90, 12, 44), (-40, -14, 60), (28, -24, 68), (86, 6, 50), (0, 20, 60)): fill(c, lambda c: ell(c, x + dx * s, y + dy * s, r * s, r * s * .72), WHITE, a)
def suncloud(c):                             # the sun's own cloud, 340 x 125, crisp
    x, y = 760, 724; L = [(-122, 18, 46), (-66, -10, 54), (4, -4, 58), (70, -16, 54), (124, 16, 46), (-30, 28, 52), (48, 30, 52)]
    ps = [(lambda c, a=a, b=b, q=q: ell(c, x + a, y + b, q, q * .82)) for a, b, q in L]; outline(c, ps, hx('#A9CFDA'), 3)
    for p in ps: fill(c, p, WHITE)
    c.save(); c.new_path(); [p(c) for p in ps]; c.clip(); g = cairo.LinearGradient(0, y - 60, 0, y + 72); g.add_color_stop_rgba(0, 1, 1, 1, 0); g.add_color_stop_rgba(.45, *hx('#DDF0F4'), .15); g.add_color_stop_rgba(1, *hx('#B9DCE6'), .95); c.set_source(g); c.paint(); c.restore()
    for a, b, w in ((-70, 4, 24), (34, 2, 28), (100, 22, 18)): line(c, [(x + a - w, y + b), (x + a - w * .3, y + b - w * .55), (x + a + w * .5, y + b - w * .45), (x + a + w, y + b + w * .1)], hx('#BBDDE6'), 4, .8)
def stone(c):
    soft(c, 200, 1334, 118, 20, hx('#2B5A38'), .6); p = lambda c: spl(c, [(118, 1334), (122, 1292), (152, 1256), (204, 1244), (252, 1262), (280, 1300), (282, 1334), (200, 1342)]); outline(c, [p], hx('#77726F'), 2.6); shade(c, p, hx('#B9B2A8'), 200, 1292, 84, lt=.3, dk=.25, a=.14)
    c.save(); c.new_path(); p(c); c.clip(); soft(c, 146, 1336, 52, 24, hx('#7FBF6A'), .9); c.restore(); line(c, [(226, 1284), (240, 1292), (244, 1304)], hx('#8D867F'), 3, .7)
C = {}
def setup():
    C['sky'] = surf(sky(('#8FD0E0', '#C2E8E6', '#DDF3DE', '#EAF6DA'), '#F4FBEA')); C['warm'] = surf(sky(('#BFE3DA', '#F2EBCB', '#FFDDB8', '#FFCFAE'), '#FFF3CC')); C['hot'] = surf(sky(('#FFC46B', '#FFD585', '#FFE2A0', '#FFD9A0'), '#FFF0B4'))
    C['land'] = surf(land); C['bush'] = surf(bushes); C['stone'] = surf(stone); C['sc'] = surf(suncloud)
    C['cl'] = [blur(surf(lambda c: cloud(c, 190, 400, 1.05)), 6), blur(surf(lambda c: (cloud(c, 560, 250, .7), cloud(c, 930, 400, .55))), 6)]
    C['sh'] = blur(surf(lambda c: fill(c, lambda c: ell(c, 200, 200, 100, 100), hx('#1F4A30'))), 22)
def put(c, s, dx=0., dy=0., a=1.): c.set_source_surface(s, dx - PAD, dy - PAD); c.paint_with_alpha(a)
def shadow(c, x, y, rx, ry, a, rot=0.):
    if a <= .01: return
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(rx / 100, ry / 100); c.translate(-200, -200); c.rectangle(40, 40, 320, 320); c.clip(); put(c, C['sh'], a=a); c.restore()


# ---------- forces
def wind(t):                                                      # > 0: blows to the right, < 0: the big breath pulls things left
    b = kf(t, (0, 1.), (1.7, 1.), (2.3, .45), (2.95, .05), (3.05, -.12), (3.24, -.16), (3.38, 1.), (3.85, .85), (4.05, .1), (4.22, -.22), (4.4, 1.35), (4.95, 1.15), (5.25, 0), (12.6, 0), (12.85, .17), (13.6, .17), (14.0, 0), (15.05, 0), (15.35, -.34), (15.72, -.38), (15.88, 1.3), (16.3, 1.1), (16.7, .7), (17.3, 1.), (18, 1.))
    return b * (1 + .10 * cyc(t, 20) + .05 * cyc(t, 30, .3))
def heat(t): return kf(t, (6.3, 0), (7.4, .42), (9.2, .45), (10.9, 1.), (11.6, 1.), (12.9, .36), (15.8, .34), (17.4, 0))
_tt = np.linspace(0, DUR, 3601); _w = np.array([max(0., wind(x)) for x in _tt]); _I = np.concatenate([[0], np.cumsum((_w[1:] + _w[:-1]) / 2)]); _I /= _I[-1]
def blown(t): return float(np.interp(t, _tt, _I))                 # share of all the air of one loop that has passed by t


# ---------- general drawing
def cat(P, u):                                                    # point on a Catmull-Rom curve, u 0..1
    n = len(P) - 1; x = cl(u) * n; i = min(int(x), n - 1); f = x - i; a, b, d, e = P[max(0, i - 1)], P[i], P[i + 1], P[min(n, i + 2)]
    return tuple(.5 * (2 * q + (r - p) * f + (2 * p - 5 * q + 4 * r - s) * f * f + (3 * q - p - 3 * r + s) * f ** 3) for p, q, r, s in zip(a, b, d, e))
def ribbon(c, P, wf):                                             # closed band around a polyline, wf(0..1) = half width
    n = len(P); L, R = [], []
    for i, (x, y) in enumerate(P):
        a, b = P[max(0, i - 1)], P[min(n - 1, i + 1)]; dx, dy = b[0] - a[0], b[1] - a[1]; q = math.hypot(dx, dy) or 1; w = wf(i / (n - 1)); L.append((x - dy / q * w, y + dx / q * w)); R.append((x + dy / q * w, y - dx / q * w))
    spl(c, L + R[::-1])
def spiral(cx, cy, r0, r1, a0, a1, n=18): return [(cx + lerp(r0, r1, i / n) * math.cos(lerp(a0, a1, i / n)), cy + lerp(r0, r1, i / n) * math.sin(lerp(a0, a1, i / n))) for i in range(n + 1)]
def streak(c, P, u0, u1, w, a, col=WHITE):
    u0, u1 = cl(u0), cl(u1)
    if u1 - u0 < .02 or a < .01: return
    fill(c, lambda c: ribbon(c, [cat(P, lerp(u0, u1, i / 14)) for i in range(15)], lambda q: .4 + w * math.sin(math.pi * q) ** .8), col, a)


# ---------- the Wind. Origin = middle of the head, faces right
WI, WID, WIC, WIO = hx('#7CC4C9'), hx('#4E98A6'), hx('#F2B8A8'), hx('#2F7584')
def wind_xy(t):
    return (256 + 9 * cyc(t, 10) + kf(t, (2.75, 0), (3.05, 28), (3.25, 30), (3.4, 30), (3.75, 12), (4.0, 30), (4.22, 38), (4.4, 34), (5.1, 6), (5.3, 0), (14.95, 0), (15.4, 40), (15.7, 50), (15.85, 40), (16.4, 6), (16.9, 0)),
            748 + 9 * cyc(t, 20, .2) + kf(t, (5.1, 0), (5.6, 46), (6.2, 40), (6.9, 0), (12.1, 0), (12.3, 22), (12.5, 0), (13.95, 0), (14.1, -16), (14.25, 0), (14.4, -16), (14.55, 0), (14.7, -12), (14.85, 0), (15.1, 0), (15.7, -22), (15.85, 0)))
def wind_pose(t):
    x, y = wind_xy(t); K = lambda *k: kf(t, *k); blow = K((0, 1), (1.75, 1), (2.25, .0), (3.24, 0), (3.34, 1), (3.85, 1), (4.05, 0), (4.24, 0), (4.34, 1.15), (4.95, 1.05), (5.2, 0), (12.42, 0), (12.6, .42), (13.75, .42), (13.95, 0), (15.74, 0), (15.83, 1.15), (16.5, 1), (18, 1))
    inh = max(hump(t, 2.95, 3.5), 1.15 * hump(t, 3.95, 4.55), K((14.95, 0), (15.7, 1.25), (15.85, .2), (16.1, 0)))
    return dict(x=x, y=y, blow=blow, inh=inh, sc=1.08 * (1 + .09 * inh) * (1 - .06 * K((5.1, 0), (5.5, 1), (6.3, 1), (6.9, 0))),
        puff=max(inh, K((0, 1), (1.75, 1), (2.3, .15), (3.3, 1), (3.9, .5), (4.3, 1.15), (4.9, .8), (5.25, 0), (12.3, 0), (12.6, .45), (13.8, .35), (14, 0), (15.6, .6), (15.8, 1.), (18, 1))) + .06 * cyc(t, 30) * min(1, blow),
        rot=K((0, .46), (1.8, .46), (2.4, .22), (2.95, .2), (3.22, -.06), (3.36, .5), (3.9, .4), (4.22, -.14), (4.38, .54), (4.95, .46), (5.5, .30), (6.3, .24), (6.8, -.10), (7.3, .18), (9.2, .18), (9.9, -.08), (10.6, -.08), (11, .24), (11.7, .16), (12.0, -.04), (12.15, -.06), (12.3, .28), (12.45, .0), (12.65, .42), (13.7, .42), (14, .08), (15, .0), (15.68, -.2), (15.84, .5), (16.4, .46), (18, .46)),
        droop=K((5.1, 0), (5.45, 1), (6.2, .9), (6.8, 0)), happy=1. if 14.0 <= t < 14.95 else 0., proud=1. if 14.95 <= t < 15.72 else 0.,
        open=min(blink(t, (2.7, 8.1, 9.6, 12.05)), K((0, .8), (1.9, .8), (2.3, 1), (4.3, 1), (4.5, .55), (4.95, .55), (5.3, .42), (6.1, .42), (6.4, 1), (12.5, 1), (12.7, .7), (13.7, .7), (13.9, 1), (15.8, 1), (16.2, .8), (18, .8))),
        ba=K((0, -.55), (1.9, -.55), (2.4, .2), (3.0, -.3), (3.3, -.6), (4.0, -.5), (4.4, -.8), (4.95, -.6), (5.3, .5), (6.3, .3), (9.5, .1), (10.9, .6), (12.1, .3), (12.6, .35), (13.8, .2), (15.6, .1), (15.9, -.55), (18, -.55)),
        brow=K((0, 0), (2.0, 0), (2.4, 1), (2.95, .4), (3.3, 0), (4.95, 0), (5.5, .3), (6.4, 1), (9, .9), (9.8, .7), (12, .5), (13.8, .4), (14, .8), (15.6, 1), (15.85, 0), (18, 0)),
        o=K((1.9, 0), (2.3, .5), (2.85, .5), (3.0, 0), (6.2, 0), (6.6, .7), (9.0, .8), (9.3, .35), (10.6, .3), (10.9, .6), (11.9, .2), (12.05, 0)), grin=K((13.85, 0), (14.0, 1), (14.8, 1), (15.0, .2), (15.1, 0)),
        smile=K((5.1, .6), (5.4, -.8), (6.1, -.7), (6.5, .6), (11, -.2), (12.2, .7), (18, .7)),
        look=(K((0, .7), (5.3, .5), (6.4, .9), (7.0, .6), (9.3, .6), (9.7, 1), (10.5, 1), (10.9, .6), (11.8, .9), (12.3, .9), (12.6, .6), (18, .7)), K((0, .7), (5.4, .9), (6.1, .8), (6.5, -.7), (6.9, -.5), (7.2, .9), (9.3, .9), (9.7, -.8), (10.5, -.8), (10.9, .9), (11.6, .9), (11.9, -.7), (12.2, -.5), (12.6, .8), (18, .7))))
def mouth_tip(t): A = wind_pose(t); s, r = A['sc'], A['rot']; u, v = 138 * s, 30 * s; return A['x'] + u * math.cos(r) - v * math.sin(r), A['y'] + u * math.sin(r) + v * math.cos(r)
def wind_char(c, A, t):
    c.save(); c.translate(A['x'], A['y']); c.rotate(A['rot']); c.scale(A['sc'], A['sc']); p, d, LW = A['puff'], A['droop'], 3.; q = .0 + .14 * cyc(t, 20, .1); q2 = .14 * cyc(t, 20, .35)
    body = lambda c: spl(c, [(108 + 4 * p, -2), (100, -50), (64, -90), (8, -100), (-46, -82), (-92, -46 + 14 * d), (-128, -12 + 20 * d), (-92, 30), (-48, 66 + 4 * p), (10, 84 + 9 * p), (66, 78 + 11 * p), (100, 44 + 8 * p)])
    up = [(-66, -28), (-104, -12 + 10 * d)] + [(x - 8 * d, y + 34 * d) for x, y in spiral(-154, -50 + 8 * q * 9, 42, 8, math.pi * .5 + q, math.pi * 2.45 + q - .9 * d, 16)]
    lo = [(-50, 34), (-84, 40)] + [(x, y + 16 * d) for x, y in spiral(-122, 76 + 6 * q2 * 9, 31, 6, math.pi * 1.5 + q2, -math.pi * .35 + q2 + .9 * d, 14)]
    T1 = lambda c: ribbon(c, up, lambda u: lerp(30, 5, u ** .55)); T2 = lambda c: ribbon(c, lo, lambda u: lerp(24, 4, u ** .55))
    fl = [(30, -84), (44, -104)] + spiral(54, -122 + 10 * d, 20, 4, math.pi * .8 + q * .8, math.pi * 2.7 + q * .8, 14); T3 = lambda c: ribbon(c, fl, lambda u: lerp(13, 3.5, u ** .7))
    outline(c, [T1, T2, T3, body], WIO, LW)
    for T in (T1, T2): fill(c, T, mix(WI, WID, .42)); c.save(); c.new_path(); T(c); c.clip(); c.translate(-3, -6); fill(c, T, mix(WI, WHITE, .06)); c.restore()
    shade(c, body, WI, 10, -6, 118, off=(-9, -14), lt=.42, dk=.18); fill(c, T3, mix(WI, WHITE, .28))
    c.save(); c.new_path(); body(c); c.clip(); g = cairo.LinearGradient(-130, 0, -60, 0); g.add_color_stop_rgba(0, *mix(WI, WHITE, .04), 1); g.add_color_stop_rgba(1, *WI, 0); c.set_source(g); c.rectangle(-140, -60, 90, 110); c.fill()
    for y, a in ((-40, .6), (6, .45), (46, .35)): line(c, [(-96, y + 4), (-66, y - 6), (-36, y + 2)], WHITE, 4.5, a * .7)
    red = .55 + .35 * min(1, p); soft(c, 12, 32, 40 + 14 * p, 34 + 10 * p, WIC, red + .1); soft(c, 92, 24, 26 + 8 * p, 30 + 6 * p, WIC, red); c.restore()
    if p > .3:                                                    # puffed cheek
        k = cl((p - .3) / .7); line(c, [(-28 - 6 * p, 18), (-20, 50 + 6 * p), (12, 68 + 7 * p), (40, 58 + 4 * p)], WID, 4.5, .75 * k); fill(c, lambda c: ell(c, 2, 20, 11, 6.5, -.5), WHITE, .55 * k)
    lk = A['look']
    for s, ex, rx in ((-1, 22, 12.5), (1, 74, 11.)):
        hp = A['happy'] or A['proud']
        if A['proud']: line(c, [(ex - 15, -24), (ex - 7, -17), (ex + 2, -15.5), (ex + 9, -18), (ex + 15, -25)], INK, 6)
        else: eye(c, ex, -22, rx, 17, lk, A['open'], hp, 1 + .1 * A['brow'], rim=hx('#FBFFFF'))
        brow(c, ex + s * 2, -53 - 11 * A['brow'] + 9 * max(0, -A['ba']), 18, s, A['ba'] * .8, WIO, 9)
    fill(c, lambda c: ell(c, 54, 3, 14, 10.5), mix(WIC, WI, .35)); fill(c, lambda c: ell(c, 50, -1, 5, 3), WHITE, .7)
    b, i = A['blow'], A['inh']
    if b > .06:
        k = cl(b, 0, 1.15); L = lerp(104, 122 + 5 * cyc(t, 30), cl(k * 1.4)); rr = lerp(7, 15, cl(k)); tb = lambda c: tube(c, (74, 30), (92, 30), (L, 31), lambda u: lerp(20, rr * 1.15, u)); ring_ = lambda c: ell(c, L + 3, 31, rr * .8, rr * 1.35)
        c.new_path(); ring_(c); rgb(c, WIO); c.set_line_width(5); c.stroke(); fill(c, tb, mix(WI, WIC, .35)); fill(c, ring_, mix(WIC, hx('#E98F84'), .5)); fill(c, lambda c: ell(c, L + 5, 31, rr * .42, rr * .8), hx('#5B3144'))
    elif i > .12: k = cl(i); ring_ = lambda c: ell(c, 84, 38, 8 + 8 * k, 9 + 11 * k); outline(c, [ring_], mix(WIC, hx('#E98F84'), .5), 4.5); fill(c, ring_, hx('#5B3144'))
    elif A['o'] > .08: o = A['o']; fill(c, lambda c: ell(c, 62, 40 + 4 * o, 9 + 8 * o, 5 + 17 * o), hx('#5B3144')); fill(c, lambda c: ell(c, 62, 42 + 14 * o, 6 + 5 * o, 1 + 6 * o), hx('#F08A86'))
    else: mouth(c, 62, 34, 21, A['smile'], A['grin'], 5, WIO, wav=.10 * d)
    c.restore()


# ---------- the Sun
SU, SUC, SUR, SUO = hx('#FFC94A'), hx('#FF9E6B'), hx('#FFE08A'), hx('#E2912B')
def sun_pose(t):
    K = lambda *k: kf(t, *k); knock = K((15.84, 0), (16.1, 1), (16.7, 0)); up = K((6.0, 0), (6.5, 1.1), (6.75, 1), (15.88, 1), (16.5, -.18), (16.8, .05), (17.0, 0))
    R = 125 + K((9.2, 0), (9.6, 14), (9.75, 11), (10.1, 29), (10.25, 26), (10.6, 40), (11.6, 40), (12.0, -6), (12.3, 0)) + 2 * cyc(t, 12)
    return dict(x=745 + 26 * knock, y=655 - 95 * up + 4 * cyc(t, 14) + K((13.95, 0), (14.18, -12), (14.33, 0), (14.48, -12), (14.63, 0), (14.78, -9), (14.9, 0)) * min(1, up), R=R, rot=.05 * cyc(t, 10, .25) + .30 * knock + .05 * hump(t, 13.95, 14.9) * math.sin(22 * t), ray=.9 + .1 * cyc(t, 20) + K((6.2, 0), (6.9, .15), (9.2, .15), (10.6, .55), (11.6, .55), (12.0, -.2), (13, 0)) ,
        open=min(blink(t, (1.3, 4.1, 7.5, 12.25, 17.2)), K((9.2, 1), (9.7, .55), (11.3, .55), (11.48, 1), (18, 1))), big=1 + .2 * K((11.4, 0), (11.55, 1), (12.1, .5), (12.6, 0)) + .2 * hump(t, 15.8, 16.5), happy=1. if 14.0 <= t < 14.9 or 7.9 < t < 8.3 else 0.,
        look=(K((0, -.9), (5.5, -.7), (9.2, -.6), (9.8, -.2), (11.3, -.2), (11.5, -.7), (11.85, -.7), (12.05, -1), (12.5, -1), (12.8, -.7), (15.1, -.7), (15.4, -1), (18, -.9)), K((0, .5), (6, .8), (9.2, .8), (9.7, -.1), (11.3, -.1), (11.5, 1), (11.85, 1), (12.05, .15), (12.5, .2), (12.8, .9), (15.1, .8), (15.4, .2), (18, .5))),
        brow=K((0, .6), (6, .3), (9.2, .3), (9.7, 1), (11.3, 1), (11.55, 1.3), (12.6, .5), (15.7, .5), (15.9, 1.2), (16.8, .6), (18, .6)), ba=K((0, .35), (4.5, .5), (6, .1), (9.3, 0), (9.8, -.15), (11.3, -.15), (11.55, .7), (12.5, .7), (13, .3), (14, .1), (15.9, .5), (18, .35)),
        smile=K((0, .7), (9.4, .9), (11.3, .9), (11.5, 0), (12.1, .1), (12.5, .7), (18, .7)), grin=K((6.5, 0), (6.9, .55), (9, .55), (9.5, .75), (11.3, .75), (11.45, 0), (13.9, 0), (14.0, 1), (14.8, 1), (15, .2), (15.2, 0), (16.0, 0)), o=K((11.4, 0), (11.52, 1), (12.0, .5), (12.2, 0), (15.8, 0), (15.92, .8), (16.4, 0)), blush=K((9.2, .6), (11.5, .6), (11.9, 1), (13, .6)))
def sun(c, A, t):
    R = A['R']; c.save(); c.translate(A['x'], A['y']); c.rotate(A['rot']); k = R / 125; c.scale(k, k)
    def petal(i):
        def f(c):
            c.save(); c.rotate(i * math.pi / 6); L = (36 if i != 7 else 22) * A['ray'] * (1 + .07 * cyc(t, 30, i / 12)) + 10 / k * (k - 1) * 3; w = 23; spl(c, [(-w, -100), (-w * .98, -124), (-w * .62, -126 - L * .78), (0, -128 - L), (w * .62, -126 - L * .78), (w * .98, -124), (w, -100)]); c.restore()
        return f
    ps = [petal(i) for i in range(12)]; disk = lambda c: ell(c, 0, 0, 125, 125); outline(c, ps, mix(SUO, SUR, .45), 3)
    for p in ps: fill(c, p, SUR)
    fill(c, disk, mix(SUO, SU, .35)); d2 = lambda c: ell(c, 0, 0, 121.5, 121.5); shade(c, d2, SU, 0, 0, 125, lt=.45, dk=0, a=0); c.save(); c.new_path(); d2(c); c.clip(); soft(c, 30, 130, 150, 70, hx('#FFAE45'), .5); c.restore()
    fill(c, lambda c: ell(c, -62, -76, 22, 11, -.7), WHITE, .55); lk = A['look']
    for s in (-1, 1): soft(c, s * 74 + lk[0] * 7, 22, 34, 25, SUC, A['blush'])
    for s in (-1, 1): ex = s * 41 + lk[0] * 9; eye(c, ex, -22, 13, 18, lk, A['open'], A['happy'], A['big'], rim=hx('#FFFDF4')); brow(c, ex + s * 3, -57 - 9 * A['brow'], 17, s, A['ba'], hx('#B96A22'), 9)
    mx = lk[0] * 10
    if A['o'] > .3: fill(c, lambda c: ell(c, mx, 36, 12 * A['o'], 15 * A['o']), hx('#6E2A33')); fill(c, lambda c: ell(c, mx, 42, 7 * A['o'], 6 * A['o']), hx('#F08A86'))
    elif A['y'] < 641: mouth(c, mx, 24, 34, A['smile'], A['grin'], 5, hx('#8C4A22'))
    c.restore()


# ---------- the flower
PE, PEC, ST = hx('#8E6FD1'), hx('#FFD45E'), hx('#4F9A55')
def wilt(t): return kf(t, (10.0, 0), (11.2, 1), (13.12, 1), (13.5, .25), (13.68, -.06), (13.85, 0))
def flower_big(c, t):
    bx, by, L = 838, GY + 6, 196; w = wind(t); wl = wilt(t); op = kf(t, (0, .55), (6.9, .55), (7.9, 1.1), (8.2, 1), (10, 1), (11, .8), (13.1, .8), (13.8, 1.08), (14, 1), (15.8, 1), (16.3, .55), (18, .55))
    a = .52 * cl(w, -.6, 1.12) + .05 * cyc(t, 20) * (1 + w) + .15 * ring(t, 5.1, 1.5, 2.2) + .13 * math.sin(2 * math.pi * 2.5 * (t - 14)) * ss(t, 13.9, 14.1) * (1 - ss(t, 14.7, 15)) + .03 * math.sin(2 * math.pi * t / 1.5)
    up = (L * math.sin(a), -L * math.cos(a)); cu = (L * .1 * math.sin(a), -L * .62)
    hd = (lerp(up[0], 82, wl), lerp(up[1], -L * .50, wl)); cu = (lerp(cu[0], 26, wl), lerp(cu[1], -L * 1.28, wl)); p0 = (bx, by); p1 = (bx + cu[0], by + cu[1]); p2 = (bx + hd[0], by + hd[1])
    shadow(c, bx + 8, by, 52, 10, .6); stem = lambda c: tube(c, p0, p1, p2, lambda u: lerp(7.5, 5, u)); outline(c, [stem], hx('#2F6B3C'), 2.4); fill(c, stem, ST)
    for s, u, ln in ((-1, .22, 54), (1, .34, 50)):
        x, y = bez(p0, p1, p2, u); an = lerp(-.62, .45, wl) * 1. + s * a * .5 * (1 if s > 0 else -.6)
        lf = lambda c: (c.save(), c.translate(x, y), c.scale(s, 1), c.rotate(an), spl(c, [(0, 0), (ln * .35, -13), (ln * .75, -11), (ln, 0), (ln * .7, 8), (ln * .3, 8)]), c.restore())
        outline(c, [lf], hx('#2F6B3C'), 2.2); fill(c, lf, mix(ST, hx('#9FD77A'), .35))
    an = math.atan2(p2[1] - p1[1], p2[0] - p1[0]) + math.pi / 2; c.save(); c.translate(*p2); c.rotate(an * .85); c.scale(1.08, 1.08 * (1 - .12 * wl)); col = mix(PE, hx('#A58FB8'), .35 * wl)
    for lay in (0, 1):
        for i in range(6):
            th = (i + .5) * math.pi / 3 + (.0 if lay else .0); th = th if th <= math.pi else th - 2 * math.pi; th = th * lerp(1, .55, (1 - op) * .9) * lerp(1, .62, wl); ln = 26 * lerp(.8, 1, op)
            pt = lambda c: (c.save(), c.rotate(th), spl(c, [(-8, -6), (-17, -ln - 4), (-11, -ln - 20), (0, -ln - 25), (11, -ln - 20), (17, -ln - 4), (8, -6)]), c.restore())
            if lay == 0: outline(c, [pt], hx('#553B94'), 2.6)
            else: fill(c, pt, mix(col, hx('#6E50B4'), .25 * (i % 2))); c.save(); c.rotate(th); line(c, [(0, -20), (0, -ln - 12)], mix(col, WHITE, .45), 4, .7); c.restore()
    ce = lambda c: ell(c, 0, 0, 18, 17); outline(c, [ce], hx('#C98A2B'), 2.4); shade(c, ce, PEC, 0, 0, 18, a=.1); [fill(c, lambda c: ell(c, 8 * math.cos(j * 1.256), 8 * math.sin(j * 1.256), 2, 2), hx('#E8A53A')) for j in range(5)]; c.restore()


# ---------- the lamb. Local units x S, origin = ground between the feet, faces left
WO, FA, HF, WOO = hx('#FFF6E6'), hx('#8A6A5C'), hx('#5A4038'), hx('#B89679'); S = 1.3; HS = 1.16
HOPS = ((13.98, 14.28, 40), (14.34, 14.62, 40), (14.68, 14.9, 22)); LANDS = (2.84, 7.72, 10.5, 13.6, 14.28, 14.62, 14.9, 16.6)
def lamb_pose(t):
    K = lambda *k: kf(t, *k); w = wind(t); slip = K((0, 0), (.12, 0), (.42, 14), (.55, 14), (.85, 28), (1.0, 28), (1.35, 40), (7.74, 40), (8.02, 0)); walk = hump(t, 7.72, 8.04)
    sit = K((2.45, 0), (2.84, 1), (7.3, 1), (7.68, 0), (10.0, 0), (10.5, 1), (13.16, 1), (13.55, 0)); k = K((3.45, 0), (3.78, .5), (4.5, .5), (4.84, 1), (6.95, 1), (7.25, -.3)); bell = K((2.42, 0), (2.8, 1), (7.3, 1), (7.65, 0))
    gust = max(0, w) * bell; lean = K((0, 1), (1.9, 1), (2.25, .25), (2.6, 0), (16.55, 0), (16.72, -.35), (17.1, 1), (18, 1)) + .07 * cyc(t, 30) * (1 - bell) * max(0, w); back = hump(t, 7.76, 8.14); bite = hump(t, 2.1, 2.5); hot = K((10.1, 0), (10.9, 1), (12.9, 1), (13.2, 0))
    joy = max(hump(t, 8.7, 9.25), K((13.9, 0), (14.0, 1), (14.9, 1), (15, 0))); toss = hump(t, 8.18, 8.34) - 1.2 * hump(t, 8.3, 8.75); shiver = bell * (gust * .9 + hump(t, 3.5, 3.85) + 1.2 * hump(t, 4.5, 4.9)) * math.sin(2 * math.pi * 13 * t)
    sq = sum(.10 * ss(t, a - .02, a + (.07 if 14 < a < 15 else .16)) * math.exp(-9 * (t - a)) * math.cos(20 * (t - a)) for a in LANDS if a <= t < a + .7) + .05 * hump(t, 13.84, 14.02)
    feet = [0., 0., 0., 0.]; fx = [0.] * 4
    for a, b, o in ((.12, .42, 0), (.55, .85, 1), (1.0, 1.35, 0)):
        for j in range(4): fx[j] += (7 if j % 2 == o else -7) * hump(t, a, b); feet[j] += 9 * max(0, hump(t, a + .02, (a + b) / 2 + .05)) * (j % 2 == o)
    for j in range(4): feet[j] += 14 * max(0, math.sin(2 * math.pi * ((t - 7.72) / .32 + .5 * (j in (0, 3))))) * (walk > 0); feet[j] += 12 * max(0, math.sin(2 * math.pi * (t / .26 + .5 * (j in (0, 3))))) * hump(t, 8.68, 9.24)
    return dict(x=500 + slip, hop=sum(4 * h * (u := (t - a) / (b - a)) * (1 - u) for a, b, h in HOPS if a < t < b), lean=lean, sit=sit, k=k, bell=bell, sq=cl(sq, -.1, .12), feet=feet, fx=fx, w=w, hot=hot,
        hx=-16 * lean + 30 * back + 12 * bite - 12 * toss + gust * 9 * (1 - .4 * k) + shiver * 1.2 + K((15.1, 0), (15.6, 6), (15.9, 0)) + 6 * hot, hy=24 * max(0, lean) + 24 * bite + 12 * back + 14 * k * bell + 26 * hot + 2.5 * hot * math.sin(2 * math.pi * 2.5 * t) + 9 * toss + 20 * sit * (1 - bell) * 0 + 1.5 * math.sin(2 * math.pi * t / 1.5),
        ht=-.20 * max(0, lean) + .10 * back - .28 * toss + .05 * gust - .10 * hot + .14 * K((6.6, 0), (7, 1), (7.3, .6), (7.7, 0)) + .05 * joy * math.sin(24 * t) + .10 * K((12.9, 0), (13.15, 1), (13.5, 0)) + .12 * K((16.6, 0), (16.72, 1), (16.9, 1), (17.1, 0)) + .012 * shiver,
        yaw=K((0, -1), (2.1, -1), (2.28, .1), (2.40, .1), (2.60, -.95), (5.4, -.85), (6.5, -.7), (7.0, .2), (7.5, .0), (7.72, -.2), (7.86, .8), (8.05, .6), (8.2, -.9), (8.8, -.9), (9.1, .2), (9.9, .35), (10.5, -.5), (12.5, -.5), (12.8, -.7), (13.6, -.4), (14, -.15), (14.9, -.3), (15.3, -.9), (18, -1)),
        wag=joy * math.sin(2 * math.pi * 6 * t) + .8 * hump(t, 7.3, 8.9) * math.sin(2 * math.pi * 5 * t), ear=w * 1.0 - .9 * hot - .25 * bell, hug=bell,
        open=min(blink(t, (7.1, 9.5, 11.2, 12.7, 15.25)), K((0, .42), (1.95, .42), (2.1, 1), (2.45, 1), (2.7, .3), (3.0, .3), (3.1, .9), (3.25, .9), (3.4, 0), (6.5, 0), (6.9, 1), (10.1, 1), (10.8, .5), (12.9, .5), (13.3, 1), (16.55, 1), (16.72, .5), (18, .42))), openr=K((5.4, 0), (5.52, 1), (6.3, 1), (6.5, 0)),
        happy=1. if 14.0 <= t < 14.9 or 8.72 < t < 9.3 or 12.92 < t < 13.25 or 7.2 < t < 7.42 else 0., big=1 + .18 * hump(t, 15.1, 15.9) + .15 * hump(t, 16.0, 16.6), ba=K((0, -.5), (2, -.5), (2.7, -.3), (3.4, -.5), (5.2, -.4), (5.6, .2), (6.9, .5), (9.5, .3), (10.8, .7), (13, .5), (14, .2), (15.5, .6), (16.5, .5), (16.75, 0), (17.1, -.5), (18, -.5)),
        brow=K((0, 0), (5.4, 0), (5.6, .6), (6.9, .8), (9.5, .5), (15, .5), (15.4, 1.2), (16.4, 1), (16.72, .5), (17.1, 0), (18, 0)), look=(K((0, -1), (2.0, -1), (2.2, .8), (2.5, .5), (2.9, -1), (5.4, -1), (6.4, -.9), (6.7, .9), (7.6, .5), (7.8, 1), (8.2, -1), (8.8, -.6), (9.1, .9), (10.2, .9), (11.3, -.2), (11.9, -.3), (12.4, -.9), (15, -.7), (18, -1)), K((0, -.6), (2.0, -.6), (2.3, .7), (2.9, -.6), (6.4, -.7), (6.7, -1), (7.6, -.6), (8.2, .8), (8.8, .5), (9.1, -.9), (10.2, -.8), (11.3, .3), (12.2, -.5), (14, -.6), (18, -.6))),
        smile=K((0, -.35), (2.7, -.35), (5.2, -.2), (5.5, .5), (6.9, .9), (7.85, .7), (8.0, 0), (8.34, 0), (8.5, .8), (10, .7), (10.6, .2), (12.9, .3), (13.2, .9), (15.4, .2), (16.4, -.1), (16.75, -.5), (18, -.35)), grin=K((7.0, 0), (7.25, .6), (7.6, .5), (7.74, 0), (8.4, 0), (8.62, .9), (9.3, .7), (9.8, .1), (10.2, .0), (10.7, .45), (12.8, .45), (13, .5), (13.9, .6), (14, 1), (14.85, 1), (15.05, .1), (15.2, .0), (15.9, 0), (16.05, .5), (16.5, .1), (16.6, 0)), tongue=K((10.6, 0), (10.85, 1), (12.8, 1), (13.0, 0)) * (1 + .12 * math.sin(2 * math.pi * 2.5 * t)))
def geo(A):                                                       # body frame and key points, local units
    G = dict(A); l, s = A['lean'], A['sit']; G['c'] = (20 - 17 * l + 4 * s, -113 + 29 * s + 7 * max(0, l)); G['r'] = .33 * s - .08 * l; G['rx'] = 88 * (1 - .32 * A['hug']); G['ry'] = 60 * (1 - .12 * A['hug'])
    def bp(x, y, f=1): co, si = math.cos(G['r'] * f), math.sin(G['r'] * f); return (G['c'][0] + x * co - y * si, G['c'][1] + x * si + y * co)
    G['bp'] = bp; n = bp(-70, -38); G['H'] = (n[0] - 18 + 14 * s + A['hx'], n[1] - 30 + 6 * s + A['hy'])
    G['M'] = cairo.Matrix(); G['M'].translate(A['x'], GY - A['hop']); q = A['sq']; G['M'].scale(S / math.sqrt(1 - q), S * (1 - q)); ct, st = math.cos(A['ht']), math.sin(A['ht']); mx, my = HS * A['yaw'] * 28, HS * 33; G['mouth'] = (G['H'][0] + mx * ct - my * st, G['H'][1] + mx * st + my * ct)
    return G

STONE0, STONE1 = 8.6, 16.0                   # the cape lies on the stone for STONE0 <= t < STONE1
NU, NV = 15, 8
US, VS = np.meshgrid(np.linspace(0, 1, NU), np.linspace(0, 1, NV), indexing='ij')
def collar(G): a, b = G['bp'](-42, -70), G['bp'](-84, -4); return a, b
def cape_fly(G, t):
    a, b = collar(G); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); w = cl(G['w'], .25, 1.15); u, v = US, VS; e = np.clip(u / .35, 0, 1); e = e * e * (3 - 2 * e); ph = 2 * np.pi * (1.15 * u - t / .6); am = 17 * u ** .9 * w
    cx = m[0] + 232 * u * (1 - .24 * (1 - w)) + 6 * u * np.sin(ph * 1. + 1); cy = m[1] - 30 * u * w + 95 * u * u * max(0, .85 - w) + am * np.sin(ph); hl = 39 + 24 * np.sin(np.pi * .5 * u) + 4 * u * np.sin(ph + 2.2); d = 2 * v - 1
    dx = (1 - e) * (b[0] - a[0]) / 78 + e * (.10 + .16 * u * np.sin(ph + .8)); dy = (1 - e) * (b[1] - a[1]) / 78 + e * 1.
    return np.stack([cx + d * hl * dx + 7 * u ** 3 * np.sin(2 * np.pi * (1.5 * v - t / .6)), cy + d * hl * dy], -1)
def cape_drape(G, t):                                             # over the back of the standing lamb
    a, b = collar(G); P = np.zeros((NU, NV, 2)); w = max(0, G['w'])
    for i in range(NU):
        u = i / (NU - 1); x = lerp(-42, 108, u); tp = G['bp'](x, -4 - 80 * math.sqrt(max(0, 1 - (x / 124) ** 2)) + 6 * u); bt = G['bp'](lerp(-84, 116, u) , lerp(-4, 42, ss(u, 0, .35)) + 4 * math.sin(9 * u) - 9 * u * w * (1 + math.sin(2 * math.pi * (u * 1.5 - t / .6))))
        for j in range(NV): v = j / (NV - 1); P[i, j] = (lerp(tp[0], bt[0], v) + 10 * u * math.sin(math.pi * v) - 8 * (1 - u) * math.sin(math.pi * v), lerp(tp[1], bt[1], v))
    return P
def cape_bell(G, t):                                              # wrapped round the sitting lamb; k = tightness
    k, w = G['k'], max(0, G['w']); hx_, hy = G['H']; u, v = US, VS; e = u ** .72; rt = 124 - 38 * k + 10 * math.sin(3 * t) * max(0, -k); lf = -122 + 34 * k
    xr = lerp(hx_ + 56 + 4 * k, rt, e) + 20 * np.sin(np.pi * u) * (1 - .55 * k); xl = lerp(hx_ - 50 - 4 * k, lf, e) - 12 * np.sin(np.pi * u) * (1 - .5 * k)
    x = xr + (xl - xr) * v + 9 * w * np.sin(np.pi * u) ; top = hy - 8 - 8 * k + 26 * np.sin(np.pi * v); y = top + (-1 - top) * u - u ** 4 * 5 * (1 + np.cos(2 * np.pi * (3 * v))) - 16 * w * (1 - k * .6) * u ** 3 * np.clip(1 - 3 * v, 0, 1) * (1 + math.sin(2 * math.pi * t / .3)) * .6
    return np.stack([x, y], -1)
def cape_mouth(G, t):                                             # hanging from the lamb's teeth
    mx, my = G['mouth']; u, v = US, VS; sw = -40 * math.sin(2 * math.pi * 1.6 * (t - 8.1)); hl = 15 + 40 * np.sin(np.pi * .5 * u) ** .9
    return np.stack([mx + (1 - 2 * v) * hl + sw * u ** 1.5 + 14 * u, my - 6 + 118 * u + 8 * u * np.cos(2 * np.pi * 2 * v)], -1)
def cape_rest(t):                                                 # on the stone, world coordinates
    u, v = US, VS; d = ring(t, 8.66, 3, 7) if t < 16 else 0; w = kf(t, (15.1, 0), (15.7, -1), (15.84, 1), (16.05, 1)) + .5 * max(0, wind(t)) * (12 < t < 15); e = np.sin(np.pi * .5 * u) ** .8; xr = lerp(240, 300, e); xl = lerp(162, 96, e); z = u ** 2.2
    x = xr + (xl - xr) * v + 9 * w * (1 - u); y = 1232 + 8 * d * (1 - u) + 7 * np.sin(np.pi * v) * (1 - u) + 92 * z + u ** 3 * (7 * np.cos(2 * np.pi * 2.5 * v) - 4 + 10 * v) - 14 * max(0, w) * u ** 2 * (1 - v)
    return np.stack([x, y], -1)
def cape(G, t):
    def wd(P): p = P.copy(); M = G['M']; p[..., 0] = M.xx * P[..., 0] + M.x0; p[..., 1] = M.yy * P[..., 1] + M.y0; return p
    F, B, Dr, Mo = (lambda: wd(cape_fly(G, t))), (lambda: wd(cape_bell(G, t))), (lambda: wd(cape_drape(G, t))), (lambda: wd(cape_mouth(G, t))); Re = lambda: cape_rest(t)
    L = [(0, F), (2.36, F), (2.82, B), (7.3, B), (7.68, Dr), (7.96, Dr), (8.18, Mo), (8.34, Mo), (8.66, Re), (16.0, Re), (16.58, Dr), (17.1, Dr), (17.62, F), (18.01, F)]
    i = max(j for j in range(len(L)) if L[j][0] <= t); (a, f), (b, g) = L[i], L[min(i + 1, len(L) - 1)]
    if f is g: P = f(); fly = 1. if f is F else 0.
    else:
        u = cl((t - a) / (b - a)); q = sm(u); arc_ = 4 * u * (1 - u); fly = lerp(float(f is F), float(g is F), q)
        if f is Re: q = u ** 1.25
        P0, P1 = f(), g()
        if f is Mo: arc_ = 4 * q * (1 - q)
        if f is Mo or f is Re:                                    # thrown: keep the size while it turns
            c0, c1 = P0.mean((0, 1)), P1.mean((0, 1)); r0, r1 = P0 - c0, P1 - c1; z = r0 + (r1 - r0) * q; size = lambda r: math.sqrt((r ** 2).sum(-1).mean()); z *= 1 + (lerp(size(r0), size(r1), q) / size(z) - 1) * .9 + .10 * arc_
            bil = np.stack([8 * np.sin(2 * np.pi * (US - 2.2 * t)), 15 * np.sin(2 * np.pi * (1.1 * US + .3 * VS - 2.6 * t))], -1) * arc_; P = c0 + (c1 - c0) * q + z + bil; P[..., 1] -= (95 if f is Mo else 165) * arc_; fly = arc_ if f is Re else .5 * arc_
        else: P = P0 + (P1 - P0) * q
    bt = hump(t, 2.14, 2.62)
    if bt > 0:                                                    # the edge is pulled by the teeth
        m = G['M'].transform_point(*G['mouth']); i0 = 5; off = (np.array(m) - P[i0, -1]); P = P + off * (bt * np.exp(-((US - i0 / (NU - 1)) / .24) ** 2) * VS ** 2)[..., None] * min(1, bt * 1.4)
    return P, fly
CA, CAL, CAO = hx('#D9413B'), hx('#F2A65A'), hx('#7C2026')
def draw_cape(c, P, fly, t):
    T = lambda p: (float(p[0]), float(p[1]))
    def at(u, v): x, y = cl(u) * (NU - 1), cl(v) * (NV - 1); i, j = min(int(x), NU - 2), min(int(y), NV - 2); f, g = x - i, y - j; return T((P[i, j] * (1 - g) + P[i, j + 1] * g) * (1 - f) + (P[i + 1, j] * (1 - g) + P[i + 1, j + 1] * g) * f)
    out = lambda c: spl(c, [T(p) for p in P[:-1, 0]] + [T(p) for p in P[-1, :]] + [T(p) for p in P[-2:0:-1, -1]] + [T(p) for p in P[0, ::-1]][:-1][::1])
    outline(c, [out], CAO, 3.2); y0, y1 = P[..., 1].min(), P[..., 1].max(); g = cairo.LinearGradient(0, y0, 0, y1); g.add_color_stop_rgb(0, *mix(CA, hx('#FF8A6E'), .35)); g.add_color_stop_rgb(.45, *CA); g.add_color_stop_rgb(1, *mix(CA, CAO, .38)); c.new_path(); out(c); c.set_source(g); c.fill()
    c.save(); c.new_path(); out(c); c.clip()
    if fly > .05:                                                 # travelling folds
        for m in range(-1, 4):
            for off, col, a in ((.0, CAO, .20), (.44, hx('#FFB199'), .16)):
                u = (m + off + (t / .6) % 1) / 1.15 - .2
                if .08 < u < 1.05:
                    for wd in (34, 20): line(c, [at(u + .06 * math.sin(3 * v) - .03, v) for v in (-.0, .25, .5, .75, 1)], col, wd, a * fly * ss(u, .08, .3))
    if fly < .95:
        for v, a in ((.16, .5), (.36, .34), (.58, .44), (.80, .4)):
            Q = [at(.12 + .88 * i / 9, lerp(.5, v, .55 + .45 * i / 9)) for i in range(10)]; fill(c, lambda c: ribbon(c, Q, lambda q: .8 + 6.5 * q ** 1.3), CAO, a * (1 - fly)); Q = [(x + 9, y) for x, y in Q]; fill(c, lambda c: ribbon(c, Q, lambda q: .5 + 4 * q ** 1.3), hx('#FF9A80'), .30 * (1 - fly))
    Q0 = [at(i / 16, 1.) for i in range(17)]; Q1 = [at(i / 16, 1 - (.07 + .10 * (i / 16)) * (1 + .55 * fly * math.sin(2 * math.pi * (1.15 * i / 16 - t / .6) + 2))) for i in range(17)]
    p = lambda c: spl(c, Q0 + Q1[::-1]); fill(c, p, CAL); line(c, Q1, CAO, 2.6, .55); line(c, [at(.93, j / 10) for j in range(11)], hx('#F7B871'), 3.2, .9); c.restore()
    c.new_path(); out(c); rgb(c, CAO); c.set_line_width(3); c.stroke()
def button(c, P, t):
    k = ss(t, 7.98, 8.14) * (1 - ss(t, 8.45, 8.6)); f = .30 * kf(t, (15.99, 0), (16.1, 1), (16.5, 1), (16.58, 0)); a_ = P[0, -1] * .86 + P[1, -2] * .14; a_ = a_ + (P[1, -2] - a_) * f / .30; x, y = a_ + (P[4, 4] - a_) * k; b = lambda c: ell(c, x, y, 13.5, 13.5); outline(c, [b], hx('#5E3A22'), 2.6); shade(c, b, hx('#B97F4B'), x, y, 14, a=.1)
    for a in (-4, 4): fill(c, lambda c: ell(c, x + a, y, 2, 2.4), hx('#5E3A22'))

def wool(c, L, a=1.):                                             # union of puffs with one outline
    ps = [(lambda c, x=x, y=y, q=q: ell(c, x, y, q, q)) for x, y, q in L]; outline(c, ps, WOO, 2.2); ys = [y for _, y, _ in L]; xs = [x for x, _, _ in L]; x0, y0, y1 = sum(xs) / len(xs), min(ys) - 28, max(ys) + 28
    c.save(); c.new_path(); [p(c) for p in ps]; c.clip(); g = cairo.LinearGradient(x0 - 20, y0, x0 + 20, y1); g.add_color_stop_rgb(0, *hx('#FFFEF9')); g.add_color_stop_rgb(.5, *WO); g.add_color_stop_rgb(1, *hx('#E3C6AC')); c.set_source(g); c.paint(); c.restore()
def curl(c, x, y, r, a, al=.55): line(c, spiral(x, y, r, r * .25, a, a + 4.6, 9), hx('#D9BB9F'), 2.6, al)
def lamb(c, G, t):
    bp, s = G['bp'], G['sit']; w = G['w']; c.save(); c.transform(G['M'])
    for near in (0, 1):
        if G['hug'] > .985: break
        for j, (hxp, hyp, fx, sx) in enumerate(((-50, 34, -50, -40), (56, 34, 72, 26))):
            i = j * 2 + near; h = bp(hxp + (0 if near else 16), hyp - 8); f = (lerp(fx, sx, s) + (0 if near else 26 if j == 0 else -24) + G['fx'][i] - 4 * max(0, G['lean']) + (8 * G['lean'] if j else 4 * G['lean']), -(0 if near else 4) - G['feet'][i] - .18 * G['hop'] * (0 if j else 1))
            if near == 0: f = (f[0], f[1])
            kn = ((h[0] + f[0]) / 2 + (-5 if j == 0 else 7), (h[1] + f[1]) / 2); lg = lambda c: tube(c, h, kn, (f[0], f[1] - 12), lambda u: lerp(13, 10.5, u)); hf = lambda c: spl(c, [(f[0] - 12, f[1] - 17), (f[0] + 11, f[1] - 17), (f[0] + 14, f[1] - 1), (f[0], f[1]), (f[0] - 17, f[1] - 1)])
            outline(c, [lg, hf], hx('#4A342D'), 2.2); fill(c, lg, mix(FA, hx('#4A342D'), .0 if near else .28)); fill(c, hf, mix(HF, INK, 0 if near else .3)); fill(c, lambda c: ell(c, f[0] - 6, f[1] - 12, 4, 2), WHITE, .28 * near)
        if near == 0 and G['hug'] < .985:
            tx, ty = bp(86, -14); q = (1 - .9 * G['hug']); wg = G['wag'] * 9; wool(c, [(tx + (6 + 2 * w) * q, ty - 2 * q + wg * .4, 15 * q), (tx + (19 + 5 * w) * q, ty + 3 * q + wg, 14 * q), (tx + (29 + 8 * w) * q, ty + (12 - 8 * w) * q + wg * 1.5, 10 * q)])
    L = []; n = 13
    for i in range(n): a = 2 * math.pi * i / n + .2; ru = 1 + .02 * math.sin(i * 2.4) + .030 * max(0, w) * math.sin(2 * math.pi * (t / .6) + i * 1.9); L.append(bp(math.cos(a) * G['rx'] * .78 * ru + 3 * w, math.sin(a) * G['ry'] * .72 * ru) + (29 + 3 * math.sin(i * 1.7),))
    L += [bp(x, y) + (48,) for x, y in ((-28, 0), (26, 0))]
    if s > .05: L += [bp(50, 34) + (36 * s * (1 - .5 * G['hug']),)]
    if G['hug'] < .985: wool(c, L)
    if G['hug'] < .6:
        for x, y, r, a in ((-20, -22, 13, .3), (22, -30, 12, 1.4), (52, -2, 13, .2), (6, 14, 13, 2.), (-36, 18, 11, 1.)): X, Y = bp(x + 3 * w, y); curl(c, X, Y, r, a + .25 * w)
    c.restore(); worn = not STONE0 <= t < STONE1                  # exactly one of lamb() and frame() draws the cape
    if worn: P, fly = cape(G, t); draw_cape(c, P, fly, t)
    if worn and G['bell'] < .5: button(c, P, t)
    c.save(); c.transform(G['M']); c.translate(*G['H']); c.rotate(G['ht']); c.scale(HS, HS); head(c, G, t); c.restore(); bt = hump(t, 2.14, 2.62)
    if 7.96 <= t < STONE0:                                        # held in the teeth: the cloth comes in front of the chin, growing from the mouth
        m = G['M'].transform_point(*G['mouth']); c.save(); c.rectangle(0, m[1] - 7 - 900 * ss(t, 8.34, 8.5), W, 1400); c.clip(); c.new_path(); c.arc(m[0], m[1], 1 + 260 * ss(t, 7.96, 8.16), 0, 7); c.clip(); draw_cape(c, P, fly, t); button(c, P, t); c.restore()
    if bt > .35:                                                  # the bitten corner, in front of the chin
        m = G['M'].transform_point(*G['mouth']); q = P[10, -1] * .86 + P[10, -2] * .14; r_ = P[6, -1] * .8 + P[6, -2] * .2; pin_ = lambda c: tube(c, (m[0] - 2, m[1] + 1), (float(r_[0]), float(r_[1]) + 12), (float(q[0]), float(q[1])), lambda u: (8 + 9 * math.sin(math.pi * u)) * min(1, (1.02 - u) * 3.5) * cl((bt - .35) / .25)); outline(c, [pin_], CAO, 3); fill(c, pin_, CAL)
def head(c, G, t):
    yw, w, er = G['yaw'], G['w'], G['ear']; fx = yw * 13
    def ear(s):
        an = (.50 + .62 * max(0, -er) - .75 * max(0, er) * (1 if s > 0 else -.9) + .07 * cyc(t, 30, .2 * s) * max(0, w)); an += .25 * hump(t, 14, 14.9) * math.sin(20 * t)
        c.save(); c.translate(s * 42 - yw * 5, -10); c.scale(s, 1); c.rotate(an); e = lambda c: spl(c, [(-4, -9), (16, -15), (38, -12), (50, 0), (38, 11), (14, 11), (-4, 8)]); outline(c, [e], hx('#4A342D'), 2); fill(c, e, FA); fill(c, lambda c: spl(c, [(6, -4), (20, -8), (38, -5), (42, 1), (32, 5), (12, 5)]), hx('#D79C8C')); c.restore()
    far = -1 if yw < 0 else 1; ear(far)
    wool(c, [(-36, -6, 20), (-38, -30, 20), (-20, -50, 21), (4, -56, 21), (28, -46, 21), (40, -24, 20), (38, 2, 19), (0, -20, 42)])
    ear(-far); fc = lambda c: spl(c, [(x + fx + (yw * 7 * cl((y + 10) / 50)), y) for x, y in sym([(0, 48), (17, 45), (30, 28), (36, 4), (32, -20), (18, -34), (0, -37)])]); outline(c, [fc], hx('#4A342D'), 2); shade(c, fc, FA, fx, 2, 46, off=(-3, -5), lt=.25, dk=.15, a=.12)
    mz = lambda c: ell(c, yw * 24, 28, 22, 16.5); c.save(); c.new_path(); fc(c); c.clip(); fill(c, mz, mix(FA, hx('#F3D3BE'), .55))
    for s in (-1, 1): soft(c, fx + s * 25, 17, 13, 9, hx('#F07F72'), .75 + .2 * G['hot'])
    c.restore()
    wool(c, [(fx * .6 - 24, -38, 13), (fx * .6 - 6, -35, 14), (fx * .6 + 13, -37, 14), (fx * .6 + 28, -36, 12)]); fill(c, lambda c: ell(c, fx * .5, -45, 34, 11), hx('#FFFDF6'))
    lk = [(fx * .5 - 3, -52)] + [(x + 5 * w, y) for x, y in spiral(fx * .5 + 2 + 3 * w, -72, 14, 3, 2.2, 7.4, 14)]; T = lambda c: ribbon(c, lk, lambda u: lerp(9, 3, u)); outline(c, [T], WOO, 2.2); fill(c, T, hx('#FFFBF0'))
    for s in (-1, 1):
        ex = yw * 18 + s * (16.5 - 1.5 * abs(yw)); o = max(G['open'], G['openr']) if s == -1 else G['open']; eye(c, ex, -3, 8.4, 11.2, G['look'], o, G['happy'], G['big'], rim=hx('#FFFBF2')); brow(c, ex + s, -21 - 5 * G['brow'] + 4 * max(0, -G['ba']) - (4 * G['openr'] if s == -1 else 0), 8.5, s, G['ba'] * .8, hx('#3E2A24'), 5)
    mx, my = yw * 27, 32; mouth(c, mx, my, 9.5, G['smile'], G['grin'], 2.8, hx('#3E2A24'))
    if G['tongue'] > .05: q = G['tongue']; tg = lambda c: spl(c, [(mx - 6, my + 3), (mx + 6, my + 3), (mx + 7.5, my + 4 + 12 * q), (mx, my + 6 + 17 * q), (mx - 7.5, my + 4 + 12 * q)]); outline(c, [tg], hx('#B4545C'), 1.5); fill(c, tg, hx('#F58F94')); line(c, [(mx, my + 5), (mx, my + 3 + 11 * q)], hx('#D96C76'), 1.8)
    nx = yw * 30; fill(c, lambda c: spl(c, [(nx - 9, 17), (nx, 14.5), (nx + 9, 17), (nx + 5, 23), (nx, 25.5), (nx - 5, 23)]), hx('#4A2E2E')); fill(c, lambda c: ell(c, nx - 3, 17.8, 3, 1.5), WHITE, .6)
    for i, (sx, sy, t0) in enumerate(((36, -22, 10.55), (-45, -24, 10.85))):      # two drops of sweat, gone with the breeze
        a = ss(t, t0, t0 + .25) * (1 - ss(t, 12.92 + .1 * i, 13.15 + .1 * i)); d = 12 * (((t - t0) / 1.2) % 1) if t < 12.9 else 6
        if a > .02: q = 1.25 * a; c.save(); c.translate(sx + 22 * ss(t, 12.9, 13.2), sy + d); dr = lambda c: (c.new_sub_path(), c.move_to(0, -13 * q), c.curve_to(3 * q, -5 * q, 8 * q, 0, 8 * q, 5 * q), c.curve_to(8 * q, 15 * q, -8 * q, 15 * q, -8 * q, 5 * q), c.curve_to(-8 * q, 0, -3 * q, -5 * q, 0, -13 * q), c.close_path()); outline(c, [dr], hx('#4C9CC4'), 1.8); fill(c, dr, hx('#A9E2F7')); fill(c, lambda c: ell(c, -3, 4, 2, 3.4), WHITE, .9); c.restore()


# ---------- air
def streams(c, t, front):
    w = wind(t); a = cl((w - .25) / .5)
    if a <= 0 or t > 12 and t < 14.5: return
    mx, my = mouth_tip(t)
    for i, (dy, up, sp, ph) in enumerate(((-96, -40, 2, .0), (-30, -14, 2, .42), (30, 8, 3, .21), (84, 30, 2, .67), (126, 46, 3, .85), (-60, -26, 3, .55), (60, 20, 2, .12), (-120, -48, 3, .3), (105, 38, 2, .44), (0, 0, 3, .75))):
        if (i % 2 == 0) == front: continue
        P = [(mx, my + up * .12), (mx + 50 + up * .3, my + 92 + up * .8), (mx + 150, 1120 + dy * .62), (600, 1172 + dy * .9), (840, 1168 + dy), (1120, 1150 + dy * 1.08)]; u = (t / 1.8 * sp + ph) % 1 * 1.45
        streak(c, P, u - .36, u, 4.2 + 2 * cl(w), .72 * a)
def suck(c, t):                                                   # air drawn into the big breath
    for a0, b0, g in ((3.0, 3.28, .7), (3.98, 4.28, .8), (15.02, 15.74, 1.)):
        if a0 < t < b0:
            mx, my = mouth_tip(t); mx -= 20; e = hump(t, a0, b0) * g
            for i, (dx, dy) in enumerate(((330, -60), (350, 90), (270, 250), (150, 330), (380, 180))): u = ((t - a0) * 2.6 + i * .23) % 1; P = [(mx + dx, my + dy), (mx + dx * .6, my + dy * .75), (mx + dx * .25, my + dy * .22), (mx, my)]; streak(c, P, u * 1.3 - .35, u * 1.3, 4.5, .75 * e)
BREEZE = [(392, 826), (404, 930), (420, 1020), (510, 1052), (610, 1112), (710, 1172), (780, 1160), (830, 1104), (892, 1092), (925, 1130), (900, 1164), (868, 1150)]
def breeze(c, t):
    for t0, o in ((12.58, 0), (12.9, 10), (13.2, -8)):
        u = (t - t0) / .95
        if 0 < u < 1.35: streak(c, [(x, y + o * min(1, i / 2)) for i, (x, y) in enumerate(BREEZE)], u - .36, u, 4.6, .92)
LV = np.random.default_rng(11); LEAF = [(LV.uniform(0, 1), LV.uniform(900, 1420), LV.integers(7, 11), LV.uniform(12, 20), LV.uniform(0, 1), ('#F2A65A', '#8CC95E', '#E9C14D', '#6FB85A')[i % 4]) for i in range(13)]
def leaves(c, t):
    a = cl((wind(t) - .12) / .4) * (not 12 < t < 14.5)
    if a <= .01: return
    for x0, y0, laps, q, ph, col in LEAF:
        u = (x0 + laps * blown(t)) % 1; x = -40 + 1160 * u; y = y0 + 60 * (.5 - u) * 2 * 0 + 42 * math.sin(2 * math.pi * (u * 1.5 + ph)); an = 2 * math.pi * (ph + u * 3); e = a * min(1, u * 9, (1 - u) * 9)
        c.save(); c.translate(x, y); c.rotate(an); c.scale(1, .55 + .45 * math.sin(an * 2)); p = lambda c: (c.new_sub_path(), c.move_to(-q, 0), c.curve_to(-q * .4, -q * .8, q * .5, -q * .7, q, 0), c.curve_to(q * .5, q * .7, -q * .4, q * .8, -q, 0), c.close_path()); k = hx(col); c.new_path(); p(c); rgb(c, mix(k, SHADE, .3), e); c.set_line_width(3); c.stroke(); fill(c, p, k, e); line(c, [(-q * 1.3, 0), (q * .7, 0)], mix(k, SHADE, .3), 2, e); c.restore()
GR = np.random.default_rng(21); TUFTS = sorted([(GR.uniform(-10, 1090), 1352 + 540 * GR.uniform() ** .9, GR.uniform(0, 1), GR.uniform() < .5) for _ in range(78)] + [(x, y, i * .13, i % 2 == 0) for i, (x, y) in enumerate(((106, 1344), (140, 1350), (262, 1348), (296, 1342), (800, 1342), (826, 1348), (868, 1346), (640, 1344), (700, 1350), (930, 1340)))], key=lambda p: p[1])
def blades(c, t):
    w = wind(t)
    for x, y, ph, li in TUFTS: k = (y - 1330) / 590; s = .95 + 1.25 * k; tuft(c, x, y, s, hx('#A5DC82') if li else hx('#5FA755'), .95, (10 * w + (1.5 + 2.6 * abs(w)) * cyc(t, 30 if ph < .5 else 20, ph - x / 900)) * s)
    for i in range(30):                                           # tall grass along the bottom edge
        x = -20 + 39 * i; ph = (i * .37) % 1; h = 70 + 46 * ((i * 7) % 5) / 4; sw = (34 * w + (4 + 7 * abs(w)) * cyc(t, 20, ph - x / 900)); y = H + 30
        fill(c, lambda c: (c.new_sub_path(), c.move_to(x - 10, y), c.curve_to(x - 8, y - h * .5, x + sw * .4, y - h * .9, x + sw, y - h - 26), c.curve_to(x + sw * .5 + 9, y - h * .7, x + 12, y - h * .4, x + 12, y), c.close_path()), hx(('#4C9450', '#5FA755', '#74B960')[i % 3]))
def beams(c, t, A):
    b = kf(t, (6.4, 0), (6.9, .8), (9.2, .8), (10.6, 1.25), (11.6, 1.25), (12.2, .3), (15.8, .25), (16.2, 0))
    if b < .01: return
    for i, (x, w_) in enumerate(((330, 90), (480, 120), (640, 90), (830, 80))):
        a = b * .30 * (.8 + .2 * math.sin(2 * math.pi * t / 1.5 + i * 2)); g = cairo.LinearGradient(A['x'], A['y'], x, 1360); r_ = (A['R'] + 20) / math.hypot(x - A['x'], 1360 - A['y']); g.add_color_stop_rgba(0, *hx('#FFF3B8'), 0); g.add_color_stop_rgba(r_, *hx('#FFF3B8'), 0); g.add_color_stop_rgba(r_ + .14, *hx('#FFF3B8'), a); g.add_color_stop_rgba(.75, *hx('#FFF3B8'), a * .6); g.add_color_stop_rgba(1, *hx('#FFF3B8'), 0); c.new_path(); c.move_to(A['x'] - 30, A['y']); c.line_to(A['x'] + 30, A['y']); c.line_to(x + w_, 1360); c.line_to(x - w_, 1360); c.close_path(); c.set_source(g); c.fill()
    soft(c, 500, 1250, 360, 190, hx('#FFF1B0'), .5 * min(1, b))


def puff(c, t, t0, x, y, s, n=7, col=WHITE, dur=.55, up=.5, seed=0):
    u = (t - t0) / dur
    if not 0 <= u < 1: return
    e = 1 - (1 - u) ** 2.4; c.push_group()
    for i in range(n):
        a = math.pi * (i + .5) / n; r = s * (.45 + .75 * e) * (1 + .18 * math.sin(i * 2.4 + seed)); q = s * .24 * (1 - .75 * u) * (1 + .3 * math.sin(i * 1.7 + seed))
        fill(c, lambda c: ell(c, x + r * 1.35 * math.cos(a), y - r * up * math.sin(a), q, q * .9), mix(col, hx('#C9B98A'), .22))
        fill(c, lambda c: ell(c, x + r * 1.35 * math.cos(a) - q * .1, y - r * up * math.sin(a) - q * .14, q * .88, q * .78), col)
    c.pop_group_to_source(); c.paint_with_alpha(.85 * (1 - u) ** 1.2)

# ---------- reminder icons (no lettering, no logo)
def icon_env(t, a, b): return ss(t, a, a + .16), 1 - ss(t, b - .28, b)
def pop(u): return 1 + .22 * math.exp(-7 * u) * math.sin(15 * u) - math.exp(-16 * u) if u > 0 else 0.
def bell_icon(c, t, a, b, d, swings):
    if not a <= t < b: return
    s = max(.01, pop(t - a)) * d / 130; al = 1 - ss(t, b - .28, b); c.push_group(); c.save(); c.translate(300, 225); c.scale(s, s)
    soft(c, 0, 12, 84, 82, hx('#5A3040'), .5); g = cairo.RadialGradient(-20, -28, 5, 0, 0, 68); g.add_color_stop_rgb(0, *hx('#FF7468')); g.add_color_stop_rgb(1, *hx('#E0323C')); fill(c, lambda c: ell(c, 0, 0, 65, 65), hx('#FFFFFF')); c.new_path(); ell(c, 0, 0, 59.5, 59.5); c.set_source(g); c.fill()
    u = cl((t - a - .35) / (.52 * swings)); w = .42 * math.sin(2 * math.pi * swings * u) * (1 - .45 * u) if 0 < u < 1 else 0.
    c.translate(0, -30); c.rotate(w); c.save(); c.rotate(-1.7 * w); fill(c, lambda c: ell(c, 0, 58, 9.5, 9.5), WHITE); c.restore()
    fill(c, lambda c: ell(c, 0, -5, 6, 6), WHITE)
    c.new_path(); c.move_to(-37, 51); c.curve_to(-26, 40, -27, 29, -25, 18); c.curve_to(-23, 1, -11, -4, 0, -4); c.curve_to(11, -4, 23, 1, 25, 18); c.curve_to(27, 29, 26, 40, 37, 51); c.close_path(); rgb(c, WHITE); c.fill_preserve(); c.set_line_width(5); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    c.restore(); c.pop_group_to_source(); c.paint_with_alpha(al)
def like_icon(c, t, a, b):
    if not a <= t < b: return
    f = ss(t, a + .55, a + .85); s = max(.01, pop(t - a)) * (1 + .16 * hump(t, a + .6, a + .95)) * 1.0; al = 1 - ss(t, b - .28, b)
    def hand(c):
        c.new_sub_path(); c.move_to(-24, 54); c.curve_to(-27, 54, -28, 52, -28, 49); c.line_to(-28, -3); c.curve_to(-28, -7, -26, -9, -24, -12); c.curve_to(-12, -26, -7, -36, -7, -50); c.curve_to(-7, -62, 13, -62, 15, -44); c.curve_to(16, -34, 13, -24, 10, -14)
        c.line_to(42, -14); c.curve_to(57, -14, 59, 4, 49, 9); c.curve_to(56, 14, 54, 26, 45, 28); c.curve_to(49, 34, 46, 43, 38, 44); c.curve_to(39, 50, 34, 54, 27, 54); c.close_path()
    cuff = lambda c: (c.new_sub_path(), c.arc(-44, 0, 8, math.pi, 1.5 * math.pi), c.arc(-41, 0, 8, 1.5 * math.pi, 2 * math.pi), c.arc(-41, 47, 8, 0, .5 * math.pi), c.arc(-44, 47, 8, .5 * math.pi, math.pi), c.close_path())
    c.push_group(); c.save(); c.translate(780, 225); c.scale(s, s); c.rotate(-.14 * hump(t, a + .5, a + 1.0)); soft(c, 0, 10, 88, 84, hx('#7A5030'), .32); ink = hx('#5B4436')
    outline(c, [hand, cuff], ink, 5.5)
    for p in (hand, cuff):
        fill(c, p, WHITE); c.save(); c.new_path(); p(c); c.clip(); g = cairo.LinearGradient(0, -60, 0, 56); g.add_color_stop_rgb(0, *hx('#FFD166')); g.add_color_stop_rgb(1, *hx('#F6A21E')); y = lerp(62, -66, f); c.rectangle(-70, y, 140, 140); c.set_source(g); c.fill(); c.restore()
    for y in (10, 28): line(c, [(26, y + (0 if y == 10 else 1)), (46, y)], ink, 3.4, .75)
    c.restore(); c.pop_group_to_source(); c.paint_with_alpha(al)

# ---------- frame
def frame(t):
    t = t % DUR if t >= DUR else t
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); c = cairo.Context(s); z = 1 + kf(t, (2.0, 0), (4.5, .04), (6.0, 0), (13.8, 0), (14.5, -.03), (15.0, 0)); k = kf(t, (0, 3.5), (.6, 6), (1.5, 0), (17.2, 0), (18, 3.5)) + 7 * (math.exp(-7 * (t - 15.83)) if 15.83 < t < 16.6 else 0)
    c.translate(k * cyc(t, 70) * .7 + 500, k * .6 * cyc(t, 90, .2) + 1180 if z > 1 else k * .6 * cyc(t, 90, .2) + 960); c.scale(z, z); c.translate(-500, -1180 if z > 1 else -960); h = heat(t); w = wind(t); A = sun_pose(t); dr = 26 * cyc(t, 1)
    c.get_source(); put(c, C['sky'])
    if 0 < h: put(c, C['warm'], a=cl(h / .42))
    if h > .45: put(c, C['hot'], a=cl((h - .45) / .55))
    put(c, C['cl'][0], dr); put(c, C['cl'][1], 20 * cyc(t, 1, .3)); R = A['R'] * (2.5 + .9 * h); soft(c, A['x'], A['y'], R, R, hx('#FFF2B8'), .55 + .3 * h); c.save(); c.rectangle(0, 0, W, 756); c.clip(); sun(c, A, t); c.restore(); put(c, C['sc'], 5 * cyc(t, 10) + 9 * max(0, w) + 16 * ring(t, 16.5, 2, 5) * (t < 17.9), 3 * cyc(t, 20) + 10 * ring(t, 16.45, 2.2, 5) * (t < 17.9)); put(c, C['land']); beams(c, t, A); put(c, C['bush'])
    if h > .6:                                                    # light heat haze above the ground
        s.flush(); q = ss(h, .6, 1); a = np.ndarray((H, s.get_stride() // 4, 4), np.uint8, s.get_data()); ys = np.arange(1010, 1330); e = np.sin(np.pi * (ys - 1010) / 320); mx = np.arange(W, dtype=np.float32)[None] + (q * 2.6 * e * np.sin(ys / 13. + 2 * np.pi * t / .9))[:, None].astype(np.float32); my = np.repeat((ys - 1010 + .0)[:, None].astype(np.float32), W, 1); a[1010:1330, :W] = cv2.remap(a[1010:1330, :W].copy(), np.broadcast_to(mx, my.shape).copy(), my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); s.mark_dirty()
    put(c, C['stone']); G = geo(lamb_pose(t)); streams(c, t, False); flower_big(c, t); shadow(c, G['x'] + 14, GY + 2, 172 - .6 * G['hop'], 21, .75 - .004 * G['hop'])
    if STONE0 <= t < STONE1: P, fly = cape(G, t); draw_cape(c, P, fly, t); button(c, P, t)
    for a, x in ((.16, 590), (.6, 600), (1.05, 610)): puff(c, t, a, x, GY, 42, 5, hx('#EAF6CF'), .4, .5, a)
    for a, x, q in ((2.84, 545, 110), (7.68, 540, 90), (10.5, 505, 100), (14.28, 500, 80), (14.62, 500, 80), (14.9, 500, 60), (8.64, 200, 70)): puff(c, t, a, x, GY + 2, q, 7, hx('#F3FBE0'), .45, .4, a)
    lamb(c, G, t)
    blades(c, t); streams(c, t, True); suck(c, t); breeze(c, t); leaves(c, t)
    V = wind_pose(t); wind_char(c, V, t)
    if 5.18 < t < 5.95: mx, my = V['x'] + 96, V['y'] + 62; [puff(c, t, 5.2 + .2 * i, mx + 34 * i * .8, my + 26 * i, 26 - 5 * i, 4, WHITE, .5, .6, i) for i in range(3)]
    if h > 0: c.set_operator(cairo.OPERATOR_MULTIPLY); rgb(c, mix(WHITE, (1., .935, .79), h)); c.paint(); c.set_operator(cairo.OPERATOR_OVER)
    c.identity_matrix(); bell_icon(c, t, 7.2, 9.0, 120, 2); like_icon(c, t, 13.0, 14.8); bell_icon(c, t, 15.7, 17.3, 110, 1)
    s.flush(); a = np.ndarray((H, s.get_stride() // 4, 4), np.uint8, s.get_data()); return a[:, :W, 2::-1].copy()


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
    def chirp(k, L=.09, b=.2): return sweep(lambda u: m(k) * (1 + b * np.sin(np.pi * u)), L, 0, .012, .03)
    def flap(L=.16, hi=1500): x = ax(L); return (noise(L, 110, hi) * np.exp(-x * 26) + .6 * thump(140, 80, L, 30)) * ed(x, L, .006)
    def swell(L, lo, hi, p=1.): x = ax(L); return noise(L, lo, hi) * np.sin(np.pi * np.clip(x / L, 0, 1)) ** p
    # the wind itself: three noise bands and a soft whistle, all driven by wind(t)
    t = np.arange(n) / SR; wt = np.interp(t, _tt, [max(0., wind(x)) for x in _tt]); gate = 1 - ((t > 12.4) & (t < 14.2)); wv = wt * gate
    def loopnoise(lo, hi): f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 1); y = np.fft.irfft(np.fft.rfft(r.standard_normal(n)) / (1 + (f / hi) ** 4) / (1 + (lo / f) ** 4), n); return y / y.std()
    for ch in (0, 1):
        wob = 1 + .25 * np.sin(2 * np.pi * (12 * t / DUR + .2 * ch)) + .12 * np.sin(2 * np.pi * (31 * t / DUR)); dry[ch] += .030 * loopnoise(160, 520) * wv ** 1.1 * wob + .021 * loopnoise(480, 1100) * wv ** 1.6 * wob + .008 * loopnoise(1300, 3200) * wv ** 2.2 + .0035 * loopnoise(180, 650)
    fq = 330 + 190 * wv + 45 * np.sin(2 * np.pi * 14 * t / DUR) + 18 * np.sin(2 * np.pi * 47 * t / DUR); ph = 2 * np.pi * np.cumsum(fq) / SR; ph += (2 * np.pi * np.ceil(ph[-1] / 2 / np.pi) - ph[-1]) * t / DUR; wh = np.sin(ph) * .020 * wv ** 2
    for ch in (0, 1): dry[ch] += wh; wet[ch] += wh * .6
    for a, k, pan in ((6.35, 98, .7), (7.9, 100, -.7), (12.3, 97, .6), (15.3, 100, .7)):
        for j in range(3): put(chirp(k, .07, .13), a + .13 * j, pan, .012, 1.6)
    # 1 cape flapping while it flies, hooves slipping
    for i in range(7): put(flap(), .05 + .3 * i, .25, .15 if i < 6 else .09)
    for i in range(4): put(flap(), 16.85 + .3 * i, .25, .07 + .03 * i)
    for a in (.14, .57, 1.02): put(swell(.26, 900, 4200, .7), a, .1, .11); put(wood(520, .08, 60), a + .02, .05, .10); put(wood(470, .08, 60), a + .2, .1, .09)
    put(thump(150, 80, .2, 22), 1.38, .1, .22)
    # 2 tug, sit, two gusts, squeezes, deflate
    put(sweep(lambda u: 420 + 260 * u, .14), 2.2, .1, .07); put(swell(.34, 700, 3000), 2.44, .1, .12); put(flump(), 2.82, .05, .42); put(sweep(lambda u: 300 - 90 * u, .16), 2.9, .05, .07)
    for a, L, g in ((3.0, .3, .10), (3.98, .3, .13), (15.02, .74, .22)): put(noise(L, 500, 2600) * (ax(L) / L) ** 1.6 * ed(ax(L), L, .02, .05), a, -.5, g); put(sweep(lambda u: 260 + 260 * u ** 1.4, L, .01, .1, .04), a, -.5, .035)
    for a, g in ((3.32, .32), (4.33, .46), (15.79, .60)): put(poof(.6), a, -.35, g); put(thump(130, 52, .5, 10), a, -.3, g * .8)
    for a, g, f0 in ((3.5, .15, 46), (4.55, .20, 58)): put(creak(lambda u: f0 + 40 * u, .32), a, .05, g); put(sweep(lambda u: 520 + 330 * u, .22), a + .05, .05, .045)
    x = ax(.85); put(sweep(lambda u: 360 * (1 - .62 * u ** .7), .8, .07, .02, .3), 5.2, -.45, .10); put(noise(.85, 250, 1700) * np.exp(-x * 3.2) * (.6 + .4 * np.sign(np.sin(2 * np.pi * 26 * x * (1 - .25 * x)))) * ed(x, .85, .01, .2), 5.2, -.45, .17); put(wood(1500, .06, 85), 5.54, .05, .11)
    # 3 sunrise, soft chord, marimba
    for i, k in enumerate((60, 64, 67, 72, 76)): put(bell(k + 12, 1.8), 6.08 + .11 * i, .4 - .1 * i, .055, 1.)
    def pad(ks, L): x = ax(L); return sum(np.sin(2 * np.pi * m(k) * x) + .6 * np.sin(2 * np.pi * m(k) * 1.004 * x) + .2 * np.sin(4 * np.pi * m(k) * x) for k in ks) * np.sin(np.pi * np.clip(x / L, 0, 1)) ** .8
    put(pad((48, 55, 64, 67), 2.0), 6.3, 0, .030, .8); put(pad((53, 60, 65, 69), 1.5), 7.9, 0, .028, .8)
    for i, k in enumerate((72, 76, 79, 84, 81, 79, 77, 81, 84, 79)): put(marimba(k), 6.6 + .25 * i, .2, .17, .6); put(marimba(k - 24 + (k % 3)) if False else marimba((48, 55, 53, 48, 52)[i // 2], .9), 6.6 + .25 * i, -.2, .15, .5) if i % 2 == 0 else None
    put(bell(84), 7.45, -.3, .11, 1.); put(bell(91), 7.46, -.3, .04, 1.)
    for i in range(4): put(wood(540 + 60 * (i % 2), .07, 65), 7.74 + .08 * i, .1, .10)
    put(swell(.2, 600, 2600), 7.98, .05, .11); put(swell(.34, 400, 2400), 8.3, -.2, .15); put(sweep(lambda u: 480 + 420 * np.sin(np.pi * u), .3), 8.32, -.2, .05); put(flap(.28, 1100), 8.64, -.5, .48); put(flump(.22), 8.64, -.5, .2)
    for i, k in enumerate((83, 86, 88)): put(chirp(k), 8.76 + .13 * i, .05, .05)
    # 4 showing off: rising steps, cicada, wilting slide, hush
    for a, k in ((9.22, 67), (9.74, 71), (10.24, 75)): put(sweep(lambda u: m(k) * (1 + .22 * u), .36, .01, .04, .1), a, .4, .085); put(pluck(k, .9, .7), a + .02, .4, .13)
    x = ax(1.9); cic = noise(1.9, 4200, 7000) * (.5 + .5 * np.sin(2 * np.pi * 31 * x)) ** 2 * np.sin(np.pi * x / 1.9); put(cic, 9.6, -.5, .050); put(cic[::-1], 9.64, .6, .042)
    put(sweep(lambda u: 620 - 400 * u ** .8, .95, .03, .04, .25), 10.1, .5, .10); put(flump(.22), 10.48, .05, .26)
    for a in (10.95, 11.2): put(swell(.12, 900, 3200), a, .05, .05)
    put(sweep(lambda u: 480 - 110 * u, .20, 0, .02, .07), 11.52, .4, .13); put(sweep(lambda u: 560 - 260 * u, .42, .02, .03, .15), 11.66, .4, .08)
    # 5 please, nod, a thread of cool air, recovery, three laughs, pop
    put(sweep(lambda u: 420 + 150 * u, .2, .01), 12.0, .4, .07); put(sweep(lambda u: 250 + 50 * np.sin(2 * np.pi * u), .24, 0, .03, .08), 12.26, -.5, .10)
    put(swell(1.35, 900, 3400, .8), 12.55, -.1, .11); put(sweep(lambda u: 700 + 160 * np.sin(np.pi * u), 1.2, .01, .3, .4), 12.6, -.1, .022, 1.)
    for a, k in ((12.95, 79), (13.3, 83), (13.65, 88)): put(bell(k, 1.8), a, .3, .10, 1.); put(marimba(k - 12), a, .1, .17, .5)
    put(sweep(lambda u: 380 + 420 * u ** 1.5, .5, .01, .1, .08), 13.28, .5, .06); put(sweep(lambda u: 500 + 700 * u, .09, 0, .005, .04), 13.66, .35, .13)
    for b, pan, L, i0 in ((84, .05, .08, 0), (72, .45, .1, 1), (64, -.5, .11, 2)):
        for j in range(5): put(chirp(b + (0, 2, 1, 3, 0)[j], L, .22), 14.0 + .04 * i0 + .165 * j, pan, .06 if b > 80 else .085)
    for a, k in ((13.98, 60), (14.18, 64), (14.34, 67), (14.52, 64), (14.68, 72)): put(marimba(k), a, 0, .20, .5); put(marimba(k + 12), a + .1, .2, .11, .5)
    for a in (14.28, 14.62, 14.9): put(flump(.16), a, .05, .2)
    # 6 big puff: sun tumbles, cape flies home
    put(sweep(lambda u: 760 - 430 * u, .5, .05, .02, .12), 15.95, .45, .10); put(flap(.2, 1300), 16.02, -.4, .28); put(swell(.5, 300, 2000), 16.05, -.1, .15); put(sweep(lambda u: 420 + 520 * np.sin(np.pi * u), .5), 16.06, -.1, .05); put(flap(.28, 1100), 16.56, .05, .50); put(flump(.2), 16.5, .5, .15)
    put(bell(84), 16.05, -.3, .09, 1.); put(bell(91), 16.06, -.3, .035, 1.); put(pluck(55, .6, .5), 16.72, .05, .13); put(pluck(54, .7, .5), 16.9, .05, .13)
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
        print('s/frame', (time.time() - T0) / len(L)); q = [cv2.resize(im[140:1480], (540, 670), interpolation=cv2.INTER_AREA) for im in ims]; q += [q[0] * 0] * (-len(q) % 3)
        cv2.imwrite(D + 'stills.png', np.vstack([np.hstack(q[i:i + 3]) for i in range(0, len(q), 3)])[..., ::-1])
    if mode == 'seq':
        a, b, st = map(float, sys.argv[2:5]); x0, y0, x1, y1 = map(int, sys.argv[5:9]) if len(sys.argv) > 8 else (0, 480, 1080, 1480); q = [cv2.resize(frame(v)[y0:y1, x0:x1], None, fx=390 / (x1 - x0), fy=390 / (x1 - x0), interpolation=cv2.INTER_AREA) for v in np.arange(a, b, st)]; q += [q[0] * 0] * (-len(q) % 5)
        cv2.imwrite(D + 'seq.png', np.vstack([np.hstack(q[i:i + 5]) for i in range(0, len(q), 5)])[..., ::-1])
    if mode == 'loop':                                           # the unwrapped pose at 18 s against 0 s, then the jump between neighbours
        for f in (wind_pose, sun_pose, lamb_pose): a, b = f(0.), f(18. - 1e-9); print(f.__name__, {k: (a[k], b[k]) for k in a if np.abs(np.array(a[k], float) - np.array(b[k], float)).max() > 1e-3})
        a, b = frame(0.), frame(18. - 1e-7); print('frame 540 (unwrapped) vs 0: max diff', int(np.abs(a.astype(int) - b).max())); q = [fr(i).astype(int) for i in (537, 538, 539, 0, 1, 2)]; print('mean step', [round(float(np.abs(x - y).mean()), 2) for x, y in zip(q, q[1:])])
    if mode == 'video':
        import multiprocessing as mp, shutil
        tmp = D + 'tmp_video.mp4'; p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', D + 'audio.wav', '-map', '0:v', '-map', '1:a',
            '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-maxrate', '14M', '-bufsize', '28M', '-g', '60', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
            '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-t', '18', '-movflags', '+faststart', tmp], stdin=subprocess.PIPE)
        with mp.get_context('fork').Pool(2) as pool:
            for i in range(0, N, 24):
                for b in pool.map(_pool, range(i, min(N, i + 24)), chunksize=2): p.stdin.write(b)
                if i % 120 == 0: print(i, round(time.time() - T0), flush=True)
        p.stdin.close(); assert p.wait() == 0; shutil.move(tmp, OUT); print('DONE', round(time.time() - T0), flush=True)
