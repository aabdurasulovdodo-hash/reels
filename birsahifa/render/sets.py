"""Sets A..E. Each set: __init__(shot) caches static layers; frame(t, dur) -> graded float sRGB image."""
from chars import *
SS = 0.68         # SDF render scale (preview lowers it)
_BG = {}          # static layers shared between shots
def H_plane(cam, o, ux, uy):
    """homography: plane coords (a,b) of point o + a*ux + b*uy  ->  pixels"""
    o, ux, uy = (np.asarray(v, float) for v in (o, ux, uy))
    row = lambda v, w: np.array([cam.F * (v @ cam.r) + cam.cx * (v @ cam.f), -cam.F * (v @ cam.u) + cam.cy * (v @ cam.f), v @ cam.f])
    return np.stack([row(ux, 0), row(uy, 0), row(o - cam.pos, 1)], 1)
def wplane(img, H, w=W, h=H, border=cv2.BORDER_REPLICATE, interp=cv2.INTER_LINEAR): return cv2.warpPerspective(img, H.astype(np.float64), (w, h), flags=interp, borderMode=border)
def live(sc, cam):
    """trace at SS scale, upscale to frame"""
    if SS == 1.: return trace(sc, cam)
    c = Cam(cam.pos, cam.pos + cam.f, 30, int(cam.w * SS), int(cam.h * SS)); c.r, c.u, c.f = cam.r, cam.u, cam.f; c.F = cam.F * SS; c.cx = cam.cx * SS; c.cy = cam.cy * SS
    o, d = trace(sc, c); return cv2.resize(o, (cam.w, cam.h), interpolation=cv2.INTER_CUBIC).clip(0), cv2.resize(d, (cam.w, cam.h), interpolation=cv2.INTER_NEAREST)
def subcam(cam, k):
    c = Cam(cam.pos, cam.pos + cam.f, 30, cam.w // k, cam.h // k); c.r, c.u, c.f = cam.r, cam.u, cam.f; c.F = cam.F / k; c.cx = cam.cx / k; c.cy = cam.cy / k; return c

class Particles:
    """soft discs in a wrapped 3-D box, additive"""
    def __init__(s, n, lo, hi, vel, size, seed=0, wob=.2, wf=.5):
        r = np.random.default_rng(seed); s.lo, s.hi = np.array(lo, float), np.array(hi, float); s.p = r.uniform(s.lo, s.hi, (n, 3)); s.v = np.array(vel) * r.uniform(.7, 1.3, (n, 1)); s.s = size * r.uniform(.5, 1.5, n); s.ph = r.uniform(0, 6.28, (n, 3)); s.wob = wob; s.wf = wf; s.b = r.uniform(.4, 1, n)
    def draw(s, img, cam, t, col, focus=None, dof=0., shift=(0, 0, 0), streak=0., tw=0., mx=70):
        q = s.p + s.v * t + np.array(shift) + s.wob * np.sin(s.ph + t * s.wf * 6.28 * (.6 + .4 * np.cos(s.ph[:, ::-1]))); q = (q - s.lo) % (s.hi - s.lo) + s.lo; d = q - cam.pos; z = d @ cam.f; ok = z > .4
        x = cam.cx + cam.F * (d @ cam.r) / np.maximum(z, .1); y = cam.cy - cam.F * (d @ cam.u) / np.maximum(z, .1); h, w = img.shape[:2]; col = np.array(col, F32)
        for i in np.nonzero(ok & (x > -40) & (x < w + 40) & (y > -40) & (y < h + 40))[0]:
            r0 = cam.F * s.s[i] / z[i]; c = 0 if focus is None else dof * cam.F * abs(1 / z[i] - 1 / focus); r = min(math.hypot(max(r0, .75), c), mx * w / 1080); a = s.b[i] * min(1, (r0 * r0 + .2) / (r * r)) if c else s.b[i]
            if tw: a *= .55 + .45 * math.sin(s.ph[i, 0] + t * tw * (1 + s.b[i]))
            R = int(r + 2); L = int(streak * R); X, Y = int(x[i]), int(y[i]); x0, x1, y0, y1 = max(0, X - R), min(w, X + R + 1), max(0, Y - R - L), min(h, Y + R + 1 + L)
            if x0 >= x1 or y0 >= y1 or a < .01: continue
            gx = np.arange(x0, x1) - x[i]; gy = (np.arange(y0, y1) - y[i]) / (1 + streak); dd = np.sqrt(gx[None] ** 2 + gy[:, None] ** 2); m = np.clip((r + .7 - dd) / (.35 * r + .8), 0, 1) * a
            img[y0:y1, x0:x1] += m[..., None].astype(F32) * col
def add_steam(img, x, y, w, h, t, col, amt=1., seed=1., curl=1., width=.3, rise=.55, soft=0):
    """steam plume rooted at pixel (x,y), size w x h px"""
    gw, gh = max(8, int(w / 3)), max(8, int(h / 3)); s = steam(gw, gh, t, seed, curl, width, rise); s = cv2.resize(blur(s, .7 + soft), (int(w), int(h)), interpolation=cv2.INTER_CUBIC).clip(0) * amt
    X, Y = int(x - w / 2), int(y - h); H_, W_ = img.shape[:2]; x0, y0, x1, y1 = max(0, X), max(0, Y), min(W_, X + int(w)), min(H_, Y + int(h))
    if x0 >= x1 or y0 >= y1: return
    m = np.minimum(s[y0 - Y:y1 - Y, x0 - X:x1 - X, None], 1.); img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - .55 * m) + m * np.array(col, F32)

def tracks(shot, defaults):
    tr = {**defaults, **shot.get('tracks', {})}
    def f(name, t):
        v = tr[name]; return float(v) if isinstance(v, (int, float)) else keys(t, v)
    return f

# =============== shared textures ===============
def _textures2():
    if 'suzani' in TEX.names: return
    sf, c = canvas(900, 1100, '#e8d8b6'); rng = np.random.default_rng(1)
    c.set_source_rgba(*hexa('#8c1d27')); c.set_line_width(46); c.rectangle(40, 40, 820, 1020); c.stroke(); c.set_line_width(8); c.rectangle(92, 92, 716, 916); c.stroke()
    def rosette(x, y, r):
        for rr, col, n in ((1, '#a3222e', 16), (.74, '#e9c98b', 12), (.56, '#1f3f7a', 12), (.34, '#c8362f', 8), (.14, '#edc45a', 6)):
            c.set_source_rgba(*hexa(col))
            for k in range(n): a = k / n * 6.283; c.arc(x + math.cos(a) * r * rr * .72, y + math.sin(a) * r * rr * .72, r * rr * .3, 0, 7); c.fill()
            c.arc(x, y, r * rr * .75, 0, 7); c.fill()
    rosette(450, 550, 230)
    for x, y in ((230, 235), (670, 235), (230, 865), (670, 865)): rosette(x, y, 125)
    c.set_line_width(9)
    for k in range(40):
        a = k * 2.4; r = 150 + 9 * k; x, y = 450 + math.cos(a) * r * .9, 550 + math.sin(a) * r * 1.1
        if 120 < x < 780 and 120 < y < 980: c.set_source_rgba(*hexa(('#3d6b3f', '#8c1d27', '#1f3f7a')[k % 3])); _bodom(c, x, y, 44, 1 if k % 2 else -1); c.fill()
    TEX.add('suzani', surf2arr(sf))
    sf, c = canvas(1024, 1024, '#7d1a22')   # carpet
    for i, (col, m) in enumerate((('#1b2c55', 30), ('#d9b26a', 78), ('#7d1a22', 92), ('#e6d2a4', 150), ('#5e1119', 160))): c.set_source_rgba(*hexa(col)); c.rectangle(m, m, 1024 - 2 * m, 1024 - 2 * m); c.fill()
    for x in range(5):
        for y in range(5):
            X, Y = 230 + x * 141, 230 + y * 141
            for r, col in ((62, '#d9b26a'), (52, '#1b2c55'), (34, '#b8323a'), (16, '#e6d2a4')):
                c.set_source_rgba(*hexa(col)); c.move_to(X - r, Y); c.line_to(X, Y - r); c.line_to(X + r, Y); c.line_to(X, Y + r); c.close_path(); c.fill()
    for k in range(18):
        for (x, y) in ((54 + k * 54, 54), (54 + k * 54, 970), (54, 54 + k * 54), (970, 54 + k * 54)): c.set_source_rgba(*hexa('#d9b26a')); c.arc(x, y, 14, 0, 7); c.fill()
    TEX.add('carpet', surf2arr(sf))
    sf, c = canvas(1024, 1024, '#7a4524')   # walnut table
    arr = surf2arr(sf); n = fbm(1024, 1024, .004, .05, z=1, octv=5); r = fbm(1024, 1024, .0025, .008, 5, 9, 2, 3); g = .55 + .9 * n + .35 * np.sin((r * 26 + n * 3)) * .4
    arr[..., :3] *= g[..., None] * np.array([.85, 1.05, 1.15], F32); TEX.add('wood', arr)
    sf, c = canvas(1024, 512, '#f3ece0')    # dasturxon cloth strip
    for x in range(0, 1024, 128):
        for r, col in ((46, '#b3202c'), (32, '#f3ece0'), (22, '#1d3f86'), (9, '#e2a32c')): c.set_source_rgba(*hexa(col)); c.move_to(x + 64 - r, 420); c.line_to(x + 64, 420 - r); c.line_to(x + 64 + r, 420); c.line_to(x + 64, 420 + r); c.close_path(); c.fill()
    c.set_source_rgba(*hexa('#b3202c'))
    for y in (350, 490, 356 + 146): c.rectangle(0, y, 1024, 7); c.fill()
    TEX.add('cloth', surf2arr(sf))
    sf, c = canvas(1024, 256)  # paxta pattern for china: blue ground, white cotton
    c.set_source_rgba(*hexa('#173a86')); c.paint(); c.set_source_rgba(*hexa('#ffffff'))
    for x in range(0, 1024, 256):
        X = x + 128; c.arc(X, 128, 92, 0, 7); c.fill()
        for a in (-1.0, -.35, .35, 1.0): c.set_source_rgba(*hexa('#1d4fa8')); c.arc(X + math.sin(a) * 46, 122 - math.cos(a) * 34, 21, 0, 7); c.fill(); c.set_source_rgba(1, 1, 1, 1); c.arc(X + math.sin(a) * 46, 122 - math.cos(a) * 34, 14, 0, 7); c.fill()
        c.set_source_rgba(*hexa('#1d4fa8')); c.set_line_width(7); c.move_to(X, 185); c.line_to(X, 130); c.stroke(); c.set_source_rgba(*hexa('#c79a3a')); c.set_line_width(5); c.arc(X, 128, 100, 0, 7); c.stroke(); c.set_source_rgba(1, 1, 1, 1)
    TEX.add('paxta', surf2arr(sf))
    for i, cols in enumerate((('#a32035', '#e2b04a'), ('#1c4f7c', '#e8dcc0'), ('#2f6b4a', '#e2b04a'), ('#7a2a63', '#e8c0a0'))):
        sf, c = canvas(512, 128, cols[0])
        for k in range(0, 512, 64): c.set_source_rgba(*hexa(cols[1])); _bodom(c, k + 32, 66, 60); c.fill(); c.set_source_rgba(*hexa(cols[0])); c.arc(k + 30, 78, 9, 0, 7); c.fill()
        TEX.add(f'korpa{i}', surf2arr(sf))
