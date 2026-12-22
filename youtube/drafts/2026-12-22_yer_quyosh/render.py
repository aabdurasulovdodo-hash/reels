# -*- coding: utf-8 -*-
"""Ajabo Short: Yer-Quyosh.  usage: render.py still T [T..] | video | audio"""
import sys, os, math, subprocess
import numpy as np, cairo
from PIL import Image, ImageDraw, ImageFont, ImageFilter, features
from scipy.ndimage import gaussian_filter, map_coordinates

W, H, FPS, DUR = 1080, 1920, 30, 33.0
N = int(FPS * DUR)
D = '/home/claude/yt/'
FONT = '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
AMB = (1.0, .70, .24)
ICE = (.50, .78, 1.0)
TILT = math.radians(23.5)
rng = np.random.default_rng(7)

ROT = 3.66
SC = [0, 3.0, 5.6, 9.2, 12.4, 15.8, 19.2, 22.8, 26.2, 29.4, 33.0]
CAPS = [
    "Qishda Yer|Quyoshga|*eng yaqin* keladi",
    "Unda nega|qishda *sovuq*?",
    "2027-yil|3-yanvar:|*147,1 mln km*",
    "5-iyul:|*152,1 mln km*",
    "Farq atigi *3%*.|Sabab masofa emas",
    "Sabab: Yer o‘qi|*23,5°* og‘gan",
    "Yanvarda Shimoliy|yarimshar Quyoshdan|*nariga* og‘adi",
    "Nurlar *qiya*|tushadi, kunlar|qisqa bo‘ladi",
    "Janubiy yarimsharda|esa ayni payt|*yoz*",
    "Sizningcha, buni|*ko‘pchilik*|biladimi?",
]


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
KEEP, STATIC = [], [True]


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
    n = fbm(SUNS // 2, SUNS // 2, 14, 11); n = np.asarray(Image.fromarray(n.astype(np.float32)).resize((SUNS, SUNS), Image.BICUBIC))
    mu = np.sqrt(np.clip(1 - r * r, 0, 1))
    disc = np.array([1., .60, .16]) + (np.array([1., .95, .72]) - np.array([1., .60, .16])) * (mu ** .6)[..., None]
    disc = disc * (1 + .035 * n * mu)[..., None]
    m = np.clip((1 - r) * SUNR + .5, 0, 1)
    hc = np.array([1., .56, .16]) + np.array([0, .22, .22]) * np.exp(-e * 4)[..., None]
    halo = halo + rng.uniform(-.003, .003, halo.shape) * (halo > .01)
    A = m + (1 - m) * np.clip(halo, 0, 1)
    rgb = (disc * m[..., None] + hc * ((1 - m) * halo)[..., None]) / np.maximum(A, 1e-4)[..., None]
    return surf_from(rgb, A)


# ---------- Earth texture (stylised continents)
LAND = [
 [(-165,65),(-155,71),(-125,70),(-95,72),(-80,68),(-95,60),(-82,54),(-78,62),(-62,58),(-56,52),(-66,45),(-75,38),(-81,30),(-81,25),(-84,30),(-97,28),(-97,20),(-88,21),(-84,10),(-78,8),(-95,16),(-106,22),(-113,31),(-122,37),(-124,47),(-135,58),(-152,59),(-162,56)],
 [(-78,8),(-62,10),(-50,1),(-35,-6),(-39,-16),(-48,-27),(-58,-38),(-66,-46),(-69,-54),(-74,-50),(-72,-30),(-71,-18),(-81,-5)],
 [(-55,60),(-45,60),(-22,70),(-20,81),(-60,82),(-70,77),(-53,68)],
 [(-17,15),(-16,24),(-6,35),(10,37),(20,31),(33,31),(37,20),(43,11),(51,11),(40,-4),(40,-16),(33,-26),(26,-34),(18,-34),(12,-17),(13,-6),(9,4),(-5,5),(-13,9)],
 [(-9,37),(-9,43),(-2,44),(-4,48),(4,52),(9,57),(13,54),(22,56),(24,60),(20,64),(15,57),(7,58),(6,62),(16,69),(28,71),(45,67),(70,72),(100,77),(115,73),(140,73),(170,69),(180,68),(178,63),(163,59),(157,52),(155,60),(140,58),(137,53),(140,46),(129,42),(128,35),(123,39),(118,38),(122,30),(116,23),(108,20),(109,12),(103,10),(103,2),(98,10),(94,18),(88,22),(80,15),(77,8),(73,18),(66,25),(57,26),(50,30),(56,25),(59,22),(45,13),(42,16),(35,28),(36,36),(27,37),(26,41),(22,37),(18,41),(13,45),(16,39),(10,44),(3,42),(0,38),(-5,36)],
 [(114,-22),(122,-18),(131,-12),(137,-12),(136,-16),(142,-11),(146,-19),(153,-26),(150,-37),(143,-39),(131,-32),(116,-35)],
 [(-5,50),(1,52),(-3,58),(-6,56)], [(131,32),(140,35),(142,43),(138,38)], [(44,-24),(49,-15),(47,-25)],
 [(109,1),(117,6),(117,-3),(111,-3)], [(96,5),(105,-5),(101,-2)], [(131,-1),(141,-3),(150,-10),(139,-8)], [(173,-35),(178,-38),(168,-46),(171,-41)],
]
TW, TH = 2048, 1024
def make_tex():
    im = Image.new('L', (TW, TH), 0); d = ImageDraw.Draw(im)
    for p in LAND: d.polygon([((x + 180) / 360 * TW, (90 - y) / 180 * TH) for x, y in p], fill=255)
    m = gaussian_filter(np.asarray(im).astype(float) / 255, 5, mode=('nearest', 'wrap'))
    n = fbm(TH, TW, 24, 21)
    m = m + .085 * n
    land = np.clip((m - .47) / .06, 0, 1)
    lat = np.repeat(np.linspace(90, -90, TH)[:, None], TW, 1); al = np.abs(lat)
    n2 = fbm(TH, TW, 40, 5)
    green = np.array([.20, .50, .27]); tan = np.array([.78, .62, .36]); bor = np.array([.22, .42, .30]); snow = np.array([.90, .95, 1.])
    des = np.clip(1 - np.abs(al - 23) / 13 + .25 * n2, 0, 1)[..., None] * .85
    col = green * (1 - des) + tan * des
    b = np.clip((al - 42) / 12 + .2 * n2, 0, 1)[..., None]; col = col * (1 - b) + bor * b
    s = np.clip((lat - 60) / 9 + .35 * n2, 0, 1)[..., None]; col = col * (1 - s) + snow * s
    col *= (1 + .07 * n)[..., None]
    shelf = np.clip(m * 1.7, 0, 1)[..., None]
    ocean = np.array([.035, .17, .42]) * (1 - shelf) + np.array([.07, .40, .62]) * shelf
    out = ocean * (1 - land[..., None]) + col * land[..., None]
    ice = np.clip((-lat - 70 + 3 * n2) / 2, 0, 1) + np.clip((lat - 80 + 2.5 * n2) / 2, 0, 1)
    ice = np.clip(ice, 0, 1)[..., None]; out = out * (1 - ice) + snow * ice
    r = np.random.default_rng(9)
    cn = gaussian_filter(r.standard_normal((TH, TW)), (7, 26), mode=('nearest', 'wrap')); cn /= cn.std()
    cn = cn + .5 * fbm(TH, TW, 12, 33)
    cloud = np.clip((cn - .95) / 1.3, 0, 1) * .8
    return np.dstack([out, cloud]).astype(np.float32)


def earth(c, cx, cy, R, pitch, tilt, rot, light, al=1., tn=0., ts=0.):
    """light: view-space (x right, y up, z to viewer), unit vector towards Sun"""
    if al <= .003: return
    M = int(R * 1.42) + 3; x0, y0 = math.floor(cx) - M, math.floor(cy) - M; S = 2 * M
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    X = (xx + .5 + x0 - cx) / R; Y = -(yy + .5 + y0 - cy) / R
    r = np.hypot(X, Y)
    rgb = np.zeros((S, S, 3), np.float32); A = np.zeros((S, S), np.float32)
    # outer glow, stronger towards the Sun
    e = np.maximum(r - 1, 0); dirl = (X * light[0] + Y * light[1]) / np.maximum(r, 1e-3)
    glow = np.exp(-e * 13) * (.16 + .62 * np.clip(dirl * .75 + .35, 0, 1)) * np.clip((1.4 - r) / .2, 0, 1)
    gcol = np.array([.36, .68, 1.], np.float32)
    ins = np.nonzero(r < 1 + 1.5 / R)
    x, y = X[ins], Y[ins]; rr = r[ins]
    k = np.where(rr > .9995, .9995 / rr, 1); x = x * k; y = y * k
    z = np.sqrt(np.maximum(1 - x * x - y * y, 0))
    sp, cp = math.sin(pitch), math.cos(pitch)
    # basis of the tilted globe, world -> view
    def view(v): return (v[0], v[1] * cp - v[2] * sp, v[1] * sp + v[2] * cp)
    Nn = view((math.sin(tilt), math.cos(tilt), 0)); E1 = view((math.cos(tilt), -math.sin(tilt), 0)); E2 = view((0, 0, -1))
    nl = x * Nn[0] + y * Nn[1] + z * Nn[2]
    a1 = x * E1[0] + y * E1[1] + z * E1[2]; a2 = x * E2[0] + y * E2[1] + z * E2[2]
    lat = np.arcsin(np.clip(nl, -1, 1)); lon = np.arctan2(a2, a1) - rot
    u = (lon / (2 * math.pi) + .5) % 1 * TW - .5; v = np.clip((.5 - lat / math.pi) * TH - .5, 0, TH - 1)
    uc = ((lon - .15 * math.sin(rot)) / (2 * math.pi) + .5) % 1 * TW - .5
    co = np.array([v, u]); T = [map_coordinates(TEX[..., i], co, order=1, mode='grid-wrap') for i in range(3)]
    cl_ = map_coordinates(TEX[..., 3], np.array([v, uc]), order=1, mode='grid-wrap')
    base = np.stack(T, 1); water = (base[:, 2] > base[:, 0] * 2.2)
    base = base * (1 - cl_[:, None]) + .95 * cl_[:, None]
    nd = x * light[0] + y * light[1] + z * light[2]
    day = np.clip((nd + .07) / .22, 0, 1); day = day * day * (3 - 2 * day)
    lit = day * (.42 + .80 * np.clip(nd, 0, 1) ** .7)
    warm = np.clip(1 - np.abs(nd - .05) / .16, 0, 1)[:, None] * np.array([.20, .07, .0]) * .6
    col = base * lit[:, None] * np.array([1.05, 1.0, .95]) + warm * day[:, None]
    col += (base * .055 + np.array([.012, .024, .065])) * (1 - day)[:, None]
    hv = np.array([light[0], light[1], light[2] + 1]); hv /= np.linalg.norm(hv)
    spec = np.clip(x * hv[0] + y * hv[1] + z * hv[2], 0, 1) ** 90 * water * day * .22
    col += spec[:, None] * np.array([1., .92, .75])
    fr = (1 - z) ** 2.6
    col += fr[:, None] * gcol * (.13 + .95 * np.clip(nd + .25, 0, 1))[:, None]
    if tn > 0:
        w = np.clip(nl / .03 + .5, 0, 1) * tn
        col += w[:, None] * np.array([.02, .13, .30]) * (.75 + .5 * fr)[:, None]
    if ts > 0:
        w = np.clip(-nl / .03 + .5, 0, 1) * ts
        col = col * (1 + w[:, None] * np.array([.25, -.08, -.30]))
        col += w[:, None] * np.array([.40, .15, .0]) * (.20 + .62 * day)[:, None]
    m = np.clip((1 - rr) * R + .5, 0, 1)
    A[...] = glow; rgb[...] = gcol
    ga = glow[ins] * (1 - m); Aa = m + ga
    rgb[ins] = (np.clip(col, 0, 1) * m[:, None] + gcol * ga[:, None]) / np.maximum(Aa, 1e-4)[:, None]; A[ins] = Aa
    s = surf_from(rgb, A); s.flush()
    c.set_source_surface(s, x0, y0); c.paint_with_alpha(al)
    c.set_source_rgb(0, 0, 0)


def nvec(pitch, tilt):
    return (math.sin(tilt), math.cos(tilt) * math.cos(pitch), math.cos(tilt) * math.sin(pitch))


def axis_stub(c, cx, cy, R, pitch, tilt, front, L=1.34, al=1.):
    if al <= .003: return
    n = nvec(pitch, tilt)
    for sgn in (1, -1):
        if (sgn * n[2] >= -1e-6) != front and not (abs(n[2]) < 1e-6): continue
        x1, y1 = cx + sgn * n[0] * R * .985, cy - sgn * n[1] * R * .985
        x2, y2 = cx + sgn * n[0] * R * L, cy - sgn * n[1] * R * L
        c.set_line_cap(cairo.LINE_CAP_ROUND); w = max(4, R * .035)
        c.set_source_rgba(1, .72, .28, .22 * al); c.set_line_width(w * 2.8); c.move_to(x1, y1); c.line_to(x2, y2); c.stroke()
        c.set_source_rgba(1, .84, .52, al); c.set_line_width(w); c.move_to(x1, y1); c.line_to(x2, y2); c.stroke()


def equator(c, cx, cy, R, pitch, tilt, al, prog=1.):
    sp, cp = math.sin(pitch), math.cos(pitch); pts = []
    for i in range(61):
        a = math.pi * i / 60 + math.pi  # front half
        e1 = (math.cos(tilt), -math.sin(tilt), 0); e2 = (0, 0, -1)
        v = [e1[k] * math.cos(a) + e2[k] * math.sin(a) for k in range(3)]
        pts.append((cx + R * v[0], cy - R * (v[1] * cp - v[2] * sp)))
    c.set_line_width(4); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgba(1, 1, 1, .7 * al)
    k = max(2, int(61 * prog)); c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:k]]; c.stroke()


