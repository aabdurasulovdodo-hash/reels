# -*- coding: utf-8 -*-
"""Ajabo Short: Sakkizoyoqning 3 yuragi va ko‘k qoni.  usage: render.py still T [T..] | audio | video"""
import sys, os, math, subprocess
import numpy as np, cairo
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
from scipy.interpolate import PchipInterpolator

W, H, FPS, DUR = 1080, 1920, 30, 26.0
N = int(FPS * DUR)
D = '/tmp/yt_sakkiz/'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '2026-12-27_sakkizoyoq.mp4')
FONT = '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
rng = np.random.default_rng(7)
NB = '\u00a0'
SC = [0, 3.2, 6.4, 9.2, 12.6, 16.2, 19.4, 23.0, 26.0]
CAPS = [
    "Uning *3~ta~yuragi*|bor, qoni *ko‘k*",
    "Sakkizoyoqning|ikki yuragi qonni|*jabralarga* haydaydi",
    "Jabralarda qon|*kislorod* oladi",
    "Uchinchisi qonni|*butun tanaga*|tarqatadi",
    "Qonidagi oqsilda|temir emas, *mis* bor",
    "Kislorod olganda|qon *ko‘k* tusga kiradi",
    "Keskin suzganda asosiy|yuragi qisqa muddatga|*to‘xtashi mumkin*",
    "Dengizda shunday|bir jonzot bor…",
]
CAPS = [s.replace('~', NB) for s in CAPS]
TAU = 2 * math.pi
PALE, COB, COBL = (.84, .92, .97), (.10, .27, .95), (.42, .62, 1.0)   # blood before / after oxygen
AMB = (1., .71, .24)


# ---------- helpers
def cl(x, a=0., b=1.): return max(a, min(b, x))
def ss(t, a, b):
    x = cl((t - a) / (b - a)); return x * x * x * (x * (6 * x - 15) + 10)
def lerp(a, b, x): return a + (b - a) * x
def win(t, a, b, f=.4):  # crossfade window centred on the cuts
    return ss(t, a - f / 2, a + f / 2) * (1 - ss(t, b - f / 2, b + f / 2))
def keys(t, ks):  # ks: (t0,t1,value) moves; first is the start value
    v = ks[0]
    for a, b, nv in ks[1:]:
        v = lerp(v, nv, ss(t, a, b))
    return v


def surf_from(rgb, alpha=None):
    """float rgb (straight, 0..1) + alpha -> cairo surface"""
    h, w = rgb.shape[:2]
    a = np.ones((h, w)) if alpha is None else np.clip(alpha, 0, 1)
    out = np.empty((h, w, 4), np.uint8)
    p = np.clip(rgb, 0, 1) * a[..., None]
    out[..., 0] = p[..., 2] * 255 + .5; out[..., 1] = p[..., 1] * 255 + .5
    out[..., 2] = p[..., 0] * 255 + .5; out[..., 3] = a * 255 + .5
    s = cairo.ImageSurface.create_for_data(out, cairo.FORMAT_ARGB32, w, h, w * 4)
    return s
STATIC = [True]


def fbm(h, w, sig, seed):
    r = np.random.default_rng(seed); o = np.zeros((h, w)); amp = 1
    while sig > 1.2:
        n = gaussian_filter(r.standard_normal((h, w)), sig, mode=('nearest', 'wrap'))
        o += amp * n / n.std(); amp *= .55; sig /= 2
    return o / o.std()


# ---------- text
def text_img(lines, size, col=(255, 255, 255), acc=(255, 180, 62), lh=1.16, shadow=True, maxw=900):
    while True:
        f = ImageFont.truetype(FONT, size)
        ws = [f.getlength(l.replace('*', '')) for l in lines]
        if max(ws) <= maxw: break
        size -= 1
    asc = int(size * 1.05); pad = 60
    h = int(size * lh * len(lines)) + 2 * pad; w = int(max(ws)) + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        x = (w - ws[i]) / 2; y = pad + int(size * lh * i) + int(size * .93)
        on = False
        for k, part in enumerate(l.split('*')):
            if part:
                d.text((x, y), part, font=f, fill=(acc if k % 2 else col) + (255,), anchor='ls')
                x += f.getlength(part)
    a = np.asarray(im).astype(float) / 255
    if shadow:
        sa = gaussian_filter(a[..., 3], 12) * .9 + gaussian_filter(a[..., 3], 3) * .5
        sa = np.clip(sa, 0, .85)
        A = a[..., 3] + sa * (1 - a[..., 3])
        base = np.array([.02, .03, .10])
        rgb = (a[..., :3] * a[..., 3:] + base * (sa * (1 - a[..., 3]))[..., None]) / np.maximum(A, 1e-4)[..., None]
        return surf_from(rgb, A), w, h, size
    return surf_from(a[..., :3], a[..., 3]), w, h, size


_tc = {}
def text(c, s, size, x, y, col=(255, 255, 255), al=1., shadow=True):
    if al <= .003: return
    k = (s, size, col, shadow)
    if k not in _tc:
        st = STATIC[0]; STATIC[0] = True
        r = text_img([s], size, col, shadow=shadow); STATIC[0] = st; _tc[k] = r
    sf, w, h, _ = _tc[k]
    c.set_source_surface(sf, round(x - w / 2), round(y - h / 2)); c.paint_with_alpha(al)


def mix(a, b, x): return tuple(p + (q - p) * x for p, q in zip(a, b))
def lin(c, x0, y0, x1, y1, st):
    g = cairo.LinearGradient(x0, y0, x1, y1); [g.add_color_stop_rgba(o, *col) for o, col in st]; c.set_source(g)
def rad(c, x, y, r, st, fx=None, fy=None):
    g = cairo.RadialGradient(x if fx is None else fx, y if fy is None else fy, 0, x, y, r); [g.add_color_stop_rgba(o, *col) for o, col in st]; c.set_source(g)
def glow(c, x, y, r, col, a):
    if a <= .003: return
    rad(c, x, y, r, [(0, (*col, a)), (.3, (*col, a * .55)), (.6, (*col, a * .17)), (1, (*col, 0))]); c.arc(x, y, r, 0, 7); c.fill()
def poly(c, P, close=False):
    c.move_to(*P[0])
    for q in P[1:]: c.line_to(*q)
    if close: c.close_path()
def bez(p0, p1, p2, p3, n=30):
    u = np.linspace(0, 1, n)[:, None]; p0, p1, p2, p3 = map(np.array, (p0, p1, p2, p3))
    return (1 - u) ** 3 * p0 + 3 * u * (1 - u) ** 2 * p1 + 3 * u * u * (1 - u) * p2 + u ** 3 * p3
def arclen(P): return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
def at(P, L, s): return np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])


# ---------- sea
def make_sea():
    y = np.linspace(0, 1, H)[:, None]; ks = (0, .30, .62, 1)
    im = np.stack([np.interp(y[:, 0], ks, v) for v in ((.016, .014, .012, .014), (.050, .100, .098, .030), (.125, .165, .165, .085))], 1)
    im = np.repeat(im[:, None, :], W, 1); yy, xx = np.mgrid[0:H, 0:W]
    g = np.exp(-(((xx - 540) / 560) ** 2 + ((yy - 1020) / 640) ** 2)); im += np.array([.004, .050, .058]) * g[..., None]
    im *= (1.05 - .5 * np.clip(np.hypot((xx - 540) / W, (yy - 1000) / H), 0, 1) ** 2)[..., None]
    return surf_from(im + rng.uniform(-.005, .005, (H, W, 1)))
