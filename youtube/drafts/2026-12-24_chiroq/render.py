# -*- coding: utf-8 -*-
"""Ajabo Short: Bola va qo'shnining chirog'i.   usage: render.py audio | still T [T..] | video   (audio first, then video)
needs pycairo + opencv-python-headless:  pip install --target /tmp/pylib pycairo opencv-python-headless ; PYTHONPATH=/tmp/pylib
Flat-colour art (albedo) is drawn with cairo and lit per pixel in numpy: night ambient + two lamps, so a switch changes light only."""
import sys, os, math, subprocess
import numpy as np, cairo, cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

W, H, FPS, DUR = 1080, 1920, 30, 28.0
N = int(FPS * DUR)
D = '/tmp/yt_chiroq/'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '2026-12-24_chiroq.mp4')
FONT = '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
SC = [0, 3.0, 6.4, 10.4, 13.6, 17.0, 20.6, 24.6, 28.0]
Q = '\u2018'
CAPS = [s.replace("'", Q) for s in (
    "Qo'shnining|chirog'i nega|*o'chmaydi?*",
    "Bola o'yladi:|«U *yolg'iz*|bo'lsa kerak»",
    "Bola ham chirog'ini|o'chirmay, unga|*hamroh bo'ldi*",
    "Bir kecha charchab,|chirog'ini|*o'chirdi*",
    "Shu zahoti|qo'shniniki ham|*o'chdi*",
    "Bola yana yoqdi.|Qo'shniniki|*ham yondi*",
    "Qo'shni ham bolaga|*hamroh bo'layotgan*|ekan",
    "Endi bola|so'ramaydi:")]
SW = [11.6, 14.4, 17.8, 19.0]             # the four switch moments (L off, R off, L on, R on)
S = 1.25                                  # static art is prepared at this scale (the push-in goes to 1.234)
CEIL, BACK, FLOOR, BASE = 860, 1402, 1440, 1474
WT, WB = 950, 1190                        # window top / bottom
LAMP_L, LAMP_R = (362, 1190), (838, 1178) # bulb centres
DESK, TABLE = 1268, 1285
AMBER = np.array([1.0, .565, .185], np.float32)


# ---------- helpers
def cl(x, a=0., b=1.): return max(a, min(b, x))
def ss(t, a, b):
    x = cl((t - a) / (b - a)); return x * x * x * (x * (6 * x - 15) + 10)
def sm(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def lerp(a, b, x): return a + (b - a) * x
def keys(t, *ks):                         # start value, then (t0, t1, value) moves
    v = ks[0]
    for a, b, nv in ks[1:]:
        if t > a: v = lerp(v, nv, ss(t, a, b))
    return v
def keys2(t, *ks): return keys(t, ks[0][0], *[(a, b, v[0]) for a, b, v in ks[1:]]), keys(t, ks[0][1], *[(a, b, v[1]) for a, b, v in ks[1:]])
def blur(a, s): return cv2.GaussianBlur(a, (0, 0), s)
def fbm(h, w, sig, seed):
    r = np.random.default_rng(seed); o = np.zeros((h, w), np.float32); amp = 1
    while sig > 1.2:
        n = gaussian_filter(r.standard_normal((h, w)), sig, mode=('nearest', 'wrap')); o += amp * n / n.std(); amp *= .55; sig /= 2
    return o / o.std()


def surf_from(rgb, alpha=None):
    h, w = rgb.shape[:2]; a = np.ones((h, w)) if alpha is None else np.clip(alpha, 0, 1)
    out = np.empty((h, w, 4), np.uint8); p = np.clip(rgb, 0, 1) * a[..., None]
    out[..., :3] = p[..., ::-1] * 255 + .5; out[..., 3] = a * 255 + .5
    return cairo.ImageSurface.create_for_data(out, cairo.FORMAT_ARGB32, w, h, w * 4)
def arr(s):                               # cairo ARGB32 -> premultiplied float RGB + A
    s.flush(); a = np.ndarray((s.get_height(), s.get_width(), 4), np.uint8, s.get_data()).astype(np.float32) / 255
    return a[..., 2::-1].copy(), a[..., 3].copy()


# the ambient clock stands still around every switch, so that nothing but the light changes then
def _clock():
    t = np.arange(int(DUR * 300) + 1) / 300; v = np.ones_like(t)
    for s in SW: v *= 1 - np.clip(np.minimum((t - (s - .42)) / .2, (s + .75 - t) / .25), 0, 1)
    m = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2)]); return m / m[-1]
CLK = _clock()
def osc(t, cyc, ph=0.): return math.sin(2 * math.pi * cyc * float(np.interp(t, np.arange(len(CLK)) / 300, CLK)) + ph)
def clk(t): return float(np.interp(t, np.arange(len(CLK)) / 300, CLK))


# ---------- captions (same style as 23.12)
def text_img(lines, size, col=(255, 255, 255), acc=(255, 180, 62), lh=1.16):
    f = ImageFont.truetype(FONT, size); ws = [f.getlength(l.replace('*', '')) for l in lines]; pad = 60
    h = int(size * lh * len(lines)) + 2 * pad; w = int(max(ws)) + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        x = (w - ws[i]) / 2; y = pad + int(size * lh * i) + int(size * .93)
        for k, part in enumerate(l.split('*')):
            if part: d.text((x, y), part, font=f, fill=(acc if k % 2 else col) + (255,), anchor='ls'); x += f.getlength(part)
    a = np.asarray(im).astype(np.float32) / 255
    sa = np.clip(gaussian_filter(a[..., 3], 12) * .9 + gaussian_filter(a[..., 3], 3) * .5, 0, .85) * (1 - a[..., 3])
    return a[..., :3] * a[..., 3:] + np.array([.02, .03, .10], np.float32) * sa[..., None], a[..., 3] + sa


# ---------- drawing primitives
def rr(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2); c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
def poly(c, pts):
    c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; c.close_path()
def smooth(c, P, k=.5):                   # closed Catmull-Rom curve through P
    n = len(P); c.move_to(*P[0])
    for i in range(n):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n]
        c.curve_to(p1[0] + (p2[0] - p0[0]) * k / 3, p1[1] + (p2[1] - p0[1]) * k / 3, p2[0] - (p3[0] - p1[0]) * k / 3, p2[1] - (p3[1] - p1[1]) * k / 3, *p2)
    c.close_path()
def tube(c, pts, rad):                    # tapered limb: one fill per segment
    for (x0, y0), (x1, y1), r0, r1 in zip(pts, pts[1:], rad, rad[1:]):
        d = math.hypot(x1 - x0, y1 - y0) or 1; nx, ny = -(y1 - y0) / d, (x1 - x0) / d
        c.arc(x0, y0, r0, 0, 7); c.fill(); c.arc(x1, y1, r1, 0, 7); c.fill()
        poly(c, [(x0 + nx * r0, y0 + ny * r0), (x1 + nx * r1, y1 + ny * r1), (x1 - nx * r1, y1 - ny * r1), (x0 - nx * r0, y0 - ny * r0)]); c.fill()
def fillg(c, x0, y0, x1, y1, a, b):       # fill current path with a two-colour gradient
    g = cairo.LinearGradient(x0, y0, x1, y1); g.add_color_stop_rgb(0, *a); g.add_color_stop_rgb(1, *b); c.set_source(g); c.fill()
def box(c, x, y, w, h, a, b=None, r=0, vert=True):
    if r: rr(c, x, y, w, h, r)
    else: c.rectangle(x, y, w, h)
    if b is None: c.set_source_rgb(*a); c.fill()
    else: fillg(c, x, y, x if vert else x + w, y + h if vert else y, a, b)
def line(c, pts, w, col, al=1.):
    c.set_line_width(w); c.set_source_rgba(*col, al); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; c.stroke()
def soft(c, x, y, rx, ry, al):            # soft contact shadow
    c.save(); c.translate(x, y); c.scale(rx, ry); g = cairo.RadialGradient(0, 0, 0, 0, 0, 1); g.add_color_stop_rgba(0, .02, .02, .06, al); g.add_color_stop_rgba(.5, .02, .02, .06, al * .55); g.add_color_stop_rgba(1, .02, .02, .06, 0)
    c.set_source(g); c.arc(0, 0, 1, 0, 7); c.fill(); c.restore()
def mir(c): c.translate(W, 0); c.scale(-1, 1)   # the right house is laid out in mirrored coordinates


# ---------- static set (albedo)
def leafs(c, x, y, r, n, seed, col, spread=1.2, ln=60):
    for i in range(n):
        a = -math.pi / 2 + spread * (i / (n - 1) * 2 - 1) + r.uniform(-.1, .1); L = ln * r.uniform(.7, 1.1); ex, ey = x + L * math.cos(a), y + L * math.sin(a) + .35 * L * abs(math.cos(a)); mx, my = x + .55 * L * math.cos(a), y + .75 * L * math.sin(a)
        nx, ny = -(ey - y) / L * 7, (ex - x) / L * 7; k = r.uniform(.8, 1.2); c.move_to(x, y); c.curve_to(mx + nx, my + ny, mx + nx, my + ny, ex, ey); c.curve_to(mx - nx, my - ny, mx - nx, my - ny, x, y); c.set_source_rgb(*[v * k for v in col]); c.fill()


def shell(c, wall, wall2, sect, roof, seed):
    """one house in the left-hand layout: outer wall 15-45, room 45-400, lane wall 400-430"""
    r = np.random.default_rng(seed)
    # roof, cut open: rafters + insulation between the outer skin and the attic floor
    poly(c, [(222, 688), (468, 872), (468, 890), (-24, 890), (-24, 872)]); fillg(c, 0, 690, 0, 890, [v * 1.1 for v in roof], roof)
    c.save(); poly(c, [(222, 688), (468, 872), (468, 890), (-24, 890), (-24, 872)]); c.clip()
    for j in range(13):                   # tile courses following each slope
        for sd in (-1, 1):
            o = 14 * j + 8; line(c, [(222, 688 + o), (222 + sd * 260, 688 + o + 195)], 1.6, (.05, .06, .12), .38)
    for j in range(13):
        for sd in (-1, 1):
            for i in range(24):
                q = (i + .5 * (j % 2)) * 13; x = 222 + sd * q; y = 688 + 14 * j + 8 + q * .75; line(c, [(x, y), (x, y + 14)], 1.1, (.05, .06, .12), r.uniform(.12, .4))
    c.restore()
    line(c, [(-26, 874), (222, 688), (470, 874)], 9, [v * 1.35 for v in roof]); line(c, [(-26, 870), (222, 684), (470, 870)], 2, (.80, .84, .95), .55)
    box(c, 15, 846, 415, 14, sect); box(c, -22, 868, 40, 10, [v * 1.2 for v in roof], r=3); box(c, 428, 868, 40, 10, [v * 1.2 for v in roof], r=3)
    c.arc(222, 780, 21, 0, 7); c.set_source_rgb(.62, .64, .70); c.fill(); c.arc(222, 780, 15, 0, 7); c.set_source_rgb(.12, .15, .26); c.fill(); line(c, [(222, 766), (222, 794)], 2.5, (.62, .64, .70)); line(c, [(208, 780), (236, 780)], 2.5, (.62, .64, .70))
    # receding lane-side wall with the far half of the window
    poly(c, [(430, 872), (476, 934), (476, 1398), (430, BASE)]); fillg(c, 430, 0, 476, 0, wall2, [v * .72 for v in wall2])
    line(c, [(430, 1420), (476, 1352)], 2, (.1, .1, .15), .35)
    poly(c, [(430, WT - 6), (466, 975), (466, 1187), (430, WB + 6)]); c.set_source_rgb(.80, .82, .86); c.fill()
    poly(c, [(433, WT + 4), (461, 980), (461, 1180), (433, WB - 5)]); c.set_source_rgb(.55, .62, .74); c.fill()
    line(c, [(448, 966), (448, 1183)], 3, (.80, .82, .86)); line(c, [(432, 1062), (463, 1072)], 3, (.80, .82, .86))
    poly(c, [(430, WB + 4), (472, 1186), (472, 1194), (430, WB + 16)]); c.set_source_rgb(.70, .72, .78); c.fill()
    # room: ceiling, side wall, back wall, floor
    box(c, 45, CEIL, 355, FLOOR - CEIL, [v * 1.02 for v in wall], [v * .90 for v in wall])
    poly(c, [(45, CEIL), (400, CEIL), (400, 880), (72, 880)]); c.set_source_rgb(*[min(1, v * 1.12) for v in wall]); c.fill()
    poly(c, [(45, CEIL), (72, 880), (72, BACK), (45, FLOOR)]); fillg(c, 45, 0, 72, 0, [v * .70 for v in wall], [v * .84 for v in wall]); line(c, [(72, 880), (72, BACK)], 1.5, (.1, .1, .15), .35)
    line(c, [(72, 881), (400, 881)], 5, [min(1, v * 1.2) for v in wall]); line(c, [(72, 885), (400, 885)], 1.5, (.1, .1, .15), .3)
    poly(c, [(72, BACK), (400, BACK), (400, FLOOR), (45, FLOOR)]); fillg(c, 0, BACK, 0, FLOOR, (.44, .36, .33), (.56, .46, .41))
    for i in range(1, 5): y = BACK + (FLOOR - BACK) * (i / 5) ** 1.35; line(c, [(45 + 27 * (FLOOR - y) / 38, y), (400, y)], 1.2, (.12, .09, .10), .55)
    for i in range(16): y0 = BACK + (FLOOR - BACK) * ((i % 4) / 5) ** 1.35; y1 = BACK + (FLOOR - BACK) * ((i % 4 + 1) / 5) ** 1.35; x = r.uniform(90, 390); line(c, [(x, y0), (x - 1.5, y1)], 1.1, (.12, .09, .10), .5)
    box(c, 72, BACK - 15, 328, 15, (.74, .74, .78), (.60, .60, .65)); line(c, [(72, BACK - 15), (400, BACK - 15)], 1.2, (.95, .95, 1), .5)


