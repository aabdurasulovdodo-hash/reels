"""Added 2026-12-27 for MANZIL parts 4-5: set H = the driver's house at night. frame: yard | flue | stove | door. T pedal: "gas": 1 = the right pedal. K: "name" / "caller": 'tez' = ambulance call."""
from sets5 import *
import sets, sets4, sets5, chars
from sets5 import smooth_
SNOW = mat('#cfdcf4', 7, .95, .02, a=.55, b=.10, sheen=.10); PLAST = mat('#a99f93', 7, .92, .02, a=.7, b=.025); WOOD = mat('#4a2c1b', 8, .6, .04, a=1.15, b=.02, c=0); FRAME_ = mat('#6c4a32', 0, .6, .04); IRON = mat('#1b1c21', 7, .5, .07, a=1.2, b=.012)
def _bricks():
    if 'gisht' in TEX.names: return
    r = np.random.default_rng(8); sf, c = canvas(512, 512, '#6d6158')
    for j in range(8):
        for i in range(-1, 5):
            k = r.uniform(.72, 1.12); x = i * 128 + (64 if j % 2 else 0); c.rectangle(x + 5, j * 64 + 5, 118, 54); c.set_source_rgba(.56 * k, .27 * k, .19 * k, 1); c.fill()
    TEX.add('gisht', surf2arr(sf))