def half_outline(c, cx, cy, R, tilt, north, col, al, prog=1.):
    if al <= .003: return
    r = R * 1.045; mid = tilt - math.pi / 2 + (0 if north else math.pi); h = math.pi / 2 * prog
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for w, a in ((26, .14), (15, .25), (7, 1.)):
        c.set_line_width(w); c.set_source_rgba(*col, a * al); c.arc(cx, cy, r, mid - h, mid + h); c.stroke()


def sun(c, x, y, r, t, al=1.):
    if al <= .003: return
    pul = 1 + .018 * math.sin(2 * math.pi * 11 * t / DUR)
    # soft turning corona rays
    c.save(); c.translate(x, y); c.rotate(2 * math.pi * t / DUR)
    c.scale(r, r)
    for i in range(12):
        c.save(); c.rotate(i * math.pi / 6)
        L = 1.75 + .22 * math.sin(2 * math.pi * (7 * t / DUR + i * .37))
        g = cairo.LinearGradient(1, 0, L, 0); g.add_color_stop_rgba(0, 1, .75, .35, .34 * al); g.add_color_stop_rgba(1, 1, .6, .2, 0)
        c.set_source(g); c.move_to(.95, -.13); c.line_to(L, 0); c.line_to(.95, .13); c.close_path(); c.fill(); c.restore()
    c.restore()
    c.save(); c.translate(x, y); s = r / SUNR * pul; c.scale(s, s)
    c.set_source_surface(SUN, -SUNS / 2, -SUNS / 2); c.paint_with_alpha(al); c.restore()


