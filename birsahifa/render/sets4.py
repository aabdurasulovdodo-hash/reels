"""Added 2026-12-25: set T = night taxi for the MANZIL serial. Characters: HAYDOVCHI (35, short beard, brown leather jacket) and USTA (55, grey moustache, dark beanie, old blue work jacket, black bag)."""
from sets3 import *
import sets, chars
from sets import _BG
LEATHER = mat('#5a3119', 7, .36, .075, a=1.2, b=.05, sheen=.18)
WORK = mat('#33507c', 7, .85, .02, a=1.0, b=.10, sheen=.22)
SEAT = mat('#23252d', 7, .7, .04, a=.8, b=.05, sheen=.2)
TRIM = mat('#14161c', 0, .5, .05)
GREY_HAIR = vary(WHITE_HAIR, col='#8d8b88')
BRASS = mat('#d9a441', 0, .22, .55, emi=.05)
STEEL = mat('#b9bec8', 0, .22, .5, emi=.03)
WX = vary(SKIN_O, col='#b98a6c')
SOOT = vary(WX, col='#b0866b', tex=None, id=9)   # his hands: smudges of soot (a clue, explained in part 4)
SOOTY = 0   # shot 'soot': 1 = his hands are pitch-black (part 3)
def soot(o): return vary(SOOT, id=10 if SOOTY else 9, a=float(o[0]), b=float(o[1]), c=float(o[2]))

# =============== the two men ===============
def _hair(s):
    s.group(); h = vary(chars.BLACK_HAIR, a=11, b=.035)
    s.ell((0, .30, -.14), (.91, .93, .93), h); s.ell((.10, .98, .34), (.58, .24, .46), h, .25); s.ell((-.34, .90, .30), (.34, .20, .36), h, .2)
    s.ell((0, -.06, .92), (.84, .82, .74), vary(h, a=0), .05, 1); s.box((0, -.95, .2), (2, .75, 2), .02, vary(h, a=0), .05, 1)
def _stubble(s):
    """short beard following the jaw, plus a thin moustache"""
    s.group(); h = vary(chars.BLACK_HAIR, a=22, b=.018, col='#1d1410')
    s.ell((0, -.40, .205), (.628, .60, .622), h); s.ell((0, -.83, .52), (.24, .16, .19), h, .28)
    s.ell((0, -.30, .92), (.43, .345, .55), vary(h, a=0), .06, 1); s.box((0, .52, .2), (2, .62, 2), .02, vary(h, a=0), .12, 1)
    for q in (-1, 1): s.cone((q * .80, .16, .12), (q * .70, -.24, .30), .09, .15, h, .10); s.cone((q * .70, -.24, .30), (q * .50, -.60, .46), .15, .18, h, .12)
    s.group()
    for q in (-1, 1): s.cone((q * .03, -.385, .835), (q * .22, -.435, .795), .046, .040, h, .02); s.cone((q * .22, -.435, .795), (q * .325, -.60, .70), .040, .040, h, .03)
def _moustache(s, sm_, op, wob):
    s.group()
    for q in (-1, 1):
        p = [V(q * .05, -.345, 1.03), V(q * .24, -.40, 1.0), V(q * .43, -.50, .88), V(q * .53, -.62, .77)]
        s.chain(p, [.085, .105, .080, .022], vary(GREY_HAIR, c=40 + q, a=6, b=.012), .09)
def _beanie(s):
    k = mat('#1c1f27', 8, .9, .02, a=9, b=.020, sheen=.35); s.push(T(0, .16, 0) @ Rx(-.10)); s.group(); s.ell((0, .42, -.10), (.955, .90, .97), k); s.box((0, -.22, 0), (2, .55, 2), .02, vary(k, a=0), .02, 1)
    s.group(); s.torus((0, .40, -.09), .90, .115, vary(k, a=12, b=.018), 0, scale=(1, 1.25, 1.02)); s.pop()
# 1 = soot smears on his sleeves (clue from part 2 on)
SLEEVE = 0
def man(s, M, who, t=0., yaw=0., pitch=0., tilt=0., lean=0., rM=None, lM=None, rpose='relax', lpose='relax', belt=False, arms=True, torso=True, **face):
    """seated; hips at the origin, faces +z; rM / lM = hand matrices in world space (his right = -x)"""
    drv = who == 'haydovchi'; J = LEATHER if drv else WORK; sk = vary(SKIN_Y if drv else WX, tex=None); Mt = M @ Rx(lean); s.push(Mt); br = math.sin(t * 1.75)
    if torso:
        s.group(); s.cone((0, -.2, 0), (0, 1.5, -.02), .84, .76, J, 0, flat=(1.06, .78)); s.ell((0, 1.60 + .015 * br, -.04), (1.04, .44, .56), J, .3)
        s.group(); s.torus((0, 2.10, -.03), .43, .15, J if drv else vary(J, col='#283f63'), 0, rot=Rx(.30), scale=(1, 1.15, .95)); s.group(); s.cone((0, 1.75, -.03), (0, 2.45, .04), .31, .30, sk)
        s.group(); s.cone((0, -.1, .665), (0, 1.62, .555 + .01 * br), .022, .022, mat('#c8a45a' if drv else '#8f98a8', 0, .3, .2))
        for q in (-1, 1): s.group(); s.box((q * .42, 1.10, .60), (.20, .012, .03), .01, vary(J, col='#1c0f08' if drv else '#1d2f4c')) if drv else s.box((q * .40, 1.02, .58), (.21, .20, .05), .04, vary(J, col='#2b4469'))
        if belt: s.group(); s.chain([V(.80, 2.02, .10), V(.46, 1.45, .60), V(-.05, .72, .73), V(-.62, .02, .62)], [.10] * 4, mat('#101218', 7, .7, .04, a=2, b=.01), 0, flat=(1.2, .35))
    if arms:
        for q, XM, ps in ((-1, rM, rpose), (1, lM, lpose)):
            sh = V(q * .93, 1.62 + .015 * br, -.02)
            if XM is None: XM = Mt @ chars.frame((-q * .25, -.25, 1), (0, 1, .2), V(q * .62, .28, 1.15))
            X = np.linalg.inv(Mt) @ XM; f = V(0, 1, 0)
            for _ in range(4): el, wr = ik(sh, X[:3, 3] - f * .16, 1.05, .98, (q * .6, -.9, -.3)); f = nrm(wr - el)
            s.group(); s.cone(sh, el, .36, .285, J); s.cone(el, wr, .285, .21, J if drv or not SLEEVE else vary(J, id=9, tex=None, a=float(wr[0]) + SLEEVE, b=float(wr[1]), c=float(wr[2])), .1);  s.group(); s.torus(wr, .16, .07, vary(J, col='#3a1f10' if drv else '#263d60'), 0, rot=chars.frame(f, (0, 0, 1), V(0, 0, 0))); hk = sk if drv else soot(XM[:3, 3]); s.group(); s.cone(wr, X[:3, 3], .12, .11, hk)
            hand(s, X, q, ps, hk, old=not drv, nail=drv or ('#8d6d5b' if SOOTY else False), size=.82)
    s.push(T(0, 3.02, .10) @ Ry(yaw) @ Rx(pitch) @ Rz(tilt) @ Sc(.80)); keep = chars.cap, chars.beard, chars.WHITE_HAIR, chars.SKIN_O; tb = Scene.tbox
    if 'blink' not in face: ph = (t + .7) % 3.3; face['blink'] = max(0, 1 - abs(ph - .1) / .1) if ph < .2 else 0
    try:
        if drv: chars.cap = _hair; head(s, np.eye(4), 'yigit', **face); _stubble(s)
        else: chars.beard = _moustache; chars.WHITE_HAIR = GREY_HAIR; chars.SKIN_O = WX; Scene.tbox = lambda *a, **k: None; head(s, np.eye(4), 'otaxon', **face); _beanie(s)
    finally: chars.cap, chars.beard, chars.WHITE_HAIR, chars.SKIN_O = keep; Scene.tbox = tb
    s.pop(); s.pop()

