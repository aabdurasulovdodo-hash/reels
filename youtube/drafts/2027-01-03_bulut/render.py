# -*- coding: utf-8 -*-
"""Ajabo Short: Bu bulut fildan og'ir (25 s).
usage: PYTHONPATH=/tmp/pylibs python3 render.py audio | still T [T..] | video      (audio first, then video)
The cloud is a small volume (spheres + noise) lit once in numpy; the elephant is built from inflated, lit part masks. Both are cached
as sprites and only moved, sheared and breathed per frame. pose(t) is pure; every background period divides 25 s."""
import sys, os, math, subprocess, time
import numpy as np, cairo, cv2
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '2027-01-03_bulut.mp4')
D = '/tmp/bulut/'
W, H, FPS, DUR = 1080, 1920, 30, 25.0
N = int(FPS * DUR); TAU = 2 * math.pi
FONT = '/usr/share/fonts/truetype/google-fonts/Poppins-%s.ttf'
SC = [0, 2.8, 6.2, 9.4, 12.6, 15.4, 18.8, 21.8, 25.0]
CAPS = [
    "Bu bulut|*fildan og\u2018ir!*",
    "Ichida *taxminan*|*500\u00a0tonna* suv bor",
    "Bu nechta|*filga teng?*",
    "Taxminan|*100\u00a0ta fil!*",
    "Nega u|*tushib ketmaydi?*",
    "Tomchilari mayda,|*juda sekin tushadi*",
    "Ko\u2018tarilgan havo|*ushlab turadi*",
    "Yengil ko\u2018rinadi,|lekin\u2026",
]
AMB = (1.0, .706, .243)
RED, WHITE, GOLD = (.94, .12, .17), (1, 1, 1), (1.0, .77, .28)


# ---------- helpers
def cl(x, a=0., b=1.): return max(a, min(b, x))
def ss(t, a, b):
    x = cl((t - a) / (b - a)); return x * x * x * (x * (6 * x - 15) + 10)
def ease(x): x = cl(x); return x * x * (3 - 2 * x)
def lerp(a, b, x): return a + (b - a) * x
def V(*a): return np.array(a, np.float32)
def blur(a, s): return cv2.GaussianBlur(a, (0, 0), s, borderType=cv2.BORDER_REFLECT)
def fbm(h, w, cell, seed, octv=6, gain=.55):
    r = np.random.default_rng(seed); o = np.zeros((h, w), np.float32); amp = 1.; cy, cx = (cell, cell) if np.isscalar(cell) else cell
    for _ in range(octv):
        g = r.standard_normal((int(h / cy) + 5, int(w / cx) + 5)).astype(np.float32)
        yy = (np.arange(h) / cy + 1.5).astype(np.float32); xx = (np.arange(w) / cx + 1.5).astype(np.float32)
        o += amp * cv2.remap(g, *np.meshgrid(xx, yy), cv2.INTER_CUBIC); amp *= gain; cy /= 2; cx /= 2
        if min(cx, cy) < 1: break
    return o / o.std()
def lin(c, x0, y0, x1, y1, st):
    g = cairo.LinearGradient(x0, y0, x1, y1); [g.add_color_stop_rgba(o, *col) for o, col in st]; c.set_source(g)
def rad(c, x, y, r, st):
    g = cairo.RadialGradient(x, y, 0, x, y, r); [g.add_color_stop_rgba(o, *col) for o, col in st]; c.set_source(g)
def glow(c, x, y, r, col, a):
    if a <= .003: return
    rad(c, x, y, r, [(0, (*col, a)), (.3, (*col, a * .55)), (.6, (*col, a * .17)), (1, (*col, 0))]); c.arc(x, y, r, 0, 7); c.fill()
def rr(c, x, y, w, h, r):
    c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2); c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()


# ---------- text
_tc = {}
def text_img(lines, size, col=(255, 255, 255), acc=(255, 180, 62), lh=1.17, maxw=896, face='Bold'):
    k = (tuple(lines), size, col, face)
    if k in _tc: return _tc[k]
    while True:
        f = ImageFont.truetype(FONT % face, size); ws = [f.getlength(l.replace('*', '')) for l in lines]
        if max(ws) <= maxw: break
        size -= 1
    pad = 60; h = int(size * lh * len(lines)) + 2 * pad; w = int(max(ws)) + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        x = (w - ws[i]) / 2; y = pad + int(size * lh * i) + int(size * .93)
        for j, part in enumerate(l.split('*')):
            if part: d.text((x, y), part, font=f, fill=(acc if j % 2 else col) + (255,), anchor='ls'); x += f.getlength(part)
    a = np.asarray(im).astype(np.float32) / 255; al = a[..., 3].copy()
    sa = np.clip(blur(al, 13) * .85 + blur(al, 3) * .5, 0, .8) * (1 - al)
    rgb = a[..., :3] * al[..., None] + V(.012, .018, .07) * sa[..., None]
    o = np.empty((h, w, 4), np.uint8); o[..., :3] = rgb[..., ::-1] * 255 + .5; o[..., 3] = (al + sa) * 255 + .5
    _tc[k] = (cairo.ImageSurface.create_for_data(o, cairo.FORMAT_ARGB32, w, h, w * 4), w, h, size); return _tc[k]
def text(c, s, size, x, y, col=(255, 255, 255), al=1., anchor=0, face='Bold'):
    """x,y = centre of the line; anchor -1 left edge, 1 right edge"""
    if al <= .003: return
    sf, w, h, _ = text_img([s], size, col, face=face)
    c.set_source_surface(sf, round(x - w / 2 + (-anchor) * (w / 2 - 60)), round(y - h / 2)); c.paint_with_alpha(al)
def caption(c, i, al):
    ls = CAPS[i].split('|'); sf, w, h, size = text_img(ls, 90 if len(ls) < 4 else 80)
    c.set_source_surface(sf, round(540 - w / 2), 262 - 60); c.paint_with_alpha(al)


S = {}
def premul(rgb, a):
    """float rgb (not premultiplied) + alpha -> cairo surface"""
    h, w = a.shape; o = np.empty((h, w, 4), np.uint8); a = np.clip(a, 0, 1); o[..., :3] = np.clip(rgb, 0, 1)[..., ::-1] * a[..., None] * 255 + .5; o[..., 3] = a * 255 + .5
    return surf(o)
def surf(o): return cairo.ImageSurface.create_for_data(o, cairo.FORMAT_ARGB32, o.shape[1], o.shape[0], o.shape[1] * 4)
def mask_surface(w, h, draw):
    s = cairo.ImageSurface(cairo.FORMAT_A8, w, h); c = cairo.Context(s); c.set_source_rgba(1, 1, 1, 1); draw(c); s.flush()
    return np.ndarray((h, s.get_stride()), np.uint8, s.get_data())[:, :w].astype(np.float32) / 255
def hexc(s): return V(*[int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)])
def ramp(x, st):
    xs = [p for p, _ in st]; return np.stack([np.interp(x, xs, [c[i] for _, c in st]) for i in range(3)], -1).astype(np.float32)


# ---------- the cloud: density volume, light marched from the upper left front, then integrated along the view
def noise3(nz, ny, nx, cell, seed, octv=4, gain=.5):
    r = np.random.default_rng(seed); o = np.zeros((nz, ny, nx), np.float32); amp = 1.
    for _ in range(octv):
        gz, gy, gx = [int(n / cell) + 4 for n in (nz, ny, nx)]; g = r.standard_normal((gz, gy, gx)).astype(np.float32)
        xx, yy = np.meshgrid((np.arange(nx) / cell + 1).astype(np.float32), (np.arange(ny) / cell + 1).astype(np.float32))
        pl = np.stack([cv2.remap(g[i], xx, yy, cv2.INTER_CUBIC) for i in range(gz)])
        for z in range(nz): u = z / cell + 1; i = int(u); f = u - i; f = f * f * (3 - 2 * f); o[z] += amp * (pl[i] * (1 - f) + pl[i + 1] * f)
        amp *= gain; cell /= 2
    return o / o.std()