# ---------- snow & frost
FL = [(rng.uniform(0, W), rng.uniform(0, H + 80), int(rng.integers(3, 9)), rng.uniform(2.2, 6.5), rng.uniform(.3, .85), rng.uniform(0, 6.28), int(rng.integers(4, 9))) for _ in range(95)]
def snow(c, t, al):
    if al <= .003: return
    p = t / DUR
    for x, y, k, r, a, ph, wv in FL:
        k2 = k + int(r)  # nearer flakes fall faster, whole wraps per loop
        yy = (y + k2 * p * (H + 80)) % (H + 80) - 40; xx = (x + 26 * math.sin(2 * math.pi * wv * p + ph)) % W
        g = cairo.RadialGradient(xx, yy, 0, xx, yy, r * 1.5)
        g.add_color_stop_rgba(0, 1, 1, 1, a * al); g.add_color_stop_rgba(.45, .95, .98, 1, a * .75 * al); g.add_color_stop_rgba(1, .8, .9, 1, 0)
        c.set_source(g); c.arc(xx, yy, r * 1.5, 0, 7); c.fill()


def make_frost():
    r = np.random.default_rng(4); seg = []
    def grow(x, y, a, L, t0, dep):
        n = max(3, int(L / 16)); st = L / n
        for i in range(n):
            a2 = a + r.normal(0, .035); x2, y2 = x + st * math.cos(a2), y + st * math.sin(a2); t1 = t0 + st / 420
            if not (70 < x2 < 1010 and 215 < y2 < 1600): seg.append((x, y, x2, y2, t0, t1, dep))
            elif dep == 0 : return
            if dep < 2 and i > 0 and i % (2 if dep == 0 else 2) == 0:
                for s in (1, -1): grow(x2, y2, a + s * math.pi / 3, L * (1 - i / n) * .42 * r.uniform(.7, 1.1), t1, dep + 1)
            x, y, t0 = x2, y2, t1
    for cx, cy, b in ((0, 0, 45), (W, 0, 135), (0, H, -45), (W, H, -135)):
        for da, L in ((-41, 520), (-24, 300), (0, 270), (24, 300), (41, 520)):
            grow(cx, cy, math.radians(b + da), L * r.uniform(.85, 1.1), 0, 0)
    return seg
