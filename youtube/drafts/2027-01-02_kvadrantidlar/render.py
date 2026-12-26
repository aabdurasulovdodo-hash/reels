# -*- coding: utf-8 -*-
"""Ajabo Short: Uchar yulduz aslida yulduz emas (Kvadrantidlar, 26 s).
usage: PYTHONPATH=/tmp/pylib python3 render.py audio | still T [T..] | video      (audio first, then video)
Sky, stars, meteors and hills are float numpy layers (one dithered 8-bit conversion at the end, so no banding);
figures, diagram lines, labels, captions and reminders are drawn on top with pycairo."""
import sys, os, math, subprocess, time
import numpy as np, cairo, cv2
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '2027-01-02_kvadrantidlar.mp4')
D = '/tmp/kv/'
W, H, FPS, DUR = 1080, 1920, 30, 26.0
N = int(FPS * DUR); TAU = 2 * math.pi
FONT = '/usr/share/fonts/truetype/google-fonts/Poppins-%s.ttf'
SC = [0, 3.0, 6.2, 9.6, 13.0, 16.6, 20.0, 23.2, 26.0]
CAPS = [
    "Uchar yulduz|aslida|*yulduz emas*",
    "U ko\u2018pincha|qum donasi yoki|*mayda toshcha*",
    "Yerdan *80\u2013120\u00a0km*|balandda porlab|o\u2018tadi",
    "Dushanba, *4-yanvar*|tongida ular|ko\u2018proq uchadi",
    "Eng qulay payt:|*04:00\u201306:15*,|tong otguncha",
    "Shahar chirog\u2018idan|uzoqda,|*shimoli-sharqqa*|qarang",
    "Ko\u2018z qorong\u2018ilikka|*taxminan 30\u00a0daqiqada*|ko\u2018nikadi",
    "Osmondan yorug\u2018|chiziq o\u2018tsa,|bilingki\u2026",
]
AMB = (1.0, .70, .24)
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


# ---------- sky plane. Coordinates are pixels around the celestial pole; everything in the sky (stars, haze, meteors) lives there
POLE1 = np.array([250., -330.]); RADIANT1 = np.array([800., 735.])     # screen positions at t = 0 (scene 1)
RAD = RADIANT1 - POLE1; RATE = math.radians(.42); BANDK = .25; BANDR = 2700
def view(t, k):
    """scene k at time t -> (pole on screen, rotation, zoom)"""
    if k in (0, 5, 6, 7):
        tt = t - DUR if t > 13 else t; cx, cy = cam(t, k)
        return POLE1 + np.array([-330 * cx, -140 * cy]), -RATE * tt, 1.
    if k == 3:
        th = -math.radians(8) - RATE * 1.4 * (t - 11.3); z = .86; r = rot(th) @ RAD * z; r0 = rot(-math.radians(8)) @ RAD * z
        return np.array([545., 835.]) - r0, th, z
    if k == 4:
        u = t - 13.0; th = math.radians(9) - math.radians(5.6) * u; return np.array([170., -210.]), th, 1.
def rot(a): return np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
def to_screen(p, vw): return vw[0] + vw[2] * (np.atleast_2d(p) @ rot(vw[1]).T)

def cam(t, k):
    """camera pan (cx: -1 = city on the left, 0 = dark hills) and tilt (cy: 0 = scene 1, 1 = figures on the hill)"""
    dx = .035 * math.sin(TAU * t / DUR)                                 # one slow sway per loop
    if k == 0: return dx, 0.
    if k == 5: return dx - 1.0 * (1 - ss(t, 16.85, 18.45)), 1.
    if k == 6: return dx, 1.
    if k == 7: return dx, 1 - ss(t, 23.25, 25.75)
    if k == 3: return 1.05 + .02 * (t - 9.6), .10
    if k == 4: return 1.95 + .02 * (t - 13), .60

S = {}
def make_sky():
    r = np.random.default_rng(41); n = 15000; R = 2650
    q = r.uniform(-R, R, (n, 2)); q = q[np.hypot(*q.T) < R]; n = len(q)
    m = r.power(3.1, n)                                                 # 1 = faintest, small = bright
    b = np.clip((1 - m), 0, 1); S['p'] = q; S['mag'] = m
    S['amp'] = .16 + 1.15 * b ** 1.15; S['sig'] = .78 + 1.25 * b ** 1.4
    tint = r.uniform(0, 1, n)[:, None]; S['col'] = np.where(tint < .22, V(1, .84, .64), np.where(tint < .6, V(.78, .87, 1), V(.96, .97, 1))).astype(np.float32)
    S['w'] = TAU * r.integers(6, 26, n) / DUR; S['ph'] = r.uniform(0, TAU, n)
    s = int(2 * BANDR * BANDK); yy, xx = np.mgrid[0:s, 0:s].astype(np.float32); u = (xx / BANDK - BANDR); v = (yy / BANDK - BANDR)
    # soft star haze: a wide faint band through the sky plane with dust structure
    a = math.radians(24); d = (u - 560) * math.cos(a) + (v - 900) * math.sin(a); f = fbm(s, s, 130, 5); g = fbm(s, s, 60, 6)
    band = np.exp(-((d + 90 * f) / 330) ** 2) * np.clip(.62 + .28 * g, .1, 1.4); lane = np.exp(-((d + 40 + 70 * f) / 70) ** 2) * np.clip(.5 + .4 * g, 0, 1)
    neb = np.clip(band * (1 - .6 * lane), 0, None); hz = np.clip(.5 + .3 * fbm(s, s, 200, 8), 0, 1.3)
    S['haze'] = np.dstack([neb * .060 + hz * .010, neb * .060 + hz * .013, neb * .108 + hz * .034]).astype(np.float32)
    # float sky gradient, brighter and more violet near the horizon
    y = np.linspace(0, 1, H)[:, None]; st = [0, .28, .55, .75, 1]
    cols = np.array([(.012, .017, .066), (.022, .030, .110), (.046, .058, .190), (.092, .108, .300), (.115, .130, .330)])
    g = np.dstack([np.interp(y, st, cols[:, i]) for i in range(3)]).astype(np.float32); S['grad'] = np.repeat(g, W, 1)
    X, Y = np.meshgrid((np.arange(W) - 540) / 540., (np.arange(H) - 960) / 960.); S['vig'] = (1 - .16 * np.clip(X ** 2 * .8 + Y ** 2 * .5, 0, 1) ** 1.3).astype(np.float32)[..., None]
    capm = np.zeros((H, W), np.float32); cv2.rectangle(capm, (130, 290), (950, 560), 1, -1); S['capm'] = blur(capm, 60)
    q = np.random.default_rng(1); S['dith'] = ((q.uniform(-.5, .5, (H, W, 3)) + q.uniform(-.5, .5, (H, W, 3))) * 1.0).astype(np.float32)

