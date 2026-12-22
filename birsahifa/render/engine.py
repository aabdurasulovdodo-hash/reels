"""Core of the reel engine: SDF scene builder, camera, textures, cinematic post, text."""
import os, ctypes, hashlib, subprocess, math, functools
import numpy as np, cv2, cairo
cv2.setNumThreads(1)
HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
F32 = np.float32

# ---------- native library (compiled once per CPU type) ----------
def _lib():
    src = os.path.join(HERE, 'sdf.cpp')
    cpu = [l for l in open('/proc/cpuinfo') if l.startswith(('model name', 'flags'))][:2]
    key = hashlib.md5((open(src).read() + ''.join(cpu)).encode()).hexdigest()[:12]
    so = f'/tmp/birsahifa_sdf_{key}.so'
    if not os.path.exists(so):
        tmp = so + f'.{os.getpid()}'
        subprocess.check_call(['g++', '-Ofast', '-march=native', '-mprefer-vector-width=512', '-std=c++17', '-shared', '-fPIC', '-w', src, '-o', tmp])
        os.replace(tmp, so)
    return ctypes.CDLL(so)
LIB = _lib()
fp = ctypes.POINTER(ctypes.c_float)
def P(a): return a.ctypes.data_as(fp)

# ---------- helpers ----------
def lin(c):
    if isinstance(c, str):
        c = c.lstrip('#'); c = [int(c[i:i+2], 16) / 255 for i in (0, 2, 4)]
    c = np.asarray(c, float); return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def clamp(x, a=0., b=1.): return a if x < a else b if x > b else x
def smooth(a, b, x):
    if a == b: return float(x >= b)
    x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x)
def lerp(a, b, t): return a + (b - a) * t
def ease_out_back(x, s=1.4): x = clamp(x) - 1; return 1 + (s + 1) * x ** 3 + s * x * x
def T(x, y, z): m = np.eye(4); m[:3, 3] = (x, y, z); return m
def Rx(a): c, s = math.cos(a), math.sin(a); m = np.eye(4); m[1:3, 1:3] = [[c, -s], [s, c]]; return m
def Ry(a): c, s = math.cos(a), math.sin(a); m = np.eye(4); m[0, 0] = c; m[0, 2] = s; m[2, 0] = -s; m[2, 2] = c; return m
def Rz(a): c, s = math.cos(a), math.sin(a); m = np.eye(4); m[:2, :2] = [[c, -s], [s, c]]; return m
def Sc(s): m = np.eye(4) * s; m[3, 3] = 1; return m
def V(*a): return np.array(a, float)
def nrm(v): return v / (np.linalg.norm(v) + 1e-12)
def keys(t, ks):
    """smooth key-frame interpolation: ks = [(time, value), ...]"""
    if t <= ks[0][0]: return ks[0][1]
    for (a, va), (b, vb) in zip(ks, ks[1:]):
        if t < b: return lerp(va, vb, smooth(a, b, t))
    return ks[-1][1]
def noise1(t, seed=0):
    i = math.floor(t); f = t - i; f = f * f * (3 - 2 * f)
    h = lambda n: (math.sin(n * 127.1 + seed * 311.7) * 43758.5453) % 1
    return lerp(h(i), h(i + 1), f) * 2 - 1

# ---------- materials ----------
def mat(col='#888888', id=0, rough=.6, spec=.04, sheen=0., sss=0., emi=0., a=0., b=0., c=0., tex=None, tm=1, uv=(1, 1, 0, 0), wrap=0, ta=0, iris=None):
    return dict(col=tuple(lin(col)), id=id, rough=rough, spec=spec, sheen=sheen, sss=sss, emi=emi, a=a, b=b, c=c, tex=tex, tm=tm, uv=uv, wrap=wrap, ta=ta, iris=iris)
def vary(m, **k):
    m = dict(m)
    if 'col' in k: k['col'] = tuple(lin(k['col']))
    m.update(k); return m

class Tex:
    """texture registry; numpy RGBA linear float"""
    def __init__(s): s.arr = []; s.names = {}
    def add(s, name, rgba):
        a = np.ascontiguousarray(rgba, F32)
        if name in s.names: s.arr[s.names[name]] = a
        else: s.names[name] = len(s.arr); s.arr.append(a)
        return s.names[name]
