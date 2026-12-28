"""Rigs: otaxon, yigit, hands. Units: head radius ~ 1. +z = facing, +y = up."""
from engine import *

# ---------- textures ----------
def _bodom(c, x, y, s, flip=1):
    c.save(); c.translate(x, y); c.scale(s * flip, s)
    c.move_to(0, .5); c.curve_to(-.55, .45, -.5, -.15, -.12, -.35); c.curve_to(.08, -.46, .2, -.6, .34, -.72); c.curve_to(.36, -.4, .5, -.15, .42, .12); c.curve_to(.36, .38, .2, .5, 0, .5); c.close_path()
    c.restore()
def make_textures():
    if 'doppi' in TEX.names: return
    w, h = 1024, 512; sf, c = canvas(w, h)  # one doppi face
    c.set_source_rgba(.95, .93, .87, 1); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for fx, X in ((1, 330), (-1, 694)):
        _bodom(c, X, 205, 215, fx); c.set_line_width(15); c.stroke()
        _bodom(c, X - 4 * fx, 218, 118, fx); c.fill()
        for a in range(9):
            an = a / 9 * 6.283; c.arc(X + math.cos(an) * 132 * .8, 200 + math.sin(an) * 150, 8, 0, 7); c.fill()
    for i in range(9):  # arches along the rim
        x = 57 + i * 114; c.set_line_width(12); c.arc(x, 440, 42, math.pi, 0); c.stroke(); c.arc(x, 432, 11, 0, 7); c.fill()
    c.set_line_width(11); c.move_to(0, 462); c.line_to(w, 462); c.stroke(); c.set_line_width(5); c.move_to(0, 486); c.line_to(w, 486); c.stroke()
    TEX.add('doppi', surf2arr(sf))
    w, h = 1024, 1536; sf, c = canvas(w, h)  # hoodie front: flat kangaroo pocket (x -.8...8, y -.6..1.8)
    X_ = lambda x: (x + .8) / 1.6 * w; Y_ = lambda y: (1.8 - y) / 2.4 * h; pk = [(-.27, .66), (.27, .66), (.47, .24), (.47, .03), (-.47, .03), (-.47, .24)]
    def poly(k=1., dy=0): c.new_path(); [c.line_to(X_(x * k), Y_(.35 + (y - .35) * k + dy)) for x, y in pk]; c.close_path()
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for lw, al in ((30, .05), (18, .08), (9, .13)): poly(); c.set_source_rgba(.22, .23, .30, al); c.set_line_width(lw); c.stroke()
    poly(); c.set_source_rgba(.45, .46, .54, .10); c.fill(); poly(); c.set_source_rgba(.33, .34, .42, .60); c.set_line_width(3.5); c.stroke()
    poly(.93); c.set_source_rgba(.42, .43, .50, .45); c.set_line_width(2.5); c.set_dash([9, 6]); c.stroke(); c.set_dash([])
    for q in (-1, 1):   # hand openings
        for lw, al in ((26, .10), (14, .20), (6, .45)): c.set_source_rgba(.15, .16, .22, al); c.set_line_width(lw); c.move_to(X_(q * .28), Y_(.64)); c.line_to(X_(q * .465), Y_(.255)); c.stroke()
    TEX.add('hood', surf2arr(sf))
    w, h = 256, 256; sf, c = canvas(w, h, '#7a1420')  # jiyak trim
    c.set_source_rgba(*hexa('#e9b64a')); c.rectangle(0, 0, 18, h); c.rectangle(w - 18, 0, 18, h); c.fill()
    for k, (col, r) in enumerate((('#f4e4bd', 92), ('#12315f', 66), ('#e9b64a', 38), ('#7a1420', 18))):
        c.set_source_rgba(*hexa(col))
        for cy in (0, 128, 256): c.move_to(128 - r, cy); c.line_to(128, cy - r * .72); c.line_to(128 + r, cy); c.line_to(128, cy + r * .72); c.close_path(); c.fill()
    TEX.add('jiyak', surf2arr(sf))
    w, h = 512, 256; sf, c = canvas(w, h, '#7d1a26')  # ikat (atlas) sash
    rng = np.random.default_rng(4)
    for x in range(0, w, 4):
        for k, col in enumerate(('#d9b45a', '#1d3f86', '#e8d9b8')):
            ph = (x / 128 + k / 3) % 1; amp = 46 * (1 - abs(ph * 2 - 1)); j = rng.normal(0, 7); c.set_source_rgba(*hexa(col, .95)); c.rectangle(x, 128 - amp + j, 4.5, amp * 2); c.fill()
            c.rectangle(x, 0, 4.5, amp * .6 + j); c.fill()
    TEX.add('ikat', surf2arr(sf))
    w, h = 1024, 1024; sf, c = canvas(w, h)  # old-face wrinkles, planar, face spans x,y in [-1,1]
    X = lambda x: (x + 1) / 2 * w; Y = lambda y: (1 - y) / 2 * h
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    def crease(p, wd, al):
        for ww, aa in ((wd * 3.4, al * .22), (wd * 2, al * .35), (wd, al * .6)):
            c.set_source_rgba(.42, .17, .09, aa); c.set_line_width(ww); c.move_to(X(p[0]), Y(p[1])); c.curve_to(X(p[2]), Y(p[3]), X(p[4]), Y(p[5]), X(p[6]), Y(p[7])); c.stroke()
    for s in (-1, 1):
        for j, dy in enumerate((.13, .02, -.09)): crease([s * .63, .10 + dy * .55, s * .70, .1 + dy * .9, s * .76, .1 + dy * 1.3, s * .83, .09 + dy * 2.0], 5, .55)
        crease([s * .16, -.10, s * .30, -.18, s * .40, -.30, s * .43, -.44], 8, .5)
        crease([s * .20, -.05, s * .30, -.13, s * .42, -.13, s * .54, -.06], 5, .38)
    for y, wd in ((.50, 6), (.60, 5)): crease([-.46, y, -.2, y + .045, .2, y + .045, .46, y], wd, .42)
    for s in (-1, 1): crease([s * .06, .30, s * .05, .36, s * .05, .4, s * .075, .46], 5, .4)
    TEX.add('wrinkle', surf2arr(sf))

