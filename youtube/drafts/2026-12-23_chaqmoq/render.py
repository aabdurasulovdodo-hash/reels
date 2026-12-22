# -*- coding: utf-8 -*-
"""Ajabo Short: Chaqmoq Quyosh sirtidan issiqroq.  usage: render.py still T [T..] | audio | video"""
import sys, os, math, subprocess
import numpy as np, cairo
from PIL import Image, ImageDraw, ImageFont, features
from scipy.ndimage import gaussian_filter

W, H, FPS, DUR = 1080, 1920, 30, 26.0
N = int(FPS * DUR)
D = '/tmp/yt_chaqmoq/'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '2026-12-23_chaqmoq.mp4')
FONT = '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
rng = np.random.default_rng(7)
NB = '\u00a0'
SC = [0, 3.0, 6.0, 9.6, 12.8, 16.4, 19.6, 22.8, 26.0]
CAPS = [
    "Chaqmoq Quyosh|*sirtidan*|issiqroq",
    "Quyosh sirti:|taxminan|*5~500~°C*",
    "Chaqmoq havoni|*27~700~°C~gacha*|qizdiradi",
    "Bu *5~baravargacha*|issiqroq",
    "Ammo Quyosh|markazi:|*15~million~°C*",
    "Chaqmoq atrofidagi|havo keskin|*kengayadi*",
    "Momaqaldiroq~—|shu kengayish|*ovozi*",
    "Osmondagi shu|ingichka|chiziq…",
]
CAPS = [s.replace('~', NB) for s in CAPS]
S1 = (235, 1130, 72)              # Sun in scene 1: x, y, r
CXL, CXC = 285, 540               # channel x in scenes 3 and 6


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


# ---------- static layers
def make_bg(top, mid, bot):
    y = np.linspace(0, 1, H)[:, None]
    t, m, b = map(np.array, (top, mid, bot))
    g = np.where(y < .55, t + (m - t) * (y / .55), m + (b - m) * ((y - .55) / .45))
    im = np.repeat(g[:, None, :], W, 1)
    yy, xx = np.mgrid[0:H, 0:W]
    neb = fbm(H // 4, W // 4, 60, 3); neb = np.asarray(Image.fromarray(neb.astype(np.float32)).resize((W, H), Image.BICUBIC))
    im = im * (1 + .10 * neb[..., None])
    r = np.hypot((xx - W / 2) / W, (yy - H * .52) / H)
    im = im * (1.08 - .55 * np.clip(r, 0, 1) ** 2)[..., None]
    im += rng.uniform(-.004, .004, (H, W, 1))
    return surf_from(im)


def make_stars(n, rmin, rmax, seed):
    r = np.random.default_rng(seed)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W + 120, H + 120); c = cairo.Context(s)
    for _ in range(n):
        x, y = r.uniform(0, W + 120), r.uniform(0, H + 120); rad = r.uniform(rmin, rmax); a = r.uniform(.3, .95)
        col = [(1, 1, 1), (.75, .87, 1), (1, .9, .75)][r.integers(3)]
        g = cairo.RadialGradient(x, y, 0, x, y, rad * 3.2)
        g.add_color_stop_rgba(0, *col, a); g.add_color_stop_rgba(.28, *col, a * .7); g.add_color_stop_rgba(1, *col, 0)
        c.set_source(g); c.arc(x, y, rad * 3.2, 0, 7); c.fill()
    return s


SUNR, SUNS = 150, 1400
def make_sun():
    yy, xx = np.mgrid[0:SUNS, 0:SUNS] - SUNS / 2 + .5
    r = np.hypot(xx, yy) / SUNR
    e = np.maximum(r - 1, 0)
    halo = .62 * np.exp(-e * 2.6) + .30 * np.exp(-e * .95)
    halo *= np.clip((SUNS / 2 / SUNR - r) / 2.2, 0, 1) ** 1.5
    n = fbm(SUNS // 2, SUNS // 2, 5, 11); n = np.asarray(Image.fromarray(n.astype(np.float32)).resize((SUNS, SUNS), Image.BICUBIC))
    mu = np.sqrt(np.clip(1 - r * r, 0, 1))
    disc = np.array([1., .60, .16]) + (np.array([1., .95, .72]) - np.array([1., .60, .16])) * (mu ** .6)[..., None]
    disc = disc * (1 + .035 * n * mu)[..., None]
    m = np.clip((1 - r) * SUNR + .5, 0, 1)
    hc = np.array([1., .56, .16]) + np.array([0, .22, .22]) * np.exp(-e * 4)[..., None]
    halo = halo + rng.uniform(-.003, .003, halo.shape) * (halo > .01)
    A = m + (1 - m) * np.clip(halo, 0, 1)
    rgb = (disc * m[..., None] + hc * ((1 - m) * halo)[..., None]) / np.maximum(A, 1e-4)[..., None]
    return surf_from(rgb, A)


def sun(c, x, y, r, t, al=1.):
    if al <= .003: return
    s = r / SUNR * (1 + .015 * math.sin(2 * math.pi * 8 * t / DUR))
    c.save(); c.translate(x, y); c.rotate(2 * math.pi * t / DUR); c.scale(s, s); c.set_source_surface(SUN, -SUNS / 2, -SUNS / 2); c.paint_with_alpha(al); c.restore()


def adv_surf(rgb):
    """additive layer: colour only, alpha = max channel"""
    rgb = np.clip(rgb, 0, 1); a = rgb.max(2)
    return surf_from(rgb / np.maximum(a, 1e-4)[..., None], a)


def add(c, s, al, x=0, y=0):
    if al <= .003: return
    c.set_operator(cairo.OPERATOR_ADD); c.set_source_surface(s, x, y); c.paint_with_alpha(min(1, al)); c.set_operator(cairo.OPERATOR_OVER)


def up(a, w, h): return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w, h), Image.BICUBIC))


