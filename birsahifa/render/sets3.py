"""Added 2026-12-24 (evening): set M (chat on the phone), set B extras (friend "Do'st", two people, split screen), end animation (a 3-D hand presses the subscribe button)."""
from sets2 import *
import sets, sets2, chars
from sets import _BG
# =============== M: chat screen in his hand ===============
BG0, BG1, HEAD, ME, HIM, INP = '#171a2e', '#0f1120', '#262a48', '#ff7d5c', '#343a5e', '#2b3052'
def wrap(c, txt, size, mw):
    c.select_font_face('Montserrat', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size); L = ['']
    for w in txt.split(' '):
        q = (L[-1] + ' ' + w) if L[-1] else w
        if L[-1] and c.text_extents(q).x_advance > mw: L.append(w)
        else: L[-1] = q
    return L
class SetM(SetP):
    """chat: {"name", "date", "old": [[side, text]], "msgs": [[t, "me"|"him", text]], "type": [[t0, t1, text]], "del": [t0, t1], "typing": [t0, t1], "pulse": t, "tap": t}. Times from the shot's start; "type" with t1 <= 0 is already written."""
    def __init__(s, shot): shot.setdefault('ui', [[0, 'chat']]); super().__init__(shot); s.ch = shot['chat']
    def draft(s, t):
        d = ''
        for a, b, x in s.ch.get('type', []):
            if t >= a: d += x[:int(math.ceil(len(x) * clamp((t - a) / max(b - a, .01))))] if b > 0 else x
        if s.ch.get('del'):
            a, b = s.ch['del']
            if t >= a:
                base = ''.join(x for q, b_, x in s.ch['type'] if q < a); after = d[len(base):]; d = base[:int(round(len(base) * (1 - clamp((t - a) / (b - a)))))] + after
        sent = [m[0] for m in s.ch.get('msgs', []) if m[1] == 'me']
        if sent and t >= sent[-1]: d = ''
        return d
    def screen(s, t):
        C = s.ch; sf, c = canvas(SW, SH_); s.bg(c, BG0, BG1)
        d = s.draft(t); size = 58; L = wrap(c, d, size, 500) if d else ['']; bh = 104 + 70 * (len(L) - 1); base = 880; top = base - bh
        # messages, bottom up
        items = [(1., a, b) for a, b in C.get('old', [])] + [(ease_out_back((t - m[0]) / .28), m[1], m[2]) for m in C.get('msgs', []) if t >= m[0]]; y = top - 34
        ty = C.get('typing')
        if ty and ty[0] <= t < ty[1]: items.append((ease_out_back((t - ty[0]) / .25), 'him', None))
        for k, who, x in reversed(items):
            ls = wrap(c, x, 54, 470) if x else []; w = max([c.text_extents(q).x_advance for q in ls] or [130]) + 72; h = 62 * max(1, len(ls)) + 46; y -= h * clamp(k); X = SW - 34 - w if who == 'me' else 34
            c.save(); c.translate(X + (w if who == 'me' else 0), y + h); c.scale(max(k, .01), max(k, .01)); c.translate(-X - (w if who == 'me' else 0), -y - h); box(c, X, y, w, h, 40, ME if who == 'me' else HIM)
            for i, q in enumerate(ls): ctext(c, q, X + 36, y + 70 + 62 * i, 54, '#2a0f08' if who == 'me' else '#f2f4ff', align='l')
            if not x:
                for i in range(3): disc(c, X + 60 + i * 42, y + h / 2 - 9 * max(0, math.sin(t * 9 - i * .9)), 12, '#aeb6e6')
            c.restore(); y -= 22 * clamp(k)
        if C.get('date') and y - 74 > 190: box(c, SW / 2 - 150, y - 74, 300, 62, 31, '#ffffff', .10); ctext(c, C['date'], SW / 2, y - 31, 36, '#b9c0e8')
        # header
        box(c, 0, 0, SW, 190, 1, HEAD); person(c, 105, 118, 54, '#3f8f6a', '#f3d9b0'); ctext(c, C.get('name', 'Do‘stim'), 185, 122, 56, '#ffffff', align='l'); on = ty and ty[0] <= t < ty[1]; ctext(c, 'yozmoqda...' if on else 'onlayn', 187, 166, 34, '#ffb49c' if on else '#8f97c4', align='l')
        # composer
        box(c, 24, top, 560, bh, 46, INP)
        for i, q in enumerate(L):
            if d: ctext(c, q, 58, top + 72 + 70 * i, size, '#ffffff', align='l')
        if not d: ctext(c, 'Xabar yozing', 66, top + 70, 48, '#6d75a6', align='l')
        if (t * 1.7) % 1 < .55 or d and (t * 9) % 1 < .5: c.set_font_size(size); cx = 60 + (c.text_extents(L[-1]).x_advance if d else -8); c.set_source_rgba(*hexa('#ff9d80')); c.rectangle(cx, top + 24 + 70 * (len(L) - 1), 6, 60); c.fill()
        pu = C.get('pulse'); k = 1 + (.09 * math.sin((t - pu) * 9) if pu is not None and t > pu else 0); tp = C.get('tap', -9); k *= 1 - .22 * math.exp(-((t - tp) / .07) ** 2); c.save(); c.translate(648, base - 52); c.scale(k, k); disc(c, 0, 0, 54, ME if d or abs(t - tp) < .3 else '#4a5180'); c.set_source_rgba(1, 1, 1, 1); c.set_line_width(11); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(0, 24); c.line_to(0, -22); c.move_to(-20, -3); c.line_to(0, -24); c.line_to(20, -3); c.stroke(); c.restore()
        if 0 <= t - tp < .4: q = (t - tp) / .4; disc(c, 648, base - 52, 54 + 90 * q, '#ffffff', .6 * (1 - q))
        # keyboard
        box(c, 0, 905, SW, 700, 1, '#1e2138'); rows = ('qwertyuiop', 'asdfghjkl', 'zxcvbnm'); last = d[-1:].lower() if d else ''; dl = C.get('del'); act = any(a <= t <= b for a, b, _ in C.get('type', []))
        for r, ks in enumerate(rows):
            w = 70; x0 = (SW - w * len(ks)) / 2
            for i, ch in enumerate(ks): hot = act and ch == last; box(c, x0 + i * w + 5, 930 + r * 118, w - 10, 100, 14, '#ff9d80' if hot else '#363b5f'); ctext(c, ch, x0 + i * w + w / 2, 996 + r * 118, 46, '#ffffff')
        hot = dl and dl[0] - .05 <= t <= dl[1]; box(c, SW - 105, 1166, 95, 100, 14, '#ff5a4a' if hot else '#4a5180'); c.set_source_rgba(1, 1, 1, 1); c.set_line_width(8); c.move_to(SW - 78, 1216); c.line_to(SW - 38, 1216); c.move_to(SW - 60, 1198); c.line_to(SW - 78, 1216); c.line_to(SW - 60, 1234); c.stroke(); box(c, 160, 1284, 400, 96, 14, '#363b5f')
        return surf2arr(sf), 1.12, '#8f9bff'