def make_cloud():
    p = D + 'cloud.npy'
    if os.path.exists(p): return np.load(p)
    K = 1.5; nx, ny, nz = int(480 * K), int(320 * K), int(250 * K); r = np.random.default_rng(11)
    base = [(240, 186, 128, 86), (136, 194, 124, 60), (346, 190, 128, 66), (180, 132, 118, 60), (292, 124, 126, 62), (238, 106, 120, 52), (76, 224, 122, 36), (408, 224, 126, 36), (182, 206, 80, 52), (300, 206, 82, 54), (242, 150, 76, 48)]
    sp = list(base) + [(108, 220, 126, 34), (376, 220, 128, 34)]; L1 = []
    for x, y, z, R in base:
        for _ in range(14):
            v = r.standard_normal(3); v[1] = -abs(v[1]) * .9 + .25; v[2] -= .45; v /= np.linalg.norm(v); q = R * r.uniform(.34, .54); L1.append((x + v[0] * R * .82, y + v[1] * R * .82, z + v[2] * R * .82, q))
    for x, y, z, R in L1:
        sp.append((x, y, z, R))
        for _ in range(5):
            v = r.standard_normal(3); v[1] = -abs(v[1]) * .8 + .2; v[2] -= .4; v /= np.linalg.norm(v); q = R * r.uniform(.28, .5); sp.append((x + v[0] * R * .84, y + v[1] * R * .84, z + v[2] * R * .84, q))
    d = np.full((nz, ny, nx), 60., np.float32)
    for x, y, z, R in sp:
        m = 26; lo = [max(0, int((q - R - m) * K)) for q in (z, y, x)]; hi = [min(n, int((q + R + m) * K) + 1) for q, n in ((z, nz), (y, ny), (x, nx))]
        Z, Y, X = np.ogrid[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]; b = d[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
        e = np.sqrt((X / K - x) ** 2 + (Y / K - y) ** 2 + (Z / K - z) ** 2).astype(np.float32) - R
        k = 7.; w = np.clip(.5 + .5 * (b - e) / k, 0, 1); b[:] = b * (1 - w) + e * w - k * w * (1 - w)
    d += noise3(nz, ny, nx, 34 * K, 5, 3, .5) * 1.5
    Y = (np.arange(ny) / K)[None, :, None]; fl = Y - 252 + (1.6 * np.sin(np.arange(nx) / K / 23.))[None, None]; fl = fl.astype(np.float32); w = np.clip(.5 + .5 * (d - fl) / 20, 0, 1); d = d * w + fl * (1 - w) + 20 * w * (1 - w); del w
    den = np.clip(-d / 7., 0, 1); den *= den * .4 + .6; del d
    st = 1 / K; tau = np.empty_like(den); T = np.zeros((nz, nx), np.float32); ln = math.sqrt(1 + .42 ** 2 + .75 ** 2) * st; M = np.float32([[1, 0, .42], [0, 1, .75]])
    for y in range(ny): T = cv2.warpAffine(T, M, (nx, nz)) + den[:, y] * ln * .5; tau[:, y] = T; T = T + den[:, y] * ln * .5
    lit = .62 * np.exp(-tau * .13) + .38 * np.exp(-tau * .022); del tau
    amb = np.exp(-np.stack([cv2.GaussianBlur(den[z], (0, 0), 9 * K) for z in range(nz)]) * 1.5)      # open to the sky: crests brighter than creases
    val = lit * .76 + amb * .34; sg = .16 * st; A = np.zeros((ny, nx), np.float32); C = np.zeros((ny, nx), np.float32)
    for z in range(nz): a = 1 - np.exp(-den[z] * sg); C += (1 - A) * a * val[z]; A += (1 - A) * a
    C = C / np.maximum(A, 1e-3); q = np.clip(A * 1.6 - .5, 0, 1); C = np.where(A > .75, C, blur(C * q, 9) / np.maximum(blur(q, 9), 1e-4)); w, h = 900, 600
    A = cv2.resize(A, (w, h), interpolation=cv2.INTER_CUBIC); C = cv2.resize(C, (w, h), interpolation=cv2.INTER_CUBIC); o = np.stack([C, np.clip(A, 0, 1)], -1); np.save(p, o); return o
def cloud_sprites():
    o = make_cloud(); v, a = o[..., 0], o[..., 1]; ys, xs = np.where(a > .35); x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    lo, hi = np.percentile(v[a > .8], [2, 98.5]); x = np.clip((v - lo) / (hi - lo), 0, 1); Y = np.linspace(0, 1, v.shape[0])[:, None]; x = np.clip(x, 0, 1) ** 1.2 * (1.04 - .16 * Y)
    col = ramp(x, [(0, hexc('868FCB')), (.33, hexc('AEB6E6')), (.68, hexc('D6DBFA')), (1, hexc('F3F4FF'))])
    pad = 40; P = np.zeros((y1 - y0 + 2 * pad, x1 - x0 + 2 * pad, 4), np.float32); sy0, sx0 = max(0, y0 - pad), max(0, x0 - pad); sub = np.concatenate([col * a[..., None], a[..., None]], -1)[sy0:y1 + pad, sx0:x1 + pad]
    oy, ox = sy0 - y0 + pad, sx0 - x0 + pad; P[oy:oy + sub.shape[0], ox:ox + sub.shape[1]] = sub; S['cw'], S['ch'] = x1 - x0, y1 - y0
    for nm, (w, h) in dict(s=(460, 360), m=(540, 420), l=(640, 470)).items():
        fx, fy = w / S['cw'], h / S['ch']; sh = (round(P.shape[1] * fx), round(P.shape[0] * fy)); im = cv2.resize(P, sh, interpolation=cv2.INTER_AREA); S['cl_' + nm] = (im, pad * fx, pad * fy, w, h)
def cloud(c, nm, t, bx, by, k=0., al=1., shy=0.):
    """bx,by = middle of the base; k = shear (plank slope). Slow swelling: periods 5 and 6.25 s, the base stays where it is"""
    im, px, py, w, h = S['cl_' + nm]; hh, ww = im.shape[:2]; Y, X = np.mgrid[0:hh, 0:ww].astype(np.float32); u = np.clip((py + h - Y) / h, 0, 1.2); q = (X - px - w / 2) / w
    b = .012 * math.sin(TAU * t / 5) ; mx = X - w * .5 * q * 2 * b * u - 2.6 * u * np.sin(TAU * (t / 6.25 + Y / 190.)); my = Y + h * u * b * 1.1 + 1.8 * u * np.sin(TAU * (t / 5 + X / 170.))
    o = np.ascontiguousarray(np.clip(cv2.remap(im, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR) * 255 + .5, 0, 255).astype(np.uint8)[..., [2, 1, 0, 3]])
    c.save(); c.transform(cairo.Matrix(1, k, 0, 1, bx, by)); c.set_source_surface(surf(o), -px - w / 2, -py - h); c.paint_with_alpha(al); c.restore()


# ---------- the elephant, 880x700 design units, facing left, feet on y = 700
EW, EH, EX, EY = 1000, 800, 60, 70
def spline(pts, n=160):
    p = np.array(pts, float); p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); o = []
    for u in np.linspace(0, len(pts) - 1, n):
        i = min(int(u), len(pts) - 2); f = u - i; a, b, c_, d = p[i:i + 4]; o.append(.5 * (2 * b + (c_ - a) * f + (2 * a - 5 * b + 4 * c_ - d) * f * f + (3 * b - a - 3 * c_ + d) * f ** 3))
    return np.array(o)
def blob(pts):
    """closed smooth curve through points"""
    q = spline(list(pts[-3:]) + list(pts) + list(pts[:3]), 60 * len(pts)); k = 60 * len(pts) // (len(pts) + 5); q = q[int(2.0 * k):int(len(q) - 2.0 * k)]
    def f(c): c.new_path(); [c.line_to(*v) for v in q]; c.close_path(); c.fill()
    return f
def tube(pts):
    q = spline(pts)
    def f(c):
        for x, y, r_ in q: c.arc(x, y, max(r_, 1), 0, 7); c.fill()
    return f
def emask(draw):
    def g(c): c.translate(EX, EY); draw(c)
    return mask_surface(EW, EH, g)
def infl(m, R, k=1.): d = cv2.distanceTransform((m > .5).astype(np.uint8), cv2.DIST_L2, 5); u = np.clip(d / R, 0, 1); return R * k * np.sqrt(np.clip(1 - (1 - u) ** 2, 0, 1))
def lit_part(h, sm, tone=1., tex=None):
    h = blur(h.astype(np.float32), sm); 
    if tex is not None: h = h + tex
    gx, gy = np.gradient(h, axis=1), np.gradient(h, axis=0); nz = 1 / np.sqrt(1 + gx ** 2 + gy ** 2); nx, ny = -gx * nz, -gy * nz
    df = np.clip((-.42 * nx * 1 - .74 * ny + .53 * nz), -.3, 1); x = np.clip(.16 + .80 * df, 0, 1); x = x + .10 * np.clip(ny, 0, 1) * (1 - nz)
    col = ramp(x, [(0, hexc('3A4070')), (.25, hexc('5D659A')), (.56, hexc('8E97BD')), (.86, hexc('B2BADC')), (1, hexc('C9D0EE'))])
    rim = np.clip(-ny * .9 - nx * .25, 0, 1) ** 2 * np.clip(1 - nz, 0, 1) * 1.1; return (col + (hexc('DDE2F8') - col) * np.clip(rim, 0, .75)[..., None]) * tone
def over(dst, rgb, a): dst[..., :3] = dst[..., :3] * (1 - a[..., None]) + rgb * a[..., None]; dst[..., 3] = dst[..., 3] * (1 - a) + a
def shade_under(dst, m, dx, dy, s, k):
    """soft contact shadow of mask m on what is already drawn"""
    q = blur(cv2.warpAffine(m, np.float32([[1, 0, dx], [0, 1, dy]]), (EW, EH)), s) * k; dst[..., :3] *= (1 - q)[..., None]