def frost(c, tt, al):
    if al <= .003: return
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for x, y, x2, y2, t0, t1, d in FROST:
        if tt <= t0: continue
        k = cl((tt - t0) / (t1 - t0)); c.set_line_width((3.6, 2.4, 1.5)[d]); c.set_source_rgba(.80, .93, 1, (.85, .65, .5)[d] * al)
        c.move_to(x, y); c.line_to(lerp(x, x2, k), lerp(y, y2, k)); c.stroke()


# ---------- scene 8: winter landscape
HOR = 1200
def make_land():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    def hill(f, top, bot, y0):
        c.move_to(0, H); [c.line_to(x, f(x)) for x in range(0, W + 9, 8)]; c.line_to(W, H); c.close_path()
        g = cairo.LinearGradient(0, y0, 0, H); g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(1, *bot); c.set_source(g); c.fill()
    r = np.random.default_rng(12)
    hill(lambda x: HOR - 26 - 26 * math.sin(x / 170 + .6) - 10 * math.sin(x / 61), (.30, .40, .62), (.2, .28, .5), HOR - 60)
    def fir(x, y, h):
        for i in range(4):
            yy = y - h * (.12 + .21 * i); ww = h * (.30 - .062 * i)
            c.move_to(x - ww, yy); c.line_to(x, yy - h * .34); c.line_to(x + ww, yy); c.close_path(); c.set_source_rgb(.10, .20, .33); c.fill()
            c.move_to(x - ww * .55, yy - h * .145); c.line_to(x, yy - h * .34); c.line_to(x + ww * .55, yy - h * .145)
            c.curve_to(x + ww * .2, yy - h * .10, x - ww * .2, yy - h * .17, x - ww * .55, yy - h * .145); c.set_source_rgb(.78, .87, .97); c.fill()
        c.rectangle(x - h * .025, y - h * .13, h * .05, h * .14); c.set_source_rgb(.16, .14, .2); c.fill()
    hill(lambda x: HOR + 12 + 8 * math.sin(x / 210 + 2), (.62, .72, .90), (.26, .36, .60), HOR)
    for x, h in ((812, 150), (872, 205), (925, 160), (985, 230), (1045, 180)): fir(x, HOR + 26 + (x % 7) * 3, h)
    for _ in range(420):
        x, y = r.uniform(0, W), r.uniform(HOR + 45, H); c.set_source_rgba(1, 1, 1, r.uniform(.12, .5)); c.arc(x, y, r.uniform(.8, 2.2), 0, 7); c.fill()
    return s


def scene8(c, t):
    u = cl((t - 22.6) / 3.8); p = lerp(.04, .96, u)
    # low arc of the winter Sun: sunrise .. sunset
    X0, X1, PK = 100, 470, 165
    sx = lerp(X0, X1, p); h = math.sin(math.pi * p); sy = HOR + 20 - PK * h
    day = ss(h, .0, .75)
    c.set_source_surface(DUSK, 0, 0); c.paint(); c.set_source_surface(DAY, 0, 0); c.paint_with_alpha(day)
    c.set_dash([4, 16]); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(5); c.set_source_rgba(1, .85, .55, .75)
    for i in range(61):
        q = i / 60; f = c.move_to if i == 0 else c.line_to; f(lerp(X0, X1, q), HOR + 20 - PK * math.sin(math.pi * q))
    c.stroke(); c.set_dash([])
    sun(c, sx, sy, 58, t)
    c.set_source_surface(LANDS, 0, 0); c.paint()
    c.set_source_rgba(.03, .06, .20, .42 * (1 - day)); c.rectangle(0, HOR - 70, W, H - HOR + 70)
    c.save(); c.clip(); c.paint(); c.restore()
    # slanted beam -> wide pale patch.  patch length = beam width / sin(elevation)
    px, py = 715, HOR + 125; el = math.atan2(py - sy, px - sx); bw = 116
    L = min(bw / math.sin(el), 420) / 2; a = ss(h, .30, .75)
    if a > .003:
        nx, ny = -math.sin(el) * bw / 2, math.cos(el) * bw / 2  # perpendicular
        g = cairo.LinearGradient(sx, sy, px, py)
        g.add_color_stop_rgba(0, 1, .82, .45, .0); g.add_color_stop_rgba(.16, 1, .82, .45, .50 * a); g.add_color_stop_rgba(1, 1, .92, .72, .30 * a)
        c.set_source(g); c.move_to(sx - nx, sy - ny); c.line_to(px + L, py); c.line_to(px - L, py); c.line_to(sx + nx, sy + ny); c.close_path(); c.fill()
        c.save(); c.translate(px, py); c.scale(L * 1.08, 40)
        g = cairo.RadialGradient(0, 0, 0, 0, 0, 1); g.add_color_stop_rgba(0, 1, .95, .78, .85 * a); g.add_color_stop_rgba(.75, 1, .92, .70, .6 * a); g.add_color_stop_rgba(1, 1, .9, .65, .0)
        c.set_source(g); c.arc(0, 0, 1, 0, 7); c.fill(); c.restore()
        # moving light pulses along the beam
        for j in range(4):
            q = (j / 4 + t * .55) % 1; aa = a * math.sin(math.pi * q) * .55
            bx, by = lerp(sx, px, .15 + .82 * q), lerp(sy, py, .15 + .82 * q); f = .15 + .82 * q
            ax, ay = lerp(sx - nx, px + L, f), lerp(sy - ny, py, f); ex, ey = lerp(sx + nx, px - L, f), lerp(sy + ny, py, f)
            c.set_line_width(4); c.set_source_rgba(1, .97, .85, aa); c.move_to(lerp(ax, ex, .12), lerp(ay, ey, .12)); c.line_to(lerp(ax, ex, .88), lerp(ay, ey, .88)); c.stroke()