SKIN_O = mat('#c8977a', 1, .52, .035, sss=1., b=1.)
SKIN_Y = mat('#d6a488', 1, .5, .035, sss=1., b=.4)
WHITE_HAIR = mat('#ece7dc', 2, .55, .04, a=9, b=.022, sheen=.12, sss=.5)
BLACK_HAIR = mat('#17110e', 2, .4, .06, a=9, b=.03, sheen=.1)
EYEW = mat('#efe6da', 4, .16, .05, a=.60, b=.27, c=-.2, sss=.3)
CHOPON = mat('#182a5c', 3, .62, .04, a=5.4, b=.055, sheen=.55)
CHOPON_AR = mat('#182a5c', 3, .62, .04, a=2.4, b=.045, sheen=.55)
JIYAK = mat('#ffffff', 7, .7, .03, a=1, b=.01, sheen=.3)
SHIRT = mat('#e9e2d2', 7, .8, .02, a=1.2, b=.05, sheen=.15)
VELVET = mat('#0d0c10', 7, .7, .03, a=1, b=.01, sheen=.55, tex='doppi', tm=5)
HOODIE = mat('#e6e6e8', 7, .85, .02, a=.9, b=.11, sheen=.3)
JEANS = mat('#1a1b20', 7, .75, .03, a=1.1, b=.09, sheen=.22)
CAPM = mat('#131317', 7, .6, .04, a=1, b=.015, sheen=.35)
SHOE = mat('#f2f2f2', 0, .4, .05, sheen=.1)

# ---------- hand ----------
POSES = {  # curls (mcp,pip,dip) index..little ; thumb: (out, forward(-z), bend) ; spread
    'relax': dict(f=[(.35, .45, .3), (.42, .5, .35), (.5, .55, .35), (.55, .6, .4)], th=(.62, .35, .25), sp=.07),
    'reach': dict(f=[(.05, .22, .12), (.12, .28, .15), (.2, .32, .18), (.3, .38, .2)], th=(.85, .35, .1), sp=.12),
    'flat': dict(f=[(.10, .14, .1), (.10, .16, .1), (.12, .18, .1), (.16, .2, .12)], th=(.75, .15, .1), sp=.09),
    'pen': dict(f=[(.75, .75, .35), (.95, .95, .5), (1.15, 1.2, .6), (1.25, 1.3, .7)], th=(.38, .95, .35), sp=.03),
    'phone': dict(f=[(.55, .95, .55), (.55, 1.0, .55), (.6, 1.0, .55), (.65, 1.05, .6)], th=(.55, .75, .2), sp=.05),
    'call': dict(f=[(.50, 1.05, .55), (.55, 1.10, .55), (.60, 1.10, .55), (.66, 1.10, .55)], th=(.30, .55, .15), sp=.03),
    'fist': dict(f=[(1.1, 1.3, .8), (1.15, 1.35, .8), (1.2, 1.4, .8), (1.25, 1.4, .8)], th=(.35, .9, .7), sp=.02)}
def mixpose(a, b, t):
    a, b = POSES[a], POSES[b]; L = lambda x, y: tuple(lerp(p, q, t) for p, q in zip(x, y))
    return dict(f=[L(x, y) for x, y in zip(a['f'], b['f'])], th=L(a['th'], b['th']), sp=lerp(a['sp'], b['sp'], t))