def splat(f, x, y, amp, sig, col, R):
    ix = np.floor(x).astype(int); iy = np.floor(y).astype(int); ok = (ix > R) & (ix < W - R - 1) & (iy > R) & (iy < H - R - 1)
    x, y, ix, iy, amp, sig, col = x[ok], y[ok], ix[ok], iy[ok], amp[ok], sig[ok], col[ok]
    o = np.arange(-R, R + 1); gx = np.exp(-((ix[:, None] + o - x[:, None]) / sig[:, None]) ** 2 / 2); gy = np.exp(-((iy[:, None] + o - y[:, None]) / sig[:, None]) ** 2 / 2)
    v = (gy[:, :, None] * gx[:, None, :] * amp[:, None, None]).astype(np.float32); idx = ((iy[:, None, None] + o[None, :, None]) * W + ix[:, None, None] + o[None, None, :])
    ff = f.reshape(-1, 3)
    for ch in range(3): np.add.at(ff[:, ch], idx.ravel(), (v * col[:, ch, None, None]).ravel())

def sky(t, k, dark=1., limit=1., dawn=0.):
    """limit 0..1 = how faint the stars are that can be seen"""
    f = S['grad'] * 1.2 * dark; vw = view(t, k)
    if dawn > 0:
        y = np.arange(H, dtype=np.float32)[:, None, None]; e = np.exp(-np.clip(1500 - y, 0, None) / 210) * dawn; f = f + e * V(.105, .215, .40)
    M = vw[2] * rot(vw[1]) / BANDK; A = np.zeros((2, 3)); c0 = BANDR * BANDK
    A[:, :2] = M; A[:, 2] = vw[0] - M @ np.array([c0, c0]); Z = np.diag([.25, .25]); A4 = Z @ A                 # haze is rendered at quarter size
    h = cv2.warpAffine(S['haze'], A4, (W // 4, H // 4), flags=cv2.INTER_LINEAR); h = cv2.resize(blur(h, 1.5), (W, H), interpolation=cv2.INTER_CUBIC)
    f = f + h * (.25 + .75 * limit)
    p = to_screen(S['p'], vw); ok = (p[:, 0] > -30) & (p[:, 0] < W + 30) & (p[:, 1] > -30) & (p[:, 1] < 1760); i = np.nonzero(ok)[0]
    tw = 1 + .24 * np.sin(S['w'][i] * t + S['ph'][i]) + .10 * np.sin(1.0 * TAU * 37 / DUR * t + 3 * S['ph'][i])
    vis = np.clip((lerp(.16, 1.12, limit) - S['mag'][i]) / .12, 0, 1) if limit < 1 else 1.
    ext = np.clip((1640 - p[i, 1]) / 420, .25, 1); px = np.clip(p[i], 0, [W - 1, H - 1]).astype(int); mask = 1 - .62 * S['capm'][px[:, 1], px[:, 0]]
    a = S['amp'][i] * tw * vis * ext * mask * (1 - .65 * dawn * np.clip((p[i, 1] - 700) / 700, 0, 1)); g = a > .02; i, a, q = i[g], a[g], p[i[g]]
    f = f.astype(np.float32); f = np.ascontiguousarray(f); sg = S['sig'][i]; sm = sg < 1.25
    splat(f, q[sm, 0], q[sm, 1], a[sm], sg[sm], S['col'][i[sm]], 4); splat(f, q[~sm, 0], q[~sm, 1], a[~sm], sg[~sm], S['col'][i[~sm]], 7)
    br = S['mag'][i] < .40; w = S['col'][i[br]] * V(.8, .9, 1.1); splat(f, q[br, 0], q[br, 1], a[br] * .16, np.full(br.sum(), 7.5), w, 24)
    return f


# ---------- meteors. (scene, start, duration, screen angle deg from the radiant at mid time, r0, r1, tail, width, brightness)
MET = [
    (0, -.62, 2.25, 149.5, 150, 760, 430, 6.8, 1.05),                    # the hero: runs through the loop point
    (0, 1.45, 1.25, 76, 190, 560, 220, 3.6, .50),
    (3, 9.72, 1.00, 157, 110, 480, 230, 4.0, .85),
    (3, 10.18, .85, 38, 150, 470, 190, 3.2, .60),
    (3, 10.62, 1.05, 101, 160, 490, 240, 4.6, 1.0),
    (3, 11.12, .70, 2, 120, 320, 110, 2.7, .50),
    (3, 11.48, 1.00, 128, 210, 610, 260, 3.8, .75),
    (3, 11.98, .80, 186, 130, 330, 120, 2.8, .48),
    (3, 12.16, .84, 62, 190, 610, 250, 4.4, .90),
    (4, 14.45, 1.15, 118, 190, 505, 240, 4.2, .85),
    (5, 18.05, .95, 136, 300, 640, 210, 3.8, .75),
    (5, 19.02, .90, 68, 300, 600, 180, 3.4, .60),
    (6, 22.05, 1.0, 138, 330, 610, 170, 2.6, .36),
]
def meteor_draw(f, hx, hy, dx, dy, L, w, br):
    """(dx,dy) unit direction of flight; additive tapering trail + soft head"""
    if br <= .004 or L < 2: return
    g = 12 * w ** .8; ax, ay = hx - dx * L, hy - dy * L
    x0, x1 = int(max(0, min(ax, hx) - g)), int(min(W, max(ax, hx) + g + 1)); y0, y1 = int(max(0, min(ay, hy) - g)), int(min(H, max(ay, hy) + g + 1))
    if x1 <= x0 or y1 <= y0: return
    X = np.arange(x0, x1, dtype=np.float32)[None] - hx; Y = np.arange(y0, y1, dtype=np.float32)[:, None] - hy
    s = -(X * dx + Y * dy) / L; d2 = (X * dy - Y * dx) ** 2; q = np.clip(1 - s, 0, 1); front = np.where(s < 0, np.exp(-(s * L / (w * .8)) ** 2 / 2), 1.)
    wd = .45 + w * .42 * q ** .8; core = np.exp(-d2 / (2 * wd ** 2)) * q ** 1.7 * front; halo = np.exp(-d2 / (2 * (wd * 3.4) ** 2)) * q ** 2.2 * front
    R2 = X * X + Y * Y; head = np.exp(-R2 / (2 * (w * .72) ** 2)); hg = np.exp(-np.sqrt(R2 + 1) / (w * 2.3)) * np.clip((g - np.sqrt(R2)) / (g * .4), 0, 1)
    q3 = q[..., None]; cc = V(1, .60, .22) * (1 - q3) + V(1, .90, .70) * q3
    f[y0:y1, x0:x1] += br * (core[..., None] * cc * .95 + halo[..., None] * V(1, .58, .22) * .20 + head[..., None] * V(1, .97, .90) * .9 + hg[..., None] * V(1, .70, .36) * .30)
def meteors(f, t, k):
    for sc, t0, L, ang, r0, r1, tail, w, br in MET:
        if sc != k and not (sc == 0 and k == 7): continue
        tt = t - DUR if k == 7 else t; u = (tt - t0) / L
        if not 0 < u < 1: continue
        tm = t0 + L / 2; va = view(tm + (DUR if tm < 0 else 0), sc); a = math.radians(ang) - va[1]          # screen angle at mid time -> sky plane angle
        dr = np.array([math.cos(a), math.sin(a)]); pr = lambda z: 1 - (1 - z) ** 1.35; hd = lerp(r0, r1, pr(u)); vw = view(t, k)
        P = to_screen(np.array([RAD + dr * hd / vw[2], RAD + dr * (hd - 10) / vw[2]]), vw); v = P[0] - P[1]; v /= np.hypot(*v)
        ln = min(tail, hd - r0) * (1 - .25 * ease((u - .7) / .3)); e = ease(u / .28) * ease((1 - u) / .42)
        meteor_draw(f, *P[0], *v, ln, w * (1.18 if sc else 1), br * e)


# ---------- hills: world-wide float layers with alpha
LAY = {}; X0 = 1300                                                       # world x of a layer pixel = px - X0
def noise1(n, cell, seed, octv=6, gain=.5): return fbm(3, n, (1e6, cell), seed, octv, gain)[1]
def pine(c, x, y, h, r):
    w = h * r.uniform(.17, .22); c.move_to(x, y - h); n = 7; R_, L_ = [], []
    for i in range(1, n + 1):
        yy = y - h + h * .93 * (i / n) ** 1.05; ww = w * (i / n) ** .9
        for lst in (R_, L_): e = ww * r.uniform(.82, 1.12); lst.append((e, yy + h * r.uniform(0, .02))); lst.append((e * r.uniform(.42, .55), yy - h * .012))
    for a, b in R_: c.line_to(x + a, b)
    c.line_to(x + w * .12, y - h * .07); c.line_to(x + w * .12, y + 9); c.line_to(x - w * .12, y + 9); c.line_to(x - w * .12, y - h * .07)
    for i in range(n - 1, -1, -1):
        (a, b), (a2, b2) = L_[2 * i], L_[2 * i + 1]; c.line_to(x - a2, b2); c.line_to(x - a, b)
    c.close_path(); c.fill()
def mask_surface(w, h, draw):
    s = cairo.ImageSurface(cairo.FORMAT_A8, w, h); c = cairo.Context(s); c.set_source_rgba(1, 1, 1, 1); draw(c); s.flush()
    return np.ndarray((h, s.get_stride()), np.uint8, s.get_data())[:, :w].astype(np.float32) / 255
def crest_mask(c, y):
    c.move_to(0, 4000)
    for i in range(0, len(y), 2): c.line_to(i, y[i])
    c.line_to(len(y), 4000); c.close_path(); c.fill()
FIGX = 400                                                               # world x of the figures (near layer)
def make_hills():
    r = np.random.default_rng(12)
    # far snowy ridge
    w, h, oy = 4300, 700, 1150; n = noise1(w, 330, 21, 7, .52); y = 1318 - oy - 46 * n - 30 * np.abs(noise1(w, 240, 22, 5)); y = np.clip(y, 10, None)
    a = mask_surface(w, h, lambda c: crest_mask(c, y)); Y, X = np.mgrid[0:h, 0:w].astype(np.float32); d = Y - y[None].astype(np.float32)
    slope = blur(np.gradient(y).astype(np.float32)[None], 5)[0]; wob = fbm(h, w, 60, 23) * 9; sx = np.clip(X + .75 * d + wob, 0, w - 1).astype(int); lit = blur(np.clip(.5 + slope[sx] * 2.2, 0, 1).astype(np.float32), 3)
    snow = np.clip(1.15 - d / 170 + .22 * fbm(h, w, 26, 24), 0, 1); hz = np.clip(d / 230, 0, 1)[..., None]
    col = V(.062, .076, .205) + (snow * (.25 + .75 * lit))[..., None] * V(.085, .095, .135); col = col * (1 - hz) + V(.088, .104, .275) * hz
    LAY['far'] = (col * a[..., None], a[..., None], oy, .62, 150)
    # middle hills with a pine line
    w, h, oy = 5000, 760, 1230; n = noise1(w, 620, 31, 5, .45); y = 1412 - oy - 30 * n; ys = y
    def trees(c):
        for x in range(0, w, 7):
            dens = noise_t[x]
            if r.uniform() < np.clip(.30 + .33 * dens, .0, .8): pine(c, x + r.uniform(-3, 3), ys[min(w - 1, x)] + r.uniform(2, 26), r.uniform(20, 52) * (1 + .18 * dens), r)
    noise_t = noise1(w, 260, 33, 3); a1 = mask_surface(w, h, lambda c: crest_mask(c, y)); tr = mask_surface(w, h, trees); a = np.maximum(a1, tr); Y, X = np.mgrid[0:h, 0:w].astype(np.float32); d = Y - y[None].astype(np.float32)
    col = V(.050, .062, .178) + np.clip(1 - np.clip(d, 0, None) / 260, 0, 1)[..., None] * V(.030, .036, .070) + (fbm(h, w, (22, 90), 34) * .006)[..., None]
    col = col * (1 - .52 * tr[..., None]); hz = np.clip((d - 40) / 420, 0, 1)[..., None]; col = col * (1 - .55 * hz)
    LAY['mid'] = (col * a[..., None], a[..., None], oy, .86, 270)
    # near snowy hill where the people stand
    w, h, oy = 5700, 900, 1080; n = noise1(w, 900, 47, 4, .40); xx = np.arange(w) - X0; g = np.exp(-((xx - FIGX) / 520) ** 2); y = 1498 - oy - 34 * n * (1 - g) - 20 * g - 26 * np.exp(-((xx - FIGX - 40) / 330) ** 2); LAY['ny'] = y + oy
    def trees2(c):
        for x, hh in ((-760, 250), (-690, 330), (-600, 210), (-1180, 280), (-1090, 200), (-205, 300), (-120, 390), (-52, 250), (12, 170), (930, 250), (1005, 360), (1090, 300), (1180, 200), (2262, 230), (3292, 300), (3700, 300)):
            i = x + X0
            if 0 <= i < w: pine(c, i, y[i] + 12, hh, r)
    a1 = mask_surface(w, h, lambda c: crest_mask(c, y)); tr = mask_surface(w, h, trees2); a = np.maximum(a1, tr); Y, X = np.mgrid[0:h, 0:w].astype(np.float32); d = Y - y[None].astype(np.float32)
    rim = np.exp(-np.clip(d, 0, None) / 26); body = np.exp(-np.clip(d, 0, None) / 190); dr = blur(fbm(h, w, (50, 260), 48), 2)
    col = V(.022, .028, .090) + body[..., None] * V(.052, .062, .135) * (1 + .16 * dr[..., None]) + rim[..., None] * V(.045, .055, .095)
    col = col * (1 - tr[..., None]) + V(.017, .022, .070) * tr[..., None]
    LAY['near'] = (col * a[..., None], a[..., None], oy, 1.15, 760)
    m = fbm(300, 3400, (70, 420), 61, 4); my = np.exp(-((np.arange(300) - 150) / 62.) ** 2)[:, None]; LAY['mist'] = np.clip(.55 + .32 * m, 0, 1.3) * my
def place(f, name, cx, cy, mul=1.):
    rgb, a, oy, kx, ky = LAY[name]; x = X0 + 1000 * kx * cx; y = oy + ky * (1 - cy); ix = int(math.floor(x)); iy = int(math.floor(y)); fx, fy = x - ix, y - iy
    y0 = max(0, iy); y1 = min(H, iy + a.shape[0])
    if y0 >= H: return
    ix = int(cl(ix, 0, a.shape[1] - W - 2)); s0 = y0 - iy; M = np.float32([[1, 0, -fx], [0, 1, fy]]); sl = (slice(s0, s0 + y1 - y0), slice(ix, ix + W + 1))
    A = cv2.warpAffine(a[sl], M, (W, y1 - y0), borderMode=cv2.BORDER_REPLICATE)[..., None]; C = cv2.warpAffine(rgb[sl], M, (W, y1 - y0), borderMode=cv2.BORDER_REPLICATE)
    if iy > 0 and fy > 0 and s0 == 0: A[0] *= 0; C[0] *= 0
    f[y0:y1] = f[y0:y1] * (1 - A) + C * mul
def mist(f, yc, t, cx, kx, amp, ph):
    m = LAY['mist']; off = 700 + kx * 500 * cx + 90 * math.sin(TAU * (t / DUR + ph)); ix = int(off); M = np.float32([[1, 0, -(off - ix)], [0, 1, 0]]); s = cv2.warpAffine(m[:, ix:ix + W + 1], M, (W, 300))
    y0 = int(yc) - 150; y1 = min(H, y0 + 300)
    if y0 < H: f[y0:y1] += (s[:y1 - y0] * amp)[..., None] * V(.36, .42, .95)
def landscape(f, t, k, dawn=0., city=0.):
    cx, cy = cam(t, k); mul = 1.22 + dawn * V(.10, .25, .32)
    if city > 0:                                                          # dim warm glow of a town beyond the left edge
        x = -80 - 620 * (cx + 1); Y, X = np.ogrid[900:1560, 0:W]; g = np.exp(-(((X - x) / 430.) ** 2 + ((Y - 1420) / 190.) ** 2)).astype(np.float32); f[900:1560] += g[..., None] * V(.50, .27, .10) * city
    place(f, 'far', cx, cy, mul); mist(f, 1440 + 190 * (1 - cy), t, cx, .7, .055, 0); 
    if city > 0: town(f, cx, cy)
    place(f, 'mid', cx, cy, mul); mist(f, 1520 + 330 * (1 - cy), t, cx, 1., .045, .37); place(f, 'near', cx, cy, mul)
def town(f, cx, cy):
    x0 = -.86 * 1000 * (cx + 1) - 30; r = np.random.default_rng(77); s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 520, 260); c = cairo.Context(s); x = 0
    while x < 400:
        w = r.uniform(22, 44); h = r.uniform(36, 108) * (1 - x / 620); c.set_source_rgb(.070, .062, .150); c.rectangle(x, 260 - 90 - h, w, h + 90); c.fill()
        for yy in np.arange(260 - 84 - h, 176, 11):
            for xx in np.arange(x + 5, x + w - 6, 9):
                if r.uniform() < .42: c.set_source_rgba(1, .72, .36, r.uniform(.35, .85)); c.rectangle(xx, yy, 4, 5); c.fill()
        x += w + r.uniform(-3, 14)
    s.flush(); b = np.ndarray((260, 520, 4), np.uint8, s.get_data()).astype(np.float32) / 255; M = np.float32([[1, 0, x0], [0, 1, 0]]); b = cv2.warpAffine(b, M, (520, 260)); y0 = 1240
    f[y0:y0 + 260, :520] = f[y0:y0 + 260, :520] * (1 - b[..., 3:]) + b[..., 2::-1]


# ---------- people: small back-view silhouettes in warm clothes
def person(c, x, y, h, child, t, hand):
    """x,y = feet; hand = world point where the two hands meet"""
    c.save(); c.translate(x, y); c.scale(h * (1 if child else .86), h); sw = .004 * math.sin(TAU * t / 3.25 + (1.3 if child else 0)); hs = 1.42 if child else 1.0; sd = -1 if child else 1; hx, hy = (hand[0] - x) / h / (1 if child else .86), (hand[1] - y) / h
    dark = (.020, .024, .070); coat = (.034, .040, .105) if not child else (.055, .046, .105); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_source_rgb(*dark)
    for q in (-1, 1): c.set_line_width(.098); c.move_to(q * .066, -.40); c.line_to(q * .072, -.075); c.stroke(); c.save(); c.translate(q * .078, -.030); c.scale(.066, .036); c.arc(0, 0, 1, 0, 7); c.restore(); c.fill()
    c.save(); c.translate(sw, 0)
    c.set_source_rgb(*coat); wx = 1.12 if child else 1.
    c.set_line_width(.088); c.move_to(sd * .135 * wx, -.725); c.curve_to(sd * .21, -.62, (sd * .20 + hx) / 2, hy - .06, hx - sw, hy); c.stroke()         # arm to the other person's hand
    c.move_to(-sd * .135 * wx, -.725); c.curve_to(-sd * .205 * wx, -.64, -sd * .215 * wx, -.53, -sd * .205 * wx, -.44); c.stroke()
    top = -.82 if not child else -.79
    c.move_to(-.055, top); c.curve_to(-.12, top + .01, -.175 * wx, top + .04, -.178 * wx, top + .12); c.curve_to(-.165 * wx, -.60, -.165 * wx, -.52, -.198 * wx, -.315); c.curve_to(-.10, -.285, .10, -.285, .198 * wx, -.315)
    c.curve_to(.165 * wx, -.52, .165 * wx, -.60, .178 * wx, top + .12); c.curve_to(.175 * wx, top + .04, .12, top + .01, .055, top); c.close_path(); g = cairo.LinearGradient(-.2, 0, .2, 0)
    g.add_color_stop_rgb(0, *[q * .85 for q in coat]); g.add_color_stop_rgb(.7, *coat); g.add_color_stop_rgb(1, *[q * 1.9 for q in coat]); c.set_source(g); c.fill()
    c.set_source_rgb(*dark); c.arc(-sd * .205 * wx, -.425, .040, 0, 7); c.fill(); c.arc(hx - sw, hy, .042, 0, 7); c.fill()
    hy0 = top - .070 * hs; r = .078 * hs                                 # head tilted back: hat low on the collar
    acc = (.80, .50, .17) if child else (.30, .33, .62)
    c.set_source_rgb(*[q * .55 for q in acc]); c.save(); c.translate(0, top + .004); c.scale(.090 * (1.15 if child else 1), .036); c.arc(0, 0, 1, 0, 7); c.restore(); c.fill()
    c.set_source_rgb(*dark); c.arc(0, hy0, r * .97, 0, 7); c.fill()
    g = cairo.LinearGradient(-r, 0, r, 0); g.add_color_stop_rgb(0, *[q * .42 for q in acc]); g.add_color_stop_rgb(1, *[q * .80 for q in acc]); c.set_source(g)
    c.arc(0, hy0 - .008, r * 1.10, math.pi * .93, math.pi * 2.07); c.curve_to(r * .7, hy0 + r * .62, -r * .7, hy0 + r * .62, -r * 1.08, hy0 + r * .12); c.close_path(); c.fill()
    c.arc(.0, hy0 - r * 1.12, r * .34, 0, 7); c.fill(); c.restore(); c.restore()
def figures(c, t, k):
    cx, cy = cam(t, k); kx, ky = LAY['near'][3:5]; X = lambda wx: wx - 1000 * kx * cx; Y = lambda wx: LAY['ny'][int(wx + X0)] + ky * (1 - cy) + 6
    if Y(FIGX) - 260 > H: return
    a, b = FIGX - 32, FIGX + 36; ha, hb = 176, 116; hd = (X(FIGX + 7), Y(FIGX) - 72)
    for q, wd in ((a, 58), (b, 46)): c.save(); c.translate(X(q), Y(q) - 1); c.scale(wd, 8); rad(c, 0, 0, 1, [(0, (.01, .012, .05, .75)), (1, (.01, .012, .05, 0))]); c.arc(0, 0, 1, 0, 7); c.fill(); c.restore()
    person(c, X(a), Y(a), ha, False, t, hd); person(c, X(b), Y(b), hb, True, t, hd)


# ---------- scene 2: sand grains. A star-shaped solid r(direction) is ray marched; the direction map is an equirectangular texture
GR = []
def vol_noise(p, seed, cell, octv=5, gain=.5):
    r = np.random.default_rng(seed); o = 0; amp = 1.
    for i in range(octv):
        g = r.standard_normal((32, 32, 32)).astype(np.float32); q = p / cell + 64.37; b = np.floor(q).astype(int); f = q - b; f = f * f * (3 - 2 * f); s = 0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1): s = s + g[(b[..., 0] + dx) % 32, (b[..., 1] + dy) % 32, (b[..., 2] + dz) % 32] * abs(1 - dx - f[..., 0]) * abs(1 - dy - f[..., 1]) * abs(1 - dz - f[..., 2])
        o = o + amp * s; amp *= gain; cell /= 2.03
    return o