def section(c, sect):
    """cut faces: drawn last, a clean pale edge like a doll's house"""
    hi = [min(1, v * 1.25) for v in sect]
    for x, y, w, h in ((15, 846, 30, FLOOR - 846), (400, 860, 30, WT - 860), (400, WB, 30, FLOOR - WB), (15, FLOOR, 415, BASE - FLOOR), (15, 846, 415, 14)): box(c, x, y, w, h, sect)
    r = np.random.default_rng(5)
    for y in range(872, 1436, 17):        # brick courses in the cut
        for x in (15, 400):
            if x == 400 and WT - 8 < y < WB + 8: continue
            line(c, [(x + 5, y), (x + 25, y)], 1.4, (.15, .16, .26), .35)
    for x in range(30, 425, 26): line(c, [(x, 1449), (x + 12, 1465)], 1.4, (.15, .16, .26), .3)
    line(c, [(45, 860), (400, 860), (400, WT)], 2, hi, .8); line(c, [(400, WB), (400, FLOOR), (45, FLOOR), (45, 860)], 2, hi, .8)
    # window in the cut wall: lintel, sill, reveal, glass
    box(c, 400, WT, 30, WB - WT, (.60, .62, .70), (.72, .74, .80), vert=False)
    box(c, 405, WT + 7, 20, WB - WT - 14, (.36, .43, .58), (.42, .49, .64)); box(c, 412, WT, 6, WB - WT, (.90, .92, .97))
    box(c, 398, WT - 2, 34, 9, (.92, .92, .95), r=2); box(c, 405, 1064, 20, 7, (.90, .92, .97)); box(c, 388, WB - 5, 50, 11, (.94, .94, .97), (.74, .75, .80), r=3)


def books(c, x, y, seed, n):
    r = np.random.default_rng(seed); pal = [(.40, .50, .62), (.66, .62, .60), (.50, .36, .42), (.32, .40, .46), (.72, .70, .72), (.42, .42, .58)]
    for i in range(n):
        w, h = r.uniform(8, 14), r.uniform(40, 58); p = pal[r.integers(6)]; box(c, x, y - h, w, h, [v * 1.08 for v in p], [v * .85 for v in p], r=1.5); box(c, x + 1, y - h * .8, w - 2, 4, [v * 1.4 for v in p]); x += w + 1
    return x


def left_room(c):
    # world map-like framed print, shelf, bed, rug, desk, chair, lamp body
    box(c, 96, 1066, 120, 86, (.80, .80, .84), (.66, .66, .72), r=2); box(c, 103, 1073, 106, 72, (.44, .54, .66), (.36, .46, .60))
    c.save(); c.rectangle(103, 1073, 106, 72); c.clip()
    for P in ([(112, 1090), (128, 1082), (138, 1092), (130, 1106), (122, 1118), (116, 1104)], [(126, 1118), (136, 1122), (132, 1138), (126, 1132)], [(152, 1086), (180, 1080), (203, 1090), (194, 1106), (180, 1110), (168, 1102), (156, 1102)], [(156, 1104), (168, 1106), (166, 1126), (158, 1124)], [(188, 1120), (200, 1120), (198, 1130), (190, 1129)]):
        smooth(c, P, 1.); c.set_source_rgb(.70, .74, .72); c.fill()
    c.restore()
    x = books(c, 100, 980, 4, 8); box(c, 206, 940, 24, 40, (.60, .62, .68), (.44, .46, .54), r=4); c.arc(218, 936, 17, 0, 7); fillg(c, 204, 922, 232, 950, (.52, .64, .76), (.32, .44, .58)); line(c, [(206, 948), (230, 924)], 1.5, (.8, .8, .85), .8)
    box(c, 88, 980, 160, 9, (.62, .52, .48), (.46, .38, .36), r=2); [box(c, q, 989, 6, 14, (.40, .33, .32)) for q in (104, 224)]
    x = books(c, 268, 1014, 9, 5); box(c, 258, 1014, 88, 8, (.62, .52, .48), (.46, .38, .36), r=2)
    # bed end along the far wall
    soft(c, 112, 1428, 80, 12, .5); box(c, 52, 1300, 10, 128, (.54, .44, .42), (.40, .33, .33), r=3); box(c, 58, 1372, 106, 34, (.52, .43, .41), (.40, .33, .33), r=3); box(c, 154, 1366, 9, 62, (.54, .44, .42), (.40, .33, .33), r=3)
    rr(c, 60, 1346, 100, 34, 11); fillg(c, 0, 1346, 0, 1380, (.80, .82, .88), (.60, .62, .72)); c.move_to(82, 1338); c.curve_to(112, 1326, 150, 1330, 165, 1344); c.line_to(166, 1396); c.curve_to(140, 1402, 110, 1394, 84, 1400); c.close_path(); fillg(c, 0, 1330, 0, 1400, (.46, .54, .70), (.32, .38, .54))
    for q in (102, 124, 146): line(c, [(q, 1336), (q + 3, 1366), (q - 2, 1394)], 2, (.22, .26, .40), .45)
    rr(c, 58, 1322, 46, 26, 12); fillg(c, 0, 1322, 0, 1348, (.92, .93, .97), (.70, .72, .80))
    poly(c, [(176, 1418), (386, 1418), (396, 1436), (164, 1436)]); fillg(c, 0, 1418, 0, 1436, (.44, .50, .64), (.36, .42, .56)); line(c, [(172, 1432), (392, 1432)], 1.5, (.70, .74, .84), .7); line(c, [(178, 1421), (384, 1421)], 1.2, (.70, .74, .84), .6)
    # desk with a drawer block by the window
    soft(c, 332, 1432, 80, 8, .55)
    box(c, 266, DESK + 12, 8, 148, (.48, .38, .35), (.36, .28, .28)); box(c, 338, DESK + 12, 54, 140, (.56, .45, .41), (.42, .34, .32), r=2)
    for i in range(3): box(c, 342, DESK + 18 + 44 * i, 46, 38, (.64, .52, .47), (.54, .43, .40), r=2); box(c, 358, DESK + 31 + 44 * i, 14, 4, (.86, .86, .90), r=2)
    box(c, 338, 1420, 54, 10, (.30, .25, .25)); line(c, [(272, 1396), (338, 1396)], 6, (.44, .35, .33))
    box(c, 258, DESK, 140, 13, (.78, .64, .56), (.56, .45, .41), r=3); line(c, [(260, DESK + 1.5), (396, DESK + 1.5)], 2, (.96, .86, .78), .8); c.rectangle(266, DESK + 13, 126, 8); c.set_source_rgba(.05, .04, .08, .35); c.fill()
    # pencil cup
    line(c, [(383, 1250), (380, 1230)], 3, (.60, .50, .46)); line(c, [(388, 1250), (391, 1228)], 3, (.44, .54, .70)); box(c, 378, 1244, 15, 24, (.70, .74, .82), (.48, .52, .62), r=2)
    # lamp: weighted foot, stem; the shade is painted by lamp_shade()
    rr(c, 342, DESK - 8, 40, 9, 4); fillg(c, 342, 0, 382, 0, (.72, .75, .82), (.42, .45, .54)); box(c, 359.5, DESK - 52, 5, 46, (.80, .82, .88), (.50, .53, .62), vert=False); rr(c, 347, DESK - 11.5, 9, 5, 2); c.set_source_rgb(.95, .95, 1); c.fill()
    # chair
    soft(c, 205, 1432, 54, 7, .5)
    for q, k in ((172, .8), (232, .8), (163, 1.), (241, 1.)): line(c, [(q + (3 if q < 200 else -3), 1326), (q, 1430)], 7, (.56 * k, .45 * k, .42 * k))
    line(c, [(166, 1392), (238, 1392)], 5, (.46, .37, .35))
    line(c, [(166, 1326), (156, 1206)], 8, (.60, .48, .45)); box(c, 152, 1208, 8, 46, (.66, .54, .50), (.50, .40, .38), r=4); box(c, 160, 1322, 84, 9, (.68, .55, .51), (.48, .39, .37), r=4); rr(c, 163, 1314, 78, 10, 5); fillg(c, 0, 1314, 0, 1324, (.50, .58, .72), (.36, .42, .56))