def brick(sc_=.42): _bricks(); return mat('#8a4a38', 7, .9, .02, a=1.6, b=.02, tex='gisht', tm=5, uv=(sc_, sc_, .5, .5), wrap=1)
FIST = dict(f=[(1.45, 1.70, 1.0), (1.45, 1.72, 1.0), (1.45, 1.72, 1.0), (1.45, 1.70, 1.0)], th=(.35, 1.1, .9), sp=.0)
SNOWH = [Particles(170, (-9, -1, 1), (9, 13, 17), (.5, -1.5, .3), .032, 51, wob=.5), Particles(60, (-3, -4, -2), (3, 4, 3), (.4, -1.2, .2), .016, 52, wob=.4)]
def extra7(s, x, what, *a): return x   # part 5 options of the yard, see sets7.py
class SetH:
    """tracks: push, lights (headlights on the house 0..1), hush (0..1 darker), open (door 0..1), warm. flue: `what` brush | rag | shut, `day`: 1 = the usta's memory; door: `knock` [times]; yard: `smoke` 1"""
    TR = dict(push=0., lights=0., hush=0., open=0., warm=1., put=1., fire=1., dawn=0., amb=0.)
    def __init__(s, shot): s.shot = shot; s.tr = tracks(shot, s.TR); s.ph = shot.get('phase', 0.); _bricks()
    def frame(s, t, dur, i=0): s.p = t / max(dur, .1); s.v = lambda n: s.tr(n, t); s.T = t + s.ph; return getattr(s, 'f_' + s.shot.get('frame', 'yard'))(t, i)
    def jig(s, a=1.): return V(.05 * noise1(s.T * .5, 3), .04 * noise1(s.T * .7, 2), 0) * a
    def out(s, f, i, **k): return finish(f, i, **{**dict(exposure=1.15, bloom=.45, thr=.8, vig=.50, tint=(.98, 1., 1.05), lift=(.005, .010, .028), sat=1.06), **k})
    def sky(s, hor=.55, day=0):
        y = np.linspace(0, 1, H, dtype=F32)[:, None, None]; f = np.empty((H, W, 3), F32)
        if day: f[:] = lin('#8b98ab').astype(F32) * .55 + lin('#dfe3ea').astype(F32) * .35 * y; return f
        f[:] = lin('#0b1430').astype(F32) * (.55 + .5 * y / hor) + lin('#46568c').astype(F32) * .22 * np.exp(-((y - hor) / .22) ** 2); return f
    def f_yard(s, t, i):
        """the whole house: one lit window, no smoke from the chimney"""
        pu = s.v('push') + .5 * s.p; j = s.jig(); cam = Cam(V(-2.6 + .5 * s.p, 2.5, 27.0 - 4.0 * pu) + j, V(.25, 3.7 - .25 * pu, 0) + j * .6, 34); cam = extra7(s, cam, 'cam', j); f = s.sky(.62); f = extra7(s, f, 'sky'); h = 1 - .55 * s.v('hush'); L = s.v('lights'); fl = 1 + .04 * noise1(s.T * 6, 4)
        sc = Scene(); sc.ambient(tuple(np.array((.050, .066, .13)) * h), tuple(np.array((.035, .04, .06)) * h)); sc.light((-9, 15, 9), '#8fa9f0', .50 * h, ks=6, ref=17); sc.light((1.65, 2.2, 2.4), '#ffb050', 1.0 * fl * h, ref=2.6, shadow=0); extra7(s, sc, 'light')
        if L > .01: sc.light((-7 + 9 * s.p, 2.6, 21), '#ffe2b0', .85 * L, ks=8, ref=17)
        sc.group(); sc.box((0, -.5, 4), (30, .5, 26), .05, SNOW)
        for k_, (x, z, r) in enumerate(((-4.2, 1.6, 1.5), (3.9, 1.3, 1.2), (4.6, 5.5, 1.3), (-4.4, 7.5, 1.4))): sc.group(); sc.ell((x, -.05, z), (r * 1.6, .55, r), SNOW)
        sc.group(); sc.box((0, -.02, 14), (.62, .06, 14), .05, mat('#8b98b8', 7, .95, .02, a=1.4, b=.06))   # trodden path
        sc.group(); sc.box((0, 1.75, -2.6), (4.0, 1.9, 2.6), .06, PLAST); sc.group(); sc.box((0, .18, -2.55), (4.08, .30, 2.65), .05, brick())
        for q in (-1, 1): sc.group(); sc.box((0, 4.72, -2.6 + q * 1.62), (4.45, .10, 2.05), .05, mat('#3b2a24', 0, .8), rot=Rx(q * .60)); sc.group(); sc.box((0, 4.90, -2.6 + q * 1.62), (4.50, .15, 2.08), .14, SNOW, rot=Rx(q * .60))
        for q in (-1, 1): sc.group(); sc.add(5, T(q * 3.92, 4.55, -2.6), (.10, 1.1, 2.6, .04, .05), PLAST, 0, 0, br=3.2)
        sc.group(); sc.box((1.75, 5.75, -2.0), (.42, 1.15, .42), .03, brick(.7)); sc.group(); sc.box((1.75, 6.92, -2.0), (.52, .10, .52), .03, brick(.7)); sc.group(); sc.box((1.75, 7.06, -2.0), (.50, .09, .50), .08, SNOW)
        sc.group(); sc.box((-.55, 1.42, .03), (.80, 1.42, .06), .03, FRAME_); extra7(s, sc, 'door') if s.shot.get('opened') else (sc.group(), sc.box((-.55, 1.36, .09), (.66, 1.30, .05), .03, WOOD), sc.group(), sc.ball((-.08, 1.35, .20), .07, BRASS)); sc.group(); sc.box((-.55, .07, .55), (1.0, .10, .50), .04, SNOW)
        gl = mat('#ffc163', 6, .5, emi=1.9 * fl, tex=None); sc.group(); sc.box((1.75, 2.05, .02), (.84, .92, .06), .03, FRAME_); sc.group(); sc.box((1.75, 2.05, .07), (.70, .78, .03), .01, mat('#ffbe5e', 0, .5, emi=2.0 * fl)); sc.group(); sc.box((1.75, 2.05, .12), (.035, .78, .03), .01, FRAME_); sc.box((1.75, 2.25, .12), (.70, .03, .03), .01, FRAME_); sc.group(); sc.box((1.75, 1.10, .16), (.92, .06, .16), .05, SNOW)
        sc.group(); sc.box((-2.55, 2.05, .02), (.78, .92, .06), .03, FRAME_); sc.group(); sc.box((-2.55, 2.05, .07), (.64, .78, .03), .01, mat('#0d1426', 0, .6, .03)); sc.group(); sc.box((-2.55, 2.05, .12), (.035, .78, .03), .01, FRAME_)
        for q in range(9):   # fence on both sides
            for w in (-1, 1): x = w * (4.6 + .62 * q); sc.group(); sc.box((x, .75, .2), (.22, .85, .05), .04, WOOD); sc.group(); sc.ell((x, 1.62, .2), (.23, .08, .10), SNOW)
        o, d = live(sc, cam); over(f, o); extra7(s, f, 'post', cam)
        x, y, z = cam.proj((1.75, 2.05, .2)); glow_disc(f, x, y, 330, np.array([1., .62, .25]) * .16 * h)
        if L > .01: x, y, z = cam.proj((-.5, 1.2, 1)); glow_disc(f, x, y, 800, np.array([1., .85, .6]) * .07 * L)
        for a_, sp in ((SNOWH[0], .9), (SNOWH[1], .6)): a_.draw(f, cam, s.T, np.array([.70, .78, .95]) * sp * (h * .7 + .3), 14, .05)
        return s.out(f, i)
    def f_flue(s, t, i):
        """the mouth of the chimney from above"""
        what = s.shot.get('what', 'shut'); day = s.shot.get('day', 0); pu = s.v('push') + .5 * s.p; j = s.jig(.5); cam = Cam(V(1.0 - .4 * s.p, 4.3 - .5 * pu, 4.9 - .7 * pu) + j, V(0, -.05, 0) + j * .6, 33); f = s.sky(.5, 0); f *= .6
        sets4.SOOTY = 1; sc = Scene()
        if day: sc.ambient((.20, .22, .26), (.08, .075, .07)); sc.light((-4, 7, 4), '#ffe9cc', 1.35, ks=5, ref=8); sc.light((4, 4, 3), '#9fb4dd', .5, ref=5, shadow=0)
        else: sc.ambient((.045, .058, .11), (.02, .024, .035)); sc.light((-4, 7, 4), '#9db4f5', .62, ks=6, ref=8); sc.light((3.4, 1.0, 4), '#ffb050', .40, ref=5, shadow=0)
        b = brick(.5)
        for q in (-1, 1): sc.group(); sc.box((q * .90, -2.0, 0), (.20, 2.0, 1.10), .03, b); sc.group(); sc.box((0, -2.0, q * .90), (.72, 2.0, .20), .03, b)
        for q in (-1, 1): sc.group(); sc.box((q * .92, .05, 0), (.26, .10, 1.18), .04, b); sc.group(); sc.box((0, .05, q * .92), (.68, .10, .26), .04, b)
        if not day:
            for q in (-1, 1): sc.group(); sc.box((q * .94, .20, .02 * q), (.25, .09, 1.17), .085, SNOW); sc.group(); sc.box((0, .20, q * .94), (.75, .09, .24), .085, SNOW)
        sc.group(); sc.box((0, -1.6, 0), (.8, .3, .8), .02, mat('#050506', 0, 1., 0)); sc.group(); sc.box((0, -3.0, 0), (9, .5, 9), .1, SNOW if not day else vary(SNOW, col='#b9c0cc'), rot=Rx(.35))
        def rag(y):
            m = mat('#8b7d66', 7, .95, .01, a=4.2, b=.10, sheen=.12); sc.push(T(0, y, 0)); sc.group()
            for k_, (x, h_, z, r) in enumerate(((0, 0, 0, .52), (.36, -.03, .22, .36), (-.34, .02, .28, .36), (-.30, 0, -.30, .38), (.32, .05, -.28, .36), (.05, .10, .36, .30))): sc.ell((x, h_, z), (r, .24 + .03 * (k_ % 3), r), m, .10)
            sc.cone((-.45, .16, .40), (.35, .24, -.10), .10, .15, m, .10); sc.cone((.45, .12, .35), (-.10, .24, -.30), .12, .08, m, .10); sc.chain([V(.0, .10, .20), V(.06, .52, .72), V(.10, .58, 1.02), V(.12, .36, 1.32), V(.14, .02, 1.42)], [.38, .40, .42, .42, .38], vary(m, a=1.6, b=.05), .08, flat=(1, .22), up=(0, .7, .7)) if what != 'rag' else None; sc.ell((.10, .22, .10), (.20, .10, .30), vary(m, col='#3a342d'), .06); sc.pop()
        def arm(at, yd, zd):
            M = chars.frame(nrm(V(*yd)), nrm(V(*zd)), V(*at)); sk = soot(M[:3, 3]); hand(sc, M, -1, FIST if what == 'brush' else dict(f=[(.55, .5, .3)] * 4, th=(.5, .6, .3), sp=.05), sk, old=True, nail='#8d6d5b', size=1.35); ax = -M[:3, 1]; o0 = M[:3, 3]; sc.group(); sc.cone(o0, o0 + ax * .5, .22, .24, sk); sc.group(); sc.torus(o0 + ax * .42, .33, .11, vary(WORK, col='#263d60'), rot=chars.frame(ax, (0, 0, 1), V(0, 0, 0))); sc.cone(o0 + ax * .45, o0 + ax * 5, .40, .75, vary(WORK, a=.8))
        if what == 'brush':
            u = .34 * math.sin(s.T * 5.2); sc.push(T(0, u, 0)); sc.push(Sc(1.45)); brush(sc, (0, 1.25, 0), (0, -.10, 0)); sc.pop(); sc.group(); sc.cone((0, 1.2, 0), (0, 5, .2), .05, .05, STEEL); arm((.52, 1.62, .10), (-1, -.05, -.10), (.1, .35, 1)); sc.pop()
        else:
            q = s.v('put'); rag(-.22 + .95 * (1 - q))
            if what == 'rag': arm((.55 + .5 * smooth(.85, 1, q) , .55 + .95 * (1 - q) + 1.3 * smooth(.9, 1, q) * 0, .55), (-.60, -.62, -.40), (-.45, .75, .30))
        o, d = live(sc, cam); over(f, o)
        if day: f *= np.array([1.08, 1., .88], F32)
        else: SNOWH[1].draw(f, cam, s.T, np.array([.7, .78, .95]) * .8, 5, .06)
        return s.out(f, i, exposure=1.1 if day else 1.35, sat=.80 if day else 1.05)
    def f_stove(s, t, i):
        """a tiled stove, fire behind the iron door"""
        pu = s.v('push') + .5 * s.p; j = s.jig(.5); cam = Cam(V(1.5 - .5 * s.p, 2.1, 8.2 - 1.0 * pu) + j, V(.1, 1.75, 0) + j * .6, 34); f = np.zeros((H, W, 3), F32); f[:] = lin('#07080d').astype(F32); fi = (.80 + .22 * noise1(s.T * 7, 2) + .12 * noise1(s.T * 15, 5)) * s.v('fire')
        sc = Scene(); sc.ambient((.035, .042, .075), (.030, .022, .018)); sc.light((-4, 5, 4), '#7f9ff0', .50, ks=6, ref=6); sc.light((.0, 1.25, 1.9), '#ff7a24', .34 * fi, ref=2.0, shadow=0); sc.light((.2, .4, 3.4), '#ff8a30', .26 * fi, ref=2.4, shadow=0)
        sc.group(); sc.box((0, -.3, 2), (9, .3, 8), .02, mat('#5a3a26', 8, .55, .06, a=.7, b=.012, c=0)); sc.group(); sc.box((0, 4, -2.2), (9, 6, .3), .02, mat('#8d8478', 7, .95, .01, a=.5, b=.02)); w = mat('#d6cdbf', 7, .8, .03, a=.8, b=.018)
        sc.group(); sc.box((0, 1.75, -.6), (1.75, 1.85, 1.2), .08, w); sc.group(); sc.box((0, .16, -.5), (1.95, .20, 1.45), .05, brick(.6)); sc.group(); sc.box((0, 3.66, -.6), (1.92, .12, 1.36), .05, w); sc.group(); sc.box((.55, 5.6, -1.0), (.62, 2.0, .62), .05, w)
        fire = mat('#ff7a1e', 0, .5, emi=1.5 * fi); sc.group(); sc.box((0, 1.25, .60), (.80, .66, .06), .06, IRON); sc.group(); sc.box((0, 1.25, .66), (.62, .48, .05), .05, IRON)
        for q in range(4): sc.group(); sc.box((-.36 + .24 * q, 1.32, .705), (.055, .24, .02), .015, vary(fire, emi=(1.3 + .5 * noise1(s.T * 9 + q * 3, q)) * s.v('fire')))
        sc.group(); sc.box((0, .60, .66), (.40, .10, .03), .02, vary(fire, emi=.7 * fi)); sc.group(); sc.cone((.50, 1.02, .74), (.50, 1.36, .82), .035, .035, STEEL); sc.group(); sc.box((-.72, 1.55, .68), (.06, .10, .05), .02, IRON); sc.box((-.72, .95, .68), (.06, .10, .05), .02, IRON)
        o, d = live(sc, cam); over(f, o); x, y, z = cam.proj((0, 1.3, .8)); glow_disc(f, x, y, 520, np.array([1., .42, .12]) * .10 * fi); return s.out(f, i, exposure=1.45, tint=(1.02, 1., .98))
    def f_door(s, t, i):
        """the driver's fist on the door"""
        pu = s.v('push') + .5 * s.p; j = s.jig(.6); kn = 0.
        for k_ in s.shot.get('knock', []): kn += math.exp(-((t - k_) / .055) ** 2)
        away = s.v('put'); h = 1 - .5 * s.v('hush'); cam = Cam(V(-3.0 + .5 * s.p, 2.2, 7.4 - .9 * pu) + j + V(0, .012, 0) * kn, V(.10, 1.75, 0) + j * .6, 33); f = np.zeros((H, W, 3), F32); f[:] = lin('#0a0e1a').astype(F32)
        sc = Scene(); sc.ambient(tuple(np.array((.07, .09, .16)) * h), tuple(np.array((.03, .03, .045)) * h)); sc.light((-4.5, 5.5, 5), '#93acf2', 1.35 * h, ks=6, ref=7); sc.light((3.6, 2.6, 2.2), '#ffb050', .85 * h, ref=3.2, shadow=0)
        sc.group(); sc.box((0, 2, -.35), (8, 6, .3), .02, PLAST); sc.group(); sc.box((0, 1.6, -.03), (1.62, 3.0, .12), .04, FRAME_)
        for q in range(5): sc.group(); sc.box((-1.12 + .56 * q, 1.5, .10), (.272, 2.72, .06), .035, WOOD)
        for y in (.0, 3.35): sc.group(); sc.box((0, y, .19), (1.36, .16, .05), .03, vary(WOOD, col='#3a2115'))
        sc.group(); sc.box((-1.02, 1.42, .20), (.13, .34, .03), .03, IRON); sc.group(); sc.cone((-1.02, 1.55, .24), (-1.02, 1.55, .46), .05, .05, BRASS); sc.cone((-1.02, 1.55, .46), (-.62, 1.50, .46), .06, .05, BRASS, .03); sc.group(); sc.cyl((-1.02, 1.22, .235), .012, .05, .005, mat('#050506', 0, 1, 0), rot=Rx(math.pi / 2))
        sc.group(); sc.box((0, -1.6, 2.4), (6, .3, 3), .1, SNOW)
        z0 = 1.62 - .36 * min(1, kn) + 1.7 * (1 - away); M = chars.frame(nrm(V(-.16, .16, -1)), nrm(V(.12, 1, .10)), V(.42, 2.02 - 1.2 * (1 - away), z0)); sk = vary(SKIN_Y, tex=None); hand(sc, M, -1, FIST, sk, size=1.45); ax = -M[:3, 1]; ax = nrm(ax + V(.45, -.55, 0)); o0 = M[:3, 3]; sc.group(); sc.cone(o0, o0 + ax * .5, .23, .25, sk); sc.group(); sc.torus(o0 + ax * .42, .35, .12, vary(LEATHER, col='#3a1f10'), rot=chars.frame(ax, (0, 1, 0), V(0, 0, 0))); sc.cone(o0 + ax * .45, o0 + ax * 5, .42, .80, LEATHER)
        o, d = live(sc, cam); over(f, o); SNOWH[1].draw(f, cam, s.T, np.array([.7, .78, .95]) * .7, 6, .06); return s.out(f, i, exposure=1.35)
sets.SETS['H'] = SetH

# --- K with another contact: "caller": 'tez' = the ambulance number, call accepted
_scr = sets5.SetK.screen
def screen(s, t):
    if s.shot.get('caller') != 'tez': return _scr(s, t)
    mid = SW / 2; sf, c = canvas(SW, SH_); s.bg(c, '#5a1a1c', '#1c0a0c')
    for i in range(3): q = (t * .8 + i / 3) % 1; disc(c, mid, 420, 140 + 120 * q, '#ff9a8a', .22 * (1 - q))
    disc(c, mid, 420, 140, '#f4f6fb'); handset(c, mid, 420, 1.7, '#d8332b'); ctext(c, '103', mid, 700, 130, '#ffffff'); ctext(c, 'Tez yordam', mid, 795, 66, '#ffd0c8'); disc(c, mid, 985, 82, '#e2453c'); handset(c, mid, 985, 1., '#ffffff', True)
    return surf2arr(sf), .62, '#ff8a7a'
sets5.SetK.screen = screen