# =============== props ===============
def key(s, M, fob=None, t=0.):
    """the house key: trefoil bow at the origin, blade down -y. Same shape for both men."""
    s.push(M); s.group(); b = BRASS
    for a in (0, 2.094, -2.094): s.torus((.155 * math.sin(a), .10 + .155 * math.cos(a), 0), .115, .042, b, .03, rot=Rx(math.pi / 2))
    s.cyl((0, -.14, 0), .035, .085, .02, b, .03); s.cone((0, -.05, 0), (0, -.98, 0), .050, .046, b, .02); s.cyl((0, -.30, 0), .022, .075, .015, b, .01); s.ball((0, -1.0, 0), .055, b, .02)
    for y, l, h in ((-.90, .20, .045), (-.76, .13, .035), (-.65, .20, .040)): s.box((l * .55, y, 0), (l * .62, h, .026), .012, b, .01)
    s.box((.20, -.775, 0), (.022, .165, .024), .01, b, .01)
    if fob:
        sw = .22 * math.sin(t * 3.1) ; s.group(); s.torus((0, .42, 0), .17, .020, STEEL, rot=Rx(math.pi / 2) @ Rz(.5)); s.push(T(0, .30, 0) @ Rz(.95 + .10 * sw)); s.group(); s.cone((0, -.28, .05), (0, -.55, .05), .02, .02, STEEL); s.group(); s.cyl((0, -.80, .05), .035, .25, .02, mat('#e9b413', 0, .35, .06), rot=Rx(math.pi / 2)); s.group()
        for i in range(4):
            for j in range(2): s.box((-.135 + .09 * i, -.76 - .09 * j, .092), (.040, .040, .008), .004, mat('#14161c' if (i + j) % 2 else '#f4e7b8', 0, .4))
        s.pop()
    s.pop()
def brush(s, a, b):
    """tip of a chimney brush: twisted rod and stiff wire bristles"""
    a, b = np.asarray(a, float), np.asarray(b, float); u = nrm(b - a); s.group(); s.cone(a, b, .035, .03, STEEL); s.group(); m = mat('#0c0c0f', 0, .45, .12); x = nrm(np.cross(u, V(0, 0, 1))); y = np.cross(u, x)
    for k in range(6):
        c = a + (b - a) * (.42 + .11 * k)
        for n in range(11): an = n / 11 * 6.283 + k * .37; d = nrm((x * math.cos(an) + y * math.sin(an)) + u * .12); s.cone(c, c + d * (.36 - .03 * abs(k - 2)), .014, .009, m)
def bag(s, M):
    s.push(M); bk = mat('#15161b', 7, .55, .06, a=1.1, b=.07, sheen=.30); s.group(); s.tbox((0, 0, 0), (1.02, .50, .46), .20, .84, bk); s.group(); s.box((0, .515, 0), (.80, .022, .035), .02, mat('#30333c', 0, .4, .2)); s.group()
    for z in (.40,): s.arc((0, .42, z), .40, .040, 1.5, vary(bk, col='#0b0b0e'), rot=Rx(.35 if z > 0 else -.35))
    s.pop()

