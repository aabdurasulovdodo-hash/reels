# -*- coding: utf-8 -*-
"""Ajabo Short: Nega temir yog‘ochdan sovuqroq tuyuladi.   usage: render.py audio | still T [T..] | video | sheet   (audio first, then video)
needs gcc and pycairo + opencv-python-headless + scipy + Pillow:  PYTHONPATH=/tmp/yt/libs
Hands, bars and table are one 3D model (sahna.py) drawn by a small ray marcher (nur.c); window, labels, heat dots and badges are cairo."""
import sys, os, math, subprocess
if len(sys.argv) > 1 and sys.argv[1] == 'part': os.environ['OMP_NUM_THREADS'] = '1'
import numpy as np, cairo, cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
import sahna as Z

W, H, FPS, DUR = 1080, 1920, 30, 26.0
N = int(FPS * DUR); D = Z.D; TAU = 2 * math.pi
OUT = os.path.join(Z.HERE, '2026-12-27_temir.mp4')
FONT = '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
SC = [0, 3.0, 6.2, 9.6, 13.0, 16.6, 19.8, 23.0, 26.0]
CAPS = ["Nega temir|yog‘ochdan|*sovuqroq* tuyuladi?", "Ikkalasi *bir xil*|*sovuq xonada*|uzoq turgan", "Termometrda|harorati *bir xil*", "Qo‘limiz esa|ulardan *issiqroq*",
        "Temir qo‘l issig‘ini|*tez* olib ketadi", "Yog‘och esa|ancha *sekin*", "Issiqlik tez ketsa,|qo‘l buni *sovuq*|deb sezadi", "Harorati bir xil|bo‘lsa…"]
AMB, COB = (1., .70, .24), (.22, .46, 1.0)
RED, DARK, WHITE, GOLD = (.94, .12, .17), (.16, .18, .22), (1, 1, 1), (1.0, .77, .28)


# ---------- helpers
def cl(x, a=0., b=1.): return max(a, min(b, x))
def ss(t, a, b):
    x = cl((t - a) / (b - a)); return x * x * x * (x * (6 * x - 15) + 10)
def ease(x): x = cl(x); return x * x * (3 - 2 * x)
def lerp(a, b, x): return a + (b - a) * x
def keys(t, *ks):
    v = ks[0]
    for a, b, nv in ks[1:]: v = lerp(v, nv, ss(t, a, b))
    return v
def surf_pm(rgb, a=None):                  # premultiplied sRGB float + alpha -> cairo surface
    h, w = rgb.shape[:2]; o = np.empty((h, w, 4), np.uint8); a = np.ones((h, w), np.float32) if a is None else a
    o[..., :3] = np.clip(rgb[..., ::-1], 0, 1) * 255 + .5; o[..., 3] = np.clip(a, 0, 1) * 255 + .5
    return cairo.ImageSurface.create_for_data(o, cairo.FORMAT_ARGB32, w, h, w * 4)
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
def text_img(lines, size, col=(255, 255, 255), acc=(255, 180, 62), lh=1.16, maxw=896):
    while True:
        f = ImageFont.truetype(FONT, size); ws = [f.getlength(l.replace('*', '')) for l in lines]
        if max(ws) <= maxw: break
        size -= 1
    pad = 60; h = int(size * lh * len(lines)) + 2 * pad; w = int(max(ws)) + 2 * pad; im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        x = (w - ws[i]) / 2; y = pad + int(size * lh * i) + int(size * .93)
        for k, part in enumerate(l.split('*')):
            if part: d.text((x, y), part, font=f, fill=(acc if k % 2 else col) + (255,), anchor='ls'); x += f.getlength(part)
    a = np.asarray(im).astype(np.float32) / 255; sa = np.clip(gaussian_filter(a[..., 3], 12) * .9 + gaussian_filter(a[..., 3], 3) * .5, 0, .85) * (1 - a[..., 3])
    return surf_pm(a[..., :3] * a[..., 3:] + np.array([.02, .03, .10], np.float32) * sa[..., None], a[..., 3] + sa), w, h, size
_tc = {}
def text(c, s, size, x, y, col=(255, 255, 255), al=1.):
    if al <= .003: return
    k = (s, size, col)
    if k not in _tc: _tc[k] = text_img([s], size, col)
    sf, w, h, _ = _tc[k]; c.set_source_surface(sf, round(x - w / 2), round(y - h / 2)); c.paint_with_alpha(al)


# ---------- the room: wall, night window, snow
WX0, WX1, WY0, WY1 = 286, 794, 652, 962      # glass area
TBL = 1010                                   # far edge of the table on screen
def fbm(h, w, sig, seed):
    r = np.random.default_rng(seed); o = np.zeros((h, w)); amp = 1
    while sig > 1.2: n = gaussian_filter(r.standard_normal((h, w)), sig); o += amp * n / n.std(); amp *= .55; sig /= 2
    return o / o.std()
def pine(c, x, y, h, col, snow):
    for i in range(4):
        w = h * (.16 + .085 * i); y0 = y - h + h * .20 * i; y1 = y0 + h * .36
        c.move_to(x, y0); c.curve_to(x + w * .3, y0 + (y1 - y0) * .6, x + w * .7, y1 - 4, x + w, y1); c.curve_to(x + w * .3, y1 + 5, x - w * .3, y1 + 5, x - w, y1); c.curve_to(x - w * .7, y1 - 4, x - w * .3, y0 + (y1 - y0) * .6, x, y0); c.set_source_rgb(*col); c.fill()
        c.move_to(x, y0); c.curve_to(x + w * .3, y0 + (y1 - y0) * .6, x + w * .7, y1 - 4, x + w, y1); c.curve_to(x + w * .4, y1 - 9, x + w * .1, y0 + (y1 - y0) * .6, x, y0); c.set_source_rgba(*snow, .75); c.fill()
def outside():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    lin(c, 0, WY0, 0, WY1, [(0, (.045, .075, .235, 1)), (.55, (.11, .17, .40, 1)), (1, (.24, .31, .56, 1))]); c.paint()
    glow(c, 410, 730, 210, (.62, .72, 1), .42); rad(c, 410, 730, 27, [(0, (1, .99, .94, 1)), (.88, (.93, .94, .95, 1)), (1, (.8, .86, 1, 0))]); c.arc(410, 730, 27, 0, 7); c.fill()
    for y0, amp, ph, col in ((868, 26, .4, (.16, .22, .46)), (898, 20, 2.1, (.27, .34, .60)), (932, 12, 4.0, (.50, .57, .82))):
        c.move_to(0, H)
        for x in range(200, 900, 8): c.line_to(x, y0 + amp * math.sin(x / 95 + ph) + amp * .4 * math.sin(x / 37 + ph * 3))
        c.line_to(900, H); c.close_path(); lin(c, 0, y0 - 30, 0, y0 + 90, [(0, (*[v * 1.12 for v in col], 1)), (1, (*[v * .72 for v in col], 1))]); c.fill()
        if y0 == 868:
            for i in range(26): pine(c, 270 + i * 21 + 7 * math.sin(i * 5), 878 + 8 * math.sin(i * 3.1), 34 + 10 * math.sin(i * 7), (.075, .115, .29), (.30, .38, .64))
        if y0 == 898:
            for x, h in ((318, 98), (366, 74), (742, 118), (786, 90), (690, 66)): pine(c, x, 922, h, (.045, .075, .20), (.52, .60, .86))
            glow(c, 583, 892, 60, AMB, .45); c.rectangle(556, 878, 56, 34); c.set_source_rgb(.10, .10, .22); c.fill(); c.move_to(546, 880); c.line_to(584, 852); c.line_to(622, 880); c.close_path(); c.set_source_rgb(.72, .78, .95); c.fill()
            for x in (566, 589): c.rectangle(x, 887, 13, 14); c.set_source_rgb(1, .76, .36); c.fill()
    return s