# ---------- sky
def make_clouds(seed, sx, sy, thr, soft, dark, light, top, bot):
    """horizontally tileable cloud band, lit slightly from above"""
    h, w = H // 4, W // 4; r = np.random.default_rng(seed); o = np.zeros((h, w)); amp = 1; a, b = sy, sx
    while a > .9:
        n = gaussian_filter(r.standard_normal((h, w)), (a, b), mode=('nearest', 'wrap')); o += amp * n / n.std(); amp *= .56; a /= 2; b /= 2
    o /= o.std(); y = np.linspace(0, H, h)[:, None]
    env = np.clip((bot - y) / 420, 0, 1) * np.clip((y - top) / 260, 0, 1) if top > 0 else np.clip((bot - y) / 420, 0, 1)
    env = env * env * (3 - 2 * env)
    m = np.clip((o + 1.5 * env - thr) / soft, 0, 1); m = m * m * (3 - 2 * m) * env
    G = gaussian_filter(o, 3, mode=('nearest', 'wrap'))
    sh = np.clip(.5 + .9 * (gaussian_filter(o, 1.5, mode=('nearest', 'wrap')) - np.vstack([np.repeat(G[:1], 5, 0), G[:-5]])), 0, 1)
    pad = lambda q: up(np.hstack([q[:, -8:], q, q[:, :8]]), (w + 16) * 4, H)[:, 32:32 + W]
    m, sh = np.clip(pad(m), 0, 1), np.clip(pad(sh), 0, 1)
    rgb = np.array(dark) + (np.array(light) - np.array(dark)) * sh[..., None]
    lit = np.array([.62, .46, .32]) * (.25 + .75 * sh[..., None]) * m[..., None]
    return surf_from(rgb, m), adv_surf(lit)


def tile(c, s, off, al, mask=None, op=cairo.OPERATOR_OVER):
    if al <= .003: return
    p = cairo.SurfacePattern(s); p.set_extend(cairo.EXTEND_REPEAT); p.set_filter(cairo.FILTER_BILINEAR)
    p.set_matrix(cairo.Matrix(x0=off)); c.set_operator(op); c.set_source(p)
    if mask is not None: c.mask(mask)
    else: c.paint_with_alpha(al)
    c.set_operator(cairo.OPERATOR_OVER)


# ---------- the bolt: self-similar midpoint displacement with tapering branches
def frac(p0, p1, rough, lv, r):
    P = np.array([p0, p1], float)
    for _ in range(lv):
        d = P[1:] - P[:-1]; n = np.stack([-d[:, 1], d[:, 0]], 1); k = np.clip(r.standard_normal(len(d)), -1.7, 1.7) * rough
        mid = (P[1:] + P[:-1]) / 2 + n * k[:, None]; Q = np.empty((len(P) + len(mid), 2)); Q[::2] = P; Q[1::2] = mid; P = Q
    return P


def bolt_tree(p0, p1, w0, w1, r, rough=.15, lv=7, nbr=(9, 4, 2), dep=0, out=None, blen=(.20, .46)):
    if out is None: out = []
    P = frac(p0, p1, rough, lv, r); n = len(P); f = np.linspace(0, 1, n)
    wd = w0 + (w1 - w0) * f if dep == 0 else w0 * (1 - f) ** .75 + .35
    out.append((P, wd, dep)); L = math.dist(p0, p1); base = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    if dep < len(nbr) and L > 40:
        side = r.choice([-1, 1])
        for j in range(nbr[dep]):
            s = (j + r.uniform(.15, .85)) / nbr[dep] * (.86 if dep == 0 else .8) + .05; i = min(n - 2, int(s * n)); side = -side if r.random() < .75 else side
            a = base + side * math.radians(r.uniform(24, 52)); l = L * r.uniform(*blen) * (1 - .45 * s) * (1 if r.random() < .6 else .55)
            q = P[i] + l * np.array([math.cos(a), math.sin(a)])
            bolt_tree(tuple(P[i]), tuple(q), wd[i] * r.uniform(.38, .62), .3, r, rough * 1.1, max(3, lv - 1 - dep), nbr, dep + 1, out, blen)
    return out


def raster(tree, w, h, sc=1., br=(1., .80, .60, .45), ox=0.):
    s = cairo.ImageSurface(cairo.FORMAT_A8, w * 2, h * 2); c = cairo.Context(s); c.scale(2, 2); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for P, wd, dep in sorted(tree, key=lambda q: -q[2]):
        f = np.linspace(1, .55 if dep else 1, len(P))
        for i in range(len(P) - 1):
            c.set_line_width(max(.5, wd[i] * sc)); c.set_source_rgba(1, 1, 1, br[dep] * f[i]); c.move_to(P[i][0] + ox, P[i][1]); c.line_to(P[i + 1][0] + ox, P[i + 1][1]); c.stroke()
    s.flush(); a = np.ndarray((h * 2, s.get_stride()), np.uint8, s.get_data())[:, :w * 2].astype(np.float32) / 255
    return a.reshape(h, 2, w, 2).mean((1, 3))