# =============== moving night outside the windows ===============
import copy
class Night:
    """defocused street lights passing by the car; v > 0 = the car drives towards +z"""
    def __init__(s, seed=3, n=90, v=13.):
        r = np.random.default_rng(seed); q = r.choice((-1, 1), n); s.x = q * r.uniform(6.5, 24, n); s.y = r.uniform(-.5, 9.5, n) ; s.z = r.uniform(0, 160, n); s.c = np.stack([lin(('#ffb45a', '#ffd9a0', '#ff8a4a', '#8fb8ff', '#ff5a48', '#ffc070')[i]) for i in r.integers(0, 6, n)]).astype(F32); s.b = r.uniform(.22, .80, n); s.r = r.uniform(.7, 1.3, n); s.v = v
    def draw(s, cam, t, dof=1., gain=1., cars=False):
        k = 4; w, h = cam.w // k, cam.h // k; f = np.zeros((h, w, 3), F32); hy = clamp((cam.cy - cam.F * (-cam.f[1]) / max(.2, math.hypot(cam.f[0], cam.f[2]))) / cam.h, -.5, 1.5); y = np.arange(h, dtype=F32)[:, None, None] / h
        f[:] = lin('#0a1226').astype(F32) * .55; f += lin('#3d4a78').astype(F32) * .34 * np.exp(-((y - hy) / .20) ** 2) + lin('#c07a48').astype(F32) * .10 * np.exp(-((y - hy - .03) / .10) ** 2)
        z = (s.z - s.v * t) % 160 - 80; P_ = np.stack([s.x, s.y, z], 1) - cam.pos; d = P_ @ cam.f; pts = [(P_[i] @ cam.r / d[i], P_[i] @ cam.u / d[i], d[i], s.c[i], s.b[i], s.r[i]) for i in np.nonzero(d > 5)[0]]
        if cars:   # a car following behind
            for q in (-1, 1): p = V(1.2 + q * 1.5 + .5 * noise1(t * .3, 2), .9 + .06 * noise1(t * 3, 4), -33 + 3 * noise1(t * .25, 8)) - cam.pos; dd = p @ cam.f; pts += [(p @ cam.r / dd, p @ cam.u / dd, dd, lin('#ffe6b8').astype(F32), .95, 1.0)] if dd > 5 else []
        for a, b, dd, c, br, rr_ in pts:
            X, Y = (cam.cx + cam.F * a) / k, (cam.cy - cam.F * b) / k; R = dof * rr_ * cam.F * (.030 + .28 / dd) / k; fog = math.exp(-dd / 70)
            x0, x1, y0, y1 = int(max(0, X - R - 2)), int(min(w, X + R + 3)), int(max(0, Y - R - 2)), int(min(h, Y + R + 3))
            if x0 >= x1 or y0 >= y1: continue
            dx = np.arange(x0, x1) - X; dy = np.arange(y0, y1) - Y; q = np.sqrt(dx[None] ** 2 + dy[:, None] ** 2); m = np.clip((R - q) / 1.4 + .5, 0, 1) * (.72 + .28 * np.clip(q / max(R, 1), 0, 1) ** 4); f[y0:y1, x0:x1] += (m * br * fog * gain * smooth(5, 11, dd))[..., None].astype(F32) * c * .85
        return cv2.resize(cv2.GaussianBlur(f, (0, 0), 1.1), (cam.w, cam.h), interpolation=cv2.INTER_CUBIC).clip(0)
NIGHT = Night(); NIGHT2 = Night(17, 60); TURN = 1
SNOWT = [Particles(150, (-7, -1, -4), (7, 9, 26), (0, -1.2, -11), .028, 31, wob=.3), Particles(70, (-5, -1, 3), (5, 8, 9), (.4, -1.6, -5.5), .026, 32, wob=.3)]
def sweep(t, off=0., per=2.35):
    """street lamp passing over the car: 0..1"""
    u = (t + off) % per / per; return math.exp(-((u - .40) / .13) ** 2)
def _taksi():
    if 'taksi' not in TEX.names:
        sf, c = canvas(640, 200, '#ffc21c')
        for i in range(16):
            for j in range(2): c.set_source_rgba(*hexa('#15161b' if (i + j) % 2 else '#fff3cc')); c.rectangle(i * 40, 160 + j * 20, 40, 20); c.fill()
        ctext(c, 'TAKSI', 320, 132, 138, '#15161b'); TEX.add('taksi', surf2arr(sf))

def clock(shot, t, ph):
    """scenery time. shot 'brake': second when the car starts to stop (0.8 s); 'still': 1 = the car stands"""
    if shot.get('still'): return ph
    b = shot.get('brake')
    if b is None or t < b: return ph + t
    u = min(1, (t - b) / .8); return ph + b + .8 * (u - u * u / 2)