def hand(s, M, side, pose, skin, old=False, nail=True, size=1.):
    """wrist at origin, fingers +y, back of hand +z; side=+1 left hand (thumb +x), -1 right hand"""
    if isinstance(pose, str): pose = POSES[pose]
    s.push(M @ Sc(size)); g = s.group(); k = .055; kn = vary(skin, col='#bb8166' if old else '#cf8562')
    s.cone((0, -.22, 0), (0, .10, 0), .135, .15, skin, 0, flat=(1.12, .85))
    s.box((-side * .02, .29, 0), (.225, .22, .095), .09, skin, .12)
    s.ell((side * .13, .20, -.07), (.12, .2, .1), skin, .08, rot=Rz(-side * .35))
    s.ell((-side * .15, .22, -.05), (.09, .19, .09), skin, .08)
    lens = [(.26, .17, .125), (.285, .195, .13), (.265, .18, .125), (.205, .135, .11)]; xs = [.168, .055, -.06, -.168]; ys = [.47, .495, .475, .43]; nails = []
    for i in range(4):
        x = side * xs[i]; p = V(x, ys[i], .012); an = 0; r = (.074, .077, .073, .062)[i]
        sp = side * (1.5 - i) * pose['sp']; ax = V(math.sin(sp), math.cos(sp), 0)
        s.ball(p, r * 1.04, kn if old else skin, .07)
        for j in range(3):
            an += pose['f'][i][j]; d = ax * math.cos(an) + V(0, 0, -1) * math.sin(an); q = p + d * lens[i][j]; r2 = r * (.94 if j < 2 else .86)
            s.cone(p, q, r, r2, skin, .02 if j else .05)
            if j < 2: s.ball(q, r2 * (1.03 if old else 1.0), kn if old else skin, .045)
            if j == 2 and i == 0: itip = q
            if j == 2: nails.append((p + d * lens[i][j] * .85, d, ax * math.sin(an) + V(0, 0, 1) * math.cos(an), r2))
            p, r = q, r2
    out, fw, bd = pose['th']; b = V(side * .16, .10, -.05); d0 = nrm(V(side * math.sin(out) * math.cos(fw * .8), math.cos(out), -math.sin(fw * .8) * .9)); 
    d1 = nrm(d0 + V(-side * bd * .6, .35 * bd, -bd * .35)); d2 = nrm(d1 + V(-side * bd * .7, .4 * bd, -bd * .2))
    p1 = b + d0 * .20; p2 = p1 + d1 * .19; p3 = p2 + d2 * .13
    s.cone(b, p1, .105, .088, skin, .08); s.cone(p1, p2, .086, .078, skin, .03); s.cone(p2, p3, .08, .066, skin, .02)
    tn = nrm(np.cross(d2, V(0, 0, 1)) * side * -1 + V(0, 0, .8)); nails.append((p2 + d2 * .12, d2, tn, .068))
    if old:
        for i, x in enumerate((.10, 0, -.1)): s.cone((side * x * .5, .1, .088), (side * x, .40, .088), .012, .016, vary(skin, col='#b07a66'), .035)
    if nail:
        s.group(); nm = mat(nail if isinstance(nail, str) else '#e2ab90', 0, .3, .06, sss=.6)
        for c, d, n, r in nails:
            y = nrm(d); z = nrm(n - y * n.dot(y)); m = np.eye(4); m[:3, 0] = np.cross(y, z); m[:3, 1] = y; m[:3, 2] = z; m[:3, 3] = c + z * r * .72
            s.add(0, m, (r * .66, r * .85, r * .34), nm, 0, 0, br=r)
    s.pop(); return itip * size, p3 * size

def ik(a, c, l1, l2, pole):
    """2-bone IK -> middle joint, and end clipped to reach"""
    a, c = np.asarray(a, float), np.asarray(c, float); v = c - a; d = np.linalg.norm(v); m = (l1 + l2) * .995
    if d > m: c = a + v / d * m; d = m
    u = nrm(c - a); x = (l1 * l1 - l2 * l2 + d * d) / (2 * d); h = math.sqrt(max(l1 * l1 - x * x, 0)); p = np.asarray(pole, float); p = nrm(p - u * p.dot(u)); return a + u * x + p * h, c
def frame(y, z, o):
    y = nrm(np.asarray(y, float)); z = np.asarray(z, float); z = nrm(z - y * z.dot(y)); m = np.eye(4); m[:3, 0] = np.cross(y, z); m[:3, 1] = y; m[:3, 2] = z; m[:3, 3] = o; return m