sets.SETS['M'] = SetM

# =============== B extras: shot["who"] = "dost" | "two" | "split" ===============
_yigit = chars.yigit
def dost(sc, *a, **k):
    """the friend: green hoodie, mustard cap"""
    keep = chars.HOODIE, chars.CAPM, chars.JEANS; chars.HOODIE = vary(keep[0], col='#2f7d5b'); chars.CAPM = vary(keep[1], col='#c98a1e'); chars.JEANS = vary(keep[2], col='#4a3a2c')
    try: _yigit(sc, *a, **k)
    finally: chars.HOODIE, chars.CAPM, chars.JEANS = keep
class SetB3(SetB):
    def __init__(s, shot):
        super().__init__(shot); s.who = shot.get('who')
        if s.who == 'split': s.a = SetB3({**shot, 'who': None, 'far': True, **shot.get('left', {})}); s.b = SetB3({**shot, 'who': 'dost', 'far': True, 'phase': shot.get('phase', 0) + 6, **shot.get('right', {})})
    def breath(s, *a):
        if s.who != 'two' and not s.shot.get('far'): super().breath(*a)
    def frame(s, t, dur, i=0):
        if s.who == 'split':
            A, B = s.a.frame(t, dur, i), s.b.frame(t, dur, i); q = smooth(0, .35, t); f = A * 0; x = 540; oa, ob = int(270 - 0), 270; f[:, :x] = A[:, oa:oa + x]; f[:, x:] = B[:, ob:ob + x]; f[:, x - 4:x + 4] = 1.; return f
        if not s.who and not s.shot.get('far'): return super().frame(t, dur, i)
        n = [0]; p = t / max(dur, .1); C0, y0 = sets.Cam, sets.yigit
        def cam(*a, **k):
            n[0] += 1
            if n[0] > 1 or s.who == 'dost' and not s.shot.get('far'): return C0(*a, **k)
            if s.who == 'two': return C0((.0 + .25 * math.sin(p * 1.5 - .7), 6.1, 19.8 - 1.0 * (p + s.shot.get('p0', 0.))), (0, 6.1, 0), 33)
            return C0((.9 - .3 * p, 5.6, 13.4 - .7 * p), (.12, 4.75, 0), 31)
        def two(sc, M, ph, **k):
            k.update(phone_=True, still=True); k['yaw'] = -.05
            for q, fn, Y, tt in ((-1, _yigit, -.72, 0.), (1, dost, .72, 1.9)):
                X = q * 1.42; Mx = T(X, 0, 0) @ Ry(Y); g = (Mx @ np.array([0, 5.32, 1.62, 1]))[:3]; sc.light(g, '#7f8fff', .8, ks=8, ref=1.1, shadow=0, spec=.5); fn(sc, Mx, ph, **{**k, 't': t + tt, 'gx': -.1})
        sets.Cam = cam; sets.yigit = two if s.who == 'two' else dost if s.who == 'dost' else y0
        try: f = super().frame(t, dur, i)
        finally: sets.Cam, sets.yigit = C0, y0
        b = s.shot.get('unsent')
        if b and t > b[0]:
            u = t - b[0]; k = ease_out_back(u / .45); Y = 330 + 9 * math.sin(u * 2.); sf, c = canvas(W, 640); c.translate(540, Y); c.scale(k, k); c.rotate(.012 * math.sin(u * 1.6))
            for r in range(6): box(c, -390 - r * 7, -105 - r * 7, 780 + r * 14, 190 + r * 14, 56 + r * 7, ME, .07)
            box(c, -390, -105, 780, 190, 56, ME); c.set_source_rgba(*hexa(ME)); c.move_to(-34, 80); c.line_to(0, 128); c.line_to(34, 80); c.close_path(); c.fill(); ctext(c, b[1], 0, -12, 56, '#2a0f08')
            c.set_source_rgba(*hexa('#5a1f10')); c.set_line_width(5); c.new_path(); c.arc(-160, 44, 17, 0, 7); c.stroke(); c.move_to(-160, 34); c.line_to(-160, 45); c.line_to(-151, 48); c.stroke(); ctext(c, 'yuborilmagan', 18, 57, 38, '#5a1f10')
            a = surf2arr(sf, False); r = f[:640]; r *= 1 - a[..., 3:]; r += a[..., :3] * a[..., 3:]
        return f