# =============== T ===============
class SetT:
    """frame: front | driver | rear | mirror | lap | key. Tracks: look (driver -> mirror 0..1), shock, mouth, lean (stranger), eyes (stranger looks at the mirror), rise (key), dark, push"""
    TR = dict(look=0., shock=0., mouth=0., mouth_u=0., lean=0., eyes=0., rise=1., dark=0., push=0., down=0., turn=0., near=0., bow=0., lamp=-1., dive=0.)
    def __init__(s, shot): s.shot = shot; s.tr = tracks(shot, s.TR); s.ph = shot.get('phase', 0.); s.fr = shot.get('frame', 'front'); _taksi()
    def frame(s, t, dur, i=0): s.p = t / max(dur, .1); s.v = lambda n: s.tr(n, t); s.A = t + s.ph; s.T = clock(s.shot, t, s.ph); globals()['SOOTY'] = s.shot.get('soot', 0); s.dk = 1 - .6 * s.v('dark'); return getattr(s, 'f_' + s.fr)(t, i)
    def jig(s, a=1.):
        T0 = s.A; a = a * (.25 if s.shot.get('still') else 1) ; return V(.018 * noise1(T0 * 2.3, 1) + .05 * noise1(T0 * .4, 3), .030 * noise1(T0 * 3.4, 2), 0) * a
    def out(s, f, i, **k): return finish(f, i, **{**dict(exposure=1.12, bloom=.42, thr=.8, vig=.52, tint=(.98, 1., 1.04), lift=(.005, .010, .028), sat=1.06), **k})
    def night(s, cam, dof, gain, **k):
        """track turn 0..1: the old street slides out to the right, a new one slides in"""
        q = s.v('turn')
        if q <= .001: return NIGHT.draw(cam, s.T, dof, gain, **k)
        def yaw(a): c = copy.copy(cam); R_ = Ry(a)[:3, :3]; c.f, c.r, c.u = R_ @ cam.f, R_ @ cam.r, R_ @ cam.u; return c
        g = 1.05 * (1 if cam.r[0] * cam.f[2] < 0 else 1) * TURN; w = smooth(.15, .85, q); return NIGHT.draw(yaw(g * q), s.T, dof, gain, **k) * (1 - w) + NIGHT2.draw(yaw(g * (q - 1)), s.T, dof, gain, **k) * w
    # --- characters inside the car
    def driver(s, sc, M):
        t = s.A; L = s.v('look'); sh = s.v('shock'); st = .05 * noise1(t * .7, 9) + .42 * math.sin(math.pi * clamp(s.v('turn'))); C = V(0, 1.18, 1.72); R = .92; sc.push(M); sc.group(); W_ = T(*C) @ Rx(-1.12) @ Ry(st * 2); wr = mat('#101116', 7, .45, .07, a=2, b=.01); sc.torus((0, 0, 0), R, .085, wr, rot=W_[:4, :4] @ T(*(-C)) @ T(*C) if False else W_ @ T(0, 0, 0) @ np.eye(4)) if False else sc.add(3, W_, (R, .085), wr, 0, 0, br=R + .1); sc.add(4, W_, (.07, .26, .05), wr, .05, 0, br=.3)
        for a in (0, math.pi, math.pi / 2): d = W_[:3, :3] @ V(math.cos(a), 0, math.sin(a)); sc.cone(C, C + d * R, .06, .05, wr, .05)
        sc.pop(); hs = []
        for q, a in ((-1, math.pi + .62), (1, -.62)):
            p = C + W_[:3, :3] @ V(math.cos(a) * R, 0, math.sin(a) * R); y = nrm(V(-q * .30, .42, .85)); z = nrm(V(q * .42, .78, -.45)); hs.append(M @ chars.frame(y, z, p - y * .42 + nrm(z - y * z.dot(y)) * .17))
        gp = dict(f=[(.75, .95, .6), (.80, 1.0, .6), (.85, 1.0, .6), (.9, 1.05, .6)], th=(.55, .8, .5), sp=.05)
        man(sc, M, 'haydovchi', t, lean=.16 * s.v('dive'), yaw=-.30 * L + .04 * noise1(t * .5, 5), pitch=.05 - .10 * L + .02 * noise1(t * .9, 6), rM=hs[0], lM=hs[1], rpose=gp, lpose=gp, belt=True, gx=-.85 * L + .12 * noise1(t * .8, 7) * (1 - L), gy=.35 * L, brow=.15 + .85 * sh, brow_in=.45 * (1 - sh) + .35 * sh, mouth=max(s.v('mouth') * (.35 + .65 * abs(math.sin(t * 13.))), .30 * sh), squint=-.25 * sh)
    def seat(s, sc, x, z, y=0.):
        sc.group(); sc.tbox((x, 1.15 + y, z), (1.02, 1.55, .28), .24, .88, SEAT, rot=Rx(-.06)); sc.group(); sc.box((x, 3.12 + y, z - .10), (.52, .34, .19), .16, SEAT, rot=Rx(-.04)); 
        for q in (-1, 1): sc.cone((x + q * .22, 2.6 + y, z - .05), (x + q * .22, 3.0 + y, z - .08), .035, .035, STEEL)
    def usta(s, sc, M, hands=True, **k):
        t = s.A; mu = s.v('mouth_u') * (.35 + .65 * abs(math.sin(t * 12.))); e = s.v('eyes'); tr = .012 * math.sin(t * 47)
        man(sc, M, 'usta', t, **{**dict(yaw=.10 * e + .03 * noise1(t * .4, 15), pitch=.24 - .20 * e + .30 * s.v('bow') + .02 * noise1(t * .5, 16), lean=.05 + .20 * s.v('lean') + .22 * s.v('dive'), gx=.25 * e, gy=-.35 + .55 * e - .35 * s.v('bow'), brow=.1, brow_in=.55, mouth=mu, arms=hands), **k})
    def rearseat(s, sc, z):
        sc.group(); sc.box((0, 1.0, z), (3.6, 1.62, .34), .26, SEAT, rot=Rx(-.10)); sc.group(); sc.box((0, 2.52, z - 1.0), (3.6, .10, .9), .05, TRIM)
        for x in (-1.25, 1.5): sc.group(); sc.box((x, 2.86, z - .22), (.55, .30, .20), .16, SEAT)
        for q in (-1, 1): sc.group(); sc.cone((q * 3.35, 2.4, z + .2), (q * 2.75, 4.5, z + .9), .34, .30, TRIM)
    def lights(s, sc, key=1., dim=1.):
        k = s.dk; a, b = sweep(s.T), sweep(s.T, -.30); sc.ambient(tuple(np.array((.050, .062, .105)) * k), tuple(np.array((.026, .024, .030)) * k))
        sc.light((3.6, 4.6, 4.6), '#ffb566', (.16 + 1.25 * a) * k * key, ks=6, ref=4.2, shadow=0); sc.light((-3.4, 3.6, 3.4), '#7f9ff0', .42 * k * key, ref=4, shadow=0); sc.light((.9, .9, 3.0), '#6fd6ff', .22 * k * key, ref=2.2, shadow=0, spec=.4)
        sc.light((-3.6, 3.9, -2.4), '#ffb566', (.04 + .62 * b) * k * dim, ref=2.4, shadow=0); sc.light((2.8, 3.8, -3.2), '#7f9ff0', .30 * k * dim, ref=3., shadow=0); sc.light((-1.2, 4.4, -7.4), '#a9c0ff', .9 * k, ref=2.2, shadow=0)
    def glassfx(s, f, i):
        """soft reflections sliding over the windscreen"""
        a = sweep(s.T, .28); yy = np.linspace(0, 1, 120, dtype=F32)[:, None]; xx = np.linspace(0, 1, 68, dtype=F32)[None]; c = ((s.T + .28) % 2.35) / 2.35 * 2.2 - .55; m = np.exp(-((yy + .35 * xx - c) / .10) ** 2) * .055 * a + np.exp(-((yy + .35 * xx - c - .22) / .035) ** 2) * .035 * a; f += cv2.resize(m, (W, H), interpolation=cv2.INTER_CUBIC)[..., None] * np.array([1., .74, .45], F32)
    def f_front(s, t, i):
        push = s.v('push') + .5 * s.p; j = s.jig(); cam = Cam(V(.25 - .35 * s.p, 3.05, 11.6 - 1.0 * push) + j, V(-.02, 2.32, 0) + j * .6, 36); f = NIGHT.draw(cam, s.T, 1.1, 1., cars=True)
        sc = Scene(); s.lights(sc, dim=.8); s.driver(sc, T(.80, 0, 0)); s.seat(sc, .80, -1.0); s.usta(sc, T(-1.30, -.12, -5.3 + .9 * s.v('lean'))); s.rearseat(sc, -6.6)
        roof = mat('#d9a514', 0, .28, .10); sc.group(); sc.box((0, 4.42, 1.5), (3.6, .16, .55), .14, roof); sc.group(); sc.box((0, 4.40, -3.4), (3.4, .10, 4.6), .08, mat('#2c2e36', 7, .9, a=1, b=.01)); sc.group(); sc.box((0, 4.60, 1.35), (.98, .05, .20), .04, TRIM); sc.group(); sc.box((0, 4.92, 1.35), (.92, .285, .17), .07, mat('#ffffff', 6, emi=1.35, tex='taksi', tm=1, uv=(1 / 1.84, 1 / .57, .5, .5)))
        sc.group(); sc.box((0, .28, 2.75), (4, .42, .75), .22, TRIM); sc.light((0, 5.0, 2.6), '#ffc23a', .35 * s.dk, ref=1.2, shadow=0)
        sc.group(); sc.box((-.35, 4.02, 1.55), (.46, .15, .06), .06, TRIM); sc.cone((-.35, 4.15, 1.5), (-.35, 4.4, 1.4), .05, .05, TRIM)
        o, d = live(sc, cam); over(f, o); s.glassfx(f, i); SNOWT[1].draw(f, cam, s.T, np.array([.62, .68, .82]) * .55, 8, .10, streak=.5); return s.out(f, i)
    def f_driver(s, t, i):
        push = s.v('push') + .5 * s.p; j = s.jig(.8); cam = Cam(V(-.75 + .3 * s.p, 3.35, 7.1 - .9 * push) + j, V(.10, 2.78, 0) + j * .6, 31); f = NIGHT.draw(cam, s.T, 1.5, 1.)
        sc = Scene(); s.lights(sc, 1.05); s.driver(sc, np.eye(4)); s.seat(sc, 0, -1.0); s.usta(sc, T(-2.35, -.05, -4.9)); s.rearseat(sc, -5.9); sc.group(); sc.cone((2.0, 1.2, -1.6), (1.75, 4.6, -1.9), .22, .22, TRIM); sc.group(); sc.box((0, 4.46, -3.0), (3.4, .10, 4.4), .08, mat('#2c2e36', 7, .9, a=1, b=.01))
        o, d = live(sc, cam); far = (d > cam.pos[2] + 2.2) & (d < 1e5); o2 = blur(o, 5); m = blur(far.astype(F32), 2.5)[..., None]; o = o * (1 - m) + o2 * m; over(f, o); s.glassfx(f, i); return s.out(f, i)
    def f_rear(s, t, i):
        push = s.v('push') + .5 * s.p; j = s.jig(.8); cam = Cam(V(1.0 - .35 * s.p, 3.45, 7.4 - .8 * push) + j, V(.05, 2.72, 0) + j * .6, 31); f = NIGHT.draw(cam, s.T, 1.4, 1., cars=True); a = sweep(s.T); k = s.dk
        sc = Scene(); sc.ambient(tuple(np.array((.040, .052, .095)) * k), tuple(np.array((.020, .019, .026)) * k)); sc.light((3.4, 4.6, 3.8), '#ffb566', (.14 + 1.15 * a) * k, ks=6, ref=4, shadow=0); sc.light((-3.6, 3.4, 2.0), '#7f9ff0', .60 * k, ref=3.6, shadow=0); sc.light((1.2, 4.6, -2.6), '#a9c0ff', 1.0 * k, ref=2.4, shadow=0)
        s.usta(sc, T(0, 0, 0), squint=.18); s.rearseat(sc, -1.05); sc.group(); sc.box((0, 4.55, 0), (3.4, .10, 3.4), .08, mat('#2c2e36', 7, .9, a=1, b=.01))
        o, d = live(sc, cam); over(f, o)
        # front seat, out of focus in the foreground
        sc = Scene(); sc.ambient((.02, .026, .05), (.012, .012, .016)); sc.light((-3, 5, 1), '#7f9ff0', .5, ref=4, shadow=0); s.seat(sc, -2.05, 2.9, -.25); c2 = subcam(cam, 4); o, d = trace(sc, c2); over(f, cv2.resize(blur(o, 6), (W, H), interpolation=cv2.INTER_CUBIC).clip(0)); s.glassfx(f, i); return s.out(f, i)
    def reflection(s, w, h):
        """what the mirror shows: the stranger's eyes"""
        c = Cam(V(.55, 3.42, 6.2), V(.02, 3.20, 0), 14.5, w, h); f = NIGHT.draw(c, s.T, 1.2, .8, cars=True); a = sweep(s.T); sc = Scene(); sc.ambient((.04, .05, .09), (.02, .02, .026)); sc.light((3.4, 4.4, 3.8), '#ffb566', .22 + 1.3 * a, ref=4, shadow=0); sc.light((-3.6, 3.4, 2.6), '#7f9ff0', .75, ref=3.6, shadow=0); sc.light((1.2, 4.6, -2.6), '#a9c0ff', 1.0, ref=2.4, shadow=0)
        s.usta(sc, np.eye(4), hands=False); s.rearseat(sc, -1.05); o, d = trace(sc, c); over(f, o); return f[:, ::-1]
    def f_mirror(s, t, i):
        push = s.v('push') + .6 * s.p; j = s.jig(); cam = Cam(V(.25 - .2 * s.p, 3.1, -6.15 + .35 * push) + j, V(0, 2.95, 4) + j * .5, 34); f = s.night(cam, .75, 1.15); a = sweep(s.T); tn = s.v('turn'); f *= .85
        hy = int(cam.proj((0, 0, 400))[1]); yy = np.arange(H - hy, dtype=F32)[:, None] / (H - hy); xx = (np.arange(W, dtype=F32)[None] / W - .5); n_ = cv2.resize(fbm(68, 120, .16, .10, 0, -s.T * 5, 2, 3), (W, H - hy), interpolation=cv2.INTER_CUBIC); rd = sum(w_ * np.exp(-((xx - o_) / (.10 + .75 * yy)) ** 2) for w_, o_ in ((1 - tn, 1.5 * tn), (tn, 1.5 * (tn - 1)))) * np.exp(-((yy - .36) / .24) ** 2) * np.clip(yy * 6, 0, 1) ** 1.5; f[hy:] *= (1 - .75 * smooth(0, 1, 1) * np.clip(yy * 9, 0, 1))[..., None]; f[hy:] += (rd * (.35 + .9 * n_))[..., None] * np.array([1., .86, .62], F32) * .24 + (np.clip(yy * 9, 0, 1) * (.02 + .03 * n_))[..., None] * np.array([.6, .75, 1.2], F32)
        SNOWT[0].draw(f, cam, s.T, np.array([.6, .66, .8]) * .8, 9, .05, streak=.2)
        sc = Scene(); sc.ambient((.05, .06, .10), (.03, .028, .034)); sc.light((-3, 4.5, -2), '#ffb566', .25 + .9 * a, ref=3.5, shadow=0); sc.light((3, 3, -2), '#7f9ff0', .5, ref=3.5, shadow=0)
        M = T(0, 3.75, .9) @ Rx(.05 + .01 * noise1(s.T * 3, 5)) @ Ry(.05); hw, hh = .98, .42; sc.push(M); sc.group(); sc.box((0, 0, .06), (hw + .07, hh + .07, .10), .16, mat('#17181e', 0, .35, .08)); sc.group(); sc.cone((0, .3, .15), (0, 1.3, .7), .09, .11, TRIM); sc.pop()
        sc.group(); sc.box((0, 5.75, 1.2), (6, .55, 1.6), .20, mat('#2c2e36', 7, .9, a=1, b=.01)); sc.group(); sc.box((0, 1.15, 2.4), (6, .62, 1.3), .30, TRIM); sc.light((.75, 2.0, .9), '#5fd0ff', .5, ref=1., shadow=0)
        for q in (-1, 1): sc.group(); sc.cone((q * 3.1, 1.0, 2.6), (q * 2.35, 5.4, 1.0), .22, .22, TRIM)
        # taxi meter glow + wheel rim, dark in the foreground
        sc.group(); sc.add(3, T(.85, 1.15, .4) @ Rx(-1.12), (1.0, .10), mat('#0d0e12', 0, .4, .07), 0, 0, br=1.2)
        o, d = live(sc, cam); over(f, o); mw, mh = 1000, int(1000 * hh / hw); r = s.reflection(int(mw * .8), int(mh * .8)); r = cv2.resize(r, (mw, mh), interpolation=cv2.INTER_CUBIC).clip(0)
        if 'mm' not in _BG: sf, c = canvas(mw, mh); box(c, 4, 4, mw - 8, mh - 8, 70, '#ffffff'); _BG['mm'] = surf2arr(sf)[..., 3]
        o3 = (M @ V(0, 0, -.055, 1))[:3]; ux, uy = M[:3, 0], M[:3, 1]; im = wplane(np.dstack([r, _BG['mm']]).astype(F32), H_plane(cam, o3 + ux * hw + uy * hh, -ux, -uy) @ np.diag([2 * hw / mw, 2 * hh / mh, 1.]), border=cv2.BORDER_CONSTANT, interp=cv2.INTER_AREA); al = im[..., 3:]; f *= 1 - al; f += im[..., :3] * al * 1.05 + al * .006
        return s.out(f, i, vig=.55)
    def f_lap(s, t, i):
        push = s.v('push') + .6 * s.p; j = s.jig(.8); cam = Cam(V(1.0 - .5 * s.p, 4.1, 7.0 - .7 * push) + j, V(.10, .30, .80) + j * .6, 31); cam = Cam(V(-1.5 + .5 * s.p, 4.0, 6.6 - .6 * push) + j, V(-.78, .92, .75) + j * .6, 27) if s.shot.get('cuff') else Cam(V(.35 - .5 * s.p, 5.3, 5.2 - .8 * push) + j, V(-.10, 1.05, 1.15) + j * .6, 27) if s.shot.get('hands') else cam; f = np.zeros((H, W, 3), F32); f[:] = lin('#0a0d16').astype(F32); a = sweep(s.T) if s.v('lamp') < 0 else s.v('lamp'); k = s.dk; T0 = s.A
        sc = Scene(); sc.ambient((.05, .06, .105), (.025, .024, .03)); sc.light((3.2, 5.0, 3.6), '#ffd2a0' if s.shot.get('soot') else '#ffb566', .22 + (1.9 if s.shot.get('soot') else 1.15) * a, ks=7, ref=4.2); sc.light((-3.6, 4.2, 2.6), '#7f9ff0', .75, ref=4, shadow=0)
        tr = lambda n: .020 * math.sin(T0 * 41 + n * 2) + .014 * math.sin(T0 * 57 + n); B = T(0, .62, 1.32) @ Rx(.10); hs = []
        for q in (-1, 1): hs.append(chars.frame(nrm(V(-q * .60, -.30, .62)), nrm(V(q * .10, .90, .42)), V(q * .72 - .12 + tr(q), 1.42 + tr(q + 3), 1.10 + .5 * tr(q + 5))))
        s.usta(sc, np.eye(4), lean=.02, rM=hs[0], lM=hs[1], rpose='flat', lpose='flat'); tr_ = mat('#23262f', 7, .85, .02, a=1, b=.09, sheen=.2)
        for q in (-1, 1): sc.group(); sc.cone((q * .45, -.10, .1), (q * .72, -.02, 2.35), .50, .42, tr_); sc.cone((q * .72, -.02, 2.35), (q * .74, -2.6, 2.6), .42, .30, tr_, .1)
        bag(sc, B); brush(sc, (B @ V(.76, .10, .14, 1))[:3], (B @ V(1.00, .95, .34, 1))[:3]); s.rearseat(sc, -1.05); sc.group(); sc.box((0, -.62, .9), (3.6, .40, 1.7), .25, SEAT)
        o, d = live(sc, cam); over(f, o); return s.out(f, i, exposure=1.55)
    def f_key(s, t, i):
        """match cut: his key / the driver's key, same framing. shot['who']: usta | haydovchi"""
        who = s.shot.get('who', 'usta'); drv = who == 'haydovchi'; push = s.v('push') + .6 * s.p; T0 = s.T; j = s.jig(.35); cam = Cam(V(.30 - .3 * s.p, .15, 6.2 - .7 * push) + j, V(.0, -.10, 0) + j * .6, 30); f = NIGHT.draw(Cam((0, 3, 0), (3.2 if drv else -3.2, 2.7, -2.2), 34), s.T, 1.0, .85); a = sweep(s.T); f = f * .9
        bs = Scene(); s.lights(bs, .8, .9); bm = T(-.35 if drv else .30, -2.05, -4.2) @ Ry(.10 if drv else -.10)   # he himself, out of focus behind the key
        if drv: s.driver(bs, bm)
        else: s.usta(bs, bm)
        c2 = subcam(cam, 4); bo, _ = trace(bs, c2); over(f, cv2.resize(blur(bo, 5), (W, H), interpolation=cv2.INTER_CUBIC).clip(0) * .8)
        sc = Scene(); sc.ambient((.07, .08, .13), (.035, .032, .04)); sc.light((2.6, 3.2, 4.2), '#ffbe78', .55 + 1.0 * a, ks=8, ref=4.4); sc.light((-3.0, 1.0, 3.0), '#7f9ff0', .8, ref=3.4, shadow=0); sc.light((-1.0, 3.2, -2.0), '#ffd9a0', 1.2, ref=2.6, shadow=0)
        rs = s.v('rise'); sh = 1 if drv else 1.6; M = T(.10 + .012 * sh * math.sin(T0 * 43), -.55 - 3.4 * (1 - rs) + .012 * sh * math.sin(T0 * 37), 0) @ Rz(-.10 + .10 * (1 - rs)) @ Ry(.30)
        ps = dict(f=[(.62, 1.05, .55), (1.05, 1.25, .7), (1.2, 1.3, .75), (1.3, 1.35, .8)], th=(.30, 1.05, .25), sp=.02); sk = vary(SKIN_Y if drv else WX, tex=None); J = LEATHER if drv else WORK
        sk = sk if drv else soot(M[:3, 3]); HM = M @ Rz(.62) @ Ry(-1.9); it, tt = hand(Scene(), HM, -1, ps, sk, size=1.75); HM = T(*(V(-.16, -.14, 0) + M[:3, 3] - (HM @ np.append((it + tt) / 2, 1))[:3])) @ HM; hand(sc, HM, -1, ps, sk, old=not drv, nail=drv, size=1.75); g = (HM @ np.append((it + tt) / 2, 1))[:3]
        ax = -HM[:3, 1]; o0 = HM[:3, 3]; sc.group(); sc.cone(o0, o0 + ax * .7, .27, .30, sk); sc.group(); sc.torus(o0 + ax * .55, .42, .14, J, rot=chars.frame(ax, (0, 0, 1), V(0, 0, 0))); sc.cone(o0 + ax * .65, o0 + ax * 6, .52, .95, J)
        KM = T(*g) @ Rz(math.pi - .12 + .04 * math.sin(T0 * 2.2)) @ Ry(.35 + .25 * math.sin(T0 * 1.3)) @ Sc(1.38) @ T(0, -.30, 0); key(sc, KM)
        if drv:   # taxi tag hanging from the bow
            b0 = (KM @ V(0, .28, 0, 1))[:3]; q = V(.44, -.04, .74) + g; sw = .10 * math.sin(T0 * 3.1); e = q + V(sw, -.40, 0); sc.group(); sc.chain([(KM @ V(-.16, .22, .02, 1))[:3], g + V(.40, .10, .46), q], [.028] * 3, STEEL); sc.group(); sc.torus(q, .09, .022, STEEL, rot=Rx(math.pi / 2)); sc.push(T(*e) @ Rz(sw) @ Sc(.74)); sc.group(); sc.cyl((0, 0, 0), .05, .42, .03, mat('#e9b413', 0, .35, .06), rot=Rx(math.pi / 2)); sc.group()
            for i_ in range(4):
                for j_ in range(2): sc.box((-.225 + .15 * i_, .075 - .15 * j_, .055), (.070, .070, .010), .005, mat('#14161c' if (i_ + j_) % 2 else '#f4e7b8', 0, .4))
            sc.pop()
        o, d = live(sc, cam); over(f, o)
        # glint
        u = (t - s.shot.get('glint', .9)) / .5
        if 0 < u < 1: x, y, z = cam.proj(g + V(.05, .75, .1)); q = math.sin(math.pi * u); glow_disc(f, x, y, 120, np.array([1., .85, .55]) * .38 * q)
        return s.out(f, i, bloom=.5, thr=.9)
    def f_photo(s, t, i):
        """a child's drawing of the family, clipped to the dashboard"""
        _rasm(); push = s.v('push') + .6 * s.p; j = s.jig(.5); cam = Cam(V(.55 - .5 * s.p, 1.0, 8.6 - .8 * push) + j, V(0, .12, 0) + j * .6, 32); f = NIGHT.draw(Cam((0, 3, 0), (.3, 2.75, 3), 34), s.T, 1.5, .9); a = sweep(s.T)
        sc = Scene(); sc.ambient((.07, .08, .13), (.035, .032, .04)); sc.light((2.6, 3.6, 4.4), '#ffbe78', .55 + 1.1 * a, ks=8, ref=4.6); sc.light((-3.0, 2.0, 3.4), '#7f9ff0', .7, ref=3.8, shadow=0); sc.light((-1.5, -.9, 1.6), '#6fd6ff', .35, ref=1.2, shadow=0)
        w = .025 * math.sin(s.T * 2.1) + .012 * noise1(s.T * 5, 4); M = T(0, .52, 0) @ Rx(-.16 + w) @ Rz(.045); sc.push(M); sc.group(); sc.box((0, 0, 0), (1.22, .92, .012), .01, mat('#ffffff', 0, .9, .02, tex='rasm', tm=1, uv=(1 / 2.44, 1 / 1.84, .5, .5))); sc.group(); sc.box((.05, .93, .03), (.13, .10, .06), .03, STEEL); sc.pop()
        sc.group(); sc.box((0, -1.35, .25), (4.5, .75, 1.1), .28, TRIM); sc.group(); sc.box((0, -1.02, 1.36), (1.5, .10, .02), .02, mat('#2a2d36', 0, .4, .1))
        o, d = live(sc, cam); over(f, o); return s.out(f, i, exposure=1.2)
    def f_duo(s, t, i):
        """he leans forward to the driver's ear (track near 0..1)"""
        push = s.v('push') + .5 * s.p; n = s.v('near'); j = s.jig(.8); cam = Cam(V(-.95 + .3 * s.p, 3.25, 8.3 - .6 * push) + j, V(-.55, 2.45, 0) + j * .6, 38); f = NIGHT.draw(cam, s.T, 1.5, 1.)
        sc = Scene(); s.lights(sc, 1.05); s.driver(sc, T(.30, 0, 0)); s.seat(sc, .30, -1.0); sc.light((-2.6, 3.6, 1.6), '#ffc58a', .10 + .9 * n * (.35 + .65 * sweep(s.T)), ref=2.6, shadow=0)
        s.usta(sc, T(-1.62, .12, -4.4 + 2.2 * n), lean=.05 + .30 * n, hands=False, yaw=.34 * n, pitch=.10 - .32 * n, gx=.75 * n, gy=.10 + .25 * n); s.rearseat(sc, -5.9); sc.group(); sc.box((0, 4.46, -3.0), (3.6, .10, 4.4), .08, mat('#2c2e36', 7, .9, a=1, b=.01))
        o, d = live(sc, cam); over(f, o); s.glassfx(f, i); return s.out(f, i)