def make_grain(seed, warm):
    h, w = 512, 1024; la = (np.arange(h) + .5) / h * math.pi; lo = np.arange(w) / w * TAU; LA, LO = np.meshgrid(la, lo, indexing='ij'); d = np.stack([np.sin(LA) * np.cos(LO), np.sin(LA) * np.sin(LO), np.cos(LA)], -1)
    r = np.random.default_rng(seed); n = r.standard_normal((17, 3)); n /= np.linalg.norm(n, axis=1)[:, None]; n = np.vstack([n, -n[:5]]); dist = r.uniform(.74, 1.0, len(n)); dist *= 1 + .22 * np.abs(n[:, 0])
    dw = d + .10 * np.stack([vol_noise(d, seed + 50 + i, .8, 2) for i in range(3)], -1); q = np.maximum(dw @ n.T, 1e-3) / dist; kk = 15.; rad_ = 1 / (np.log(np.exp(kk * np.clip(q, 0, 3)).sum(-1)) / kk)
    n1 = vol_noise(d, seed + 1, .42, 5, .55); n2 = vol_noise(d, seed + 2, .085, 3, .6); pit = np.clip(vol_noise(d, seed + 3, .20, 3) - .75, 0, None)
    R = rad_ * (1 + .030 * n1 + .011 * n2 - .055 * pit); R = (R / R.max()).astype(np.float32)
    s = blur(np.hstack([R[:, -64:], R, R[:, :64]]), 9)[:, 64:-64]; ao = np.clip(1 + (R - s) * 16, .45, 1.25).astype(np.float32)
    m = vol_noise(d, seed + 4, .33, 4, .6); sp = vol_noise(d, seed + 5, .045, 2); base = np.where(m[..., None] > .0, V(.60, .50, .39), V(.47, .42, .37)) if warm else np.where(m[..., None] > 0, V(.50, .47, .45), V(.42, .38, .35))
    alb = base * (1 + .16 * m + .15 * sp)[..., None]; alb = np.where((sp > 1.35)[..., None], alb * .45, alb); alb = np.where((sp < -1.45)[..., None], V(.86, .80, .70), alb); alb = blur(np.clip(alb, .05, 1).astype(np.float32), .8)
    gl = np.clip(-sp - 1.2, 0, 1).astype(np.float32); GR.append((R, np.dstack([alb, ao * 1.]).astype(np.float32), gl))