# ---------- scene 5: bars
def rrect(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2); c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
def scene5(c, t):
    K = 800 / 152.1; x0 = 110; hh = 120
    c.set_source_rgba(1, 1, 1, .55); c.set_line_width(4); c.move_to(x0 - 2, 795); c.line_to(x0 - 2, lerp(795, 1295, ss(t, 12.4, 12.9))); c.stroke()
    text(c, '0', 38, x0 - 2, 1335, (190, 205, 235), ss(t, 12.6, 13))
    for val, y, lab, t0, c1, c2 in ((147.1, 870, '3-yanvar', 12.55, (1., .52, .16), (1., .74, .30)), (152.1, 1120, '5-iyul', 12.95, (.22, .45, .92), (.42, .72, 1.))):
        k = ss(t, t0, t0 + 1.1); w = val * K * k
        if w > 1:
            g = cairo.LinearGradient(x0, 0, x0 + 800, 0); g.add_color_stop_rgb(0, *c1); g.add_color_stop_rgb(1, *c2)
            c.set_source(g); c.rectangle(x0, y, w, hh); c.fill()
            g = cairo.LinearGradient(0, y, 0, y + hh); g.add_color_stop_rgba(0, 1, 1, 1, .20); g.add_color_stop_rgba(.5, 1, 1, 1, 0); c.set_source(g); c.rectangle(x0, y, w, hh); c.fill()
        a = ss(t, t0, t0 + .4)
        num = ('%.1f' % (val * k)).replace('.', ',') + ' mln km'
        st = text_w(lab, 44); text(c, lab, 44, x0 + 16 + st / 2, y - 36, (205, 218, 245), a)
        bigtext(c, num, 44, x0 + 147.1 * K - 22, y - 36, a)
    # the true difference, glowing
    e = ss(t, 14.0, 14.5); xa, xb = x0 + 147.1 * K, x0 + 800
    if e > 0:
        pu = .75 + .25 * math.sin((t - 14) * 5)
        for g_, al in ((34, .10), (22, .16), (11, .30)):
            c.set_source_rgba(1, .72, .25, al * e * pu); rrect(c, xa - g_, 1120 - g_, xb - xa + 2 * g_, hh + 2 * g_, g_); c.fill()
        c.set_source_rgba(1, .86, .45, e); c.rectangle(xa, 1120, xb - xa, hh); c.fill()
        c.set_dash([8, 10]); c.set_line_width(3); c.set_source_rgba(1, .85, .5, .8 * e); c.move_to(xa, 995); c.line_to(xa, 1115); c.stroke(); c.set_dash([])


_f = {}
def text_w(s, size):
    f = _f.setdefault(size, ImageFont.truetype(FONT, size)); return f.getlength(s)
def bigtext(c, s, size, xr, y, al, col=(255, 255, 255)):  # right aligned, fixed-width digits so counters do not jitter
    x = xr; dw = max(text_w(d, size) for d in '0123456789')
    head = s.split(' ')[0]; tail = s[len(head):].strip()
    if tail: w = text_w(tail, size); text(c, tail, size, x - w / 2, y, col, al); x -= w + size * .28
    for ch in reversed(head):
        w = dw if ch in '023456789' else text_w(ch, size); text(c, ch, size, x - w / 2, y, col, al, shadow=False); x -= w