HIND = [(660, 300), (780, 230), (850, 300), (838, 400), (806, 490), (802, 560), (806, 640), (822, 684), (816, 700), (704, 700), (698, 684), (706, 630), (704, 560), (682, 490), (650, 400)]
FORE = [(350, 280), (430, 270), (468, 340), (458, 450), (440, 540), (434, 630), (446, 684), (440, 700), (330, 700), (322, 684), (334, 630), (330, 540), (318, 440), (322, 340)]
TORSO = [(268, 200), (310, 112), (385, 74), (470, 82), (560, 84), (660, 62), (760, 84), (828, 156), (858, 260), (850, 360), (800, 430), (700, 448), (600, 474), (500, 484), (400, 470), (318, 420), (274, 320)]
HEAD = [(340, 130), (290, 66), (222, 46), (164, 74), (126, 140), (112, 220), (120, 290), (168, 330), (204, 372), (262, 384), (320, 340), (352, 240)]
TRUNK = [(172, 200, 62), (142, 280, 50), (122, 370, 39), (114, 455, 31), (106, 530, 25), (84, 586, 21), (48, 602, 17), (20, 580, 13)]
EAR = [(256, 150), (300, 92), (368, 84), (430, 122), (466, 200), (462, 290), (428, 370), (376, 428), (334, 446), (304, 410), (276, 340), (256, 250)]
def feet_clip(m): m = m.copy(); m[EY + 700:] = 0; return m
def make_elephant():
    tex = fbm(EH, EW, 26, 90, 5, .6) * .55; r = np.random.default_rng(4); Z = lambda: np.zeros((EH, EW, 4), np.float32)
    b = Z()
    far = np.maximum(feet_clip(emask(blob([(x - 112, y - (6 if y > 600 else 0)) for x, y in HIND]))), feet_clip(emask(blob([(x + 98, y - (6 if y > 600 else 0)) for x, y in FORE]))))
    far = feet_clip(far); fcol = lit_part(infl(far, 50, .8), 5, .60, tex); fcol *= V(.84, .92, 1.16); fcol *= np.clip(1.0 - .35 * np.exp(-((np.mgrid[0:EH, 0:EW][0] - EY - 470) / 90.) ** 2), 0, 1)[..., None]; over(b, fcol, far)
    tl = emask(tube([(806, 130, 15), (846, 190, 13), (868, 256, 10), (876, 320, 8), (872, 400, 6)])); tf = emask(blob([(866, 385), (880, 390), (890, 440), (878, 486), (864, 440)])); over(b, lit_part(infl(tl, 12), 2, .9), tl); over(b, np.broadcast_to(hexc('343A66'), (EH, EW, 3)), tf)
    to, hi, fo = emask(blob(TORSO)), feet_clip(emask(blob(HIND))), feet_clip(emask(blob(FORE))); m = np.maximum(np.maximum(to, hi), fo)
    ht = infl(to, 165, .72); lg = np.maximum(infl(hi, 74, 1.0), infl(fo, 62, 1.05)); Y = np.mgrid[0:EH, 0:EW][0] - EY
    h = np.maximum(ht, lg * np.clip((Y - 250) / 150, .45, 1.12)); h = blur(h.astype(np.float32), 6); inner = blur((m > .5).astype(np.float32), 5); col = lit_part(h, 7, 1., tex)
    col *= (1 - .30 * np.exp(-((Y - 462) / 42.) ** 2) * blur(to * (1 - np.maximum(hi, fo)), 9))[..., None]; over(b, col, m)                                     # belly in shade
    def nails(c):
        for x0 in (334, 366, 398, 708, 740, 772): c.save(); c.translate(x0 + 4, 688); c.scale(12, 13); c.arc(0, 0, 1, math.pi, TAU); c.close_path(); c.restore(); c.fill()
    nm = emask(nails); over(b, np.broadcast_to(hexc('C3CAE8'), (EH, EW, 3)), blur(nm, 1.2) * .75 * m)
    def folds(c):
        c.set_line_width(4); c.set_line_cap(cairo.LINE_CAP_ROUND)
        for x, y, w_ in ((340, 556, 84), (338, 580, 90), (712, 566, 82), (712, 590, 84)): c.move_to(x, y); c.curve_to(x + w_ * .3, y + 11, x + w_ * .7, y + 11, x + w_, y - 2); c.stroke()
        c.move_to(655, 380); c.curve_to(668, 430, 690, 462, 700, 500); c.stroke(); c.move_to(462, 372); c.curve_to(466, 410, 462, 446, 452, 478); c.stroke()
    b[..., :3] *= (1 - .32 * blur(emask(folds), 2.2) * m)[..., None]
    def headset(trunk, tusk):
        hd, tr = emask(blob(HEAD)), emask(tube(trunk)); m = np.maximum(hd, tr); q = spline(trunk)
        hh = np.maximum(infl(hd, 105, .74), infl(tr, 40, 1.1)); hh = blur(hh.astype(np.float32), 5); z = Z(); col = lit_part(hh, 6, 1.02, tex)
        def rings(c):
            c.set_line_width(3)
            for i in range(24, 150, 7):
                x, y, rr_ = q[i]; dx, dy = q[i + 1][:2] - q[i - 1][:2]; l = math.hypot(dx, dy); dx, dy = dx / l, dy / l; rr_ *= .92
                c.move_to(x - dy * rr_, y + dx * rr_); c.curve_to(x - dy * rr_ * .4 + dx * 7, y + dx * rr_ * .4 + dy * 7, x + dy * rr_ * .4 + dx * 7, y - dx * rr_ * .4 + dy * 7, x + dy * rr_, y - dx * rr_); c.stroke()
        over(z, col, m); z[..., :3] *= (1 - .26 * blur(emask(rings), 1.6) * m)[..., None]
        tk = emask(tube(tusk)); shade_under(z, tk, 6, 10, 6, .35 ); over(z, lit_part(infl(tk, 13), 2, 1.) * .25 + hexc('F0E9DA') * .72, tk)
        
        def lip(c): c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(5); x, y = tusk[0][:2]; c.move_to(x - 20, y - 2); c.curve_to(x - 8, y - 15, x + 12, y - 13, x + 19, y + 7); c.stroke(); c.move_to(x + 20, y + 12); c.curve_to(x + 40, y + 26, x + 62, y + 24, x + 80, y + 8); c.stroke()
        z[..., :3] *= (1 - .42 * blur(emask(lip), 2.4) * m)[..., None]                    # skin fold at the root of the tusk, mouth line
        def eye(c): c.save(); c.translate(182, 214); c.rotate(.15); c.scale(13, 10); c.arc(0, 0, 1, 0, 7); c.restore(); c.fill()
        e = emask(eye); z[..., :3] *= (1 - .42 * blur(e, 9) * 1.3)[..., None]; over(z, np.broadcast_to(hexc('12152E'), (EH, EW, 3)), e)
        def lid(c): c.set_line_width(5); c.move_to(162, 212); c.curve_to(172, 196, 194, 196, 204, 214); c.stroke()
        over(z, np.broadcast_to(hexc('B2BADC'), (EH, EW, 3)), blur(emask(lid), 1.2) * .6); over(z, np.broadcast_to(V(1, 1, 1), (EH, EW, 3)), emask(lambda c: (c.arc(178, 211, 3, 0, 7), c.fill())) * .8); return z
    h1 = headset(TRUNK, [(172, 326, 14), (140, 384, 13), (100, 416, 10), (62, 418, 6), (40, 406, 2)])
    h2 = headset([(172, 200, 62), (140, 280, 50), (116, 360, 39), (84, 430, 31), (38, 470, 26), (-8, 462, 21), (-32, 424, 17), (-30, 390, 13)], [(172, 326, 14), (144, 388, 13), (108, 424, 10), (72, 430, 6), (50, 420, 2)])
    ea = emask(blob(EAR)); X = np.mgrid[0:EH, 0:EW][1] - EX; hh = infl(ea, 34, .55); fold = 5.5 * np.sin((X - 256) / 26. + (Y - 250) / 130.) * np.clip((X - 285) / 90., 0, 1); z = Z(); col = lit_part(hh + fold, 6, .96, tex)
    col *= 1 - np.exp(-((X - 262) / 30.) ** 2)[..., None] * V(.26, .24, .14); over(z, col, ea); eds = blur(ea, 6)
    S['el'] = dict(body=b, head=h1, up=h2, ear=z)
def mk_scaled(s, sq=1.):
    """elephant parts pre-filtered for the final size (kept at 2x)"""
    k = min(1, s * 2); return {n: (surf(np.ascontiguousarray(np.clip(cv2.resize(np.dstack([a[..., 2::-1], a[..., 3]]), (round(EW * k), round(EH * k)), interpolation=cv2.INTER_AREA) * 255 + .5, 0, 255).astype(np.uint8))), k) for n, a in S['el'].items()}