def gl(a, s):  # fast big blur
    if s < 8: return gaussian_filter(a, s)
    k = 4; h, w = a.shape; b = a[:h // k * k, :w // k * k].reshape(h // k, k, w // k, k).mean((1, 3)); return np.maximum(up(gaussian_filter(b, s / k), w, h), 0)


def make_bolt():
    r = np.random.default_rng(BSEED); tr = bolt_tree((812, 590), (706, 1605), 8.5, 3.2, r)
    a = raster(tr, 1420, H)
    yy = np.arange(H)[:, None]; fade = np.clip((yy - 585) / 70, 0, 1) * np.clip((1640 - yy) / 90, 0, 1); a = a * fade
    n = lambda s, g: (gl(a, s) * g)[..., None]
    im = a[..., None] * np.array([1., .97, .90]) + n(2.5, 1.1) * np.array([1., .80, .48]) + n(8, 1.5) * np.array([1., .62, .26]) + n(26, 1.9) * np.array([.95, .50, .16]) + n(80, 2.6) * np.array([.62, .36, .22])
    im += rng.uniform(-.004, .004, (H, 1420, 1)) * (im.max(2, keepdims=True) > .01)
    return adv_surf(im), tr[0][0]


CW, CH_ = 1500, H
def make_close():
    """close-up: bright channel with twisting filaments; returns layer + centre line"""
    r = np.random.default_rng(CSEED); x0 = CW / 2
    P = frac((x0 - 20, 520), (x0 + 14, 2000), .055, 3, r); P = np.vstack([frac(P[i], P[i + 1], .10, 5, r)[:-1] for i in range(len(P) - 1)] + [P[-1:]])
    tr = [(P, np.full(len(P), 13.) * (1 + .22 * np.interp(np.arange(len(P)), np.arange(0, len(P) + 8, 8), r.uniform(-1, 1, len(P) // 8 + 2))), 0)]
    for k in range(4):  # filaments hugging the channel
        idx = np.arange(0, len(P), 16); Q = P[idx].copy(); Q[:, 0] += r.normal(0, 17, len(Q)); Q = np.vstack([frac(Q[i], Q[i + 1], .10, 4, r)[:-1] for i in range(len(Q) - 1)])
        tr.append((Q, np.full(len(Q), 3.), 1))
    for j in range(8):
        i = int((.10 + .82 * (j + r.uniform(.2, .8)) / 8) * len(P)); sd = (-1) ** j; a = math.pi / 2 - sd * math.radians(r.uniform(32, 60)); l = r.uniform(230, 480)
        bolt_tree(tuple(P[i]), tuple(P[i] + l * np.array([math.cos(a), math.sin(a)])), 6.5, .3, r, .15, 6, (0, 4, 2), 1, tr)
    a = raster(tr, CW, CH_, br=(1., .72, .55, .4))
    yy = np.arange(CH_)[:, None]; k = np.clip((yy - 640) / 170, 0, 1); a = a * k * k * (3 - 2 * k)
    n = lambda s, g: (gl(a, s) * g)[..., None]
    im = a[..., None] * np.array([1., .98, .93]) + n(4, .9) * np.array([1., .84, .55]) + n(14, .7) * np.array([1., .62, .20]) + n(44, .6) * np.array([.9, .48, .10])
    ys = np.arange(H); xc = np.interp(ys, P[:, 1], P[:, 0]) - x0; xc = gaussian_filter(xc, 14, mode='nearest')
    return adv_surf(im), xc


def heat(c, t, cx, cam):
    """air around the channel, computed at quarter resolution every frame"""
    q = 6; h, w = H // q, W // q
    X = (np.arange(w) + .5)[None, :] * q; Y = (np.arange(h) + .5)[:, None] * q
    Y0 = 1100 + (Y - 1100) / cam; xc = np.interp(Y0[:, 0], np.arange(H), XC)[:, None] * cam + cx
    v = (t - (6 if t < 12 else 16)) * 14; sh = int(v); fr = v - sh
    nz = HN[sh:sh + h, :w] * (1 - fr) + HN[sh + 1:sh + 1 + h, :w] * fr
    d = np.abs(X - xc) * (1 + .17 * nz)
    d2 = np.abs(X - gaussian_filter(xc, (18, 0), mode='nearest')) * (1 + .035 * nz)
    env = np.clip((Y - 640) / 190, 0, 1); env = env * env * (3 - 2 * env)
    if t < 12:
        k = ss(t, 6.4, 8.0); wd = lerp(26, 215, k) + 26 * cl(t - 8.0, 0, 2); hot = np.exp(-(d / wd) ** 1.5) * ss(t, 6.2, 6.8)
        cold = np.exp(-(d / 430) ** 1.6) * (1 - .55 * k); fw = 0; wave = 0
    else:
        u = max(0, t - 16.8); k = 1 - math.exp(-u * 1.5); wd = lerp(95, 270, k); hot = np.exp(-(d / wd) ** 1.5) * lerp(.85, .62, k)
        cold = np.exp(-(d / 520) ** 1.6) * .8; F = 40 + 690 * (1 - math.exp(-u * 1.05)); lw = 30 + 55 * k
        wave = np.exp(-((d2 - F) / lw) ** 2) * ss(t, 16.75, 17.0) * math.exp(-u * .75) * .85
        wave = wave + np.exp(-np.maximum(F - d2, 0) / 150) * np.clip((F - d2) / 40 + .5, 0, 1) * ss(t, 16.75, 17.0) * math.exp(-u * .9) * .25
    cold = cold * (1 - np.clip(hot * 1.4 + wave * .9, 0, 1)); g2 = np.clip(hot * 1.6 - .75, 0, 1)
    rgb = cold[..., None] * np.array([.07, .20, .52]) + hot[..., None] * np.array([.86, .44, .02]) + g2[..., None] * np.array([.12, .32, .22])
    if t > 12: rgb = rgb + wave[..., None] * np.array([.95, .56, .12])
    s = adv_surf(rgb * env[..., None])
    p = cairo.SurfacePattern(s); p.set_filter(cairo.FILTER_BILINEAR); p.set_extend(cairo.EXTEND_PAD); p.set_matrix(cairo.Matrix(xx=1 / q, yy=1 / q))
    c.set_operator(cairo.OPERATOR_ADD); c.set_source(p); c.paint(); c.set_operator(cairo.OPERATOR_OVER)


PR = np.random.default_rng(31); NP = 330
PA = np.stack([PR.uniform(660, 1920, NP), PR.choice([-1, 1], NP), PR.exponential(1, NP), PR.uniform(2.2, 5.6, NP), PR.uniform(0, 6.28, NP), PR.uniform(.6, 1.25, NP), PR.uniform(.35, .95, NP)], 1)
def air(c, t, cx, cam):
    s6 = t > 12
    for y, sd, e, r, ph, sp, a0 in PA:
        if s6:
            u = max(0, t - 16.8); d = 24 + 60 * min(e, 3.2) + sp * (600 * (1 - math.exp(-u * 1.15)) + 46 * u); v = sp * (600 * 1.15 * math.exp(-u * 1.15) + 46) if u > 0 else 0
            yy = y + 7 * math.sin(1.7 * t + ph) + (ph - 3.14) * 14 * (1 - math.exp(-u)); hotk = math.exp(-u * .55)
        else:
            u = t - 6.0; d = 30 + 150 * min(e, 3.6) + 20 * u * sp; v = 0; yy = 660 + (y - 660 - (16 + 34 * sp) * u) % 1260 + 5 * math.sin(2 * t + ph)
            hotk = ss(lerp(26, 260, ss(t, 6.4, 8.0)) - d, -60, 80)
        x = cx + XC[int(cl(yy, 0, H - 1))] * cam + sd * d
        if not -30 < x < W + 30: continue
        a = a0 * cl((yy - 660) / 150) * cl((H - yy) / 80)
        col = (lerp(.42, 1, hotk), lerp(.68, .84, hotk), lerp(1, .52, hotk)); tl = v * .055
        if tl > 5:
            g = cairo.LinearGradient(x - sd * tl, 0, x, 0); g.add_color_stop_rgba(0, *col, 0); g.add_color_stop_rgba(1, *col, a)
            c.set_source(g); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(r * 1.3); c.move_to(x - sd * tl, yy); c.line_to(x, yy); c.stroke()
        else:
            g = cairo.RadialGradient(x, yy, 0, x, yy, r * 1.7); g.add_color_stop_rgba(0, *col, a); g.add_color_stop_rgba(.4, *col, a * .7); g.add_color_stop_rgba(1, *col, 0)
            c.set_source(g); c.arc(x, yy, r * 1.7, 0, 7); c.fill()


# ---------- Suns
R2, S2 = 262, 1300
def make_sun2():
    """bright amber disc with an even brighter limb; second surface = granulation that turns the other way"""
    yy, xx = np.mgrid[0:S2, 0:S2] - S2 / 2 + .5; r = np.hypot(xx, yy) / R2; e = np.maximum(r - 1, 0)
    n = up(fbm(S2 // 2, S2 // 2, 9, 11), S2, S2); n2 = up(fbm(S2 // 2, S2 // 2, 34, 12), S2, S2)
    rim = np.exp(-np.maximum(1 - r, 0) / .045); rim2 = np.exp(-np.maximum(1 - r, 0) / .16)
    base = np.array([.97, .50, .09]) * (1 + .10 * n + .07 * n2)[..., None]
    disc = base + rim2[..., None] * np.array([.06, .20, .10]) + rim[..., None] * np.array([.10, .34, .55])
    gn = up(fbm(S2 // 2, S2 // 2, 6, 19), S2, S2); ga = np.clip(np.abs(gn) - .25, 0, 1.6) * .24 * np.clip((.97 - r) / .10, 0, 1)
    gran = surf_from(np.where(gn[..., None] > 0, np.array([1., .86, .42]), np.array([.74, .25, .02])), ga)
    halo = (.80 * np.exp(-e * 9) + .34 * np.exp(-e * 2.6)) * np.clip((S2 / 2 / R2 - r) / .9, 0, 1); halo += rng.uniform(-.003, .003, halo.shape) * (halo > .01)
    m = np.clip((1 - r) * R2 + .5, 0, 1); hc = np.array([1., .56, .16]) + np.array([0, .24, .24]) * np.exp(-e * 14)[..., None]
    A = m + (1 - m) * np.clip(halo, 0, 1)
    return surf_from((np.clip(disc, 0, 1) * m[..., None] + hc * ((1 - m) * halo)[..., None]) / np.maximum(A, 1e-4)[..., None], A), gran


R5 = 335
def make_cut():
    """sphere with one octant removed (ray-cast): surface image, and rho map of the interior"""
    S = 2 * R5 + 8; yy, xx = np.mgrid[0:S, 0:S].astype(np.float32); x = (xx + .5 - S / 2) / R5; y = -(yy + .5 - S / 2) / R5; r = np.hypot(x, y)
    k = np.where(r > .999, .999 / np.maximum(r, 1e-6), 1); x, y = x * k, y * k; z = np.sqrt(np.maximum(1 - x * x - y * y, 0))
    ax = [np.array([math.sqrt(2 / 3) * math.cos(math.radians(a)), math.sqrt(2 / 3) * math.sin(math.radians(a)), 1 / math.sqrt(3)]) for a in (90, 210, 330)]
    yw, pt = math.radians(17), math.radians(-13)
    Ry = np.array([[math.cos(yw), 0, math.sin(yw)], [0, 1, 0], [-math.sin(yw), 0, math.cos(yw)]]); Rx = np.array([[1, 0, 0], [0, math.cos(pt), -math.sin(pt)], [0, math.sin(pt), math.cos(pt)]])
    ax = [Ry @ Rx @ a for a in ax]
    q = np.stack([x * a[0] + y * a[1] + z * a[2] for a in ax]); soft = np.clip(q.min(0) * R5 * .8 + .5, 0, 1)
    s = np.stack([q[i] / ax[i][2] for i in range(3)]); f = s.argmin(0); st = np.maximum(s.min(0), 0); zh = z - st; rho = np.sqrt(x * x + y * y + zh * zh)
    rc = .25; hc = np.hypot(x, y); zc = np.sqrt(np.maximum(rc * rc - hc * hc, 0)); core = np.clip((rc - hc) * R5 + .5, 0, 1) * (zc >= zh - .02)
    n = up(fbm(S // 2, S // 2, 9, 41), S, S); n2 = up(fbm(S // 2, S // 2, 40, 42), S, S)
    mu = z; surf = (np.array([.95, .42, .08]) + np.array([.05, .30, .22]) * (mu ** .7)[..., None]) * (.66 + .34 * mu + .08 * n + .05 * n2)[..., None]
    surf += np.exp(-(1 - np.minimum(r, 1)) / .03)[..., None] * np.array([.3, .3, .15])
    surf = np.clip(surf, 0, 1) ** np.array([.75, 1.25, 1.5])
    edge = np.exp(-(np.abs(q.min(0)) * R5 / 3.5) ** 2) * (r < 1); surf += edge[..., None] * np.array([.35, .30, .15])
    shade = np.array([1., .80, .90])[f]
    w = np.clip((rho - .70) / .03, 0, 1)
    inn = np.array([.46, .17, .055]) * (1 - w)[..., None] + np.array([.58, .20, .05]) * (w * (1 + .16 * n))[..., None]
    inn = inn * shade[..., None] * (1.15 - .35 * rho)[..., None] - (np.exp(-((rho - .70) / .008) ** 2) * .12)[..., None]
    m = np.clip((1 - r) * R5 + .5, 0, 1)
    return dict(S=S, m=m.astype(np.float32), soft=soft.astype(np.float32), surf=np.clip(surf, 0, 1).astype(np.float32), inn=np.clip(inn, 0, 1).astype(np.float32), rho=rho.astype(np.float32),
                core=core.astype(np.float32), shade=shade.astype(np.float32), cz=np.sqrt(np.maximum(1 - (hc / rc) ** 2, 0)).astype(np.float32), n=n.astype(np.float32))


def leader(c, x1, y1, x2, y2, k, al, col=(1, 1, 1)):
    """pointer: grows from (x1,y1) to (x2,y2), dot at the target"""
    if al <= .003 or k <= 0: return
    x, y = lerp(x1, x2, k), lerp(y1, y2, k); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(9); c.set_source_rgba(.02, .03, .10, .45 * al); c.move_to(x1, y1); c.line_to(x, y); c.stroke()
    c.set_line_width(4); c.set_source_rgba(*col, .95 * al); c.move_to(x1, y1); c.line_to(x, y); c.stroke()
    if k > .97: c.arc(x2, y2, 9, 0, 7); c.fill()


def scene5(c, t):
    cx, cy = 540, 1040; z = lerp(.955, 1.03, cl((t - 12.6) / 4)); K = CUT
    # corona
    c.save(); c.translate(cx, cy); s = z * R5 / R2; c.rotate(.05 * (t - 12.6)); c.scale(s, s); c.set_source_surface(SUN2, -S2 / 2, -S2 / 2); c.paint_with_alpha(.85); c.restore()
    p = ss(t, 13.15, 15.0); F = lerp(1.06, .20, p); on = ss(t, 14.65, 15.35)
    rho = K['rho']; lit = np.clip((rho - F) / .10, 0, 1); ring = np.exp(-((rho - F) / .050) ** 2) * (1 - on)
    g = (.62 + .50 * lit * (1.1 - .5 * rho))[..., None] * K['inn'] + (ring * K['shade'])[..., None] * np.array([.95, .66, .28], np.float32)
    g += (on * np.exp(-np.maximum(rho - .25, 0) / .16) * K['shade'])[..., None] * np.array([.85, .55, .20], np.float32)
    # slow swell of light from the core outwards keeps the picture alive (gentle)
    if t > 15.0:
        q = ((t - 15.0) * .42) % 1; g += (np.exp(-((rho - .25 - .75 * q) / .10) ** 2) * .20 * math.sin(math.pi * q) * K['shade'])[..., None] * np.array([1., .7, .35], np.float32)
    cb = np.array([.42, .15, .05], np.float32) * (.5 + .5 * K['cz'])[..., None]; ch = np.array([1., .93, .74], np.float32) * (.80 + .20 * K['cz'])[..., None]
    co = (cb * (1 - on) + ch * on) * (1 + .04 * K['n'])[..., None]; g = g * (1 - K['core'][..., None]) + co * K['core'][..., None]
    sr = K['surf'] * (.80 + .20 * math.cos(2.2 * (t - 12.8)) * .4 + .55 * np.exp(-((F - 1.0) / .06) ** 2))
    im = sr * (1 - K['soft'][..., None]) + g * K['soft'][..., None]; s = surf_from(im, K['m']); S = K['S']
    c.save(); c.translate(cx, cy); c.scale(z, z); c.set_source_surface(s, -S / 2, -S / 2); c.paint(); c.restore()
    if on > 0:
        pu = 1 + .05 * math.sin(2.4 * (t - 15)); g_ = cairo.RadialGradient(cx, cy, 30, cx, cy, 300 * pu)
        g_.add_color_stop_rgba(0, 1, .86, .55, .55 * on); g_.add_color_stop_rgba(.35, 1, .70, .32, .24 * on); g_.add_color_stop_rgba(1, 1, .6, .2, 0)
        c.set_operator(cairo.OPERATOR_ADD); c.set_source(g_); c.arc(cx, cy, 300 * pu, 0, 7); c.fill(); c.set_operator(cairo.OPERATOR_OVER)
    lo = 1 - ss(t, 16.02, 16.2); a = ss(t, 13.0, 13.3) * lo; an = math.radians(128); r = R5 * z * .985
    leader(c, 215, 1428, cx + r * math.cos(an), cy + r * math.sin(an), ss(t, 13.05, 13.5), a); text(c, 'sirti', 46, 205, 1462, (255, 255, 255), a)
    b = ss(t, 14.5, 14.85) * lo; leader(c, 690, 1428, cx + 42, cy + 48, ss(t, 14.5, 15.0), b, (1, 1, 1)); text(c, 'markazi (taxminan)', 46, 700, 1462, (255, 196, 92), b)
    text(c, 'masshtab shartli', 36, 540, 1562, (178, 196, 232), a)


# ---------- text helpers for counters
_f = {}
def text_w(s, size):
    f = _f.setdefault(size, ImageFont.truetype(FONT, size)); return f.getlength(s)
def counter(c, v, vmax, size, xc, y, al, col=(255, 255, 255)):
    """'27 700 °C' with fixed digit slots centred on the final string: nothing jitters"""
    if al <= .003: return
    fmt = lambda q: f'{int(round(q)):,}'.replace(',', NB); dw = sum(text_w(d, size) for d in '0235679') / 7; sp = size * .24
    wd = lambda s: sum(sp if h == NB else dw for h in s); tail = '°C'; tw = text_w(tail, size); full = wd(fmt(vmax)) + sp + tw
    x = xc + full / 2; text(c, tail, size, x - tw / 2, y, col, al); x -= tw + sp
    for ch in reversed(fmt(v)):
        w = sp if ch == NB else dw
        if ch != NB: text(c, ch, size, x - w / 2, y, col, al)
        x -= w


# ---------- scene 4: bars from zero, true proportion
BASE, KB = 1478, 740 / 27700
def scene4(c, t):
    lo = 1 - ss(t, 12.47, 12.65)
    bw = 250; xa, xb = 300, 745; ks = ss(t, 9.62, 10.0); ha = 5500 * KB; hb = 27700 * KB
    T0, ST = 9.95, .26; f = sum(ss(t, T0 + i * ST, T0 + i * ST + .23) for i in range(5)) / 5
    def bar(x, h, hf, c0, c1, ph):
        if h < 1: return
        g = cairo.LinearGradient(0, BASE, 0, BASE - hf); g.add_color_stop_rgb(0, *c0); g.add_color_stop_rgb(1, *c1); c.set_source(g); c.rectangle(x - bw / 2, BASE - h, bw, h); c.fill()
        g = cairo.LinearGradient(x - bw / 2, 0, x + bw / 2, 0); g.add_color_stop_rgba(0, 1, 1, 1, .22); g.add_color_stop_rgba(.35, 1, 1, 1, .02); g.add_color_stop_rgba(1, 0, 0, .1, .20); c.set_source(g); c.rectangle(x - bw / 2, BASE - h, bw, h); c.fill()
        yb = BASE - ((t - 9.6) * .55 + ph) % 1.4 * 860   # slow band of light rising through both bars
        g = cairo.LinearGradient(0, yb - 110, 0, yb + 110); g.add_color_stop_rgba(0, 1, 1, .9, 0); g.add_color_stop_rgba(.5, 1, 1, .9, .28); g.add_color_stop_rgba(1, 1, 1, .9, 0); c.set_source(g); c.rectangle(x - bw / 2, BASE - h, bw, h); c.fill()
    # glow behind the second bar
    h2 = hb * f; g = cairo.RadialGradient(xb, BASE - h2 / 2, 40, xb, BASE - h2 / 2, 470); g.add_color_stop_rgba(0, 1, .62, .25, .30 * f); g.add_color_stop_rgba(1, 1, .6, .2, 0); c.set_source(g); c.paint()
    bar(xa, ha * ks, ha, (.86, .34, .08), (1., .60, .18), .2); bar(xb, h2, hb, (.98, .56, .16), (1., .95, .80), .2)
    # step marks, one per fifth
    for i in range(5):
        k = ss(t, T0 + i * ST + .05, T0 + i * ST + .3); y = BASE - hb * i / 5
        if i and k > 0: c.set_source_rgba(.05, .06, .18, .75 * k); c.rectangle(xb - bw / 2, y - 2, bw, 4); c.fill()
        text(c, f'{i + 1}', 52, xb, y - hb / 10, (52, 28, 12), k * lo, shadow=False)
    e = ss(t, 9.9, 10.35)   # height of the Sun bar carried across
    if e > 0:
        c.set_dash([10, 12]); c.set_line_width(4); c.set_source_rgba(1, .80, .45, .85); c.move_to(xa + bw / 2 + 10, BASE - ha); c.line_to(lerp(xa + bw / 2 + 10, xb - bw / 2 - 10, e), BASE - ha); c.stroke(); c.set_dash([])
    c.set_line_width(5); c.set_source_rgba(.80, .87, 1, .9); c.move_to(130, BASE + 2); c.line_to(130 + 820 * ss(t, 9.5, 9.8), BASE + 2); c.stroke()
    counter(c, 5500 * ks, 5500, 58, xa, BASE - ha * ks - 50, lo); counter(c, 27700 * f, 27700, 62, xb, BASE - h2 - 54, ss(t, 9.85, 10.0) * lo, (255, 196, 92))
    text(c, '0', 38, 108, BASE + 2, (190, 205, 235), lo); text(c, 'Quyosh sirti', 44, xa, BASE + 60, (225, 232, 250), lo); text(c, 'Chaqmoq (gacha)', 44, xb + 5, BASE + 60, (225, 232, 250), lo)


# ---------- scene 7: skyline and sound rings
SKY = lambda x: 1418 - 34 * math.sin(x / 190 + 1.0) - 14 * math.sin(x / 71 + .4) - 5 * math.sin(x / 23)
BX7, BY7 = 600, 1040
def make_hills():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s); r = np.random.default_rng(12)
    def hill(f, top, bot, y0):
        c.move_to(0, H); [c.line_to(x, f(x)) for x in range(0, W + 9, 6)]; c.line_to(W, H); c.close_path()
        g = cairo.LinearGradient(0, y0, 0, y0 + 330); g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(1, *bot); c.set_source(g); c.fill()
    hill(SKY, (.075, .075, .185), (.03, .035, .10), 1370)
    x = 0
    while x < W:   # distant tree line
        h = r.uniform(8, 24); y = SKY(x) + 4; c.set_source_rgb(.062, .064, .160); c.move_to(x - h * .32, y); c.line_to(x, y - h); c.line_to(x + h * .32, y); c.close_path(); c.fill(); x += r.uniform(6, 26)
    f2 = lambda x: 1530 + 40 * math.sin(x / 240 + 2.4) + 9 * math.sin(x / 58); hill(f2, (.045, .048, .130), (.018, .022, .07), 1490)
    for x in (150, 205, 262, 300, 838, 905, 950):   # little village
        y = f2(x) + 34 + (x % 5) * 5; w = 34; c.set_source_rgb(.026, .028, .080); c.rectangle(x - w / 2, y - 22, w, 24); c.fill(); c.move_to(x - w * .65, y - 21); c.line_to(x, y - 42); c.line_to(x + w * .65, y - 21); c.close_path(); c.fill()
        g = cairo.RadialGradient(x, y - 11, 0, x, y - 11, 24); g.add_color_stop_rgba(0, 1, .72, .3, .45); g.add_color_stop_rgba(1, 1, .7, .3, 0); c.set_source(g); c.arc(x, y - 11, 24, 0, 7); c.fill()
        c.set_source_rgb(1, .80, .42); c.rectangle(x - 4, y - 16, 8, 10); c.fill()
    # warm light of the strike on the near slope
    c.set_operator(cairo.OPERATOR_ATOP); c.save(); c.translate(BX7, SKY(BX7)); c.scale(1, .32); g = cairo.RadialGradient(0, 0, 0, 0, 0, 420); g.add_color_stop_rgba(0, 1, .74, .40, .62); g.add_color_stop_rgba(.3, 1, .6, .28, .24); g.add_color_stop_rgba(1, 1, .6, .2, 0); c.set_source(g); c.paint(); c.restore()
    return s


def rings(c, t):
    A = ss(t, 19.75, 20.15) * (1 - ss(t, 22.75, 23.7))
    if A <= .003: return
    c.push_group()
    for j in range(12):
        t0 = 19.75 + j * .42; u = t - t0
        if u <= 0 or t0 > 22.7: continue
        r = 30 + 265 * u; a = cl(u / .3) * max(0, 1 - r / 860) ** 1.1
        if a <= .003: continue
        for w, k in ((44, .07), (24, .13), (7, .85)):
            c.set_line_width(w * (.7 + r / 900)); c.set_source_rgba(1, .72, .30, k * a); c.arc(RX, BY7, r, 0, 2 * math.pi); c.stroke()
    c.pop_group_to_source(); g = cairo.LinearGradient(0, 615, 0, 800); g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, A); c.mask(g)


# ---------- floating motes, periodic over the loop
MT = [(rng.uniform(0, W), rng.uniform(0, H), int(rng.integers(1, 4)), rng.uniform(1.6, 4.2), rng.uniform(.25, .7), rng.uniform(0, 6.28), int(rng.integers(2, 6)), rng.random() < .6) for _ in range(70)]
def motes(c, t, al):
    if al <= .003: return
    p = t / DUR
    for x, y, k, r, a, ph, wv, warm in MT:
        yy = (y - k * p * (H + 60)) % (H + 60) - 30; xx = x + 34 * math.sin(2 * math.pi * wv * p + ph); col = (1, .78, .45) if warm else (.62, .80, 1)
        a = a * al * (1 if not 230 < yy < 620 else .45); g = cairo.RadialGradient(xx, yy, 0, xx, yy, r * 1.8); g.add_color_stop_rgba(0, *col, a); g.add_color_stop_rgba(.35, *col, a * .6); g.add_color_stop_rgba(1, *col, 0); c.set_source(g); c.arc(xx, yy, r * 1.8, 0, 7); c.fill()


def flash_env(t):   # two soft glows: 0.15 s rise, 0.5 s fade
    for t0 in (.8, 16.8):
        if t0 - .16 < t < t0 + .56: return ss(t, t0 - .16, t0) if t < t0 else 1 - ss(t, t0, t0 + .55)
    return 0.


def put_bolt(c, t, al, sc, ax, ay, bx, by):
    """bolt layer scaled so that layer point (ax,ay) lands on (bx,by)"""
    if al <= .003: return
    c.save(); c.translate(bx, by); c.scale(sc, sc); c.translate(-ax, -ay); c.set_operator(cairo.OPERATOR_ADD); c.set_source_surface(BOLT, 0, 0); c.paint_with_alpha(min(al, 1)); c.restore()


def frame(t, c):
    c.set_source_surface(BG, 0, 0); c.paint(); p = 2 * math.pi * t / DUR; fl = flash_env(t)
    quiet = max(win(t, 3.0, 6.0, .8), win(t, 9.6, 16.4, .8)); close = max(win(t, 6.25, 9.6, .5), win(t, 16.4, 19.65, .4))
    if quiet > .003:
        c.set_source_surface(STARS, -60 + 40 * math.sin(p), -60 + 24 * math.cos(p)); c.paint_with_alpha(.7 * quiet)
    # clouds: two parallax decks, one and two wraps per loop
    ca = 1 - .55 * quiet - .25 * close; o1, o2 = W * t / DUR, 2 * W * t / DUR
    tile(c, CL1[0], o1, ca); tile(c, CL2[0], o2, ca)
    # light of the bolt on the clouds
    s7 = ss(t, 19.5, 20.2) * (1 - ss(t, 23.0, 25.3)) if t > 19 else 0; bx = lerp(790, 640, s7); by = lerp(640, 660, s7)
    st = (1 - quiet) * (1 - close) * .42
    for lv, R in ((st, 520), (fl * .95, 1150)):
        if lv > .003:
            xx = bx if t < 16 or t > 19.4 else CXC; g = cairo.RadialGradient(xx, by, 0, xx, by, R); g.add_color_stop_rgba(0, 1, 1, 1, lv); g.add_color_stop_rgba(.4, 1, 1, 1, lv * .5); g.add_color_stop_rgba(1, 1, 1, 1, 0)
            tile(c, CL1[1], o1, 1, g, cairo.OPERATOR_ADD); tile(c, CL2[1], o2, 1, g, cairo.OPERATOR_ADD)
    if fl > 0:
        xx = 770 if t < 3 else CXC; g = cairo.RadialGradient(xx, 1080, 0, xx, 1080, 1250); g.add_color_stop_rgba(0, 1, .78, .50, .40 * fl); g.add_color_stop_rgba(.35, .85, .58, .45, .21 * fl); g.add_color_stop_rgba(1, .35, .32, .55, .07 * fl)
        c.set_operator(cairo.OPERATOR_ADD); c.set_source(g); c.paint(); c.set_operator(cairo.OPERATOR_OVER)
    motes(c, t, 1 - .5 * close)
    # sound rings, behind hills
    if t > 19: rings(c, t)
    # the bolt
    ax, ay = 768, 1100
    if t < 9:
        put_bolt(c, t, lerp(1, .13, ss(t, 3.0, 3.6)) * (1 - ss(t, 5.8, 6.2)), 1 + .10 * ss(t, 3, 6.2), ax, ay, ax, ay)
    elif t > 19:
        z = 1 - ss(t, 19.45, 20.2); al = ss(t, 19.5, 20.0); k8 = ss(t, 22.9, 25.4)
        sc = lerp(math.exp(math.log(.80) + math.log(1.25) * z), 1, k8)
        # scene 7: foot (706,1605) sits on the skyline at BX7; scene 8: identity
        gx, gy = lerp(ax, 706, 1 - z), lerp(ay, 1612, 1 - z); tx, ty = lerp(CXC, BX7, 1 - z), lerp(ay, SKY(BX7) + 8, 1 - z)
        put_bolt(c, t, al, sc, gx, gy, lerp(tx, gx, k8), lerp(ty, gy, k8))
    if fl > 0 and t < 3: put_bolt(c, t, .45 * fl, 1, 0, 0, 0, 0)
    if t > 19:
        hy = 560 * (1 - ss(t, 19.45, 20.25)) + 620 * ss(t, 22.85, 24.5)
        if hy < 555: c.set_source_surface(HILLS, 0, round(hy)); c.paint()
    # close-up of the channel
    if close > .003:
        cx = CXL if t < 12 else CXC; cam = lerp(1, 1.07, cl((t - 6) / 3.8)) if t < 12 else lerp(1.07, 1.0, cl((t - 16.2) / 3.6)); cx += (t - (8 if t < 12 else 18)) * 5
        c.push_group(); heat(c, t, cx, cam); air(c, t, cx, cam)
        c.save(); c.translate(cx, 1100); c.scale(cam, cam); c.set_operator(cairo.OPERATOR_ADD); c.set_source_surface(CLOSE, -CW / 2, -1100); c.paint(); c.restore()
        c.pop_group_to_source(); c.set_operator(cairo.OPERATOR_ADD); c.paint_with_alpha(close); c.set_operator(cairo.OPERATOR_OVER)
    # Sun of scenes 1, 2, 8
    if t < 7 or t > 22.7:
        if t < 7:
            k = ss(t, 3.0, 4.0); o = ss(t, 5.8, 6.7); x, y, r = lerp(S1[0], 540, k) - 1000 * o, lerp(S1[1], 1040, k), lerp(S1[2], R2 * lerp(.97, 1.04, cl((t - 3.6) / 3)), k)
        else:
            k = 0; o = 1 - ss(t, 22.9, 25.0); x, y, r = S1[0] - 480 * o, S1[1] + 60 * o, S1[2]
        kk = ss(k, .35, 1); sun(c, x, y, r, t, 1 - kk)
        if kk > 0: c.save(); c.translate(x, y); c.rotate(.07 * t); c.scale(r / R2, r / R2); c.set_source_surface(SUN2, -S2 / 2, -S2 / 2); c.paint_with_alpha(kk); c.rotate(-.30 * t); c.set_source_surface(GRAN, -S2 / 2, -S2 / 2); c.paint_with_alpha(kk); c.restore()
        if 3 < t < 6.2:
            a = ss(t, 3.75, 4.0) * (1 - ss(t, 5.8, 6.0)); an = math.radians(52)
            leader(c, 805, 1440, x + r * math.cos(an), y + r * math.sin(an), ss(t, 3.75, 4.1), a, (1, .86, .55)); counter(c, 5500 * ss(t, 3.55, 4.45), 5500, 124, 640, 1520, ss(t, 3.45, 3.7) * (1 - ss(t, 5.8, 6.0)), (255, 196, 92))
    if 6 < t < 9.8:
        a = ss(t, 6.45, 6.75) * (1 - ss(t, 9.4, 9.6)); counter(c, 27700 * ss(t, 6.5, 8.05), 27700, 118, 705, 1130, a); text(c, 'gacha', 64, 705, 1236, (255, 196, 92), a * ss(t, 8.05, 8.25))
    for a, b, fn in ((9.72, 12.8, scene4), (12.8, 16.4, scene5)):
        al = win(t, a, b, .3)
        if al > .003: c.push_group(); fn(c, t); c.pop_group_to_source(); c.paint_with_alpha(al)
    text(c, 'Ajabo', 34, W / 2, 158, (225, 232, 250), .62)
    for i in range(8):
        a, b = SC[i], SC[i + 1]
        if a <= t < b:
            al = (1 if i == 0 else cl((t - a + 1 / 30) / .15)) * (1 if i == 7 else cl((b - t) / .15)); s, w, h, z = CAPI[i]; c.set_source_surface(s, round((W - w) / 2), round(425 - h / 2)); c.paint_with_alpha(al)


BSEED, CSEED = int(os.environ.get('BS', 29)), int(os.environ.get('CS', 3))
def setup():
    global RX, BG, STARS, CL1, CL2, BOLT, CLOSE, XC, HN, SUN, SUN2, GRAN, CUT, HILLS, CAPI
    BG = make_bg((.022, .030, .105), (.060, .072, .225), (.105, .090, .240))
    STARS = make_stars(170, .7, 1.8, 1)
    CL1 = make_clouds(51, 46, 24, .75, 2.0, (.050, .060, .170), (.150, .165, .340), 0, 1060); CL2 = make_clouds(57, 34, 14, 1.45, 1.6, (.036, .044, .135), (.125, .140, .300), 0, 800)
    BOLT, P = make_bolt(); RX = BX7 + .80 * (np.interp(1605 - (SKY(BX7) + 8 - BY7) / .80, P[:, 1], P[:, 0]) - 706); CLOSE, XC = make_close(); HN = np.clip(fbm(H // 6 + 240, W // 6, 14, 77), -2.2, 2.2); SUN = make_sun(); SUN2, GRAN = make_sun2(); CUT = make_cut(); HILLS = make_hills()
    CAPI = [text_img(x.split('|'), 96) for x in CAPS]
    print('caption sizes', [z[3] for z in CAPI], 'widths', [z[1] - 120 for z in CAPI], 'heights', [z[2] - 120 for z in CAPI], flush=True)


def draw(t):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); frame(t, cairo.Context(s)); s.flush(); return s


# ---------- audio: everything synthesised, circular buffer so the loop is seamless
def audio():
    import wave, re
    SR = 48000; n = int(SR * DUR); t = np.arange(n) / SR; r = np.random.default_rng(3); dry = np.zeros((2, n)); wet = np.zeros((2, n))
    q = lambda f: round(f * DUR) / DUR; m = lambda k: 440 * 2 ** ((k - 69) / 12)
    def env(a, b, f=1.2):   # circular window
        mid, hw = (a + b) / 2, (b - a) / 2; d = np.abs((t - mid + DUR / 2) % DUR - DUR / 2); return np.sin(np.clip((hw + f / 2 - d) / f, 0, 1) * np.pi / 2)
    CH = [(0, 3, (38, 50, 57, 62, 65)), (3, 6, (41, 53, 60, 65, 69)), (6, 9.6, (43, 55, 58, 62, 67)), (9.6, 12.8, (46, 53, 58, 65, 70)), (12.8, 16.4, (39, 51, 58, 63, 67)),
          (16.4, 19.6, (36, 48, 55, 60, 64)), (19.6, 22.8, (38, 50, 57, 62, 65)), (22.8, 26, (45, 52, 57, 62, 64))]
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
    put(rumble(4.2, .35, 200), .55, .25, .10, .8)                                                      # 1 distant rumble
    put(bell(53, 4), 3.0, 0, .22); put(bell(60, 3.5), 3.1, -.2, .13); put(sweep(1.1, 250, 700), 2.8, -.2, .025)   # 2 warm note
    for i in range(10): put(bell(77 + (i % 2) * 2, .32, .5), 3.62 + .80 * (i / 9), .2, .042, .4)
    put(bell(65, 2.8), 4.45, .1, .13)
    put(sweep(2.4, 700, 5200, .8), 5.85, -.1, .032, 1.2)                                               # 3 rising shimmer
    for i, k in enumerate((67, 70, 74, 79, 82, 86, 91, 94)): put(bell(k, 2.0, .5), 6.45 + i * .20, (-1) ** i * .5, .050 + .003 * i, 1.2)
    put(bell(55, 3.4), 8.05, -.2, .17); put(bell(74, 3), 8.05, .2, .10)
    for i, k in enumerate((58, 62, 65, 70, 74)): put(pluck(k), 9.95 + i * .26, -.3 + .15 * i, .19)      # 4 five plucks
    x = np.arange(int(4.4 * SR)) / SR; sw = (np.sin(2 * np.pi * 77.8 * x) + .55 * np.sin(2 * np.pi * 116.5 * x + .5) + .35 * np.sin(2 * np.pi * 155.6 * x) + .16 * np.sin(2 * np.pi * 311.1 * x)) * np.interp(x, (0, 2.4, 3.2, 4.4), (0, 1, .6, 0)) ** 1.4
    put(sw, 12.7, 0, .16, .7); put(sweep(2.6, 1400, 220, .75), 12.7, 0, .032)                            # 5 deep swell
    for i, k in enumerate((63, 70, 75, 79)): put(bell(k, 3), 15.0 + .03 * i, (i - 1.5) * .3, .085, 1)
    put(sweep(2.3, 1500, 240, .13), 16.62, -.55, .085, .9); put(sweep(2.3, 1500, 240, .13), 16.62, .55, .085, .9)  # 6 whoosh outward
    x = np.arange(int(1.3 * SR)) / SR; put(np.sin(2 * np.pi * (52 * x + 9 * (1 - np.exp(-x * 7)))) * np.exp(-x * 3.4) * np.minimum(x / .02, 1), 16.76, 0, .24, .4)
    for i, k in enumerate((72, 67, 64)): put(bell(k, 2.6, .6), 17.5 + i * .5, .3 - .3 * i, .075, 1)
    put(rumble(5.2, .30, 330, 7), 19.55, -.25, .17, .7); put(rumble(5.0, .55, 260, 6), 19.75, .35, .13, .8)      # 7 rolling thunder
    put(rumble(4.0, .8, 160, 4), 22.6, .1, .055, .9)
    for i, k in enumerate((69, 64, 62)): put(bell(k, 3, .6), 23.4 + i * .8, .3 - .3 * i, .08, 1)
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
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr0', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', D + 'audio.wav',
            '-map', '0:v', '-map', '1:a', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-maxrate', '6M', '-bufsize', '12M', '-g', '60',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', '26', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
        for i in range(N):
            p.stdin.write(draw(i / FPS).get_data())
            if i % 60 == 0: print(i, round(time.time() - T0), flush=True)
        p.stdin.close(); assert p.wait() == 0
        import shutil; shutil.move(out, OUT); print('DONE', round(time.time() - T0), flush=True)
