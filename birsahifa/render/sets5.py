"""Added 2026-12-26 for MANZIL part 3: set K = the driver's phone calling his wife (low, hidden from the passenger); T frames pedal (boot on the brake) and lock (door knob drops, red light)."""
from sets4 import *
import sets, sets2
from sets2 import SetP, SW, SH_, grip, _mask, disc, box, person, handset
from sets import _BG
class SetK(SetP):
    """ui: [[time, state], ...] call | miss; `n` = number shown on "Javob yo'q" ; tap [times]; phase = scenery clock"""
    TR = dict(push=0.)
    def __init__(s, shot): shot.setdefault('ui', [[0, 'call']]); super().__init__(shot)
    def screen(s, t):
        k = max(i for i, (a, _) in enumerate(s.ui) if t >= a or i == 0); t0, st = s.ui[k]; u = t - t0; mid = SW / 2; sf, c = canvas(SW, SH_); miss = st == 'miss'
        s.bg(c, *(('#3a1a22', '#160b12') if miss else ('#16324f', '#0a1626')))
        if not miss:
            for i in range(3): q = (u * .7 + i / 3) % 1; disc(c, mid, 420, 140 + 120 * q, '#7fc0ff', .20 * (1 - q))
        person(c, mid, 420, 140, '#b0567c' if not miss else '#7a4a5c', '#ffe9f0'); ctext(c, 'Xotinim', mid, 690, 104, '#ffffff'); ctext(c, 'Javob yo‘q' if miss else 'Qo‘ng‘iroq' + '.' * (1 + int(u * 2.2) % 3), mid, 790, 62, '#ff9a8a' if miss else '#b9d6f5')
        if miss and s.shot.get('n', 1) > 1: k_ = ease_out_back(u / .3); c.save(); c.translate(mid + 120, 300); c.scale(k_, k_); disc(c, 0, 0, 52, '#e2453c'); ctext(c, str(s.shot['n']), 0, 22, 62, '#ffffff'); c.restore()
        if not miss: disc(c, mid, 985, 82, '#e2453c'); handset(c, mid, 985, 1., '#ffffff', True)
        else: disc(c, mid, 985, 82, '#2fb457'); handset(c, mid, 985, 1., '#ffffff')
        for tp in s.shot.get('tap', []):
            q = (t - tp) / .4
            if 0 < q < 1: disc(c, mid, 985, 60 + 100 * q, '#ffffff', .6 * (1 - q))
        return surf2arr(sf), .62, '#ff8a7a' if miss else '#6fb4ff'
    def frame(s, t, dur, i=0):
        T0 = t + s.ph; p = t / max(dur, .1); push = s.tr('push', t) + .5 * p; a = sweep(T0)
        cam = Cam((.45 - .4 * p + .05 * noise1(T0 * .5, 1), .25 + .06 * noise1(T0 * 1.9, 2), 13.2 - 1.2 * push), (0, -.12, 0), 27); tex, lum, col = s.screen(t)
        M = T(.05 * noise1(T0 * .9, 4), -.42 + .07 * noise1(T0 * 1.4, 5), 0) @ Rz(.09 + .03 * noise1(T0 * .6, 6)) @ Ry(.10 * noise1(T0 * .45, 7) - .06) @ Rx(-.07)
        sc = Scene(); sc.ambient((.045, .055, .095), (.022, .020, .026)); sc.light((3.5, 5, 5), '#ffb566', .18 + .85 * a, ks=6, ref=6, shadow=0); sc.light((-5, 3, 4), '#7f9ff0', .45, ref=6, shadow=0); sc.light((0, .3, 3.2), col, .75, ks=6, ref=3, shadow=0, spec=.3)
        sc.push(M); sc.group(); sc.box((0, 0, 0), (1.10, 2.21, .10), .09, mat('#14161c', 0, .28, .08)); keep = sets2.HOODIE; sets2.HOODIE = LEATHER
        try: grip(sc)
        finally: sets2.HOODIE = keep
        sc.pop(); o, d = live(sc, cam)
        f = NIGHT.draw(Cam((0, 3, 0), (.5, 2.55, 3), 40), T0, 1.7, .55)   # windscreen far above, dark cabin around the phone
        y = np.arange(H, dtype=F32)[:, None, None] / H; f *= (1 - .93 * smooth_(.16, .34, y)); f += lin('#0b0f1a').astype(F32) * .5 * smooth_(.16, .34, y)
        w = Scene(); w.ambient((.03, .04, .07), (.012, .012, .016)); w.light((3, 4, 3), '#ffb566', .10 + .7 * a, ref=4, shadow=0); w.light((-3, 3, 3), '#6fd6ff', .25, ref=3, shadow=0); w.group(); w.add(3, T(-1.3, 2.4, -5.5) @ Rx(-1.12 + 1.57), (3.0, .26), mat('#101116', 0, .45, .07), 0, 0, br=3.4)
        c2 = subcam(cam, 4); o2, _ = trace(w, c2); over(f, cv2.resize(blur(o2, 6), (W, H), interpolation=cv2.INTER_CUBIC).clip(0)); over(f, o)
        o3 = (M @ V(0, 0, .104, 1))[:3]; ux, uy = M[:3, 0], M[:3, 1]; hw, hh = 1.03, 2.14; Hs = H_plane(cam, o3 - ux * hw + uy * hh, ux, -uy) @ np.diag([2 * hw / SW, 2 * hh / SH_, 1.]); im = wplane(np.dstack([tex[..., :3], _mask()]), Hs, border=cv2.BORDER_CONSTANT, interp=cv2.INTER_AREA)
        cx, cy = int(cam.proj(o3)[0]), int(cam.proj(o3)[1]); z0 = float(np.median(d[cy - 40:cy + 40, cx - 40:cx + 40])); near = blur((d < s.plane(cam, o3, M[:3, 2], z0) - .06).astype(F32), 1.2)[..., None]; al = im[..., 3:] * (1 - near); f *= 1 - al; f += im[..., :3] * al * (.92 * lum + .12)
        x, y_, z = cam.proj(o3); glow_disc(f, x, y_, 700, lin(col) * .05); return finish(f, i, 1.10, bloom=.26, thr=1.0, vig=.5, tint=(.98, 1., 1.04), lift=(.004, .008, .024), sat=1.05)