def wall():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); g = np.exp(-(((x - 540) / 520) ** 2 + ((y - 800) / 430) ** 2)); im = np.array([.026, .031, .092], np.float32) + np.array([.055, .068, .150], np.float32) * g[..., None]
    im += np.array([.075, .042, .018], np.float32) * np.exp(-(((x + 60) / 520) ** 2 + ((y - 760) / 420) ** 2))[..., None]
    im *= (1 + .045 * np.sin(x / 30 * math.pi) + .035 * fbm(H // 4, W // 4, 20, 3).repeat(4, 0).repeat(4, 1)[:H, :W])[..., None]; s = surf_pm(im.astype(np.float32)); c = cairo.Context(s)
    # soft shadow and frame of the window (glass is punched out)
    F = 20
    for i in range(14): rr(c, WX0 - F - i * 2 + 5, WY0 - F - i * 2 + 10, WX1 - WX0 + 2 * F + 4 * i, WY1 - WY0 + 2 * F + 4 * i, 10 + i * 2); c.set_source_rgba(.005, .01, .04, .035); c.fill()
    lin(c, WX0, WY0 - F, WX1, WY1, [(0, (.30, .33, .52, 1)), (.5, (.20, .23, .41, 1)), (1, (.15, .17, .33, 1))]); rr(c, WX0 - F, WY0 - F, WX1 - WX0 + 2 * F, WY1 - WY0 + 2 * F, 6); c.fill()
    c.set_operator(cairo.OPERATOR_CLEAR); mx, my = 540, 772
    for a, b in ((WX0, mx - 8), (mx + 8, WX1)):
        for p, q in ((WY0, my - 6), (my + 6, WY1)): c.rectangle(a, p, b - a, q - p); c.fill()
    c.set_operator(cairo.OPERATOR_OVER)
    for a, b in ((WX0, mx - 8), (mx + 8, WX1)):
        for p, q in ((WY0, my - 6), (my + 6, WY1)):
            c.set_line_width(3); c.set_source_rgba(.02, .03, .10, .75); c.move_to(a + 1, q); c.line_to(a + 1, p + 1); c.line_to(b, p + 1); c.stroke(); c.set_source_rgba(.55, .62, .92, .5); c.move_to(b - 1, p); c.line_to(b - 1, q - 1); c.line_to(a, q - 1); c.stroke()
            c.save(); c.rectangle(a, p, b - a, q - p); c.clip(); lin(c, a, q, b, p, [(0, (1, 1, 1, 0)), (.52, (1, 1, 1, 0)), (.55, (1, 1, 1, .055)), (.72, (1, 1, 1, .035)), (.74, (1, 1, 1, 0)), (1, (1, 1, 1, 0))]); c.paint(); c.restore()
    # sill
    for i in range(10): c.rectangle(WX0 - 46, WY1 + 34, WX1 - WX0 + 92, 3 * i); c.set_source_rgba(0, 0, .03, .06); c.fill()
    lin(c, 0, WY1 + 10, 0, WY1 + 40, [(0, (.42, .47, .72, 1)), (.35, (.27, .31, .52, 1)), (.4, (.17, .20, .37, 1)), (1, (.11, .13, .27, 1))]); rr(c, WX0 - 46, WY1 + 10, WX1 - WX0 + 92, 28, 4); c.fill()
    # curtains and rod
    for sd in (-1, 1):
        x0 = 540 + sd * 246; x1 = 540 + sd * 352; m = 7
        c.move_to(x0, 622); c.curve_to(x0 - sd * 4, 760, x0 + sd * 30, 860, x0 + sd * 34, 1030); c.line_to(x1 + sd * 10, 1030); c.curve_to(x1, 860, x1, 760, x1, 622); c.close_path(); c.set_source_rgb(.085, .095, .245); c.fill_preserve(); c.save(); c.clip()
        for i in range(m + 1):
            xt = lerp(x0, x1, i / m); xb = lerp(x0 + sd * 30, x1 + sd * 10, i / m); w = 9
            for a, dx, col in ((.55, 0, (.17, .20, .42)), (.6, sd * 9, (.025, .03, .11))):
                for j in range(5): c.move_to(xt + dx, 620); c.curve_to(xt + dx, 760, xb + dx, 860, xb + dx, 1030); c.set_line_width(w * (1 - j / 5)); c.set_source_rgba(*col, a * .28); c.stroke()
        c.restore()
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(11); c.set_source_rgb(.10, .11, .24); c.move_to(168, 622); c.line_to(912, 622); c.stroke(); c.set_line_width(3); c.set_source_rgba(.50, .56, .85, .7); c.move_to(168, 619); c.line_to(912, 619); c.stroke()
    for x in (164, 916): rad(c, x, 622, 13, [(0, (.55, .6, .88, 1)), (1, (.12, .14, .30, 1))]); c.arc(x, 622, 12, 0, 7); c.fill()
    # small plant on the sill
    for k, (a, l) in enumerate(((-62, 62), (-34, 80), (-8, 92), (18, 86), (44, 72), (68, 54))):
        c.save(); c.translate(716, 936); c.rotate(math.radians(a)); g = .30 + .08 * (k % 3); c.move_to(0, 0); c.curve_to(-13, -l * .4, -9, -l * .8, 0, -l); c.curve_to(9, -l * .8, 13, -l * .4, 0, 0); lin(c, -10, 0, 10, 0, [(0, (.16, g + .10, .36, 1)), (.5, (.09, g * .8, .28, 1)), (1, (.05, g * .5, .20, 1))]); c.fill(); c.restore()
    c.move_to(690, 930); c.line_to(742, 930); c.line_to(735, 974); c.line_to(697, 974); c.close_path(); lin(c, 690, 0, 742, 0, [(0, (.56, .44, .42, 1)), (.45, (.36, .27, .33, 1)), (1, (.15, .12, .24, 1))]); c.fill(); rr(c, 686, 926, 60, 11, 4); lin(c, 686, 0, 746, 0, [(0, (.66, .52, .48, 1)), (1, (.20, .16, .28, 1))]); c.fill()
    return s
_r = np.random.default_rng(5)
SNOW = [(_r.uniform(270, 810), _r.uniform(0, 360), int(_r.integers(2, 4)) + (j > 90), _r.uniform(1.3, 2.4) + (j > 90) * 1.7, _r.uniform(.45, .95), _r.uniform(0, TAU), int(_r.integers(2, 6)), _r.uniform(5, 15)) for j in range(130)]
def room(c, t):
    c.save(); c.rectangle(WX0 - 4, WY0 - 4, WX1 - WX0 + 8, WY1 - WY0 + 8); c.clip(); c.set_source_surface(OUTS, 0, 0); c.paint(); p = t / DUR
    for x, y, k, r, a, ph, wv, am in SNOW:
        yy = WY0 - 25 + (y + k * p * 360) % 360; xx = x + am * math.sin(TAU * wv * p + ph); rad(c, xx, yy, r * 1.5, [(0, (.95, .97, 1, a)), (.5, (.93, .96, 1, a * .75)), (1, (.9, .95, 1, 0))]); c.arc(xx, yy, r * 1.5, 0, 7); c.fill()
    c.restore(); c.set_source_surface(WALL, 0, 0); c.paint()


# ---------- 3D parts
S, PIT, OY = 19.5, 42, 1330                  # px per cm, camera pitch, screen y of the world origin
BX = 11.6; BARS = [(-BX, 0, 2.6, 10, 7, 2.6, .28), (BX, 0, 2.6, 10, 7, 2.6, .28)]; TOP = 5.2; POOL = (0, -1, 25, .08)
SX0, SY0, SW_, SH_ = 340, 60, 900, 1420     # hand sprite canvas: left margin, top y, size (left hand; the right one is its mirror box)
def bx(X, Y, Zc): r = math.radians(PIT); return 540 + S * X, OY - S * (Y * math.sin(r) + Zc * math.cos(r))
def place(sd, p, rest_clip=False):
    deg = -90 + 30 * (-sd); f = np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))]); o = np.array([sd * BX, .9]) - f * 8.4
    Z.hand(L3, p, Z.basis(deg), (o[0], o[1], TOP), flip=1 if sd < 0 else -1, clip=TOP if rest_clip else None, armyaw=-13)