def look(tex, q):
    """texture value and radius for body-frame points q (n x 3); points are folded into rows because cv2.remap limits the width"""
    n = len(q); r = np.sqrt((q ** 2).sum(-1)) + 1e-6; h, w = tex.shape[:2]; k = -(-n // 4096) * 4096; lo = np.zeros(k, np.float32); la = np.zeros(k, np.float32)
    lo[:n] = np.arctan2(q[:, 1], q[:, 0]) / TAU % 1 * w; la[:n] = np.arccos(np.clip(q[:, 2] / r, -1, 1)) / math.pi * h - .5
    v = cv2.remap(tex, lo.reshape(-1, 4096), la.reshape(-1, 4096), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); return v.reshape(k, -1)[:n], r
def grain(i, px, ang):
    """premultiplied rgb + alpha image of about 2.3*px, ang = three rotation angles"""
    R, tex, gl = GR[i]; n = int(px * 2.3 * (1.5 if px > 90 else 2.0)); u = (np.arange(n) + .5) / n * 2.3 - 1.15; X, Y = np.meshgrid(u, u); X = X.astype(np.float32); Y = Y.astype(np.float32)
    a, b, g = ang; rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]); ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]]); rz = np.array([[math.cos(g), -math.sin(g), 0], [math.sin(g), math.cos(g), 0], [0, 0, 1]])
    M = (rz @ ry @ rx).astype(np.float32)                                # body -> view, so view -> body is q @ M
    disc = np.nonzero(X ** 2 + Y ** 2 < 1.04); x, y = X[disc], Y[disc]; z = np.sqrt(np.clip(1.05 - x * x - y * y, 0, None)).astype(np.float32); best = np.full(len(x), 9., np.float32); live = np.ones(len(x), bool)
    def fld(P): v, r = look(R, P @ M); return r - v[:, 0]
    for _ in range(46):
        j = np.nonzero(live)[0]
        if not len(j): break
        P = np.stack([x[j], y[j], z[j]], -1); v = fld(P); best[j] = np.minimum(best[j], v); z[j] -= np.maximum(v * .62, .0009); live[j] = (v > .0012) & (z[j] > -1.05)
    hit = best < .010; cov = np.clip(1 - best / .012, 0, 1); P = np.stack([x, y, z], -1).astype(np.float32); e = .010
    nx = np.stack([fld(P + V(*(e * (k_ == q) for q in range(3)))) - fld(P - V(*(e * (k_ == q) for q in range(3)))) for k_ in range(3)], -1); nx /= np.linalg.norm(nx, axis=1)[:, None] + 1e-6
    q = P @ M; tx, _ = look(tex, q); gg, _ = look(gl, q); gg = gg.ravel()
    L = V(-.62, -.66, .42); L /= np.linalg.norm(L); key = np.clip(nx @ L, 0, 1); rimd = np.clip(nx @ V(.82, .42, -.30), 0, 1) ** 1.4; fil = .5 - .5 * nx[:, 1]; hv = L + V(0, 0, 1); hv /= np.linalg.norm(hv); sp = np.clip(nx @ hv, 0, 1) ** 26
    lum = key[:, None] ** .9 * V(1.45, 1.30, 1.08) + fil[:, None] * V(.15, .17, .29) + V(.09, .095, .15) + rimd[:, None] * V(.16, .24, .62)
    col = tx[:, :3] * lum * tx[:, 3:] + (sp * (.10 + 1.3 * gg))[:, None] * V(1, .93, .80); col = col / (1 + .22 * col)
    o = np.zeros((n, n, 4), np.float32); o[disc] = np.concatenate([col * cov[:, None], cov[:, None]], 1); m = int(px * 2.3); return cv2.resize(o, (m, m), interpolation=cv2.INTER_AREA)