from chars import _bodom
_textures2()
CHINA = mat('#f4f1ea', 5, .12, .06, sss=.3)
def teapot(s, M):
    s.push(M); s.group(); m = vary(CHINA, tex='paxta', tm=2, uv=(.6366, 1.45, 0, .02), wrap=1)
    s.ell((0, .42, 0), (.50, .42, .50), m); s.cyl((0, .06, 0), .06, .27, .03, CHINA, .05); s.cyl((0, .80, 0), .05, .26, .03, CHINA, .05)
    s.chain([V(.40, .34, 0), V(.66, .50, 0), V(.80, .78, 0)], [.13, .085, .055], CHINA, .06)
    s.group(); s.torus((-.56, .46, 0), .22, .045, CHINA, 0, rot=Rx(math.pi / 2))
    s.group(); s.ell((0, .86, 0), (.24, .09, .24), vary(CHINA, col='#173a86')); s.ball((0, .98, 0), .055, mat('#d8a63c', 5, .15, .2), .02); s.pop()
def piala(s, M, tea=True):
    s.push(M); s.group(); m = vary(CHINA, tex='paxta', tm=2, uv=(.6366, 2.2, 0, .05), wrap=1); s.ell((0, .32, 0), (.33, .30, .33), m); s.box((0, .56, 0), (.6, .22, .6), .01, vary(CHINA, a=0), .02, 1); s.ell((0, .36, 0), (.295, .27, .295), vary(CHINA, a=0), .01, 1); s.cyl((0, .035, 0), .035, .15, .02, CHINA, .04)
    if tea: s.group(); s.cyl((0, .27, 0), .012, .275, .01, mat('#a8551a', 5, .08, .06))
    s.pop()
def korpacha(s, y0=0.):
    for i in range(1): s.group(); s.box((0, y0 + .12, .1), (3.3, .17, 1.9), .16, mat('#8e2434', 3, .7, .03, a=1.4, b=.03, c=0, sheen=.5, tex='korpa0', tm=3, uv=(.45, .45, 0, 0), wrap=1))
TABLE_Y = 1.36
def table(s, z=3.0):
    s.group(); s.box((0, TABLE_Y - .09, z), (3.05, .09, 1.35), .05, mat('#ffffff', 5, .28, .05, tex='wood', tm=3, uv=(.17, .17, .5, .5), wrap=1))
    s.box((0, TABLE_Y - .30, z), (2.85, .16, 1.18), .04, mat('#5b2f17', 0, .5, .05))
    for x in (-2.7, 2.7):
        for dz in (-1, 1): s.group(); s.cone((x, .15, z + dz), (x, 1.1, z + dz), .13, .17, mat('#5b2f17', 0, .5, .05))
    s.group(); s.box((0, TABLE_Y + .012, z), (2.05, .02, 1.37), .015, mat('#ffffff', 7, .85, .02, a=1.5, b=.012, sheen=.2, tex='cloth', tm=3, uv=(.36, -.36, 0, .32), wrap=1))

# =============== room background (baked once) ===============
WALLZ = -3.6; WIN = (-1.75, 4.9, 1.02, 1.55)   # window cx, cy, half w, half h
LAMP = V(2.15, 3.35, -2.35)
def room_static(s):
    wall = mat('#b48a66', 7, .9, .02, a=.5, b=.05); cx, cy, hw, hh = WIN; z = WALLZ - .15; s.group()
    s.box((cx - hw - 5, 4, z), (5, 6, .15), .02, wall); s.box((cx + hw + 5, 4, z), (5, 6, .15), .02, wall); s.box((cx, cy + hh + 3, z), (hw + .1, 3, .15), .02, wall); s.box((cx, cy - hh - 3, z), (hw + .1, 3, .15), .02, wall)
    wd = mat('#e9dfcf', 0, .5, .05); s.group(); d = z + .1
    for a, b in (((cx - hw, cy), (.09, hh + .09)), ((cx + hw, cy), (.09, hh + .09)), ((cx, cy + hh), (hw + .09, .09)), ((cx, cy), (.05, hh)), ((cx, cy + hh * .35), (hw, .045))): s.box((*a, d), (*b, .12), .02, wd)
    s.box((cx, cy - hh, d + .1), (hw + .2, .06, .26), .02, wd); s.box((cx, cy - hh + .10, d - .15), (hw, .07, .1), .06, mat('#dfe8f5', 0, .8), .03)  # sill + snow
    cur = mat('#a4552c', 8, .85, .02, a=3.6, b=.05, sheen=.35)
    for q in (-1, 1): s.group(); s.cone((cx + q * (hw + .22), cy - hh - .55, WALLZ + .25), (cx + q * (hw + .18), cy + hh + .3, WALLZ + .25), .34, .30, cur, 0, flat=(1, .5))
    s.group(); s.cone((cx - hw - .8, cy + hh + .32, WALLZ + .28), (cx + hw + .8, cy + hh + .32, WALLZ + .28), .05, .05, mat('#7a5a2a', 0, .3, .2))
    s.group(); s.box((1.55, 5.55, WALLZ + .04), (1.05, 1.28, .04), .02, mat('#ffffff', 7, .9, .01, a=1, b=.02, tex='suzani', tm=1, uv=(1 / 2.1, 1 / 2.56, .5, .5)))
    s.group(); ch = mat('#7a3b1c', 5, .35, .05, tex='wood', tm=1, uv=(.2, .2, 0, 0), wrap=1)  # sandiq
    s.box((1.9, .75, -2.55), (2.0, .75, .75), .05, ch)
    for x in (.7, 1.9, 3.1): s.group(); s.box((x, .8, -1.8), (.42, .42, .03), .02, mat('#d3a240', 0, .3, .25))
    for i in range(4): s.group(); s.box((1.9 + .05 * (-1) ** i, 1.68 + i * .32, -2.6), (1.55 - .04 * i, .17, .66), .15, mat('#ffffff', 7, .75, .03, a=1, b=.05, sheen=.5, tex=f'korpa{i}', tm=1, uv=(.5, 1.5, 0, .5), wrap=1))
    s.group(); s.box((-2.2, .55, -2.6), (1.0, .06, .5), .03, ch); s.push(T(-2.3, .61, -2.6) @ Sc(1.2)); teapot(s, np.eye(4)); s.pop()
    # lamp on the folded quilts
    lx, ly, lz = LAMP; s.group(); br = mat('#c9973e', 0, .25, .25); s.cyl((lx, ly - .52, lz), .06, .26, .03, br); s.cone((lx, ly - .5, lz), (lx, ly - .05, lz), .07, .05, br, .05)
    s.group(); s.cone((lx, ly + .0, lz), (lx, ly + .42, lz), .50, .30, mat('#ffcf86', 6, emi=2.9)); s.box((lx, ly - .72, lz), (1, .72, 1), .01, mat('#ffcf86', 6, emi=2.6, a=0), .02, 1); s.box((lx, ly + 1.06, lz), (1, .5, 1), .01, mat('#ffcf86', 6, emi=2.6), .02, 1)
    s.group(); s.box((0, -.05, 0), (8, .05, 6), .01, mat('#ffffff', 7, .95, .01, a=1, b=.03, tex='carpet', tm=3, uv=(.24, .24, .5, .5), wrap=1))
def room_lights(s, warm=1., k=1., win=1., scr=None):
    s.light(LAMP + V(0, .15, .1), '#ffb763', 1.45 * warm, ks=5, ref=3.2, shadow=0 if k else 1)
    if k:
        s.light((2.6, 7.4, 7.2), '#ffd6aa', 1.42 * warm * k, ks=6, ref=8); s.light((-5.5, 6.2, -1.6), '#7fa6ff', .95 * win, ks=8, ref=5, shadow=0); s.light((3.2, 5.6, -3.0), '#ffb25e', 1.5 * warm, ks=8, ref=4, shadow=0)
        s.light((-4, 3.5, 8), '#ff9f5a', .20 * warm, ref=8, shadow=0)
    if scr is not None: s.light(scr[0], scr[1], scr[2], ks=6, ref=1.2, shadow=0, spec=.4)
def outdoors():
    if 'out' in _BG: return _BG['out']
    w, h = 900, 1100; sf, c = canvas(w, h); g = cairo.LinearGradient(0, 0, 0, h)
    for p, k in ((0, '#0d1a38'), (.5, '#24406e'), (.8, '#5c7aa6')): g.add_color_stop_rgba(p, *hexa(k))
    c.set_source(g); c.paint(); rng = np.random.default_rng(5)
    c.set_source_rgba(*hexa('#1a2d50')); c.move_to(0, 760); 
    for x in range(0, 901, 30): c.line_to(x, 740 + 40 * math.sin(x * .011) + 16 * math.sin(x * .05))
    c.line_to(900, 1100); c.line_to(0, 1100); c.fill()
    for x, y, ww, hh in ((80, 760, 260, 200), (430, 800, 330, 180)):
        c.set_source_rgba(*hexa('#152238')); c.rectangle(x, y, ww, hh); c.fill(); c.set_source_rgba(*hexa('#c9d8ee')); c.move_to(x - 25, y + 8); c.curve_to(x + 20, y - 60, x + ww - 20, y - 60, x + ww + 25, y + 8); c.close_path(); c.fill()
        c.set_source_rgba(*hexa('#ffc36b')); c.rectangle(x + ww * .55, y + 60, 54, 62); c.fill()
    g = cairo.LinearGradient(0, 930, 0, 1100); g.add_color_stop_rgba(0, *hexa('#b9cbe6')); g.add_color_stop_rgba(1, *hexa('#8ea6cc')); c.set_source(g); c.rectangle(0, 930, w, 170); c.fill()
    def tree(x, y, a, l, wd):
        x2, y2 = x + math.cos(a) * l, y - math.sin(a) * l; c.set_line_width(wd); c.set_source_rgba(*hexa('#0c1526')); c.move_to(x, y); c.line_to(x2, y2); c.stroke()
        if wd < 9: c.set_line_width(wd * .5); c.set_source_rgba(.85, .91, 1, .8); c.move_to(x, y - wd * .5); c.line_to(x2, y2 - wd * .5); c.stroke()
        if l > 26:
            for d in (-.45, .38): tree(x2, y2, a + d + rng.normal(0, .12), l * rng.uniform(.68, .82), wd * .66)
    c.set_line_cap(cairo.LINE_CAP_ROUND); tree(700, 960, 1.65, 190, 24)
    a = surf2arr(sf)[..., :3]; _BG['out'] = blur(a, 2.2) * 1.05; return _BG['out']
