# -*- coding: utf-8 -*-
"""Ajabo Short: Oyog'ingiz ostida Quyosh sirtidek issiq joy bor - Yer yadrosi (22.5 s).
usage: PYTHONPATH=/tmp/pylibs python3 render.py audio | still T [T..] | video      (audio first, then video)
Earth is shaded per pixel in polar coordinates (planet), the dive uses one long pre-painted depth strip bent round the same centre.
draw(t) is pure; every background period divides 22.5 s."""
import sys, os, math, subprocess, time
import numpy as np, cairo, cv2
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '2027-01-04_yer_yadrosi.mp4')
D = '/tmp/yadro/'
W, H, FPS, DUR = 1080, 1920, 30, 22.5
N = int(FPS * DUR); TAU = 2 * math.pi
FONT = '/usr/share/fonts/truetype/google-fonts/Poppins-%s.ttf'
SC = [0, 2.8, 6.0, 9.4, 12.6, 16.0, 19.2, 22.5]
CAPS = [
    "Oyog\u2018ingiz ostida|*Quyosh sirtidek*|issiq joy bor",
    "Eng chuqur quduq:|*atigi 12\u00a0km*",
    "U joy esa taxminan|*5\u00a0100\u00a0km* pastda",
    "Olimlar hisobicha,|taxminan *6\u00a0000\u00a0\u00b0C*",
    "Quyosh sirti:|taxminan *5\u00a0500\u00a0\u00b0C*",
    "Bu o\u2018lchov emas,|*tajriba va hisob*",
    "Endi pastga|qarang:",
]
AMB = (1.0, .706, .243)
RED, WHITE, GOLD = (.94, .12, .17), (1, 1, 1), (1.0, .77, .28)
LAB = (226, 232, 252)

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
def text_img(lines, size, col=(255, 255, 255), acc=(255, 180, 62), lh=110 / 90, maxw=896, face='Bold', shadow=True):
    k = (tuple(lines), size, col, face, shadow)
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
    sa = np.clip(blur(al, 13) * .85 + blur(al, 3) * .5, 0, .8) * (1 - al) * shadow
    rgb = a[..., :3] * al[..., None] + V(.012, .018, .07) * sa[..., None]
    o = np.empty((h, w, 4), np.uint8); o[..., :3] = rgb[..., ::-1] * 255 + .5; o[..., 3] = (al + sa) * 255 + .5
    _tc[k] = (cairo.ImageSurface.create_for_data(o, cairo.FORMAT_ARGB32, w, h, w * 4), w, h, size); return _tc[k]
def text(c, s, size, x, y, col=(255, 255, 255), al=1., anchor=0, face='Bold', shadow=True):
    """x,y = centre of the line; anchor -1 left edge, 1 right edge"""
    if al <= .003: return
    sf, w, h, _ = text_img([s], size, col, face=face, shadow=shadow)
    c.set_source_surface(sf, round(x - w / 2 + (-anchor) * (w / 2 - 60)), round(y - h / 2)); c.paint_with_alpha(al)
def caption(c, i, al=1.):
    ls = CAPS[i].split('|'); sf, w, h, size = text_img(ls, 90)
    c.set_source_surface(sf, round(540 - w / 2), round((400 if len(ls) == 3 else 371) - h / 2)); c.paint_with_alpha(al)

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


# ---------- textures
RC, RI = .547, .1906                                       # core and inner core radius / Earth radius
TW, TH = 4096, 1024
def lut(st, n=1024): return ramp(np.linspace(0, 1, n), [(p, hexc(h)) for p, h in st])
def look(L, v): return cv2.LUT(np.clip(v * 255 + .5, 0, 255).astype(np.uint8), L) if L.dtype == np.uint8 else L[np.clip(v * (len(L) - 1), 0, len(L) - 1).astype(np.int32)]
def norm(x, lo=2, hi=98): a, b = np.percentile(x[::4, ::4], [lo, hi]); return np.clip((x - a) / (b - a), 0, 1).astype(np.float32)
def ang_fbm(h, w, cell, seed, octv=6, gain=.55):
    """fbm that is periodic in x"""
    m = w // 4; f = fbm(h, w + m, cell, seed, octv, gain); u = np.linspace(0, 1, m, dtype=np.float32); u = u * u * (3 - 2 * u); o = f[:, :w].copy(); o[:, :m] = o[:, :m] * u + f[:, w:] * (1 - u); return o / o.std()
def liquid(h, w, seed, cell, warp):
    """marbled liquid metal: long filaments, bright ridges"""
    a = ang_fbm(h, w, cell, seed, 5, .5); X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)); wx = ang_fbm(h, w, (cell[0] * 2.2, cell[1] * 1.3), seed + 1, 4) * warp * 2; wy = ang_fbm(h, w, (cell[0] * 2.2, cell[1] * .8), seed + 2, 4) * warp
    b = cv2.remap(a, np.mod(X + wx, w - 1), np.clip(Y + wy, 0, h - 1), cv2.INTER_LINEAR); rid = 1 - np.abs(b) / 1.6; return norm(blur(.55 * b + 1.1 * np.clip(rid, 0, 1) ** 3 * 1.5, 1.2))