sets.SETS['B'] = SetB3

# =============== end animation: button pops in, a 3-D hand presses it ===============
def hand_sprite():
    """pointing hand, premultiplied RGBA (display space); returns sprite and finger-tip pixel"""
    if 'hs' not in _BG:
        sc = Scene(); sc.ambient((.20, .19, .20), (.12, .10, .10)); sc.light((-4, 5, 7), '#fff0dc', 1.25, ks=6, ref=8, shadow=0); sc.light((5, 1, 3), '#ff9a6a', .5, ref=6, shadow=0)
        M = Rz(.42) @ Rx(-.25); pose = dict(f=[(.05, .10, .06), (1.35, 1.55, .9), (1.42, 1.55, .9), (1.45, 1.5, .9)], th=(.45, .75, .55), sp=.02)
        it = hand(sc, M, -1, pose, vary(SKIN_Y, tex=None), size=1.0)[0]; ax = -M[:3, 1]; sc.group(); sc.cone(ax * .15, ax * .75, .22, .25, vary(SKIN_Y, tex=None)); sc.group(); sc.torus(ax * .62, .30, .11, vary(HOODIE, id=8, a=7, b=.012), 0, rot=chars.frame(ax, (0, 0, 1), V(0, 0, 0))); sc.cone(ax * .68, ax * 5, .42, .62, HOODIE)
        cam = Cam((.45, -.25, 7), (.45, -.25, 0), 24, 1200, 1200); o, d = trace(sc, cam); tip = (M @ np.append(it, 1))[:3]; x, y, _ = cam.proj(tip); al = o[..., 3:].clip(0, 1); rgb = (o[..., :3] / np.maximum(al, 1e-3)).clip(0, 1) ** (1 / 2.2); _BG['hs'] = np.dstack([rgb * al, al]).astype(F32), (x, y)
    return _BG['hs']