# ---------- head ----------
BROW = 1.   # thinner brows for women and children (sets7)
FACE = dict(blink=0., brow=0., brow_in=0., smile=0., mouth=0., gx=0., gy=0., squint=0.)
def head(s, M, who='otaxon', **e):
    e = {**FACE, **e}; old = who == 'otaxon'; sm_, bl = e['smile'], e['blink']; s.push(M); wob = e.get('wob', 0.)
    sk = SKIN_O if old else SKIN_Y
    if old: sk = vary(sk, tex='wrinkle', tm=1, ta=lerp(.40, .95, sm_))
    F_ = lambda cx, cy, **k: vary(sk, uv=(.5, .5, .5 + cx / 2, .5 + cy / 2), **k)   # face-planar wrinkle uv
    blush = '#c97a64' if old else '#d88f78'
    s.group()
    s.ell((0, .16, -.04), (.86, .98, .92), F_(0, .16))
    if old: s.ell((0, -.42, .16), (.68, .60, .68), F_(0, -.42), .3)
    else: s.ell((0, -.38, .20), (.59, .58, .59), F_(0, -.4), .34); s.ell((0, -.82, .50), (.21, .14, .17), F_(0, -.86), .28)
    ch = sm_ * .13
    for q in (-1, 1):
        s.ell((q * (.43 if old else .40), -.17 + ch, (.66 if old else .62) + ch * .35), (.27, .23, .22), F_(q * .43, -.17 + ch, col=blush), .24)
        s.ell((q * .33, .33 + e['brow'] * .03, .72), (.26, .11, .13), F_(q * .33, .33), .26)
        s.ell((q * .355, .10, 1.02), (.235, .17, .22), F_(q * .355, .10, a=0), .16, 1)
        s.ell((q * .90, .02, -.05), (.10, .24, .17), vary(sk, tex=None, col='#c58a70'), .06, rot=Ry(q * .35) @ Rx(-.12)); 
        s.ell((q * .985, .03, .02), (.05, .14, .085), vary(sk, tex=None, a=0), .05, 1, rot=Ry(q * .35))
    # nose
    r = 1. if old else .88; nc = '#c57a62' if old else '#d69378'
    nz = 0 if old else -.115; s.cone((0, .20, .86), (0, -.08, 1.07 + nz), .085 * r, .125 * r, F_(0, .1), .14)
    s.ell((0, -.13, 1.10 + nz), (.165 * r, .15 * r, .155 * r), F_(0, -.13, col=nc), .09)
    for q in (-1, 1): s.ell((q * .135 * r, -.165, 1.0 + nz * .8), (.095 * r, .085 * r, .12 * r), F_(q * .13, -.16, col=nc), .06)
    for q in (-1, 1): s.ell((q * .075 * r, -.245, 1.10 + nz), (.036, .03, .05), mat('#4a1d12'), .03, 1)
    # mouth
    my = -.52 if old else -.54; op = e['mouth']; wd = (.20 if old else .215) + .10 * sm_; lipc = '#b3614a' if old else '#c98a78'
    if op > .02 or sm_ > .25:
        o = max(op, sm_ * .45); s.ell((0, my - .015 + sm_ * .02, .93), (wd * 1.05, .045 + .11 * o, .22), vary(sk, tex=None, col='#5a1a14', a=1), .04, 1)
    lz = .80 if old else .725
    if sm_ > .4 or op > .3: s.group(); s.ell((0, my + .062, .83), (wd * .82, .055, .10), mat('#e9e0d2', 0, .3, .05, sss=.3)); sk_ = sk
    s.group() if False else None
    a = lerp(.34 if old else max(.10, .32 - .26 * e['brow_in']), .75, sm_); ra = wd / math.sin(a)   # lip arc: gentle smile curve
    if old:
        s.arc((0, my - .035 - .085 * op + ra * math.cos(a) * 1. + ra * (1 - math.cos(a)) - .035 - .03 * sm_, lz + .03), ra, .052 if old else .040, a, vary(sk, tex=None, col=lipc), .05, rot=Rz(math.pi) @ Rx(.0))
    else:
        lm = vary(sk, tex=None, col=lipc); sd = e['brow_in']; cv = .050 * sm_ - .010 * sd + .012; op_ = .5 * op
        s.ell((0, my - .040 - .08 * op_, lz + .035), (wd * .74, .048, .085), lm, .05)
        for q in (-1, 1): s.ell((q * wd * .33, my + .034, lz + .040), (wd * .46, .034, .075), lm, .05, rot=Rz(-q * .16))
        pts = [V(x * wd * 1.02, my + cv * abs(x) ** 1.7 - (.012 if x == 0 else 0), lz + .06) for x in (-1, -.55, 0, .55, 1)]; rr = [.004, .010 + .05 * op_, .011 + .09 * op_, .010 + .05 * op_, .004]
        for a_, b_, r1, r2 in zip(pts, pts[1:], rr, rr[1:]): s.cone(a_, b_, r1, r2, vary(sk, tex=None, col='#5b2a22', a=1), .014, 1, flat=(1, 9))
    # eyelids
    sq = max(e['squint'], sm_ * .75)
    for q in (-1, 1):
        c = (q * .355, .10, .765); lidc = vary(sk, tex=None, col='#b98468' if old else '#d4a086'); s.group()
        up = lerp(lerp((.46 if old else .56) + .10 * e['brow'], .60, sq), -.22, bl) + e['gy'] * (.35 if old else .22) * (1 - bl); lo = lerp(lerp(-.46, .20, sq), -.30, bl)
        s.lid(c, .252, up, True, lidc, 0, .03, roll=-q * (.10 if old else .03)); s.lid(c, .247 if old else .233, lo, False, lidc, .02, .03, roll=q * .06)
        if not old: s.group(); m = T(*c) @ Rx(-up) ; s.add(3, m, (.246, .012), mat('#120c0a'), 0, 0, br=.27)
        s.group(); g = T(*c) @ Ry(e['gx'] * .55) @ Rx(-e['gy'] * .45); s.add(0, g, (.225, .225, .225), vary(EYEW, iris='#5b3a1e' if old else '#3a2212', c=e.get('cat', -.17)), 0, 0, br=.225)
    # brows
    hm = WHITE_HAIR if old else BLACK_HAIR; by = .385 + .13 * e['brow'] + .05 * sm_ * old
    for q in (-1, 1):
        s.group(); t = 1. if old else .52 * BROW; bi = e['brow_in'] + (.35 if old else .1) + .50 * sm_ * old
        bz = 0 if old else -.035; p0 = V(q * .13, by - .01 + .10 * bi, 1.005 + bz); p1 = V(q * .34, by + .055 + .02 * bi + .04 * e['brow'], .985 + bz); p2 = V(q * (.60 if old else .57), by - .045 - .03 * bi, .80)
        hb = vary(hm, a=6, b=.012, c=q * 3 + 9)
        s.cone(p0, p1, .058 * t, .088 * t, hb, 0); s.cone(p1, p2, .088 * t, .034 * t, hb, .08)
        if old: s.cone(p1 + V(q * .02, -.01, .03), p1 + V(q * .20, -.075, .035), .055, .02, hb, .03); s.cone(p0 + V(q * .05, 0, .02), p0 + V(q * .17, .075, .03), .05, .02, hb, .03)
    if old:
        beard(s, sm_, op, wob); hs = vary(WHITE_HAIR, a=5, b=.03)
        s.group()
        for q in (-1, 1): s.cone((q * .82, .5, -.25), (q * .80, .05, -.32), .13, .1, hs, .1)
        s.ell((0, .10, -.42), (.84, .66, .60), hs, .1)
        dm = vary(VELVET, uv=(1 / 1.70, 1 / .66, .5, .36)); s.group(); s.push(T(0, .90, -.06) @ Rx(-.10)); s.tbox((0, 0, 0), (.865, .42, .885), .26, .85, dm); s.box((0, -.72, 0), (1.5, .46, 1.5), .01, vary(dm, a=0), .035, 1); s.pop()
    else:
        s.group(); hs = vary(BLACK_HAIR, a=8, b=.02)
        s.ell((0, .06, -.30), (.885, .74, .75), hs)
        for q in (-1, 1): s.cone((q * .775, .62, .12), (q * .80, .10, .20), .13, .06, hs, .16)
        cap(s)
    s.pop()