TEX = Tex()

def canvas(w, h, bg=None):
    sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(sf); c.set_antialias(cairo.ANTIALIAS_BEST)
    if bg is not None: c.set_source_rgba(*hexa(bg)); c.paint()
    return sf, c
def hexa(c, a=1.):
    if isinstance(c, str):
        c = c.lstrip('#'); v = [int(c[i:i+2], 16) / 255 for i in range(0, len(c), 2)]
        return tuple(v) if len(v) == 4 else (*v, a)
    return tuple(c) if len(c) == 4 else (*c, a)
def surf2arr(sf, linear=True):
    """-> straight-alpha RGBA float32 (linear light)"""
    sf.flush(); a = np.ndarray((sf.get_height(), sf.get_width(), 4), np.uint8, sf.get_data(), strides=(sf.get_stride(), 4, 1)).astype(F32) / 255
    al = a[..., 3:4]; rgb = a[..., 2::-1] / np.maximum(al, 1e-4)
    if linear: rgb = np.clip(rgb, 0, 1) ** 2.2
    return np.dstack([rgb, al]).astype(F32)

# ---------- scene ----------
class Scene:
    def __init__(s): s.rows = []; s.st = [np.eye(4)]; s.g = 0; s.lights = []; s.amb = np.array([.02, .02, .03, .02, .015, .01], F32); s.ns = 0
    @property
    def M(s): return s.st[-1]
    def push(s, m): s.st.append(s.st[-1] @ m); return s
    def pop(s): s.st.pop()
    def group(s): s.g += 1; return s.g
    def add(s, typ, m, par, mt, k=0., op=0, scale=(1, 1, 1), bc=(0, 0, 0), br=1.):
        A = s.M @ m; R = A[:3, :3]; u = np.cbrt(np.linalg.det(R)); R = R / u  # uniform scale support
        sc = np.array(scale, float) * u
        r = np.zeros(56, F32); Ri = (R.T) / sc[:, None]
        r[0] = typ; r[1] = s.g; r[2] = op; r[3] = k * u; r[4] = mt['id']; r[5:8] = mt['col']
        r[8:17] = Ri.ravel(); r[17:20] = -Ri @ A[:3, 3]
        r[20:20 + len(par)] = par
        r[26] = -1 if mt['tex'] is None else TEX.names[mt['tex']] if isinstance(mt['tex'], str) else mt['tex']
        r[27] = mt['tm']; r[28:32] = mt['uv']
        r[32:35] = A[:3, 3] + R @ (np.array(bc) * sc); r[35] = br * sc.max() if np.isscalar(br) else np.max(np.array(br) * sc)
        r[36] = mt['rough']; r[37] = mt['spec']; r[38] = mt['emi']; r[39] = mt['a']; r[40] = mt['b']; r[41] = mt['c']; r[42] = s.ns; r[43] = sc.min(); r[44] = mt['sheen']; r[45] = mt['sss']
        r[46] = mt['wrap']; r[47] = mt['ta']
        if mt['iris'] is not None: r[48:51] = lin(mt['iris'])
        s.rows.append(r)
    def ell(s, c, r, mt, k=0., op=0, rot=None):
        m = T(*c) if rot is None else T(*c) @ rot; s.add(0, m, r, mt, k, op, br=max(r))
    def ball(s, c, r, mt, k=0., op=0): s.ell(c, (r, r, r), mt, k, op)
    def cone(s, a, b, r1, r2, mt, k=0., op=0, flat=(1, 1), up=(0, 0, 1)):
        a = np.asarray(a, float); b = np.asarray(b, float); h = np.linalg.norm(b - a) + 1e-6; y = (b - a) / h
        z = np.asarray(up, float); z = z - y * z.dot(y)
        if np.linalg.norm(z) < 1e-3: z = np.array([1., 0, 0]) - y * y[0]
        z = nrm(z); x = np.cross(y, z); m = np.eye(4); m[:3, 0] = x; m[:3, 1] = y; m[:3, 2] = z; m[:3, 3] = a
        s.add(1, m, (h, r1, r2), mt, k, op, (flat[0], 1, flat[1]), (0, h / 2, 0), h / 2 + max(r1, r2))
    def chain(s, pts, rs, mt, k=0., **kw):
        for i in range(len(pts) - 1): s.cone(pts[i], pts[i + 1], rs[i], rs[i + 1], mt, k, **kw)
    def box(s, c, h, r, mt, k=0., op=0, rot=None):
        m = T(*c) if rot is None else T(*c) @ rot; s.add(2, m, (*h, r), mt, k, op, br=float(np.linalg.norm(h)))
    def torus(s, c, R, r, mt, k=0., op=0, rot=None, scale=(1, 1, 1)):
        m = T(*c) if rot is None else T(*c) @ rot; s.add(3, m, (R, r), mt, k, op, scale, br=R + r)
    def cyl(s, c, h, r, rd, mt, k=0., op=0, rot=None, scale=(1, 1, 1)):
        m = T(*c) if rot is None else T(*c) @ rot; s.add(4, m, (h, r, rd), mt, k, op, scale, br=math.hypot(h, r))
    def tbox(s, c, h, r, top, mt, k=0., op=0, rot=None):
        m = T(*c) if rot is None else T(*c) @ rot; s.add(5, m, (*h, r, top), mt, k, op, br=float(np.linalg.norm(h)) * max(1, top))
    def arc(s, c, ra, rb, ang, mt, k=0., op=0, rot=None, scale=(1, 1, 1)):
        m = T(*c) if rot is None else T(*c) @ rot; s.add(6, m, (ra, rb, math.sin(ang), math.cos(ang)), mt, k, op, scale, br=ra + rb)
    def lid(s, c, r, phi, up, mt, k=0., sm=.03, roll=0.):
        co, si = math.cos(phi), math.sin(phi); par = (r, -co, si, 0, sm) if up else (r, co, -si, 0, sm)
        s.add(7, T(*c) @ Rz(roll), par, mt, k, 0, br=r)
    def light(s, pos, col, power=1., ks=8., shadow=1, ref=4., typ=0, spec=1.):
        s.lights.append(np.array([typ, *pos, *(lin(col) * power), ks, shadow, ref, spec, 0], F32))
    def ambient(s, down, up): s.amb = np.array([*down, *up], F32)