def cached(name, fn):
    f = f'{D}{L3.tag}_{MODEL}_{name}.npy'
    if os.path.exists(f):
        try: return np.load(f)
        except Exception: pass
    a = fn(); tmp = f'{f}.{os.getpid()}.npy'; np.save(tmp, a); os.replace(tmp, f); return a
NP = 40
_sp = {}
def sprite(sd, p):
    i = round(cl(p) * NP)
    if (sd, i) not in _sp:
        def mk():
            place(sd, i / NP, i == 0); Z.scene(L3, 1, (), 0, 0, POOL); cx = 540 + SX0 if sd < 0 else 540 - (W + SX0 - SW_); o, _ = Z.render(L3, SW_, SH_, cx, OY - SY0, S, PIT, 2)
            a = o[..., 6:]; rgb = Z.tone((o[..., :3] + o[..., 3:6]) / np.maximum(a, 1e-3)) * a; return (np.concatenate([rgb[..., ::-1], a], 2) * 255 + .5).astype(np.uint8)
        a = np.ascontiguousarray(cached(f'hand{sd}_{i}_{SH_}_y30_13', mk)); _sp[sd, i] = cairo.ImageSurface.create_for_data(a, cairo.FORMAT_ARGB32, SW_, SH_, SW_ * 4)
        if len(_sp) > 60: _sp.pop(next(iter(_sp)))
    return _sp[sd, i]
def sprite_xy(sd): return (-SX0 if sd < 0 else W + SX0 - SW_), SY0
HOV = 5.4
def pose(t):   # (withdraw 0..1, lift 0..1, finger pose 0..1); closes at 26 s
    bob = .5 - .5 * math.cos(TAU * 7 * t / DUR); wd = keys(t, 0, (3.1, 4.45, 1), (9.75, 10.85, 0)); up = keys(t, 1, (10.2, 11.25, 0), (23.55, 25.35, 1)); return wd, up * (1 - .10 * bob * (1 - wd)), ss(up, 0, .9) * (1 - .06 * bob)
def offset(sd, wd, up): w = 32 * wd; return np.array([sd * .78 * w, .46 * w, HOV * up + .50 * w])
SHS = 4
def table_rgb(t):
    """lit table + bars with the shadows of both hands at time t -> uint8 BGRA surface, rows TBL-10 .. H"""
    wd, up, p = pose(t)
    if wd > .999: return TAB0
    k = None
    for sd in (-1, 1):
        place(sd, round(p * NP) / NP); Z.scene(L3, 1, (), 0, 0, POOL); q = Z.cast(L3, TPOS, offset(sd, wd, up)); k = q if k is None else k * q
    k = cv2.GaussianBlur(k, (0, 0), .6); k = cv2.resize(k, (W, TABH), interpolation=cv2.INTER_CUBIC); k = np.clip(k, 0, 1); return tab_surf(TA * k[..., 1:] + TK * k[..., :1])
def tab_surf(lin_): return surf_pm((Z.tone(lin_ / np.maximum(TAL, 1e-3)) * TVIG + DITH[:TABH]) * TAL, TAL[..., 0])

# cutaway layer: S2 px per cm, both blocks side by side
S2, PIT2, LW, LH, LOY = 41, 24, 2214, 2300, 900; BX2 = 12.0; CB = [(-BX2, 3.0, 2.6, 10.5, 7, 2.6, .12), (BX2, 3.0, 2.6, 10.5, 7, 2.6, .12)]
FT = LOY - S2 * (-4 * math.sin(math.radians(PIT2)) + 5.2 * math.cos(math.radians(PIT2))); FB = LOY + S2 * 4 * math.sin(math.radians(PIT2))      # section face, top and bottom in layer px
def cut_hand(sd): Z.hand(L3, 0, Z.basis(-8 if sd < 0 else 188), (sd * (BX2 + 8.2), 1.35, 5.2), flip=1 if sd < 0 else -1, clip=5.2, rise=24)
def make_cut():
    pl = (0, 0, 30, .10); Z.scene(L3, 0, CB, 1, 1, pl); o, _ = Z.render(L3, LW, LH, LW / 2, LOY, S2, PIT2, 1, 15); m = np.zeros((LH, LW, 2), np.float32); hw = LW // 2
    for sd in (-1, 1):
        cut_hand(sd); Z.scene(L3, 1, CB, 1, 1, pl); x0 = 0 if sd < 0 else hw; h = 1080; q, p = Z.render(L3, hw, h, LW / 2 - x0, LOY, S2, PIT2, 2, 15); o[:h, x0:x0 + hw] = q; m[:h, x0:x0 + hw, 0] = p[..., 3] == 0; m[:h, x0:x0 + hw, 1] = (p[..., 3] == 0) | (p[..., 3] == 1)
    return np.concatenate([o, m], 2).astype(np.float16)