def draw_end(img, sc, t):
    """script "end_sub": {"start", "y"}; needs 2.5 s or more. Press at start + 1.05."""
    e = sc.get('end_sub'); u = t - e['start'] if e else -1
    if u < 0: return
    P_ = 1.05; Y = e.get('y', 1270); k = ease_out_back(u / .38, 2.2); pr = 1 - .11 * math.exp(-((u - P_ - .03) / .075) ** 2) + .05 * math.exp(-((u - P_ - .24) / .08) ** 2); on = smooth(P_, P_ + .14, u); w = lerp(600, 690, on); sf, c = canvas(W, 620); c.save(); c.translate(540, 250)
    if u > P_:   # ring + particles
        q = clamp((u - P_) / .6); rr(c, -w / 2 - 70 * q, -74 - 70 * q, w + 140 * q, 148 + 140 * q, 74 + 70 * q); c.set_source_rgba(1, .85, .45, .8 * (1 - q)); c.set_line_width(9 * (1 - q) + 1); c.stroke(); r = np.random.default_rng(4); v = u - P_; life = clamp(v / 1.15)
        for n in range(46):
            an = r.uniform(0, 6.283); sp = r.uniform(170, 430); z = 1 - math.exp(-v * 3.6); x = math.cos(an) * (w * .40 + sp * z); y = math.sin(an) * (60 + sp * .62 * z) + 150 * v * v; col = ('#ffd05a', '#ff7d5c', '#ffffff', '#6fe0a8', '#8fb0ff')[n % 5]; sz = r.uniform(6, 13) * (1 - life ** 2)
            if y > 240 or y < -240: continue
            c.save(); c.translate(x, y); c.rotate(an + v * r.uniform(-6, 6)); box(c, -sz, -sz * .5, 2 * sz, sz, sz * .4, col, 1 - life ** 3) if n % 2 else disc(c, 0, 0, sz * .7, col, 1 - life ** 3); c.restore()
    c.scale(k * pr, k * pr); mix = lambda a, b: tuple(lerp(x, y, on) for x, y in zip(hexa(a)[:3], hexa(b)[:3]))
    rr(c, -w / 2, -66, w, 148, 74); c.set_source_rgba(0, 0, 0, .40); c.fill(); rr(c, -w / 2, -74 + 10, w, 148, 74); c.set_source_rgba(*mix('#9c1710', '#14693c'), 1); c.fill(); dn = 8 * math.exp(-((u - P_ - .03) / .09) ** 2); g = cairo.LinearGradient(0, -74, 0, 74); g.add_color_stop_rgba(0, *mix('#ff5a48', '#3fce7c'), 1); g.add_color_stop_rgba(1, *mix('#e0241b', '#1f9c56'), 1); rr(c, -w / 2, -74 + dn, w, 148, 74); c.set_source(g); c.fill(); rr(c, -w / 2 + 30, -64 + dn, w - 60, 34, 17); c.set_source_rgba(1, 1, 1, .16); c.fill()
    if on < .5: ctext(c, 'Obuna bo‘ling', 0, 23 + dn, 68, '#ffffff')
    else:
        ctext(c, 'Obuna bo‘ldingiz', -34, 22 + dn, 62, '#ffffff'); q = smooth(P_ + .08, P_ + .34, u); c.set_source_rgba(1, 1, 1, 1); c.set_line_width(13); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(262, 2); c.line_to(262 + 17 * min(1, q * 2.5), 2 + 18 * min(1, q * 2.5))
        if q > .4: z = (q - .4) / .6; c.line_to(279 + 34 * z, 20 - 42 * z)
        c.stroke()
    c.restore(); a = smooth(.25, .5, u)
    if a > 0: c.select_font_face('Montserrat', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(46); tw = c.text_extents('@harkuni_birsahifa').x_advance; box(c, 540 - tw / 2 - 30, 372, tw + 60, 76, 38, '#000000', .5 * a); c.set_source_rgba(1, .87, .5, a); c.move_to(540 - tw / 2, 426); c.show_text('@harkuni_birsahifa')
    s_ = surf2arr(sf, False); y0 = Y - 250; r = img[y0:y0 + 620]; r *= 1 - s_[..., 3:]; r += s_[..., :3] * s_[..., 3:]
    # hand: in from the lower right, press, leave
    if .35 < u < P_ + 1.0:
        hs, (hx, hy) = hand_sprite(); q = smooth(.35, P_ - .05, u); z = smooth(P_ + .30, P_ + .95, u); press = math.exp(-((u - P_) / .09) ** 2); x = lerp(980, 700, q) + 520 * z; y = lerp(2150, Y + 62, q) + 620 * z - 14 * press + 0.; sc_ = .92 * (1 - .05 * press); A = np.array([[sc_, 0, x - hx * sc_], [0, sc_, y - hy * sc_]], F32); im = cv2.warpAffine(hs, A, (W, H), flags=cv2.INTER_AREA); sh = cv2.warpAffine(hs[..., 3], A + np.array([[0, 0, 16], [0, 0, 26]], F32), (W, H)); Y0 = 900; sh = cv2.GaussianBlur(sh[Y0:], (0, 0), 14)[..., None] * .35; img[Y0:] *= 1 - sh; over(img, im)