def beard(s, sm_, op, wob):
    s.group(); L = lambda i, **k: vary(WHITE_HAIR, c=i * 7.3, **k); dy = -.09 * op
    s.cone((0, -.78 + dy, .50), (wob * .1, -1.42 + dy, .74), .50, .20, L(0, a=9), 0, flat=(1.12, .82))
    for q in (-1, 1): # sides along the jaw
        s.cone((q * .83, .52, .06), (q * .84, -.10, .20), .085, .12, L(5 + q, a=6), .1)
        s.cone((q * .82, -.12, .20), (q * .62, -.70 + dy, .42), .13, .27, L(1 + q, a=6), .12); s.ell((q * .47, -.62 + dy * .6, .60), (.27, .27, .22), L(3 + q, a=5), .14)
    rows = [(.80, -.42, .28, .60, -1.02, .55, .15), (.64, -.60, .55, .44, -1.24, .72, .16), (.45, -.74, .76, .30, -1.42, .84, .16), (.24, -.80, .90, .14, -1.60, .90, .15)]
    for i, (x, y, z, x2, y2, z2, r) in enumerate(rows):
        for q in (-1, 1):
            a = V(q * x, y + dy * .7, z); b = V(q * x2 + wob * .06, y2 + dy, z2); m = (a + b) / 2 + V(q * .07, 0, .07)
            s.cone(a, m, r * .85, r, L(i * 2 + q + 10, a=3.2), .09); s.cone(m, b, r, .055, L(i * 2 + q + 10, a=3.2), .06)
    s.cone((0, -.72 + dy, .86), (0, -1.25 + dy, 1.0), .11, .15, L(30, a=3.2), .05); s.cone((0, -1.25 + dy, 1.0), (wob * .08, -1.72 + dy, .93), .15, .06, L(30, a=3.2), .06)
    s.group()   # moustache
    for q in (-1, 1):
        u = sm_ * .05; p = [V(q * .055, -.335, 1.03), V(q * .25, -.40 + u * .4, 1.0), V(q * .47, -.52 + u, .86), V(q * .63, -.70 + u * 1.5, .70)]
        s.chain(p, [.088, .115, .092, .02], L(40 + q, a=6, b=.012), .09); s.cone(V(q * .12, -.345, 1.055), V(q * .40, -.52 + u, .96), .07, .04, L(40 + q, a=6, b=.012), .07)
def cap(s):
    s.push(T(0, .16, 0) @ Rx(-.13)); s.group(); s.ell((0, .42, -.10), (.925, .74, .95), CAPM); s.box((0, -.16, 0), (2, .55, 2), .02, vary(CAPM, a=0), .02, 1)
    s.torus((0, .42, -.10), .92, .03, CAPM, .03, scale=(1, 1, 1.02)); s.ball((0, 1.16, -.10), .055, CAPM, .02)
    for a in (0, math.pi / 3, -math.pi / 3): s.arc((0, .42, -.10), .93, .010, 1.45, CAPM, .012, rot=Ry(a), scale=(1, .795, 1.0))
    s.group(); s.ell((0, .44, .84), (.70, .045, .60), CAPM, rot=Rx(.16) ); s.box((0, .5, -.35), (1.2, .5, .85), .01, vary(CAPM, a=0), .02, 1); s.pop()