def right_room(c):                        # mirrored coordinates: x = 1080 - world x
    for i in range(24): x = 76 + i * 14; box(c, x, 886, 5, 336, (.62, .56, .62)); 
    box(c, 72, 1222, 328, 166, (.70, .67, .73), (.58, .55, .62)); box(c, 72, 1218, 328, 9, (.84, .82, .87), (.66, .64, .70), r=1)
    for i in range(6): x = 80 + i * 54; box(c, x, 1240, 44, 134, (.64, .61, .68), (.60, .57, .64), r=2); line(c, [(x, 1374), (x, 1240), (x + 44, 1240)], 1.5, (.30, .28, .38), .6); line(c, [(x, 1374), (x + 44, 1374), (x + 44, 1240)], 1.5, (.92, .90, .96), .6)
    # one picture: quiet hills
    box(c, 214, 976, 96, 118, (.58, .47, .45), (.42, .34, .34), r=3); box(c, 222, 984, 80, 102, (.84, .84, .88)); box(c, 231, 993, 62, 84, (.60, .68, .78), (.74, .78, .84))
    c.save(); c.rectangle(231, 993, 62, 84); c.clip(); smooth(c, [(220, 1056), (246, 1034), (272, 1050), (304, 1036), (304, 1090), (220, 1090)]); c.set_source_rgb(.46, .54, .62); c.fill(); smooth(c, [(220, 1070), (256, 1058), (304, 1064), (304, 1090), (220, 1090)]); c.set_source_rgb(.34, .42, .48); c.fill(); c.restore()
    poly(c, [(76, 1416), (300, 1416), (312, 1437), (62, 1437)]); fillg(c, 0, 1416, 0, 1437, (.60, .46, .54), (.46, .34, .44))
    for o in (3, 17): line(c, [(75 - o * .5, 1416 + o), (302 + o * .5, 1416 + o)], 1.4, (.84, .76, .82), .7)
    # armchair, far side: back, seat
    soft(c, 128, 1434, 92, 8, .6)
    for q in (82, 176): line(c, [(q, 1400), (q - (2 if q < 100 else -2), 1431)], 8, (.38, .30, .30))
    c.move_to(68, 1398); c.curve_to(62, 1310, 50, 1230, 52, 1180); c.curve_to(52, 1146, 74, 1138, 92, 1142); c.curve_to(116, 1146, 118, 1170, 116, 1196); c.curve_to(114, 1250, 122, 1300, 130, 1340); c.line_to(130, 1398); c.close_path(); fillg(c, 52, 0, 126, 0, (.30, .36, .47), (.60, .68, .80)); c.move_to(76, 1390); c.curve_to(72, 1310, 62, 1230, 64, 1184); c.curve_to(65, 1162, 76, 1154, 92, 1154); c.set_line_width(1.8); c.set_source_rgba(.16, .20, .32, .6); c.stroke()
    for q in ((94, 1190), (93, 1236), (99, 1284)): c.arc(*q, 2.6, 0, 7); c.set_source_rgb(.24, .29, .40); c.fill()
    rr(c, 96, 1332, 98, 30, 12); fillg(c, 0, 1332, 0, 1362, (.58, .66, .78), (.38, .45, .58)); box(c, 74, 1356, 116, 46, (.44, .51, .63), (.30, .36, .47), r=8)
    # side table with drawer
    soft(c, 246, 1432, 52, 7, .5)
    for q in (212, 282): line(c, [(q, TABLE + 8), (q + (-3 if q < 240 else 3), 1430)], 6, (.44, .34, .33))
    line(c, [(212, 1390), (282, 1390)], 5, (.42, .33, .32)); box(c, 208, TABLE + 8, 78, 22, (.58, .46, .43), (.46, .36, .35), r=2); box(c, 241, TABLE + 17, 12, 4, (.86, .84, .86), r=2); box(c, 198, TABLE, 98, 10, (.74, .60, .55), (.54, .43, .41), r=4); line(c, [(202, TABLE + 1.5), (292, TABLE + 1.5)], 1.8, (.94, .84, .78), .8)
    # lamp body: glazed ceramic
    c.move_to(228, TABLE); c.curve_to(222, 1262, 222, 1240, 238, 1228); c.line_to(246, 1228); c.curve_to(262, 1240, 262, 1262, 256, TABLE); c.close_path(); fillg(c, 222, 0, 262, 0, (.80, .84, .90), (.46, .52, .64)); c.arc(233, 1254, 2.6, 0, 7); c.set_source_rgb(1, 1, 1); c.fill(); box(c, 239, 1212, 6, 18, (.74, .74, .78)); box(c, 224, TABLE - 5, 36, 6, (.56, .58, .68), r=2)
    rr(c, 226, TABLE - 12, 9, 6, 2); c.set_source_rgb(.97, .97, 1); c.fill()
    # cup and saucer
    c.save(); c.translate(281, TABLE - 1); c.scale(1, .22); c.arc(0, 0, 15, 0, 7); c.restore(); c.set_source_rgb(.84, .85, .90); c.fill()
    c.set_line_width(3); c.arc(292, TABLE - 13, 5.5, -1.5, 1.6); c.set_source_rgb(.76, .78, .84); c.stroke(); c.move_to(270, TABLE - 23); c.curve_to(270, TABLE - 6, 274, TABLE - 3, 281, TABLE - 3); c.curve_to(288, TABLE - 3, 292, TABLE - 6, 292, TABLE - 23); c.close_path(); fillg(c, 270, 0, 292, 0, (.94, .95, .98), (.62, .65, .74))
    # yarn basket
    for x, y, q, col in ((322, 1392, 15, (.60, .44, .54)), (345, 1394, 14, (.66, .68, .78)), (334, 1384, 14, (.46, .52, .66))):
        c.arc(x, y, q, 0, 7); fillg(c, x - q, y - q, x + q, y + q, [v * 1.2 for v in col], [v * .8 for v in col])
        for k in range(4): c.save(); c.translate(x, y); c.rotate(.6 * k + x); c.scale(1, .35); c.arc(0, 0, q * .9, 0, 7); c.restore(); c.set_line_width(.9); c.set_source_rgba(.15, .14, .24, .4); c.stroke()
    poly(c, [(303, 1394), (364, 1394), (357, 1432), (310, 1432)]); fillg(c, 0, 1394, 0, 1432, (.62, .54, .50), (.44, .38, .37))
    for j in range(4):
        for i in range(9): line(c, [(306 + i * 6.4 + (j % 2) * 3, 1400 + j * 9), (310 + i * 6.2 + (j % 2) * 3, 1400 + j * 9)], 3, (.30, .25, .27), .45)
    box(c, 300, 1390, 67, 7, (.70, .62, .58), (.54, .47, .45), r=3)


def chair_front(c):                       # near armrest, in front of the seated neighbour (mirrored coordinates)
    c.move_to(84, 1402); c.line_to(84, 1312); c.curve_to(84, 1284, 104, 1280, 126, 1282); c.curve_to(160, 1282, 184, 1284, 188, 1300); c.curve_to(190, 1316, 180, 1322, 178, 1330); c.line_to(178, 1402); c.close_path(); fillg(c, 0, 1282, 0, 1402, (.64, .72, .84), (.36, .43, .55))
    c.move_to(96, 1396); c.line_to(96, 1322); c.curve_to(100, 1308, 160, 1308, 168, 1322); c.line_to(168, 1396); c.set_line_width(1.6); c.set_source_rgba(.18, .22, .34, .55); c.stroke()


def lamp_shades(c, right):                # amber-neutral fabric shades, also used as the emitter mask
    if right: poly(c, [(216, 1150), (268, 1150), (278, 1214), (206, 1214)])
    else: poly(c, [(345, 1166), (379, 1166), (394, 1217), (330, 1217)])


def backdrop(c):
    """far end of the lane: dark sleeping houses and trees (inside 476-604, plus slivers beside the houses)"""
    r = np.random.default_rng(12)
    for x, y, w, col in ((452, 1010, 74, (.25, .28, .42)), (560, 985, 80, (.23, .26, .40)), (506, 1060, 70, (.32, .35, .50))):
        poly(c, [(x, y), (x + w / 2, y - 48), (x + w, y)]); c.set_source_rgb(*[v * .72 for v in col]); c.fill(); box(c, x + 4, y, w - 8, 1404 - y, col, [v * .8 for v in col])
        for i in range(2):
            for j in range(4): box(c, x + 14 + i * (w - 44), y + 22 + j * 62, 15, 26, (.10, .12, .22)); line(c, [(x + 12 + i * (w - 44), y + 50 + j * 62), (x + 31 + i * (w - 44), y + 50 + j * 62)], 2, (.46, .49, .62))
    for _ in range(46): x, y = r.normal(541, 26), r.normal(1296, 30); c.arc(x, y, r.uniform(9, 20), 0, 7); k = r.uniform(.7, 1.25); c.set_source_rgb(.15 * k, .21 * k, .27 * k); c.fill()
    line(c, [(541, 1300), (541, 1400)], 9, (.20, .19, .24))
    poly(c, [(470, 1396), (610, 1396), (660, BASE), (420, BASE)]); fillg(c, 0, 1396, 0, BASE, (.32, .34, .44), (.46, .48, .57))


def paving(c):
    r = np.random.default_rng(8); c.rectangle(-10, BASE, W + 20, H - BASE + 10); c.set_source_rgb(.30, .31, .39); c.fill()
    vx, vy = 540, 1215; y = 1396; row = 0; dy = 8.5
    while y < H + 40:
        y2 = y + dy; n = 22
        for i in range(-n, n + 1):
            def P(u, v): return vx + u * (v - vy) * .29, v
            u0, u1 = i + .5 * (row % 2), i + 1 + .5 * (row % 2); g = .035; ga = dy * .07; k = r.uniform(.84, 1.12)
            p = [P(u0 + g, y + ga), P(u1 - g, y + ga), P(u1 - g, y2 - ga), P(u0 + g, y2 - ga)]
            c.save()
            poly(c, [(470, 1396), (610, 1396), (650, BASE), (430, BASE)]); c.rectangle(-10, BASE, W + 20, 500); c.clip()
            poly(c, p); c.set_line_join(cairo.LINE_JOIN_ROUND); q = (.50 * k, .49 * k, .54 * k); c.set_source_rgb(*q); c.fill_preserve(); c.set_line_width(dy * .06); c.stroke(); line(c, [p[0], p[1]], max(1, dy * .035), (.72, .74, .82), .35); c.restore()
        y = y2; dy *= 1.13; row += 1
    # kerb in front of both houses
    for x0, x1 in ((-10, 440), (640, 1090)): box(c, x0, BASE, x1 - x0, 15, (.62, .64, .72), (.44, .46, .55), r=3)


