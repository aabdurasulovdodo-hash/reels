"""Added 2026-12-28 for MANZIL part 5. Set H frames: turnkey (the usta's key in the lock) | opendoor | window | grip (a small hand holds the father's finger) | face (`who` haydovchi | usta, outside; `doc` 1 = medic's shoulder in front) | kid | family. H yard: "opened": 1 = door and windows open, "view": "up" = chimney and snow; tracks amb (ambulance light), dawn (morning, smoke rises). H stove: track fire. T: "dash" (driver's key left in the car)."""
from sets6 import *
import sets, sets4, sets6, chars
from sets6 import SetH
WOOL_R, WOOL_B, SCARF = mat('#8e3038', 7, .92, .02, a=1.5, b=.07, sheen=.40), mat('#c9b28a', 7, .92, .02, a=1.5, b=.07, sheen=.40), mat('#a8446a', 7, .85, .02, a=1.6, b=.05, sheen=.35)
WARM = mat('#ffc163', 6, .5, emi=1.6)
def pulse(s): t = s.T; return max(0, math.sin(t * 5.2)) ** 2, max(0, -math.sin(t * 5.2)) ** 2   # slow, soft red / blue
def amb_light(s, sc, pos, k=1., ref=8.):
    a = s.v('amb')
    if a > .01: r, b = pulse(s); sc.light(pos, '#ff4a3a', 1.1 * a * k * r, ref=ref, shadow=0); sc.light(pos, '#4a7dff', 1.3 * a * k * b, ref=ref, shadow=0)