# ---------- otaxon, seated ----------
def otaxon(s, M=np.eye(4), t=0., yaw=0., pitch=0., tilt=0., lean=0., rh=None, lh=None, rpose='relax', lpose='flat', rframe=None, lframe=None, rM=None, lM=None, lpole=None, legs=True, breath=None, **face):
    """rh/lh = wrist targets in body space (his right = -x). frames: (finger dir, back-of-hand dir)"""
    br = math.sin(t * 2 * math.pi / 3.6) if breath is None else breath
    if 'blink' not in face:
        ph = (t + .9) % 3.7; face['blink'] = max(0, 1 - abs(ph - .1) / .1) if ph < .2 else 0
    s.push(M @ Rx(lean)); tr = 1 + .012 * br; s.group()
    s.cone((0, .55, -.05), (0, 2.42 + .025 * br, -.10), 1.52, 1.02 * tr, CHOPON, 0, flat=(1.0, .80))
    s.ell((0, 2.78 + .03 * br, -.14), (1.34, .50, .74), vary(CHOPON, a=5.4), .35)
    s.cone((0, 3.0, -.10), (0, 3.55, .0), .46, .42, vary(SKIN_O, tex=None), .0)
    # shirt V + lapels
    s.group(); s.ell((0, 2.25 + .03 * br, .30), (.56, 1.05, .60), SHIRT)
    s.group(); fz = .02 * br
    for q in (-1, 1):
        pts = [V(q * .50, 3.38, -.34), V(q * .60, 3.10, .30), V(q * .44, 2.55, .76 + fz), V(q * .20, 1.90, 1.02 + fz), V(-q * .02, 1.15, 1.18)]
        for i in range(4): s.cone(pts[i], pts[i + 1], .15, .15, vary(JIYAK, tex='jiyak', tm=1, uv=(3.0, 1.6, .5, i * .37), wrap=1), .03, flat=(1.25, .55), up=(q * .35, .25, 1))
    s.group(); s.torus((0, 1.05, -.04), 1.42, .17, mat('#ffffff', 8, .6, .04, a=2, b=.02, c=1, tex='ikat', tm=2, uv=(.6, 2.2, 0, .5), wrap=1, sheen=.3), scale=(.98, 1.1, .81))
    if legs:
        s.group()
        for q in (-1, 1): s.cone((q * .7, .42, .3), (q * 1.95, .40, .95), .52, .44, vary(CHOPON, c=0, a=2.2)); s.cone((q * 1.95, .38, .95), (q * .2, .30, 1.55), .42, .28, mat('#20222c', 7, .8, a=1, b=.06), .15)
    for q, tgt, pose, fr in ((-1, rh, rpose, rframe), (1, lh, lpose, lframe)):
        sh = V(q * 1.16, 2.78 + .035 * br, -.10); tgt = V(q * .75, 1.52, 1.75) if tgt is None else np.asarray(tgt, float); fr = fr or ((-q * .55, -.12, .85), (0, 1, .12))
        XM = rM if q < 0 else lM
        if XM is not None:   # hand matrix given explicitly (e.g. gripping the phone)
            d = V(0, 1, 0)
            for _ in range(4): el, wr = ik(sh, XM[:3, 3] - d * .12, 1.42, 1.38, lpole if lpole and q > 0 else (q, -.75, -.05)); d = nrm(wr - el)
        else: el, wr = ik(sh, tgt, 1.42, 1.38, (q * .9, -.8, -.25)); d = nrm(wr - el)
        s.group()
        s.cone(sh, el, .50, .42, CHOPON_AR, 0); e2 = wr - d * .10; s.cone(el, e2, .42, .335, vary(CHOPON_AR, a=2.2), .12)
        s.group(); tq = frame(d, (0, 0, 1), e2 + d * .0); s.add(4, tq, (.10, .375, .05), vary(JIYAK, tex='jiyak', tm=2, uv=(.96, 4.6, 0, .5), wrap=1), 0, 0, br=.4)
        s.group(); s.cone(e2, wr + d * .10, .22, .2, SHIRT)
        hand(s, XM if XM is not None else frame(fr[0], fr[1], wr + d * .12), q, pose, vary(SKIN_O, tex=None), old=True, size=1.12)
    s.push(T(0, 4.28 + .03 * br, .16) @ Ry(yaw) @ Rx(pitch) @ Rz(tilt)); head(s, np.eye(4), 'otaxon', wob=yaw * .4, **face); s.pop(); s.pop()

def smartphone(s, M):
    s.push(M); s.group(); s.box((0, 0, 0), (.215, .44, .035), .03, mat('#15171c', 0, .25, .08)); s.group(); s.box((0, 0, .026), (.195, .42, .013), .01, mat('#a9d4ff', 6, emi=1.5)); s.group()
    for x in (.10, .02): s.cyl((x - .16, .34, -.035), .012, .035, .008, mat('#2a2e38', 0, .15, .1), rot=Rx(math.pi / 2))
    s.pop()