def mips(a):
    o = [a]
    for _ in range(4): q = o[-1]; o.append(cv2.resize(q, (q.shape[1] // 2, q.shape[0] // 2), interpolation=cv2.INTER_AREA))
    return [np.concatenate([q, q[:, :2]], 1) for q in o]
def make_tex():
    S['lqA'] = mips(liquid(TH, TW, 11, (46, 420), 26)); S['lqB'] = mips(liquid(TH, TW, 21, (30, 260), 18)); S['mn'] = mips(norm(ang_fbm(TH, TW, (150, 260), 31, 5, .5)))
    g = fbm(900, 900, 150, 41, 5, .55); S['icA'] = norm(g); S['icB'] = norm(fbm(900, 900, 95, 42, 5, .55))
    S['Lliq'] = lut([(0, 'B8431B'), (.25, 'DE6422'), (.5, 'EE8230'), (.75, 'FFB43E'), (1, 'FFDD92')]); S['Lman'] = lut([(0, '7A4672'), (.12, '5A3F7A'), (.5, '453C86'), (1, '343A8C')]); S['Lic'] = lut([(0, 'F29A30'), (.35, 'FDBB50'), (.7, 'FFD27A'), (1, 'FFE2A0')])
def samp(m, u, r, lv):
    """trilinear look-up; u in turns, r in Earth radii"""
    lv = cl(lv, 0, len(m) - 1); i = int(lv); f = lv - i; o = 0
    for j, w in ((i, 1 - f), (i + 1, f)):
        if w < .02 or j >= len(m): continue
        q = m[j]; h, ww = q.shape[0], q.shape[1] - 2; v = u - np.floor(u); o = o + w * cv2.remap(q, v * ww, np.clip(r * h - .5, 0, h - 1), cv2.INTER_LINEAR)
    return o
def sm(x, a, b): x = np.clip((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x)

def mix(a, col, k): k = np.clip(k, 0, 1)[..., None]; return a * (1 - k) + V(*col) * k
def planet(f, t, cx, cy, R, turns=3, far=0., glowk=1.):
    """cut-open Earth. far 0..1: the liquid falls off into the dark away from the inner core (close views, keeps captions readable)"""
    m = 70 + .16 * R; x0, x1, y0, y1 = max(0, int(cx - R - m)), min(W, int(cx + R + m)), max(0, int(cy - R - m)), min(H, int(cy + R + m)); q = f[y0:y1, x0:x1]
    X, Y = np.meshgrid(np.arange(x0, x1, dtype=np.float32) + .5 - cx, np.arange(y0, y1, dtype=np.float32) + .5 - cy); d, a = cv2.cartToPolar(X, Y); r = d / R; u = a / TAU; lv = math.log2(max(1., 1600 / R)); br = math.sin(TAU * t / 2.5); ph = t / DUR
    # atmosphere
    e = np.clip(d - R, 0, None); at = np.exp(-e / (.022 * R + 5)) * .55 + np.exp(-e / (.075 * R + 12)) * .24; col = q + at[..., None] * V(.30, .50, 1.) * (.94 + .06 * br)
    # mantle: warmer with depth, slow broad plumes, lit from the core
    mt = samp(S['mn'], u + ph * (1 if turns == 3 else .5) * .0 + .012 * math.sin(TAU * t / 7.5), r, lv); z = np.clip((r - RC) / (1 - RC), 0, 1); mc = look(S['Lman'], np.clip(z + (mt - .5) * .30, 0, 1)); mc = mc * (1.16 + .30 * (mt - .5))[..., None]
    mc = mix(mc, (.95, .43, .22), (np.exp(-np.clip(r - RC, 0, None) / .040) * (.55 + .08 * br) + np.exp(-np.clip(r - RC, 0, None) / .15) * .26))
    if far > 0: mc = mc * (1 - .80 * far) + V(.03, .01, .05) * .8 * far
    light = np.clip(1.06 - .16 * (Y / R + 1) / 2 + .08 * (-X / R), .8, 1.2); mc *= light[..., None]
    w = 3.2 / R + .004; cr = sm(r, 1 - 2.2 * w, 1 - 1.5 * w); land = sm(mt, .50, .58)[..., None]; mc = mc * (1 - cr[..., None]) + (V(.30, .56, .98) * (1 - land) + V(.42, .80, .62) * land) * cr[..., None]                                  # crust: a thin line, sea and land
    # liquid outer core
    sp = u - turns * ph; v = .56 * samp(S['lqA'], sp + .35 * r, r, lv) + .44 * samp(S['lqB'], u - (turns + 1 if turns == 3 else 2) * ph - .2 * r, r, lv); dep = np.clip((RC - r) / (RC - RI), 0, 1); v = np.clip((v - .5) * (1.05 + .25 * far) + .36 + .16 * dep, 0, 1); lc = look(S['Lliq'], v) * (1 + .04 * br)
    hal = np.abs(r - RI); lc = mix(lc, (1., .80, .42), np.exp(-hal / .030) * (.62 + .10 * br) + np.exp(-hal / .09) * .22)
    if far > 0:
        k = np.exp(-np.clip((r - RI) / .115, 0, None) ** 1.25); k = 1 - far * (1 - (.17 + .83 * k)); lc = lc * k[..., None] ** V(.80, 1.12, .92) + (1 - k)[..., None] * V(.030, .010, .055)
    aw = max(1.2, .0035 * R) / R; k = sm(r, RC - aw, RC + aw)[..., None]; col2 = lc * (1 - k) + mc * k
    # inner core
    i = r < RI + .02
    if i.any():
        jx = X / (RI * R) * 330; jy = Y / (RI * R) * 330; A = TAU * ph; s1, c1 = math.sin(A), math.cos(A)
        ka = cv2.remap(S['icA'], jx * c1 - jy * s1 + 450, jx * s1 + jy * c1 + 450, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT); kb = cv2.remap(S['icB'], jx * c1 + jy * s1 + 450, -jx * s1 + jy * c1 + 450, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        rn = np.clip(r / RI, 0, 1); v = .40 + (.5 * ka + .5 * kb - .5) * 1.5 + .22 * rn ** 4 - .10 * (1 - rn) + .04 * br; ic = look(S['Lic'], np.clip(v, 0, 1)); aa = max(1., .0015 * R) / R; k = sm(r, RI - aa, RI + aa)[..., None]; col2 = ic * (1 - k) + col2 * k
    ew = max(3.0, .0046 * R) / R; col2 = mix(col2, (1., .90, .62), np.exp(-np.abs(r - RI) / (ew * 2.6)) * (.62 + .10 * br)); k = np.exp(-((r - RI) / ew) ** 2) * (.95 + .05 * br); k = np.clip(k * 1.35, 0, 1)[..., None]; col2 = col2 * (1 - k) + V(1., .965, .83) * k
    A = np.clip((1 - r) * R + .5, 0, 1)[..., None]; col = col * (1 - A) + col2 * A; f[y0:y1, x0:x1] = col

r_ = np.random.default_rng(77)
SPK = [(r_.uniform(RI + .03, RC - .02), r_.uniform(0, 1), int(r_.integers(2, 5)), r_.uniform(.6, 1.5), int(r_.integers(3, 10)), r_.uniform(0, 1)) for _ in range(95)]
def sparks(c, t, cx, cy, R, slow=1., far=0.):
    s = (R / 320) ** .55; c.set_line_cap(cairo.LINE_CAP_ROUND)
    for r0, ph, n, sz, tw, p2 in SPK:
        n = n if slow == 1 else 1 + (n % 2); a = TAU * (ph + n * t / DUR); rr0 = (r0 + .012 * math.sin(TAU * (t * 3 / DUR + p2))) * R; al = .35 + .65 * max(0., math.sin(TAU * (tw * t / DUR + p2))) ** 2
        x, y = cx + rr0 * math.cos(a), cy + rr0 * math.sin(a)
        if not (-60 < x < W + 60 and -60 < y < H + 60): continue
        if far: al *= 1 - far * .7 * cl((r0 - RI - .03) / .2)
        L = .30 * n / 3 * (320 / R) ** .35
        for j in range(4): c.new_path(); c.arc(cx, cy, rr0, a - L * (1 - j / 4), a - L * (.75 - j / 4) + .01); c.set_line_width(sz * s * (.8 + .5 * j)); c.set_source_rgba(1, .86, .52, al * (.10 + .17 * j)); c.stroke()
        glow(c, x, y, 8 * sz * s, (1, .80, .40), .55 * al); c.arc(x, y, 1.55 * sz * s, 0, 7); c.set_source_rgba(1, .96, .82, al); c.fill()


# ---------- backgrounds
def make_bg():
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32); top, ind = hexc('0B1030'), hexc('2A2F78'); r = np.random.default_rng(6)
    f = ramp(Y / H, [(0, top), (.28, top * .8 + ind * .2), (.75, top * .30 + ind * .70), (1, ind)]); n = norm(fbm(H, W, 520, 8, 5, .5)); f = f + (sm(n, .45, 1) * .55)[..., None] * V(.085, .070, .20) + (np.exp(-(((X - 540) / 520) ** 2 + ((Y - 1180) / 620) ** 2)) * .9)[..., None] * V(.05, .06, .15)
    S['stars'] = []
    for i in range(210):
        sx, sy, b = r.uniform(6, W - 6), r.uniform(6, H - 6), r.uniform(.15, .7) ** 1.5; j, k = int(sy), int(sx); q = slice(max(0, j - 5), j + 6), slice(max(0, k - 5), k + 6); f[q] += (np.exp(-((Y[q] - sy) ** 2 + (X[q] - sx) ** 2) / 1.7) * b)[..., None] * V(.86, .90, 1)
        if i % 4 == 0: S['stars'].append((sx, sy, r.uniform(1.2, 2.2), int(r.integers(4, 10)), r.uniform(0, 1)))
    S['sky'] = f
    # scene 2: slice of the crust. 720 = ground, 1500 = lower edge
    w = fbm(H, W, (260, 620), 51, 4, .45) * 15; v = Y + w * sm(Y, 720, 800) * (1 - sm(Y, 1400, 1500)); edges = [712]; rg = np.random.default_rng(12)
    while edges[-1] < 1500: edges.append(edges[-1] + rg.uniform(26, 74))
    edges = np.array(edges, np.float32); i = np.clip(np.searchsorted(edges, v.ravel()).reshape(v.shape), 1, len(edges) - 1); tone = rg.uniform(-1, 1, len(edges) + 1).astype(np.float32); lo, hi = edges[i - 1], edges[i]; uu = np.clip((v - lo) / (hi - lo), 0, 1)
    c = ramp(np.clip((Y - 720) / 780, 0, 1), [(0, hexc('5760B4')), (.25, hexc('434A9E')), (.65, hexc('3E3C88')), (1, hexc('5E4180'))]); gr = fbm(H, W, (7, 16), 61, 4, .6); bg_ = fbm(H, W, (60, 130), 62, 4, .5)
    k = 1 + .17 * tone[i] + .045 * gr + .055 * bg_ + .13 * (1 - uu) ** 3 - .20 * uu ** 8; c = c * k[..., None]
    for _ in range(330):                                   # pebbles set in the layers, lit from above
        sx, sy, a, b = r.uniform(0, W), r.uniform(745, 1470), r.uniform(5, 19), r.uniform(.42, .7); 
        if abs(sx - 540) < 34 and sy < 1060: continue
        ro = r.uniform(-.25, .25); y0, y1, x0, x1 = int(sy - 24), int(sy + 25), max(0, int(sx - 24)), min(W, int(sx + 25)); dx, dy = X[y0:y1, x0:x1] - sx, Y[y0:y1, x0:x1] - sy; px, py = (dx * math.cos(ro) + dy * math.sin(ro)) / a, (-dx * math.sin(ro) + dy * math.cos(ro)) / (a * b)
        q = np.sqrt(px ** 2 + py ** 2 + .15 * px * py); al = np.clip((1 - q) * a * .6 + .5, 0, 1) * .8; sh = np.clip((1.25 - np.hypot(px, py - .22)) * 2, 0, 1) * .22; tn = r.uniform(.86, 1.22); z = c[y0:y1, x0:x1]; base = z.mean((0, 1)); z *= (1 - sh)[..., None]; z[:] = z * (1 - al[..., None]) + base * (tn - .30 * py * q)[..., None] * al[..., None]
    x = np.arange(W, dtype=np.float32); g = f.copy(); 
    for (yy, amp, cell, sd, cc) in ((706, 13, 210, 71, '1B2158'), (716, 7, 330, 72, '262D70')):
        yl = yy - amp * np.abs(fbm(3, W, (1e6, cell), sd, 4, .45)[1]) * np.clip(np.abs(x - 540) / 170 - .4, 0, 1); a = np.clip(Y - yl[None] + .5, 0, 1)[..., None]; g = g * (1 - a) + hexc(cc) * a
    a = np.clip(Y - 720 + .5, 0, 1)[..., None]; g = g * (1 - a) + c * a; g += (np.exp(-((Y - 722) / 3.) ** 2) * .30 + np.exp(-np.clip(Y - 720, 0, None) / 22) * (Y > 720) * .10)[..., None] * hexc('C9D0EE')
    low = 1500 + 0 * x; a = np.clip(Y - low[None] + .5, 0, 1)[..., None]; n2 = norm(fbm(H, W, (60, 300), 81, 5, .5)); deep = ramp(np.clip((Y - 1500) / 420, 0, 1), [(0, hexc('D2632C')), (.10, hexc('A84530')), (.35, hexc('6E2F48')), (1, hexc('331E50'))]); g = g * (1 - a) + deep * (.86 + .25 * n2)[..., None] * a; S['crust'] = g
    u = Y - 1500; S['cglow'] = ((np.where(u < 0, np.exp(u / 46.) * .46 + np.exp(u / 150.) * .17, np.exp(-u / 60.) * .42 + np.exp(-u / 220.) * .12) * (.8 + .4 * n2))[..., None] * V(1., .50, .20) + np.exp(-(u / 2.6) ** 2)[..., None] * V(.45, .30, .14)).astype(np.float32)
    # scene 6: laboratory dark, a soft pool of light in the middle
    S['lab'] = ramp(Y / H, [(0, top), (.55, top * .45 + ind * .55), (1, top * .75 + ind * .25)]) + (np.exp(-(((X - 540) / 430) ** 2 + ((Y - 1080) / 470) ** 2)))[..., None] * V(.07, .085, .20) + (sm(n, .4, 1) * .4)[..., None] * V(.05, .05, .13)
    S['vig'] = (1 - .20 * np.clip(((X - 540) / 900) ** 2 + ((Y - 960) / 1350) ** 2, 0, 1) ** 1.5)[..., None].astype(np.float32); S['dith'] = (np.random.default_rng(1).uniform(-.5, .5, (H, W, 1)) + np.random.default_rng(2).uniform(-.5, .5, (H, W, 1))).astype(np.float32)
    S['Y'] = Y[:, :1].copy(); S['X'], S['YY'] = X + .5, Y + .5
DR, DC, DI = 4200, 1 - 2900 / 6371., 1 - 5100 / 6371.       # the dive: px per Earth radius, true boundaries
def make_dive():
    """painted strip: row = depth in px below the surface, column = distance along the layer. rock and liquid kept apart, the liquid slides sideways"""
    n = 4200; w = 2048; y = np.arange(n, dtype=np.float32)[:, None]; dc = (1 - DC) * DR; u = y / dc; wv = ang_fbm(n, w, (330, 700), 91, 4, .45) * 26; v = y + wv; rg = np.random.default_rng(5); ed = [-120.]
    while ed[-1] < dc + 300: ed.append(ed[-1] + rg.uniform(50, 190))
    ed = np.array(ed, np.float32); i = np.clip(np.searchsorted(ed, v.ravel()).reshape(v.shape), 1, len(ed) - 1); tn = rg.uniform(-1, 1, len(ed) + 1).astype(np.float32); q = np.clip((v - ed[i - 1]) / (ed[i] - ed[i - 1]), 0, 1)
    c = ramp(np.clip(np.broadcast_to(u, v.shape), 0, 1), [(0, hexc('434CA8')), (.05, hexc('343A8C')), (.55, hexc('453C86')), (.9, hexc('5A3F7A')), (1, hexc('7A4672'))]); pl = norm(ang_fbm(n, w, (420, 150), 92, 5, .55)); gr = ang_fbm(n, w, (16, 34), 93, 4, .55)
    c = c * (1.06 + .15 * tn[i] + .30 * (pl - .4) + .045 * gr + .14 * (1 - q) ** 4)[..., None]; c = mix(c, (.95, .43, .22), np.broadcast_to(np.exp(-np.clip(dc - y, 0, None) / 90) * .55 + np.exp(-np.clip(dc - y, 0, None) / 330) * .25, v.shape)); c += (np.exp(-(y / 5.) ** 2) * .5)[..., None] * hexc('8FB6FF')
    S['dvR'] = cv2.GaussianBlur(c, (1, 0) if 0 else (3, 15), 0)
    q = norm(liquid(n, w, 94, (110, 420), 60)); S['dvL'] = cv2.GaussianBlur(q, (3, 21), 0); S['dvL2'] = cv2.GaussianBlur(norm(liquid(n, w, 97, (70, 250), 40)), (3, 21), 0)
    r = np.random.default_rng(9); S['dvp'] = [(r.uniform(0, W), r.uniform(0, 2500), r.uniform(.7, 1.7), r.uniform(3, 8), r.uniform(.10, .30)) for _ in range(46)]
def depth(t):
    """share of 5 100 km, 6.1-9.2 s; one value drives the marker and the layers"""
    x = cl((t - 6.1) / 3.1); return .35 * x * x * (3 - 2 * x) + .65 * (x - math.sin(TAU * x) / TAU * .55)
def dive(f, t):
    p = depth(t); ym = 760 + 700 * p; r0 = DR * (1 - p * 5100 / 6371.); cy = ym + math.sqrt(r0 * r0 - 390 ** 2); X, Y = S['X'] - 540, S['YY'] - cy; d = cv2.magnitude(X, Y); a = np.arcsin(np.clip(X / d, -1, 1)); dep = DR - d; s = a * (900 + d * .55); u = 1024 + s; br = math.sin(TAU * t / 2.5)
    rk = cv2.remap(S['dvR'], u, np.clip(dep, 0, 4199), cv2.INTER_LINEAR); e = np.clip(-dep, 0, None); sky = S['sky'] + (np.exp(-e / 34) * .55 + np.exp(-e / 130) * .25)[..., None] * V(.30, .50, 1.); k = np.clip(dep + .5, 0, 1)[..., None]; o = sky * (1 - k) + rk * k
    if (d < DC * DR + 4).any():
        w = lambda z: np.mod(z, 2047.); v = .56 * cv2.remap(S['dvL'], w(u + 150 * t), np.clip(dep, 0, 4199), cv2.INTER_LINEAR) + .44 * cv2.remap(S['dvL2'], w(u - 230 * t + 500), np.clip(dep, 0, 4199), cv2.INTER_LINEAR); g = np.clip((DC * DR - d) / (DR * (DC - DI)), 0, 1)
        L = look(S['Lliq'], np.clip((v - .5) * 1.25 + .28 + .18 * g, 0, 1)); ri = d - DI * DR; L = mix(L, (1., .78, .38), np.exp(-np.abs(ri) / 45) * .60 + np.exp(-np.abs(ri) / 200) * .22); k = sm(d, DC * DR - 3, DC * DR + 3)[..., None]; o = L * (1 - k) + o * k
        ic = look(S['Lic'], np.clip(.55 + .5 * (cv2.remap(S['icA'], u * .6 - 160, (dep - 3300) * .6, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT) - .5) + .35 * np.exp(ri / 80 * (ri < 0)), 0, 1)); k = np.clip(ri + .5, 0, 1)[..., None]; o = ic * (1 - k) + o * k; k = np.clip(np.exp(-(ri / 9.) ** 2) * 1.35, 0, 1)[..., None]; o = o * (1 - k) + V(1., .965, .83) * k
    # shade under the caption and at the sides
    y = S['Y']; k = 1 - .70 * (1 - sm(y, 430, 720)) * cl(p * 7); f[:] = o * k[..., None] + (1 - k)[..., None] * V(.03, .02, .07); return p
def stars(c, t, ymax=H):
    for x, y, s, n, p in S['stars']:
        if y < ymax: a = max(0., math.sin(TAU * (n * t / DUR + p))) ** 2; glow(c, x, y, 9 * s, (.75, .82, 1), .35 * a); c.arc(x, y, s * .8, 0, 7); c.set_source_rgba(.92, .95, 1, .8 * a); c.fill()


# ---------- the person: plain front view, both arms and hands slightly away from the body
def person(c, x, y, s, t):
    """feet at (x, y); s = 1 -> 210 px tall"""
    b = 1.0 + math.sin(TAU * t / 2.5)
    def shape(g):
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(max(2 * g, .01)); by = -b
        def done(): c.fill_preserve(); c.stroke() if g else c.new_path()
        c.new_path(); c.save(); c.translate(0, -192.5 + by * .5); c.scale(14.2, 16.5); c.arc(0, 0, 1, 0, 7); c.restore(); done()                                    # head
        c.new_path(); c.rectangle(-6, -182, 12, 20); done()
        c.new_path(); c.move_to(-7, -171 + by); c.curve_to(-14, -166 + by, -28, -167 + by, -30, -155 + by); c.curve_to(-29, -138 + by, -22, -124, -21, -110); c.curve_to(-21, -100, -24, -94, -23, -84); c.line_to(23, -84); c.curve_to(24, -94, 21, -100, 21, -110); c.curve_to(22, -124, 29, -138 + by, 30, -155 + by); c.curve_to(28, -167 + by, 14, -166 + by, 7, -171 + by); c.close_path(); done()   # torso
        for k in (-1, 1):
            c.new_path(); c.move_to(23 * k, -92); c.curve_to(24 * k, -66, 20 * k, -52, 19.5 * k, -42); c.curve_to(20 * k, -30, 17 * k, -16, 16 * k, -8); c.curve_to(20 * k, -6, 24 * k, -3, 23 * k, 0); c.line_to(6 * k, 0); c.line_to(6.5 * k, -30); c.curve_to(6 * k, -48, 4 * k, -70, 1.5 * k, -84); c.line_to(0, -92); c.close_path(); done()                               # leg and shoe
            c.new_path(); c.move_to(24 * k, -165 + by); c.curve_to(35 * k, -163 + by, 37 * k, -146 + by, 40 * k, -128 + by); c.curve_to(43 * k, -114 + by, 46 * k, -104 + by, 47.5 * k, -92 + by); c.line_to(39.5 * k, -90 + by); c.curve_to(37 * k, -102 + by, 33 * k, -112 + by, 30.5 * k, -124 + by); c.curve_to(28 * k, -136 + by, 25 * k, -146 + by, 22 * k, -150 + by); c.close_path(); done()   # arm
            c.new_path(); c.save(); c.translate(44.5 * k, -86 + by); c.rotate(-.18 * k); c.scale(5.2, 8.2); c.arc(0, 0, 1, 0, 7); c.restore(); done()                 # hand
    c.save(); c.translate(x, y); c.scale(s, s); glow(c, 0, -105, 150, (.55, .62, 1.), .22)
    lin(c, 0, -210, 0, 0, [(0, (.86, .89, .98, 1)), (.75, (.788, .816, .933, 1)), (1, (1., .80, .52, 1))]); shape(2.3); lin(c, 0, -210, 0, 0, [(0, (.066, .085, .21, 1)), (1, (.039, .055, .149, 1))]); shape(0); c.restore()

def view7(t):
    """scene 7 camera -> (cy, R): from scene 4's ball to scene 1's Earth at 21.6"""
    u = t - 19.2; q = cl(u * u / .9 / 2.175 if u < .45 else (u - .225) / 2.175); p = 1 - (1 - q) ** 3.6; R = 320 * math.exp(math.log(1731 / 320.) * (1 - p)); return lerp(1120, 1220 + 1.656 * (R - 320), ss(u, .10, .75)), R          # from ~20.0 the head stays put under the button, only the Earth recedes


# ---------- scene pieces
_bk = {}
def backing(c, x0, y0, x1, y1, a, s=16):
    w, h = int(x1 - x0), int(y1 - y0); k = (w, h, s); m = 3 * s
    if k not in _bk: z = np.zeros((h + 2 * m, w + 2 * m), np.float32); z[m:m + h, m:m + w] = 1; z = blur(z, s); _bk[k] = premul(np.broadcast_to(V(.035, .035, .11), (*z.shape, 3)), z)
    c.set_source_surface(_bk[k], round(x0 - m), round(y0 - m)); c.paint_with_alpha(a)
def tower(c, t):
    on = 1 - ss(t, 4.5, 4.7); c.set_line_cap(cairo.LINE_CAP_ROUND); L = lambda *p: (c.move_to(*p[0]), [c.line_to(*q) for q in p[1:]], c.stroke())
    c.save(); c.translate(540, 720); glow(c, 0, -60, 150, (.62, .68, 1.), .20)
    c.set_source_rgb(*hexc('2B3278').tolist()); rr(c, 36, -26, 62, 26, 3); c.fill(); rr(c, -92, -20, 48, 20, 3); c.fill(); c.set_source_rgb(*hexc('8E97D8').tolist()); c.rectangle(36, -28, 62, 4); c.fill(); c.rectangle(-92, -22, 48, 3.5); c.fill()
    for i in range(3): c.rectangle(44 + 18 * i, -18, 9, 8); c.set_source_rgba(1, .80, .42, .95); c.fill()
    X = lambda y, k: k * (27 - 20 * (-y) / 122.)
    for w, col in ((5.4, (.05, .065, .18)), (2.8, (.82, .86, .98))):
        c.set_line_width(w); c.set_source_rgb(*col)
        for k in (-1, 1): L((X(0, k), 0), (X(-120, k), -120))
    c.set_line_width(1.7); c.set_source_rgb(.62, .68, .90); ys = [0, -26, -50, -72, -91, -107, -120]
    for a, b in zip(ys, ys[1:]): L((X(a, -1), a), (X(b, 1), b)); L((X(a, 1), a), (X(b, -1), b)); L((X(b, -1), b), (X(b, 1), b))
    rr(c, -11, -126, 22, 7, 2); c.set_source_rgb(.88, .91, 1); c.fill(); yb = -84 + 30 * (math.sin(TAU * t * 1.25) * on * .5 + ss(t, 3.0, 4.6)); c.set_line_width(1.6); c.set_source_rgba(1, .80, .42, .9); L((0, -120), (0, yb)); rr(c, -5, yb, 10, 12, 2); c.set_source_rgb(*AMB); c.fill(); c.set_line_width(3); L((0, yb + 10), (0, 0))
    a = .45 + .55 * math.sin(TAU * t / 1.25) ** 2; glow(c, 0, -130, 26, (1, .42, .25), .8 * a); c.arc(0, -129, 2.6, 0, 7); c.set_source_rgb(1, .72, .5); c.fill(); rr(c, -36, -4, 72, 7, 2); c.set_source_rgb(.70, .75, .94); c.fill(); c.restore()
r_ = np.random.default_rng(31); DUST = [(r_.uniform(0, W), r_.uniform(560, 712), r_.uniform(.8, 2.4), r_.uniform(0, 1), int(r_.integers(1, 3))) for _ in range(46)]; GLN = [(r_.uniform(30, W - 30), r_.uniform(760, 1460), r_.uniform(0, 1), int(r_.integers(5, 12))) for _ in range(60)]; EMB = [(r_.uniform(0, W), r_.uniform(0, 1), r_.uniform(1, 2.6), int(r_.integers(4, 8))) for _ in range(60)]
def scene_drill(c, t):
    stars(c, t, 560); y = 720 + 312 * (lambda x: x + .035 * math.sin(TAU * 5 * x) * (1 - x) * x * 2)(cl((t - 3.0) / 1.6)); on = 1 - ss(t, 4.52, 4.66)
    for x, gy, p, n in GLN:
        a = max(0., math.sin(TAU * (n * t / DUR + p))) ** 6
        if a > .03: glow(c, x, gy, 13, (.78, .85, 1), .5 * a); c.arc(x, gy, 1.5, 0, 7); c.set_source_rgba(1, 1, 1, .85 * a); c.fill()
    if y > 724:
        for w, a in ((34, .10), (24, .16)): c.set_line_width(w); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgba(.02, .03, .10, a); c.move_to(540, 722); c.line_to(540, y - 4); c.stroke()
        c.rectangle(532, 720, 16, y - 726); c.set_source_rgb(.030, .040, .115); c.fill(); lin(c, 536, 0, 544, 0, [(0, (.52, .58, .82, 1)), (.4, (.95, .97, 1, 1)), (1, (.42, .47, .72, 1))]); c.rectangle(536.5, 720, 7, max(0, y - 744)); c.fill()
        c.set_line_width(2); c.set_source_rgba(.05, .07, .2, .75); off = (t * 60 * on if on == 1 else 0) % 26; yy = 720 + off
        while yy < y - 26: c.move_to(536.5, yy); c.line_to(543.5, yy + 5); c.stroke(); yy += 26
        c.new_path(); c.move_to(532, y - 26); c.line_to(548, y - 26); c.line_to(549, y - 12); c.line_to(540, y); c.line_to(531, y - 12); c.close_path(); lin(c, 531, 0, 549, 0, [(0, (.86, .52, .18, 1)), (.45, (1, .86, .52, 1)), (1, (.72, .40, .16, 1))]); c.fill()
        c.save(); c.rectangle(531, y - 26, 18, 26); c.clip(); c.set_line_width(2.4); c.set_source_rgba(.30, .14, .08, .8); o = (t * 46 * on) % 9
        for j in range(-1, 5): c.move_to(530, y - 26 + j * 9 + o); c.line_to(550, y - 20 + j * 9 + o); c.stroke()
        c.restore(); glow(c, 540, y, 60, AMB, .34 + .16 * on + .10 * math.sin(TAU * t / 2.5))
        for j in range(16):
            u = (t * 2.4 + j * .618) % 1; a = (1 - u) * on; k = -1 if j % 2 else 1; X, Yy = 540 + k * (4 + 26 * u * (.5 + .5 * (j * .37 % 1))), y - 4 - 30 * u * (.3 + (j * .71 % 1)) + 26 * u * u
            if a > .03: c.arc(X, Yy, 1.9, 0, 7); c.set_source_rgba(1, .84, .5, a); c.fill()
    tower(c, t)
    for x, dy, s, p, n in DUST: X = (x + 90 * n * (t - 2.8) * .35) % W; a = (.22 + .2 * math.sin(TAU * (t / 2.5 + p))) * cl((dy - 540) / 60.); c.arc(X, dy + 7 * math.sin(TAU * (t / 4.5 + p)), s, 0, 7); c.set_source_rgba(.80, .85, 1, max(0, a)); c.fill()
    for x, p, s, n in EMB: u = (p + n * (t - 2.8) / 11.25) % 1; a = math.sin(math.pi * u) ** 1.5; X, Yy = x + 14 * math.sin(TAU * (u + p)), 1760 - 246 * u; glow(c, X, Yy, 7 * s, (1, .62, .25), .5 * a); c.arc(X, Yy, s * .7, 0, 7); c.set_source_rgba(1, .86, .56, .85 * a); c.fill()
    a = ease((t - 4.55) / .2)
    if a > 0: c.set_line_width(3); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgba(*AMB, .9 * a); c.move_to(562, 1032); c.line_to(562 + 58 * a, 1032); c.stroke(); backing(c, 642, 1012, 760, 1052, .60 * a, 14); text(c, '12\u00a0km', 42, 700, 1032, (255, 202, 104), a, face='Bold')
    backing(c, 130, 1540, 950, 1580, .72, 20); text(c, 'yer po\u2018stlog\u2018i, qit\u2019alarda o\u2018rtacha 30\u00a0km', 40, 540, 1560, LAB, ease((t - 2.8) / .15 + .4), face='Medium')
def scene_dive(c, t, p):
    v = (depth(t + .02) - depth(t - .02)) / .04 * 5100 / 6371. * DR; off = p * 5100 / 6371. * DR; ym = 760 + 700 * p
    for x, y0, k, s, a in S['dvp']:                      # motes rush past, longer the faster we go
        y = (y0 - off * k - 150 * k * (t - 6.0)) % 2500 - 200; X = 540 + (x - 540) * (1 + .25 * (960 - y) / 960); hot = cl((y - (ym - (off - (1 - DC) * DR))) / 60 + .5)
        c.save(); c.translate(X, y); c.scale(1, 1 + v * .00085 * k); glow(c, 0, 0, 5 * s, (.82 + .18 * hot, .72 + .20 * hot, 1 - .35 * hot), a * 2.2); c.restore()
    backing(c, 905, 760, 955, 1460, .62, 18); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(8); c.set_source_rgba(.80, .84, .96, .34); c.move_to(930, 760); c.line_to(930, 1460); c.stroke()
    lin(c, 0, 760, 0, 1460, [(0, (.62, .70, 1, 1)), (.56, (.78, .60, .95, 1)), (.575, (1, .62, .25, 1)), (1, (1, .90, .62, 1))]); c.set_line_width(8); c.move_to(930, 760); c.line_to(930, ym + .01); c.stroke()
    for y in (760, 1158, 1460): c.set_line_width(5); c.set_source_rgb(.94, .95, 1); c.move_to(914, y); c.line_to(946, y); c.stroke()
    for s, y, w, at in (('mantiya', 960, 160, 1450. / 5100), ('tashqi yadro, suyuq metall', 1310, 542, 4000. / 5100)):
        k = ease((p - at) / .05 + .5); backing(c, 890 - w, y - 26, 896, y + 26, .92, 15); text(c, s, 40, 890, y, (255, 255, 255), .74 + .26 * k, 1, 'Medium')
        if k > .01: c.arc(930, y, 7, 0, 7); c.set_source_rgba(1, 1, 1, k); c.fill()
    glow(c, 930, ym, 62, (1, .78, .36), .85); c.arc(930, ym, 17, 0, 7); c.set_source_rgb(.06, .07, .19); c.fill(); c.arc(930, ym, 13.5, 0, 7); c.set_source_rgb(*AMB); c.fill(); c.arc(930, ym, 5.5, 0, 7); c.set_source_rgb(1, .97, .88); c.fill()
def sun(c, x, y, R, t):
    b = math.sin(TAU * t / 2.5); add(c); glow(c, x, y, R * (2.35 + .08 * b), (1, .62, .20), .75); glow(c, x, y, R * 1.6, (1, .78, .36), .55 + .05 * b)
    for i in range(40):
        u = (i * .618 + (2 + i % 3) * t / 7.5) % 1; a = TAU * i / 40 + .12 * math.sin(TAU * t / 7.5 + i); d = R * (1.02 + .62 * u); k = math.sin(math.pi * u); c.arc(x + d * math.cos(a), y + d * math.sin(a), 2.4 * (1 - .5 * u), 0, 7); c.set_source_rgba(1, .84, .46, .8 * k); c.fill()
    c.set_operator(cairo.OPERATOR_OVER); c.arc(x, y, R, 0, 7); c.set_source_rgb(1, .815, .36); c.fill_preserve(); c.set_line_width(3); c.set_source_rgba(1, .90, .58, .9); c.stroke()
def add(c): c.set_operator(cairo.OPERATOR_ADD)
def scene_bars(c, t):
    g = ss(t, 12.7, 13.9); sun(c, 300, 820, 105, t); sparks(c, t, 780, 820, 105)
    c.set_line_width(4); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for x, h, top, bot, k in ((300, 440, 'FFD768', 'F79A2C', 0), (780, 480, 'FFC04E', 'E8742A', 1)):
        hh = h * g; y = 1480 - hh
        if hh < 1: continue
        add(c); c.save(); c.translate(x, y + hh / 2); c.scale(1, max(.3, hh / 260)); glow(c, 0, 0, 200, (1, .55, .2), .16); c.restore(); c.set_operator(cairo.OPERATOR_OVER); r = min(18, hh / 2); c.new_path(); c.move_to(x - 90, 1480); c.line_to(x - 90, y + r); c.arc(x - 90 + r, y + r, r, math.pi, 1.5 * math.pi); c.arc(x + 90 - r, y + r, r, -math.pi / 2, 0); c.line_to(x + 90, 1480); c.close_path(); a, b = hexc(top).tolist(), hexc(bot).tolist(); lin(c, 0, 1480 - h, 0, 1480, [(0, (*a, 1)), (1, (*b, 1))]); c.save(); c.fill_preserve(); c.clip()
        lin(c, x - 90, 0, x + 90, 0, [(0, (1, 1, 1, .26)), (.12, (1, 1, 1, .05)), (.8, (.4, .1, .05, 0)), (1, (.4, .1, .05, .20))]); c.paint()
        for j in range(3): q = 1480 + 120 - ((t / 2.5 + j / 3) % 1) * 760; lin(c, 0, q - 70, 0, q + 70, [(0, (1, .96, .75, 0)), (.5, (1, .96, .75, .26)), (1, (1, .96, .75, 0))]); c.paint()
        for j in range(22): u = (j * .618 + (1 + j % 2) * t / 2.5) % 1; c.arc(x - 78 + 156 * (j * .383 % 1), 1480 - u * h, 1.6 + 1.6 * (j * .77 % 1), 0, 7); c.set_source_rgba(1, .97, .82, .75 * math.sin(math.pi * u)); c.fill()
        c.restore(); c.rectangle(x - 80, y, 160, 3); c.set_source_rgba(1, .97, .84, .8); c.fill()
        text(c, ('5\u00a0500\u00a0\u00b0C', '6\u00a0000\u00a0\u00b0C')[k], 38, x, 1260, (11, 16, 48), ease((t - 13.45) / .2), shadow=False)
    c.set_line_width(5); c.set_source_rgb(.80, .84, .96); c.move_to(150, 1482.5); c.line_to(930, 1482.5); c.stroke(); a = ease((t - 13.95) / .25)
    if a > 0:
        c.set_line_width(3); c.set_dash([3, 11]); c.set_source_rgba(1, 1, 1, .75 * a); c.move_to(398, 1040); c.line_to(398 + 290 * a, 1040); c.stroke(); c.set_dash([]); c.set_line_cap(cairo.LINE_CAP_ROUND); q = 40 * ease((t - 13.95) / .35)
        for w, col in ((13, (.05, .065, .19)), (6, (1, 1, 1))): c.set_line_width(w); c.set_source_rgba(*col, a); c.move_to(780, 1000 - q); c.line_to(780, 1000 + q); c.move_to(750, 1000 - q); c.line_to(810, 1000 - q); c.move_to(750, 1000 + q); c.line_to(810, 1000 + q); c.stroke()
        text(c, '\u00b1500', 38, 930, 1000, (255, 255, 255), a)
    text(c, 'Quyosh sirti', 42, 300, 1530, (255, 255, 255), face='Medium'); text(c, 'Yer yadrosi', 42, 780, 1530, (255, 255, 255), face='Medium'); text(c, 'eng issiq joyi', 38, 780, 1580, LAB, face='Medium')
def anvil(c, t, sg, gap, heat):
    """one diamond; tip at the origin, body towards +y (sg = -1 mirrors it upwards)"""
    c.save(); c.translate(540, 1080); c.scale(1, sg); c.translate(0, gap)
    c.new_path(); c.move_to(-118, 226); c.line_to(118, 226); c.line_to(205, 330); c.line_to(-205, 330); c.close_path(); lin(c, -205, 0, 205, 0, [(0, (.12, .14, .34, 1)), (.28, (.42, .47, .74, 1)), (.42, (.24, .28, .54, 1)), (.75, (.17, .20, .43, 1)), (1, (.09, .11, .28, 1))]); c.fill()
    rr(c, -215, 326, 430, 34, 8); lin(c, -215, 0, 215, 0, [(0, (.16, .18, .40, 1)), (.3, (.52, .57, .84, 1)), (.5, (.28, .32, .60, 1)), (1, (.11, .13, .32, 1))]); c.fill()
    P = [-150, -104, -38, 38, 104, 150]; Q = [-15, -11, -4, 4, 11, 15]; T = [-96, -66, -24, 24, 66, 96]; yg, yh, yt = 158, 168, 236; dk, lt = hexc('4A5496'), hexc('E4E9FF')
    def facet(pts, v, a):
        q = (dk * (1 - v) + lt * v).tolist(); c.new_path(); [c.line_to(*p) for p in pts]; c.close_path(); c.set_source_rgba(*q, a); c.fill_preserve(); c.set_source_rgba(.90, .93, 1, .34); c.set_line_width(1.3); c.stroke()
    for i in range(5):
        v = lambda k: .50 + .40 * math.sin(TAU * (t / 4.5 + .29 * i + k)); mx = (P[i] + P[i + 1]) / 2; mq = (Q[i] + Q[i + 1]) / 2
        facet([(Q[i], 0), (mq, 0), (mq * .4 + mx * .6, 100), (P[i], yg)], v(0), .60); facet([(mq, 0), (Q[i + 1], 0), (P[i + 1], yg), (mq * .4 + mx * .6, 100)], v(.31), .60); facet([(mq * .4 + mx * .6, 100), (P[i], yg), (P[i + 1], yg)], v(.6), .68)
        facet([(P[i], yh), (P[i + 1], yh), ((T[i] + T[i + 1]) / 2, yt)], v(.15), .64); facet([(P[i], yh), (T[i], yt), ((T[i] + T[i + 1]) / 2, yt)], v(.45), .60); facet([(P[i + 1], yh), (T[i + 1], yt), ((T[i] + T[i + 1]) / 2, yt)], v(.75), .60)
    c.rectangle(-150, yg, 300, yh - yg); c.set_source_rgba(.92, .95, 1, .72); c.fill()
    out = [(-15, 0), (15, 0), (150, yg), (150, yh), (96, yt), (-96, yt), (-150, yh), (-150, yg)]; c.save(); c.new_path(); [c.line_to(*p) for p in out]; c.close_path(); c.clip()
    rad(c, 0, -8, 270, [(0, (1, .78, .36, .95 * heat)), (.30, (1, .62, .20, .62 * heat)), (.6, (1, .52, .16, .28 * heat)), (1, (1, .45, .15, 0))]); c.paint(); q = ((t / 2.5) % 1) * 560 - 280
    lin(c, q - 60, 0, q + 60, 60, [(0, (.8, .88, 1, 0)), (.5, (.8, .88, 1, .30)), (1, (.8, .88, 1, 0))]); c.paint(); c.restore()
    c.set_operator(cairo.OPERATOR_OVER); c.new_path(); [c.line_to(*p) for p in out]; c.close_path(); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(2.6); c.set_source_rgba(.93, .95, 1, .90); c.stroke(); c.restore()
def scene_lab(c, t):
    gap = 8 + 16 * (1 - ss(t, 15.95, 16.5)); heat = ss(t, 16.55, 18.9); on = ss(t, 16.5, 16.75); glow(c, 540, 1080, 250 + 240 * heat, (.98, .52, .16), .10 + .62 * heat)
    for i in range(34): u = (i * .618 + (1 + i % 2) * t / 7.5) % 1; x = 80 + 920 * (i * .383 % 1); y = 1440 - 900 * u + 0; a = .32 * math.sin(math.pi * u); c.arc(x + 14 * math.sin(TAU * (u + i * .3)), y, 1.2 + 1.5 * (i * .71 % 1), 0, 7); c.set_source_rgba(.78, .84, 1, a); c.fill()
    anvil(c, t, -1, gap, heat); anvil(c, t, 1, gap, heat)
    # laser head and its thin beam
    c.save(); c.translate(150, 1080); rr(c, -104, -34, 84, 68, 10); lin(c, 0, -34, 0, 34, [(0, (.52, .57, .84, 1)), (.3, (.30, .34, .62, 1)), (1, (.11, .13, .32, 1))]); c.fill(); rr(c, -26, -17, 24, 34, 5); lin(c, 0, -17, 0, 17, [(0, (.80, .84, .98, 1)), (.4, (.42, .47, .74, 1)), (1, (.17, .20, .43, 1))]); c.fill(); c.arc(-74, -14, 5, 0, 7); c.set_source_rgba(*AMB, .35 + .65 * on); c.fill(); c.restore()
    if on > 0:
        x1 = 150 + 377 * ss(t, 16.5, 16.7)
        for w, a in ((22, .07), (12, .15), (5.5, .75), (2.2, .9)): c.set_line_width(w); c.set_line_cap(cairo.LINE_CAP_BUTT); c.set_source_rgba(1, .66, .24, a * on * (.90 + .10 * math.sin(TAU * t * 1.2))); c.move_to(150, 1080); c.line_to(x1, 1080); c.stroke()
        for j in range(6):
            x = 150 + ((j / 6 + t * .8) % 1) * 377
            if x < x1: glow(c, x, 1080, 15, (1, .85, .5), .8 * on)
        glow(c, 150, 1080, 40, (1, .75, .35), .6 * on); c.set_operator(cairo.OPERATOR_OVER)
    b = .5 + .5 * math.sin(TAU * t / 1.25); a = (hexc('B04A1E') * (1 - heat) + hexc('FFEDB8') * heat).tolist(); glow(c, 540, 1080, 40 + 80 * heat, (1, .66, .22), .25 + .60 * heat + .10 * b * heat); rr(c, 527, 1071.5, 26, 17, 7); c.set_line_width(4); c.set_source_rgb(.30, .12, .07); c.stroke_preserve(); c.set_source_rgb(*a); c.fill()
    if heat > .1:
        for i in range(18): u = (i * .618 + t * .9) % 1; k = TAU * i * .381; q = .25 * math.sin(k); d = 16 + 85 * u; X, Yy = 540 + d * (1 if math.cos(k) > 0 else -1), 1080 + d * q * .55; c.arc(X, Yy, 1.8 * (1 - .5 * u), 0, 7); c.set_source_rgba(1, .86, .54, (1 - u) * heat * .9); c.fill()
    text(c, 'laboratoriya tajribasi, sxema', 40, 540, 1500, LAB, face='Medium')


# ---------- assembly
def draw(t):
    t = t % DUR; k = max(i for i in range(7) if t >= SC[i] - 1e-6); nm = ('sky', 'crust', 'sky', 'sky', 'sky', 'lab', 'sky')[k]; f = S[nm].copy(); p = 0; cy, R = 1220., 320.; far = 0
    if k == 6: cy, R = view7(t); far = cl((R - 420) / 700)
    if k in (0, 6): planet(f, t, 540, cy, R, 3, far)
    elif k == 1: f += S['cglow'] * (.80 + .30 * math.sin(TAU * t / 2.5))
    elif k == 2: p = dive(f, t)
    elif k == 3: planet(f, t, 540, 1120, 1731, 1, 1.)
    elif k == 4: planet(f, t, 780, 820, 105)
    f = f * S['vig']; o = np.empty((H, W, 4), np.uint8); f = f * 255 + S['dith'] + .5; o[..., :3] = np.clip(f, 0, 255)[..., ::-1]; o[..., 3] = 255
    s = cairo.ImageSurface.create_for_data(o, cairo.FORMAT_RGB24, W, H, W * 4); c = cairo.Context(s)
    if k in (0, 6):
        c.save(); c.rectangle(0, 0, W, H); c.new_sub_path(); c.arc(540, cy, R + 14, 0, 7); c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); c.clip(); stars(c, t); c.restore(); sparks(c, t, 540, cy, R, 1, far); q = R / 320
        if cy - R + 2 * q > -10: person(c, 540, cy - R + 2 * q, q, t)
        text(c, 'sxema: odam kattalashtirilgan', 40, 540, 1592, LAB, 1 if k == 0 else ease((t - 21.2) / .3), face='Medium')
    elif k == 1: scene_drill(c, t)
    elif k == 2: scene_dive(c, t, p)
    elif k == 3: sparks(c, t, 540, 1120, 1731, .5, .8); backing(c, 190, 1518, 890, 1562, .74, 20); text(c, 'eng issiq joyi: ichki yadro chegarasi', 40, 540, 1540, (255, 255, 255), face='Medium')
    elif k == 4: stars(c, t); scene_bars(c, t)
    elif k == 5: scene_lab(c, t)
    text(c, 'Ajabo', 34, 540, 156, (255, 255, 255), .55); caption(c, k)                                   # captions change exactly on the cuts and at the loop
    sub_badge(c, t, 6.6, 8.8, 7.6, 540, 640, 38); like_badge(c, t, 16.8, 18.6, 17.6, 168, 720, 50); sub_badge(c, t, 19.8, 21.8, None, 540, 585, 46)
    s.flush(); return o



# ---------- audio
def audio():
    import wave, re
    SR = 48000; n = int(SR * DUR); t = np.arange(n) / SR; r = np.random.default_rng(3); dry = np.zeros((2, n)); wet = np.zeros((2, n)); q = lambda f: round(f * DUR) / DUR; m = lambda k: 440 * 2 ** ((k - 69) / 12)
    def ease_v(z): return z * z * (3 - 2 * z)
    def env(a, b, fa=1.2, fb=None): fb = fb or fa; u = (t - a + fa / 2) % DUR; L = b - a + fa / 2 + fb / 2; return np.sin(np.clip(u / fa, 0, 1) * np.pi / 2) * np.sin(np.clip((L - u) / fb, 0, 1) * np.pi / 2)
    # pad: one chord per scene; scene 7's last second and scene 1 share a chord, so the loop point lies inside a held sound
    for a, b, ns, g in ((-1.5, 2.8, (38, 45, 50, 57, 62, 66), 1.), (2.8, 6.0, (35, 47, 54, 59), .78), (6.0, 9.3, (40, 47, 52, 55), .62), (9.45, 12.6, (38, 45, 50, 57, 62, 66, 69), 1.30), (12.6, 16.0, (43, 50, 57, 59), .60), (16.0, 19.2, (40, 52, 59, 62, 66), .95), (19.2, 21.0, (45, 52, 57, 62), .62)):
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
    sec = lambda L: np.arange(int(L * SR)) / SR
    F = np.fft.rfft(r.standard_normal(n)); fr = np.fft.rfftfreq(n, 1 / SR)
    def band(lo, hi, wd=.45): w = np.fft.irfft(F * np.exp(-(np.log(np.maximum(fr, 5) / math.sqrt(lo * hi)) / wd) ** 2), n); return w / w.std()
    w = band(70, 160, .5)                                                     # the deep: a low rumble breathing with the glow
    g = (.010 + .022 * env(6.2, 12.5, 1.4)) * (.75 + .25 * np.sin(TAU * 9 * t / DUR)); dry[0] += w * g; dry[1] += np.roll(w, 1300) * g
    x = sec(1.6); put((np.sin(TAU * (52 * x + 14 * (1 - np.exp(-x * 9)) / 9)) + .35 * np.sin(TAU * 104 * x)) * np.minimum(x / .035, 1) * np.exp(-x * 3.2) * np.clip((1.6 - x) / .2, 0, 1), .3, 0, .42, .7)      # soft pulse
    x = sec(1.62); f0 = 74 + 10 * x / 1.6; ph = TAU * np.cumsum(f0) / SR; y = sum(np.sin(h * ph) / h ** 1.25 for h in range(1, 7)) * (.72 + .28 * np.sin(TAU * 13 * x)); no = np.convolve(r.standard_normal(len(x)), np.ones(24) / 24, 'same'); put((y + 1.6 * no) * np.minimum(x / .22, 1) * np.clip((1.62 - x) / .04, 0, 1), 3.0, 0, .075, .4)       # drill
    x = sec(.6); put((np.sin(TAU * (58 * x + 40 * (1 - np.exp(-x * 30)) / 30)) + .5 * np.convolve(r.standard_normal(len(x)), np.ones(40) / 40, 'same')) * np.exp(-x * 9) * np.minimum(x / .004, 1), 4.6, 0, .34, .5); put(bellk(66, 1.6, .3), 4.68, .2, .045, 1.2)
    put(glide(3.45, 1500, 150, .22), 6.0, -.35, .145, .7, .25)                # the dive
    x = sec(3.3); f = 196 * (82 / 196.) ** (x / 3.3); put(np.sin(TAU * np.cumsum(f) / SR) * np.sin(np.pi * x / 3.3) ** 1.2, 6.05, 0, .085, .8)
    x = sec(1.4); put(np.sin(TAU * (49 * x + 10 * (1 - np.exp(-x * 12)) / 12)) * np.minimum(x / .02, 1) * np.exp(-x * 3.4), 9.4, 0, .34, .6)
    for j, k in enumerate((50, 57, 62, 66, 69, 74, 78)): put(bellk(k, 3.2, .35), 9.4 + .03 * j, -.45 + .15 * j, .058, 1.)                      # landing: warm full chord
    for i in range(14): put(bellk((78, 81, 86, 85, 90, 88, 93)[i * 3 % 7], 1.6, .3), 9.9 + 2.5 * (i + r.uniform(-.25, .25)) / 13, r.uniform(-.75, .75), .013 * r.uniform(.6, 1.1), 1.8)      # shimmer
    x = sec(2.9); e = ease_v(np.clip((x - .05) / 1.2, 0, 1)); s_ = lambda f1: TAU * np.cumsum(220 * (f1 / 220.) ** e) / SR; am = np.minimum(x / .12, 1) * np.where(x < 1.25, 1, np.exp(-(x - 1.25) * 2.0)) * np.clip((2.9 - x) / .3, 0, 1)
    for f1, pan in ((440., -.45), (445., .45)): p_ = s_(f1); put((np.sin(p_) + .30 * np.sin(2 * p_) + .10 * np.sin(3 * p_)) * am, 12.65, pan, .068, .9)              # two bars, two notes that end almost together
    put(bellk(76, 1.8, .4), 14.0, .3, .05, 1.2)
    for k, at, g_ in ((88, 16.0, .040), (83, 16.05, .040), (95, 16.1, .016), (90, 17.95, .018)): put(bellk(k, 2.8, 1.1), at, .1, g_, 1.4)       # glass
    x = sec(3.0); u = np.clip((x - .4) / 2.3, 0, 1); ph = TAU * np.cumsum(82.4 + 1.2 * np.sin(TAU * .8 * x)) / SR; put(sum(np.sin(h * ph) / h ** 1.5 for h in range(1, 6)) * u ** 1.4 * np.clip((3.0 - x) / .08, 0, 1), 16.2, 0, .095, .5)              # the glow grows
    put(click(), 7.6, 0, .16, .3); put(bellk(85, .5, .3), 17.6, -.5, .09, .6)
    put(glide(2.4, 200, 1700, .16), 19.2, .25, .15, .8, -.25); x = sec(2.3); put(np.sin(TAU * np.cumsum(98 * (220 / 98.) ** (x / 2.3)) / SR) * np.sin(np.pi * x / 2.3) ** 1.3, 19.2, 0, .06, .9)
    for k, at in ((74, 21.35), (69, 21.75), (66, 22.15)): put(bellk(k, 2.8, .4), at, 0, .036, 1.1)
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
    make_tex(); make_bg(); make_dive()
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
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', D + 'segs.txt', '-i', D + 'audio.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', '14', '-aq-mode', '3', '-maxrate', '10M', '-bufsize', '14M', '-g', '60', '-pix_fmt', 'yuv420p', *COL, '-r', str(FPS), '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', str(DUR), '-movflags', '+faststart', OUT], check=True); print('DONE', round(time.time() - T0), flush=True)