def elephant(c, spr, x, y, s, flap, k=0., sq=1., up=0., nod=0., al=1., small=False):
    """x = middle of the feet, y = ground there; k = slope of the ground (shear: the legs stay upright under the body and all feet touch).
    flap 0..1 closes the ear; up in radians lifts the head"""
    c.save(); c.transform(cairo.Matrix(1, k, 0, 1, x, y)); c.scale(s * sq, s); c.translate(-570, -700)
    def put(n, a=1.):
        sf, q = spr[n]; c.save(); c.translate(-EX, -EY); c.scale(1 / q, 1 / q); c.set_source_surface(sf, 0, 0); c.get_source().set_filter(cairo.FILTER_GOOD); c.paint_with_alpha(a * al); c.restore()
    put('body')
    if small: c.translate(262, 230); c.transform(cairo.Matrix(1 - .32 * flap, 0, 0, 1, 0, 0)); c.translate(-262, -230); put('ear'); c.restore(); return
    c.translate(320, 230); c.rotate(up + nod); c.translate(-320, -230)
    put('up' if up > .02 else 'head')
    c.translate(262, 230); f = 1 - .34 * flap; c.transform(cairo.Matrix(f, -.10 * flap, 0, 1, 0, 0)); c.translate(-262, -230)
    c.save(); c.translate(7, 12); c.push_group(); put('ear'); g = c.pop_group(); c.set_source_rgba(.07, .08, .2, .34 * al); c.mask(g); c.restore()
    put('ear'); c.restore()
def mk_small(s):
    e = S['el']; b = e['body'].copy(); over(b, e['head'][..., :3], e['head'][..., 3]); eg = blur(e['ear'][..., 3], 9); b[..., :3] *= 1 - eg[..., None] * V(.44, .42, .30)      # a darker gap round the ear keeps it readable at 38 px
    k = s * 3; q = lambda a: (surf(np.ascontiguousarray(np.clip(cv2.resize(np.dstack([a[..., 2::-1], a[..., 3]]), (round(EW * k), round(EH * k)), interpolation=cv2.INTER_AREA) * 255 + .5, 0, 255).astype(np.uint8))), k)
    return dict(body=q(b), ear=q(e['ear']))


# ---------- reminders
def pill(c, w, h): r = h / 2; c.new_path(); c.arc(w / 2 - r, 0, r, -math.pi / 2, math.pi / 2); c.arc(-w / 2 + r, 0, r, math.pi / 2, 3 * math.pi / 2); c.close_path()
def bell(c, x, s, col, ang):
    c.save(); c.translate(x, -s * .5); c.rotate(ang); c.scale(s, s); c.set_source_rgb(*col); c.arc(0, .04, .085, 0, 7); c.fill(); c.move_to(-.44, .80); c.curve_to(-.30, .66, -.32, .52, -.30, .38); c.curve_to(-.28, .16, -.14, .08, 0, .08)
    c.curve_to(.14, .08, .28, .16, .30, .38); c.curve_to(.32, .52, .30, .66, .44, .80); c.close_path(); c.fill(); c.arc(0, .86, .12, 0, 7); c.fill(); c.restore()
def cursor(c, x, y, s, a):
    c.push_group(); c.save(); c.translate(x, y); c.scale(s, s)
    for i, p in enumerate([(0, 0), (0, .86), (.20, .68), (.34, 1.0), (.49, .93), (.36, .63), (.62, .62)]): (c.line_to if i else c.move_to)(*p)
    c.close_path(); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(.11); c.set_source_rgb(0, 0, 0); c.stroke_preserve(); c.set_source_rgb(1, 1, 1); c.fill(); c.restore(); c.pop_group_to_source(); c.paint_with_alpha(a)