def paste(f, im, cx, cy, al=1.):
    n = im.shape[0]; x, y = cx - n / 2, cy - n / 2; ix, iy = math.floor(x), math.floor(y); im = cv2.warpAffine(im, np.float32([[1, 0, x - ix], [0, 1, y - iy]]), (n + 1, n + 1)) * al
    x0, x1, y0, y1 = max(0, ix), min(W, ix + n + 1), max(0, iy), min(H, iy + n + 1)
    if x1 > x0 and y1 > y0: p = im[y0 - iy:y1 - iy, x0 - ix:x1 - ix]; f[y0:y1, x0:x1] = f[y0:y1, x0:x1] * (1 - p[..., 3:]) + p[..., :3]
# (shape, size, x at 3.0 s, y, vx, vy, spin, blur)
DUST = [(1, 60, 985, 760, -52, 30, .9, 1.6), (2, 78, 60, 1010, 74, -16, -.7, 1.0), (1, 26, 250, 720, 34, 14, 1.5, 0), (2, 19, 900, 1180, -26, -18, -1.6, 0), (0, 15, 700, 700, -16, 9, 1.9, 0),
        (2, 32, 150, 1400, 44, -26, 1.2, .8), (1, 13, 380, 1330, 12, -8, 2.0, 0), (0, 22, 850, 1300, -30, -12, -1.3, 0), (1, 11, 960, 960, -10, 7, 1.4, 0), (0, 40, -40, 640, 50, 22, .8, 1.8)]