def make_static():
    sw, sh = int(W * S), int(H * S)
    def layer(fn):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, sw, sh); c = cairo.Context(s); c.scale(S, S); fn(c); return s
    def back(c):
        backdrop(c); paving(c)
        c.save(); shell(c, (.68, .69, .74), (.62, .65, .74), (.66, .69, .80), (.36, .40, .54), 1); left_room(c); section(c, (.66, .69, .80)); c.restore()
        c.save(); mir(c); shell(c, (.72, .65, .70), (.70, .66, .70), (.70, .67, .76), (.44, .37, .47), 2); right_room(c); section(c, (.70, .67, .76)); c.restore()
        r = np.random.default_rng(3)      # pots in the lane
        for x, s in ((452, 1), (628, -1)): leafs(c, x, 1428, r, 11, 0, (.28, .40, .42), 1.25, 46); poly(c, [(x - 13, 1428), (x + 13, 1428), (x + 9, 1456), (x - 9, 1456)]); fillg(c, x - 13, 0, x + 13, 0, (.62, .56, .58), (.42, .38, .42))
        lamp_shades(c, 0); c.set_source_rgb(.86, .84, .84); c.fill(); c.save(); mir(c); lamp_shades(c, 1); c.set_source_rgb(.84, .82, .84); c.fill(); c.restore()
    def front(c): c.save(); mir(c); chair_front(c); c.restore()
    alb, a = arr(layer(back)); fr, fa = arr(layer(front))
    Y, X = np.mgrid[0:sh, 0:sw].astype(np.float32); X = (X + .5) / S; Y = (Y + .5) / S; XM = W - X
    # plaster / cloth grain, stronger on walls
    n1 = cv2.resize(fbm(sh // 4, sw // 4, 24, 21), (sw, sh), interpolation=cv2.INTER_CUBIC); n2 = fbm(sh // 2, sw // 2, 2.6, 22); n2 = cv2.resize(n2, (sw, sh)); n3 = np.random.default_rng(1).standard_normal((sh, sw)).astype(np.float32)
    alb *= np.clip(1 + .045 * n1 + .035 * n2 + .018 * blur(n3, .8) * 2, .7, 1.3)[..., None]; fr *= (1 + .04 * n2 + .02 * n3)[..., None]
    rect = lambda q, x0, x1, y0, y1, f=.8: sm((q - x0) / f + .5) * sm((x1 - q) / f + .5) * sm((Y - y0) / f + .5) * sm((y1 - Y) / f + .5)
    def lampmap(q, lx, ly, R, tw, bw, top, bot, tx0, tx1, ty):
        """light of one table lamp on the set; q = x in the left-hand layout"""
        dx, dy = q - lx, Y - ly; d2 = dx * dx + dy * dy * 1.05; room = rect(q, 45, 400, CEIL, FLOOR)
        base = 1.05 / (1 + d2 / R ** 2) ** 1.12
        up_ = sm((tw + (top - Y) * .62 - np.abs(dx)) / (22 + (top - Y).clip(0) * .85) + .5) * sm((top + 8 - Y) / 16) / (1 + ((top - Y).clip(0) / 150) ** 1.6)
        dn_ = sm((bw + (Y - bot) * .95 - np.abs(dx)) / (20 + (Y - bot).clip(0) * .9) + .5) * sm((Y - bot + 8) / 16) / (1 + ((Y - bot).clip(0) / 120) ** 1.6)
        I = 1.12 * base + .72 * up_ + .80 * dn_
        under = sm((q - tx0 + (Y - ty) * .25) / (8 + (Y - ty).clip(0) * .16)) * sm((tx1 + (Y - ty) * .25 - q) / (8 + (Y - ty).clip(0) * .16)) * sm((Y - ty) / 5)
        I = I * (1 - .74 * under); m = I * room
        m += rect(q, 400, 430, CEIL, BASE) * .16 / (1 + (Y - ly) ** 2 / 200 ** 2) + rect(q, 15, 45, CEIL, BASE) * .03 + rect(q, 45, 400, FLOOR, BASE) * .26 / (1 + dx * dx / 150 ** 2)
        m += rect(q, 400, 430, WT, WB) * .95 + rect(q, 430, 463, WT, WB, 3) * 1.0        # the window itself
        lane = rect(q, 430, 652, 880, BASE, 2) * (1 - rect(q, 430, 463, WT, WB, 3))
        far = sm((q - 600) / 12); beam = np.exp(-((Y - 1120 - (q - 430) * .42) / 110) ** 2)
        m += lane * (far * .34 * beam + .20 * np.exp(-((q - 430) / 70) ** 2) * np.exp(-((Y - 1230) / 170) ** 2) + sm((Y - 1392) / 14) * .17 * np.exp(-((q - 505) / 74) ** 2))
        haze = rect(q, 430, 650, 700, BASE, 2) * np.exp(-((Y - 1085 - (q - 430) * .55) / (78 + (q - 430).clip(0) * .25)) ** 2) * np.exp(-(q - 430).clip(0) / 125) * .10
        glow = .30 * np.exp(-np.sqrt(d2) / 46) + .085 * np.exp(-np.sqrt(d2) / 150)
        return m.astype(np.float32), (haze + glow).astype(np.float32)
    LL, AL = lampmap(X, *LAMP_L, 150, 17, 32, 1166, 1217, 258, 398, DESK + 10); LR, AR = lampmap(XM, W - LAMP_R[0], LAMP_R[1], 152, 26, 36, 1150, 1214, 198, 296, TABLE + 8)
    # night: cool ambient, corner occlusion, moonlight falling through the lane windows
    MO, RM = [], []; amb = np.zeros((sh, sw, 3), np.float32); amb[:] = (.150, .190, .390)
    amb *= (1.12 - .20 * sm((Y - 1500) / 420) - .06 * np.abs(X - 540) / 540)[..., None]
    for q in (X, XM):
        room = rect(q, 45, 400, CEIL, FLOOR); ao = .50 + .50 * np.minimum(sm((q - 40) / 80), 1) * sm((Y - CEIL + 10) / 70); ao *= .74 + .26 * sm((q - 60) / 340)
        s = (400 - q); y0, y1 = WT + 30 + s * .92, WB + s * .92; shaft = sm((Y - y0) / 16) * sm((y1 - Y) / 16) * np.exp(-s / 260)
        amb *= (1 + room * (ao * .92 - 1))[..., None]; MO.append((room * shaft).astype(np.float32)); RM.append(np.maximum(room, rect(q, 400, 463, WT, WB)).astype(np.float32)); amb += (rect(q, 400, 430, WT, WB))[..., None] * np.array([.18, .23, .40], np.float32)
        roof = sm((888 - Y) / 3) * sm((q + 30) / 4) * sm((472 - q) / 4); amb += (roof * (.35 + .65 * sm((q - 200) / 60)))[..., None] * np.array([.05, .065, .12], np.float32)
        lane = rect(q, 430, 476, 880, BASE, 2); amb *= (1 - .25 * lane)[..., None]
    lane = sm((X - 470) / 8) * sm((610 - X) / 8) * sm((1396 - Y) / 10); amb *= (1 - .18 * lane)[..., None]
    # shades: emitter picture
    def shade(right):
        s = layer(lambda c: ((mir(c) if right else None), lamp_shades(c, right), c.set_source_rgb(1, 1, 1), c.fill())); m = arr(s)[1]; q = XM if right else X; lx, ly = (242, 1184) if right else LAMP_L
        g = np.exp(-(((q - lx) / 34) ** 2 + ((Y - ly - 4) / 30) ** 2)); return m[..., None] * (np.array([1., .66, .27], np.float32) + g[..., None] * np.array([.0, .24, .42], np.float32)), m
    e0, m0 = shade(0); e1, m1 = shade(1)
    return dict(alb=alb, a=a, front=fr, fa=fa, amb=amb, LL=LL, LR=LR, AL=AL, AR=AR, EL=e0, ER=e1, ML=m0, MR=m1, ML_=MO[0], MR_=MO[1], RL=RM[0], RR=RM[1])


# ---------- sky
def make_sky():
    y = np.linspace(0, 1, H)[:, None]; stops = [(0, (.020, .028, .100)), (.30, (.050, .064, .205)), (.62, (.115, .125, .330)), (1, (.12, .13, .33))]
    g = np.stack([np.interp(y, [s[0] for s in stops], [s[1][k] for s in stops]) for k in range(3)], -1); g = np.repeat(g, W, 1)
    n = cv2.resize(fbm(H // 4, W // 4, 60, 3), (W, H), interpolation=cv2.INTER_CUBIC); return (g * (1 + .07 * n[..., None])).astype(np.float32)
def make_clouds():
    h, w = 300, W // 2; r = np.random.default_rng(51); o = np.zeros((h, w)); a, b, amp = 13, 46, 1
    while a > .9: n = gaussian_filter(r.standard_normal((h, w)), (a, b), mode=('nearest', 'wrap')); o += amp * n / n.std(); amp *= .56; a /= 2; b /= 2
    o /= o.std(); yy = np.linspace(0, 1, h)[:, None]; env = np.sin(np.pi * yy) ** .8; m = sm((o + .9 * env - 1.0) / 2.2) * env
    m = np.hstack([m, m[:, :2]]); m = cv2.resize(m.astype(np.float32), ((w + 2) * 2, h * 3), interpolation=cv2.INTER_CUBIC)[:, :W]; return np.clip(m, 0, 1)
STR = np.random.default_rng(4); STARS = np.stack([STR.uniform(0, W, 120), STR.uniform(20, 900, 120), STR.uniform(.7, 1.9, 120), STR.uniform(.25, .9, 120), STR.uniform(0, 6.28, 120), STR.integers(4, 11, 120)], 1)

MOON0 = (140, 598)
def moon_state(t):                        # x, y, lit fraction; a list because two may share the sky in the montage
    arc = lambda x: 594 + 60 * ((x - 540) / 600) ** 2; f0, f1, f2 = .15, .50, .90
    if t < 8.25 or t >= 26.9: return [(*MOON0, f0)]
    if t < 10.4:
        o = [];
        x = lerp(MOON0[0], 1180, ss(t, 8.2, 9.05)); o.append((x, arc(x) + (MOON0[1] - arc(MOON0[0])) * (1 - ss(t, 8.2, 9.05)), f0))
        x = lerp(-90, 1180, ss(t, 8.85, 9.75)); o.append((x, arc(x), f1)); x = lerp(-90, 540, ss(t, 9.55, 10.35)); o.append((x, arc(x), f2)); return o
    k = ss(t, 24.8, 26.8); return [(lerp(540, MOON0[0], k), lerp(594, MOON0[1], k), lerp(f2, f0, ss(t, 24.9, 26.6)))]
MR = 40
def moon_img(f, r):
    n = int(r * 2 + 8); y, x = np.mgrid[0:n, 0:n].astype(np.float32) - n / 2 + .5; y /= r; x /= r; d = np.hypot(x, y); lim = np.sqrt(np.clip(1 - y * y, 0, 1))
    disc = np.clip((1 - d) * r + .5, 0, 1); lit = sm(((x + (2 * f - 1) * lim) * r) / (2.5 + 5 * lim) + .5) * disc
    tex = 1 - .10 * np.exp(-((x + .25) ** 2 + (y + .2) ** 2) / .06) - .12 * np.exp(-((x - .2) ** 2 + (y - .1) ** 2) / .05) - .08 * np.exp(-((x + .1) ** 2 + (y - .5) ** 2) / .03)
    return np.array([.93, .955, 1.], np.float32) * (lit * tex)[..., None] + np.array([.10, .125, .27], np.float32) * (disc * (1 - lit))[..., None], disc


def sky(t, cam):
    z, ox, oy = cam; out = SKY.copy(); q = clk(t)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s); c.scale(z, z); c.translate(-ox, -oy)
    for x, y, r, a, ph, k in STARS:
        a = a * (.72 + .28 * math.sin(2 * math.pi * k * q + ph)); g = cairo.RadialGradient(x, y, 0, x, y, r * 2.6); g.add_color_stop_rgba(0, .92, .95, 1, a); g.add_color_stop_rgba(.35, .8, .88, 1, a * .6); g.add_color_stop_rgba(1, .7, .8, 1, 0); c.set_source(g); c.arc(x, y, r * 2.6, 0, 7); c.fill()
    st, _ = arr(s); out += st
    yy, xx = GY, GX
    for mx, my, f in moon_state(t):
        px, py = (mx - ox) * z, (my - oy) * z
        if not -300 < px < W + 300: continue
        d = np.sqrt((xx - px) ** 2 + (yy - py) ** 2) / z; g = (.35 + .65 * f) * (.17 * np.exp(-np.maximum(d - MR, 0) / 38) + .10 * np.exp(-d / 190)); out[:1150] += g[:1150, :, None] * np.array([.62, .76, 1.], np.float32)
        im, a = moon_img(f, MR * z); h = im.shape[0]; A = np.float32([[1, 0, px - h / 2], [0, 1, py - h / 2]]); im = cv2.warpAffine(im, A, (W, 1150)); a = cv2.warpAffine(a, A, (W, 1150)); out[:1150] = out[:1150] * (1 - a[..., None]) + im
    sh = (q * W + 700 * ss(t, 8.2, 10.4) + 380 * ss(t, 24.7, 26.9)) % W if t < 27 else (q * W + 1080) % W   # one wrap per loop, hurried on during the montage and the last scene
    cm = np.roll(CLOUD, int(sh), 1) * (1 - sh % 1) + np.roll(CLOUD, int(sh) + 1, 1) * (sh % 1)
    A = np.float32([[z, 0, -ox * z], [0, z, (300 - oy) * z]]); cm = cv2.warpAffine(cm, A, (W, 1150), borderMode=cv2.BORDER_REPLICATE if z == 1 else cv2.BORDER_CONSTANT)[..., None] * .50
    out[:1150] = out[:1150] * (1 - cm) + np.array([.150, .172, .370], np.float32) * cm
    return out


# ---------- figures: every part is a mask with its own rounded normals, lit by the lamps
class Fig:
    def __init__(s, box, cam):
        s.z, s.ox, s.oy = cam; s.x0 = max(0, int((box[0] - s.ox) * s.z)); s.y0 = max(0, int((box[1] - s.oy) * s.z)); s.x1 = min(W, int((box[2] - s.ox) * s.z)); s.y1 = min(H, int((box[3] - s.oy) * s.z))
        s.h, s.w = s.y1 - s.y0, s.x1 - s.x0; s.A = np.zeros((s.h, s.w), np.float32); s.C = np.zeros((s.h, s.w, 3), np.float32); s.Nx = np.zeros_like(s.A); s.Ny = np.zeros_like(s.A); s.O = np.ones_like(s.A); s.pre = None
    def ctx(s, fmt):
        su = cairo.ImageSurface(fmt, s.w, s.h); c = cairo.Context(su); c.translate(-s.x0, -s.y0); c.scale(s.z, s.z); c.translate(-s.ox, -s.oy)
        if s.pre: s.pre(c)
        return su, c
    def part(s, fn, col, rnd=9., detail=None, occ=.42, bump=1.):
        su, c = s.ctx(cairo.FORMAT_A8); c.set_source_rgba(1, 1, 1, 1); fn(c); su.flush()
        m = np.ndarray((s.h, su.get_stride()), np.uint8, su.get_data())[:, :s.w].astype(np.float32) / 255
        ys = np.flatnonzero(m.max(1)); xs = np.flatnonzero(m.max(0))
        if len(ys) == 0: return
        p = int(rnd * s.z * 3) + 4; Y = slice(max(0, ys[0] - p), ys[-1] + p); X = slice(max(0, xs[0] - p), xs[-1] + p); m = m[Y, X]
        b = blur(m, rnd * s.z); b2 = blur(m, rnd * s.z * .45); hgt = b + .5 * b2
        gx = cv2.Sobel(hgt, cv2.CV_32F, 1, 0, ksize=3) / 8 * rnd * s.z * 2.3 * bump; gy = cv2.Sobel(hgt, cv2.CV_32F, 0, 1, ksize=3) / 8 * rnd * s.z * 2.3 * bump
        k = np.maximum(1, np.sqrt(gx * gx + gy * gy) / .97); gx /= k; gy /= k
        O = s.O[Y, X]; O *= 1 - occ * blur(m, 5 * s.z); O[:] = O * (1 - m) + m
        s.Nx[Y, X] = s.Nx[Y, X] * (1 - m) - gx * m; s.Ny[Y, X] = s.Ny[Y, X] * (1 - m) - gy * m; s.A[Y, X] = s.A[Y, X] * (1 - m) + m
        col = np.array(col, np.float32); C = s.C[Y, X]
        if detail is None: C[:] = C * (1 - m[..., None]) + col * m[..., None]
        else:
            su, c = s.ctx(cairo.FORMAT_ARGB32); detail(c); r, a = arr(su); r, a = r[Y, X], a[Y, X]; C[:] = C * (1 - m[..., None]) + (col * (1 - a[..., None]) + r) * m[..., None]


def ik(a, b, l1, l2, sgn):
    dx, dy = b[0] - a[0], b[1] - a[1]; d = max(1e-3, math.hypot(dx, dy)); dd = min(d, (l1 + l2) * .998); e = (a[0] + dx / d * dd, a[1] + dy / d * dd)
    k = cl((l1 * l1 + dd * dd - l2 * l2) / (2 * l1 * dd), -1, 1); an = math.atan2(dy, dx) + sgn * math.acos(k); return (a[0] + l1 * math.cos(an), a[1] + l1 * math.sin(an)), e


SKIN = (.84, .64, .53)
def person(F, k, hip, lean, tilt, hN, hF, fN, fF, sh_up=0., point=0., breath=0., knit=None, toe=(0, 0), seat=0., tw=1., palm=0.):
    """profile figure facing +x. k: 'boy' | 'woman'. lean/tilt in degrees, forward positive. h* hands, f* ankles.
    tw: 1 = profile, 0 = back of the head (used while the neighbour turns round)"""
    boy = k == 'boy'; T, HH, U, FO, TH, SN = (103, 73, 70, 64, 93, 86) if boy else (124, 77, 84, 78, 110, 101); la = math.radians(lean)
    ax = (math.sin(la), -math.cos(la)); fw = (math.cos(la), math.sin(la)); at = lambda u, v: (hip[0] + ax[0] * T * u + fw[0] * v, hip[1] + ax[1] * T * u + fw[1] * v)
    sho = at(.93, 1); sho = (sho[0], sho[1] - sh_up - breath); ne = at(1.03, 3); ne = (ne[0], ne[1] - breath)
    ha = math.radians(tilt * .55 + lean * .45); nl = 14 if boy else 11; neck = (ne[0] + math.sin(ha) * nl + 3, ne[1] - math.cos(ha) * nl); hb = math.radians(tilt); hc = (neck[0] + 5 * math.cos(hb) + .40 * HH * math.sin(hb), neck[1] + 5 * math.sin(hb) - .40 * HH * math.cos(hb))
    hp = lambda x, y: (hc[0] + HH * (x * math.cos(hb) - y * math.sin(hb)), hc[1] + HH * (x * math.sin(hb) + y * math.cos(hb)))
    top, top2, leg, hair = ((.50, .60, .74), (.40, .49, .63), (.30, .33, .45), (.20, .165, .17)) if boy else ((.72, .52, .60), (.58, .41, .50), (.36, .36, .52), (.27, .19, .18))
    def arm(h, far):
        s0 = (sho[0] + (4 if far else -2), sho[1] + 6); el, wr = ik(s0, h, U, FO, 1); q = .88 if far else 1; r = (12.5, 10.5, 7.8) if boy else (14.5, 12, 8.2); c0 = top2 if far else top
        dx, dy = wr[0] - el[0], wr[1] - el[1]; d = math.hypot(dx, dy); ux, uy = dx / d, dy / d; he = (wr[0] + ux * 9, wr[1] + uy * 9)
        def hand(c):
            c.save(); c.translate(wr[0] + ux * 7, wr[1] + uy * 7); c.rotate(math.atan2(uy, ux)); c.scale(1, .66); c.arc(0, 0, 9.4, 0, 7); c.restore(); c.fill()
            if palm > .5 and not far:
                for q, l in ((-.42, 17), (-.14, 20), (.14, 20), (.42, 16)): a = math.atan2(uy, ux) + q; tube(c, [(wr[0] + ux * 9, wr[1] + uy * 9), (wr[0] + ux * 6 + l * math.cos(a), wr[1] + uy * 6 + l * math.sin(a))], (3.6, 2.3))
                tube(c, [(wr[0] + ux * 4, wr[1] + uy * 4), (wr[0] + ux * 9 + uy * 11, wr[1] + uy * 9 - ux * 11)], (3.4, 2.4))
            elif point: tube(c, [(wr[0] + ux * 10, wr[1] + uy * 10), (wr[0] + ux * 19, wr[1] + uy * 19 + 1)], (4., 3.))
            else: tube(c, [(wr[0] + ux * 10, wr[1] + uy * 10), (wr[0] + ux * 16, wr[1] + uy * 16)], (5.4, 3.8)); tube(c, [(wr[0] + ux * 4 + uy * 3, wr[1] + uy * 4 - ux * 3), (wr[0] + ux * 11 + uy * 8, wr[1] + uy * 11 - ux * 8)], (3.6, 2.6))
        F.part(hand, [v * (.9 if far else 1) for v in SKIN], 4)
        F.part(lambda c: tube(c, [s0, el, wr], [v * q for v in r]), c0, 7, lambda c: (line(c, [(wr[0] - ux * 5 - uy * 9, wr[1] - uy * 5 + ux * 9), (wr[0] - ux * 5 + uy * 9, wr[1] - uy * 5 - ux * 9)], 2, [v * .7 for v in c0]), line(c, [(el[0] - uy * 2, el[1] + ux * 2), (el[0] + 7, el[1] - 9)], 1.8, [v * .72 for v in c0], .7)))
    def legp(f, far, ty):
        h0 = (hip[0] + (3 if far else 0), hip[1] + 2); kn, an = ik(h0, f, TH, SN, -1); q = .92 if far else 1; r = (19, 14.5, 9.5) if boy else (18, 14, 9); col = [v * (.8 if far else 1) for v in leg]; tr = math.radians(ty)
        def shoe(c): c.save(); c.translate(an[0], an[1] + 5); c.rotate(tr); c.move_to(-9, -7); c.curve_to(-12, 2, -11, 9, -8, 9); c.line_to(21, 9); c.curve_to(27, 8, 25, 0, 16, -2); c.curve_to(10, -4, 8, -8, 6, -9); c.close_path(); c.fill(); c.restore()
        F.part(shoe, (.66, .67, .74) if boy else (.40, .32, .38), 4); 
        if boy: F.part(lambda c: tube(c, [h0, kn, an], [v * q for v in r]), col, 9, lambda c: line(c, [(kn[0] - 4, kn[1] + 10), (kn[0] + 6, kn[1] + 4)], 1.8, [v * .7 for v in col]))
        else: F.part(lambda c: tube(c, [(lerp(kn[0], an[0], .5), lerp(kn[1], an[1], .5)), an], (10 * q, 8 * q)), [v * (.8 if far else .95) for v in (.62, .52, .56)], 6)
        return kn, an
    arm(hF, 1); legp(fF, 1, toe[1]); kn, an = legp(fN, 0, toe[0])
    if not boy:                           # long skirt, follows knee and shin in both the seated and the standing pose
        k2, a2 = ik(hip, fF, TH, SN, -1); m = lambda p, q, u: (lerp(p[0], q[0], u), lerp(p[1], q[1], u)); fr_ = kn if kn[0] > k2[0] else k2; h1 = m(kn, an, .72); h2 = m(k2, a2, .72); xf, xb = max(h1[0], h2[0]), min(h1[0], h2[0]); yh = max(h1[1], h2[1]); st = 1 - seat; fe = lambda u: max(lerp(hip[0] + 25, xf + 20, u), fr_[0] + 12)
        P = [at(.22, 22), (lerp(fr_[0] - 40, hip[0] + 25, st), lerp(fr_[1] - 23, hip[1] + 14, st)), (lerp(fr_[0] - 4, fe(.40), st), fr_[1] - 18 * seat - 8 * st), (lerp(fr_[0] + 15, fe(.58), st), fr_[1] + 8 + 14 * st), (lerp(xf + 17, max(xf + 19, fr_[0] + 12), st), yh - 34), (xf + 22, yh + 8), (xf + 22, yh + 8), (xf + 21, yh + 9), ((xf + xb) / 2, yh + 13), (xb - 20, yh + 9), (xb - 21, yh + 8), (xb - 21, yh + 8), (lerp(xb - 13, xb - 24, st), yh - 44), (lerp(fr_[0] - 42, hip[0] - 29, st), lerp(fr_[1] + 22, hip[1] + 60, st)), (hip[0] - 24, hip[1] + 17), at(.05, -25), at(.22, -15)]
        F.part(lambda c: (smooth(c, P, 1.), c.fill()), leg, 11, lambda c: [line(c, [(lerp(hip[0], fr_[0], u) , lerp(hip[1], fr_[1], u) + 6), (lerp(xb - 14, xf + 14, u), yh + 10)], 2, [v * .72 for v in leg], .6) for u in (.35, .62, .9)])
    # neck, torso, collar
    F.part(lambda c: tube(c, [ne, neck, hp(-.04, .12)], (12, 10.5, 11) if boy else (11, 9.5, 11)), [v * .95 for v in SKIN], 6, bump=.6)
    tp = [at(-.10, -24), at(.10, -25), at(.40, -24), at(.70, -27), at(.90, -21), at(1.03, -9), at(1.05, 9), at(.93, 18), at(.74, 25), at(.45, 24), at(.15, 24), at(-.10, 23)] if boy else [at(-.06, -28), at(.08, -29), at(.36, -22), at(.66, -28), at(.88, -23), at(1.02, -10), at(1.04, 8), at(.92, 18), at(.70, 33), at(.50, 28), at(.30, 24), at(-.06, 27)]
    tp = [(x, y - breath * (1 if i in range(3, 9) else 0) - (sh_up * .6 if 4 <= i <= 7 else 0)) for i, (x, y) in enumerate(tp)]
    def tdet(c):
        w = [v * .72 for v in top]
        if boy: line(c, [at(.02, -30), at(.02, 30)], 2.2, w); line(c, [at(.60, 30), at(.60, -34)], 10, (.80, .84, .90), .85); line(c, [at(.50, 30), at(.50, -34)], 3, (.80, .84, .90), .85); line(c, [at(.25, 20), at(.18, 4), at(.2, -6)], 1.8, w, .6)
        elif tw > .5: line(c, [at(.98, 14), at(.70, 25), at(.0, 21)], 4.5, (.86, .80, .84)); line(c, [at(.06, -32), at(.06, 24)], 2.2, w); [line(c, [at(.12 + .1 * i, -30), at(.12 + .1 * i, 22)], 1.1, w, .35) for i in range(9)]
    F.part(lambda c: (smooth(c, tp, 1.), c.fill()), top, 14, tdet)
    F.part(lambda c: tube(c, [at(1.02, -9), at(1.05, 10)], (8, 7.5)) if boy else tube(c, [at(1.01, -10), at(1.02, 9)], (6, 6)), top2 if boy else (.86, .80, .84), 4)
    # head: plain profile, no features
    fc = [(.02, -.47), (.22, -.42), (.335, -.27), (.355, -.12), (.345, -.05), (.425, .085), (.36, .13), (.375, .20), (.36, .27), (.35, .36), (.27, .45), (.12, .43), (-.02, .33), (-.20, .28), (-.36, .10), (-.42, -.10), (-.33, -.34), (-.16, -.45)]
    if boy: fc = [(x * (.97 if x > .36 else 1.02), y) for x, y in fc]
    F.part(lambda c: (smooth(c, [hp(p[0] * tw, p[1]) for p in fc], .95), c.fill()), SKIN, 11, lambda c: (c.arc(*hp(.17, .16), HH * .13, 0, 7), c.set_source_rgba(.90, .56, .48, .30), c.fill()), bump=.42)
    hr = [(.10, -.545), (.29, -.47), (.385, -.33), (.34, -.25), (.24, -.27), (.15, -.20), (.12, -.05), (.06, -.04), (.03, .10), (-.05, .15), (-.10, .27), (-.24, .30), (-.36, .18), (-.46, -.06), (-.42, -.30), (-.27, -.48), (-.08, -.555)] if boy else [(.08, -.525), (.25, -.45), (.345, -.30), (.29, -.24), (.18, -.16), (.10, -.03), (.0, .06), (-.08, .16), (-.20, .25), (-.33, .19), (-.45, -.02), (-.42, -.28), (-.28, -.46), (-.10, -.535)]
    hd = [v * 1.75 for v in hair]
    if tw < 1: hr = [(lerp(.41 * math.cos(q), p[0], tw), lerp(-.13 + .43 * math.sin(q), p[1], tw)) for p, q in zip(hr, np.linspace(-1.35, 4.5, len(hr)))]
    bun = lambda: F.part(lambda c: (c.arc(*hp(-.45 * tw, -.36 - .06 * (1 - tw)), HH * .20, 0, 7), c.fill()), hair, 7, lambda c: [(c.set_line_width(1.5), c.set_source_rgba(*hd, .7), c.arc(*hp(-.45 * tw + .03 * i, -.36 - .06 * (1 - tw)), HH * (.06 + .05 * i), .6, 4.2), c.stroke()) for i in range(3)])
    if not boy and tw >= .6: bun()
    F.part(lambda c: (smooth(c, [hp(*p) for p in hr], .95), c.fill()), hair, 9, lambda c: [(c.set_line_width(1.5), c.set_source_rgba(*hd, .55), c.move_to(*hp(*a)), c.curve_to(*hp(*b), *hp(*e), *hp(*g)), c.stroke()) for a, b, e, g in (((.26, -.38), (.05, -.44), (-.20, -.38), (-.34, -.12)), ((.24, -.32), (.02, -.34), (-.18, -.26), (-.27, .02)), ((.16, -.24), (.0, -.24), (-.12, -.14), (-.2, .12)))] + ([] if boy else []))
    if not boy and tw < .6: bun()
    if tw > .6: F.part(lambda c: (c.save(), c.translate(*hp(-.035, .075)), c.rotate(hb + .15), c.scale(.62, 1), c.arc(0, 0, HH * .105, 0, 7), c.restore(), c.fill()), [v * .97 for v in SKIN], 3, bump=.4, occ=.2, detail=lambda c: (c.arc(*hp(-.03, .08), HH * .04, 0, 7), c.set_source_rgba(.5, .28, .24, .5), c.fill()))
    if knit: knit(F)
    arm(hN, 0)
    return hc, hp


# ---------- choreography
def stepper(t, a, b, x0, x1, n, base):    # walking: hip x, two ankle positions, bob; planted feet do not slide
    u = ss(t, a, b); x = lerp(x0, x1, u); st = (x1 - x0) / n; env = math.sin(math.pi * u) ** .5 if 0 < u < 1 else 0; o = []
    for q in (0, .5):
        p = (u * n / 2 + q + .25) % 1; rel = lerp(.5, -.5, p * 2) if p < .5 else lerp(-.5, .5, ss(p, .5, 1.)); o.append((x + rel * st * env, base - (16 * math.sin(math.pi * (p - .5) * 2) * env if p >= .5 else 0)))
    return x, o[0], o[1], 5 * env * abs(math.sin(math.pi * u * n))


HOLD_B, REST_B = (293, 1249), (276, 1259)
def boy(t, F):
    br = 1.2 * osc(t, 8); up = keys(t, 0, (12.35, 12.95, 1), (25.4, 26.1, 0)); w1 = ss(t, 12.55, 13.35); w2 = ss(t, 24.8, 25.6); x = lerp(lerp(205, 298, w1), 205, w2)
    if t < 20: _, a, b, bob = stepper(t, 12.6, 13.35, 252, 298, 2, 1418)
    else: _, a, b, bob = stepper(t, 24.8, 25.6, 298, 236, 2, 1418)
    a, b = (a[0] - 9 * up, a[1]), (b[0] + 8 * up, b[1]); sit = (262, 1388), (272, 1390); fN = tuple(lerp(p, q, up) for p, q in zip(sit[0], a)); fF = tuple(lerp(p, q, up) for p, q in zip(sit[1], b))
    hip = (x, lerp(1304, 1240, up) + bob * .6)
    lean = keys(t, 17, (.95, 1.85, 8), (6.45, 6.9, 13), (7.12, 7.55, 25), (7.88, 8.28, 1), (8.4, 8.8, 15), (9.05, 9.45, 22), (9.75, 10.2, 30), (10.45, 10.85, -3), (11.0, 11.35, 19), (12.35, 12.7, 24), (12.75, 13.4, 9), (15.0, 15.35, -2), (17.05, 17.45, 10), (18.3, 18.55, 3), (19.7, 20.3, 0), (24.75, 25.1, 4), (25.3, 25.7, 20), (25.75, 26.2, 10), (26.3, 27.1, 17)) + .5 * osc(t, 8, 1)
    tilt = keys(t, 34, (.9, 1.7, -3), (6.42, 6.8, 26), (7.1, 7.45, 12), (7.75, 8.15, -5), (8.4, 8.8, 14), (9.05, 9.45, 30), (9.75, 10.2, 50), (10.42, 10.8, -24), (11.0, 11.35, 16), (12.3, 12.7, 10), (12.75, 13.4, 24), (14.98, 15.25, -7), (17.05, 17.4, 14), (18.25, 18.55, -3), (22.4, 22.8, -6), (24.8, 25.2, 8), (26.3, 27.1, 34)) + .8 * osc(t, 8, 2)
    if t < 1: tilt += 1.5 * osc(t, 16)
    sw = (346, 1253); rest = (342, 1258); wv = ss(t, 22.95, 23.2) * (1 - ss(t, 24.1, 24.35)); wave = (364 + 12 * wv * math.sin(2 * math.pi * 1.9 * (t - 22.95)), 1078 + 2 * wv)
    hN = keys2(t, HOLD_B, (6.42, 6.68, (300, 1232)), (6.72, 7.05, (300, 1249)), (7.1, 7.34, (318, 1216)), (7.3, 7.6, (341, 1238)), (7.88, 8.08, (300, 1212)), (8.02, 8.32, (252, 1236)), (8.4, 8.8, REST_B), (11.0, 11.38, sw), (12.15, 12.5, (322, 1256)), (12.6, 13.3, rest), (14.98, 15.3, (334, 1246)), (15.9, 16.6, rest), (17.05, 17.5, sw), (18.25, 18.5, rest), (22.45, 22.95, wave), (24.25, 24.7, (330, 1250)), (24.9, 25.6, (300, 1256)), (25.9, 26.15, (304, 1246)), (26.2, 26.6, (300, 1236)), (26.65, 27.1, HOLD_B))
    hang = (hip[0] + 2, hip[1] + 44)       # far arm straight down, hidden behind the body
    hF = keys2(t, (302, 1244), (6.42, 7.0, (306, 1254)), (7.85, 8.25, (300, 1260)), (10.45, 10.8, (285, 1262)), (12.35, 12.95, hang), (25.2, 25.75, (306, 1259)), (26.3, 27.1, (302, 1244)))
    ym = keys(t, 0, (10.42, 10.72, 1), (11.0, 11.25, 0))
    if ym > 0:                            # yawn: the near hand covers the mouth
        la = math.radians(lean); m = (hip[0] + math.sin(la) * 125 + 32, hip[1] - math.cos(la) * 125 - 1); hN = (lerp(hN[0], m[0], ym), lerp(hN[1], m[1], ym))
    pt = 1 if (7.2 < t < 8.0 or 11.2 < t < 12.3 or 17.3 < t < 18.35) else 0
    return person(F, 'boy', hip, lean, tilt, hN, hF, fN, fF, sh_up=6 * ym, point=pt, breath=br, toe=(8 * (1 - up), 10 * (1 - up)), palm=wv)


def knit_len(t): return keys(t, 34, (8.4, 8.9, 46), (9.0, 9.6, 58), (9.7, 10.3, 72), (25.0, 25.01, 34))
def woman(t, F):                          # drawn facing +x in mirrored coordinates (x = 1080 - world x)
    br = 1.3 * osc(t, 7, 1); up = keys(t, 0, (20.35, 21.0, 1), (26.05, 26.7, 0)); go = t > 23
    if not go: x, a, b, bob = stepper(t, 20.8, 21.85, 172, 298, 3, 1414)
    else: x, a, b, bob = stepper(t, 24.85, 26.0, 298, 168, 3, 1414)
    face = 1.
    if 24.6 < t < 24.95: face = math.cos(math.pi * ss(t, 24.6, 24.95))
    elif 24.95 <= t < 25.95: face = -1.
    elif 25.95 <= t < 26.3: face = -math.cos(math.pi * ss(t, 25.95, 26.3))
    s = math.copysign(max(abs(face), .84), face); hx = lerp(130, x - 4, up); hip = (hx, lerp(1314, 1204, up) + bob * .6)
    if s != 1: F.pre = lambda c: (c.translate(1080, 0), c.scale(-1, 1), c.translate(hx, 0), c.scale(s, 1), c.translate(-hx, 0))
    else: F.pre = lambda c: (c.translate(1080, 0), c.scale(-1, 1))
    if s < 0: a, b = [(2 * hx - p[0], p[1]) for p in (a, b)]
    a, b = (a[0] - 7 * up, a[1]), (b[0] + 7 * up, b[1]); fN = tuple(lerp(p, q, up) for p, q in zip((236, 1414), a)); fF = tuple(lerp(p, q, up) for p, q in zip((250, 1414), b))
    lean = keys(t, 5, (12.6, 13.1, 2), (12.95, 13.4, -2), (13.65, 14.2, 21), (14.9, 15.5, 1), (18.3, 18.8, 21), (19.5, 20.05, 1), (20.3, 20.6, 24), (20.65, 21.2, 4), (21.8, 22.2, 1), (24.9, 25.2, 4), (26.05, 26.35, 22), (26.4, 26.9, 5)) + .4 * osc(t, 7, 2)
    tilt = keys(t, 25, (12.55, 13.0, -4), (13.65, 14.05, 16), (14.9, 15.4, 2), (15.9, 16.6, 16), (18.15, 18.35, -4), (18.4, 18.8, 14), (19.5, 19.95, -4), (20.3, 20.6, 8), (20.7, 21.3, -2), (24.6, 25.0, 6), (26.6, 27.3, 25)) + .8 * osc(t, 7, 3)
    kn = keys(t, 1, (12.45, 12.75, 0), (26.95, 27.3, 1)); kx, ky = 4.5 * osc(t, 44) * kn, 3 * osc(t, 44, 1.6) * kn
    K = (190, 1248); lap = (174, 1268); lapF = (196, 1268); over = (214, 1222); at_ = (232, 1257); sw = (234, 1262); wv = ss(t, 22.2, 22.4) * (1 - ss(t, 23.95, 24.1)); wave = (379 + 11 * wv * math.sin(2 * math.pi * 1.5 * (t - 22.35)), 1068)
    fwd = (hx + 78, hip[1] - 2); side = (hx + 9, hip[1] + 48); hang = (hx + 1, hip[1] + 60)      # near arm at her side; far arm straight down behind the body
    hN = keys2(t, K, (12.45, 12.9, lap), (13.6, 13.95, over), (13.88, 14.24, at_), (14.29, 14.38, sw), (14.85, 15.15, over), (15.05, 15.5, lap), (18.28, 18.58, over), (18.52, 18.84, at_), (18.89, 18.98, sw), (19.45, 19.75, over), (19.65, 20.1, lap), (20.35, 20.7, (hx + 30, 1262)), (20.7, 21.15, side), (21.82, 22.12, fwd), (22.0, 22.38, wave), (24.0, 24.3, fwd), (24.16, 24.48, side), (26.05, 26.6, lap), (26.7, 27.2, K)); hN = (hN[0] + kx, hN[1] + ky)
    hF = keys2(t, (206, 1246), (12.45, 12.9, lapF), (20.35, 20.85, hang), (26.1, 26.6, lapF), (26.7, 27.2, (206, 1246))); hF = (hF[0] - kx * .8, hF[1] + ky * .7)
    put = ss(t, 20.3, 20.6) * (1 - ss(t, 26.65, 27.0)); L = knit_len(t)
    def knit(F):
        if put > .995 and 21 < t < 26.3: return
        cx, cy = lerp((hN[0] + hF[0]) / 2 + 10 if t < 13.4 or t > 26.6 else 195, 150, put), lerp((hN[1] + hF[1]) / 2 if t < 13.4 or t > 26.6 else 1268, 1318, put); l = L * (1 - .6 * put); w = 26
        P = [(cx - w, cy - 2), (cx, cy + 1), (cx + w, cy - 3), (cx + w + 3, cy + l * .5), (cx + w - 1, cy + l), (cx, cy + l + 3), (cx - w - 2, cy + l - 2), (cx - w - 4, cy + l * .5)]
        def det(c):
            for j in range(int(l // 6) + 1):
                for i in range(9): x0, y0 = cx - w + i * 6.6, cy + 3 + j * 6; line(c, [(x0, y0), (x0 + 3, y0 + 3.4), (x0 + 6, y0)], 1.3, (.50, .54, .68), .75)
            line(c, [(cx - w - 5, cy + l * .62), (cx + w + 5, cy + l * .62)], 5, (.60, .44, .54), .8)
        F.part(lambda c: (smooth(c, P, .8), c.fill()), (.80, .83, .92), 5, det); F.part(lambda c: (line(c, [(cx - w - 8, cy - 12 - ky), (cx + 14, cy + 1)], 3 * (1 - put) + .01, (1, 1, 1)), line(c, [(cx + w + 8, cy - 13 + ky), (cx - 12, cy + 1)], 3 * (1 - put) + .01, (1, 1, 1))), (.86, .88, .94), 2, occ=.1)
    pt = 1 if (13.75 < t < 15.1 or 18.4 < t < 19.7) else 0
    return person(F, 'woman', hip, lean, tilt, hN, hF, fN, fF, point=pt, breath=br, knit=knit, seat=1 - up, tw=abs(face) / abs(s), palm=wv)


def props(c, t):                          # book, curtains (lit like the set)
    o = keys(t, 1, (6.5, 6.95, 0), (26.15, 26.6, 1)); x, y = 301, DESK - 2; pc, cv = (.95, .94, .92), (.17, .30, .62); L = 52
    a0, a1 = math.radians(lerp(3, 40, o)), math.radians(lerp(3, 92, o)); P = lambda a, l, h=0: (x + l * math.cos(a) - h * math.sin(a), y - l * math.sin(a) - h * math.cos(a)); th = 8 * (1 - o)
    x = lerp(284, 301, o)
    c.move_to(*P(a0, 0)); c.line_to(*P(a0, L - 3)); n = 6
    for i in range(1, n + 1): c.line_to(*P(lerp(a0, a1, (i - .5) / n), (L - 7) * (1 - .10 * o * math.sin(math.pi * i / n)), th * (i - .5) / n)); c.line_to(*P(lerp(a0, a1, i / n), L - 3, th * i / n))
    c.line_to(*P(a1, 0, th)); c.close_path(); fillg(c, x, y - 40, x + 40, y, pc, (.74, .74, .80))
    for i in range(1, n): line(c, [P(lerp(a0, a1, i / n), 6, th * i / n), P(lerp(a0, a1, i / n), L - 5, th * i / n)], 1.1, (.42, .42, .54), .8)
    line(c, [P(a0, 0), P(a0, L)], 3.4, cv); line(c, [P(a1, 0, th), P(a1, L, th)], 3.4, [v * 1.15 for v in cv]); line(c, [P(a0, 0), P(a1, 0, th)], 4, cv)
    for mr in (0, 1):                     # curtains drawn back beside each window
        c.save(); mir(c) if mr else None; col = (.70, .74, .84) if not mr else (.80, .70, .76); w = 2.2 * osc(t, 5, mr * 1.7)
        c.move_to(364, 926); c.line_to(399, 926); c.line_to(399, 1206 if mr else 1206); c.curve_to(392 + w, 1210, 386 + w * 2, 1206, 380 + w * 2, 1209); c.curve_to(386 + w, 1120, 372, 1010, 364, 926); c.close_path(); fillg(c, 364, 0, 399, 0, [v * 1.05 for v in col], [v * .74 for v in col])
        for i in range(4): line(c, [(371 + 7.5 * i, 930), (379 + 5 * i + w * .4, 1080), (384 + 4.2 * i + w * 1.6, 1204)], 1.8, [v * .55 for v in col], .55)
        line(c, [(352, 925), (400, 925)], 5, (.72, .73, .80)); c.arc(352, 925, 5, 0, 7); c.set_source_rgb(.80, .81, .88); c.fill(); c.restore()


# ---------- lamps, light on the ground, camera
def lamps(t): f = lambda a: sm(np.float32((t - a) / .3)); return float(1 - f(SW[0]) + f(SW[2])), float(1 - f(SW[1]) + f(SW[3]))
def spread(t):                            # reach of each pool towards the middle of the lane (540)
    L = keys(t, 0, (12.2, 12.4, 0), (18.12, 18.7, .55), (19.45, 20.5, 1), (20.6, 22.4, 1.45), (24.7, 26.9, 0)); R = keys(t, 0, (19.45, 20.5, 1), (20.6, 22.4, 1.45), (24.7, 26.9, 0)); return L, R
def camera(t):
    k = cl((t - 2.9) / 3.3); k = k * k * (3 - 2 * k) * (1 - ss(t, 6.15, 7.15)); z = 1 + .234 * k; return z, 205 * k, 352 * k


_cam = [None, None]
def warped(cam):
    if _cam[0] == cam: return _cam[1]
    z, ox, oy = cam; A = np.float32([[z / S, 0, -ox * z], [0, z / S, -oy * z]])
    if z == 1 and ID[0] is not None: M = ID[0]
    else:
        fl = cv2.INTER_AREA if z == 1 else cv2.INTER_LINEAR; M = {k: (cv2.resize(v, (W, H), interpolation=cv2.INTER_AREA) if z == 1 else cv2.warpAffine(v, A, (W, H), flags=fl, borderMode=cv2.BORDER_REPLICATE)) for k, v in ST.items()}
        if z == 1: ID[0] = M
    _cam[:] = [cam, M]; return M
ID = [None]


def shade_fig(F, lampdefs, flip):
    """lamp lambert + moon rim on a figure crop -> linear light colour"""
    z = F.z; X = (GX[F.y0:F.y1, F.x0:F.x1] + .5) / z + F.ox; Y = (GY[F.y0:F.y1, F.x0:F.x1] + .5) / z + F.oy; Nz = np.sqrt(np.clip(1 - F.Nx ** 2 - F.Ny ** 2, 0, 1)); L = np.zeros((F.h, F.w, 3), np.float32)
    amb = (.70 + .30 * (-F.Ny * .6 + Nz * .4)); L += amb[..., None] * np.array([.130, .160, .325], np.float32)
    s = -1 if flip else 1; rim = np.clip(F.Nx * s * .80 - F.Ny * .60, 0, 1) ** 2.0; L += rim[..., None] * np.array([.36, .48, .82], np.float32)
    for (lx, ly), k in lampdefs:
        if k <= 0: continue
        dx, dy, dz = lx - X, ly - Y, 46.; d = np.sqrt(dx * dx + dy * dy + dz * dz); lam = np.clip(((F.Nx * dx + F.Ny * dy + Nz * dz) / d + .35) / 1.35, 0, 1) ** 1.25; I = k * (.20 + 1.45 * lam) / (1 + (d / 128) ** 2); L += I[..., None] * AMBER * np.array([1.05, 1.08, 1.25], np.float32)
    return L * F.O[..., None]


def frame(t):
    cam = camera(t); z, ox, oy = cam; M = warped(cam); kL, kR = lamps(t); out = sky(t, cam)
    # movable props go into the set's albedo
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s); c.scale(z, z); c.translate(-ox, -oy); props(c, t); y0, y1 = int((900 - oy) * z), int((1290 - oy) * z); s.flush()
    p = np.ndarray((H, W, 4), np.uint8, s.get_data())[y0:y1].astype(np.float32) / 255; alb = M['alb'].copy(); alb[y0:y1] = alb[y0:y1] * (1 - p[..., 3:]) + p[..., 2::-1]
    fb = Fig((46, 862, 425, 1446), cam); boy(t, fb); fw = Fig((655, 862, 1034, 1446), cam); woman(t, fw)
    LL, LR = M['LL'] * kL, M['LR'] * kR; amb = M['amb'].copy()
    # moonlight patches show, and the eye adapts to the dark, as far as the lamp in that room is off
    amb *= (1 - .42 * (M['RL'] * kL + M['RR'] * kR))[..., None]; amb += (M['ML_'] * (1 - .92 * kL) + M['MR_'] * (1 - .92 * kR))[..., None] * np.array([.15, .20, .36], np.float32)
    for F, Lm, (lx, ly), q in ((fb, LL, LAMP_L, 1.17), (fw, LR, LAMP_R, 1.17)):   # soft shadow thrown on the wall, contact shadow on the floor
        px, py = (lx - ox) * z - F.x0, (ly - oy) * z - F.y0; sh = cv2.warpAffine(F.A, np.float32([[q, 0, px * (1 - q)], [0, q, py * (1 - q)]]), (F.w, F.h)); sh = blur(sh, 10 * z); Lm[F.y0:F.y1, F.x0:F.x1] *= 1 - .50 * sh; amb[F.y0:F.y1, F.x0:F.x1] *= (1 - .30 * blur(F.A, 12 * z))[..., None]
    # pools on the paving in front of the houses
    gy0 = int((1380 - oy) * z); X = (GX[gy0:] + .5) / z + ox; Y = (GY[gy0:] + .5) / z + oy; sL, sR = spread(t); g = sm((Y - 1470) / 6) + (1 - sm((Y - 1470) / 6)) * sm((X - 452) / 14) * sm((628 - X) / 14) * sm((Y - 1398) / 12)
    pl = lambda cx, rx, ry, cy: sm(1.12 - np.sqrt(((X - cx) / rx) ** 2 + ((Y - cy) / np.where(Y > cy, ry, ry * .8)) ** 2)) ** 1.15
    eL, eR = 478 + 68 * sL, 602 - 68 * sR     # inner edges
    PL = pl((60 + eL) / 2, (eL - 60) / 2 * 1.12, 105 + 14 * sL, 1512) * 1.0; PR = pl((1020 + eR) / 2, (1020 - eR) / 2 * 1.12, 105 + 14 * sR, 1512) * 1.0
    j = max(0, min(sL, sR) - .7) / .75; PJ = pl(540, 330, 112, 1512) * .78 * j * kL * kR
    amb[gy0:] *= (1 - .45 * np.minimum(1, PL * kL + PR * kR) * g)[..., None]; LL[gy0:] += PL * g * kL; LR[gy0:] += PR * g * kR; LL[gy0:] = np.maximum(LL[gy0:], PJ * g + .35 * LL[gy0:]) if j > 0 else LL[gy0:]
    lit = alb * (amb + (LL + LR)[..., None] * AMBER * 1.35)
    for m, e, k in ((M['ML'], M['EL'], kL), (M['MR'], M['ER'], kR)): lit = lit * (1 - m * k)[..., None] + e * (1.7 * k)
    for F, ld, fl in ((fb, [(LAMP_L, kL)], 0), (fw, [(LAMP_R, kR)], 1)):
        r = lit[F.y0:F.y1, F.x0:F.x1]; r[:] = r * (1 - F.A[..., None]) + F.C * shade_fig(F, ld, fl)
    Lf = amb * 1.25 + LR[..., None] * AMBER * 1.2; lit = lit * (1 - M['fa'][..., None]) + M['front'] * Lf
    lit = 1 - np.exp(-1.55 * lit); a = M['a'][..., None]; out = out * (1 - a) + lit * a
    gl = (M['AL'] * kL + M['AR'] * kR)
    if j > 0: gl[gy0:] += .05 * PJ * g
    # steam over the cup
    q = clk(t); cup = (799, 1258); s = cairo.ImageSurface(cairo.FORMAT_A8, W, H); c = cairo.Context(s); c.scale(z, z); c.translate(-ox, -oy)
    for i in range(3):
        c.set_line_width(3.2); c.set_line_cap(cairo.LINE_CAP_ROUND)
        for u in np.arange(0, 1, .06):
            f = lambda v: (cup[0] + (i - 1) * 4 + (3 + 7 * v) * math.sin(5 * v + i * 2.1 - 2 * math.pi * (9 + i) * q), cup[1] - 62 * v); c.set_source_rgba(1, 1, 1, .30 * math.sin(math.pi * min(1, u + .05)) ** 1.2); c.move_to(*f(u)); c.line_to(*f(u + .06)); c.stroke()
    s.flush(); yy = slice(int((1185 - oy) * z), int((1262 - oy) * z)); xx = slice(int((770 - ox) * z), int((830 - ox) * z)); st = blur(np.ndarray((H, s.get_stride()), np.uint8, s.get_data())[yy, xx].astype(np.float32) / 255, 2 * z)
    out[yy, xx] += st[..., None] * (np.array([.05, .06, .10], np.float32) + kR * np.array([.30, .20, .09], np.float32)) * (1 - fw.A[yy.start - fw.y0:yy.stop - fw.y0, xx.start - fw.x0:xx.stop - fw.x0, None])
    out = out + (1 - np.clip(out, 0, 1)) * gl[..., None] * np.array([1., .60, .25], np.float32)
    out *= VIG
    for i in range(8):
        a, b = SC[i], SC[i + 1]
        if a <= t < b:
            al = (1 if i == 0 else cl((t - a + 1 / 30) / .15)) * (1 if i == 7 else cl((b - t) / .15)); im, ca = CAPI[i]; h, w = ca.shape; y, x = round(345 - h / 2), round((W - w) / 2); r = out[y:y + h, x:x + w]; r[:] = r * (1 - ca[..., None] * al) + im * al
    return (np.clip(out, 0, 1) * 255 + DITH).clip(0, 255).astype(np.uint8)


def setup(cap_only=False):
    global SKY, CLOUD, ST, GX, GY, VIG, CAPI, DITH
    size = []
    for x in CAPS:
        z = 94
        while max(ImageFont.truetype(FONT, z).getlength(l.replace('*', '')) for l in x.split('|')) > 896: z -= 1
        size.append(z)
    CAPI = [text_img(x.split('|'), z) for x, z in zip(CAPS, size)]; print('caption size', size, 'widths', [c[1].shape[1] - 120 for c in CAPI], 'heights', [c[1].shape[0] - 120 for c in CAPI], flush=True)
    SKY, CLOUD, ST = make_sky(), make_clouds(), make_static(); GY, GX = np.mgrid[0:H, 0:W].astype(np.float32)
    VIG = (1.03 - .22 * np.clip(np.hypot((GX - 540) / 1080, (GY - 1100) / 1920) - .25, 0, 1) ** 1.3)[..., None]; DITH = np.random.default_rng(9).uniform(0, 1, (H, W, 1)).astype(np.float32)


# ---------- audio: everything synthesised, circular buffer so the loop is seamless
def audio():
    import wave, re
    SR = 48000; n = int(SR * DUR); t = np.arange(n) / SR; r = np.random.default_rng(3); dry = np.zeros((2, n)); wet = np.zeros((2, n)); q = lambda f: round(f * DUR) / DUR; m = lambda k: 440 * 2 ** ((k - 69) / 12)
    def env(a, b, fa=1.2, fb=None):       # circular window with its own attack / release (centred on a and b)
        fb = fb or fa; u = (t - a + fa / 2) % DUR; L = b - a + fa / 2 + fb / 2; return np.sin(np.clip(u / fa, 0, 1) * np.pi / 2) * np.sin(np.clip((L - u) / fb, 0, 1) * np.pi / 2)
    def pad(ns, a, b, g, fa=1.2, fb=None, bright=.34, pan=0.):
        e = env(a, b, fa, fb)
        for j, k in enumerate(ns):
            for ch in (0, 1):
                gp = g * (1 + pan * (1 if ch else -1))
                for det in (-1, 1):
                    f = q(m(k) * (1 + det * .0016 * (1 + .3 * ch))); ph = r.uniform(0, 6.28); lfo = .78 + .22 * np.sin(2 * np.pi * (3 + j) * t / DUR + ph)
                    v = (np.sin(2 * np.pi * f * t + ph) + bright * np.sin(4 * np.pi * f * t + ph) * lfo + .4 * bright * np.sin(6 * np.pi * f * t) * lfo) * e * lfo * gp; dry[ch] += v * .6; wet[ch] += v * .5
    def put(sig, at, pan=0., g=1., rv=.6):
        i = (int(at * SR) + np.arange(len(sig))) % n
        for ch, p in ((0, math.cos((pan + 1) * math.pi / 4)), (1, math.sin((pan + 1) * math.pi / 4))): np.add.at(dry[ch], i, sig * g * p); np.add.at(wet[ch], i, sig * g * p * rv)
    def bell(k, L=3.2, br=1.):
        x = np.arange(int(L * SR)) / SR; f = m(k); s = 0
        for mul, a, d in ((1, 1, 1.0), (2.0, .45 * br, .6), (3.01, .20 * br, .35), (4.2, .10 * br, .2)): s = s + a * np.sin(2 * np.pi * f * mul * x) * np.exp(-x / (d * L / 3.2))
        return s * np.minimum(x / .006, 1) * np.clip((L - x) / .2, 0, 1)
    def click(up):                        # plastic rocker switch: two tiny transients and a short body
        x = np.arange(int(.09 * SR)) / SR; o = np.zeros(len(x))
        for d, g in ((0, .55), (.016, 1.)):
            y = np.maximum(x - d, 0) * (x >= d); o += g * (x >= d) * (np.exp(-y * 900) * r.standard_normal(len(x)) * .55 + np.exp(-y * 260) * np.sin(2 * np.pi * (2350 if up else 1900) * y) * .6 + np.exp(-y * 120) * np.sin(2 * np.pi * (420 if up else 340) * y) * .7)
        return o
    # crickets: soft triple chirps at two pitches, always present, a little closer when the lane is dark
    for f0, per, pan, g in ((4150, 28 / 26, -.5, .024), (4620, 28 / 19, .55, .017)):
        for i in range(round(DUR / per)):
            at = i * per + .3 * per * (pan > 0); x = np.arange(int(.22 * SR)) / SR; pulse = np.clip(np.sin(2 * np.pi * 17 * x), 0, 1) ** 1.5 * np.sin(np.pi * np.clip(x / .2, 0, 1)); put(np.sin(2 * np.pi * f0 * x + .6 * np.sin(2 * np.pi * 60 * x)) * pulse, at, pan + r.uniform(-.1, .1), g * r.uniform(.8, 1.15) * (1.35 if 14.3 < at < 17.7 else 1), .9)
    # night air
    F = np.fft.rfft(r.standard_normal(n)); fr = np.fft.rfftfreq(n, 1 / SR); air = np.fft.irfft(F / np.sqrt(1 + (90 / np.maximum(fr, 5)) ** 4) / (1 + (fr / 420) ** 2), n); air /= air.std(); wet += air * .0035; dry += air * .0035
    # voice one = the neighbour's lamp (right), voice two = the boy's lamp (left)
    pad((38, 50, 57, 62), 0 - 2.4, 3.2, .030, 2.4, 1.2); pad((41, 48, 53), 3.0, 6.5, .024, 1.2, 1.0, .25)              # scene 1 pad (wraps round), scene 2 thinner
    pad((43, 55, 62), 6.4, 10.4, .030, 1., .8); pad((41, 53, 60), 10.4, 14.45, .028, .8, .28)                           # voice one runs on until 14.4 s
    pad((67, 70, 74), 6.6, 10.4, .021, 1.4, .8, .5, -.25); pad((65, 69, 72), 10.4, 11.65, .020, .8, .25, .5, -.25)      # voice two joins, drops out with the click
    pad((38, 50, 57), 17.95, 20.7, .026, .6, 1.); pad((62, 66), 17.95, 20.7, .014, .9, 1., .5, -.3); pad((69, 74), 19.15, 20.7, .016, .7, 1., .5, .3)
    pad((43, 50, 55, 59, 62, 66, 69, 74), 20.6, 24.7, .027, .9, 1.8, .42)                                               # both voices, full warm chord
    for at, k in ((3.05, 41), (4.2, 48), (5.35, 45)): put(bell(k, 3.4, 1.3), at, .25, .16)                              # single low notes
    for i, (at, k) in enumerate(((8.42, 67), (9.10, 70), (9.80, 74))): put(bell(k, 1.7, 1.3), at, -.35 + .35 * i, .13, .8)   # one soft pluck per Moon
    put(bell(65, 2.2, .6), 10.5, -.2, .08)
    for at, up, pan in ((SW[0], 0, -.45), (SW[1], 0, .45), (SW[2], 1, -.45), (SW[3], 1, .45)): put(click(up), at, pan, .26, .35)
    put(bell(69, 3.0, .8), 17.86, -.35, .105, 1); put(bell(74, 3.2, .8), 19.06, .35, .105, 1); put(bell(62, 3.0, .5), 19.06, .35, .05, 1)      # question and answer
    for i, k in enumerate((55, 62, 66, 71, 74)): put(bell(k, 3.6, .8), 20.68 + .07 * i, -.4 + .2 * i, .065, 1)
    put(bell(78, 2.6, .5), 22.3, .4, .075, 1.2); put(bell(74, 2.6, .5), 22.95, -.4, .075, 1.2)                          # the two waves
    for i, k in enumerate((69, 66, 62)): put(bell(k, 3, .5), 24.7 + i * .85, .3 - .3 * i, .075, 1)
    L = int(3.0 * SR); x = np.arange(L) / SR; out = np.zeros((2, n))
    for ch in (0, 1):
        ir = np.zeros(n); no = r.standard_normal(L) * np.exp(-x * 2.6) * np.minimum(x / .02, 1); F = np.fft.rfft(no); fr = np.fft.rfftfreq(L, 1 / SR); no = np.fft.irfft(F / (1 + (fr / 3200) ** 2) * (fr ** 2 / (fr ** 2 + 180 ** 2)), L); ir[:L] = no / np.sqrt((no ** 2).sum()); out[ch] = dry[ch] + .5 * np.fft.irfft(np.fft.rfft(wet[ch]) * np.fft.rfft(ir), n)
    F = np.fft.rfft(out, axis=1); fr = np.fft.rfftfreq(n, 1 / SR); out = np.fft.irfft(F * (fr ** 2 / (fr ** 2 + 45 ** 2)) / (1 + (fr / 11000) ** 4), n, axis=1); out /= np.abs(out).max(); g = .5
    for it in range(8):
        y = np.tanh(out * g / .72) * .72
        with wave.open(D + 'audio.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y.T * 32767).round().astype('<i2').tobytes())
        e = subprocess.run(['ffmpeg', '-hide_banner', '-i', D + 'audio.wav', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
        I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1]); P = re.findall(r'Peak:\s+(-?[\d.]+)', e)[-1]; print('LUFS', I, 'TP', P, 'gain', round(g, 3))
        if abs(I + 16) < .15: break
        g *= 10 ** ((-16 - I) / 20)
    e1 = int(.1 * SR); rd = lambda q: round(20 * math.log10(np.sqrt((q ** 2).mean())), 1); print('last / first 0.1 s dB, 5 steps each side', [rd(y[:, n - (5 - i) * e1:n - (4 - i) * e1 or None]) for i in range(5)], [rd(y[:, i * e1:(i + 1) * e1]) for i in range(5)]); print('loop step', np.abs(y[:, 0] - y[:, -1]), 'typical step', np.abs(np.diff(y)).mean()); k = int(.5 * SR); print('rms per 0.5 s', [round(20 * math.log10(np.sqrt((y[:, i:i + k] ** 2).mean()) + 1e-9), 1) for i in range(0, n, k)])


def _pool(i): return frame(i / FPS).tobytes()
if __name__ == '__main__':
    mode = sys.argv[1]; os.makedirs(D, exist_ok=True)
    if mode == 'audio': audio(); sys.exit()
    import time; T0 = time.time(); setup(); print('setup', round(time.time() - T0, 1), flush=True); T0 = time.time()
    if mode == 'still':
        ims = []
        for a in sys.argv[2:]: im = Image.fromarray(frame(float(a))); ims.append(im); im.save(D + 'still_%05.2f.png' % float(a))
        print('s/frame', round((time.time() - T0) / len(ims), 2)); cols = min(5, len(ims)); rows = -(-len(ims) // cols); sh = Image.new('RGB', (cols * 540, rows * 960))
        for i, im in enumerate(ims): sh.paste(im.resize((536, 953), Image.LANCZOS), (i % cols * 540, i // cols * 960))
        sh.save(D + 'stills.png')
    else:
        import multiprocessing as mp, shutil
        cv2.setNumThreads(1); warped((1, 0, 0)); out = D + 'tmp_video.mp4'
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', D + 'audio.wav', '-map', '0:v', '-map', '1:a',
            '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-maxrate', '8M', '-bufsize', '16M', '-g', '60',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', '28', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
        with mp.get_context('fork').Pool(2) as pool:
            for i in range(0, N, 24):      # small batches keep memory flat
                for b in pool.map(_pool, range(i, min(N, i + 24)), chunksize=2): p.stdin.write(b)
                if i % 120 == 0: print(i, round(time.time() - T0), flush=True)
        p.stdin.close(); assert p.wait() == 0
        shutil.move(out, OUT); print('DONE', round(time.time() - T0), flush=True)