# ---------- yigit, walking ----------
def yigit(s, M=np.eye(4), ph=0., yaw=0., pitch=.05, stride=.95, still=False, phone_=False, lower=0., t=0., legs=True, rM=None, lM=None, ear=False, hood=False, **face):
    """ph = walk phase in cycles; faces +z; travels 2*stride*... per cycle (foot-locked)"""
    TA = 2 * math.pi; s.push(M); bob = -.06 * math.cos(2 * TA * (ph - .07)); sway = .05 * math.sin(TA * ph); hipy = 3.31 + bob; rot = .13 * math.sin(TA * ph + math.pi / 2)
    if still: bob = .02 * math.sin(t * 1.9); hipy = 3.31 + bob; sway = .035 * math.sin(t * .8); rot = .03 * math.sin(t * .6)
    L1, L2 = 1.52, 1.50; s.ns = 0
    def foot(p):
        if still: return (.10 if p == ph else -.06), 0, 0
        p %= 1.
        if p < .6: u = p / .6; z = lerp(stride, -stride, u); y = 0; a = lerp(-.32, 0, smooth(0, .16, u)) + .62 * smooth(.66, 1, u); y = .16 * smooth(.66, 1, u) ** 1.3
        else: u = (p - .6) / .4; uu = u * u * (3 - 2 * u); z = lerp(-stride, stride, uu); y = .16 * (1 - smooth(0, .3, u)) + .42 * math.sin(math.pi * u) ** 1.1; a = lerp(.62, -.32, smooth(.05, .85, u))
        return z, y, a
    for q, p in ((-1, ph), (1, ph + .5)) if legs else ():
        z, y, a = foot(p); hip = V(q * .30 + sway, hipy, 0 if still else q * -.09 * math.sin(TA * ph + math.pi / 2)); ank = V(q * .24, y + .36, z - .12)
        kn, ank = ik(hip, ank, L1, L2, (q * .1, 0, 1)); s.group()
        s.cone(hip, kn, .37, .29, vary(JEANS, c=0), 0); s.cone(kn, ank + V(0, .05, 0), .31, .235, JEANS, .1); s.torus(ank + V(0, .10, 0), .20, .075, JEANS, .06)
        s.push(T(*ank) @ Rx(a)); s.group(); s.ell((0, -.16, .30), (.225, .17, .46), SHOE); s.ell((0, -.05, .0), (.21, .22, .24), SHOE, .1); s.cyl((0, -.285, .20), .06, 1., .05, mat('#dcdcdc', 0, .5, .04), .02, scale=(.235, 1, .52))
        for i in range(3): s.group() if i == 0 else 0; s.cone((-.10, .02 - i * .055, .16 + i * .10), (.10, .02 - i * .055, .16 + i * .10), .02, .02, mat('#b9bcc4'))
        s.pop()
    Mt = T(sway, hipy, 0) @ Ry(-rot) @ Rx(.05); s.push(Mt); s.group()
    s.cone((0, .02, 0), (0, 1.55, -.02), .76, .66, vary(HOODIE, tex='hood', tm=1, uv=(1 / 1.6, 1 / 2.4, .5, .62 / 2.4)), 0, flat=(1, .80)); s.cyl((0, -.22, 0), .22, .80, .08, vary(HOODIE, tex='hood', tm=1, uv=(1 / 1.6, 1 / 2.4, .5, .38 / 2.4)), .12, scale=(1, 1, .92)); s.ell((0, 1.62, -.04), (.90, .42, .52), HOODIE, .3)
    s.torus((0, -.42, 0), .69, .11, vary(HOODIE, id=8, a=9, b=.012), .05, scale=(1, 1, .92))   # hem; the kangaroo pocket is stitched on in the 'hood' texture
    s.group(); s.torus((0, 2.02, -.10), .50, .19, HOODIE, 0, rot=Rx(.35), scale=(1, 1, .95)); s.ell((0, 1.98, -.52), (.52, .38, .32), HOODIE, .15)
    s.group()
    for q in (-1, 1): s.chain([V(q * .16, 1.84, .43), V(q * .18, 1.5, .62), V(q * .17, 1.18, .62)], [.025, .025, .028], mat('#cfd0d4', 0, .7))
    s.group(); s.cone((0, 1.75, -.03), (0, 2.4, .04), .30, .29, vary(SKIN_Y, tex=None))
    for q in (-1, 1):
        an = .46 * math.sin(TA * ph + (0 if q > 0 else math.pi) + math.pi / 2) * -1 * -1; an = .05 * math.sin(t * 1.1 + q) if still else an; sh = V(q * .84, 1.66 + (.02 * math.sin(t * 1.9) if still else 0), -.04); u = V(q * .16, -math.cos(an), math.sin(an)); el = sh + nrm(u) * 1.02; fa = an + .30 + .22 * max(0, math.sin(an) * 1.6)
        f = V(q * -.02, -math.cos(fa), math.sin(fa)); wr = el + nrm(f) * .92
        if phone_ and q < 0:   # phone held up in front of the chest, screen to the face
            pc = V(-.20 + .02 * math.sin(t * 1.3), 1.78 - .5 * lower + .015 * math.sin(t * 2.1), 1.28); py = nrm(V(.10, .80, .60)); pz = nrm(V(.10, .62, -.80)); PM = frame(py, pz, pc); fd = nrm(V(.42, .74, .30)); bk = nrm(V(-.34, -.42, .84)); hM = frame(fd, bk, V(0, 0, 0)); hw = pc - fd * .36 + bk * .13 - py * .10
            el, wr = ik(sh, hw - nrm(V(.35, .5, .6)) * .10, 1.02, .92, (-.55, -1, -.25)); f = nrm(wr - el)
        if ear and q < 0:   # smartphone at his right ear, rigid with the head
            Hm = T(0, 3.02, .10) @ Ry(rot + yaw) @ Rx(pitch); k_ = 1.10 if hood else 1.; PM = Hm @ frame((.10, .90, -.42), (.98, -.08, .10), V(-.90 * k_, -.27, .12)); fd = nrm(V(.10, .60, .78)); bk = nrm(V(-.97, .04, .10)); hM = frame(fd, bk, V(0, 0, 0)); hM[:3, 3] = V(-.90 * k_, -.27, .12) - V(.10, .90, -.42) * .10 - fd * .30 + hM[:3, 2] * .125; hM = Hm @ hM; f = V(0, 1, 0)
            for _ in range(4): el, wr = ik(sh, hM[:3, 3] - f * .16, 1.02, .92, (-.8, -.9, .15)); f = nrm(wr - el)
        XM = rM if q < 0 else lM
        if XM is not None:   # hand matrix given in body space (seated: hands on the table)
            XM = np.linalg.inv(Mt) @ XM; f = V(0, 1, 0)
            for _ in range(4): el, wr = ik(sh, XM[:3, 3] - f * .16, 1.02, .92, (q * .35, -.8, -.6)); f = nrm(wr - el)
        s.group(); s.cone(sh, el, .33, .265, HOODIE); s.cone(el, wr, .265, .20, HOODIE, .1); s.group(); s.torus(wr, .15, .075, vary(HOODIE, id=8, a=7, b=.012), 0, rot=frame(f, (0, 0, 1), V(0, 0, 0)))
        HM = frame(f, (q, 0, .15), wr + nrm(f) * .16); hp = mixpose('relax', 'fist', .3)
        if phone_ and q < 0: hM[:3, 3] = hw; HM = hM; hp = 'call'; smartphone(s, PM)
        if ear and q < 0: HM = hM; hp = 'call'; smartphone(s, PM)
        if XM is not None: HM = XM; hp = 'flat'
        if q > 0: s.group(); s.add(4, frame(f, (0, 0, 1), wr + nrm(f) * .13), (.05, .165, .02), mat('#0c0c0e', 0, .3, .06), 0, 0, br=.2)
        hand(s, HM, q, hp, vary(SKIN_Y, tex=None), size=.80)
    if hood:   # begona: faceless figure, hood up
        s.push(T(0, 3.02, .10) @ Ry(rot + yaw) @ Rx(pitch) @ Sc(.88)); s.group(); dk = mat('#020203', 7, .95, .0); s.ell((0, .10, -.12), (1.0, 1.16, 1.02), HOODIE); s.cone((0, .9, -.2), (0, 1.18, -.42), .42, .16, HOODIE, .3); s.ell((0, -.75, -.05), (.80, .55, .70), HOODIE, .3); s.ell((0, .0, .86), (.66, .86, .74), HOODIE, .10, 1)
        s.torus((0, .0, .52), .74, .085, vary(HOODIE, id=8, a=9, b=.012), .05, rot=Rx(math.pi / 2 - .08), scale=(.94, 1, 1.17)); s.group(); s.ell((0, -.02, .10), (.74, .90, .50), dk); s.pop(); s.pop(); s.pop(); return
    s.push(T(0, 3.02, .10) @ Ry(rot + yaw) @ Rx(pitch) @ Sc(.80)); head(s, np.eye(4), 'yigit', **{**dict(blink=0), **face}); s.pop(); s.pop(); s.pop()