# ---------- space scenes: one continuous world state
CXS, OCY, OA, ECC = 515, 1075, 320, (152.1 - 147.1) / (152.1 + 147.1)
def space(c, t):
    A = 1 - ss(t, 12.2, 12.6) if t < 14 else (ss(t, 15.78, 16.25) if t < 20 else 1)
    if 22.95 < t < 26.05 or (12.6 <= t <= 15.6): return
    rot = 2 * math.pi * 2 * t / DUR + ROT
    # sun
    if t < 14:
        k = ss(t, 5.35, 6.35)
        sx, sy, sr = lerp(210, CXS, k), lerp(1100, OCY, k), lerp(125, 58, k)
        ex0 = lerp(775, 712, ss(t, 0, 5.2))
        th = math.pi * ss(t, 9.2, 11.1)
        ox = CXS - OA * ECC + OA * math.cos(th); oy = OCY - OA * math.sqrt(1 - ECC ** 2) * math.sin(th)
        ex, ey, R = lerp(ex0, ox, k), lerp(1100, oy, k), lerp(150, 46, k)
        pitch = math.radians(lerp(8, 90, k)); tilt = TILT; sa = 1
    else:
        k7 = ss(t, 19.0, 20.0); k10 = ss(t, 29.4, 32.4)
        ent = ss(t, 15.6, 16.5)
        ex = lerp(lerp(490, 722, k7), 775, k10); ey = lerp(lerp(1130 + 60 * (1 - ent), 1090, k7), 1100, k10)
        R = lerp(lerp(262 * (.88 + .12 * ent), 172, k7), 150, k10)
        sx = lerp(lerp(-330, 205, k7), 210, k10); sy = lerp(1090, 1100, k10); sr = lerp(110, 125, k10); sa = 1
        pitch = math.radians(8 * k7); tilt = TILT * ss(t, 16.5, 17.7)
        k = 0
    dx, dy = sx - ex, -(sy - ey)
    d = math.hypot(dx, dy) or 1
    lt = np.array([dx / d, dy / d, .16]); lt /= np.linalg.norm(lt)
    c.push_group() if A < 1 else None
    # orbit
    kO = ss(t, 6.0, 6.9) if t < 14 else 0
    if kO > 0:
        ox = CXS - OA * ECC
        c.set_line_width(4); c.set_source_rgba(.62, .76, 1, .55); c.save(); c.translate(ox, OCY); c.scale(1, math.sqrt(1 - ECC ** 2) * math.sin(pitch))
        c.arc_negative(0, 0, OA, 0, -2 * math.pi * kO); c.restore(); c.stroke()
        # January line, stays as a ghost
        jx = CXS + OA * (1 - ECC); q = ss(t, 6.7, 7.7)
        if t > 9.2:
            c.set_line_width(5); c.set_dash([10, 12]); c.set_source_rgba(1, .72, .28, .55 * ss(t, 9.2, 9.8)); c.move_to(sx, sy); c.line_to(jx, sy); c.stroke(); c.set_dash([])
            c.set_source_rgba(.62, .76, 1, .8 * ss(t, 9.5, 10)); c.arc(jx, sy, 9, 0, 7); c.fill()
        if q > 0:
            for w, a in ((20, .16), (7, 1)):
                c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(w); c.set_source_rgba(1, .74, .30, a); c.move_to(sx, sy); c.line_to(lerp(sx, ex, q), lerp(sy, ey, q)); c.stroke()
    # sunlight streaks (scenes 7, 9)
    kr = 0
    if t > 18: kr = ss(t, 19.9, 20.6) * (1 - ss(t, 29.3, 29.9))
    if kr > 0:
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        for j in range(7):
            o = (j - 3) / 3 * .86; y1 = ey - o * R; xs = sx + sr * 1.25; xe = ex - R * math.sqrt(1 - o * o) - 12
            for m in range(3):
                q = (m / 3 + t * .42 + j * .137) % 1; x = lerp(xs, xe - 46, q); a = math.sin(math.pi * q) * .85 * kr
                c.set_line_width(5); c.set_source_rgba(1, .80, .42, a); yy = lerp(sy + (y1 - sy) * .55, y1, q); c.move_to(x, yy); c.line_to(x + 46, lerp(sy + (y1 - sy) * .55, y1, min(1, q + .15))); c.stroke()
    sun(c, sx, sy, sr, t, sa)
    aL = 1.34 if t < 14 else lerp(1.40, 1.34, ss(t, 19, 20)); aL = lerp(aL, 2.0, ss(t, 5.35, 6.35)) if t < 14 else aL
    axis_stub(c, ex, ey, R, pitch, tilt, False, aL)
    tn = ss(t, 20.2, 20.9) * (1 - ss(t, 24, 25)) if t > 19 else 0
    s9 = ss(t, 26.4, 27.2) * (1 - ss(t, 29.4, 30.0)) if t > 25 else 0
    earth(c, ex, ey, R, pitch, tilt, rot, lt, 1, tn, s9)
    axis_stub(c, ex, ey, R, pitch, tilt, True, aL)
    if tn > 0: equator(c, ex, ey, R, pitch, tilt, tn, ss(t, 20.0, 20.8)); half_outline(c, ex, ey, R, tilt, True, ICE, tn, ss(t, 20.2, 21.2))
    if s9 > 0: equator(c, ex, ey, R, pitch, tilt, s9); half_outline(c, ex, ey, R, tilt, False, AMB, s9, ss(t, 26.4, 27.3))
    # scene 6 : vertical and the angle
    if 15.6 < t < 19.8:
        a = ss(t, 16.1, 16.5) * (1 - ss(t, 18.95, 19.3))
        if a > 0:
            c.set_dash([14, 16]); c.set_line_width(5); c.set_source_rgba(.85, .91, 1, .85 * a); c.move_to(ex, ey - R * 1.46); c.line_to(ex, ey + R * 1.40); c.stroke(); c.set_dash([])
            rr = R * 1.24
            if tilt > .01:
                c.set_source_rgba(1, .72, .28, .20 * a); c.move_to(ex, ey); c.arc(ex, ey, rr, -math.pi / 2, -math.pi / 2 + tilt); c.close_path(); c.fill()
                c.set_line_width(8); c.set_source_rgba(1, .74, .30, a); c.arc(ex, ey, rr, -math.pi / 2, -math.pi / 2 + tilt); c.stroke()
            num = ('%.1f' % math.degrees(tilt)).replace('.', ',') + '°'
            bigtext(c, num, 72, ex + 390, ey - R * 1.23, a * ss(t, 16.5, 16.8), (255, 190, 80))
    # counters of scenes 3/4 inside the orbit
    if 6.5 < t < 12.7:
        if t < 9.2: v = 147.1 * ss(t, 6.7, 8.0)
        else: v = 149.6 * (1 - ECC * math.cos(th))
        a = ss(t, 6.6, 7.0); s = ('%.1f' % v).replace('.', ',') + ' mln km'
        bigtext(c, s, 56, CXS + 196, OCY + 135, a, (255, 196, 92))
        text(c, '3-yanvar', 40, CXS, OCY + 200, (205, 218, 245), a * (1 - ss(t, 9.2, 9.7)))
        text(c, '5-iyul', 40, CXS, OCY + 200, (205, 218, 245), ss(t, 10.6, 11.1))
    if A < 1: c.pop_group_to_source(); c.paint_with_alpha(A)