def room_bake():
    if 'room' in _BG: return _BG['room']
    s = Scene(); s.ambient((.055, .045, .04), (.05, .032, .022)); room_static(s); room_lights(s, 1.15, 0); s.light((1.5, 8.5, 5), '#ffbf80', .50, ks=5, ref=8); s.light((-1.75, 5, -2.6), '#7fa6ff', .22, ref=2, shadow=0)
    # planar reference camera facing the wall
    c = Cam((0, 4.2, 12.), (0, 4.2, 0), 47, 1400, 1960); o, d = trace(s, c); _BG['room'] = (o, c); return _BG['room']
SNOW_OUT = [Particles(170, (-7, 0, -9), (4, 10, -4.4), (.25, -1.0, 0), .030, 1), Particles(170, (-12, -2, -18), (8, 13, -9), (.3, -.95, 0), .045, 2)]
def room_bg(cam, t, dof, warm=1., k=2):
    """window view + wall layer, warped to the live camera, blurred. returns linear HxWx3"""
    c = subcam(cam, k); o, rc = room_bake(); f = np.empty((c.h, c.w, 3), F32)
    Ho = H_plane(c, (-9.5, 11.0, -14), (1, 0, 0), (0, -1, 0)) @ np.diag([15 / 900, 15 / 900, 1.]); f[:] = wplane(outdoors(), Ho, c.w, c.h)
    SNOW_OUT[1].draw(f, c, t, (.75, .85, 1.1)); SNOW_OUT[0].draw(f, c, t, (.9, 1., 1.25))
    hz = 1.0; Hr = H_plane(c, (0, 0, WALLZ + .6), (1, 0, 0), (0, 1, 0)); Hb = H_plane(rc, (0, 0, WALLZ + .6), (1, 0, 0), (0, 1, 0)); r = wplane(o, Hr @ np.linalg.inv(Hb), c.w, c.h)
    r = r.copy(); r[..., :3] *= warm; over(f, r); f = blur(f, dof / k); return cv2.resize(f, (cam.w, cam.h), interpolation=cv2.INTER_LINEAR)
DUST = Particles(70, (-3, 1.5, -2), (3.4, 7, 5.5), (.03, .05, .02), .012, 9, wob=.25, wf=.06)

def notebook_prop(sc, p, right, left=None, size=.42):
    left = left or ['Mart: pul keldi.', 'Ovozi kelmadi.', 'Aprel: pul keldi.', 'Ovozi kelmadi.']; nm = []
    for lines, sd in ((left, 5), (right, 4)):
        key = 'nb' + '|'.join(lines); nm.append(key)   # keyed by content: several shots share one process
        if key not in TEX.names: TEX.add(key, page_surface([dict(text=x, ink='#0a1240', row=(2 + 3 * k if len(lines) < 3 else 2 * k), size=size if len(lines) < 3 else .34, x=.31, p=1.) for k, x in enumerate(lines)], seed=sd)[0] * np.array([.70, .70, .72, 1], F32))
    k = .50; hw, hh = PW / 2 * k, PH_ / 2 * k * .86; sc.push(T(*p) @ Ry(.06)); sc.group(); sc.box((0, .012, 0), (2 * hw + .03, .014, hh + .03), .01, mat('#7a1f2b', 7, .6, .04, a=2, b=.01))
    for q, n in ((-1, nm[0]), (1, nm[1])): sc.group(); sc.box((q * hw, .045, 0), (hw, .028, hh), .02, mat('#efe2c6', 7, .9, .01, a=1, b=.002, tex=n, tm=3, uv=(1 / (2 * hw), -1 / (2 * hh), .5, .5)))
    sc.pop()
_RH = {}
def rest_hand(side, x, z, fx, y_surface, size=1.12):
    """hand lying ON a surface: height is measured from the real hand shape, so nothing sinks in. world matrix"""
    key = (side, x, z, fx, y_surface, size)
    if key not in _RH:
        M = frame((fx, -.05, 1), (0, 1, .06), V(x, 0, z)); d = Scene(); d.light((0, -9, 0), '#ffffff'); hand(d, M, side, 'flat', SKIN_O, True, True, size); d.rows = [r for r in d.rows]
        c = Cam((x, -60, z + .5), (x, 0, z + .5001), 2.2, 400, 400); c.r = V(1, 0, 0); c.f = V(0, 1, 0); c.u = V(0, 0, 1); _, dep = trace(d, c, 0); M[1, 3] = y_surface - (dep.min() - 60) + .004; _RH[key] = M
    return _RH[key]
BOWL = V(1.36, TABLE_Y + .03, 3.42); POT = V(1.74, TABLE_Y + .03, 2.25); BOOK = V(-.27, TABLE_Y + .03, 3.62); CLOTH = TABLE_Y + .033

# =============== A: room ===============
class SetA:
    TR = dict(look=0., reach=0., glow=0., ring=0., warm=1., push=0., smile=0., brow=0., down=.35, x=0., call=0., mouth=0.)
    def __init__(s, shot): s.shot = shot; s.tr = tracks(shot, s.TR); s.fr = shot.get('frame', 'wide'); screen_tex('idle')
    PH = V(-1.12, TABLE_Y + .115, 2.75)
    def frame(s, t, dur, i=0):
        v = lambda n: s.tr(n, t); lk, re, ring = v('look'), v('reach'), v('ring'); p = t / max(dur, .1); push = v('push') + .5 * p
        cam = Cam((.55 - .55 * p + v('x') + .02 * noise1(t * .3, 1), 4.75 + .015 * noise1(t * .35, 2), 15.6 - 1.7 * push), (0., 3.25 + .12 * push, 0), 35.5)
        if s.fr == 'mid': cam = Cam((1.75 - 1.15 * p + .02 * noise1(t * .3, 1), 4.7 + .015 * noise1(t * .35, 2), 12.9 - 1.0 * push), (-.05, 3.05, 0), 35.5)
        sc = Scene(); sc.ambient((.075, .058, .05), (.055, .034, .022)); warm = v('warm'); vib = ring * (math.sin(t * 190) * .5 + math.sin(t * 263) * .5)
        gl = max(v('glow'), ring * (.65 + .35 * math.sin(t * 9))); room_lights(sc, warm * (1 + .015 * noise1(t * 3, 5)), 1, 1, (s.PH + V(0, .35, .1), '#7cc4ff', 1.6 * gl) if gl > .02 else None)
        if ring > .02: screen_tex('ring', p=t)
        sc.group(); sc.box((0, -.05, 2.2), (6, .05, 4.6), .01, mat('#ffffff', 7, .95, .01, a=1, b=.03, tex='carpet', tm=3, uv=(.17, .17, .5, .1), wrap=1)); korpacha(sc); table(sc); dn = v('down')
        rest_r = V(-.74, TABLE_Y + .16, 1.62); tgt = V(-.95, TABLE_Y + .40, 2.02); mid = V(0, .28 * math.sin(math.pi * clamp(re)), 0); rh = lerp(rest_r, tgt, re) + mid
        call = v('call'); yw = -.52 * lk + .03 * noise1(t * .4, 3); pt = .16 * dn + .10 * max(lk, 0) + .02 * noise1(t * .5, 4); tl = .05 * lk; mo = v('mouth'); kw = {}; lhx = V(.66, TABLE_Y + .22, 1.90)
        if call > .5:   # talking gently: phrases of soft speech, nods while listening, free hand gestures a little
            talk = smooth(.15, .45, math.sin(t * 1.55 + .6)); mo = talk * (.16 + .30 * abs(math.sin(t * 8.3)) * (.6 + .4 * math.sin(t * 3.1))); nod = (1 - talk) * .05 * math.sin(t * 5.2); yw += .10 + .05 * math.sin(t * .9); pt += nod - .02; tl += -.10 + .03 * math.sin(t * 1.2)
            Pe, He = ear_call(t, yw, pt, tl); kw = dict(rM=He); pass
        BI = np.linalg.inv(T(0, .12, 0) @ Rx(.03 + .05 * re)); kw['lM'] = BI @ rest_hand(1, .74, 1.70, -.26, CLOTH)
        if call <= .5 and re < .01: kw['rM'] = BI @ rest_hand(-1, -.74, 1.70, .26, CLOTH)
        otaxon(sc, T(0, .12, 0), t, yaw=yw, pitch=pt, tilt=tl, mouth=mo, **kw, lean=.03 + .05 * re, rh=rh, lh=lhx, rpose='call' if call > .5 else mixpose('flat', 'reach', re), lpose='flat',
               rframe=((lerp(.45, -.12, re), -.10, 1), (0, 1, .1)), lframe=((-.42, -.10, 1), (0, 1, .1)), gx=-.75 * lk, gy=-.55 * dn - .25 * max(lk, 0), smile=v('smile'), brow=v('brow'), brow_in=.4 * (1 - v('smile')))
        teapot(sc, T(*POT) @ Ry(.5 + math.pi)); piala(sc, T(*BOWL))
        if s.shot.get('notebook'): notebook_prop(sc, BOOK, s.shot['notebook'], s.shot.get('notebook_left'), s.shot.get('notebook_size', .42))
        if call > .5: screen_tex('talk'); sc.push(T(0, .12, 0) @ Rx(.03)); phone(sc, Pe, .8, .2); sc.pop()
        else: phone(sc, T(*((s.PH + V(-.42, 0, -.52) * bool(s.shot.get('notebook'))) + V(.012 * vib, .004 * abs(vib), 0))) @ Ry(.22 + .03 * vib) @ Rx(-math.pi / 2), gl, .3 * gl)
        o, d = live(sc, cam); f = room_bg(cam, t, 7., .75 + .25 * warm); over(f, o)
        x, y, z = cam.proj(BOWL + V(0, .39, 0)); u = cam.F / z; lit = np.array([1.0, .80, .58]) * .62
        add_steam(f, x, y, 1.5 * u, 1.75 * u, t, lit, .85, 1.3, 1., .24)
        x, y, z = cam.proj(POT + V(-.70, .80, .38)); add_steam(f, x, y, 1.0 * u, 1.3 * u, t, lit, .5, 7.7, 1.1, .20, .7)
        x, y, z = cam.proj(LAMP); glow_disc(f, x, y, 300, np.array([1., .55, .2]) * .13 * warm)
        y0 = int(cam.proj((0, 1.0, 4.4))[1]); b = f[y0 - 60:]; m = np.clip((np.arange(len(b), dtype=F32) - 50) / 70, 0, 1)[:, None, None]; b[:] = (b * (1 - m) + blur(b, 7) * m) * (1 - .38 * m)
        DUST.draw(f, cam, t, np.array([1., .72, .4]) * .5 * warm, 13, 40 / 1000 * 3, tw=1.2); return finish(f, i, 1.02, bloom=.42, thr=.8, vig=.5, lift=(.012, .008, .020))