class Cam:
    def __init__(s, pos, look, fov=30., w=W, h=H, roll=0., shift=(0, 0)):
        s.pos = np.array(pos, float); s.f = nrm(np.array(look, float) - s.pos); s.r = nrm(np.cross(s.f, [0, 1, 0])); s.u = np.cross(s.r, s.f)
        if roll: s.r, s.u = s.r * math.cos(roll) + s.u * math.sin(roll), s.u * math.cos(roll) - s.r * math.sin(roll)
        s.w, s.h = w, h; s.F = .5 * h / math.tan(math.radians(fov) / 2); s.cx = w / 2 + shift[0] * h; s.cy = h / 2 + shift[1] * h
    def arr(s): return np.array([*s.pos, *s.r, *s.u, *s.f, s.F, s.cx, s.cy], F32)
    def proj(s, p):
        d = np.asarray(p, float) - s.pos; z = d @ s.f; return np.array([s.cx + s.F * (d @ s.r) / z, s.cy - s.F * (d @ s.u) / z, z])

def trace(sc, cam, aa=1):
    pr = np.stack(sc.rows); gm = np.zeros(int(pr[:, 1].max()) + 1); np.maximum.at(gm, pr[:, 1].astype(int), pr[:, 3]); pr[:, 35] += gm[pr[:, 1].astype(int)]  # blend radius widens culling bounds
    pr = np.ascontiguousarray(pr, F32); li = np.ascontiguousarray(np.stack(sc.lights), F32)
    out = np.empty((cam.h, cam.w, 4), F32); dep = np.empty((cam.h, cam.w), F32); n = len(TEX.arr)
    tp = (fp * max(n, 1))(*[P(a) for a in TEX.arr]); tw = (ctypes.c_int * max(n, 1))(*[a.shape[1] for a in TEX.arr]); th = (ctypes.c_int * max(n, 1))(*[a.shape[0] for a in TEX.arr])
    ca = cam.arr()
    LIB.render(P(pr), len(pr), P(li), len(li), P(sc.amb), tp, tw, th, n, P(ca), cam.w, cam.h, aa, P(out), P(dep))
    return out, dep