def frame(t, c):
    # background
    c.set_source_surface(BG, 0, 0); c.paint()
    cool = win(t, 3.0, 5.7, .9)
    if cool > .003: c.set_source_surface(BGC, 0, 0); c.paint_with_alpha(cool)
    p = 2 * math.pi * t / DUR
    for s, amp in zip(STARS, (12, 28, 52)):
        c.set_source_surface(s, -60 + amp * math.sin(p), -60 + amp * .6 * math.cos(p)); c.paint_with_alpha(.85)
    space(c, t)
    a5 = win(t, 12.4, 15.8)
    if a5 > .003: c.push_group(); scene5(c, t); c.pop_group_to_source(); c.paint_with_alpha(a5)
    a8 = win(t, 22.8, 26.2, .5)
    if a8 > .003: c.push_group(); scene8(c, t); c.pop_group_to_source(); c.paint_with_alpha(a8)
    if cool > .003:  # cold wash over graphics
        c.set_source_rgba(.20, .45, .85, .10 * cool); c.paint()
    snow(c, t, 1 - ss(t, 5.4, 6.3) if t < 10 else .85 * a8 if t < 28 else ss(t, 29.4, 30.6))
    frost(c, (t - 3.0), 1 - ss(t, 5.4, 6.0))
    la = max(win(t, 6.0, 12.4), win(t, 19.8, 22.8), win(t, 26.2, 29.4))
    text(c, 'masshtab shartli', 34, CXS, 1475, (178, 196, 232), la)
    text(c, 'Ajabo', 34, W / 2, 158, (225, 232, 250), .62)
    for i in range(10):
        a, b = SC[i], SC[i + 1]
        if a <= t < b + 1e-6:
            al = (1 if i == 0 else cl((t - a + 1 / 30) / .15)) * (1 if i == 9 else cl((b - t) / .15))
            s, w, h, z = CAPI[i]; c.set_source_surface(s, round((W - w) / 2), round(425 - h / 2)); c.paint_with_alpha(al)


def setup():
    global BG, BGC, STARS, SUN, TEX, FROST, LANDS, DUSK, DAY, CAPI
    BG = make_bg((.030, .040, .125), (.075, .085, .255), (.040, .040, .135)); BGC = make_bg((.030, .085, .190), (.075, .200, .390), (.050, .130, .270))
    STARS = [make_stars(210, .6, 1.2, 1), make_stars(80, 1.1, 1.9, 2), make_stars(24, 1.9, 2.9, 3)]
    SUN = make_sun(); TEX = make_tex(); FROST = make_frost(); LANDS = make_land()
    DUSK = make_bg((.035, .045, .14), (.16, .13, .33), (.62, .32, .30)); DAY = make_bg((.05, .10, .28), (.18, .34, .62), (.75, .66, .62))
    CAPI = [text_img(x.split('|'), 92) for x in CAPS]
    print('caption sizes', [z[3] for z in CAPI], 'widths', [z[1] - 120 for z in CAPI], 'raqm', features.check('raqm'), flush=True)
    STATIC[0] = False


def draw(t):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); frame(t, cairo.Context(s)); s.flush(); return s