def glow_disc(f, x, y, r, col):
    h, w = f.shape[:2]; k = 8; yy, xx = np.mgrid[0:h // k, 0:w // k].astype(F32) * k; g = np.exp(-(((xx - x) ** 2 + (yy - y) ** 2) / (r * r))) ; f += cv2.resize(g, (w, h))[..., None] * np.array(col, F32)

# --- phone at his right ear, rigid with the head. returns phone matrix, hand matrix (body space)
def ear_call(t, yaw, pitch, tilt):
    br = math.sin(t * 2 * math.pi / 3.6); Hm = T(0, 4.28 + .03 * br, .16) @ Ry(yaw) @ Rx(pitch) @ Rz(tilt)
    ph_ = frame((.10, .90, -.42), (.98, -.08, .10), V(-1.075, -.36, .12)); fd = nrm(V(.10, .60, .78)); bk = nrm(V(-.97, .04, .10)); hd = frame(fd, bk, V(0, 0, 0)); hd[:3, 3] = ph_[:3, 3] - ph_[:3, 1] * .14 - fd * .40 + hd[:3, 2] * .185
    return Hm @ ph_, Hm @ hd
def mixM(a, b, q):
    from scipy.spatial.transform import Rotation as Ro, Slerp
    m = np.eye(4); m[:3, :3] = Slerp([0, 1], Ro.from_matrix(np.stack([a[:3, :3], b[:3, :3]])))(q).as_matrix(); m[:3, 3] = lerp(a[:3, 3], b[:3, 3], q); return m

# =============== E: close-up on the phone ===============
class SetE:
    TR = dict(lift=[[.0, 0], [1.1, 1]], smile=[[1.4, 0], [2.5, 1]], brow=[[1.1, 0], [1.6, 1], [3.2, .55]], mouth=[[2.2, 0], [2.5, .5], [2.8, .15], [3.1, .5], [3.5, .1]], warm=[[1.2, 1], [3.5, 1.5]], tear=0., push=0.)
    def __init__(s, shot): s.shot = shot; s.tr = tracks(shot, s.TR)
    def frame(s, t, dur, i=0):
        v = lambda n: s.tr(n, t); li, sm_, warm = v('lift'), v('smile'), v('warm'); p = t / max(dur, .1); push = v('push') + .7 * p
        cam = Cam((-.55 + .75 * p + .012 * noise1(t * .4, 1), 4.55 + .01 * noise1(t * .4, 2), 12.6 - 1.5 * push), (.05, 3.78, 0), 24.5); sc = Scene(); sc.ambient((.08, .06, .052), (.055, .036, .025)); room_lights(sc, warm * (1 + .012 * noise1(t * 3, 5)), 1, 1)
        screen_tex('talk'); yaw = .16 - .06 * sm_ + .055 * noise1(t * .7, 3); pit = .05 - .07 * sm_ + .06 * v('mouth') * math.sin(t * 6.) + .02 * noise1(t * .6, 4); tilt = -.09 * li - .03 * sm_ * math.sin(t * 1.4)
        # low pose (phone picked up at chest height) -> ear
        q = smooth(0, 1, li); Pe, He = ear_call(t, yaw, pit, tilt); P0 = frame((.25, .80, -.35), (.45, .25, -.85), V(-.75, 2.40, 1.62)); H0 = P0 @ np.linalg.inv(Pe) @ He; Mp = mixM(P0, Pe, q); Hh = Mp @ np.linalg.inv(Pe) @ He; off = V(-.30, 0, .30) * math.sin(math.pi * q); Mp[:3, 3] += off; Hh[:3, 3] += off
        smk = dict(smile=sm_, brow=v('brow'), mouth=v('mouth'), gx=.25 - .2 * sm_ + .15 * noise1(t * .8, 8), gy=.05 + .1 * v('brow'), brow_in=.4 * (1 - sm_ * .3))
        otaxon(sc, T(0, .12, 0), t, yaw=yaw, pitch=pit, tilt=tilt, lean=.02, rM=Hh, rpose='call', lh=V(.8, 1.6, 1.7), legs=False, **smk)
        sc.push(T(0, .12, 0) @ Rx(.02)); phone(sc, Mp, .8, .3); sc.pop()
        o, d = live(sc, cam); f = room_bg(cam, t, 15., .7 + .3 * warm); over(f, o); x, y, z = cam.proj(LAMP); glow_disc(f, x, y, 420, np.array([1., .55, .2]) * .13 * warm)
        DUST.draw(f, cam, t, np.array([1., .72, .4]) * .5 * warm, 12, .14, tw=1.2); return finish(f, i, 1.0, bloom=.45, thr=.8, vig=.45, lift=(.014, .008, .014))

# =============== D: phone ringing ===============
class SetD:
    TR = dict(ring=1., push=0., warm=1.)
    def __init__(s, shot): s.shot = shot; s.tr = tracks(shot, s.TR); s.name = shot.get('caller', 'O‘g‘lim')
    def frame(s, t, dur, i=0):
        v = lambda n: s.tr(n, t); ring = v('ring'); burst = 1. if (t % 1.5) < 1.05 else .0; r = ring * burst; vib = r * (math.sin(t * 171) * .6 + math.sin(t * 247) * .4); p = t / max(dur, .1); push = v('push') + p
        gl = lerp(.12, .75 + .35 * math.sin(t * 8.4), ring) if ring > .02 else .05; screen_tex('ring' if ring > .02 else 'idle', s.name, t); slide = .05 * math.sin(t * .7)
        cam = Cam((.95 - .5 * p, 3.75 - .15 * push, 6.0 - .7 * push), (0, 1.62, 2.75), 25); sc = Scene(); sc.ambient((.05, .045, .05), (.04, .026, .02)); w = v('warm')
        sc.light((2.4, 5.2, -.2), '#ffbd7a', 1.25 * w, ks=7, ref=5); sc.light((-4, 5.2, 0), '#7fa6ff', .5, ref=4, shadow=0); sc.light((-1.5, 6, 7), '#ffb67a', .22 * w, ref=6, shadow=0); sc.light((0, TABLE_Y + .75, 2.45), '#66b8ff', 1.5 * gl, ks=6, ref=.9, shadow=0, spec=.5)
        table(sc, 2.6); phone(sc, T(.0 + .014 * vib + slide, TABLE_Y + .125 + .006 * abs(vib), 2.95) @ Ry(.28 + .045 * vib + .06 * math.sin(t * .9)) @ Rx(-math.pi / 2 + .0) @ Sc(1.12), .55 + gl * .8, .55 * gl)
        o, d = live(sc, cam); f = room_bg(cam, t, 20., .8)
        # out-of-focus tea set behind
        s2 = Scene(); s2.amb = sc.amb; s2.lights = sc.lights; table(s2, 2.6); s2.rows = [r_ for r_ in s2.rows if False]; piala(s2, T(-.62, TABLE_Y + .03, 1.50)); c2 = subcam(cam, 3); o2, _ = trace(s2, c2, 0); o2 = cv2.resize(blur(o2, 3.2), (W, H), interpolation=cv2.INTER_LINEAR)
        bgmask = (d > 7.6)[..., None]; fd = o.copy(); near = blur(np.where((d < 5.1)[..., None], 1., 0).astype(F32), .1); over(f, fd); over(f, o2 * occl(o, d, cam, 1.9))
        x, y, z = cam.proj((-.62, TABLE_Y + .45, 1.50)); u = cam.F / z; add_steam(f, x, y, 1.5 * u, 1.9 * u, t, np.array([1., .8, .6]) * .45, .7, 2.3, 1., .24, soft=2)
        x, y, z = cam.proj((slide, TABLE_Y + .2, 2.6)); glow_disc(f, x, y, 420, np.array([.25, .55, 1.]) * .16 * gl); DUST.draw(f, cam, t, np.array([1., .72, .4]) * .4, 4.6, .12, tw=1.2)
        return finish(f, i, 1.02, bloom=.5, thr=.75, vig=.55, lift=(.010, .008, .022))
def occl(o, d, cam, z):
    """1 where nothing on the table is nearer than the plane world-z = z (soft)"""
    lim = cam.proj((0, TABLE_Y + .3, z))[2]; m = ((d < lim - .28) & (o[..., 3] > .5)).astype(F32); ok = 1 - m
    # table top itself lies in front only below the cup bases -> objects drawn over it
    return np.dstack([cv2.GaussianBlur(ok, (0, 0), 1.2)] * 4) if False else np.ones((*d.shape, 1), F32) * (1 - phone_mask(d, o))[..., None]
def phone_mask(d, o): return np.zeros(d.shape, F32)

# =============== C: notebook ===============
PW, PH_ = 2.3, 3.1; TXW = 1150; TXH = int(TXW * PH_ / PW); LINE = .30; TOP = .62
HAND = 'TeX Gyre Chorus'
def page_surface(lines, upto=None, seed=1):
    """lines: list of dict(text, row, x, size, p) p=progress 0..1. returns texture and pen position (page units) or None"""
    sf, c = canvas(TXW, TXH); g = cairo.LinearGradient(0, 0, TXW, TXH); g.add_color_stop_rgba(0, *hexa('#f4e8cf')); g.add_color_stop_rgba(1, *hexa('#ecdcbc')); c.set_source(g); c.paint(); k = TXW / PW
    rng = np.random.default_rng(seed)
    for j in range(60): x, y, r = rng.uniform(0, TXW), rng.uniform(0, TXH), rng.uniform(20, 120); g = cairo.RadialGradient(x, y, 0, x, y, r); g.add_color_stop_rgba(0, .72, .55, .30, .05); g.add_color_stop_rgba(1, .72, .55, .3, 0); c.set_source(g); c.arc(x, y, r, 0, 7); c.fill()
    c.set_line_width(2.2); c.set_source_rgba(.36, .50, .74, .55); n = int((PH_ - TOP) / LINE) + 1
    for j in range(n): y = (TOP + j * LINE) * k; c.move_to(0, y); c.line_to(TXW, y); c.stroke()
    c.set_source_rgba(.80, .28, .28, .6); c.set_line_width(2.5); c.move_to(.26 * k, 0); c.line_to(.26 * k, TXH); c.stroke(); pen = None
    for ln in lines:
        p = ln['p']; size = ln.get('size', .33) * k; y = (TOP + ln['row'] * LINE) * k - 5; x = ln.get('x', .36) * k; c.select_font_face(HAND); c.set_font_size(size); r2 = np.random.default_rng(int(ln['row']) * 7 + 3)
        adv = [c.text_extents(ch).x_advance for ch in ln['text']]; tot = sum(adv); cut = x + tot * p; X = x; ink = hexa(ln.get('ink', '#1b2a6b'))
        for ch, a in zip(ln['text'], adv):
            dy = r2.normal(0, 1.6); ro = r2.normal(0, .012)
            if X < cut and ch != ' ':
                c.save(); c.rectangle(0, 0, cut, TXH); c.clip(); c.translate(X, y + dy); c.rotate(ro - .006); c.set_source_rgba(ink[0], ink[1], ink[2], .93); c.move_to(0, 0); c.text_path(ch); c.fill_preserve(); c.set_line_width(size * .018); c.stroke(); c.restore()
                if X + a > cut:   # current letter: follow its ink vertically
                    f = (cut - X) / a; e = c.text_extents(ch); top = -e.y_bearing; pen = (cut / k, (y - top * (.5 + .5 * math.sin(f * 9.4 + 1.2)) * .95) / k)
            elif X < cut <= X + a: pen = (cut / k, (y - size * .35) / k)
            X += a
    return surf2arr(sf), pen
class SetC:
    """shot['lines'] = [{text,row,t0,t1,size?}], shot['flips'] = [t,...] page turns; after flip k lines with page==k are shown"""
    TR = dict(push=0., warm=1., follow=.55, zoom=1., x=0.)
    def __init__(s, shot):
        s.shot = shot; s.tr = tracks(shot, s.TR); s.lines = shot.get('lines') or [dict(text='Pul keldi.', row=2, t0=.3, t1=1.6), dict(text='Ovozi kelmadi.', row=4, t0=2.0, t1=3.8)]; s.flips = shot.get('flips', []); s.pen = None
    def page(s, k, t, final=False):
        L = []; pen = None
        for l in s.lines:
            if l.get('page', 0) != k: continue
            p = 1. if final else clamp((t - l['t0']) / max(l['t1'] - l['t0'], .01))
            if p > 0: L.append(dict(l, p=p))
        a, pen = page_surface(L, seed=k + 1); return a, pen
    def pentrack(s, t):
        """smooth pen position in page units, with lifts between lines"""
        def at(l, p): 
            sf, c = canvas(8, 8); k = TXW / PW; c.select_font_face(HAND); size = l.get('size', .33); c.set_font_size(size * k); w = c.text_extents(l['text']).x_advance / k
            wob = .5 + .5 * math.sin(p * len(l['text']) * 6.9); return V(l.get('x', .36) + w * p, TOP + l['row'] * LINE - size * (.03 + .40 * wob) + .0)
        ls = sorted([l for l in s.lines if l['t1'] > 0 and l['t1'] - l['t0'] > .2], key=lambda l: l['t0']); prev = None   # pre-written lines are ignored by the pen
        for l in ls:
            if t < l['t0']:
                b = at(l, 0)
                if prev is None: q = smooth(l['t0'] - .7, l['t0'], t); return lerp(b + V(.75, .55), b, q), (1 - q) * .6 + .0
                if l.get('page', 0) != prev.get('page', 0):   # rest beside the line until the page is turned
                    rest = at(prev, 1) + V(.30, .30) * smooth(prev['t1'] + .1, prev['t1'] + .8, t) + V(.02 * math.sin(t * 2.1), .015 * math.sin(t * 1.7)); q = smooth(l['t0'] - .75, l['t0'] - .05, t)
                    return lerp(rest, b, q), .22 * smooth(prev['t1'] + .1, prev['t1'] + .6, t) * (1 - q)
                a = at(prev, 1); q = smooth(prev['t1'] + .08, l['t0'], t); return lerp(a, b, q), .28 * math.sin(math.pi * clamp(q)) + (0.6 * math.sin(math.pi * clamp(q)) if l.get('page', 0) != prev.get('page', 0) else 0)
            if t <= l['t1']: return at(l, clamp((t - l['t0']) / (l['t1'] - l['t0']))), 0.
            prev = l
        q = smooth(prev['t1'] + .05, prev['t1'] + .9, t); return at(prev, 1) + V(.35, .40) * q, .35 * q
    def frame(s, t, dur, i=0):
        v = lambda n: s.tr(n, t); k = sum(t >= f + .4 for f in s.flips); fl = None
        for n, f in enumerate(s.flips):
            if f <= t < f + .8: fl = (n, (t - f) / .8)
        if fl: a, _ = s.page(fl[0] + 1, t); 
        else: a, _ = s.page(k, t)
        if 'pageL' not in TEX.names: TEX.add('pageL', page_surface([], seed=9)[0])
        TEX.add('page', a); (px, py), lift = s.pentrack(t); away = max([smooth(f - .4, f + .02, t) * (1 - smooth(f + .5, f + .95, t)) for f in s.flips] or [0.]); px += 2.6 * away; py += .9 * away; lift += .5 * away; tip = V(px - PW / 2, .035 + lift, py - PH_ / 2); p = t / max(dur, .1); fo = v('follow'); push = v('push') + p
        look = V(.09 + lerp(.0, min(tip[0], PW / 2), fo * .10), 0, lerp(-.45, tip[2] - .9 * away, fo * .5) + .14); zm = v('zoom'); look = look + V(v('x'), 0, 0); cam = s.cam = Cam(look + V(.0 + .12 * p, (4.7 - .30 * push) * zm, (3.05 - .2 * push) * zm), look + V(0, 0, -.06), 38.5); w = v('warm')
        sc = Scene(); sc.ambient((.05, .042, .038), (.03, .02, .015)); sc.light((-2.3, 3.4, -2.3), '#ffd2a0', 1.72 * w, ks=9, ref=3.4); sc.light((3.5, 3.5, 2.5), '#ff9d5c', .16 * w, ref=5, shadow=0); sc.light((3, 3, -4), '#7fa6ff', .22, ref=5, shadow=0)
        sc.group(); sc.box((0, -.32, 0), (6, .1, 6), .02, mat('#ffffff', 5, .45, .04, tex='wood', tm=3, uv=(.13, .13, .5, .4), wrap=1))
        cream = mat('#efe2c6', 7, .9, .01, a=1, b=.002); cov = mat('#7a1f2b', 7, .6, .04, a=2, b=.01)
        sc.group(); sc.box((-PW / 2, -.17, 0), (PW + .06, .04, PH_ / 2 + .06), .03, cov)
        sc.group(); sc.box((0, -.07, 0), (PW / 2, .075, PH_ / 2), .02, vary(cream, tex='page', tm=3, uv=(1 / PW, -1 / PH_, .5, .5))); sc.group(); sc.box((-PW - .03, -.07, 0), (PW / 2, .075, PH_ / 2), .02, vary(cream, tex='pageL', tm=3, uv=(1 / PW, -1 / PH_, .5, .5)))
        if away < .999: hand_pen(sc, tip, t)
        o, d = live(sc, cam); f = o[..., :3].copy()
        if fl: s.flip(f, cam, fl, t)
        f = dof_far(f, d, cam); DUST_C.draw(f, cam, t, np.array([1., .78, .5]) * .22 * w, 5.2, .05, tw=1.2); return finish(f, i, 1.08, bloom=.25, thr=.9, vig=.62, lift=(.010, .006, .014))
    def flip(s, f, cam, fl, t):
        n, q = fl; q = q * q * (3 - 2 * q); front, _ = s.page(n, t, True); back, _ = page_surface([], seed=9); N = 26; pts = []; x = -PW / 2; y = .02; base = math.pi * q; L = PW / N
        for j in range(N + 1):
            pts.append((x, y)); u = j / N; an = clamp(base + 1.15 * math.sin(math.pi * q) * (.5 - u) * (-1 if q < 2 else 1) , 0, math.pi); x += math.cos(an) * L; y += math.sin(an) * L
        z0, z1 = -PH_ / 2, PH_ / 2; sh = np.zeros(f.shape[:2], F32)
        P_ = lambda x, y, z: cam.proj((x, y, z))[:2]
        for (xa, ya) in [pts[-1]]:   # cast shadow
            poly = np.array([P_(-PW / 2, 0, z0), P_(xa * .9 + .25 * ya, 0, z0), P_(xa * .9 + .25 * ya, 0, z1), P_(-PW / 2, 0, z1)], np.int32); cv2.fillConvexPoly(sh, poly, 1.); f *= 1 - .45 * blur(sh, 26)[..., None] * math.sin(math.pi * min(1, q * 1.05))
        order = range(N) if q > .5 else range(N)
        segs = sorted(range(N), key=lambda j: -cam.proj(((pts[j][0] + pts[j + 1][0]) / 2, (pts[j][1] + pts[j + 1][1]) / 2, 0))[2])
        for j in segs:
            (xa, ya), (xb, yb) = pts[j], pts[j + 1]; q4 = np.array([P_(xa, ya, z0), P_(xb, yb, z0), P_(xb, yb, z1), P_(xa, ya, z1)], F32); area = np.cross(q4[1] - q4[0], q4[3] - q4[0]) if False else (q4[1][0] - q4[0][0]) * (q4[3][1] - q4[0][1]) - (q4[1][1] - q4[0][1]) * (q4[3][0] - q4[0][0])
            face = area > 0; tex = front if face else back; u0, u1 = j / N * TXW, (j + 1) / N * TXW; src = np.array([[u0, 0], [u1, 0], [u1, TXH], [u0, TXH]], F32)
            if not face: src[:, 0] = TXW - src[:, 0]
            nx, ny = -(yb - ya) / L, (xb - xa) / L
            if not face: nx, ny = -nx, -ny
            lx, ly = nrm(V(-1.3, 3.4, 0))[:2]; li = .22 + .95 * max(0, nx * lx + ny * ly) + .12 * (not face); x0, y0 = np.floor(q4.min(0)).astype(int) - 1; x1, y1 = np.ceil(q4.max(0)).astype(int) + 2; x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W), min(y1, H)
            if x1 <= x0 or y1 <= y0 or abs(area) < 60: continue   # edge-on strip: degenerate homography
            Hm = cv2.getPerspectiveTransform(src, q4 - np.array([x0, y0], F32)); wimg = cv2.warpPerspective(tex[..., :3], Hm, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); m = np.zeros((y1 - y0, x1 - x0), np.uint8); cv2.fillConvexPoly(m, np.round((q4 - [x0, y0]) * 16).astype(np.int32), 255, cv2.LINE_AA, 4); m = cv2.dilate(m, np.ones((1, 2), np.uint8)).astype(F32)[..., None] / 255
            r = f[y0:y1, x0:x1]; r *= 1 - m; r += wimg * m * li * np.array([1.0, .69, .49], F32) * .90