def setup():
    global L3, MODEL, OUTS, WALL, TA, TK, TAL, TPOS, TABH, TAB0, TVIG, DITH, CUT, GLOWC, RING, CAPI, GLOWT, GRAIN
    L3 = Z.lib(); import hashlib; MODEL = hashlib.md5(open(Z.HERE + '/sahna.py', 'rb').read()).hexdigest()[:6]
    OUTS, WALL = outside(), wall(); CAPI = [text_img(x.split('|'), 96) for x in CAPS]; print('caption sizes', [z[3] for z in CAPI], 'widths', [z[1] - 120 for z in CAPI], flush=True)
    DITH = np.random.default_rng(9).uniform(-.5, .5, (H, W, 1)).astype(np.float32) / 255 * 1.6; TABH = H - (TBL - 10)
    def tab(): Z.scene(L3, 0, BARS, 1, 0, POOL); return np.concatenate(Z.render(L3, W, TABH, 540, OY - (TBL - 10), S, PIT, 2, 24.5), 2)
    a = cached('table', tab); TA, TK, TAL, pos = a[..., :3], a[..., 3:6], a[..., 6:7], a[..., 7:]; TPOS = np.ascontiguousarray(pos[SHS // 2::SHS, SHS // 2::SHS]); TPOS[TPOS[..., 3] < 0] = 0; TPOS[..., 3] = 1
    y, x = np.mgrid[TBL - 10:H, 0:W].astype(np.float32); TVIG = (1 - .62 * np.clip((y - 1430) / 520, 0, 1) ** 1.2 - .25 * np.clip(np.abs(x - 540) / 540, 0, 1) ** 3)[..., None]; TAB0 = tab_surf(TA + TK)
    a = cached(f'cut3_{PIT2}', make_cut).astype(np.float32); al = a[..., 6:7]; y, x = np.mgrid[0:LH, 0:LW].astype(np.float32); v = 1 - .75 * np.clip((y - LOY - 60) / 1150, 0, 1) ** .8; rgb = Z.tone((a[..., :3] + a[..., 3:6]) / np.maximum(al, 1e-3)) * v[..., None]
    rgb *= np.where(((a[..., 7] + a[..., 8] < .5) & ((y > FB) | ((np.abs(np.abs(x - LW / 2) - S2 * BX2) > S2 * 10.5) & (y > 400))))[..., None], np.array([.60, .64, .80], np.float32), 1); edge = np.exp(-((y - FT - 1) / 2.2) ** 2) * (np.abs(np.abs(x - LW / 2) - S2 * BX2) < S2 * 10.4) * (1 - cv2.GaussianBlur(np.minimum(a[..., 7] + a[..., 8], 1), (0, 0), 1.2)); rgb += (np.array([.80, .85, 1], np.float32) - rgb) * (.55 * edge)[..., None]; rgb += np.random.default_rng(4).uniform(-.5, .5, (LH, LW, 1)).astype(np.float32) / 255 * 1.6; CUT = [surf_pm(rgb * al, al[..., 0])]; h2 = cv2.resize(rgb * al, (LW // 2, LH // 2), interpolation=cv2.INTER_AREA); CUT.append(surf_pm(h2, cv2.resize(al[..., 0], (LW // 2, LH // 2), interpolation=cv2.INTER_AREA)))
    GLOWC, RING = {}, {}
    for i, sd in enumerate((-1, 1)):
        sl = slice(0, LW // 2) if i == 0 else slice(LW // 2, LW); m = np.zeros((LH, LW), np.float32); m[:, sl] = cv2.GaussianBlur(a[..., 7], (0, 0), 1.6)[:, sl]; f = np.zeros((LH, LW), np.float32)
        cx = LW / 2 + sd * S2 * BX2
        for dx, dy, rx, ry, g in ((-120, -52, 250, 95, 1.), (150, -48, 230, 60, .62)): f += g * np.exp(-(((x - cx + sd * dx * -1 * -1) / rx) ** 2 + ((y - FT - dy) / ry) ** 2))
        f = np.clip(f, 0, 1) * m; GLOWC[sd] = surf_pm(np.array([1, .55, .12], np.float32) * (f * .78)[..., None], f * .78)
        mm = np.zeros((LH, LW), np.uint8); mm[:, sl] = (a[..., 8] > .5)[:, sl]; big = cv2.dilate(mm, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (23, 23))).astype(np.float32); ring = cv2.GaussianBlur(big, (0, 0), 1.5) * (1 - cv2.GaussianBlur(mm.astype(np.float32), (0, 0), 1.2)); halo = cv2.GaussianBlur(big, (0, 0), 16) * (1 - mm) * .55; q = np.clip(ring + halo, 0, 1); col = np.array(COB if sd < 0 else AMB, np.float32); RING[sd] = surf_pm(col * q[..., None], q)
    GLOWT = {}
    for sd in (-1, 1):
        s = sprite(sd, 0); al = np.ndarray((SH_, SW_, 4), np.uint8, s.get_data())[..., 3].astype(np.float32) / 255; y, x = np.mgrid[0:SH_, 0:SW_].astype(np.float32); ox, oy = sprite_xy(sd); X0, Y0 = bx(sd * BX, 1.6, TOP); f = np.exp(-(((x + ox - X0 - sd * 18) / 105) ** 2 + ((y + oy - Y0) / 92) ** 2)) * al * .80; GLOWT[sd] = surf_pm(np.array([1, .58, .14], np.float32) * f[..., None], f)


# ---------- thermometers
def level(t): return 10 + 11 * (1 - ss(t, 6.35, 7.4)) + .0     # one function drives both columns
TY = lambda T: 1392 - 8.6 * T
def thermo(c, x, T, al):
    if al <= .003: return
    c.push_group(); y0, y1, w = 1146, 1458, 78
    for i in range(12): c.save(); c.translate(x + 7, y1 - 2); c.scale(1, .22); c.arc(0, 0, 34 + 3.2 * i, 0, 7); c.restore(); c.set_source_rgba(0, 0, .02, .07); c.fill()
    for i in range(8): rr(c, x - w / 2 + 3 - i + 5, y0 - i + 7, w - 6 + 2 * i, y1 - y0 + 2 * i - 6, 18 + i); c.set_source_rgba(0, 0, .03, .055); c.fill()
    rr(c, x - w / 2, y0, w, y1 - y0, 18); lin(c, x - w / 2, 0, x + w / 2, 0, [(0, (.97, .95, .92, 1)), (.55, (.86, .86, .90, 1)), (1, (.62, .64, .76, 1))]); c.fill_preserve(); lin(c, 0, y0, 0, y1, [(0, (1, 1, 1, .25)), (.4, (1, 1, 1, 0)), (1, (.10, .10, .25, .30))]); c.fill()
    rr(c, x - w / 2 + 2, y0 + 2, w - 4, y1 - y0 - 4, 16); c.set_line_width(2); c.set_source_rgba(1, 1, 1, .55); c.stroke()
    c.set_line_cap(cairo.LINE_CAP_BUTT)
    for k in range(-1, 14):
        y = TY(k * 2); big = k % 5 == 0; c.set_line_width(3.4 if big else 2); c.set_source_rgba(.13, .15, .30, .95 if big else .6); c.move_to(x + 15, y); c.line_to(x + (33 if big else 25), y); c.stroke()
    # glass tube, bulb and column
    rr(c, x - 10, y0 + 16, 20, 1424 - y0 - 16, 10); lin(c, x - 10, 0, x + 10, 0, [(0, (.40, .44, .60, 1)), (.35, (.80, .84, .94, 1)), (.7, (.62, .66, .80, 1)), (1, (.32, .35, .52, 1))]); c.fill()
    yl = TY(T); rr(c, x - 6, yl, 12, 1428 - yl, 3); lin(c, x - 6, 0, x + 6, 0, [(0, (.93, .50, .08, 1)), (.4, (1, .78, .32, 1)), (1, (.80, .36, .03, 1))]); c.fill()
    g = cairo.RadialGradient(x - 6, 1418, 2, x, 1424, 20); g.add_color_stop_rgb(0, 1, .90, .62); g.add_color_stop_rgb(.45, 1, .66, .18); g.add_color_stop_rgb(1, .72, .30, .02); c.set_source(g); c.arc(x, 1424, 19, 0, 7); c.fill(); c.set_source_rgba(1, 1, 1, .55); c.set_line_width(2.5); c.arc(x - 6, 1240, 0.1, 0, 7); c.new_path(); c.move_to(x - 6.5, y0 + 30); c.line_to(x - 6.5, 1396); c.stroke()
    c.pop_group_to_source(); c.paint_with_alpha(al)


# ---------- heat dots
_r = np.random.default_rng(12)
def dots(kind):
    """(birth, x0, x1, depth, life, size, travel time); x relative to the block centre, + = towards the finger tips"""
    o = []; t = 12.95 if kind else 15.6; i = 0
    while t < 23.3:
        if kind: x0 = _r.uniform(-300, 330); o.append((t, x0, _r.uniform(-398, 398), _r.uniform(22, FB - FT - 20), _r.uniform(1.25, 1.75), _r.uniform(6.5, 9.5), _r.uniform(.55, .95))); t += _r.uniform(.010, .026)
        else: x0 = (-230, 60, -90, 215, -20, -165, 140)[i % 7] + _r.uniform(-22, 22); o.append((t, x0, x0 + _r.uniform(-26, 26), _r.uniform(24, 62), 3.1, _r.uniform(8, 9.5), 2.7)); t += _r.uniform(.34, .46)
        i += 1
    return o
DOT = {-1: dots(1), 1: dots(0)}
def draw_dots(c, sd, t):
    cx = LW / 2 + sd * S2 * BX2; hot = 0
    for b, x0, x1, dep, life, r, tr in DOT[sd]:
        u = t - b
        if not 0 < u < life: continue
        a = min(1, u / .16) * (1 - ease((u - life * .62) / (life * .38))); y0 = FT - 62; fall = cl(u / tr); e = 1 - (1 - fall) ** (2.0 if sd < 0 else 1.6)
        y = lerp(y0, FT + dep, e); q = cl((y - FT + 14) / (dep + 14)) if sd > 0 else ease(cl((u - .16) / (tr * 1.05))); x = lerp(x0, x1, q); X = cx - sd * x
        cool = cl(u / life); col = (1, lerp(.74, .58, cool), lerp(.28, .12, cool))
        if sd < 0 and u < tr * 1.1:                       # short streak shows the speed
            u2 = max(0, u - .055); e2 = 1 - (1 - cl(u2 / tr)) ** 2; ya = lerp(y0, FT + dep, e2); xa = cx - sd * lerp(x0, x1, ease(cl((u2 - .16) / (tr * 1.05)))); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(r * 1.1); c.set_source_rgba(*col, a * .35); c.move_to(xa, ya); c.line_to(X, y); c.stroke()
        glow(c, X, y, r * 2.7, col, a * .50); c.set_source_rgba(*col, a); c.arc(X, y, r, 0, 7); c.fill(); c.set_source_rgba(1, .95, .78, a * .9); c.arc(X - r * .25, y - r * .28, r * .42, 0, 7); c.fill()


# ---------- subscribe / like badges (style of belgilar.py)
def pill(c, w, h): r = h / 2; c.new_path(); c.arc(w / 2 - r, 0, r, -math.pi / 2, math.pi / 2); c.arc(-w / 2 + r, 0, r, math.pi / 2, 3 * math.pi / 2); c.close_path()
def bell(c, x, s, col, ang):
    c.save(); c.translate(x, -s * .5); c.rotate(ang); c.scale(s, s); c.set_source_rgb(*col); c.arc(0, .04, .085, 0, 7); c.fill(); c.move_to(-.44, .80); c.curve_to(-.30, .66, -.32, .52, -.30, .38); c.curve_to(-.28, .16, -.14, .08, 0, .08)
    c.curve_to(.14, .08, .28, .16, .30, .38); c.curve_to(.32, .52, .30, .66, .44, .80); c.close_path(); c.fill(); c.arc(0, .86, .12, 0, 7); c.fill(); c.restore()
def cursor(c, x, y, s, a):
    c.push_group(); c.save(); c.translate(x, y); c.scale(s, s)
    for i, p in enumerate([(0, 0), (0, .86), (.20, .68), (.34, 1.0), (.49, .93), (.36, .63), (.62, .62)]): (c.line_to if i else c.move_to)(*p)
    c.close_path(); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(.11); c.set_source_rgb(0, 0, 0); c.stroke_preserve(); c.set_source_rgb(1, 1, 1); c.fill(); c.restore(); c.pop_group_to_source(); c.paint_with_alpha(a)
def sub_badge(c, t, t0, t1, tap, x, y, fs):
    if not t0 <= t < t1: return
    u = t - t0; press = tap - t0; a = ease(u / .18) * ease((t1 - t) / .18); on = u >= press; k = cl((u - press) / .13) if on else 0
    c.select_font_face('Poppins', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(fs); tw = lambda s: c.text_extents(s).x_advance; txts = ('OBUNA BO\u2018LING', 'OBUNA BO\u2018LDINGIZ')
    h = fs * 2.05; ic = fs * .85; pad = fs * .72; gap = fs * .36; width = lambda s: pad + ic + gap + tw(s) + gap * 1.2 + fs * .95 + pad; w = lerp(width(txts[0]), width(txts[1]), ease(k))
    sc = (.85 + .15 * ease(u / .18) + .03 * math.sin(math.pi * cl((u - .1) / .25))) * (1 - .06 * math.sin(math.pi * cl((u - press + .13) / .26))); c.push_group(); c.save(); c.translate(x, y + 14 * (1 - ease(u / .2))); c.scale(sc, sc)
    for i in range(8): c.save(); c.translate(0, 4); pill(c, w + 2 * i, h + 2 * i); c.set_source_rgba(0, 0, 0, .055); c.fill(); c.restore()
    grey = (.34, .37, .44); pill(c, w, h); c.set_source_rgb(*[p + (q - p) * k for p, q in zip(RED, grey)]); c.fill_preserve(); c.clip(); s = txts[on]; ws = width(s); lx = -ws / 2 + pad
    if on: c.set_source_rgb(*GOLD); c.set_line_width(fs * .17); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(lx + ic * .02, ic * .04); c.line_to(lx + ic * .34, ic * .36); c.line_to(lx + ic * .92, -ic * .36); c.stroke()
    else: c.set_source_rgb(*WHITE); c.move_to(lx + ic * .1, -ic * .45); c.line_to(lx + ic * .9, 0); c.line_to(lx + ic * .1, ic * .45); c.close_path(); c.fill()
    bell(c, ws / 2 - pad - fs * .42, fs * 1.1, GOLD if on else WHITE, .22 * math.sin(22 * (u - press)) * math.exp(-4 * (u - press)) if on else 0); c.set_source_rgb(*WHITE); c.move_to(lx + ic + gap, fs * .35); c.show_text(s); c.restore(); c.pop_group_to_source(); c.paint_with_alpha(a)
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
    thumb_path(c); c.set_line_width(.105); c.set_source_rgb(*[lerp(1, q, .0) for q in WHITE]); c.stroke(); c.restore(); c.pop_group_to_source(); c.paint_with_alpha(a)


# ---------- assembly
def tcam(t):   # zoom, focus x: slow push during 2-4, dive towards the left hand at 13.0, back to 1 before 26
    z = keys(t, 1, (3.0, 12.6, 1.055)) if t < 13.5 else 1 + .05 * (1 - ss(t, 22.8, 25.4)); d = ss(t, 12.35, 13.3) if t < 13.5 else 0; return z * lerp(1, 1.04, d), lerp(540, 520, d), 1240
def table_scene(c, t):
    z, fx, fy = tcam(t); wd, up, p = pose(t); c.save(); c.translate(fx, fy); c.scale(z, z); c.translate(-fx, -fy); room(c, t); c.set_source_surface(table_rgb(t), 0, TBL - 10); c.paint()
    # a soft reflection of the window drifts over the steel
    (x0, y0), (x1, y1) = bx(-BX - 9.8, 6.8, TOP), bx(-BX + 9.8, -6.8, TOP); gx = lerp(x0, x1, .5 + .42 * math.sin(TAU * 3 * t / DUR)); sh = 1
    c.save(); c.rectangle(x0, y0, x1 - x0, y1 - y0); c.clip(); lin(c, gx - 80, y0, gx + 80, y0 + 50, [(0, (1, 1, 1, 0)), (.5, (.98, .98, 1, .10 * sh)), (1, (1, 1, 1, 0))]); c.paint(); c.restore()
    ta = ss(t, 6.05, 6.4) * (1 - ss(t, 9.15, 9.55))
    if ta > 0:
        X = [bx(s * BX, 0, 0)[0] for s in (-1, 1)]; T = level(t); [thermo(c, x, T, ta) for x in X]; k = ss(t, 7.45, 7.95); y = TY(T)
        if k > 0: g = ta * .95; xa, xb = X[0] + 12, X[1] - 12; m = (xa + xb) / 2; c.set_line_cap(cairo.LINE_CAP_ROUND); [(c.set_line_width(w), c.set_source_rgba(*AMB, a * g), c.move_to(lerp(xa, xa, k), y), c.line_to(lerp(xa, m, k), y), c.move_to(xb, y), c.line_to(lerp(xb, m, k), y), c.stroke()) for w, a in ((16, .10), (9, .18), (4, 1.))]
    if wd < .999:
        for sd in (-1, 1):
            o = offset(sd, wd, up); r = math.radians(PIT); dx, dy = S * o[0], -S * (o[1] * math.sin(r) + o[2] * math.cos(r)); x, y = sprite_xy(sd); c.set_source_surface(sprite(sd, p), x + dx, y + dy); c.paint()
            g = (keys(t, 0, (11.0, 11.9, 1)) if t < 14 else 1 - ss(t, 23.0, 23.7)) * (.86 + .14 * math.sin(TAU * (t - 11) / 1.3))
            if g > .003: c.set_source_surface(GLOWT[sd], x + dx, y + dy); c.paint_with_alpha(g)
    c.restore()
    P = lambda x, y: (fx + (x - fx) * z, fy + (y - fy) * z)
    la = ss(t, 3.7, 4.0) * (1 - ss(t, 12.0, 12.35)); a1, a2 = P(540 - S * BX, 1512), P(540 + S * BX, 1512); text(c, 'temir', 50, *a1, (226, 230, 242), la); text(c, 'yog‘och', 50, *a2, (226, 230, 242), la)
    ra = ss(t, 7.35, 7.55) * (1 - ss(t, 9.1, 9.4))
    for s in (-1, 1): text(c, '10\u00a0°C', 58, *P(540 + s * S * BX, 1096), (255, 190, 84), ra)
_bt = {}
def cut_scene(c, t):
    # soft-focus room behind
    q = 6; s = cairo.ImageSurface(cairo.FORMAT_RGB24, W // q, H // q); k = cairo.Context(s); k.scale(1 / q, 1 / q); room(k, t); s.flush(); a = np.ndarray((H // q, W // q, 4), np.uint8, s.get_data()); b = cv2.GaussianBlur(a, (0, 0), 4.2); b = np.ascontiguousarray((b * np.array([.72, .66, .66, 1.])).astype(np.uint8)); bs = cairo.ImageSurface.create_for_data(b, cairo.FORMAT_RGB24, W // q, H // q, (W // q) * 4)
    z = keys(t, .94, (12.8, 13.7, 1.0), (13.7, 16.4, 1.03), (19.45, 20.45, .5), (20.45, 22.8, .508), (22.8, 23.4, .47)); zz = z; lx = keys(t, LW / 2 - S2 * BX2, (16.3, 17.05, LW / 2 + S2 * BX2), (19.45, 20.45, LW / 2)); fy = keys(t, 1185, (19.45, 20.45, 1215))
    sh = (lx - LW / 2) * .16; c.save(); c.translate(540, 800); c.scale(1.22, 1.22); c.translate(-540 - sh, -800 + 50); c.scale(q, q); c.set_source_surface(bs, 0, 0); c.get_source().set_filter(cairo.FILTER_BILINEAR); c.get_source().set_extend(cairo.EXTEND_PAD); c.paint(); c.restore()
    c.save(); c.translate(540, fy); c.scale(z, z); c.translate(-lx, -FT)
    if z > .75: c.set_source_surface(CUT[0], 0, 0); c.paint()
    else: c.save(); c.scale(2, 2); c.set_source_surface(CUT[1], 0, 0); c.paint(); c.restore()
    vis = {-1: t < 17.1 or t > 19.4, 1: t > 16.2}
    for sd in (-1, 1):
        if not vis[sd]: continue
        cx = LW / 2 + sd * S2 * BX2; x0, x1 = cx - S2 * 10.5, cx + S2 * 10.5; r = ss(t, 20.55, 21.25)
        c.rectangle(x0, FT, x1 - x0, FB - FT); lin(c, 0, FT, 0, FB, [(0, (0, 0, .02, 0)), (.8, (0, 0, .02, .12)), (1, (0, 0, .02, .42))]); c.fill();
        heat = ss(t, 13.2, 15.8) if sd < 0 else 1
        if sd < 0: c.rectangle(x0, FT, x1 - x0, FB - FT); lin(c, 0, FT, 0, FB, [(0, (1, .55, .14, .10 * heat)), (1, (1, .5, .12, .04 * heat))]); c.fill()
        else: X = cx + 40; c.save(); c.rectangle(x0, FT, x1 - x0, FB - FT); c.clip(); c.translate(X, FT); c.scale(1, .22); rad(c, 0, 0, 330, [(0, (1, .55, .14, .34)), (.6, (1, .5, .12, .14)), (1, (1, .5, .12, 0))]); c.paint(); c.restore()
        if r > 0: c.set_source_surface(RING[sd], 0, 0); c.paint_with_alpha(r * (.88 + .12 * math.sin(TAU * (t - 20) / 1.4)))
        g = lerp(1, .50, ss(t, 13.6, 16.2)) * lerp(1, .55, r) if sd < 0 else .95; c.set_source_surface(GLOWC[sd], 0, 0); c.paint_with_alpha(g * (.93 + .07 * math.sin(TAU * t / 1.3)))
        draw_dots(c, sd, t)
    c.restore()
    text(c, 'sxema', 42, 540, 1492, (206, 214, 236), .9 * ss(t, 13.25, 13.5) * (1 - ss(t, 22.6, 22.85)))
    n = ss(t, 20.35, 20.65) * (1 - ss(t, 22.6, 22.85)); text(c, 'temir', 50, 540 - S2 * BX2 * .5, 1412, (226, 230, 242), n); text(c, 'yog‘och', 50, 540 + S2 * BX2 * .5, 1412, (226, 230, 242), n)


def frame(t, c):
    k = 1. if 13 - 1e-6 <= t < 23 - 1e-6 else 0.      # hard cuts: no double-exposed hands
    if k < 1: table_scene(c, t)
    if k > 0:
        if k < 1: c.push_group()
        cut_scene(c, t)
        if k < 1: c.pop_group_to_source(); c.paint_with_alpha(k)
    lin(c, 0, 0, 0, 690, [(0, (.010, .016, .070, .60)), (.75, (.010, .016, .070, .48)), (1, (.010, .016, .070, 0))]); c.rectangle(0, 0, W, 690); c.fill()
    text(c, 'Ajabo', 34, W / 2, 158, (225, 232, 250), .62)
    for i in range(8):
        a, b = SC[i], SC[i + 1]
        if a <= t < b: al = (1 if i == 0 else cl((t - a + 1 / 30) / .15)) * (1 if i == 7 else cl((b - t) / .15)); s, w, h, _ = CAPI[i]; c.set_source_surface(s, round((W - w) / 2), round(425 - h / 2)); c.paint_with_alpha(al)
    sub_badge(c, t, 6.8, 9.0, 7.8, 540, 608, 36); like_badge(c, t, 14.0, 15.8, 14.75, 540, 690, 42); sub_badge(c, t, 23.3, 25.6, 24.4, 540, 1552, 48)
def draw(t): s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); frame(t % DUR, cairo.Context(s)); s.flush(); return s


# ---------- audio: everything synthesised, circular buffer so the loop is seamless
def audio():
    import wave, re
    SR = 48000; n = int(SR * DUR); t = np.arange(n) / SR; r = np.random.default_rng(3); dry = np.zeros((2, n)); wet = np.zeros((2, n)); q = lambda f: round(f * DUR) / DUR; m = lambda k: 440 * 2 ** ((k - 69) / 12)
    def env(a, b, fa=1.2, fb=None): fb = fb or fa; u = (t - a + fa / 2) % DUR; L = b - a + fa / 2 + fb / 2; return np.sin(np.clip(u / fa, 0, 1) * np.pi / 2) * np.sin(np.clip((L - u) / fb, 0, 1) * np.pi / 2)
    for a, b, ns, g in ((0, 6.2, (38, 50, 57, 62, 64), 1.), (6.2, 9.6, (43, 50, 57, 59, 64), .95), (9.6, 13.0, (41, 53, 57, 60, 65), 1.15), (13.0, 16.6, (40, 52, 55, 59, 64), .9), (16.6, 19.8, (45, 52, 57, 60, 64), .9), (19.8, 23.0, (43, 50, 58, 62, 65), .95), (23.0, 26, (45, 52, 57, 61, 64), 1.)):
        e = env(a, b)
        for j, k in enumerate(ns):
            for ch in (0, 1):
                for det in (-1, 1): f = q(m(k) * (1 + det * .0016 * (1 + .3 * ch))); ph = r.uniform(0, TAU); lfo = .76 + .24 * np.sin(TAU * (3 + j) * t / DUR + ph); v = (np.sin(TAU * f * t + ph) + .30 * np.sin(2 * TAU * f * t + ph) * lfo + .11 * np.sin(3 * TAU * f * t) * lfo) * e * lfo * g * (.034 if j else .046); dry[ch] += v * .6; wet[ch] += v * .5
    def put(sig, at, pan=0., g=1., rv=.6):
        i = (int(at * SR) + np.arange(len(sig))) % n
        for ch, p in ((0, math.cos((pan + 1) * math.pi / 4)), (1, math.sin((pan + 1) * math.pi / 4))): np.add.at(dry[ch], i, sig * g * p); np.add.at(wet[ch], i, sig * g * p * rv)
    def bellk(k, L=3.2, br=1.):
        x = np.arange(int(L * SR)) / SR; f = m(k); s = 0
        for mu, a, d in ((1, 1, 1.0), (2.0, .45 * br, .6), (3.01, .20 * br, .35), (4.2, .10 * br, .2)): s = s + a * np.sin(TAU * f * mu * x) * np.exp(-x / (d * L / 3.2))
        return s * np.minimum(x / .006, 1) * np.clip((L - x) / .2, 0, 1)
    def metal(k, L=3.4): x = np.arange(int(L * SR)) / SR; f = m(k); return sum(a * np.sin(TAU * f * h * x) * np.exp(-x * d) for h, a, d in ((1, 1, 1.5), (1.004, .5, 1.6), (2.76, .5, 3), (5.40, .22, 5), (8.93, .10, 9))) * np.minimum(x / .002, 1) * np.clip((L - x) / .3, 0, 1)
    def tap(f, d=60., nz=.25): x = np.arange(int(.14 * SR)) / SR; return (np.sin(TAU * f * x) * np.exp(-x * d) + .5 * np.sin(TAU * f * 2.3 * x) * np.exp(-x * d * 1.8) + nz * r.standard_normal(len(x)) * np.exp(-x * 420)) * np.minimum(x / .0015, 1)
    def click(): x = np.arange(int(.09 * SR)) / SR; return np.exp(-x * 800) * r.standard_normal(len(x)) * .5 + np.exp(-x * 240) * np.sin(TAU * 2100 * x) * .6 + np.exp(-x * 110) * np.sin(TAU * 400 * x) * .7
    # quiet wind outside the window (louder in scene 2), circular
    F = np.fft.rfft(r.standard_normal(n)); fr = np.fft.rfftfreq(n, 1 / SR)
    for lo, hi, cyc, ph in ((260, 520, 5, 0), (420, 900, 7, 2)):
        w = np.fft.irfft(F * np.exp(-(np.log(np.maximum(fr, 5) / math.sqrt(lo * hi)) / .45) ** 2), n); w /= w.std(); g = (.0035 + .013 * env(2.6, 6.6, 1.6)) * (.62 + .38 * np.sin(TAU * cyc * t / DUR + ph)); dry[0] += w * g * .8; dry[1] += np.roll(w, 900) * g * .8; wet += w * g * .6
    put(metal(86), .12, -.35, .044, 1.1)                                                       # 1 cool metallic ping
    for sd, at in ((-.4, 7.38), (.4, 7.60)): put(tap(1250, 75, .2), at, sd, .20, .7); put(bellk(81, 1.2, .6), at, sd, .035, 1)   # 3 two identical ticks
    put(click(), 7.8, 0, .15, .3); put(click(), 24.4, 0, .15, .3)
    x = np.arange(int(3.2 * SR)) / SR; sw = np.sin(np.pi * np.clip(x / 3.2, 0, 1)) ** 2
    for k in (41, 48, 53, 57): put(sw * (np.sin(TAU * m(k) * x) + .3 * np.sin(2 * TAU * m(k) * x)), 10.3, 0, .060, .8)           # 4 warm swell when the hands rest
    put(tap(170, 26, .1), 11.18, -.25, .12, .5); put(tap(150, 26, .1), 11.22, .25, .12, .5)
    SCALE = (76, 79, 81, 83, 86, 88, 91)
    def patter(a, b, step, pan, g):
        at = a
        while at < b: k = SCALE[int(r.integers(0, 7))]; e = min(1, (at - a) / .4 + .25, (b - at) / .5 + .1); put(tap(m(k), 48, .12), at, pan + r.uniform(-.3, .3), g * e * r.uniform(.5, 1), .7); at += step * r.uniform(.6, 1.4)
    def slow(a, b, step, pan, g):
        at = a; i = 0
        while at < b: put(tap(m((52, 57, 55, 59)[i % 4]), 20, .06), at, pan, g, .8); at += step; i += 1
    patter(13.05, 16.7, .058, -.05, .085); slow(16.95, 19.6, .78, .05, .20); patter(19.9, 23.4, .070, -.5, .060); slow(20.1, 22.9, .78, .5, .17)
    put(bellk(84, .5, .3), 14.78, 0, .10, .6)                                                      # like pop
    put(metal(81), 21.0, -.3, .040, 1.2)                                                         # 7 soft ping with the cobalt outline
    for i, k in enumerate((69, 64, 61)): put(bellk(k, 3, .5), 23.4 + i * .8, .3 - .3 * i, .06, 1)
    L = int(3.0 * SR); x = np.arange(L) / SR; out = np.zeros((2, n))
    for ch in (0, 1):
        ir = np.zeros(n); no = r.standard_normal(L) * np.exp(-x * 2.6) * np.minimum(x / .02, 1); F = np.fft.rfft(no); f2 = np.fft.rfftfreq(L, 1 / SR); no = np.fft.irfft(F / (1 + (f2 / 3200) ** 2) * (f2 ** 2 / (f2 ** 2 + 180 ** 2)), L); ir[:L] = no / np.sqrt((no ** 2).sum()); out[ch] = dry[ch] + .5 * np.fft.irfft(np.fft.rfft(wet[ch]) * np.fft.rfft(ir), n)
    F = np.fft.rfft(out, axis=1); out = np.fft.irfft(F * (fr ** 2 / (fr ** 2 + 45 ** 2)) / (1 + (fr / 11000) ** 4), n, axis=1); out /= np.abs(out).max(); g = .5
    for it in range(8):
        y = np.tanh(out * g / .72) * .72
        with wave.open(D + 'audio.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y.T * 32767).round().astype('<i2').tobytes())
        e = subprocess.run(['ffmpeg', '-hide_banner', '-i', D + 'audio.wav', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr; I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1]); P = re.findall(r'Peak:\s+(-?[\d.]+)', e)[-1]; print('LUFS', I, 'TP', P, 'gain', round(g, 3))
        if abs(I + 16) < .15: break
        g *= 10 ** ((-16 - I) / 20)
    k = int(.5 * SR); print('loop step', np.abs(y[:, 0] - y[:, -1]), 'typical step', np.abs(np.diff(y)).mean()); print('rms per 0.5 s', [round(20 * math.log10(np.sqrt((y[:, i:i + k] ** 2).mean()) + 1e-9), 1) for i in range(0, n, k)])


COL = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv']
if __name__ == '__main__':
    mode = sys.argv[1]; os.makedirs(D, exist_ok=True); import time; T0 = time.time()
    if mode == 'audio': audio(); sys.exit()
    if mode in ('still', 'part'): setup(); print('setup', round(time.time() - T0, 1), flush=True); T0 = time.time()
    if mode == 'still':
        ims = []
        for a in sys.argv[2:]: s = draw(float(a)); im = Image.frombuffer('RGB', (W, H), bytes(s.get_data()), 'raw', 'BGRX', s.get_stride(), 1); ims.append(im); im.save(D + 'still_%05.2f.png' % float(a))
        print('s/frame', round((time.time() - T0) / len(ims), 2)); cols = min(4, len(ims)); rows = -(-len(ims) // cols); sh = Image.new('RGB', (cols * 540, rows * 960)); [sh.paste(im.resize((536, 953), Image.LANCZOS), (i % cols * 540, i // cols * 960)) for i, im in enumerate(ims)]; sh.save(D + 'stills.png')
    elif mode == 'part':                   # one worker: frames a..b into a lossless segment
        a, b, k = map(int, sys.argv[2:5]); cv2.setNumThreads(1)
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr0', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', '-qp', '0', *COL, D + f'seg{k:02d}.mkv'], stdin=subprocess.PIPE)
        for i in range(a, b): p.stdin.write(bytes(draw(i / FPS).get_data()))
        p.stdin.close(); assert p.wait() == 0; print('part', k, a, b, round(time.time() - T0), flush=True)
    elif mode == 'video':                  # two single-threaded workers over interleaved segments, then the final encode
        setup(); seg = [(i, min(N, i + 65)) for i in range(0, N, 65)]; run = []; todo = list(enumerate(seg))
        while todo or run:
            while todo and len(run) < 2: k, (a, b) = todo.pop(0); run.append(subprocess.Popen([sys.executable, __file__, 'part', str(a), str(b), str(k)]))
            for r_ in run[:]:
                if r_.poll() is not None: assert r_.returncode == 0; run.remove(r_)
            time.sleep(.5)
        open(D + 'segs.txt', 'w').write(''.join(f"file '{D}seg{k:02d}.mkv'\n" for k in range(len(seg))))
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', D + 'segs.txt', '-i', D + 'audio.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', '11.5', '-maxrate', '7M', '-bufsize', '10M', '-g', '60', '-pix_fmt', 'yuv420p', *COL, '-r', str(FPS), '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', '26', '-movflags', '+faststart', OUT], check=True); print('DONE', round(time.time() - T0), flush=True)