def make_haze(seed, sig, gain):
    n = fbm(H // 8, W // 8 * 2, sig, seed); n = np.tile(n, (1, 1)); a = np.clip(n, 0, 3) / 3 * gain
    a = np.asarray(Image.fromarray(np.hstack([a, a[:, :4]]).astype(np.float32)).resize((W * 2 + 32, H), Image.BICUBIC))[:, :W * 2]
    a = a * np.clip(np.linspace(1.3, .3, H), 0, 1)[:, None]
    return surf_from(np.ones((H, W * 2, 3)) * np.array([.16, .50, .56]), np.clip(a, 0, 1))
SHAFT = [(120, 90, 1, .5), (330, 150, 2, 2.0), (610, 110, 1, 4.0), (840, 190, 2, 1.0), (1040, 90, 1, 3.0)]
def sea(c, t, jet):
    c.set_source_surface(BG, 0, 0); c.paint(); p = TAU * t / DUR
    for i, (s, k) in enumerate(((HZ1, 1), (HZ2, 2))):
        q = cairo.SurfacePattern(s); q.set_extend(cairo.EXTEND_REPEAT); q.set_matrix(cairo.Matrix(x0=W * 2 * t / DUR * (1 if i else -1))); c.set_source(q); c.paint()
    for x, w, k, ph in SHAFT:
        a = .050 * (.6 + .4 * math.sin(k * p + ph)); xx = x + 40 * math.sin(p + ph); dx = 170
        for j in (1, .62, .3):
            c.move_to(xx - w * .5 * j, -10); c.line_to(xx + w * .5 * j, -10); c.line_to(xx + dx + w * 1.1 * j, 1500); c.line_to(xx + dx - w * 1.1 * j, 1500); c.close_path()
            lin(c, 0, 0, 0, 1500, [(0, (.5, .9, .95, a)), (.5, (.4, .8, .88, a * .4)), (1, (.4, .8, .88, 0))]); c.fill()
MT = [(rng.uniform(0, W + 80), rng.uniform(0, H + 80), int(rng.integers(1, 3)), rng.uniform(1.6, 4.4), rng.uniform(.22, .62), rng.uniform(0, 6.28), int(rng.integers(2, 5)), rng.random() < .22) for _ in range(95)]
def jdisp(t):   # travelled distance of the swim, 0..1 (one whole wrap of the particle field, so the loop closes)
    x = cl((t - 18.9) / 5.3); return x * x * (3 - 2 * x)
def motes(c, t):
    p = t / DUR; j = jdisp(t); v = (jdisp(t + .02) - jdisp(t - .02)) / .04 * .055
    vx, vy = -2 * (W + 80) * v, (H + 80) * v; L = math.hypot(vx, vy)
    for x, y, k, r, a, ph, wv, warm in MT:
        yy = (y - k * p * (H + 80) + j * (H + 80)) % (H + 80) - 40; xx = (x + 26 * math.sin(TAU * wv * p + ph) - 2 * j * (W + 80)) % (W + 80) - 40
        col = (1, .80, .50) if warm else (.70, .93, .96); a = a * (.4 if 210 < yy < 620 else 1)
        if L > 4:
            lin(c, xx, yy, xx - vx, yy - vy, [(0, (*col, 0)), (.3, (*col, a * .62)), (1, (*col, 0))]); c.set_line_width(r * .95); c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(xx, yy); c.line_to(xx - vx, yy - vy); c.stroke()
        glow(c, xx, yy, r * 2, col, a * lerp(1, .12, cl(L / 40)))


# ---------- hearts: 1 s cycle (26 per loop); the two gill hearts first, the central one 0.32 s later
def bump(x): return math.sin(math.pi * x ** .72) ** 2 if 0 < x < 1 else 0.
def beats(t):
    n = math.floor(t); u = t - n
    return bump((u - .02) / .48), 0. if n == 21 else bump((u - .34) / .50)   # scene 7: only the central heart pauses
def awake(t): return 1 - ss(t, 20.72, 21.0) * (1 - ss(t, 21.95, 22.25))


# ---------- octopus. local units: mantle centre at 0,0, arms start near y=262
NP = 64
SS = np.linspace(0, 1, NP)
#        phi  bend curl  len  phase
ARM = [(-94, 62, -190, 470, 0.0), (-68, 42, -175, 515, 1.7), (-44, 24, -170, 545, 3.1), (-17, 2, -165, 545, 4.6),
       (16, -4, 175, 520, 0.9), (43, -20, 165, 555, 2.5), (69, -44, 180, 505, 4.0), (95, -66, 185, 475, 5.4)]
def arms(t, J):
    out = []; p = TAU * t / DUR
    for i, (ph, be, cu, ln, f) in enumerate(ARM):
        sp = lerp(1, .13, J); k = lerp(1, .05, J); f = f * lerp(1, .12, J)
        th = ph * sp + k * (be * SS ** .9 + cu * SS ** 3.2) + lerp(17, 7, J) * (.12 + SS) * np.sin(5 * p - TAU * .85 * SS + f) + lerp(7, 4, J) * SS * np.sin(8 * p - TAU * 1.3 * SS + 2.1 * f)
        if J > 0: th = th + J * SS * (i - 3.5) * 1.1
        th = np.radians(th); ds = ln * lerp(1, .98 + .035 * math.cos(i * 2.2), J) / (NP - 1)
        a = math.radians(ph * .92); x0 = 84 * math.sin(a) * lerp(1, .74, J); y0 = 238 + 26 * math.cos(a)
        x = x0 + np.concatenate([[0], np.cumsum(np.sin((th[1:] + th[:-1]) / 2))]) * ds; y = y0 + np.concatenate([[0], np.cumsum(np.cos((th[1:] + th[:-1]) / 2))]) * ds
        P = np.stack([x, y], 1); T = np.gradient(P, axis=0); T /= np.hypot(T[:, 0], T[:, 1])[:, None]; nrm = np.stack([T[:, 1], -T[:, 0]], 1)
        out.append((P, nrm, 33 * (1 - SS) ** .82 * (1 - .10 * SS) + 2.2))
    return out


SKIN = [(0, (.33, .085, .13)), (.22, (.55, .17, .17)), (.5, (.80, .32, .21)), (.78, (.95, .50, .28)), (1, (1., .68, .40))]
def skin(x): return tuple(float(np.interp(x, [s[0] for s in SKIN], [s[1][k] for s in SKIN])) for k in range(3))
LD = np.array([-.42, -.90])
def draw_arm(c, A, dim, side):
    P, n, w = A; lit = (n @ LD)[:, None]
    for g, a in ((9, .10), (5, .16)):          # soft contact shadow separates overlapping arms
        q = np.vstack([P + n * (w + g)[:, None], (P - n * (w + g)[:, None])[::-1]]); c.set_source_rgba(.01, .03, .07, a); poly(c, q, True); c.fill()
    m = 18
    for j in range(m):
        f = 1 - j / m; off = lit * (w * .42 * j / m)[:, None]
        q = np.vstack([P + off + n * (w * f)[:, None], (P + off - n * (w * f)[:, None])[::-1]])
        col = mix(skin(.10 + .90 * (j / (m - 1)) ** 1.1), (.10, .09, .20), dim); c.set_source_rgb(*col); poly(c, q, True); c.fill()
        c.arc(*P[-1], w[-1] * f, 0, 7); c.fill()
    # suckers along the under side
    L = arclen(P); s = 26.
    while s < L[-1] * .95:
        ww = np.interp(s, L, w); x, y = at(P, L, s); nx, ny = np.interp(s, L, n[:, 0]), np.interp(s, L, n[:, 1]); r = ww * .23; o = side * ww * .60
        c.save(); c.translate(x + nx * o, y + ny * o); c.rotate(math.atan2(ny, nx)); c.scale(.72, 1)
        c.set_source_rgba(*mix((.99, .80, .66), (.10, .09, .20), dim), .92); c.arc(0, 0, r, 0, 7); c.fill(); c.set_source_rgba(*mix((.62, .25, .24), (.10, .09, .20), dim), .85); c.arc(0, 0, r * .48, 0, 7); c.fill(); c.restore()
        s += max(3.4, ww * .56)


def ribbon(c, P, w0, w1, col, a):
    n = np.gradient(P, axis=0); n /= np.hypot(n[:, 0], n[:, 1])[:, None] + 1e-9; n = np.stack([n[:, 1], -n[:, 0]], 1); w = np.linspace(w0, w1, len(P))[:, None] / 2
    c.set_source_rgba(*col, a); poly(c, np.vstack([P + n * w, (P - n * w)[::-1]]), True); c.fill()
def vessel(c, P, w0, w1, col, a):
    if a <= .003: return
    ribbon(c, P, w0 * 2.3, w1 * 2.3, mix(col, (.02, .03, .14), .8), a * .34); ribbon(c, P, w0, w1, mix(col, (0, 0, .1), .18), a); ribbon(c, P, w0 * .34, w1 * .34, mix(col, (1, 1, 1), .5), a * .8)
def drops(c, P, t, sp, gap, r0, r1, col, a, front=9e9, back=0, ph=0., out=0):
    """bright blood droplets moving from the start of P to its end"""
    L = arclen(P); s = (t * sp + ph) % gap
    while s < min(L[-1], front):
        if s > back:
            x, y = at(P, L, s); r = lerp(r0, r1, s / L[-1]); al = a * min(1, s / 12, (L[-1] - s) / 14 if not out else (L[-1] - s) / out)
            glow(c, x, y, r * 2.6, col, al * .55); c.set_source_rgba(*mix(col, (1, 1, 1), .25), al); c.arc(x, y, r, 0, 7); c.fill(); c.set_source_rgba(1, 1, 1, al * .75); c.arc(x - r * .3, y - r * .3, r * .32, 0, 7); c.fill()
        s += gap


HC = (0, -8); HS = (64, 66)                       # central heart; gill hearts at +-x
GA = bez((70, 58), (104, 40), (132, -20), (106, -112))                        # gill axis
def mir(P, s): return P * np.array([s, 1])
CAVA = bez((12, 226), (16, 170), (34, 110), (58, 76))                         # pale blood returning to a gill heart
EFF = bez((112, -84), (74, -112), (46, -52), (17, -16))                       # cobalt blood from gill to central heart
AORT = bez((0, 10), (-4, 70), (3, 150), (0, 236))                             # central heart to head
AUP = bez((0, -28), (4, -70), (-6, -110), (2, -160))
def draw_gill(c, sg, t, a, hot):
    P = mir(GA, sg); L = arclen(P); n = 17
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(n):
        u = (i + .8) / n; x, y = at(P, L, u * L[-1]); x2, y2 = at(P, L, min(1, u + .03) * L[-1]); an = math.atan2(y2 - y, x2 - x) if u < .97 else -math.pi / 2; ln = 33 * math.sin(math.pi * (.12 + .82 * u)) ** .7
        for sd in (-1, 1):
            b = an + sd * (1.02 + .05 * math.sin(TAU * 13 * t / DUR + i * .6)); ex, ey = x + ln * math.cos(b), y + ln * math.sin(b); mx, my = x + ln * .55 * math.cos(b + sd * .28), y + ln * .55 * math.sin(b + sd * .28)
            for w, col, al in ((6.4, (.62, .28, .34), .55), (3.6, mix((.96, .70, .66), (1, .92, .88), hot * .6), .95)):
                c.set_line_width(w); c.set_source_rgba(*col, al * a); c.move_to(x, y); c.curve_to(mx, my, mx, my, ex, ey); c.stroke()
def organ(c, x, y, r, b, lum, ang):
    """simple rounded organ: glow + egg body + highlight. b: beat 0..1, lum: brightness"""
    glow(c, x, y, r * (2.7 + .9 * b), (1, .62, .20), (.20 + .42 * b) * lum + .04)
    k = 1 + .19 * b; c.save(); c.translate(x, y); c.rotate(ang); c.scale(r * k, r * k * (1 + .05 * b))
    for sx in (-1, 1): c.set_source_rgba(*mix((.40, .18, .20), (.86, .46, .16), lum), 1); c.set_line_width(.42); c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(sx * .3, -.5); c.line_to(sx * .62, -1.12); c.stroke()
    c.move_to(0, -1.02); c.curve_to(.78, -1.10, 1.12, -.30, .86, .30); c.curve_to(.62, .86, .22, 1.16, -.08, 1.10); c.curve_to(-.55, 1.02, -1.02, .40, -.96, -.18); c.curve_to(-.90, -.80, -.45, -1.02, 0, -1.02); c.close_path()
    hi, md, lo = mix((.62, .40, .34), (1, .93, .66), min(1, lum * (.80 + .20 * b))), mix((.48, .26, .26), (1, .66, .20), lum), mix((.30, .13, .19), (.78, .31, .09), lum)
    rad(c, -.02, .05, 1.25, [(0, (*hi, 1)), (.45, (*md, 1)), (1, (*lo, 1))], -.32, -.38); c.fill_preserve(); c.set_source_rgba(.22, .07, .10, .55); c.set_line_width(.07); c.stroke()
    c.set_line_width(.09); c.set_source_rgba(*lo, .55); c.move_to(.15, -.75); c.curve_to(-.1, -.2, .35, .2, .05, .8); c.stroke()
    c.set_source_rgba(1, 1, .92, .28 + .45 * lum); c.save(); c.translate(-.38, -.45); c.rotate(-.6); c.scale(.26, .15); c.arc(0, 0, 1, 0, 7); c.restore(); c.fill(); c.restore()


_py = np.array([-20, 30, 78, 112, 134]); _pw = np.array([168, 160, 134, 108, 92])
MP = PchipInterpolator(_py, _pw)
def mantle_path(c, q):
    k = 1 - .13 * q; e = 1 + .05 * q; a = np.linspace(0, math.pi, 50); top = np.stack([-168 * k * np.cos(a), -20 - 192 * e * np.sin(a) ** .96], 1)
    y = np.linspace(-20, 134, 24)[1:]; R = np.stack([MP(y) * k, y], 1); c.move_to(*top[0]); [c.line_to(*p) for p in top]; [c.line_to(*p) for p in R]
    c.curve_to(R[-1][0] - 20, 156, 40, 160, 0, 160); c.curve_to(-40, 160, -R[-1][0] + 20, 156, -R[-1][0], 134); [c.line_to(-p[0], p[1]) for p in R[::-1]]; c.close_path()
_hy = np.array([110, 150, 172, 198, 226, 262, 296]); _hw = np.array([86, 92, 104, 108, 96, 78, 60]); HP = PchipInterpolator(_hy, _hw)
_r = np.random.default_rng(5); SPOT = []
while len(SPOT) < 150:
    x, y = _r.uniform(-165, 165), _r.uniform(-205, 128); e = math.hypot(x / 168, (y + 20) / (192 if y < -20 else 165))
    if .74 < e < .97: SPOT.append((x, y, _r.uniform(1.5, 5) * (1.15 - .4 * e), _r.uniform(.18, .5)))
HSP = [(_r.uniform(-74, 74), _r.uniform(166, 240), _r.uniform(1.5, 4), _r.uniform(.15, .4)) for _ in range(34)]


def draw_eye(c, x, y, sg, t):
    c.save(); c.translate(x, y); c.scale(sg, 1)
    rad(c, 0, 0, 40, [(0, (.98, .58, .34, 1)), (.62, (.86, .38, .24, 1)), (.88, (.62, .20, .19, .8)), (1, (.5, .15, .17, 0))], -6, -10); c.arc(0, 0, 40, 0, 7); c.fill()
    c.save(); c.rotate(.10); c.scale(1, .74); c.arc(0, 0, 23, 0, 7); c.set_source_rgb(.16, .05, .08); c.fill(); c.arc(0, 0, 20.5, 0, 7)
    rad(c, 0, 0, 21, [(0, (.99, .84, .50, 1)), (.6, (.88, .62, .27, 1)), (1, (.42, .22, .12, 1))]); c.fill(); c.restore()
    c.save(); c.rotate(.06); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(8.4); c.set_source_rgb(.035, .025, .07); c.move_to(-9.5, 1.6); c.line_to(9.5, 1.6); c.stroke(); c.restore()
    c.set_source_rgba(1, 1, .96, .85); c.arc(-6 * sg, -5.5, 2.7, 0, 7); c.fill()
    # heavy upper lid: calm look
    c.move_to(-27, 2); c.curve_to(-17, -13, 13, -15, 27, -1); c.curve_to(22, -31, -20, -33, -27, 2); c.close_path(); lin(c, 0, -28, 0, -6, [(0, (.93, .50, .30, 1)), (1, (.72, .28, .20, 1))]); c.fill()
    c.set_line_width(2); c.set_source_rgba(.28, .07, .11, .75); c.move_to(-27, 2); c.curve_to(-17, -13, 13, -15, 27, -1); c.stroke(); c.restore()


def octopus(c, t, x, y, sc, rot=0., J=0., q=0., glass=.62, hs=1., hc=1., vs=.55, flow=0., front=0., gillflow=0., dimarms=0.):
    AR = arms(t, J); bs, bc = beats(t); aw = awake(t); c.save(); c.translate(x, y); c.rotate(rot); c.scale(sc, sc)
    glow(c, 0, 40, 520, (.95, .45, .25), .13)
    # web between neighbouring arms
    for i in range(7):
        A, B = AR[i][0], AR[i + 1][0]; k = int(NP * .27); m = (A[k] + B[k]) / 2; ctr = np.array([0, 246.]); d = lerp(.50, .8, J); cp = ctr + (m - ctr) * d
        c.move_to(*ctr); [c.line_to(*p) for p in A[:k:3]]; c.line_to(*A[k]); c.curve_to(*(A[k] * .45 + cp * .55), *(B[k] * .45 + cp * .55), *B[k]); [c.line_to(*p) for p in B[k - 1::-3]]; c.close_path()
        rad(c, 0, 246, 200, [(0, (.60, .20, .19, 1)), (.6, (.46, .14, .17, .96)), (1, (.36, .11, .16, .86))]); c.fill()
    for i in (0, 7, 2, 5, 1, 6, 3, 4):
        draw_arm(c, AR[i], (.20 if i in (2, 5) else .06) + dimarms * .5, -1 if i >= 4 else 1)
    # funnel (siphon)
    c.save(); c.translate(94, 138); c.rotate(-.30 + .16 * J); c.move_to(-26, -24); c.curve_to(20, -20, 22, 20, 14, 54); c.line_to(-9, 54); c.curve_to(-10, 26, -22, 14, -30, 6); c.close_path(); lin(c, -26, 0, 22, 0, [(0, (.60, .21, .18, 1)), (.55, (.96, .54, .32, 1)), (1, (.55, .17, .17, 1))]); c.fill()
    c.save(); c.translate(2.5, 54); c.scale(1, .36); c.set_source_rgb(.20, .05, .10); c.arc(0, 0, 11.5, 0, 7); c.fill(); c.restore(); c.restore()
    # head, faded into the arm crown
    c.push_group(); yh = np.linspace(110, 296, 30); [c.line_to(HP(v), v) for v in yh]; [c.line_to(-HP(v), v) for v in yh[::-1]]; c.close_path(); c.save(); c.clip()
    lin(c, -110, 0, 110, 0, [(0, (.42, .12, .15, 1)), (.2, (.74, .28, .20, 1)), (.45, (.96, .52, .30, 1)), (.72, (.80, .33, .22, 1)), (1, (.40, .11, .15, 1))]); c.paint()
    lin(c, 0, 130, 0, 200, [(0, (.20, .04, .10, .62)), (1, (.20, .04, .10, 0))]); c.paint()
    for a, b, r, al in HSP: c.set_source_rgba(.52, .14, .14, al); c.arc(a, b, r, 0, 7); c.fill()
    if glass > 0: c.save(); c.translate(0, 205); c.scale(.55, 1); glow(c, 0, 0, 90, (.10, .07, .20), glass * .55); c.restore()
    c.restore(); c.pop_group_to_source(); g = cairo.LinearGradient(0, 238, 0, 294); g.add_color_stop_rgba(0, 0, 0, 0, 1); g.add_color_stop_rgba(1, 0, 0, 0, 0); c.mask(g)
    # blood in the arms
    for i in range(8):
        P = AR[i][0]; r = P[0]; pre = bez((0, 236), (r[0] * .3, 246), (r[0] * .8, r[1] - 6), tuple(r), 10); Q = np.vstack([pre[:-1], P[:int(NP * .97)]]); LQ = arclen(Q)
        if vs * .30 > 0 and flow < 1: vessel(c, Q, 4.6, 1.2, COB, vs * .42 * (1 - flow) * (1 - ss(J, 0, .5)))
        if flow > .003:
            f = front - 262; k = int(np.searchsorted(LQ, f))
            if k > 2: vessel(c, Q[:k], 10, lerp(10, 2.6, min(1, f / LQ[-1])), COB, .95 * flow); drops(c, Q, t, 210, 58, 5.6, 2.6, COBL, flow, f, 0, i * 7)
    # mantle
    qq = q + .10 * math.sin(TAU * 7 * t / DUR); c.save(); mantle_path(c, qq); c.clip()
    rad(c, 0, -10, 235, [(0, (1, .64, .37, 1)), (.45, (.96, .50, .29, 1)), (.72, (.80, .31, .21, 1)), (.90, (.52, .15, .17, 1)), (1, (.38, .10, .15, 1))], -55, -85); c.paint()
    for a, b, r, al in SPOT: c.set_source_rgba(.55, .13, .12, al); c.arc(a, b, r, 0, 7); c.fill()
    c.save(); c.translate(0, -14); c.scale(.93, 1.03); gc = (.055, .055, .165)
    rad(c, 0, 0, 172, [(0, (*gc, glass)), (.62, (*gc, glass * .93)), (.80, (*gc, glass * .58)), (1, (*gc, 0))]); c.paint(); c.restore(); c.restore()
    sqx = 1 - .10 * qq; c.save(); c.scale(sqx, 1)
    va = max(vs, flow)
    for sg in (-1, 1): draw_gill(c, sg, t, .55 + .45 * max(gillflow, 1 - flow), gillflow)
    for sg in (-1, 1):
        vessel(c, mir(CAVA, sg), 5, 6.5, mix(PALE, (.5, .55, .65), .25), .60 * va * (1 - .5 * flow)); vessel(c, mir(GA, sg), 6.5, 2.5, PALE, .75 * va * (1 - .4 * flow)); vessel(c, mir(EFF, sg), 4, 6.5, COB, max(.95 * va * (1 - .55 * gillflow), 0))
        if gillflow > .003: drops(c, mir(CAVA, sg), t, 62, 26, 3.0, 3.6, PALE, gillflow * .75); drops(c, mir(GA, sg), t, 78, 23, 5.6, 2.8, PALE, gillflow, out=60)
        if flow > .003: drops(c, mir(EFF, sg), t, 90, 36, 3, 4, COBL, flow * .9)
    c.restore()
    ao = .95 * va * (1 - .45 * gillflow)
    vessel(c, AUP, 6, 2.2, COB, ao * .9); vessel(c, AORT, 8 + 3 * flow, 7 + 3 * flow, COB, ao)
    if flow > .003: drops(c, AORT, t, 210, 58, 5.5, 5.5, COBL, flow, front, 0, -int(262 // 58) * 0); drops(c, AUP, t, 100, 40, 4, 2, COBL, flow)
    for sg in (-1, 1): organ(c, sg * HS[0] * sqx, HS[1], 21, bs * (.35 + .65 * hs), hs, sg * .35)
    organ(c, *HC, 28, bc * aw * (.25 + .75 * hc), hc * (.42 + .58 * aw), .15)
    # glassy sheen, rim and mantle edge
    c.save(); mantle_path(c, qq); c.clip(); c.save(); c.translate(-78, -128); c.rotate(-.75); c.scale(1, .36); glow(c, 0, 0, 78, (1, .93, .84), .55); c.restore()
    c.save(); c.translate(98, 40); c.rotate(-1.1); c.scale(1, .22); glow(c, 0, 0, 80, (1, .80, .62), .22); c.restore()
    mantle_path(c, qq); c.set_line_width(7); lin(c, -100, -200, 100, 150, [(0, (1, .80, .58, .75)), (.45, (1, .6, .4, .22)), (1, (.30, .07, .12, .55))]); c.stroke(); c.restore()
    for sg in (-1, 1): draw_eye(c, sg * 82, 192, sg, t)
    # water jet leaves the funnel towards the arms: the body moves mantle first
    ja = ss(t, 19.3, 19.7) * (1 - ss(t, 21.6, 22.9)) if t > 19 else 0
    if ja > .003:
        c.save(); c.translate(112, 190); c.rotate(-.30 + .16 * J)
        for wd, a in ((1, .10), (.62, .14), (.30, .22)):
            c.move_to(-8 * wd, 0); c.curve_to(-14 * wd, 120, -44 * wd, 260, -84 * wd, 470); c.line_to(84 * wd, 470); c.curve_to(44 * wd, 260, 14 * wd, 120, 8 * wd, 0); c.close_path(); lin(c, 0, 0, 0, 470, [(0, (.86, .98, 1, min(1, a * ja * 3.4))), (.35, (.7, .93, .97, a * ja * 1.9)), (1, (.6, .9, .95, 0))]); c.fill()
        for i in range(34):
            u = (t * 1.5 + i * .7549) % 1; px = math.sin(i * i * 1.37 + i) * (7 + 66 * u ** 1.3); r = 2 + 5.5 * u; a = ja * (1 - u) ** 1.2 * min(1, u * 8) * .7; c.set_source_rgba(.88, .98, 1, a); c.set_line_width(1.6); c.arc(px, 460 * u, r, 0, 7); c.stroke(); c.set_source_rgba(.88, .98, 1, a * .25); c.arc(px, 460 * u, r, 0, 7); c.fill()
        c.restore()
    c.restore()


# ---------- scene 3: one gill, close
VX = bez((-140, 1475), (260, 1450), (640, 1010), (1220, 900), 90); VL = arclen(VX); VM = float(np.interp(540, VX[:, 0], VL))
def bubble(c, x, y, r, a):
    if a <= .003 or r < .5: return
    glow(c, x, y, r * 2.1, (.75, .97, 1), a * .25); rad(c, x, y, r, [(0, (.8, .97, 1, .10 * a)), (.7, (.8, .97, 1, .25 * a)), (.93, (.93, 1, 1, .9 * a)), (1, (.93, 1, 1, 0))]); c.arc(x, y, r, 0, 7); c.fill(); c.set_source_rgba(1, 1, 1, .9 * a); c.arc(x - r * .36, y - r * .38, r * .19, 0, 7); c.fill()
def blood(c, x, y, r, k, a=1.):
    col = mix(PALE, COB, k); lo = mix((.55, .66, .76), (.03, .08, .50), k); hi = mix((1, 1, 1), (.56, .74, 1), k); al = a * lerp(.62, 1, k)
    glow(c, x, y, r * 1.9, mix((.8, .92, 1), (.2, .4, 1), k), a * lerp(.12, .42, k)); rad(c, x, y, r, [(0, (*hi, al)), (.5, (*col, al)), (1, (*lo, al))], x - r * .34, y - r * .38); c.arc(x, y, r, 0, 7); c.fill()
    c.set_source_rgba(1, 1, 1, .7 * a); c.save(); c.translate(x - r * .36, y - r * .46); c.rotate(-.6); c.scale(r * .24, r * .12); c.arc(0, 0, 1, 0, 7); c.restore(); c.fill()
def scene3(c, t):
    z = lerp(.96, 1.05, cl((t - 6.2) / 3.2)); c.save(); c.translate(540, 1150); c.scale(z, z); c.translate(-540, -1150); p = TAU * t / DUR
    c.set_line_cap(cairo.LINE_CAP_ROUND); nf = 21
    for sd in (-1, 1):
        for i in range(nf):
            s = VL[-1] * (i + .5) / nf; x, y = at(VX, VL, s); x2, y2 = at(VX, VL, s + 5); an = math.atan2(y2 - y, x2 - x); ln = 330 + 30 * math.sin(i * 1.7)
            b = an + sd * 1.22 + .06 * math.sin(9 * p + i * .55); u = np.linspace(0, 1, 22); hd = b - sd * .55 * u ** 1.5; hs_ = .5 * (hd[1:] + hd[:-1]); X = x + np.concatenate([[0], np.cumsum(np.cos(hs_))]) * ln / 21; Y = y + np.concatenate([[0], np.cumsum(np.sin(hs_))]) * ln / 21; P = np.stack([X, Y], 1)
            k = ss(x, 430, 650)
            for j in range(3, 21):      # barbs
                bl = 44 * math.sin(math.pi * (j / 21) ** .8) ** .8 + 5
                for q in (-1, 1):
                    bb = hd[j] + q * .95; c.set_line_width(4.6); c.set_source_rgba(.80, .40, .40, .50); c.move_to(*P[j]); c.line_to(P[j][0] + bl * math.cos(bb), P[j][1] + bl * math.sin(bb)); c.stroke()
            ribbon(c, P, 19, 4, (.50, .19, .25), .9); ribbon(c, P, 12, 2.5, (.96, .62, .54), .95); ribbon(c, P, 4.5, 1.2, mix(PALE, (.25, .45, 1), k), .9)
    ribbon(c, VX, 164, 164, (.03, .04, .12), .40); ribbon(c, VX, 146, 146, (.62, .27, .30), 1); ribbon(c, VX, 130, 130, (.93, .58, .50), 1); ribbon(c, VX, 116, 116, (.10, .11, .24), 1)
    g = cairo.LinearGradient(390, 0, 700, 0); g.add_color_stop_rgba(0, .55, .68, .80, .34); g.add_color_stop_rgba(1, .08, .22, .85, .62); c.set_source(g); n = np.gradient(VX, axis=0); n /= np.hypot(n[:, 0], n[:, 1])[:, None]; n = np.stack([n[:, 1], -n[:, 0]], 1); poly(c, np.vstack([VX + n * 58, (VX - n * 58)[::-1]]), True); c.fill()
    sp = 420.; gap = .40; dk = []
    for i in range(-3, 14):
        tc = 6.55 + gap * i; s = VM + (t - tc) * sp
        if -40 < s < VL[-1]:
            x, y = at(VX, VL, s); y += 7 * math.sin(i * 2.3); x += 5 * math.sin(i * 4.1); blood(c, x, y, 43, ss(t, tc - .02, tc + .30))
        for q, (ax, ay) in enumerate(((255 + 34 * math.sin(i * 2.1), 870 + 18 * math.cos(i * 3)), (850 + 40 * math.sin(i * 1.3), 1500), (330 + 40 * math.sin(i), 800))):
            u = (t - (tc - 1.25 - .1 * q)) / (1.25 + .1 * q)
            if 0 < u < 1.12:
                s2 = VM + (min(t, tc + .1) - tc) * sp; ex, ey = at(VX, VL, max(0, s2)); e = ss(u, 0, 1); f = ss(u, .45, 1); tx, ty = lerp(540, ex, f), lerp(1150, ey, f)
                xx = lerp(ax, tx, e) + 26 * math.sin(math.pi * u) * math.sin(i + q * 2); yy = lerp(ay, ty, e); bubble(c, xx, yy, (21 - 3 * q) * (1 - ss(u, .93, 1.12)), min(1, u / .15))
    n = np.gradient(VX, axis=0); n /= np.hypot(n[:, 0], n[:, 1])[:, None]; n = np.stack([n[:, 1], -n[:, 0]], 1); poly(c, VX + n * 40); c.set_line_width(9); c.set_source_rgba(1, 1, 1, .16); c.stroke()
    for i in range(16):
        u = (t / 6.5 + i * .618) % 1; bubble(c, 90 + (i * 233) % 900 + 14 * math.sin(3 * u * 6 + i), 1780 - 1130 * u, 6 + (i * 5) % 9, .5 * min(1, u * 6, (1 - u) * 6))
    c.restore(); text(c, 'kislorod', 50, 262, 742, (214, 246, 255), 1)


# ---------- scenes 5-6: oxygen-carrying protein inside a vessel
LOB = [(0, 0, 212)] + [(205 * math.cos(k * TAU / 8 + .2), 192 * math.sin(k * TAU / 8 + .2), 118 + 14 * math.sin(k * 2.6)) for k in range(8)]
def protein(c, t, ox, wob=1., core=True):
    """ox: 0 clear .. 1 cobalt, spreading outward from the centre"""
    lb = [(x + wob * 6 * math.sin(TAU * 7 * t / DUR + i), y + wob * 6 * math.cos(TAU * 6 * t / DUR + 1.7 * i), r) for i, (x, y, r) in enumerate(LOB)]
    glow(c, 0, 0, 470, mix((.65, .82, .92), (.16, .34, 1), ox), .28)
    for x, y, r in lb: c.set_source_rgb(*mix((.10, .15, .27), (.04, .07, .34), ox)); c.arc(x, y, r + 5, 0, 7); c.fill()
    for i in (1, 2, 3, 4, 5, 6, 7, 8, 0):
        x, y, r = lb[i]; k = ss(ox * 1.7 - (0 if i == 0 else .62), 0, 1)
        hi, md, lo = mix((.86, .94, .98), (.52, .70, 1), k), mix((.50, .63, .74), (.13, .30, .96), k), mix((.22, .31, .44), (.03, .09, .52), k)
        rad(c, x, y, r, [(0, (*hi, .92)), (.42, (*md, .88)), (.93, (*lo, .90)), (1, (*lo, 0))], x - r * .35, y - r * .4); c.arc(x, y, r, 0, 7); c.fill()
    for i in range(1, 9):         # folded chain hint
        x, y, r = lb[i]; an = math.atan2(y, x); k = ss(ox * 1.7 - .62, 0, 1); u = np.linspace(-1, 1, 46); X = u * r * .74; Y = r * .20 * np.sin(u * 11); ca, sa = math.cos(an + 1.57), math.sin(an + 1.57); c.set_line_width(9); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_source_rgba(*mix((.92, .97, 1), (.66, .80, 1), k), .34); poly(c, np.stack([x + X * ca - Y * sa, y + X * sa + Y * ca], 1)); c.stroke()
    if core:
        rad(c, 0, 0, 122, [(0, (.03, .04, .13, 1)), (.78, (.05, .07, .20, .96)), (1, (.10, .15, .30, 0))]); c.arc(0, 0, 122, 0, 7); c.fill(); c.set_line_width(4); c.set_source_rgba(*mix((.8, .9, .96), (.55, .72, 1), ox), .55); c.arc(0, 0, 100, 0, 7); c.stroke()
def bead(c, x, y, r, pal, a=1., gl=0.):
    if a <= .003: return
    hi, md, lo = pal; c.push_group(); glow(c, x, y, r * 2.6, md, .30 + .4 * gl); rad(c, x, y, r, [(0, (*mix(hi, (1, 1, 1), .4 + .4 * gl), 1)), (.30, (*hi, 1)), (.66, (*md, 1)), (1, (*lo, 1))], x - r * .36, y - r * .42); c.arc(x, y, r, 0, 7); c.fill()
    c.set_line_width(r * .07); c.set_source_rgba(*hi, .55); c.arc(x, y, r * .88, .4, 2.0); c.stroke(); c.pop_group_to_source(); c.paint_with_alpha(a)
CU = ((1, .80, .58), (.86, .45, .20), (.38, .14, .07)); FE = ((.86, .88, .91), (.52, .55, .60), (.20, .22, .27))
_r = np.random.default_rng(23); MINI = []
_k = 0
while len(MINI) < 46 and _k < 90000:
    _k += 1; x, y = _r.uniform(-6200, 6200), _r.uniform(-1050, 1050)
    if math.hypot(x, y) > 1000 and all(math.hypot(x - a, y - b) > 760 for a, b, _, _ in MINI): MINI.append((x, y, _r.uniform(.8, 1.0), _r.uniform(0, 6.28)))
def tube(x): return 520 * np.sin(x / 2700)
def make_mini(ox):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 300, 300); c = cairo.Context(s); c.translate(150, 150); c.scale(.30, .30); protein(c, 0, ox, 0, False); return s
def scene56(c, t):
    pb = ss(t, 17.85, 19.15); Z = math.exp(lerp(0, math.log(.135), pb)) * lerp(.94, 1.03, cl((t - 12.4) / 5.4)); cy = 1140
    c.save(); c.translate(540, cy); c.scale(Z, Z); c.rotate(-.12 * pb)
    xs = np.linspace(-6800, 6800, 90); M = np.stack([xs, tube(xs)], 1); fr = lerp(-5600, 6400, cl((t - 18.0) / 1.35)); hw = 1560
    ribbon(c, M, hw * 2 + 520, hw * 2 + 520, (.40, .14, .20), 1); ribbon(c, M, hw * 2 + 330, hw * 2 + 330, (.86, .46, .40), 1); ribbon(c, M, hw * 2 + 90, hw * 2 + 90, (.55, .22, .27), 1); ribbon(c, M, hw * 2, hw * 2, (.075, .105, .20), 1)
    n = np.gradient(M, axis=0); n /= np.hypot(n[:, 0], n[:, 1])[:, None]; n = np.stack([n[:, 1], -n[:, 0]], 1); sh = np.vstack([M + n * hw, (M - n * hw)[::-1]])
    poly(c, sh, True); g = cairo.LinearGradient(fr - 1500, 0, fr + 500, 0); on = ss(t, 17.9, 18.2); g.add_color_stop_rgba(0, .06, .17, .80, .85 * on); g.add_color_stop_rgba(1, .42, .55, .68, .26); c.set_source(g); c.fill()
    for of, a in ((.86, .20), (.93, .30)): poly(c, M - n * hw * of * -1); c.set_line_width(110); c.set_source_rgba(1, 1, 1, a * .3 * pb); c.stroke()
    for i in range(70):           # plasma specks give the flow direction
        x = (i * 1373.7 + 520 * (t - 12)) % 12800 - 6400; o = ((i * 617.3) % 2700) - 1350; y = tube(x) * 1 + o; r = 9 + (i * 7) % 15
        if abs(x) * Z < 640: glow(c, x, y, r * (2 + 1.2 * pb), (.80, .92, 1), .40)
    if pb > 0:
        for x, y, s, r in MINI:
            x = x + 620 * (t - 18.4); k = ss(fr - x, 0, 900)
            if abs(x) * Z > 700: continue
            c.save(); c.translate(x, y + tube(x)); c.rotate(r + .25 * t); c.scale(s * 3.33 * .8, s * 3.33 * .8)
            sy = cy + (y + tube(x)) * Z; vis = ss(sy, 600, 800) * ss(pb, .05, .4)
            if vis > .003: c.set_source_surface(MP0, -150, -150); c.paint_with_alpha(vis * (1 - ss(k, .8, 1)))
            if k * vis > .003: c.set_source_surface(MP1, -150, -150); c.paint_with_alpha(k * vis)
            c.restore()
    if pb < 1:                     # depth inside the vessel: lit middle, dark edges
        r = 1150 / Z ** .6; rad(c, 0, 0, r, [(0, (.16, .30, .46, .30 * (1 - pb))), (.32, (.05, .10, .22, .30 * (1 - pb))), (.75, (.008, .016, .07, .80 * (1 - pb))), (1, (.008, .016, .07, .90 * (1 - pb)))]); c.paint()
    ox = ss(t, 17.0, 17.95); protein(c, t, ox)
    # iron leaves, copper settles
    u = ss(t, 13.25, 14.25); bead(c, -430 * u, -330 * u ** 1.2, 60, FE, 1 - ss(t, 14.35, 14.9)); v = ss(t, 14.05, 15.0); g = math.exp(-((t - 15.25) / .22) ** 2) if t > 14 else 0
    bead(c, 470 * (1 - v), -350 * (1 - v) ** 1.3, 66, CU, ss(t, 13.75, 14.1), .75 * g + .15 * v)
    if g > .01:                    # one soft gleam sweeping over the bead
        c.save(); c.arc(0, 0, 66, 0, 7); c.clip(); q = lerp(-110, 110, cl((t - 14.95) / .6)); lin(c, q - 34, q - 34, q + 34, q + 34, [(0, (1, 1, 1, 0)), (.5, (1, 1, 1, .6)), (1, (1, 1, 1, 0))]); c.paint(); c.restore()
    if t > 15.9:                   # one oxygen molecule (two dots) docks at the copper
        e = ss(t, 16.15, 17.0)
        for sg in (-1, 1): bubble(c, lerp(205, 38, e) + sg * lerp(26, 21, e), lerp(-420, -62, e) + sg * lerp(14, 11, e) + 10 * math.sin(3 * t) * (1 - e), 27, ss(t, 15.95, 16.3))
    c.restore()
    al = ss(t, 12.85, 13.1) * (1 - ss(t, 15.95, 16.25)); text(c, 'kislorod tashuvchi oqsil', 46, 540, 1532, (222, 236, 250), al)
    text(c, 'temir', 50, 540 - 400 * u * Z, cy + (-330 * u ** 1.2 + 100) * Z + 4, (206, 210, 218), ss(t, 13.0, 13.2) * (1 - ss(t, 13.5, 13.78)))
    text(c, 'mis', 56, 540 + 470 * (1 - v) * Z, cy + (-350 * (1 - v) ** 1.3 + 108) * Z + 2, (255, 178, 112), ss(375 - 470 * (1 - v) * Z, 0, 70) * (1 - ss(t, 17.6, 17.85)))
    text(c, 'kislorod', 46, 540 + 335 * Z, cy - 345 * Z, (214, 246, 255), ss(t, 16.2, 16.4) * (1 - ss(t, 16.95, 17.2)))


# ---------- assembly
OX, OY = 540, 885
def octo_state(t):
    k = dict(x=OX, y=OY + 7 * math.sin(4 * TAU * t / DUR), sc=1.)
    if t < 7:       # push into the mantle, then on towards a gill
        z = ss(t, 3.05, 4.15); z2 = ss(t, 6.05, 6.9); s = 2.2 * math.exp(.65 * z2) if z2 else lerp(1, 2.2, z); fx, fy = 104 * z2, -30 * z2
        k.update(sc=s, x=540 - fx * s, y=lerp(k['y'], 1148, z) - fy * s, glass=lerp(.62, .84, z), hc=1 - .72 * z, vs=lerp(.55, .95, z), gillflow=ss(t, 3.7, 4.2), dimarms=.7 * z)
    elif t < 13:
        z = 1 - ss(t, 8.95, 9.75); z2 = ss(t, 12.25, 12.95); s = lerp(1, 2.0, z) * math.exp(1.2 * z2); w = 1 - ss(t, 9.3, 9.7) if t < 10 else 0
        k.update(sc=s, x=540, y=lerp(k['y'], 1140, max(z, z2)) + 8 * s * z2, glass=.80, hs=.34, hc=1, vs=.55, flow=ss(t, 9.45, 9.75), front=lerp(0, 900, cl((t - 9.6) / 1.9)))
    else:
        J = 1 - ss(t, 22.35, 24.9); en = 1 - ss(t, 19.0, 20.15); th = math.radians(49); q = .85 * ss(t, 19.35, 19.8) * (1 - ss(t, 20.6, 22.2)); s = lerp(1, .86, J); push = 26 * math.sin(math.pi * cl((t - 19.8) / 3.2))
        k.update(x=lerp(k['x'], 668, J) - 560 * en + push, y=lerp(k['y'], 1010, J) + 480 * en - push, sc=s, rot=th * J, J=J, q=q)
    return k


def frame(t, c):
    sea(c, t, 0)
    motes(c, t)
    if t < 6.75 or 8.9 < t < 12.95 or t > 19.15:
        a = (1 - ss(t, 6.2, 6.6)) if t < 7 else ss(t, 9.0, 9.4) * (1 - ss(t, 12.45, 12.85)) if t < 13 else ss(t, 19.2, 19.6)
        if a < .999: c.push_group()
        octopus(c, t, **octo_state(t))
        if a < .999: c.pop_group_to_source(); c.paint_with_alpha(a)
    if 3.3 < t < 6.6:
        a = ss(t, 4.0, 4.3) * (1 - ss(t, 5.95, 6.2))
        for sg in (-1, 1):
            x0, y0, x1, y1 = 540 + sg * 330, 800, 540 + sg * 246, 905; c.set_line_width(4); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgba(1, .90, .80, .85 * a); c.move_to(x0, y0); c.line_to(x1, y1); c.stroke(); c.arc(x1, y1, 7, 0, 7); c.fill(); text(c, 'jabra', 50, 540 + sg * 345, 762, (255, 232, 214), a)
        text(c, 'sxema', 38, 168, 1385, (214, 232, 240), .85 * a)
    for a, b, fn in ((6.4, 9.2, scene3), (12.65, 19.4, scene56)):
        al = win(t, a, b, .4)
        if al > .003: c.push_group(); fn(c, t); c.pop_group_to_source(); c.paint_with_alpha(al)
    # calm dark veil behind the caption
    lin(c, 0, 0, 0, 720, [(0, (.012, .03, .085, .62)), (.72, (.012, .03, .085, .50)), (1, (.012, .03, .085, 0))]); c.rectangle(0, 0, W, 720); c.fill()
    text(c, 'Ajabo', 34, W / 2, 158, (225, 232, 250), .62)
    for i in range(8):
        a, b = SC[i], SC[i + 1]
        if a <= t < b:
            al = (1 if i == 0 else cl((t - a + 1 / 30) / .15)) * (1 if i == 7 else cl((b - t) / .15)); s, w, h, z = CAPI[i]; c.set_source_surface(s, round((W - w) / 2), round(425 - h / 2)); c.paint_with_alpha(al)


def setup():
    global BG, HZ1, HZ2, CAPI, MP0, MP1
    BG = make_sea(); HZ1 = make_haze(4, 26, .16); HZ2 = make_haze(9, 14, .10); MP0 = make_mini(0); MP1 = make_mini(1)
    CAPI = [text_img(x.split('|'), 96) for x in CAPS]
    print('caption sizes', [z[3] for z in CAPI], 'widths', [z[1] - 120 for z in CAPI], flush=True)


def draw(t):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); frame(t, cairo.Context(s)); s.flush(); return s


# ---------- audio: everything synthesised, circular buffer so the loop is seamless
def audio():
    import wave, re
    SR = 48000; n = int(SR * DUR); t = np.arange(n) / SR; r = np.random.default_rng(3); dry = np.zeros((2, n)); wet = np.zeros((2, n))
    q = lambda f: round(f * DUR) / DUR; m = lambda k: 440 * 2 ** ((k - 69) / 12)
    def env(a, b, f=1.2):   # circular window
        mid, hw = (a + b) / 2, (b - a) / 2; d = np.abs((t - mid + DUR / 2) % DUR - DUR / 2); return np.sin(np.clip((hw + f / 2 - d) / f, 0, 1) * np.pi / 2)
    CH = [(0, 3.2, (38, 50, 57, 62, 65)), (3.2, 6.4, (41, 53, 57, 60, 65)), (6.4, 9.2, (43, 55, 59, 62, 67)), (9.2, 12.6, (38, 50, 57, 62, 66)), (12.6, 16.2, (39, 51, 58, 63, 67)),
          (16.2, 19.4, (43, 50, 59, 62, 67)), (19.4, 23.0, (36, 48, 55, 60, 63)), (23.0, 26, (45, 52, 57, 60, 64))]
    for a, b, ns in CH:
        e = env(a, b)
        for j, k in enumerate(ns):
            for ch in (0, 1):
                for det in (-1, 1):
                    f = q(m(k) * (1 + det * .0016 * (1 + .3 * ch))); ph = r.uniform(0, 6.28); lfo = .75 + .25 * np.sin(2 * np.pi * (3 + j) * t / DUR + ph)
                    w = np.sin(2 * np.pi * f * t + ph) + .34 * np.sin(4 * np.pi * f * t + ph) * lfo + .15 * np.sin(6 * np.pi * f * t) * lfo + .06 * np.sin(8 * np.pi * f * t)
                    v = w * e * lfo * (.036 if j else .05); dry[ch] += v * .6; wet[ch] += v * .5
    def put(sig, at, pan=0., g=1., rv=.6):
        i = (int(at * SR) + np.arange(len(sig))) % n
        for ch, p in ((0, math.cos((pan + 1) * math.pi / 4)), (1, math.sin((pan + 1) * math.pi / 4))): np.add.at(dry[ch], i, sig * g * p); np.add.at(wet[ch], i, sig * g * p * rv)
    def bell(k, L=3.2, br=1.):
        x = np.arange(int(L * SR)) / SR; f = m(k); s = 0
        for mul, a, d in ((1, 1, 1.0), (2.0, .45 * br, .6), (3.01, .20 * br, .35), (4.2, .10 * br, .2)): s = s + a * np.sin(2 * np.pi * f * mul * x) * np.exp(-x / (d * L / 3.2))
        return s * np.minimum(x / .006, 1) * np.clip((L - x) / .2, 0, 1)
    def pluck(k): return bell(k, 1.4, 1.3)
    def noise(L, lo, hi):
        nn = int(L * SR); F = np.fft.rfft(r.standard_normal(nn)); fr = np.fft.rfftfreq(nn, 1 / SR); s = np.fft.irfft(F / np.sqrt(1 + (lo / np.maximum(fr, 5)) ** 6) / (1 + (fr / hi) ** 2), nn); return s / s.std()
    def rumble(L, att, hi=230, rolls=5):
        s = noise(L, 38, hi); x = np.arange(len(s)) / SR; am = np.zeros(len(s))
        for i in range(rolls):
            c0 = att + (L * .55) * i / rolls * r.uniform(.8, 1.2); w = r.uniform(.22, .5); am += (1 - .6 * i / rolls) * r.uniform(.6, 1) * np.exp(-((x - c0) / w) ** 2)
        am += .45 * np.exp(-x / (L * .3)); return s * am / am.max() * np.minimum(x / att, 1) ** 1.5 * np.clip((L - x) / (L * .4), 0, 1)
    def sweep(L, f0, f1, peak=.5):
        nn = int(L * SR); x = np.linspace(0, 1, nn); w = r.standard_normal(nn); o = np.zeros(nn); bl = 2048; hop = 512; wn = np.hanning(bl); fr = np.fft.rfftfreq(bl, 1 / SR)
        for s in range(0, nn - bl, hop):
            fc = f0 * (f1 / f0) ** (s / nn); g = np.exp(-(np.log(np.maximum(fr, 20) / fc) / .55) ** 2); g = g / np.sqrt((g ** 2).mean()); o[s:s + bl] += np.fft.irfft(np.fft.rfft(w[s:s + bl] * wn) * g)
        o /= o.std() + 1e-9; return o * np.where(x < peak, np.sin(np.pi / 2 * x / peak) ** 2, np.cos(np.pi / 2 * (x - peak) / (1 - peak)) ** 2)
    # heartbeats follow the picture exactly: beats() starts at n+.02 (gill hearts) and n+.34 (central)
    def thump(f, L=.42, d=9.):
        x = np.arange(int(L * SR)) / SR; return (np.sin(TAU * (f * x + 1.6 * (1 - np.exp(-x * 26)))) + .45 * np.sin(TAU * (2 * f * x + 2 * (1 - np.exp(-x * 26))))) * np.exp(-x * d) * np.minimum(x / .008, 1) * np.clip((L - x) / .08, 0, 1)
    for n_ in range(26):
        t0 = n_ + .02; gs, gc = .20, .20                              # scenes 1, 8
        if 3 <= t0 < 6.4: gs, gc = .34, .06
        elif 6.4 <= t0 < 9: gs, gc = .10, .05
        elif 9 <= t0 < 12.5: gs, gc = .07, .40
        elif 12.5 <= t0 < 19.2: gs, gc = .05, .06
        elif 19.2 <= t0 < 23: gs, gc = .30, .30
        put(thump(74), t0 + .03, -.45, gs, .3); put(thump(78), t0 + .09, .45, gs * .9, .3)
        if n_ != 21: put(thump(58, .6, 6.5), t0 + .36, 0, gc, .35)     # the central heart is silent while it pauses
    put(sweep(2.6, 300, 900, .4), 3.6, -.3, .020); put(sweep(2.4, 320, 1000, .4), 4.1, .3, .020)                            # 2 flow
    put(sweep(1.4, 400, 1500, .6), 5.8, 0, .026)
    for i, k in enumerate((74, 79, 81, 86, 83, 79, 86)): put(bell(k, 2.0, .6), 6.55 + .40 * i, (-1) ** i * .45, .062, 1.1)   # 3 chime per docking
    put(sweep(2.8, 260, 1300, .35), 9.5, -.5, .030, .9); put(sweep(2.8, 260, 1300, .35), 9.6, .5, .030, .9)                 # 4 outward flow
    for i, k in enumerate((50, 57, 62)): put(bell(k, 3.4, .7), 9.4 + .02 * i, 0, .13)
    put(sweep(1.5, 300, 1500, .6), 12.0, 0, .030)
    put(sweep(1.1, 900, 350, .4), 13.3, -.4, .014)                                                                           # 5 iron leaves
    x = np.arange(int(2.6 * SR)) / SR
    ping = sum(a * np.sin(TAU * f * x) * np.exp(-x * d) for f, a, d in ((1244.5, 1, 2.2), (2489.8, .4, 3.5), (3361, .28, 5), (4710, .12, 8))) * np.minimum(x / .004, 1)
    put(ping, 14.98, .1, .085, 1.1); put(bell(63, 3), 14.98, 0, .10)
    put(sweep(2.6, 700, 4800, .8), 16.6, -.1, .024, 1.2)                                                                     # 6 rising shimmer
    for i, k in enumerate((67, 71, 74, 79, 83, 86, 91)): put(bell(k, 2.2, .5), 17.0 + i * .22, (-1) ** i * .5, .050, 1.2)
    put(sweep(2.7, 1500, 260, .16), 19.2, -.5, .085, .8); put(sweep(2.7, 1300, 230, .18), 19.25, .5, .085, .8)               # 7 whoosh
    for i, k in enumerate((69, 65, 62)): put(bell(k, 3, .6), 23.3 + i * .8, .3 - .3 * i, .07, 1)
    L = int(3.2 * SR); x = np.arange(L) / SR; out = np.zeros((2, n))
    for ch in (0, 1):
        ir = np.zeros(n); no = r.standard_normal(L) * np.exp(-x * 2.3) * np.minimum(x / .02, 1); F = np.fft.rfft(no); fr = np.fft.rfftfreq(L, 1 / SR)
        no = np.fft.irfft(F / (1 + (fr / 3200) ** 2) * (fr ** 2 / (fr ** 2 + 180 ** 2)), L); ir[:L] = no / np.sqrt((no ** 2).sum()); out[ch] = dry[ch] + .55 * np.fft.irfft(np.fft.rfft(wet[ch]) * np.fft.rfft(ir), n)
    F = np.fft.rfft(out, axis=1); fr = np.fft.rfftfreq(n, 1 / SR); out = np.fft.irfft(F * (fr ** 2 / (fr ** 2 + 45 ** 2)) / (1 + (fr / 9000) ** 4), n, axis=1)
    out /= np.abs(out).max(); g = .5
    for it in range(6):
        y = np.tanh(out * g / .74) * .74
        with wave.open(D + 'audio.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y.T * 32767).round().astype('<i2').tobytes())
        e = subprocess.run(['ffmpeg', '-hide_banner', '-i', D + 'audio.wav', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
        I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1]); P = re.findall(r'Peak:\s+(-?[\d.]+)', e)[-1]; print('LUFS', I, 'TP', P, 'gain', round(g, 3))
        if abs(I + 16) < .15: break
        g *= 10 ** ((-16 - I) / 20)
    print('loop step', np.abs(y[:, 0] - y[:, -1]), 'typical step', np.abs(np.diff(y)).mean()); k = int(.5 * SR)
    print('rms per 0.5 s', [round(20 * math.log10(np.sqrt((y[:, i:i + k] ** 2).mean()) + 1e-9), 1) for i in range(0, n, k)])


def frame_bytes(i): return bytes(draw(i / FPS).get_data())


if __name__ == '__main__':
    mode = sys.argv[1]; os.makedirs(D, exist_ok=True)
    if mode == 'audio': audio(); sys.exit()
    import time; T0 = time.time(); setup(); print('setup', round(time.time() - T0, 1)); T0 = time.time()
    if mode == 'still':
        ims = []
        for a in sys.argv[2:]:
            s = draw(float(a)); im = Image.frombuffer('RGB', (W, H), bytes(s.get_data()), 'raw', 'BGRX', s.get_stride(), 1); ims.append(im); im.save(D + 'still_%05.2f.png' % float(a))
        print('s/frame', round((time.time() - T0) / len(ims), 2))
        cols = min(5, len(ims)); rows = -(-len(ims) // cols); sh = Image.new('RGB', (cols * 540, rows * 960))
        for i, im in enumerate(ims): sh.paste(im.resize((536, 953), Image.LANCZOS), (i % cols * 540, i // cols * 960))
        sh.save(D + 'stills.png')
    else:
        out = D + 'tmp_video.mp4'
        import multiprocessing as mp
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr0', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', D + 'audio.wav',
            '-map', '0:v', '-map', '1:a', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-maxrate', '8M', '-bufsize', '14M', '-g', '60',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', '26', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
        with mp.get_context('fork').Pool(2) as pool:
            for i, b in enumerate(pool.imap(frame_bytes, range(N), 4)):
                p.stdin.write(b)
                if i % 60 == 0: print(i, round(time.time() - T0), flush=True)
        p.stdin.close(); assert p.wait() == 0
        import shutil; shutil.move(out, OUT); print('DONE', round(time.time() - T0), flush=True)