DUST_C = Particles(34, (-2, .4, -2), (2, 3.2, 2.5), (.10, .06, -.05), .007, 19, wob=.15, wf=.09)
def dof_far(f, d, cam, amt=5.):
    zc = np.linalg.norm(cam.pos - V(0, 0, cam.pos[2] - 3.05)); c = np.clip(np.abs(d - 5.5) - .55, 0, 1.6) / 1.6; b = blur(f, amt); c = cv2.GaussianBlur(c, (0, 0), 6)[..., None]; return f * (1 - c) + b * c
HAND_TURN = .78   # turns the writing hand clockwise so it stays below the lines already written
def hand_pen(sc, tip, t):
    """right hand gripping a pen whose nib is at `tip`: hand orientation is chosen, pen runs nib -> finger tips -> web of the thumb"""
    PENPOSE = dict(f=[(.55, .70, .25), (.80, .90, .45), (1.0, 1.15, .6), (1.12, 1.25, .65)], th=(.42, .80, .15), sp=.02); S = 1.12; w = .025
    Rt = Ry(-HAND_TURN)[:3, :3]; fd = Rt @ nrm(V(-.66 + w * math.sin(t * 7), -.30, -.62)); bk = Rt @ nrm(V(.62, .74, -.22 + w * math.cos(t * 6))); M = frame(fd, bk, V(0, 0, 0)); R = M[:3, :3]
    dummy = Scene(); it, th = hand(dummy, np.eye(4), -1, PENPOSE, SKIN_O, True, True, S); mid = it * .5 + th * .5; web = V(-.20, .36, .07) * S
    d = nrm(R @ (web - mid)); grip = tip + d * .36; M[:3, 3] = wr = grip - R @ mid; hand(sc, M, -1, PENPOSE, vary(SKIN_O, tex=None), old=True, size=S)
    L = 1.55; gold = mat('#d8b25a', 0, .25, .25); sc.group(); sc.cone(tip, tip + d * .12, .010, .034, gold); sc.cone(tip + d * .12, tip + d * L, .046, .052, mat('#8c1f2c', 0, .2, .08), .01); sc.group(); sc.cone(tip + d * .98, tip + d * 1.02, .06, .06, gold)
    ax = -M[:3, 1]; a = wr + ax * .22; sc.group(); sc.cone(a, a + ax * .3, .24, .25, SHIRT); a2 = wr + ax * .40; u = nrm(ax + Rt @ V(.1, .06, .1)); sc.group(); sc.cone(a2 + u * .10, a2 + u * 2.4, .33, .50, vary(CHOPON_AR, a=2.2)); sc.group(); sc.add(4, frame(u, (0, 0, 1), a2 + u * .08), (.11, .37, .05), vary(JIYAK, tex='jiyak', tm=2, uv=(.96, 4.2, 0, .5), wrap=1), 0, 0, br=.4)