def steam(w, h, t, seed=1., curl=1., width=.3, rise=.6):
    o = np.empty((h, w), F32); f = ctypes.c_float
    LIB.steam(P(o), w, h, f(t), f(seed), f(curl), f(width), f(rise)); return o
def fbm(w, h, sx, sy, ox=0, oy=0, z=0, octv=4):
    o = np.empty((h, w), F32); f = ctypes.c_float
    LIB.fbm2(P(o), w, h, f(sx), f(sy), f(ox), f(oy), f(z), octv); return o

# ---------- compositing / post ----------
def blur(a, s): return a if s < .3 else cv2.GaussianBlur(a, (0, 0), s) if s < 9 else cv2.resize(cv2.GaussianBlur(cv2.resize(a, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), (0, 0), s / 4), (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR)
def over(dst, src):  # src premultiplied
    a = src[..., 3:4]; dst *= (1 - a); dst += src[..., :3]; return dst
def warp(a, zoom=1., dx=0., dy=0., w=W, h=H, rot=0.):
    """centre-anchored pan/zoom of an oversize layer onto the frame"""
    ih, iw = a.shape[:2]; c, s = math.cos(rot) * zoom, math.sin(rot) * zoom
    M = np.array([[c, -s, w / 2 + dx - c * iw / 2 + s * ih / 2], [s, c, h / 2 + dy - s * iw / 2 - c * ih / 2]], F32)
    return cv2.warpAffine(a, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

@functools.lru_cache(8)
def _vig(w, h, amt):
    y, x = np.mgrid[0:h, 0:w].astype(F32); x = x / w * 2 - 1; y = y / h * 2 - 1
    return (1 - amt * np.clip((x * x * .55 + y * y * .75) ** 1.1, 0, 1))[..., None].astype(F32)
_gr = None
def grain(i, w, h, amt):
    global _gr
    if _gr is None:
        r = np.random.default_rng(3); g = r.normal(0, 1, (2400, 1500)).astype(F32); _gr = cv2.GaussianBlur(g, (0, 0), .8) * 1.9
    r = np.random.default_rng(i); y, x = r.integers(0, 2400 - h), r.integers(0, 1500 - w); return _gr[y:y + h, x:x + w, None] * amt
def finish(img, i=0, exposure=1., bloom=.35, thr=.75, vig=.42, tint=(1, 1, 1), lift=(0, 0, 0), sat=1.08, gr=.011):
    """linear HDR -> graded sRGB float"""
    h, w = img.shape[:2]; img = img * exposure
    sm = cv2.resize(img, (w // 4, h // 4), interpolation=cv2.INTER_AREA); l = sm.max(2, keepdims=True); b = sm * np.clip((l - thr) / (l + 1e-4), 0, 1); b = np.minimum(b, 6)
    g = cv2.GaussianBlur(b, (0, 0), 4) * .5 + cv2.GaussianBlur(b, (0, 0), 14) * .32
    s2 = cv2.resize(b, (w // 16, h // 16), interpolation=cv2.INTER_AREA); g += cv2.resize(cv2.GaussianBlur(s2, (0, 0), 9), (w // 4, h // 4)) * .35
    img = img + cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR) * bloom
    img = img * _vig(w, h, vig) * np.array(tint, F32)
    a, bb, c, d, e = 2.2, .03, 2.1, .60, .14   # filmic curve
    img = (img * (a * img + bb)) / (img * (c * img + d) + e)
    img = np.clip(img, 0, 1); np.power(img, 1 / 2.2, out=img)
    y = img @ np.array([.3, .59, .11], F32); img = y[..., None] + (img - y[..., None]) * sat
    img += np.array(lift, F32) * (1 - y[..., None]) ** 2
    img += grain(i, w, h, gr); return img
def to8(img): return np.clip(img * 255 + .5, 0, 255).astype(np.uint8)