def _rasm():
    if 'rasm' in TEX.names: return
    r = np.random.default_rng(4); sf, c = canvas(980, 740, '#f6efdf'); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    def ln(p, col, w=9, close=False, fill=None):
        q = []
        for a, b in zip(p, p[1:] + (p[:1] if close else [])): n = max(2, int(math.dist(a, b) / 22)); q += [(a[0] + (b[0] - a[0]) * k / n + r.normal() * 1.6, a[1] + (b[1] - a[1]) * k / n + r.normal() * 1.6) for k in range(n)]
        if not close: q.append(p[-1])
        if fill:   # crayon hatching
            c.save(); c.new_path(); [c.line_to(*z) for z in q]; c.close_path(); c.clip(); xs = [z[0] for z in q]; ys = [z[1] for z in q]; c.set_source_rgba(*hexa(fill, .75)); c.set_line_width(9); h = max(ys) - min(ys)
            for x in np.arange(min(xs) - h, max(xs), 11): c.move_to(x + r.normal() * 2, max(ys)); c.line_to(x + h + r.normal() * 2, min(ys)); c.stroke()
            c.restore()
        c.new_path(); [c.line_to(*z) for z in q]; c.close_path() if close else None; c.set_source_rgba(*hexa(col)); c.set_line_width(w); c.stroke()
    circ = lambda x, y, R: [(x + R * math.cos(k / 22 * 6.283), y + R * math.sin(k / 22 * 6.283)) for k in range(22)]
    ln([(30, 640), (950, 632)], '#4a9a4a', 14)
    ln([(90, 330), (400, 330), (400, 636), (90, 636)], '#7a4a2a', 9, True, '#f2c97a'); ln([(60, 335), (245, 170), (430, 335)], '#a8322a', 11, True, '#d9583f'); ln([(205, 636), (205, 480), (290, 480), (290, 636)], '#5a3a20', 8, True, '#8a5a34'); ln([(115, 385), (185, 385), (185, 450), (115, 450)], '#3a5aa0', 7, True, '#ffe36a'); ln([(310, 385), (380, 385), (380, 450), (310, 450)], '#3a5aa0', 7, True, '#ffe36a')
    ln(circ(850, 120, 52), '#f0a81e', 9, True, '#ffd23a'); [ln([(850 + 68 * math.cos(k * .785), 120 + 68 * math.sin(k * .785)), (850 + 98 * math.cos(k * .785), 120 + 98 * math.sin(k * .785))], '#f0a81e', 8) for k in range(8)]
    def man_(x, h, col, hair, skirt, long=False):
        y = 632; R = h * .15; hy = y - h + R; ln(circ(x, hy, R), '#5a3a28', 7, True, '#f7cfa6'); b = hy + R; w = h * .17; ln([(x - w * .5, b), (x + w * .5, b), (x + w * (1.35 if skirt else .7), y - h * .22), (x - w * (1.35 if skirt else .7), y - h * .22)], col, 8, True, col)
        for q in (-1, 1): ln([(x + q * w * .4, y - h * .22), (x + q * w * .45, y)], '#3a3a4a', 8); ln([(x + q * w * .5, b + h * .07), (x + q * w * 1.7, b + h * .20)], '#c98f62', 8); ln(circ(x + q * R * .36, hy - R * .1, 2.5), '#1a1a22', 5, True)
        ln([(x - R * .45, hy + R * .35), (x - R * .1, hy + R * .58), (x + R * .15, hy + R * .58), (x + R * .45, hy + R * .32)], '#c0392b', 6); ln([(x + R * 1.02 * math.cos(a), hy + R * 1.02 * math.sin(a)) for a in np.linspace(3.3, 6.12, 12)], hair, 15)
        if long: [ln([(x + q * R * .98, hy - R * .1), (x + q * R * 1.2, hy + R * 1.5)], hair, 13) for q in (-1, 1)]
    man_(520, 300, '#4a7ac0', '#20160f', False); man_(655, 280, '#d0477a', '#2a1a12', True, True); man_(780, 185, '#3a9a5a', '#20160f', False); man_(885, 155, '#e08a2a', '#2a1a12', True, True)
    TEX.add('rasm', surf2arr(sf))
sets.SETS['T'] = SetT

# =============== serial marks: "1/5" in the corner, "Davomi ertaga" over the end animation ===============
def draw_part(img, sc, t):
    p = sc.get('part')
    if not p: return
    key_ = 'part' + p
    if key_ not in _BG: sf, c = canvas(W, 100); box(c, 90, 12, 124, 72, 36, '#000000', .45); ctext(c, p, 152, 65, 46, '#ffd77a'); _BG[key_] = surf2arr(sf, False)
    a = _BG[key_]; r = img[200:300]; r *= 1 - a[..., 3:]; r += a[..., :3] * a[..., 3:]