# =============== B: street ===============
PER = 2400
def street_layers():
    if 'street' in _BG: return _BG['street']
    rng = np.random.default_rng(11); out = []
    specs = [dict(h=(380, 800), w=(150, 300), base='#262f47', win=('#ffd38a', '#9fc2ff', '#ffbe66'), dens=.48, ws=(13, 18), gap=(27, 36), haze=.55), dict(h=(260, 600), w=(240, 420), base='#1a2134', win=('#ffcf7e', '#ffb75a', '#cfe0ff'), dens=.5, ws=(26, 38), gap=(52, 70), haze=.25), dict(h=(330, 520), w=(420, 600), base='#0f1626', win=('#ffc872', '#ffdca0'), dens=.45, ws=(52, 76), gap=(98, 128), haze=0)]
    for li, sp in enumerate(specs):
        sf, c = canvas(PER, 1100); x = 0
        while x < PER:
            bw = rng.integers(*sp['w']); bw = min(bw, PER - x) if PER - x - bw > 120 else PER - x; bh = rng.integers(*sp['h']); y = 1100 - bh; b = np.array(hexa(sp['base'])[:3]) * rng.uniform(.8, 1.25); g = cairo.LinearGradient(0, y, 0, 1100); g.add_color_stop_rgba(0, *b, 1); g.add_color_stop_rgba(1, *(b * .55 + np.array([.20, .13, .08]) * .5), 1); c.set_source(g); c.rectangle(x, y, bw, bh); c.fill()
            c.set_source_rgba(.50, .60, .78, .55); c.rectangle(x, y - 5, bw, 7); c.fill(); gx, gy = sp['gap']; ww, wh = sp['ws']; nx = int((bw - 24) // gx); ox = (bw - nx * gx + gx - ww) / 2
            for yy in np.arange(y + gy * .7, 1100 - (240 if li == 2 else 60), gy):
                for j in range(nx):
                    X = x + ox + j * gx
                    if rng.random() < sp['dens']: k = hexa(sp['win'][rng.integers(len(sp['win']))]); br = rng.uniform(.55, 1.); c.set_source_rgba(k[0] * br, k[1] * br, k[2] * br, 1)
                    else: c.set_source_rgba(*(b * .6), 1)
                    c.rectangle(X, yy, ww, wh); c.fill()
                    if li == 2: c.set_source_rgba(*(b * .7), 1); c.rectangle(X + ww / 2 - 2, yy, 4, wh); c.fill(); c.set_source_rgba(.45, .54, .72, .7); c.rectangle(X - 4, yy + wh, ww + 8, 6); c.fill()
            if li == 2:   # shop fronts
                k = hexa(('#ffb45a', '#ffd9a0', '#ff9a52', '#8fd0ff')[rng.integers(4)]); g = cairo.LinearGradient(0, 900, 0, 1080); g.add_color_stop_rgba(0, k[0], k[1], k[2], 1); g.add_color_stop_rgba(1, k[0] * .6, k[1] * .5, k[2] * .45, 1); c.set_source(g); c.rectangle(x + 30, 900, bw - 60, 175); c.fill()
                for j in range(int((bw - 60) // 90)): c.set_source_rgba(.10, .07, .06, .75); hh = rng.uniform(40, 110); c.rectangle(x + 45 + j * 90, 1075 - hh, rng.uniform(25, 60), hh); c.fill()
                c.set_source_rgba(*(b * .5), 1)
                for j in range(int(bw // 150) + 1): c.rectangle(x + 26 + j * 150, 895, 10, 185); c.fill()
                aw = hexa(('#7a2230', '#1f4a5c', '#5a3a1c')[rng.integers(3)]); c.set_source_rgba(*aw); c.move_to(x + 22, 900); c.line_to(x + bw - 22, 900); c.line_to(x + bw - 8, 935); c.line_to(x + 8, 935); c.close_path(); c.fill(); c.set_source_rgba(.55, .62, .78, .8); c.rectangle(x + 20, 892, bw - 40, 9); c.fill()
            x += bw
        a = surf2arr(sf); hz = lin('#3a4f7d') * .55; a[..., :3] = a[..., :3] * (1 - sp['haze']) + hz.astype(F32) * sp['haze']; l = a[..., :3].max(2, keepdims=True); a[..., :3] *= 1 + 2.2 * np.clip(l - .32, 0, 1); a[..., :3] *= a[..., 3:]; s_ = (2.5, 3.2, 4.2)[li]; a = np.concatenate([a[:, -60:], a, a[:, :60]], 1); a = blur(a, s_)[:, 60:-60]; out.append(np.concatenate([a, a[:, :1400]], 1))
    _BG['street'] = out; return out
def lamp_sprite():
    if 'lampp' in _BG: return _BG['lampp']
    sf, c = canvas(300, 1100); c.set_source_rgba(*hexa('#0a0e18')); c.rectangle(144, 90, 12, 1010); c.fill(); c.rectangle(134, 960, 32, 140); c.fill(); c.set_line_width(9); c.arc(150, 95, 0.1, 0, 7); c.stroke(); c.move_to(112, 96); c.line_to(188, 96); c.line_to(172, 66); c.line_to(128, 66); c.close_path(); c.fill(); c.set_source_rgba(.9, .95, 1, .9); c.move_to(124, 66); c.curve_to(135, 46, 165, 46, 176, 66); c.close_path(); c.fill()
    a = surf2arr(sf); a[..., :3] *= a[..., 3:]; g = np.zeros((1100, 300, 4), F32); cv2.ellipse(g, (150, 122), (27, 30), 0, 0, 360, (5.5, 3.5, 1.7, 1), -1); a = np.where(g[..., 3:] > 0, g, a); _BG['lampp'] = blur(a, 1.6); return _BG['lampp']
def car_sprite():
    if 'car' in _BG: return _BG['car']
    sf, c = canvas(760, 260); c.set_source_rgba(*hexa('#0b0f1a')); c.move_to(20, 190); c.curve_to(20, 130, 70, 120, 170, 110); c.curve_to(230, 50, 270, 40, 380, 40); c.curve_to(500, 40, 540, 70, 590, 112); c.curve_to(700, 118, 740, 130, 742, 190); c.line_to(742, 215); c.line_to(20, 215); c.close_path(); c.fill(); c.set_source_rgba(.30, .38, .55, .8); c.move_to(200, 108); c.curve_to(240, 66, 280, 56, 365, 56); c.line_to(365, 108); c.close_path(); c.fill(); c.move_to(385, 56); c.curve_to(480, 56, 515, 76, 555, 108); c.line_to(385, 108); c.close_path(); c.fill(); c.set_source_rgba(*hexa('#05070c'))
    for x in (160, 600): c.arc(x, 212, 42, 0, 7); c.fill()
    a = surf2arr(sf); a[..., :3] *= a[..., 3:]; g = np.zeros((260, 760, 4), F32); cv2.ellipse(g, (732, 158), (16, 13), 0, 0, 360, (9, 8, 6.2, 1), -1); cv2.ellipse(g, (26, 156), (12, 12), 0, 0, 360, (3.5, .25, .12, 1), -1); a = np.where(g[..., 3:] > 0, g, a); _BG['car'] = blur(a, 4.); return _BG['car']
def ground_tex():
    if 'grd' in _BG: return _BG['grd']
    n = 1024; w = fbm(n, n, 4 / n * 1.0, 6 / n, 3, 3, 1, 5); w2 = np.roll(w, n // 2, 1); m = np.abs(np.linspace(-1, 1, n, dtype=F32))[None]; m = m * m * (3 - 2 * m); w = w * (1 - m) + w2 * m
    wet = np.clip((w - .40) * 7, 0, 1); g = fbm(n, n, .22, .22, 1, 1, 4, 3); _BG['grd'] = np.dstack([wet, g, w]).astype(F32); return _BG['grd']
SNOWB = [Particles(260, (-7, 0, -5), (7, 9, 1.5), (.5, -2.0, .1), .026, 21, wob=.25), Particles(150, (-5, 0, 2), (5, 9, 9), (.6, -2.3, .1), .026, 22, wob=.25), Particles(16, (-3, 0, 10.5), (3, 8, 15), (.8, -2.7, 0), .028, 23, wob=.2)]
class SetB:
    CYC = 1.12; SPEED = 2 * .95 / .6 / 1.12        # units / second, foot-locked
    TR = dict(look=0., push=0., pitch=.10, sad=.5, zoom=0., read=0., lower=0., gx=-.2, smile=0.)
    def __init__(s, shot): s.shot = shot; s.tr = tracks(shot, s.TR); s.close = shot.get('frame') == 'close'; s.cars = shot.get('cars', [.6, 3.4]); s.t0 = shot.get('phase', 0.); s.still = bool(shot.get('still')); s.gp = bool(shot.get('glow_phone'))
    def frame(s, t, dur, i=0):
        v = lambda n: s.tr(n, t); T_ = t + s.t0; tr = (s.t0 if s.still else T_) * s.SPEED; p = t / max(dur, .1); push = v('push') + .6 * p
        if s.still: cam = Cam((1.0 - .5 * p, 5.5 + .015 * noise1(t * .7, 1), 9.8 - 1.0 * push), (.12, 5.05, 0), 31)
        elif s.close: cam = Cam((1.5 - .4 * p, 5.6 + .02 * noise1(t * 1.3, 1), 9.4 - .8 * push), (.15, 5.25, 0), 30)
        else: cam = Cam((.9 - .5 * p + .03 * noise1(t * .8, 3), 3.6 + .03 * noise1(t * 1.6, 1), 22.6 - 1.6 * push), (.1, 4.85, 0), 33)
        k = 2; c = subcam(cam, k); f = np.empty((c.h, c.w, 3), F32); hy = c.cy - c.F * (-(c.f @ V(0, 1, 0))) * -1 if False else c.proj((0, cam.pos[1], -4000))[1]; y_ = np.arange(c.h, dtype=F32)
        a = np.clip((y_ / max(hy, 1)), 0, 1)[:, None, None]; f[:] = lin('#060c1c').astype(F32) * (1 - a) + (lin('#41527c') * .75 + lin('#7a5a4a') * .18).astype(F32) * a ** 2.2
        def put(im, z, x0, upx, yb, wrap=0):
            """layer standing on ground at depth z; upx = world units per sprite px; x0 world left edge"""
            H_ = H_plane(c, (x0, im.shape[0] * upx + yb, z), (1, 0, 0), (0, -1, 0)) @ np.diag([upx, upx, 1.]); w_ = cv2.warpPerspective(im, H_, (c.w, c.h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT); over(f, w_)
        for L, z, u in zip(street_layers(), (-46, -26, -12.5), (.045, .0245, .0128)):
            per = PER * u; half = (cam.w / 2 / cam.F) * (cam.pos[2] - z) + 2; left = cam.pos[0] - half; off = (-tr - left) % per; put(L, z, left - ((left + tr) % per), u, -.1)
        lamps = []
        for n in range(-1, 3):
            x = (n * 11.5 + 4 - tr) ; x = (x + 14) % 46 - 14; lamps.append(x); put(lamp_sprite(), -4.6, x - 150 * .0072, .0072, 0); 
        head_l = 0; hx = 0
        for n, tc in enumerate(s.cars):
            dirn = 1 if n % 2 == 0 else -1; x = dirn * ((t - tc) * 9.5) - (0 if dirn > 0 else 0)
            if abs(x) < 16: im = car_sprite() if dirn > 0 else car_sprite()[:, ::-1]; put(im, -7.5, x - 3.6, .0095, 0); head_l += math.exp(-((x + dirn * 3) / 4.5) ** 2); hx = x + dirn * 3.6
        lx = min(lamps, key=abs); SNOWB[0].draw(f, c, t, (.55, .64, .85), 17, .05, shift=(-tr, 0, 0))
        # wet ground: tiled plane + vertical-blurred reflection
        gy0 = int(np.clip(c.proj((0, 0, -11.5))[1], 0, c.h - 2)); G = ground_tex(); uu = 9. / 1024; Hg = H_plane(c, (-tr % 9 - 18, 0, -12.5), (1, 0, 0), (0, 0, 1)) @ np.diag([uu, uu, 1.]); g = cv2.warpPerspective(np.tile(G, (3, 4, 1)) if 'gt' not in _BG else _BG['gt'], Hg, (c.w, c.h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT); _BG.setdefault('gt', np.tile(G, (3, 4, 1)))
        n = c.h - gy0; src = np.clip(gy0 - 2 - (np.arange(n) * 1.25).astype(int), 0, c.h - 1); refl = f[src]; refl = cv2.blur(refl, (5, 61)) * .6 + cv2.GaussianBlur(refl, (0, 0), 2.5) * .5; gg = g[gy0:]; rip = (gg[..., 1] - .45) * 26 * np.linspace(.2, 1, n)[:, None]; yy, xx = np.mgrid[0:n, 0:c.w].astype(F32); refl = cv2.remap(refl, xx + rip.astype(F32), yy + rip.astype(F32) * 1.5, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        wet = gg[..., 0:1]; snow = np.clip((.36 - gg[..., 2:3]) * 9, 0, 1); alb = lin('#2a3040').astype(F32) * (.5 + gg[..., 1:2]) * .55; lampl = 0
        zz = np.linspace(-12.5, 9, n)[:, None]; Xw = (xx - c.cx) / c.F * 16
        for x in lamps: lampl = lampl + np.exp(-((Xw - x) / 3.4) ** 2)
        lampl = lampl[..., None] * np.array([1., .66, .34], F32); base = alb * (.55 + 1.5 * lampl); base = base * (1 - snow) + (lin('#8fa3c8') * .30 + lampl * .33).astype(F32) * snow; f[gy0:] = base * (1 - .55 * wet) + refl * (.16 + .80 * wet) * (1 - .8 * snow); fade = np.clip(np.arange(n) / 26., 0, 1)[:, None, None]; f[gy0:] = f[gy0:] * fade + refl * (1 - fade)
        # --- character
        sc = Scene(); sc.ambient((.075, .09, .135), (.05, .042, .045)); sc.light((2.5, 9, 9), '#9db8f0', .52, ks=6, ref=9)
        for x in sorted(lamps, key=abs)[:2]: sc.light((x, 7.2, -3.2), '#ffb45e', 2.7, ks=7, ref=4.4, shadow=0); 
        sc.light((lx * .8 + 1.2, 6.8, 5.5), '#ffbe7a', .80 * math.exp(-(lx / 7) ** 2) + .16, ks=6, ref=6, shadow=0); sc.light((-5, 3.5, 5), '#6f93e6', .25, ref=6, shadow=0)
        if head_l > .02: sc.light((hx, 1.3, -5.5), '#fff0d0', 3.2 * head_l, ref=4, shadow=0)
        if s.gp: g_ = (Ry(s.shot.get('yaw', .62 if s.still else .95)) @ np.array([.0, 5.32 - .5 * v('lower'), 1.62, 1]))[:3]; sc.light(g_, '#5f9fff', .80 * (1 + .05 * noise1(t * 5, 3)) * (1 - .55 * v('lower')), ks=8, ref=1.1, shadow=0, spec=.5)
        ph = T_ / s.CYC; Yaw = s.shot.get('yaw', .62 if s.still else .95 if s.gp else 1.12); vb = (t % 2.6); bl = 1. if abs(vb - 1.2) < .07 else 0.
        yigit(sc, Ry(Yaw), ph, yaw=-.30 * v('look') - .34, pitch=v('pitch') + (.03 * noise1(t * .6, 6) if s.still else 0), blink=bl, brow_in=.9 * v('sad'), brow=.35 * v('sad'), gx=v('gx'), gy=-.25 * v('sad') - .75 * v('read'), smile=v('smile'), ear=bool(s.shot.get('ear')), still=s.still, phone_=s.gp, lower=v('lower'), t=t)
        o, d = live(sc, cam)
        f = cv2.resize(f, (W, H), interpolation=cv2.INTER_CUBIC).clip(0)
        # contact shadow + reflection of the character
        fy = int(cam.proj((0, 0, 0))[1]); 
        if fy < H - 10:
            m = min(fy, H - fy); fl = o[fy - m:fy][::-1]; fl = cv2.resize(cv2.blur(cv2.resize(fl, (W // 4, m // 4)), (3, 15)), (W, m)); wmap = cv2.resize(wet, (W, n * 2))[-(H - fy):][:m, :, None] if n * 2 >= H - fy else 0; fad = np.linspace(.62, .05, m)[:, None, None]; reg = f[fy:fy + m]; al = fl[..., 3:] * fad * (.25 + .75 * wmap); reg *= 1 - al * .9; reg += fl[..., :3] * fad * (.2 + .7 * wmap) * .8
            sh = np.zeros((H, W), F32); 
            for q in (0, .5):
                pp = (ph + q) % 1; z = (lerp(.95, -.95, pp / .6) if pp < .6 else lerp(-.95, .95, (pp - .6) / .4)); y0 = 0 if pp < .6 else math.sin(math.pi * (pp - .6) / .4); w3 = (Ry(Yaw) @ np.array([.24 if q else -.24, 0, z, 1]))[:3]; x, y, zc = cam.proj(w3); cv2.ellipse(sh, (int(x), int(y)), (int(.62 * cam.F / zc), int(.13 * cam.F / zc)), 0, 0, 360, .75 - .45 * y0, -1)
            f *= 1 - blur(sh, 9)[..., None]
        if head_l > .02: X, Y, z = cam.proj((hx, 1.0, -7.5)); glow_disc(f, X, Y, 200, np.array([1., .9, .7]) * .5 * head_l)
        for x in lamps: X, Y, z = cam.proj((x, 7.05, -4.6)); glow_disc(f, X, Y, 1.5 * cam.F / z, np.array([1., .6, .26]) * .20)
        over(f, o); s.breath(f, cam, t, Yaw, ph)
        SNOWB[1].draw(f, cam, t, np.array([.62, .68, .82]) * .9, 16, .09, shift=(-tr, 0, 0), streak=.25); SNOWB[2].draw(f, cam, t, np.array([.6, .66, .8]) * .35, 16, .10, shift=(-tr, 0, 0), streak=.3)
        return finish(f, i, 1.12, bloom=.55, thr=.7, vig=.55, tint=(.97, 1., 1.05), lift=(.004, .010, .030), sat=1.06)
    def breath(s, f, cam, t, Yaw, ph):
        per = 2.3; mouth = V(0, 5.72, 0) + (Ry(Yaw - .16) @ np.array([0, 0, 1.0, 1]))[:3]
        for n in range(2):
            age = t % per + n * per - .15
            if not 0 < age < 2.4 or t - age < -2: continue
            q = age / 2.4; r = .16 + .62 * q ** .7; dr = Ry(Yaw)[:3, 2]; c = mouth + dr * ((.62 if s.close else .15) + .75 * (1 - math.exp(-age * 2.2))) + V((-.25 if s.close else -1.) * max(0, age - .35) ** 1.3, .10 + .32 * age, 0); x, y, z = cam.proj(c); R = r * cam.F / z; n_ = 96; yy, xx = np.mgrid[-1:1:n_ * 1j, -1.35:1.35:n_ * 1j]; no = fbm(n_, n_, .045, .045, 7 * n + int(t / per) * 3, -age * 1.2, age * .7, 4); dd = np.sqrt(xx * xx * .9 + yy * yy) + (no - .47) * 1.5; m = np.clip(1.0 - dd, 0, 1) ** 1.4 * np.clip((1 - np.maximum(np.abs(xx) / 1.35, np.abs(yy)) ** 2) * 1.6, 0, 1) * (.35 + 1.3 * no) * smooth(0, .12, q) * (1 - q) ** 1.3 * .62; ww, hh = int(R * 2.7), int(R * 2); m = cv2.resize(m.astype(F32), (ww, hh), interpolation=cv2.INTER_CUBIC).clip(0, 1); X, Y = int(x - ww / 2), int(y - hh / 2); x0, y0, x1, y1 = max(0, X), max(0, Y), min(W, X + ww), min(H, Y + hh)
            if x0 < x1 and y0 < y1: mm = m[y0 - Y:y1 - Y, x0 - X:x1 - X, None]; f[y0:y1, x0:x1] = f[y0:y1, x0:x1] * (1 - mm) + mm * np.array([.62, .66, .78], F32)

# =============== G: father and son side by side at the table ===============
def gift(s, M, h, col, rib):
    s.push(M @ T(0, h[1], 0)); s.group(); s.box((0, 0, 0), h, .03, mat(col, 7, .45, .05, a=1, b=.006, sheen=.2)); r = mat(rib, 0, .3, .12, sheen=.3)
    s.group(); s.box((0, 0, 0), (.055, h[1] + .012, h[2] + .012), .01, r); s.box((0, 0, 0), (h[0] + .012, h[1] + .012, .055), .01, r)
    for q in (-1, 1): s.group(); s.torus((q * .13, h[1] + .085, 0), .10, .032, r, .02, rot=Rz(q * .45) @ Rx(math.pi / 2), scale=(1.25, 1, .8))
    s.ball((0, h[1] + .05, 0), .055, r, .02); s.pop()
class SetG:
    """frame: wide | hands | face. tracks: gift 0..1 (box pushed to the father), look_f / look_s (0 = down at the table, 1 = at each other), sit 0..1 (father moves next to the son), hold 0..1 (his hand comes down on the son's hand), mouth, smile, sad, warm, push"""
    TR = dict(gift=1., look_f=1., look_s=1., sit=1., hold=1., mouth=0., smile=0., smile_s=0., sad=.4, warm=1.1, push=0.)
    def __init__(s, shot): s.shot = shot; s.tr = tracks(shot, s.TR); s.fr = shot.get('frame', 'wide')
    def frame(s, t, dur, i=0):
        v = lambda n: s.tr(n, t); p = t / max(dur, .1); push = v('push') + p; T0 = t + s.shot.get('phase', 0.); warm = v('warm')
        if s.fr == 'hands': cam = Cam((1.35 - .35 * p, 4.05, 7.3 - .5 * push), (.42, 1.72, 1.95), 25)
        elif s.fr == 'face': cam = Cam((.85 - .25 * p + .012 * noise1(t * .4, 1), 4.65, 13.2 - 1.0 * push), (-.28, 3.72, 0), 26.5)
        else: cam = Cam((.55 - .5 * p + .02 * noise1(t * .3, 1), 5.0 + .015 * noise1(t * .35, 2), 16.4 - 1.1 * push), (-.14, 3.15, 0), 36.5)
        sc = Scene(); sc.ambient((.078, .06, .052), (.055, .035, .024)); room_lights(sc, warm * (1 + .012 * noise1(t * 3, 5)), 1, 1)
        sc.group(); sc.box((0, -.05, 2.2), (6, .05, 4.6), .01, mat('#ffffff', 7, .95, .01, a=1, b=.03, tex='carpet', tm=3, uv=(.17, .17, .5, .1), wrap=1)); korpacha(sc); table(sc)
        sit = v('sit'); FX = lerp(-1.85, -1.42, sit); hop = .10 * math.sin(math.pi * clamp(sit)); SX, SZ = 1.38, .72; g = v('gift'); hold = v('hold'); lf, ls = v('look_f'), v('look_s'); lean = .03 + .03 * math.sin(math.pi * clamp(sit))
        BX = V(lerp(.62, -.72, g), CLOTH, lerp(2.30, 2.72, g)); gf = (lambda *a: None) if s.shot.get('no_gifts') else gift; gf(sc, T(*BX) @ Ry(.12 - .25 * g), (.40, .26, .33), '#a3202e', '#e3b558'); gf(sc, T(-1.75, CLOTH, 2.95) @ Ry(-.2), (.33, .19, .30), '#1f4a86', '#e9dcc0')
        # --- son: right hand pushes the box, then rests on the cloth
        R1 = rest_hand(-1, .56, 1.90, -.10, CLOTH, .80); push_h = frame((-.55, .18, .82), (.62, .72, .10), BX + V(.86, .30, -.40)); q = s.shot.get('hand_back', None); w = 0. if q is None else 1 - smooth(q, q + .7, t)
        RS = mixM(R1, push_h, w) if w > .001 else R1; Ms = T(SX, -2.02, SZ); I = np.linalg.inv(Ms); ys = lerp(-.32, -.80, ls) + .03 * noise1(T0 * .5, 13); b = (T0 + 1.7) % 3.3; bl = max(0, 1 - abs(b - .1) / .1) if b < .2 else 0.
        yigit(sc, Ms, 0., yaw=ys, pitch=lerp(.24, .05, ls) + .015 * noise1(T0 * .5, 14), still=True, t=T0, legs=False, rM=I @ RS, lM=I @ rest_hand(1, 2.02, 1.86, -.22, CLOTH, .80), blink=bl, brow_in=.8 * v('sad'), brow=.3 * v('sad') + .2 * ls, gx=-.35 * ls, gy=lerp(-.5, .0, ls), smile=v('smile_s'))
        # --- father
        Mf = T(FX, .12 + hop, 0); B = np.linalg.inv(Mf @ Rx(lean)); L0 = rest_hand(1, -.62, 1.70, -.26, CLOTH); L1 = rest_hand(1, .02, 1.98, 1.9, CLOTH + .205); L = mixM(L0, L1, hold) if 0 < hold < 1 else (L1 if hold >= 1 else L0); L = L.copy(); L[1, 3] += .38 * math.sin(math.pi * clamp(hold)) + .008 * math.sin(T0 * 2.2) * (hold >= 1) * 0; L[1, 3] += hop * (hold <= 0)
        R0 = rest_hand(-1, -2.62, 1.70, .20, CLOTH); mo = v('mouth'); yf = lerp(.10, .62, lf) + .025 * noise1(T0 * .5, 3)
        otaxon(sc, Mf, T0, yaw=yf, pitch=lerp(.20, .03, lf) + .05 * mo * math.sin(t * 6.1) + .012 * noise1(T0 * .6, 4), tilt=.06 * lf, mouth=mo, lean=lean, rM=B @ R0, lM=B @ L, lpole=(-.1, -1, -.35), lpose=mixpose('flat', 'relax', .5 * smooth(.6, 1, hold)), rpose='flat', gx=.45 * lf, gy=lerp(-.45, .02, lf), smile=v('smile'), brow=.25 + .3 * mo, brow_in=.5 * (1 - v('smile')))
        teapot(sc, T(2.15, CLOTH, 3.0) @ Ry(.5 + math.pi)); piala(sc, T(1.22, CLOTH, 3.45))
        o, d = live(sc, cam); f = room_bg(cam, t, {'wide': 7., 'face': 15., 'hands': 18.}[s.fr], .75 + .25 * warm); over(f, o); lit = np.array([1.0, .80, .58]) * .55
        x, y, z = cam.proj(V(1.22, TABLE_Y + .42, 3.45)); u = cam.F / z; add_steam(f, x, y, 1.3 * u, 1.6 * u, t, lit, .7, 1.3, 1., .24); x, y, z = cam.proj(LAMP); glow_disc(f, x, y, 300, np.array([1., .55, .2]) * .13 * warm)
        if s.fr == 'wide': y0 = int(cam.proj((0, 1.0, 4.4))[1]); b_ = f[y0 - 60:]; m = np.clip((np.arange(len(b_), dtype=F32) - 50) / 70, 0, 1)[:, None, None]; b_[:] = (b_ * (1 - m) + blur(b_, 7) * m) * (1 - .38 * m)
        DUST.draw(f, cam, t, np.array([1., .72, .4]) * .5 * warm, 13, .12, tw=1.2); return finish(f, i, 1.02, bloom=.42, thr=.8, vig=.5, lift=(.012, .008, .018))
SETS = dict(A=SetA, B=SetB, C=SetC, D=SetD, E=SetE, G=SetG)