PEB = (2, 104, 1165, 1500, -92, -34, .55)
def scene_space(t):
    u = t - 3.0; f = S['sp'][0].copy(); q = S['sp'][1]
    for z, amp in ((0, 1.), (1, 1.)):
        g = q[q[:, 3] == z]; v = (13, 34)[z]; x = (g[:, 0] - v * u) % (W + 80) - 40; y = g[:, 1] + .22 * v * u; tw = 1 + .15 * np.sin(g[:, 5] * 3 + t * 2.1)
        splat(f, x, y, g[:, 2] * tw * (1 - .6 * S['capm'][np.clip(y, 0, H - 1).astype(int), np.clip(x, 0, W - 1).astype(int)]), g[:, 4], np.repeat(V(.85, .90, 1)[None], len(g), 0), 6)
    for i, sz, x, y, vx, vy, sp, bl in DUST:
        im = grain(i, sz, (.7 + sp * u, x * .01 + .6 * sp * u, .4 * sp * u)); im = blur(im, bl) if bl else im; paste(f, im, x + vx * u, y + vy * u, .92)
    im = grain(0, 300, (.35 + .42 * u, -.5 + .50 * u, .25 + .16 * u)); X, Y = 540 + 7 * math.sin(u * 1.1), 1035 + 9 * math.sin(u * 1.5 + .5); paste(f, im, X, Y)
    i, sz, x, y, vx, vy, sp = PEB; paste(f, blur(grain(i, sz, (.4 + sp * u, 1 + .5 * u, .3 * u)), .7), x + vx * u, y + vy * u)
    return f