def smooth_(a, b, x): u = np.clip((x - a) / (b - a), 0, 1); return (u * u * (3 - 2 * u)).astype(F32)
BOOT = mat('#2f1c12', 7, .45, .06, a=1.6, b=.03, sheen=.12); RUB = mat('#2c2f38', 0, .55, .06); MATT = mat('#252833', 8, .9, .02, a=1.4, b=.02, c=1)
def f_pedal(s, t, i):
    """`press`: second when the boot hits the brake"""
    pr = smooth(0, .16, t - s.shot.get('press', .4)); T0 = s.A; j = s.jig(.6) + V(0, -.10, .06) * math.exp(-max(0, t - s.shot.get('press', .4) - .1) / .12) * (pr > .5); cam = Cam(V(-5.6 + .4 * s.p, 2.3, 2.9 - .2 * s.p) + j, V(.85 * s.shot.get('gas', 0), 1.0, .10) + j * .6, 34); f = np.zeros((H, W, 3), F32); f[:] = lin('#070a12').astype(F32); a = sweep(s.T)
    sc = Scene(); sc.ambient((.050, .060, .100), (.022, .022, .028)); sc.light((-4.2, 4.4, 1.6), '#ffb566', 1.1 + .9 * a, ks=8, ref=4.6); sc.light((-2.0, 2.2, -2.4), '#7f9ff0', 1.3, ref=4, shadow=0); sc.light((1.5, 3.4, -1.2), '#6fd6ff', .9, ref=2.2, shadow=0)
    sc.group(); sc.box((0, -.55, .8), (5, .25, 3.4), .1, MATT); sc.group(); sc.box((0, 1.2, -2.35), (5, 2.6, .3), .3, MATT, rot=Rx(-.35))
    gs = s.shot.get('gas', 0); pg = pr if gs else 0.; pr_ = 0. if gs else pr; ang = -.62 - .30 * pr_   # brake pedal hangs from above, gas pedal stands to the right
    sc.push(T(-.35, 1.0, -.55 - .55 * pr_) @ Rx(ang)); sc.group(); sc.box((0, 0, 0), (.58, .40, .07), .06, RUB)
    for q in range(5): sc.box((0, -.28 + .14 * q, .075), (.50, .030, .03), .015, mat('#2b2e37', 0, .6, .05))
    sc.group(); sc.box((0, 0, 0), (.62, .44, .05), .06, STEEL); sc.cone((0, .2, -.1), (.1, 2.6, -.9), .10, .10, RUB); sc.pop()
    sc.push(T(0, -.10 * pg, -.22 * pg)); sc.group(); sc.box((1.25, .55, -.75), (.27, .78, .07), .06, RUB, rot=Rx(-.55)); 
    for q in range(6): sc.box((1.25, .10 + .17 * q, -.42 - .105 * q), (.21, .025, .03), .015, mat('#2b2e37', 0, .6, .05), rot=Rx(-.55))
    sc.pop(); gas = s.shot.get('gas', 0); up = 1 - pr; B = T((1.22 if gas else -.30) + (-.35 if gas else .55) * (1 - smooth(-.32, 0, t - s.shot.get('press', .4))), .92 + .42 * up, .34 + .30 * up - .50 * pr) @ Ry(-.10) @ Rx(-.55 + .10 * up); sc.push(B)   # toe towards -z
    sc.group(); sc.ell((0, 0, 0), (.40, .27, .56), BOOT); sc.ell((0, .02, .80), (.36, .34, .52), BOOT, .28); sc.cone((0, .15, .95), (0, 1.35, 1.25), .36, .40, BOOT, .20)
    sc.group(); sc.box((0, -.25, .38), (.33, .055, .90), .05, mat('#0c0c0f', 0, .6, .05)); 
    for q in range(3): sc.group(); sc.cone((-.17, .24 + .10 * q, .28 + .20 * q), (.17, .25 + .10 * q, .32 + .20 * q), .028, .028, mat('#0c0c0f', 0, .7, .03))
    sc.group(); sc.cone((0, 1.05, 1.18), (0, 4.4, 3.2), .50, .78, mat('#1a1d27', 7, .8, .02, a=1.1, b=.08, sheen=.22)); sc.pop()
    o, d = live(sc, cam); over(f, o); return s.out(f, i, exposure=1.5)