# ---------- push-button phone (face +z, top +y, centre at origin; half size .30 x .66 x .085) ----------
from PIL import ImageFont
FONTD = '/usr/share/fonts/truetype/google-fonts/'
def ctext(c, txt, x, y, size, col, font='Montserrat', bold=True, align='c'):
    c.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size); e = c.text_extents(txt)
    c.set_source_rgba(*hexa(col)); c.move_to(x - (e.x_advance / 2 if align == 'c' else 0), y); c.show_text(txt)
def screen_tex(state='idle', name='O‘g‘lim', p=0., clock='19:40'):
    sf, c = canvas(480, 420); g = cairo.LinearGradient(0, 0, 0, 420)
    if state == 'ring': cols = ('#8fd0ff', '#3f8fe0')
    elif state == 'talk': cols = ('#b8e6c4', '#58b37c')
    else: cols = ('#23384a', '#16222d')
    for i, k in enumerate(cols): g.add_color_stop_rgba(i, *hexa(k))
    c.set_source(g); c.paint(); ink = '#ffffff' if state == 'idle' else '#0b2140'
    if state == 'idle': ctext(c, clock, 240, 235, 110, '#9fc3da')
    else:
        ctext(c, name, 240, 175, 100, ink); c.set_source_rgba(*hexa(ink)); c.set_line_width(26); c.set_line_cap(cairo.LINE_CAP_BUTT)
        c.save(); c.translate(240, 300); c.rotate(-.6 + .25 * math.sin(p * 40) * (state == 'ring')); c.new_path(); c.arc(0, 40, 62, math.pi * 1.2, math.pi * 1.8); c.stroke()
        for q in (-1, 1): c.save(); c.translate(q * 52, 8); c.rotate(q * .62); c.rectangle(-20, -20, 40, 42); c.fill(); c.restore()
        c.restore()
        if state == 'ring':
            c.set_line_width(12)
            for i in range(3):
                a = clamp(((p * 2 - i * .25) % 1) * 2) ; c.set_source_rgba(*hexa(ink, .25 + .75 * (a > .5)))
                for q in (-1, 1): c.new_path(); c.arc(240 + q * 70, 300, 34 + i * 30, *((-.6, .6) if q > 0 else (math.pi - .6, math.pi + .6))); c.stroke()
    TEX.add('screen', surf2arr(sf))
def _keys():
    if 'keys' in TEX.names: return
    sf, c = canvas(512, 768); L = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '*', '0', '#']
    for i, k in enumerate(L): ctext(c, k, 512 * (.5 + (i % 3 - 1) * .32), 768 * (.125 + (i // 3) * .25) + 40, 108, '#f3efe4', 'Inter')
    TEX.add('keys', surf2arr(sf))
def phone(s, M, glow=0., keylight=0.):
    _keys(); s.push(M); s.group(); body = mat('#23262e', 0, .32, .06, sheen=.05)
    s.box((0, 0, 0), (.30, .66, .085), .075, body); s.box((0, .30, .085), (.262, .262, .05), .03, mat('#0a0b0e', 0, .15, .06), 0)
    s.group(); s.box((0, .305, .1), (.225, .195, .040), .012, mat('#ffffff', 6, tex='screen', tm=1, uv=(1 / .45, 1 / .39, .5, .5), emi=.35 + 1.5 * glow))
    s.group(); s.box((0, -.01, .085), (.085, .042, .03), .028, mat('#b9bdc6', 0, .3, .08))
    for q, cc in ((-1, '#2f9e54'), (1, '#c23a34')): s.box((q * .19, -.01, .085), (.075, .038, .03), .028, mat(cc, 0, .35, .06, emi=.08 + .35 * keylight))
    s.group(); em = .05 + .5 * keylight
    for i in range(12):
        x, y = (i % 3 - 1) * .18, -.155 - (i // 3) * .125; s.box((x, y, .085), (.077, .046, .028), .026, mat('#3a3f4a', 0, .4, .05, tex='keys', tm=1, uv=(1 / .5625, 1 / .5, .5 + x / .5625, .5 + (y + .3425) / .5), emi=em))
    s.pop()
make_textures(); screen_tex()