def extra7(s, x, what, *a):
    op, dw = s.shot.get('opened'), s.v('dawn')
    if what == 'cam':
        if s.shot.get('view') == 'up': pu = s.v('push') + .5 * s.p; return Cam(V(-2.2 + .6 * s.p, 1.4, 15.5) + a[0], V(.75, 5.6 + .35 * pu, 0) + a[0] * .6, 36)
        return x
    if what == 'sky':
        if dw > 0: y = np.linspace(0, 1, H, dtype=F32)[:, None, None]; d = lin('#4a5f94').astype(F32) * .55 * (1 - y) + lin('#f0a37a').astype(F32) * .62 * np.exp(-((y - .66) / .24) ** 2); return x * (1 - dw) + d * dw
        return x
    if what == 'light':
        if op: x.light((-.55, 1.5, 1.6), '#ffb050', .95, ref=2.2, shadow=0); x.light((-2.5, 2.0, 1.6), '#ffb050', .45, ref=1.8, shadow=0)
        if dw > 0: x.light((12, 7, 12), '#ffb68a', .95 * dw, ks=6, ref=17); x.light((-6, 12, 8), '#a9b8e8', .45 * dw, ref=14, shadow=0)
        amb_light(s, x, (-7, 2.6, 9), 1.2, 9)
    if what == 'door':
        x.group(); x.box((-.55, 1.36, .07), (.66, 1.30, .03), .01, vary(WARM, emi=1.25)); x.group(); x.box((-1.20, 1.36, .62), (.05, 1.30, .60), .03, WOOD, rot=Ry(-.18))
        for q in (-1, 1):
            x.group(); x.push(T(1.75 + q * .74, 2.05, .12) @ Ry(q * -1.15)); [x.box((-q * .35 + dx, dy, 0), hb, .015, FRAME_) for dx, dy, hb in ((-.33, 0, (.04, .78, .03)), (.33, 0, (.04, .78, .03)), (0, .74, (.35, .04, .03)), (0, -.74, (.35, .04, .03)))]; x.pop()
            x.group(); x.push(T(-2.55 + q * .68, 2.05, .12) @ Ry(q * -1.15)); [x.box((-q * .32 + dx, dy, 0), hb, .015, FRAME_) for dx, dy, hb in ((-.30, 0, (.04, .78, .03)), (.30, 0, (.04, .78, .03)), (0, .74, (.32, .04, .03)), (0, -.74, (.32, .04, .03)))]; x.pop()
        x.group(); x.box((-2.55, 2.05, .10), (.62, .76, .02), .01, vary(WARM, emi=.8))
    if what == 'post':
        if dw > .05:   # the chimney breathes again
            cam = a[0]; x0, y0, z0 = cam.proj((1.75, 7.2, -2.0)); u = cam.F / z0; m = np.zeros((H // 8, W // 8), F32); yy, xx = np.mgrid[0:H // 8, 0:W // 8].astype(F32) * 8
            for k in range(16): q = ((s.T * .11 + k / 16) % 1); px = x0 + u * (1.9 * q ** 1.3 + .25 * noise1(q * 4 + k, k)); py = y0 - u * 4.6 * q; r = u * (.28 + 1.0 * q); m += np.exp(-((xx - px) ** 2 + (yy - py) ** 2) / (r * r)) * min(1, q * 8) * (1 - q) ** 1.2 * .42
            m = cv2.resize(np.clip(m, 0, .8), (W, H), interpolation=cv2.INTER_CUBIC).clip(0, 1)[..., None] * dw; x *= 1 - m; x += m * np.array([.62, .55, .56], F32)
        if s.v('amb') > .01: r, b = pulse(s); X, Y, z = a[0].proj((-4.6, 1.0, 9)); glow_disc(x, X, Y, 620, (np.array([1., .16, .10]) * r + np.array([.16, .32, 1.]) * b) * .20 * s.v('amb'))
    return x
sets6.extra7 = extra7

# =============== people outside ===============
def child_cap(col, hair_long):
    def f(s):
        h = vary(chars.BLACK_HAIR, a=11, b=.03, col='#2a1a12'); sk = vary(chars.SKIN_Y, tex=None, col='#e0a78c'); s.group(); s.ell((0, -.34, .14), (.68, .47, .56), sk); k = mat(col, 8, .9, .02, a=9, b=.022, sheen=.35); s.group(); s.ell((0, .22, -.14), (.90, .92, .90), h); s.ell((0, -.10, .92), (.80, .84, .74), vary(h, a=0), .05, 1); s.box((0, -1.0, .2), (2, .75, 2), .02, vary(h, a=0), .05, 1); s.group(); s.ell((-.22, .66, .70), (.38, .12, .16), h, .1)
        if hair_long:
            for q in (-1, 1): s.group(); s.chain([V(q * .84, .30, .10), V(q * .86, -.30, .24), V(q * .78, -.82, .40)], [.10, .115, .045], h, .06)
        s.push(T(0, .20, 0) @ Rx(-.16)); s.group(); s.ell((0, .42, -.10), (.97, .88, .98), k); s.box((0, -.18, 0), (2, .55, 2), .02, vary(k, a=0), .02, 1); s.group(); s.torus((0, .40, -.09), .92, .13, vary(k, a=12, b=.018, col='#f3e6d0'), 0, scale=(1, 1.2, 1.02)); s.group(); s.ball((0, 1.42, -.12), .24, mat('#f3e6d0', 7, .95, .01, a=5, b=.10, sheen=.4)); s.pop()
    return f
def scarf_cap(s):
    s.group(); s.ell((0, .16, -.10), (1.07, 1.08, 1.02), SCARF); s.ell((0, -.62, .02), (.80, .52, .74), SCARF, .25); s.ell((0, -.03, .92), (.72, .80, .72), SCARF, .08, 1); s.group(); s.torus((0, -.03, .50), .755, .06, vary(SCARF, col='#c4688c'), .02, rot=Rx(math.pi / 2 - .04), scale=(.96, 1, 1.08))
def wrapped(s, M, who, t, blanket, yaw=0., pitch=0., tilt=0., size=.62, **face):
    """awake, sitting in a blanket. who: ona | ogil | qiz"""
    s.push(M); br = .012 * math.sin(t * 2.1); w = size / .62; s.group(); s.cone((0, -2.2 * w, 0), (0, .55 * w, 0), 1.20 * w, .74 * w, blanket, 0, flat=(1.05, .86)); s.ell((0, .74 * w + br, -.04), (.90 * w, .42 * w, .60 * w), blanket, .3); s.group(); s.torus((0, 1.12 * w, .0), .46 * w, .17 * w, blanket, 0, rot=Rx(.28), scale=(1.1, 1.1, .95))
    s.group(); s.chain([V(.42 * w, 1.05 * w, .40 * w), V(.10 * w, .45 * w, .74 * w), V(-.22 * w, -.5 * w, .92 * w), V(-.40 * w, -1.9 * w, 1.06 * w)], [.11 * w, .13 * w, .12 * w, .10 * w], vary(blanket, b=.04), .04)
    s.push(T(0, (1.80 if who == 'ona' else 1.66) * w + br, .10) @ Ry(yaw) @ Rx(pitch) @ Rz(tilt) @ Sc(size)); keep = chars.cap, chars.SKIN_Y, chars.BLACK_HAIR; ph = (t + dict(ona=.4, ogil=1.9, qiz=2.6)[who]) % 3.4; face.setdefault('blink', max(0, 1 - abs(ph - .1) / .1) if ph < .2 else 0)
    try: chars.cap = scarf_cap if who == 'ona' else child_cap('#3a8a58', 0) if who == 'ogil' else child_cap('#d9772a', 1); chars.SKIN_Y = vary(keep[1], col='#dfae93'); chars.BLACK_HAIR = vary(keep[2], col='#4a3223'); chars.BROW = .8 if who == 'ona' else .62; head(s, np.eye(4), 'yigit', **face)
    finally: chars.cap, chars.SKIN_Y, chars.BLACK_HAIR = keep; chars.BROW = 1.
    s.pop(); s.pop()
def backdrop(s, cam, i, dx=0., k=1.):
    """the house far behind, out of focus"""
    f = s.sky(.62); c2 = subcam(cam, 4); sc = Scene(); sc.ambient((.050, .066, .13), (.035, .04, .06)); sc.light((-9, 15, 6), '#8fa9f0', .50, ref=17, shadow=0); sc.light((dx + 2.6, 2.6, -10), '#ffb050', 1.0, ref=3.2, shadow=0)
    sc.group(); sc.box((0, -2.2, -6), (40, .5, 22), .05, SNOW); sc.group(); sc.box((dx, 2.0, -15), (7.5, 4.0, 2.5), .06, PLAST); sc.group(); sc.box((dx, 7.0, -14.4), (8.4, 1.5, 2.6), .2, SNOW, rot=Rx(.35))
    sc.group(); sc.box((dx + 2.6, 2.9, -12.4), (1.3, 1.5, .1), .02, vary(WARM, emi=1.9)); sc.group(); sc.box((dx - 2.4, 1.2, -12.4), (1.1, 2.6, .1), .02, vary(WARM, emi=1.2)); amb_light(s, sc, (-7, 3, -8), 1.4, 7)
    o, _ = trace(sc, c2); f4 = cv2.resize(f, (c2.w, c2.h), interpolation=cv2.INTER_AREA); over(f4, o); return cv2.resize(cv2.GaussianBlur(f4, (0, 0), 6.5), (W, H), interpolation=cv2.INTER_CUBIC).clip(0) * k
def outlights(s, sc, side=1, warm=.55):
    sc.ambient((.075, .092, .155), (.05, .05, .062)); sc.light((side * 3.8, 4.8, 4.8), '#ffc894', warm + .45, ks=6, ref=5, shadow=0); sc.light((-side * 4.2, 4.2, 3.2), '#86a4f5', .62, ref=4.4, shadow=0); sc.light((-side * 1.0, 5.0, -3.0), '#ffbe78', 1.0, ref=2.8, shadow=0); amb_light(s, sc, (-side * 4.5, 3.0, 3.0), .55, 4.5)
def snowfall(s, f, cam, k=1.): SNOWH[1].draw(f, cam, s.T, np.array([.7, .78, .95]) * .7 * k, 7, .06); SNOWH[0].draw(f, cam, s.T, np.array([.7, .78, .95]) * .45 * k, 7, .10)
def f_face(s, t, i):
    who = s.shot.get('who', 'haydovchi'); drv = who == 'haydovchi'; sd = 1 if drv else -1; v = s.v; pu = v('push') + .5 * s.p; j = s.jig(.5); T0 = s.T; sets4.SOOTY = 1
    cam = Cam(V(sd * (.95 - .35 * s.p), 3.30, 7.5 - .9 * pu) + j, V(sd * .05, 2.70, 0) + j * .6, 31); f = backdrop(s, cam, i, -2.0 * sd); sc = Scene(); outlights(s, sc, sd); sp = lambda n, w: v(n) * (.35 + .65 * abs(math.sin(T0 * w)))
    man(sc, np.eye(4), who, T0, yaw=v('turn') + .03 * noise1(T0 * .5, 5), pitch=.04 + .30 * v('bow') + .02 * noise1(T0 * .8, 6), lean=.05 + .06 * v('bow'), gx=v('gx') + .08 * noise1(T0 * .8, 7), gy=v('gy') - .35 * v('bow'), brow=v('brow'), brow_in=v('sad'), smile=v('smile'), mouth=sp('talk', 13. if drv else 12.), squint=v('squint'), **({'blink': 1.} if v('shut') > .5 else {}))
    o, d = live(sc, cam); over(f, o)
    if s.shot.get('doc'):   # a medic in the foreground, out of focus: blue uniform, reflective stripe
        w = Scene(); w.ambient((.07, .09, .15), (.03, .03, .04)); w.light((-3, 5, 4), '#9db4ff', .9, ref=4, shadow=0); w.light((3.5, 4, 2), '#ffc894', .7, ref=4, shadow=0); U_ = mat('#2456a0', 7, .8, .03, a=1, b=.05); x = -.50 + .05 * math.sin(T0 * 1.3)
        w.group(); w.ell((x, 1.25, 3.3), (.98, .55, .6), U_); w.cone((x, -1.2, 3.3), (x, 1.2, 3.3), 1.0, .85, U_, .2); w.group(); w.torus((x, .62, 3.3), .98, .09, mat('#e6ecf0', 6, .4, emi=.55), scale=(1, 1.4, .72)); w.group(); w.cone((x, 1.4, 3.3), (x, 2.0, 3.3), .28, .28, vary(SKIN_Y, tex=None)); w.group(); w.ell((x, 2.42, 3.25), (.62, .72, .66), vary(chars.BLACK_HAIR, a=8)); w.ell((x, 2.72, 3.25), (.67, .50, .70), U_); c2 = subcam(cam, 4); o2, _ = trace(w, c2); over(f, cv2.resize(blur(o2, 5), (W, H), interpolation=cv2.INTER_CUBIC).clip(0))
    snowfall(s, f, cam); return s.out(f, i, exposure=1.22, bloom=.42)
def _hold(q, at, y=(0, -.35, .9), z=(0, .75, .6)): return chars.frame(nrm(V(*y)), nrm(V(*z)), V(*at))
def f_kid(s, t, i):
    """the little one, awake, in the father's arms"""
    v = s.v; pu = v('push') + .5 * s.p; j = s.jig(.4); T0 = s.T; cam = Cam(V(.75 - .3 * s.p, 2.0, 8.1 - .9 * pu) + j, V(.10, 1.72, .5) + j * .6, 31); f = backdrop(s, cam, i, -2.2); sc = Scene(); outlights(s, sc, 1, .7); sh = .010 * math.sin(T0 * 38) * v('shiver')
    man(sc, T(.55, -.35, -1.15), 'haydovchi', T0, yaw=-.12, pitch=.34, lean=.10, brow=.35, brow_in=.75, smile=.25 + .4 * v('smile'), gy=-.35, gx=-.2, arms=False)
    wrapped(sc, T(-.02 + sh, .10, .75), 'qiz', T0, WOOL_R, yaw=.10 * noise1(T0 * .5, 3) + v('turn'), pitch=-.10 + v('bow') * .2, tilt=.07, size=.74, brow=.35 + v('brow'), brow_in=.25, smile=v('smile'), mouth=v('talk') * (.4 + .6 * abs(math.sin(T0 * 11))), gx=v('gx') + .08 * noise1(T0 * .9, 8), gy=v('gy'), **({'blink': v('shut')} if v('shut') > .02 else {}))
    for q in (-1, 1): p = V(q * .60 + .02, .30, 1.62); hand(sc, chars.frame(nrm(V(-q * .85, .22, .30)), nrm(V(q * .30, .10, .95)), p + V(q * .30, -.10, -.12)), q, 'flat', vary(SKIN_Y, tex=None), size=.88); e = p + V(q * .30, -.10, -.12); sc.group(); sc.torus(e + V(q * .16, -.06, -.06), .17, .08, vary(LEATHER, col='#3a1f10'), rot=chars.frame(nrm(V(q, -.3, -.3)), (0, 0, 1), V(0, 0, 0))); sc.cone(e + V(q * .16, -.06, -.06), V(q * 1.75, -.35, .1), .22, .36, LEATHER)
    o, d = live(sc, cam); over(f, o); snowfall(s, f, cam); return s.out(f, i, exposure=1.25)
def f_family(s, t, i):
    """all four, awake, in blankets"""
    v = s.v; pu = v('push') + .5 * s.p; j = s.jig(.4); T0 = s.T; cam = Cam(V(.5 - .5 * s.p, 2.6, 12.2 - 1.2 * pu) + j, V(0, 1.32, 0) + j * .6, 32); f = backdrop(s, cam, i, -1.2); sc = Scene(); outlights(s, sc, 1, .7); m = v('smile')
    man(sc, T(.95, .05, -.75), 'haydovchi', T0, yaw=-.38, pitch=.16, lean=.06, brow=.4, brow_in=.6, smile=.25 * m, gx=-.3, gy=-.2, rM=None, arms=False)
    wrapped(sc, T(-1.02, .98, -.70), 'ona', T0, WOOL_B, yaw=.34, pitch=.14, size=.78, brow=.3, brow_in=.45, smile=.24 * m, gx=.35, gy=-.2)
    wrapped(sc, T(-.62, -.55, .95), 'ogil', T0, WOOL_B, yaw=.14 + .05 * noise1(T0 * .5, 2), pitch=-.04, size=.64, brow=.2, brow_in=.2, smile=.25 * m, gx=.2, gy=.1); wrapped(sc, T(.78, -.72, 1.10), 'qiz', T0, WOOL_R, yaw=-.12 + .05 * noise1(T0 * .4, 5), pitch=-.10, tilt=-.05, size=.60, brow=.3, brow_in=.1, smile=.25 * m, gx=-.1, gy=.2)
    sc.group(); sc.cone((1.95, 1.62, -.70), (2.10, .75, .35), .38, .30, LEATHER); sc.cone((2.10, .75, .35), (1.55, .35, 1.32), .30, .22, LEATHER, .1); hand(sc, chars.frame(nrm(V(-.85, -.10, .45)), nrm(V(.30, .35, .88)), V(1.50, .30, 1.45)), 1, 'flat', vary(SKIN_Y, tex=None), size=.80)
    sc.group(); sc.box((0, -2.6, 1), (12, .5, 8), .1, SNOW); o, d = live(sc, cam); over(f, o); snowfall(s, f, cam, 1.1); return s.out(f, i, exposure=1.25)

# =============== close-ups ===============
def f_grip(s, t, i):
    """a small hand closes around the father's finger (track put 0..1)"""
    pu = s.v('push') + .5 * s.p; j = s.jig(.35); T0 = s.T; g = s.v('put'); cam = Cam(V(.5 - .4 * s.p, 2.6, 5.4 - .6 * pu) + j, V(.0, .05, 0) + j * .6, 32); f = backdrop(s, Cam(V(0, 3, 9), V(0, 2.4, 0), 34), i, -1.5, .7); sc = Scene(); outlights(s, sc, 1, .8)
    sc.group(); sc.box((0, -1.25, 0), (6, .7, 6), .3, WOOL_R); sc.ell((-1.6, -.75, -1.2), (2.6, .42, .8), WOOL_R, .3, rot=Ry(.4)); sc.ell((1.8, -.72, .4), (2.4, .40, .6), WOOL_R, .3, rot=Ry(-.5)); sc.ell((.4, -.8, -2.4), (3.4, .7, .7), WOOL_R, .3, rot=Ry(-.15))
    B = chars.frame(nrm(V(1, .10, .10)), nrm(V(-.05, .95, .30)), V(-1.45, -.10, .22)); ps = dict(f=[(.06, .14, .10), (.75, .9, .6), (.95, 1.1, .7), (1.05, 1.2, .8)], th=(.75, .55, .3), sp=.05); hand(sc, B, -1, ps, vary(SKIN_Y, tex=None), size=1.75); ax = -B[:3, 1]; o0 = B[:3, 3]; sc.group(); sc.cone(o0, o0 + ax * .6, .28, .31, vary(SKIN_Y, tex=None)); sc.group(); sc.torus(o0 + ax * .55, .42, .15, vary(LEATHER, col='#3a1f10'), rot=chars.frame(ax, (0, 1, 0), V(0, 0, 0))); sc.cone(o0 + ax * .6, o0 + ax * 5, .52, .9, LEATHER)
    ip = (B @ V(-.168 * 1.75, .74 * 1.75, .0, 1))[:3]   # middle of his index finger
    L = lambda a, b: tuple(lerp(x, y, g) for x, y in zip(a, b)); k = dict(f=[L((.35, .30, .2), (1.15, 1.25, .75)), L((.38, .35, .2), (1.2, 1.3, .75)), L((.42, .38, .25), (1.22, 1.3, .8)), L((.45, .4, .25), (1.25, 1.35, .8))], th=L((.75, .5, .2), (.35, 1.1, .7)), sp=lerp(.10, .02, g)); z = nrm(V(-.02, .80, .60)); y = nrm(V(-.18, .55, -.80)); C = chars.frame(y, z, V(0, 0, 0)); sz = 1.02
    C[:3, 3] = ip - C[:3, :3] @ (V(0, .60, -.20) * sz) + V(.0, .10, .12) * (1 - g); sk = vary(SKIN_Y, tex=None, col='#e6b79d'); hand(sc, C, -1, k, sk, size=sz); ax = -C[:3, 1]; o0 = C[:3, 3]; sc.group(); sc.cone(o0, o0 + ax * .4, .16, .18, sk); sc.group(); sc.torus(o0 + ax * .34, .23, .09, mat('#f3e6d0', 8, .9, a=9, b=.02), rot=chars.frame(ax, (0, 1, 0), V(0, 0, 0))); sc.cone(o0 + ax * .38, o0 + ax * 4, .30, .55, mat('#d9772a', 7, .9, .02, a=1.6, b=.05, sheen=.3))
    o, d = live(sc, cam); over(f, o); snowfall(s, f, cam, .8); return s.out(f, i, exposure=1.2)
def f_turnkey(s, t, i):
    """put 0..1 = the key goes in, open 0..1 = it turns"""
    pu = s.v('push') + .5 * s.p; j = s.jig(.4); q = s.v('put'); tn = s.v('open'); cam = Cam(V(-3.4 + .4 * s.p, 1.5, 5.6 - .6 * pu) + j, V(.15, -.05, .75) + j * .6, 33); f = np.zeros((H, W, 3), F32); f[:] = lin('#0a0e1a').astype(F32); sets4.SOOTY = 1
    sc = Scene(); sc.ambient((.08, .10, .17), (.035, .035, .05)); sc.light((-4.5, 5.0, 5), '#93acf2', 1.15, ks=6, ref=7); sc.light((3.4, 3.2, 4.0), '#ffb566', 1.05, ref=4.6, shadow=0)
    for k in range(5): sc.group(); sc.box((-2.9 + 1.42 * k, 0, -.16), (.69, 5, .14), .07, WOOD)
    sc.group(); sc.box((0, .45, .02), (.46, 1.25, .06), .06, IRON); sc.group(); sc.cone((0, 1.05, .05), (0, 1.05, .52), .13, .13, BRASS); sc.cone((0, 1.05, .52), (1.25, .98, .52), .15, .12, BRASS, .06); sc.group(); sc.cyl((0, 0, .085), .012, .15, .01, STEEL, rot=Rx(math.pi / 2)); sc.group(); sc.cyl((0, 0, .10), .012, .115, .005, mat('#050506', 0, 1, 0), rot=Rx(math.pi / 2))
    G = T(0, 0, .66 + 1.3 * (1 - q)) @ T(.35 * (1 - q) + .008 * math.sin(s.T * 41), -.16 * (1 - q) + .008 * math.sin(s.T * 37), 0) @ Rx(-math.pi / 2) @ Ry(-1.25 * tn); ps = dict(f=[(.62, 1.05, .55), (1.05, 1.25, .7), (1.2, 1.3, .75), (1.3, 1.35, .8)], th=(.30, 1.05, .25), sp=.02); sk = soot(V(.3, .1, .2))
    KM = G @ Rz(math.pi); key(sc, KM)
    HM = G @ Rz(.62) @ Ry(-1.9); it, tt = hand(Scene(), HM, -1, ps, sk, size=1.55); tgt = (KM @ V(0, .22, 0, 1))[:3]; HM = T(*(tgt - (HM @ np.append((it + tt) / 2, 1))[:3])) @ HM; hand(sc, HM, -1, ps, sk, old=True, nail='#8d6d5b', size=1.55); ax = nrm(-HM[:3, 1] + V(.5, -.25, .5)); o0 = HM[:3, 3]; sc.group(); sc.cone(o0, o0 + ax * .6, .24, .27, sk); sc.group(); sc.torus(o0 + ax * .5, .38, .13, vary(WORK, col='#263d60'), rot=chars.frame(ax, (0, 1, 0), V(0, 0, 0))); sc.cone(o0 + ax * .55, o0 + ax * 6, .46, .9, WORK)
    o, d = live(sc, cam); over(f, o); SNOWH[1].draw(f, cam, s.T, np.array([.7, .78, .95]) * .6, 6, .06); return s.out(f, i, exposure=1.35)
def f_opendoor(s, t, i):
    q = s.v('open'); pu = s.v('push') + .5 * s.p; j = s.jig(.6); cam = Cam(V(-1.3 + .4 * s.p, 2.3, 10.2 - 1.6 * pu) + j, V(0, 1.9, 0) + j * .6, 34); f = np.zeros((H, W, 3), F32); f[:] = lin('#0a0e1a').astype(F32)
    sc = Scene(); sc.ambient((.06, .08, .14), (.03, .03, .045)); sc.light((-4.5, 6.5, 6), '#93acf2', 1.0, ks=6, ref=8); sc.light((.3, 2.6, -2.0), '#ffb050', 1.7 * q + .05, ks=8, ref=3.4); sc.light((0, 1.4, 1.8), '#ffb050', .8 * q, ref=2.4, shadow=0)
    for x in (-1, 1): sc.group(); sc.box((x * 4.9, 2, -.35), (3.4, 6, .3), .02, PLAST); sc.group(); sc.box((x * 1.48, 1.7, -.05), (.14, 3.05, .16), .04, FRAME_)
    sc.group(); sc.box((0, 6.7, -.35), (1.6, 1.95, .3), .02, PLAST); sc.group(); sc.box((0, 4.68, -.05), (1.62, .14, .16), .04, FRAME_)
    sc.group(); sc.box((0, 1.6, -6.2), (3.2, 5, .2), .02, mat('#d9b98a', 7, .9, .01, a=.6, b=.01)); sc.group(); sc.box((-2.2, 1.6, -3.4), (.2, 5, 3), .02, mat('#c9a878', 7, .9, .01, a=.6, b=.01)); sc.group(); sc.box((2.2, 1.6, -3.4), (.2, 5, 3), .02, mat('#c9a878', 7, .9, .01, a=.6, b=.01)); sc.group(); sc.box((0, -1.45, -3.2), (2.4, .14, 3.2), .02, mat('#7a4a2c', 8, .55, .06, a=.7, b=.012, c=0)); sc.group(); sc.box((.2, -1.28, -3.2), (.95, .04, 2.6), .02, WOOL_R); sc.group(); sc.box((0, 3.1, -5.95), (.62, .78, .05), .04, FRAME_); sc.group(); sc.box((0, 3.1, -5.88), (.50, .66, .03), .02, mat('#8fb6c9', 7, .8, a=.8, b=.01))
    sc.push(T(1.34, 1.6, -.1) @ Ry(1.45 * q)); [(sc.group(), sc.box((-.27 - .535 * k, 0, 0), (.262, 2.92, .07), .035, WOOD)) for k in range(5)]; [(sc.group(), sc.box((-1.33, y, .09), (1.30, .16, .05), .03, vary(WOOD, col='#3a2115'))) for y in (-1.7, 1.9)]; sc.group(); sc.box((-2.40, -.05, .09), (.13, .34, .03), .03, IRON); sc.group(); sc.cone((-2.40, .08, .1), (-2.40, .08, .35), .05, .05, BRASS); sc.cone((-2.40, .08, .35), (-2.02, .05, .35), .06, .05, BRASS, .03); sc.pop()
    sc.group(); sc.box((0, -1.75, 2.8), (7, .3, 3.4), .1, SNOW); o, d = live(sc, cam); over(f, o); x, y, z = cam.proj((0, 1.8, -1)); glow_disc(f, x, y, 520, np.array([1., .62, .25]) * .13 * q); SNOWH[1].draw(f, cam, s.T, np.array([.7, .78, .95]) * .7, 8, .06); return s.out(f, i, exposure=1.3)
def f_window(s, t, i):
    q = s.v('open'); pu = s.v('push') + .5 * s.p; j = s.jig(.5); cam = Cam(V(-1.8 + .5 * s.p, .3, 10.4 - 1.0 * pu) + j, V(0, .1, 0) + j * .6, 33); f = np.zeros((H, W, 3), F32); f[:] = lin('#0a0e1a').astype(F32); T0 = s.T
    sc = Scene(); sc.ambient((.06, .08, .14), (.03, .03, .045)); sc.light((-5, 6, 6), '#93acf2', 1.0, ks=6, ref=8); sc.light((.2, .8, -1.8), '#ffb050', 1.5, ref=3.2, shadow=0); sc.light((0, .2, 2.2), '#ffb050', .45 + .4 * q, ref=2.4, shadow=0)
    for x in (-1, 1): sc.group(); sc.box((x * 5.1, 0, -.35), (3.4, 7, .3), .02, PLAST); sc.group(); sc.box((0, x * 5.35, -.35), (1.75, 3.4, .3), .02, PLAST); sc.group(); sc.box((x * 1.72, 0, -.02), (.14, 2.05, .2), .04, FRAME_); sc.group(); sc.box((0, x * 1.98, -.02), (1.85, .14, .2), .04, FRAME_)
    sc.group(); sc.box((0, -2.18, .30), (2.1, .10, .42), .07, SNOW); sc.group(); sc.box((0, 0, -5.0), (5, 5, .2), .02, vary(mat('#e0b67c', 7, .9, .01, a=.6, b=.01), emi=.10)); sc.group(); sc.cone((.5, 3.4, -3.0), (.5, 1.6, -3.0), .03, .03, IRON); sc.group(); sc.ball((.5, 1.45, -3.0), .26, vary(WARM, emi=1.8))
    for x in (-1, 1):   # sashes swing out, thin curtains follow the draught
        sc.push(T(x * 1.58, 0, .10) @ Ry(-x * -1.0 * (-1.75) * q)); [(sc.group(), sc.box((-x * .79 + dx, dy, 0), hb, .025, FRAME_)) for dx, dy, hb in ((-.71, 0, (.08, 1.82, .06)), (.71, 0, (.08, 1.82, .06)), (0, 1.74, (.79, .08, .06)), (0, -1.74, (.79, .08, .06)), (0, .45, (.72, .04, .04)))]; sc.pop(); c = mat('#e9e2d6', 7, .9, .01, a=.9, b=.10, sheen=.3)
        for k in range(4): a = V(x * (1.35 - .20 * k), 1.95, -.55); w = q * (.75 + .25 * math.sin(T0 * 2.6 + k * .7 + x)); sc.group(); sc.chain([a, a + V(-x * .02, -1.2, .10 + .35 * w), a + V(-x * .10 * w, -2.3, .10 + 1.25 * w), a + V(-x * .18 * w, -3.1 + .7 * w, .10 + 1.9 * w)], [.11, .13, .13, .10], c, .06, flat=(1.3, .5))
    o, d = live(sc, cam); over(f, o); x, y, z = cam.proj((0, .2, 0)); glow_disc(f, x, y, 560, np.array([1., .62, .25]) * (.05 + .07 * q)); SNOWH[1].draw(f, cam, s.T, np.array([.7, .78, .95]) * .8, 8, .06); return s.out(f, i, exposure=1.25)
SetH.TR = {**SetH.TR, **dict(turn=0., bow=0., gx=0., gy=0., brow=.1, sad=.4, smile=0., talk=0., squint=0., shut=0., shiver=0.)}
for n in ('face', 'kid', 'family', 'grip', 'turnkey', 'opendoor', 'window'): setattr(SetH, 'f_' + n, globals()['f_' + n])

def f_dash(s, t, i):
    """the driver's own key, left on the dashboard under the drawing"""
    sets4._rasm(); push = s.v('push') + .6 * s.p; j = s.jig(.5); cam = Cam(V(.9 - .5 * s.p, 1.3, 7.4 - .8 * push) + j, V(.05, -.10, .6) + j * .6, 32); f = NIGHT.draw(Cam((0, 3, 0), (.3, 2.75, 3), 34), s.T, 1.5, .9); a = max(.5, sweep(s.T))
    sc = Scene(); sc.ambient((.07, .08, .13), (.035, .032, .04)); sc.light((2.6, 3.6, 4.4), '#ffbe78', .55 + 1.1 * a, ks=8, ref=4.6); sc.light((-3.0, 2.0, 3.4), '#7f9ff0', .7, ref=3.8, shadow=0); sc.push(T(0, .75, -.25) @ Rx(-.16) @ Rz(.045)); sc.group(); sc.box((0, 0, 0), (1.22, .92, .012), .01, mat('#ffffff', 0, .9, .02, tex='rasm', tm=1, uv=(1 / 2.44, 1 / 1.84, .5, .5))); sc.group(); sc.box((.05, .93, .03), (.13, .10, .06), .03, STEEL); sc.pop()
    sc.group(); sc.box((0, -1.25, .7), (4.5, .75, 1.9), .28, TRIM); KM = T(-.02, -.36, 1.62) @ Ry(.25) @ Rx(-1.08) @ Rz(1.72) @ Sc(.80); key(sc, KM); sc.push(KM); sc.group(); sc.torus((0, .40, 0), .15, .022, STEEL); sc.push(T(.10, .84, .02) @ Rz(.25)); sc.group(); sc.cyl((0, 0, 0), .05, .30, .03, mat('#e9b413', 0, .35, .06), rot=Rx(math.pi / 2)); sc.group(); [sc.box((-.165 + .11 * a_, .055 - .11 * b_, .055), (.05, .05, .010), .005, mat('#14161c' if (a_ + b_) % 2 else '#f4e7b8', 0, .4)) for a_ in range(4) for b_ in range(2)]; sc.pop(); sc.pop()
    o, d = live(sc, cam); over(f, o); u = (t - s.shot.get('glint', .5)) / .5
    if 0 < u < 1: x, y, z = cam.proj((KM @ V(0, -.4, .05, 1))[:3]); glow_disc(f, x, y, 110, np.array([1., .85, .55]) * .4 * math.sin(math.pi * u))
    return s.out(f, i, exposure=1.3)
sets4.SetT.f_dash = f_dash