def f_lock(s, t, i):
    """`press`: second when the lock knob drops"""
    pr = smooth(0, .09, t - s.shot.get('press', .5)); j = s.jig(.5); cam = Cam(V(1.5 - .5 * s.p, 2.5, 6.6 - .7 * s.p) + j, V(.12, 1.0, 0) + j * .6, 25); f = NIGHT.draw(Cam((0, 3, 0), (-3, 2.9, .8), 36), s.T, 1.3, 1.)
    sc = Scene(); a = max(.35, sweep(s.T)); sc.ambient((.055, .065, .11), (.026, .025, .032)); sc.light((3.4, 4.6, 4.6), '#ffb566', .35 + 1.0 * a, ks=8, ref=5); sc.light((-2.4, 3.8, 1.6), '#7f9ff0', .9, ref=3.4, shadow=0)
    sc.group(); sc.box((0, -.55, 0), (5, 1.35, .62), .30, mat('#262a34', 7, .7, .04, a=.8, b=.04, sheen=.2)); sc.group(); sc.box((0, .84, -.10), (5, .07, .30), .05, TRIM); sc.group(); sc.box((0, -.10, .66), (5, .03, .03), .02, mat('#0c0d11', 0, .6))
    sc.group(); sc.cyl((0, .86, .10), .06, .20, .03, STEEL); y = 1.62 - .52 * pr; sc.group(); sc.cone((0, .8, .10), (0, y, .10), .065, .065, STEEL); sc.group(); sc.cone((0, y - .28, .10), (0, y + .10, .10), .125, .165, mat('#0e0f14', 0, .25, .10)); sc.torus((0, y - .16, .10), .135, .022, STEEL)
    on = pr > .5; red = mat('#ff2a1c' if on else '#3a0f0c', 6 if on else 0, .4, emi=1.6 if on else 0.); sc.group(); sc.cyl((.62, .22, .68), .03, .16, .02, TRIM, rot=Rx(math.pi / 2)); sc.group(); sc.cyl((.62, .22, .72), .03, .085, .02, red, rot=Rx(math.pi / 2))
    if on: sc.light((.62, .37, 1.2), '#ff3a28', .55, ref=1.0, shadow=0)
    o, d = live(sc, cam); over(f, o)
    if on: x, y2, z = cam.proj((.62, .22, .76)); glow_disc(f, x, y2, 110, np.array([1., .16, .10]) * .40 * (.8 + .2 * math.sin(t * 9)))
    return s.out(f, i, exposure=1.35)
SetT.f_pedal, SetT.f_lock = f_pedal, f_lock
sets.SETS['K'] = SetK