# ---------- audio (circular buffer, so the loop is seamless)
def audio():
    import wave
    SR = 48000; n = int(SR * DUR); t = np.arange(n) / SR; r = np.random.default_rng(3)
    dry = np.zeros((2, n)); wet = np.zeros((2, n))
    q = lambda f: round(f * DUR) / DUR   # whole cycles per loop
    m = lambda k: 440 * 2 ** ((k - 69) / 12)
    def env(a, b, f=1.3):
        x = np.clip(np.minimum((t - a + f / 2), (b + f / 2 - t)) / f, 0, 1)
        if a <= 0: x = np.maximum(x, np.clip((t - (DUR - f / 2)) / f, 0, 1)); x = np.where(t < f, np.maximum(x, np.clip((t + f / 2) / f, 0, 1)), x)
        if b >= DUR: x = np.maximum(np.where(t > 3, x, 0), np.clip((f / 2 - t) / f, 0, 1))
        return np.sin(x * np.pi / 2)
    CH = [(0, 5.6, (47, 54, 62, 66, 69)), (5.6, 9.2, (43, 55, 62, 66, 71)), (9.2, 12.4, (40, 55, 59, 64, 67)), (12.4, 15.8, (45, 57, 61, 64, 69)),
          (15.8, 19.2, (43, 55, 59, 66, 69)), (19.2, 22.8, (47, 54, 62, 66, 73)), (22.8, 26.2, (40, 55, 62, 66, 71)), (26.2, 29.4, (50, 57, 62, 66, 69)), (29.4, 33, (45, 57, 62, 64, 69))]
    for a, b, ns in CH:
        e = env(a, b)
        for j, k in enumerate(ns):
            for ch in (0, 1):
                for det in (-1, 1):
                    f = q(m(k) * (1 + det * .0016 * (1 + .3 * ch))); ph = r.uniform(0, 6.28); lfo = .75 + .25 * np.sin(2 * np.pi * (3 + j) * t / DUR + ph)
                    w = np.sin(2 * np.pi * f * t + ph) + .32 * np.sin(4 * np.pi * f * t + ph) * lfo + .13 * np.sin(6 * np.pi * f * t) * lfo + .05 * np.sin(8 * np.pi * f * t)
                    v = w * e * lfo * (.036 if j else .05); dry[ch] += v * .6; wet[ch] += v * .5
    def put(sig, at, pan=0., g=1., rv=.6):
        i = (int(at * SR) + np.arange(len(sig))) % n
        for ch, p in ((0, math.cos((pan + 1) * math.pi / 4)), (1, math.sin((pan + 1) * math.pi / 4))):
            np.add.at(dry[ch], i, sig * g * p); np.add.at(wet[ch], i, sig * g * p * rv)
    def bell(k, L=3.2, br=1.):
        x = np.arange(int(L * SR)) / SR; f = m(k); s = 0
        for mul, a, d in ((1, 1, 1.0), (2.0, .45 * br, .6), (3.01, .20 * br, .35), (4.2, .10 * br, .2)): s = s + a * np.sin(2 * np.pi * f * mul * x) * np.exp(-x / (d * L / 3.2))
        return s * np.minimum(x / .006, 1) * np.clip((L - x) / .2, 0, 1)
    def pluck(k): return bell(k, 1.3, 1.2)
    def whoosh(L, f0, f1):
        nn = int(L * SR); x = np.linspace(0, 1, nn); w = r.standard_normal(nn); o = np.zeros(nn); bl = 2048; hop = 1024
        wn = np.hanning(bl); fr = np.fft.rfftfreq(bl, 1 / SR)
        for s in range(0, nn - bl, hop):
            fc = f0 * (f1 / f0) ** math.sin(math.pi * min(1, s / nn) / 1.4); g = np.exp(-(np.log(np.maximum(fr, 20) / fc) / .5) ** 2)
            o[s:s + bl] += np.fft.irfft(np.fft.rfft(w[s:s + bl] * wn) * g)
        o /= o.std() + 1e-9; return o * np.sin(np.pi * x) ** 2
    put(bell(47, 4.5), 0.02, 0, .30, .9); put(bell(59, 4), 0.02, 0, .16)
    for i, k in enumerate((85, 81, 78, 83, 90, 86, 81, 85)): put(bell(k, 1.8, .4), 3.0 + i * .17, (-1) ** i * .6, .035, 1.3)
    put(whoosh(1.5, 250, 900), 5.2, .1, .035)
    for i in range(9): put(bell(78 + (i % 2) * 2, .35, .5), 6.75 + 1.25 * (i / 8) ** .8, .3, .045, .4)
    put(bell(67, 3), 8.0, .3, .17); put(bell(59, 3), 8.0, .3, .12)
    put(whoosh(2.0, 300, 1100), 9.15, -.2, .05); put(bell(64, 3), 11.05, -.4, .16); put(bell(52, 3), 11.05, -.3, .16)
    put(pluck(69), 12.6, -.3, .20); put(pluck(73), 13.0, .3, .20); put(bell(81, 2.2, .6), 14.05, .4, .07, 1)
    put(whoosh(1.4, 300, 800), 15.4, 0, .035)
    for i, k in enumerate((71, 78, 83)): put(bell(k, 3), 16.5 + i * .4, .2 * i, .10, 1)
    put(whoosh(2.2, 200, 700), 18.9, .3, .05); put(bell(62, 3.5), 20.2, .3, .15, 1)
    for i, k in enumerate((79, 74, 78, 71, 76)): put(bell(k, 2.4, .5), 23.0 + i * .6, (-1) ** i * .4, .075, 1.2)
    for i, k in enumerate((62, 66, 69, 74, 78)): put(bell(k, 3.4, .8), 26.4 + i * .09, (i - 2) * .2, .10, .9)
    put(whoosh(2.4, 250, 800), 29.2, -.2, .04)
    for i, k in enumerate((76, 73, 69, 66)): put(bell(k, 2.8, .6), 29.9 + i * .7, .3 - i * .2, .09, 1)
    # circular reverb
    L = int(3.2 * SR); x = np.arange(L) / SR; out = np.zeros((2, n))
    for ch in (0, 1):
        ir = np.zeros(n); no = r.standard_normal(L) * np.exp(-x * 2.3) * np.minimum(x / .02, 1); F = np.fft.rfft(no); fr = np.fft.rfftfreq(L, 1 / SR)
        no = np.fft.irfft(F / (1 + (fr / 3200) ** 2) * (fr ** 2 / (fr ** 2 + 180 ** 2)), L); ir[:L] = no / np.sqrt((no ** 2).sum())
        out[ch] = dry[ch] + .55 * np.fft.irfft(np.fft.rfft(wet[ch]) * np.fft.rfft(ir), n)
    F = np.fft.rfft(out, axis=1); fr = np.fft.rfftfreq(n, 1 / SR); out = np.fft.irfft(F * (fr ** 2 / (fr ** 2 + 45 ** 2)) / (1 + (fr / 9000) ** 4), n, axis=1)
    import re
    out /= np.abs(out).max(); g = .5
    for it in range(4):
        y = np.tanh(out * g / .74) * .74   # soft ceiling, about -2.6 dBFS
        with wave.open(D + 'audio.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y.T * 32767).round().astype('<i2').tobytes())
        e = subprocess.run(['ffmpeg', '-hide_banner', '-i', D + 'audio.wav', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
        I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1]); P = re.findall(r'Peak:\s+(-?[\d.]+)', e)[-1]; print('LUFS', I, 'TP', P, 'crest-limited gain', g)
        if abs(I + 16) < .15: break
        g *= 10 ** ((-16 - I) / 20)
    print('loop step', np.abs(y[:, 0] - y[:, -1]), 'typical step', np.abs(np.diff(y)).mean())


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'audio': audio(); sys.exit()
    setup()
    if mode == 'still':
        ims = []
        for a in sys.argv[2:]:
            s = draw(float(a)); im = Image.frombuffer('RGB', (W, H), bytes(s.get_data()), 'raw', 'BGRX', s.get_stride(), 1); ims.append(im)
            im.save(D + 'still_%05.2f.png' % float(a))
        cols = min(5, len(ims)); rows = -(-len(ims) // cols); sh = Image.new('RGB', (cols * 540, rows * 960))
        for i, im in enumerate(ims): sh.paste(im.resize((536, 953), Image.LANCZOS), (i % cols * 540, i // cols * 960))
        sh.save(D + 'stills.png')
    else:
        import time; T0 = time.time(); out = D + 'tmp_video.mp4'
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr0', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', D + 'audio.wav',
            '-map', '0:v', '-map', '1:a', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-maxrate', '6M', '-bufsize', '12M', '-g', '60',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', '33', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
        for i in range(N):
            p.stdin.write(draw(i / FPS).get_data())
            if i % 60 == 0: print(i, round(time.time() - T0), flush=True)
        p.stdin.close(); assert p.wait() == 0
        os.replace(out, D + '2026-12-22_yer_quyosh.mp4'); print('DONE', round(time.time() - T0), flush=True)