def make_space():
    r = np.random.default_rng(9); X, Y = np.meshgrid((np.arange(W) - 330) / 900., (np.arange(H) - 720) / 1000.); g = np.exp(-(X ** 2 + Y ** 2) * 1.5)[..., None]; n = cv2.resize(fbm(H // 4, W // 4, 110, 15), (W, H), interpolation=cv2.INTER_CUBIC)[..., None]
    f = V(.012, .014, .046) + g * V(.050, .056, .150) * (1 + .22 * n); n = 420; q = np.stack([r.uniform(0, W + 80, n), r.uniform(-30, H, n), .10 + .75 * r.power(.45, n) * r.uniform(.3, 1, n), (r.uniform(0, 1, n) > .75).astype(float), r.uniform(.7, 1.35, n), r.uniform(0, 9, n)], 1); S['sp'] = (f.astype(np.float32), q)
    make_grain(101, True); make_grain(207, False); make_grain(333, True)


# ---------- scene 3: side view of the atmosphere, heights in one linear scale (6 px per km); the curve and the grains are not to scale
ER, EX, EY = 2500., 540., 1490.
def make_earth():
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32); dx, dy = X - EX, Y - (EY + ER); r = np.sqrt(dx * dx + dy * dy); h = r - ER; S['eh'] = h
    sp = V(.012, .015, .052) + np.exp(-np.clip(h, 0, None) / 330)[..., None] * V(.030, .055, .165) + np.exp(-np.clip(h, 0, None) / 95)[..., None] * V(.060, .150, .330) + np.exp(-np.clip(h, 0, None) / 16)[..., None] * V(.16, .30, .42)
    band = np.clip((h - 480) / 26, 0, 1) * np.clip((720 - h) / 26, 0, 1); sp = sp + band[..., None] * V(.040, .026, .022); S['espace'] = sp.astype(np.float32); S['ea'] = np.clip(.5 - h, 0, 1)[..., None]
    th = np.arctan2(dx, -dy); dep = np.sqrt(np.clip(-h, 0, None)) * 34; S['eu'] = (900 + th * ER * 1.0 * (1 + dep * .0002)).astype(np.float32); S['ev'] = dep.astype(np.float32)
    n = fbm(900, 2000, 230, 71, 7); land = np.clip(n * 3 + .3, 0, 1)[..., None]; det = fbm(900, 2000, 40, 72)[..., None]; tex = V(.030, .062, .160) * (1 - land) + V(.070, .092, .130) * (1 + .20 * det) * land
    cl_ = np.clip(fbm(900, 2000, (70, 190), 73, 6) * .55 - .25, 0, 1)[..., None]; tex = tex * (1 - .75 * cl_) + V(.24, .30, .46) * cl_ * .75; r_ = np.random.default_rng(8); li = np.zeros((900, 2000), np.float32); cen = r_.uniform(0, 1, (46, 2)) * (2000, 900)
    for q in cen:
        if land[int(q[1]) % 900, int(q[0]) % 2000, 0] > .6:
            for _ in range(26): z = q + r_.normal(0, 13, 2); cv2.circle(li, (int(z[0]), int(z[1])), 1, float(r_.uniform(.4, 1)), -1)
    li = (blur(li, .8) + 1.2 * blur(li, 7))[..., None] * (1 - cl_); S['etex'] = (tex + li * V(1, .66, .30) * .55).astype(np.float32)
# x where the grain crosses the 120 km line, start time
GRN = [(690, 6.28), (930, 6.84), (560, 7.42), (820, 7.98), (1000, 8.34), (650, 8.62)]
GDIR = np.array([-.60, .80])
def scene_air(t):
    y0 = int(EY) - 2; f = S['espace'].copy(); tex = cv2.remap(S['etex'], S['eu'][y0:] + 10 * (t - 6.2), S['ev'][y0:] + 30, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    d = np.clip(-S['eh'][y0:], 0, None)[..., None]; tex = tex * (.35 + .9 * np.exp(-d / 160)) + np.exp(-d / 26) * V(.10, .22, .36); f[y0:] = f[y0:] * (1 - S['ea'][y0:]) + tex * S['ea'][y0:]
    q = S['sp'][1]; x = (q[:, 0] - 6 * (t - 6.2)) % (W + 80) - 40; y = q[:, 1] * .62; splat(f, x, y, q[:, 2] * .7 * np.clip((1050 - y) / 500, 0, 1) * (1 - .6 * S['capm'][np.clip(y, 0, H - 1).astype(int), np.clip(x, 0, W - 1).astype(int)]), q[:, 4], np.repeat(V(.85, .9, 1)[None], len(q), 0), 6)
    for gx, t0 in GRN:
        u = (t - t0) / 1.42
        if not 0 < u < 1: continue
        gy = EY + ER - math.sqrt((ER + 720) ** 2 - (gx - EX) ** 2); s = lerp(-112, 330, u ** .92); P = np.array([gx, gy]) + GDIR * s; a = ease(u / .14) * ease((1 - u) / .06)
        hot = ease((s + 6) / 90) * ease((1 - u) / .34); meteor_draw(f, *P, *GDIR, max(2.1, min(230, s + 6)), 5.8, hot * .95)
        S['gr'].append((P, a * (1 - .75 * ease((s - 20) / 160)), u))
    return f
def air_ui(c, t):
    for km, h in ((120, 720), (80, 480)):
        r = ER + h; c.set_line_width(2.6); c.set_source_rgba(1, .80, .48, .75); c.set_dash([14, 9]); c.arc(EX, EY + ER, r, -math.pi / 2 - .23, -math.pi / 2 + .23); c.stroke(); c.set_dash([])
        y = EY + ER - math.sqrt(r * r - (180 - EX) ** 2); text(c, f'{km}\u00a0km', 46, 92, y - 34, (255, 205, 122), 1, -1)
    for P, a, u in S['gr']:
        c.save(); c.translate(*P); c.rotate(4 * u); c.scale(8.5, 7.2)
        for i, (x, y) in enumerate(((1, .1), (.5, .85), (-.35, .95), (-1, .25), (-.75, -.7), (.15, -1), (.85, -.6))): (c.line_to if i else c.move_to)(x, y)
        c.close_path(); g = cairo.LinearGradient(-1, -1, 1, 1); g.add_color_stop_rgba(0, .74, .66, .56, a); g.add_color_stop_rgba(1, .30, .26, .25, a); c.set_source(g); c.fill(); c.restore()
    text(c, 'sxema, masshtab shartli', 34, 540, 1586, (222, 230, 250), .95, face='Medium')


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


# ---------- small scene graphics
def timeline(c, t):
    a = ease((t - 13.05) / .2) * ease((16.62 - t) / .15); x0, x1, y = 165, 915, 1560; k = ease((t - 13.45) / 2.15) * .35 + .65 * cl((t - 13.45) / 2.15)
    if a <= 0: return
    c.push_group(); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for w, al in ((13, .20), (9, .25)): c.set_line_width(w); c.set_source_rgba(.01, .015, .06, al); c.move_to(x0, y); c.line_to(x1, y); c.stroke()
    c.set_line_width(4); c.set_source_rgba(.80, .85, 1, .60); c.move_to(x0, y); c.line_to(x1, y); c.stroke()
    for x in (x0, x1): c.set_line_width(4); c.set_source_rgba(.88, .91, 1, .95); c.move_to(x, y - 13); c.line_to(x, y + 13); c.stroke()
    x = lerp(x0, x1, k); c.set_line_width(5); c.set_source_rgba(*AMB, .95); c.move_to(x0, y); c.line_to(x, y); c.stroke(); glow(c, x, y, 46, AMB, .55); c.arc(x, y, 13, 0, 7); c.set_source_rgb(1, .78, .36); c.fill(); c.arc(x - 3, y - 3, 5, 0, 7); c.set_source_rgba(1, .95, .8, .8); c.fill()
    text(c, '04:00', 50, x0, y - 58, anchor=0); text(c, '06:15', 50, x1, y - 58); text(c, 'Toshkent vaqti', 36, 540, y - 56, (222, 230, 250), face='Medium'); c.pop_group_to_source(); c.paint_with_alpha(a)
ARW = [(610, 1310), (612, 1150), (640, 1010), (700, 880)]
def arrow(c, t):
    k = ss(t, 18.15, 18.9); a = ease((19.98 - t) / .2)
    if k <= .01 or a <= 0: return
    P = np.array(ARW, float); B = lambda u: (1 - u) ** 3 * P[0] + 3 * (1 - u) ** 2 * u * P[1] + 3 * (1 - u) * u * u * P[2] + u ** 3 * P[3]; pts = [B(k * i / 40) for i in range(41)]; e = pts[-1]; v = e - pts[-4]; v /= np.hypot(*v) + 1e-6; n = np.array([-v[1], v[0]]); hs = 30 * ease(k / .25)
    c.push_group(); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    for w, col in ((17, (*AMB, .06)), (11, (*AMB, .10)), (5, (1, .76, .34, 1))):
        c.set_line_width(w); c.set_source_rgba(*col); c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; c.stroke()
        c.move_to(*(e - v * hs + n * hs * .66)); c.line_to(*e); c.line_to(*(e - v * hs - n * hs * .66)); c.stroke()
    text(c, 'shimoli-sharq', 44, 655, 1218, (255, 205, 122), ease((t - 18.4) / .3), -1); c.pop_group_to_source(); c.paint_with_alpha(a)


# ---------- assembly
def bg(t, k):
    """float background of scene k"""
    if k == 1: return scene_space(t)
    if k == 2: return scene_air(t)
    dawn = ss(t, 15.5, 16.75) if k == 4 else 0.; lim = 1.; city = 0.; dark = 1.
    if k == 5: city = 1.; lim = lerp(.62, .80, ss(t, 17.0, 18.8))
    if k == 6: lim = lerp(.80, .10, ss(t, 19.95, 20.45)); lim = lerp(lim, 1., ss(t, 20.75, 22.7) if t > 20.45 else 0); dark = lerp(1, .84, ss(t, 19.95, 20.5) * (1 - ss(t, 20.6, 22.6)))
    f = sky(t, k, dark, lim, dawn); meteors(f, t, k); landscape(f, t, k, dawn, city * (1 - ss(t, 18.0, 18.5)) if k == 5 else 0.); return f
def scene_ui(c, t, k):
    if k in (5, 6, 7): figures(c, t, k)
def draw(t):
    t = t % DUR; k = max(i for i in range(8) if t >= SC[i] - 1e-6); S['gr'] = []; mixk = None
    f = bg(t, k)
    for b, fd in ((13.0, .20), (16.6, .20)):                              # soft dissolves into scenes 5 and 6; every other cut is hard
        if abs(t - b) < fd / 2: j = SC.index(b); mixk = (j if k == j - 1 else j - 1); w = ease((t - b) / fd + .5); w = 1 - w if mixk == j - 1 else w; f = f * (1 - w) + bg(t, mixk) * w; mixk = (mixk, w)
    f = f * S['vig']; o = np.empty((H, W, 4), np.uint8); f = f * 255 + S['dith'] + .5; o[..., :3] = np.clip(f, 0, 255)[..., ::-1]; o[..., 3] = 255
    s = cairo.ImageSurface.create_for_data(o, cairo.FORMAT_RGB24, W, H, W * 4); c = cairo.Context(s)
    if mixk and 5 in (k, mixk[0]): c.push_group(); figures(c, t, 5); c.pop_group_to_source(); c.paint_with_alpha(1 - mixk[1] if k == 5 else mixk[1])
    elif k in (5, 6, 7): figures(c, t, k)
    if k == 1: text(c, 'kattalashtirilgan', 38, 540, 1420, (222, 230, 250), 1, face='Medium')
    if k == 2: air_ui(c, t)
    if 9.6 <= t < 13.0: text(c, 'Kvadrantidlar oqimi', 40, 540, 628, (205, 216, 250), ease((13.0 - t) / .15), face='Medium')
    timeline(c, t); arrow(c, t)
    text(c, 'Ajabo', 34, 540, 156, (255, 255, 255), .55)
    a, b = SC[k], SC[k + 1]; al = (1 if k < 4 else ease((t - a) / .12 + .3)) * (1 if k < 3 else ease((b - t) / .12))      # hard cuts swap the caption at once
    if k == 7: al = ease((t - a) / .13 + .15) * ease((25.93 - t) / .13)
    caption(c, k, al)
    sub_badge(c, t, 6.9, 9.1, 7.9, 540, 640, 38); like_badge(c, t, 17.4, 19.2, 18.2, 168, 748, 50); sub_badge(c, t, 23.4, 25.5, None, 540, 664, 46)
    s.flush(); return o


# ---------- audio
def audio():
    import wave, re
    SR = 48000; n = int(SR * DUR); t = np.arange(n) / SR; r = np.random.default_rng(3); dry = np.zeros((2, n)); wet = np.zeros((2, n)); q = lambda f: round(f * DUR) / DUR; m = lambda k: 440 * 2 ** ((k - 69) / 12)
    def env(a, b, fa=1.2, fb=None): fb = fb or fa; u = (t - a + fa / 2) % DUR; L = b - a + fa / 2 + fb / 2; return np.sin(np.clip(u / fa, 0, 1) * np.pi / 2) * np.sin(np.clip((L - u) / fb, 0, 1) * np.pi / 2)
    # pad: one chord per scene; scene 8 and scene 1 share a chord so that the loop point is inside a held sound
    for a, b, ns, g in ((-2.8, 3.0, (38, 50, 57, 62, 66, 69), 1.), (3.0, 6.2, (47, 54, 59, 62), .72), (6.2, 9.6, (43, 50, 59, 62, 66), .95), (9.6, 13.0, (38, 50, 57, 64, 66, 73), 1.18), (13.0, 16.6, (45, 52, 57, 61, 64), .88), (16.6, 20.0, (47, 54, 57, 62, 66), .85), (20.0, 23.2, (43, 50, 57, 59, 66), .92)):
        e = env(a, b)
        if a == 20.0: e = e * (.45 + .55 * np.clip((t - 20.6) / 1.9, 0, 1))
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
        w = np.fft.irfft(F * np.exp(-(np.log(np.maximum(fr, 5) / math.sqrt(lo * hi)) / .45) ** 2), n); w /= w.std(); g = (.004 + .016 * env(16.8, 21.4, 1.8)) * (.62 + .38 * np.sin(TAU * cyc * t / DUR + ph)); dry[0] += w * g * .8; dry[1] += np.roll(w, 900) * g * .8; wet += w * g * .6
    for i, (sc, t0, L, ang, r0, r1, tail, w, br) in enumerate(MET):          # every meteor has its own quiet glide, panned along its flight
        dr = math.cos(math.radians(ang)); f0 = (1500, 1150, 1700, 1350, 1250, 1900, 1450, 1800, 1600, 1400, 1500, 1300, 1700)[i]; put(glide(L + .35, f0, f0 * .52, .22), t0 - .05, 0, .075 * (.45 + .55 * br), 1., .7 * dr)
    for i, (gx, t0) in enumerate(GRN): put(glide(1.4, 520 * 1.09 ** i, 1250 * 1.09 ** i, .30), t0 + .22, .3, .050, 1., -.2)      # rising glides, scene 3
    at = 3.08
    while at < 6.0: put(tap(r.uniform(1500, 3400), r.uniform(90, 160), .5), at, r.uniform(-.7, .7), r.uniform(.03, .075), .5); at += r.uniform(.10, .34)
    for at in np.arange(13.45, 16.3, .72): put(tap(m(45), 17, .02), at, 0, .16, .7); put(tap(m(57), 22, .02), at + .02, 0, .06, .8)
    put(bellk(81, 2.6, .5), 15.6, .4, .045, 1.2); put(click(), 7.9, 0, .15, .3); put(bellk(85, .5, .3), 18.2, -.5, .09, .6)
    for i, (k, at) in enumerate(((78, 20.35), (81, 20.95), (74, 21.4), (85, 21.8), (83, 22.15), (86, 22.5), (90, 22.75))): put(bellk(k, 2.4, .5), at, (-.5, .4, -.2, .6, -.6, .2, .5)[i], .042, 1.2)
    for k, at in ((74, 23.4), (78, 24.2), (81, 25.0)): put(bellk(k, 3, .4), at, 0, .04, 1.1)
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
def setup(): make_sky(); make_hills(); make_space(); make_earth()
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
        run = [subprocess.Popen([sys.executable, os.path.abspath(__file__), 'part', str(k)]) for k in (0, 1)]; assert all([p.wait() == 0 for p in run])
        open(D + 'segs.txt', 'w').write(''.join(f"file '{D}seg{j:02d}.mkv'\n" for j in range(len(range(0, N, 30)))))
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', D + 'segs.txt', '-i', D + 'audio.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', '14', '-aq-mode', '3', '-maxrate', '10M', '-bufsize', '14M', '-g', '60', '-pix_fmt', 'yuv420p', *COL, '-r', str(FPS), '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', '26', '-movflags', '+faststart', OUT], check=True); print('DONE', round(time.time() - T0), flush=True)