def sub_badge(c, t, t0, t1, tap, x, y, fs):
    """tap = None: the button only breathes softly"""
    if not t0 <= t < t1: return
    u = t - t0; press = (tap or 1e3) - t0; a = ease(u / .18) * ease((t1 - t) / .18); on = u >= press; k = cl((u - press) / .13) if on else 0
    c.select_font_face('Poppins', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(fs); tw = lambda s: c.text_extents(s).x_advance; txts = ('OBUNA BO\u2018LING', 'OBUNA BO\u2018LDINGIZ')
    h = fs * 2.05; ic = fs * .85; pad = fs * .85; gap = fs * .36; width = lambda s: pad + ic + gap + tw(s) + gap * 1.2 + fs * .95 + pad; w = lerp(width(txts[0]), width(txts[1]), ease((u - press + .12) / .12))
    sc = (.85 + .15 * ease(u / .18) + .03 * math.sin(math.pi * cl((u - .1) / .25))) * (1 - .06 * math.sin(math.pi * cl((u - press + .13) / .26)))
    if tap is None: sc *= 1 + .022 * math.sin(math.pi * cl((u - .55) / .5)) + .022 * math.sin(math.pi * cl((u - 1.2) / .5))
    c.push_group(); c.save(); c.translate(x, y + 14 * (1 - ease(u / .2))); c.scale(sc, sc)
    for i in range(8): c.save(); c.translate(0, 4); pill(c, w + 2 * i, h + 2 * i); c.set_source_rgba(0, 0, 0, .055); c.fill(); c.restore()
    grey = (.34, .37, .44); pill(c, w, h); c.set_source_rgb(*[p + (q - p) * k for p, q in zip(RED, grey)]); c.fill_preserve(); c.clip(); s = txts[on]; ws = width(s); lx = -ws / 2 + pad
    if on: c.set_source_rgb(*GOLD); c.set_line_width(fs * .17); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(lx + ic * .02, ic * .04); c.line_to(lx + ic * .34, ic * .36); c.line_to(lx + ic * .92, -ic * .36); c.stroke()
    else: c.set_source_rgb(*WHITE); c.move_to(lx + ic * .1, -ic * .45); c.line_to(lx + ic * .9, 0); c.line_to(lx + ic * .1, ic * .45); c.close_path(); c.fill()
    ring = .22 * math.sin(22 * (u - press)) * math.exp(-4 * (u - press)) if on else (.13 * math.sin(14 * (u - .5)) * math.exp(-2.2 * (u - .5)) if tap is None and u > .5 else 0)
    bell(c, ws / 2 - pad - fs * .42, fs * 1.1, GOLD if on else WHITE, ring); c.set_source_rgb(*WHITE); c.move_to(lx + ic + gap, fs * .35); c.show_text(s); c.restore(); c.pop_group_to_source(); c.paint_with_alpha(a)
    m = ease((u - press + .5) / .4); ca = ease((u - press + .5) / .2) * (1 - ease((u - press - .15) / .2))
    if ca > 0: cursor(c, x + fs * (1.2 + 1.3 * (1 - m)), y + fs * (.35 + 1.2 * (1 - m)), fs * 1.25, ca)
def thumb_path(c):
    c.new_path(); rr(c, -1.0, -.12, .42, 1.02, .12); c.new_sub_path()
    c.move_to(-.44, .78); c.line_to(-.44, -.06); c.curve_to(-.20, -.22, -.04, -.52, .0, -.86); c.curve_to(.02, -1.06, .36, -1.04, .40, -.74); c.curve_to(.42, -.54, .34, -.32, .28, -.16); c.line_to(.78, -.16); c.curve_to(1.02, -.16, 1.06, .12, .90, .20); c.curve_to(1.02, .30, .98, .50, .82, .54); c.curve_to(.90, .66, .82, .80, .68, .82); c.curve_to(.70, .92, .60, 1.0, .46, 1.0); c.line_to(.10, 1.0); c.curve_to(-.16, 1.0, -.28, .88, -.44, .78); c.close_path()
def like_badge(c, t, t0, t1, tap, x, y, s):
    if not t0 <= t < t1: return
    u = t - t0; a = ease(u / .2) * ease((t1 - t) / .2); f = ease((t - tap) / .22); pop = 1 + .20 * math.sin(math.pi * cl((t - tap) / .38)); c.push_group(); c.save(); c.translate(x, y + 10 * (1 - ease(u / .25))); c.rotate(-.14 * math.sin(math.pi * cl((t - tap) / .38))); c.scale(s * pop, s * pop)
    glow(c, 0, 0, 2.3, AMB, .34 * f); c.set_line_join(cairo.LINE_JOIN_ROUND)
    for w in (.42, .32, .24): thumb_path(c); c.set_line_width(w); c.set_source_rgba(.01, .015, .06, .22); c.stroke()
    thumb_path(c); c.set_source_rgba(.03, .04, .12, .55); c.fill()
    if f > 0: c.save(); thumb_path(c); c.clip(); lin(c, 0, 1.0, 0, -1.0, [(0, (.98, .60, .13, 1)), (1, (1, .82, .38, 1))]); c.rectangle(-1.2, 1.1 - 2.3 * f, 2.6, 2.4); c.fill(); c.restore()
    thumb_path(c); c.set_line_width(.105); c.set_source_rgb(*WHITE); c.stroke(); c.restore(); c.pop_group_to_source(); c.paint_with_alpha(a)




# ---------- skies and hills: one static float layer per set
def noise1(n, cell, seed, octv=6, gain=.5): return fbm(3, n, (1e6, cell), seed, octv, gain)[1]
def crest(f, y, col, rim, body, seed, grain=.05):
    """hill with crest line y(x): soft light on the crest that dies away downwards"""
    Y = np.arange(H, dtype=np.float32)[:, None]; d = Y - y[None].astype(np.float32); a = np.clip(d + .5, 0, 1)[..., None]; u = np.clip(d, 0, None)
    g = blur(fbm(H, W, (36, 210), seed), 1.5); q = col + (np.exp(-u / 150.) * (1 + grain * 3 * g))[..., None] * body + (np.exp(-u / 9.))[..., None] * rim; f[:] = f * (1 - a) + np.clip(q, 0, 1) * a
def pines(f, y, seed, dens, hh, col):
    r = np.random.default_rng(seed); dn = noise1(W, 170, seed + 1, 3)
    def dr(c):
        for x in range(-10, W + 10, 6):
            if r.uniform() > np.clip(dens + .35 * dn[min(W - 1, max(0, x))], 0, .85): continue
            h = r.uniform(*hh); w = h * .19; yy = y[min(W - 1, max(0, x))] + 5; c.move_to(x, yy - h)
            for i in range(1, 6): v = yy - h + h * .94 * i / 5; ww = w * (i / 5) ** .9; c.line_to(x + ww, v); c.line_to(x + ww * .5, v - h * .02)
            for i in range(5, 0, -1): v = yy - h + h * .94 * i / 5; ww = w * (i / 5) ** .9; c.line_to(x - ww * .5, v - h * .02); c.line_to(x - ww, v)
            c.close_path(); c.fill()
    m = mask_surface(W, H, dr)[..., None]; f[:] = f * (1 - m) + col * m
def make_bg():
    x = np.arange(W, dtype=np.float32); Y, X = np.mgrid[0:H, 0:W].astype(np.float32); top, ind, hil = hexc('0B1030'), hexc('2A2F78'), hexc('080C22')
    def sky(y1, lift):
        u = np.clip(Y / y1, 0, 1); f = ramp(u, [(0, top), (.30, top * .72 + ind * .28), (1, ind + lift)]); r = np.random.default_rng(6)
        for _ in range(190):
            sx, sy, b = r.uniform(0, W), r.uniform(0, y1 * .8) , r.uniform(.12, .5) ** 1.6 * (1.1 - .8 * _ / 190); i, j = int(sy), int(sx); q = slice(max(0, i - 4), i + 5), slice(max(0, j - 4), j + 5)
            f[q] += (np.exp(-((Y[q] - sy) ** 2 + (X[q] - sx) ** 2) / 1.6) * b * (1 - .8 * sy / y1))[..., None] * V(.86, .90, 1)
        return f + (np.exp(-((Y - y1) / 210) ** 2) * (.75 + .25 * np.exp(-((X - 330) / 420) ** 2)))[..., None] * V(.050, .052, .085)
    # A: seesaw on a low dark hill
    f = sky(1400, 0); y = 1418 - 20 * noise1(W, 300, 21, 5, .5); crest(f, y, V(.085, .10, .285), V(.03, .03, .05), V(.02, .02, .03), 2)
    y = 1452 - 13 * noise1(W, 380, 31, 4, .45); pines(f, y, 40, .30, (16, 40), V(.050, .062, .185)); crest(f, y, V(.050, .062, .185), V(.01, .01, .02), V(.012, .014, .03), 3)
    y = 1402 + 74 * ((x - 540) / 540) ** 2 + 5 * noise1(W, 260, 47, 3, .4) * np.clip(np.abs(x - 540) / 200 - .5, 0, 1); S['yA'] = y; crest(f, y, hil, V(.075, .085, .15), V(.040, .048, .110), 4); S['A'] = f
    # B: cube, high above the ground
    f = sky(1660, 0); y = 1640 - 18 * noise1(W, 300, 51, 5, .5); crest(f, y, V(.085, .10, .285), V(.03, .03, .05), V(.02, .02, .03), 5); y = 1706 - 16 * noise1(W, 420, 52, 4, .45); pines(f, y, 53, .3, (16, 38), hil * 1.25); crest(f, y, hil, V(.04, .045, .09), V(.028, .034, .085), 6); S['B'] = f
    # C: cloud over the hills, one step lighter near the horizon
    f = sky(1450, V(.055, .065, .10)); y = 1432 - 16 * noise1(W, 300, 61, 5, .5); crest(f, y, V(.125, .145, .38), V(.03, .03, .05), V(.02, .02, .03), 7)
    y = 1462 - 9 * noise1(W, 420, 62, 4, .45); pines(f, y, 63, .24, (14, 32), V(.075, .092, .25)); crest(f, y, V(.075, .092, .25), V(.02, .02, .03), V(.012, .014, .03), 8)
    y = 1486 - 8 * noise1(W, 520, 64, 3, .4) - 8 * np.exp(-((x - 800) / 150) ** 2); S['yC'] = y; crest(f, y, hil * 1.2, V(.07, .08, .13), V(.115, .135, .27), 9); S['C'] = f
    m = fbm(300, 2 * W, (70, 420), 71, 4); m = np.concatenate([m[:, :W] * np.linspace(0, 1, W) + m[:, W:] * np.linspace(1, 0, W)] * 2, 1); S['mist'] = (np.clip(.5 + .33 * m, 0, 1.3) * np.exp(-((np.arange(300) - 150) / 60.) ** 2)[:, None]).astype(np.float32)
    S['vig'] = (1 - .20 * np.clip(((X - 540) / 900) ** 2 + ((Y - 960) / 1350) ** 2, 0, 1) ** 1.5)[..., None].astype(np.float32); S['dith'] = (np.random.default_rng(1).uniform(-.5, .5, (H, W, 1)) + np.random.default_rng(2).uniform(-.5, .5, (H, W, 1))).astype(np.float32)
    S['blot'] = np.exp(-(((np.arange(760) - 380) / 210.) ** 2)[None] - (((np.arange(200) - 100) / 42.) ** 2)[:, None]).astype(np.float32)
def mist(f, yc, t, amp, ph):
    off = ((t / DUR + ph) % 1) * W; i = int(off); u = off - i; m = S['mist']; s = m[:, i:i + W] * (1 - u) + (m[:, i + 1:i + 1 + W] if i + 1 + W <= 2 * W else m[:, i:i + W]) * u
    y0 = yc - 150; y1 = min(H, yc + 150); f[y0:y1] += (s[:y1 - y0] * amp)[..., None] * V(.40, .46, .95)


# ---------- the seesaw. pose(t) gives everything that moves
ROWS = [13, 13, 12, 12, 11, 11, 10, 9, 6, 3]                                # from the bottom
PILE = [(i, j, 760 + 34 * (j - (n - 1) / 2), 1240 - 36 * i) for i, n in enumerate(ROWS) for j in range(n)]
assert len(PILE) == 100 and len({(x, y) for _, _, x, y in PILE}) == 100
FALL = .32
def start(i): return 6.4 + .3 * i
def bounce(u, a, f=9., d=7.): return a * math.sin(f * u) * math.exp(-d * u) if u > 0 else 0.
def tilt(t):
    """degrees, left side down"""
    osc = 8 + .8 * math.sin(TAU * t / 2.5)
    if t < 6.2: return osc
    if t < 12.6:
        th = 8 + (osc - 8) * (1 - ss(t, 6.3, 6.9))
        for i in range(10): u = t - start(i) - FALL + .04; th -= .8 * ss(u, 0, .20 if i == 9 else .42) - (bounce(u, .10) if i < 9 and t < 9.4 else 0)
        if t >= 9.4: th += sum(bounce(9.4 - start(i) - FALL + .04, .10) for i in range(9)) * (1 - ss(t, 9.4, 9.5))
        if 9.52 < t < 9.8: th -= .5 * math.sin(math.pi * (t - 9.52) / .28) ** 2
        return 0. if t >= 9.8 else th
    return osc * ss(t, 22.75, 24.6)
def pose(t):
    t = t % DUR; th = tilt(t); u = (t / 2.5) % 1; f = max(0., math.sin(TAU * u)) ** 2 + .45 * max(0., math.sin(TAU * (u - .48))) ** 2
    return dict(th=th, k=-math.tan(math.radians(th)), lift=78 * (1 - ss(t, 21.6, 22.95)) if t >= 21.8 else 0., ear=f, nod=.022 * math.sin(TAU * t / 6.25))
def seesaw(c, t, big, pile):
    p = pose(t); k = p['k']
    glow(c, 300, 1070, 420, (.55, .60, 1.), .16)
    c.save(); c.translate(540, 1412); c.scale(1, .09); glow(c, 0, 0, 190, (0, 0, .03), .85); c.restore()
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.new_path(); c.move_to(540, 1254); c.line_to(608, 1400); c.line_to(472, 1400); c.close_path(); lin(c, 472, 0, 608, 0, [(0, (.62, .47, .36, 1)), (.42, (.50, .36, .30, 1)), (1, (.24, .18, .22, 1))]); c.set_line_width(14); c.stroke_preserve(); c.fill()
    c.new_path(); c.move_to(540, 1300); c.line_to(574, 1382); c.line_to(506, 1382); c.close_path(); c.set_source_rgba(.05, .05, .13, .55); c.set_line_width(6); c.stroke_preserve(); c.fill()
    c.save(); c.translate(540, 1240); c.rotate(-math.radians(p['th'])); rr(c, -440, 0, 880, 18, 7); lin(c, 0, 0, 0, 18, [(0, (.86, .68, .50, 1)), (.22, (.66, .48, .36, 1)), (1, (.36, .25, .24, 1))]); c.fill_preserve(); c.save(); c.clip()
    c.set_line_width(1.2); c.set_source_rgba(.22, .13, .12, .35)
    for i, y in enumerate((7, 11, 14.5)): c.move_to(-440, y); [c.line_to(x, y + 1.1 * math.sin(x / 47. + 2.1 * i)) for x in range(-440, 441, 20)]; c.stroke()
    c.restore(); c.arc(0, 11, 10, 0, 7); c.set_source_rgb(.30, .24, .30); c.fill(); c.arc(-1.5, 9.5, 6.5, 0, 7); c.set_source_rgb(.72, .62, .58); c.fill(); c.restore()
    gy = lambda x: 1240 + (x - 540) * k
    if big: elephant(c, S['e_big'], 800, gy(800) + 1, .254, p['ear'], k, nod=p['nod'])
    if pile:
        n = 0
        for i, j, x, y in PILE:
            u = (t - start(i) - .004 * j) / FALL; a = ease(u / .35)
            n += 1
            if u <= 0: continue
            e = cl(u); e = e * e * (2.2 - 1.2 * e); w = max(0., math.sin(TAU * ((t - 9.8) / 3.125 - x / 640. - i * .035))) ** 4 * ss(t, 9.7, 10.2)
            elephant(c, S['e_sml'], x, y + (x - 540) * k - 105 * (1 - e) + .5, .0583, w, k, .86, al=a, small=True)
        assert n == 100
    cloud(c, 's', t, 300, gy(300) - p['lift'] + 5, k * (1 - p['lift'] / 78.) if p['lift'] else k)


# ---------- scene 2: a cubic kilometre
def seg_path(c, pts, q):
    L = [math.dist(a, b) for a, b in zip(pts, pts[1:])]; left = sum(L) * q; c.move_to(*pts[0])
    for a, b, l in zip(pts, pts[1:], L):
        if left <= 0: break
        f = min(1, left / l); c.line_to(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f); left -= l
def wire(c, paths, q, al):
    if q <= 0: return
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    for w, a in ((13, .07), (7, .13), (3.2, .95)):
        c.push_group()
        for p in paths: seg_path(c, p, q)
        c.set_line_width(w); c.set_source_rgb(*AMB); c.stroke(); c.pop_group_to_source(); c.paint_with_alpha(a * al)
def inside(nm, n, seed, lo, hi, gap):
    """n points well inside the cloud sprite, relative to the middle of its base"""
    im, px, py, w, h = S['cl_' + nm]; m = cv2.erode((im[..., 3] > .97).astype(np.uint8), np.ones((23, 23), np.uint8)); r = np.random.default_rng(seed); o = []
    for _ in range(200000):
        x, y = r.uniform(0, im.shape[1] - 1), r.uniform(0, im.shape[0] - 1); v = (y - py) / h
        if m[int(y), int(x)] and lo < v < hi and all((x - a) ** 2 + (y - b) ** 2 > gap ** 2 for a, b in o): o.append((x, y))
        if len(o) == n: break
    return [(x - px - w / 2, y - py - h) for x, y in o]
def scene_cube(c, t):
    u = t - 2.8; q = ss(u, -.05, .62); x0, y0, x1, y1 = 210, 800, 810, 1400; P = lambda x, y: (x + 100, y - 90)
    wire(c, [[P(x0, y1), P(x1, y1)], [P(x0, y1), P(x0, y0)], [P(x0, y1), (x0, y1)]], q, .42)
    glow(c, 555, 1080, 400, (.55, .60, 1.), .14); cloud(c, 'm', t, 555, 1280)
    for i, (x, y) in enumerate(S['spk']):                                   # droplets shimmer: every one has its own period, all divide 25 s
        a = max(0., math.sin(TAU * (t / (25 / (9 + i % 7)) + i * .618))) ** 2.5 * ss(u, .55 + .5 * (i % 11) / 11, 1.2 + .5 * (i % 11) / 11); r_ = 2.4 + 1.5 * (i * .37 % 1)
        if a > .02: X, Y = 555 + x, 1280 + y + 4 * math.sin(TAU * (t / 6.25 + i * .3)); c.arc(X, Y, r_ + .9, 0, 7); c.set_source_rgba(.23, .33, .80, .70 * a); c.fill(); c.arc(X - r_ * .25, Y - r_ * .25, r_ * .55, 0, 7); c.set_source_rgba(1, 1, 1, a); c.fill()
    wire(c, [[(x0, y1), (x1, y1), P(x1, y1)], [(x0, y1), (x0, y0), P(x0, y0), P(x1, y0)], [(x0, y0), (x1, y0)], [(x1, y1), (x1, y0), P(x1, y0)], [P(x1, y1), P(x1, y0)]], q, 1)
    for i, (x, y) in enumerate(((145, 1100), (510, 1450), (925, 1390))): text(c, '1\u00a0km', 42, x, y, (255, 196, 96), ease((u - .35 - .1 * i) / .2), face='Medium')
    text(c, 'to\u2018p-to\u2018p bulut, sxema', 40, 540, 1545, (222, 228, 250), ease((u - .5) / .2), face='Medium')


# ---------- scenes 5-7: the cloud over the hills
def cloud_x(t): return 540 + 60 * math.sin(TAU * (t - 12.0) / 25)
def drop_sprite(R, soft=0., pale=0.):
    n = int(2 * R + 12 + 6 * soft); Y, X = (np.mgrid[0:n * 3, 0:n * 3] + .5) / 3 - n / 2; X, Y = X / R, Y / R; q = np.sqrt(X ** 2 + Y ** 2); a = np.clip((1 - q) * R + .5, 0, 1)
    v = np.clip(q, 0, 1) ** 3; col = ramp((.5 + .42 * (X * .35 + Y * .85)), [(0, hexc('6F8BE6')), (.5, hexc('A9BEFA')), (1, hexc('EAF1FF'))]); col = col * (1 - v[..., None] * .55) + hexc('3C52B4') * v[..., None] * .55
    hl = np.exp(-(((X + .36) / .20) ** 2 + ((Y + .42) / .15) ** 2)); col = col + (1 - col) * np.clip(hl * 1.1, 0, 1)[..., None]; col = col * (1 - pale) + hexc('93A5E8') * pale
    im = np.dstack([col[..., ::-1] * a[..., None], a]).astype(np.float32); im = cv2.resize(im, (n, n), interpolation=cv2.INTER_AREA)
    if soft: im = blur(im, soft)
    return surf(np.ascontiguousarray(np.clip(im * 255 + .5, 0, 255).astype(np.uint8))), n
def make_drops():
    r = np.random.default_rng(15); S['dr'] = []
    for n, lo, hi, sp, soft, pale, gap in ((130, 5, 8, 33, 1.6, .55, 30), (95, 10, 15, 35, 0, 0, 50), (7, 30, 36, 37, 5.5, .25, 190)):
        o = []
        for _ in range(60000):
            x, y = r.uniform(-345, 345), r.uniform(-500, 345)
            if all((x - a) ** 2 + (y - b) ** 2 > gap ** 2 for a, b in o): o.append((x, y))
            if len(o) == n: break
        spr = [drop_sprite(lo + (hi - lo) * i / 3, soft, pale) for i in range(4)]; S['dr'].append(([(x, y, int(r.integers(4)), r.uniform(0, TAU)) for x, y in o], spr, sp, .85 if n == 7 else 1.))
    S['spk'] = inside('m', 170, 3, .12, .94, 17); S['hov'] = inside('l', 92, 4, .22, .92, 31); S['hsp'] = [drop_sprite(3.8 + i * 1.0) for i in range(4)]
def lens(c, t, R):
    if R < 2: return
    cx, cy = 540, 1060; c.save(); c.arc(cx, cy, R, 0, 7); c.clip(); g = cairo.RadialGradient(cx - 90, cy - 130, 20, cx, cy, 350)
    for o, h_ in ((0, '7584D2'), (.55, '4A58AC'), (1, '262E74')): g.add_color_stop_rgb(o, *map(float, hexc(h_)))
    c.set_source(g); c.paint(); z = .35 + .65 * R / 330; c.translate(cx, cy); c.scale(z, z)
    for pts, spr, sp, a in S['dr']:
        for x, y, i, ph in pts:
            sf, n = spr[i]; Y = y + sp * (t - 15.4); X = x + 2.5 * math.sin(TAU * t / 5 + ph)
            if X * X + Y * Y < 385 ** 2: c.set_source_surface(sf, X - n / 2, Y - n / 2); c.paint_with_alpha(a)
    c.restore(); g = cairo.RadialGradient(cx, cy, R * .80, cx, cy, R); g.add_color_stop_rgba(0, .03, .04, .14, 0); g.add_color_stop_rgba(1, .03, .04, .14, .50); c.arc(cx, cy, R, 0, 7); c.set_source(g); c.fill()
    for w, a in ((16, .07), (9, .14), (4, 1)): c.arc(cx, cy, R, 0, 7); c.set_line_width(w); c.set_source_rgba(*AMB, a); c.stroke()
def streams(c, t):
    """rising air: a wide faint ribbon, three thin flow lines and soft chevrons that travel upwards; fades at the ground and under the cloud"""
    al = ss(t, 19.0, 19.9)
    if al <= 0: return
    y0, y1 = 1476., 1240.; col = (1.0, .76, .40); fade = lambda v: cl(v / .3) * cl((1.02 - v) / .24)
    def g(a): q = cairo.LinearGradient(0, y0, 0, y1); [q.add_color_stop_rgba(v, *col, a * al * ease(fade(v))) for v in np.linspace(0, 1, 13)]; c.set_source(q)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    for i, xc in enumerate((330, 540, 750)):
        xc += (cloud_x(t) - 540) * .9; mid = lambda v: xc + 9 * math.sin(TAU * (v * .7 - t / 2.5 + i * .33)) * cl(v * 1.6); wd = lambda v: 24 + 12 * v; vs = np.linspace(0, 1, 40)
        for k in np.linspace(1.55, .5, 12): c.new_path(); [c.line_to(mid(v) - wd(v) * k, y0 + (y1 - y0) * v) for v in vs]; [c.line_to(mid(v) + wd(v) * k, y0 + (y1 - y0) * v) for v in vs[::-1]]; c.close_path(); g(.028); c.fill()
        for s in (-1, 0, 1):
            for w, a in ((7, .12), (2.6, .62)): c.new_path(); [c.line_to(mid(v) + s * wd(v) * .82 + 3 * math.sin(TAU * (v * 1.1 - t / 1.25 + s * .2)), y0 + (y1 - y0) * v) for v in vs]; c.set_line_width(w); g(a); c.stroke()
        for j in range(3):
            v = (j / 3 + t / 2.5 + i * .13) % 1; x, y = mid(v), y0 + (y1 - y0) * v
            for w, a in ((11, .14), (5, .92)): c.new_path(); c.move_to(x - 15, y + 13); c.line_to(x, y - 2); c.line_to(x + 15, y + 13); c.set_line_width(w); c.set_source_rgba(*AMB, a * al * ease(fade(v))); c.stroke()
def cloud_ui(c, t, k):
    x = cloud_x(t)
    if k == 6: streams(c, t)
    glow(c, x, 1010, 460, (.60, .65, 1.), .15); cloud(c, 'l', t, x, 1235)
    if k == 4: c.save(); y = float(S['yC'][800]) + 5; c.translate(802, y - 1); c.scale(1, .12); glow(c, 0, 0, 52, (0, 0, .03), .8); c.restore(); elephant(c, S['e_mid'], 802, y, .104, pose(t)['ear'], 0, up=.20 + .16 * ss(t, 12.7, 13.8), nod=.02 * math.sin(TAU * t / 2.5))
    if k == 5: lens(c, t, 330 * ss(t, 15.33, 15.75)); text(c, 'kattalashtirilgan', 40, 540, 1465, (228, 233, 252), ease((t - 15.6) / .2), face='Medium')
    if k == 6:
        a = ss(t, 18.95, 19.35)
        for i, (px, py) in enumerate(S['hov']):
            sf, n = S['hsp'][i % 4]; Y = py - 10 + 24 * ss(t, 18.8, 20.6) + 3.2 * math.sin(TAU * (t / 2.5 + i * .29)) * ss(t, 19.8, 21); c.set_source_surface(sf, x + px - n / 2, 1235 + Y - n / 2); c.paint_with_alpha(a)
        lens(c, t, 330 * (1 - ss(t, 18.8, 19.1)))


# ---------- assembly
def draw(t):
    t = t % DUR; k = max(i for i in range(8) if t >= SC[i] - 1e-6); nm = 'AB'[k == 1] if k in (0, 1, 2, 3, 7) else 'C'; f = S[nm].copy()
    mist(f, {'A': 1440, 'B': 1690, 'C': 1450}[nm], t, .050, 0); mist(f, {'A': 1300, 'B': 1560, 'C': 1330}[nm], t, .022, .45)
    if nm == 'C':
        x = int(round(cloud_x(t) * 8)); M = np.float32([[1, 0, (x % 8) / 8.], [0, 1, 0]]); b = cv2.warpAffine(S['blot'], M, (760, 200)); x0 = x // 8 + 30 - 380; a, z = max(0, x0), min(W, x0 + 760); g = f[1480:1680, a:z]
        g *= (1 - .62 * b[:, a - x0:z - x0] * np.clip((np.arange(1480, 1680)[:, None] - S['yC'][None, a:z]) / 14, 0, 1))[..., None].astype(np.float32)
    f = f * S['vig']; o = np.empty((H, W, 4), np.uint8); f = f * 255 + S['dith'] + .5; o[..., :3] = np.clip(f, 0, 255)[..., ::-1]; o[..., 3] = 255
    s = cairo.ImageSurface.create_for_data(o, cairo.FORMAT_RGB24, W, H, W * 4); c = cairo.Context(s)
    if k in (0, 7): seesaw(c, t, True, False)
    elif k == 1: scene_cube(c, t)
    elif k in (2, 3): seesaw(c, t, False, True)
    else: cloud_ui(c, t, k)
    if k == 3: text(c, 'sxema: 1 fil = 5\u00a0tonna deb olindi', 40, 540, 1500, (222, 228, 250), ease((t - 9.5) / .2), face='Medium')
    text(c, 'Ajabo', 34, 540, 156, (255, 255, 255), .55)
    a, b = SC[k], SC[k + 1]; al = (ease((t - a) / .10 + .25) if k in (3, 6) else 1) * (ease((b - t) / .10) if k in (2, 5) else 1)      # hard cuts and the loop swap the caption at once
    caption(c, k, al)
    sub_badge(c, t, 7.0, 9.2, 8.0, 540, 640, 38); like_badge(c, t, 16.2, 18.0, 17.0, 168, 720, 50); sub_badge(c, t, 22.2, 24.4, None, 540, 660, 46)
    s.flush(); return o


# ---------- audio
def audio():
    import wave, re
    SR = 48000; n = int(SR * DUR); t = np.arange(n) / SR; r = np.random.default_rng(3); dry = np.zeros((2, n)); wet = np.zeros((2, n)); q = lambda f: round(f * DUR) / DUR; m = lambda k: 440 * 2 ** ((k - 69) / 12)
    def env(a, b, fa=1.2, fb=None): fb = fb or fa; u = (t - a + fa / 2) % DUR; L = b - a + fa / 2 + fb / 2; return np.sin(np.clip(u / fa, 0, 1) * np.pi / 2) * np.sin(np.clip((L - u) / fb, 0, 1) * np.pi / 2)
    # pad: one chord per scene; scene 8 and scene 1 share a chord so that the loop point is inside a held sound
    for a, b, ns, g in ((-3.2, 2.8, (38, 50, 57, 62, 66, 69), 1.), (2.8, 6.2, (47, 54, 59, 62), .80), (6.2, 9.5, (43, 50, 59, 62, 66), .85), (9.7, 12.6, (38, 50, 57, 64, 66, 73), 1.18), (12.6, 15.4, (45, 57, 64), .62), (15.4, 18.8, (47, 54, 57, 62, 66), .80), (18.8, 21.8, (43, 50, 57, 59, 66), .95)):
        e = env(a, b)
        for j, k in enumerate(ns):
            for ch in (0, 1):
                for det in (-1, 1): f = q(m(k) * (1 + det * .0016 * (1 + .3 * ch))); ph = r.uniform(0, TAU); lfo = .76 + .24 * np.sin(TAU * (3 + j) * t / DUR + ph); v = (np.sin(TAU * f * t + ph) + .28 * np.sin(2 * TAU * f * t + ph) * lfo + .09 * np.sin(3 * TAU * f * t) * lfo) * e * lfo * g * (.033 if j else .046); dry[ch] += v * .6; wet[ch] += v * .55
    def put(sig, at, pan=0., g=1., rv=.6, pan2=None):
        i = (int(at * SR) + np.arange(len(sig))) % n; p = np.linspace(pan, pan if pan2 is None else pan2, len(sig))
        for ch, z in ((0, np.cos((p + 1) * math.pi / 4)), (1, np.sin((p + 1) * math.pi / 4))): np.add.at(dry[ch], i, sig * g * z); np.add.at(wet[ch], i, sig * g * z * rv)
    def bellk(k, L=3.2, br=1.):
        x = np.arange(int(L * SR)) / SR; f = m(k); s = 0
        for mu, a, d in ((1, 1, 1.0), (2.0, .45 * br, .6), (3.01, .20 * br, .35), (4.2, .10 * br, .2)): s = s + a * np.sin(TAU * f * mu * x) * np.exp(-x / (d * L / 3.2))
        return s * np.minimum(x / .010, 1) * np.clip((L - x) / .2, 0, 1)
    def tap(f, d=60., nz=.25): x = np.arange(int(.14 * SR)) / SR; return (np.sin(TAU * f * x) * np.exp(-x * d) + .5 * np.sin(TAU * f * 2.3 * x) * np.exp(-x * d * 1.8) + nz * r.standard_normal(len(x)) * np.exp(-x * 420)) * np.minimum(x / .0015, 1)
    def click(): x = np.arange(int(.09 * SR)) / SR; return np.exp(-x * 800) * r.standard_normal(len(x)) * .5 + np.exp(-x * 240) * np.sin(TAU * 2100 * x) * .6 + np.exp(-x * 110) * np.sin(TAU * 400 * x) * .7
    def glide(L, f0, f1, tone):
        """airy swoosh: band-passed noise with a moving centre plus a quiet sine that slides with it"""
        N_ = int(L * SR); x = np.arange(N_) / N_; fc = f0 * (f1 / f0) ** x; no = r.standard_normal(N_); lo = bp = np.zeros(N_); y = np.zeros(N_); a = b = 0.; F = 2 * np.sin(np.pi * fc / SR)
        for i in range(N_): a += F[i] * b; hp = no[i] - a - .42 * b; b += F[i] * hp; y[i] = b
        e = np.sin(np.pi * x ** .7) ** 2; return (y / y.std() * .5 + tone * np.sin(TAU * np.cumsum(fc * .5) / SR)) * e
    F = np.fft.rfft(r.standard_normal(n)); fr = np.fft.rfftfreq(n, 1 / SR)
    for lo, hi, cyc, ph in ((260, 520, 5, 0), (420, 900, 7, 2)):           # soft wind, louder on the hill (scenes 6-7)
        w = np.fft.irfft(F * np.exp(-(np.log(np.maximum(fr, 5) / math.sqrt(lo * hi)) / .45) ** 2), n); w /= w.std(); g = (.004 + .016 * env(18.9, 21.7, 1.2)) * (.62 + .38 * np.sin(TAU * cyc * t / DUR + ph)); dry[0] += w * g * .8; dry[1] += np.roll(w, 900) * g * .8; wet += w * g * .6
    def creak(L):
        """wood under load: slowing stick-slip pulses through three body resonances"""
        N_ = int(L * SR); x = np.arange(N_) / SR; f = 34 + 46 * np.sin(np.pi * x / L) ** 2 + 5 * np.sin(TAU * 3.1 * x); ph = np.cumsum(f) / SR; hit = np.diff(np.floor(ph), prepend=0) > 0; e = hit * r.uniform(.5, 1, N_); y = np.zeros(N_)
        for fr_, d, a in ((310, 55, 1.), (560, 75, .7), (930, 110, .35), (1650, 200, .12)): z = np.arange(int(.09 * SR)) / SR; y += a * np.convolve(e, np.sin(TAU * fr_ * z) * np.exp(-z * d))[:N_]
        return y / np.abs(y).max() * np.sin(np.pi * x / L) ** .8
    def plink(f): x = np.arange(int(.5 * SR)) / SR; g = f * (1 + .22 * np.exp(-x * 38)); return np.sin(TAU * np.cumsum(g) / SR) * np.exp(-x * 13) * np.minimum(x / .002, 1)
    put(creak(.75), .30, -.25, .13, .8); put(creak(.55), 23.35, -.25, .055, .9)
    put(glide(.75, 700, 2300, .25), 2.80, -.4, .055, 1., .4)                 # the cube draws itself
    for lo, hi, n_, g_ in ((3.7, 6.0, 9, .040), (15.8, 18.6, 9, .050)):       # water plinks
        for i in range(n_): put(plink(m((81, 86, 78, 88, 83, 90, 85, 81, 93)[i])), lo + (hi - lo) * (i + r.uniform(-.22, .22)) / (n_ - 1), r.uniform(-.7, .7), g_ * r.uniform(.7, 1.1), 1.4)
    for i, k in enumerate((62, 64, 66, 67, 69, 71, 73, 74, 76, 78)):          # one pluck for every landed row
        x = np.arange(int(1.1 * SR)) / SR; f = m(k); y = sum(np.sin(TAU * f * h * x) / h ** 1.5 * np.exp(-x * (4 + 3 * h)) for h in range(1, 6)) * np.minimum(x / .004, 1); put(y, start(i) + FALL - .03, .15 + .04 * i, .105, .7); put(tap(m(45), 38, .03), start(i) + FALL - .03, .3, .06, .5)
    for j, k in enumerate((62, 66, 69, 74, 78, 81)): put(bellk(k, 3.0, .4), 9.72 + .025 * j, -.4 + .16 * j, .046, 1.)      # warm chord when the plank is level
    put(bellk(69, 1.8, .5), 13.25, -.15, .085, 1.1); put(bellk(76, 2.4, .5), 13.72, .15, .085, 1.2)      # the question: two notes up
    put(click(), 8.0, 0, .15, .3); put(bellk(85, .5, .3), 17.0, -.5, .09, .6); put(glide(3.0, 260, 900, .10), 18.85, -.3, .115, .9, .3)
    for k, at in ((74, 22.9), (69, 23.7), (66, 24.5)): put(bellk(k, 3, .4), at, 0, .038, 1.1)
    L = int(3.0 * SR); x = np.arange(L) / SR; out = np.zeros((2, n))
    for ch in (0, 1):
        ir = np.zeros(n); no = r.standard_normal(L) * np.exp(-x * 2.4) * np.minimum(x / .02, 1); G = np.fft.rfft(no); f2 = np.fft.rfftfreq(L, 1 / SR); no = np.fft.irfft(G / (1 + (f2 / 3200) ** 2) * (f2 ** 2 / (f2 ** 2 + 180 ** 2)), L); ir[:L] = no / np.sqrt((no ** 2).sum()); out[ch] = dry[ch] + .5 * np.fft.irfft(np.fft.rfft(wet[ch]) * np.fft.rfft(ir), n)
    F = np.fft.rfft(out, axis=1); out = np.fft.irfft(F * (fr ** 2 / (fr ** 2 + 45 ** 2)) / (1 + (fr / 11000) ** 4), n, axis=1); out /= np.abs(out).max(); g = .5
    for it in range(8):
        y = np.tanh(out * g / .72) * .72
        with wave.open(D + 'audio.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y.T * 32767).round().astype('<i2').tobytes())
        e = subprocess.run(['ffmpeg', '-hide_banner', '-i', D + 'audio.wav', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr; I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1]); P = re.findall(r'Peak:\s+(-?[\d.]+)', e)[-1]; print('LUFS', I, 'TP', P, 'gain', round(g, 3))
        if abs(I + 16) < .15: break
        g *= 10 ** ((-16 - I) / 20)
    k = int(.5 * SR); print('loop step', np.abs(y[:, 0] - y[:, -1]), 'typical step', np.abs(np.diff(y)).mean()); print('rms per 0.5 s', [round(20 * math.log10(np.sqrt((y[:, i:i + k] ** 2).mean()) + 1e-9), 1) for i in range(0, n, k)])


COL = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv']
def setup():
    cloud_sprites(); make_elephant(); make_bg(); make_drops(); S['e_big'] = mk_scaled(.254); S['e_mid'] = mk_scaled(.104); S['e_sml'] = mk_small(.0583); S.pop('el')
if __name__ == '__main__':
    mode = sys.argv[1]; os.makedirs(D, exist_ok=True); T0 = time.time()
    if mode == 'audio': audio()
    elif mode == 'still':
        cv2.setNumThreads(1); setup(); print('setup', round(time.time() - T0, 1), flush=True); T0 = time.time(); ims = []
        for a in sys.argv[2:]: im = draw(float(a))[..., :3].copy(); cv2.imwrite(D + 'still_%05.2f.png' % float(a), im); ims.append(cv2.resize(im, (432, 768), interpolation=cv2.INTER_AREA))
        print('s/frame', round((time.time() - T0) / len(ims), 2)); cols = min(4, len(ims)); ims += [np.zeros_like(ims[0])] * (-len(ims) % cols); cv2.imwrite(D + 'stills.png', np.vstack([np.hstack(ims[i:i + cols]) for i in range(0, len(ims), cols)]))
    elif mode == 'part':                                                   # one worker: every segment with index % 2 == k
        k = int(sys.argv[2]); cv2.setNumThreads(1); setup()
        for j, a in enumerate(range(0, N, 30)):
            if j % 2 != k: continue
            p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr0', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', '-qp', '0', *COL, D + f'seg{j:02d}.mkv'], stdin=subprocess.PIPE)
            for i in range(a, min(N, a + 30)): p.stdin.write(draw(i / FPS).tobytes())
            p.stdin.close(); assert p.wait() == 0; print('seg', j, round(time.time() - T0), flush=True)
    elif mode == 'video':
        make_cloud(); run = [subprocess.Popen([sys.executable, os.path.abspath(__file__), 'part', str(k)]) for k in (0, 1)]; assert all([p.wait() == 0 for p in run])
        open(D + 'segs.txt', 'w').write(''.join(f"file '{D}seg{j:02d}.mkv'\n" for j in range(len(range(0, N, 30)))))
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', D + 'segs.txt', '-i', D + 'audio.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', '14', '-aq-mode', '3', '-maxrate', '10M', '-bufsize', '14M', '-g', '60', '-pix_fmt', 'yuv420p', *COL, '-r', str(FPS), '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', '25', '-movflags', '+faststart', OUT], check=True); print('DONE', round(time.time() - T0), flush=True)
