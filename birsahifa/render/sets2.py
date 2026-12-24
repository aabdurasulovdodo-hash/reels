"""Sets P (smartphone in his hand, live screen) and U (faceless stranger with a voice-cloning monitor), plus the subscribe / like badges."""
from sets import *
import sets
from sets import _BG
rr = lambda c, x, y, w, h, r: (c.new_path(), c.arc(x + w - r, y + r, r, -math.pi / 2, 0), c.arc(x + w - r, y + h - r, r, 0, math.pi / 2), c.arc(x + r, y + h - r, r, math.pi / 2, math.pi), c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi), c.close_path())
def box(c, x, y, w, h, r, col, a=1.): rr(c, x, y, w, h, r); c.set_source_rgba(*hexa(col, a) if len(col) == 7 else hexa(col)); c.fill()
def disc(c, x, y, r, col, a=1.): c.new_path(); c.arc(x, y, r, 0, 7); c.set_source_rgba(*hexa(col, a)); c.fill()
def handset(c, x, y, k, col, down=False):
    c.save(); c.translate(x, y); c.scale(k, k); c.rotate(math.pi * .75 if down else 0); c.set_source_rgba(*hexa(col)); c.set_line_cap(cairo.LINE_CAP_BUTT)
    c.rotate(-math.pi / 4 - math.pi / 2); c.set_line_width(13); c.new_path(); c.arc(0, 26, 40, math.pi * 1.22, math.pi * 1.78); c.stroke()
    for q in (-1, 1): c.save(); c.translate(q * 30, 4); c.rotate(q * .75); rr(c, -11, -9, 22, 25, 6); c.fill(); c.restore()
    c.restore()
def person(c, x, y, r, bg='#4f7fd6', fg='#eaf1ff'):
    c.save(); disc(c, x, y, r, bg); c.new_path(); c.arc(x, y, r, 0, 7); c.clip(); disc(c, x, y - r * .18, r * .36, fg); c.new_path(); c.save(); c.translate(x, y + r * .86); c.scale(1, .82); c.arc(0, 0, r * .66, 0, 7); c.restore(); c.set_source_rgba(*hexa(fg)); c.fill(); c.restore()
def wave(c, x, y, w, h, t, col, n=34, seed=0, lw=8, amp=1., upto=1., dim='#ffffff'):
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(lw)
    for i in range(n):
        u = i / (n - 1); a = (.25 + .75 * abs(noise1(i * .83 + seed, 2))) * (.35 + .65 * abs(math.sin(i * .55 + seed))) * (1 if t is None else .45 + .55 * abs(noise1(t * 7 + i * .7, 5))) * amp; hh = max(3, h * a / 2); c.set_source_rgba(*hexa(col if u <= upto else dim, 1 if u <= upto else .28)); c.move_to(x + w * u, y - hh); c.line_to(x + w * u, y + hh); c.stroke()

# =============== P: smartphone ===============
SW, SH_ = 720, 1500
class SetP:
    """ui: [[time, state], ...] ring | talk | voice | pay | stop | hang | ended | list | dial | secret; bubble [time, text]; tap [times]; play [t0, t1]; hl (time the saved number lights up)"""
    TR = dict(push=0., warm=1.)
    def __init__(s, shot): s.shot = shot; s.tr = tracks(shot, s.TR); s.ui = shot['ui']; s.ph = shot.get('phase', 0.)
    def bg(s, c, a, b):
        g = cairo.LinearGradient(0, 0, 0, SH_); g.add_color_stop_rgba(0, *hexa(a)); g.add_color_stop_rgba(1, *hexa(b)); c.set_source(g); c.paint()
    def bubble(s, c, t, y, col='#ffffff', ink='#14213d'):
        b = s.shot.get('bubble')
        if not b or t < b[0]: return
        k = ease_out_back((t - b[0]) / .3); c.save(); c.translate(SW / 2, y); c.scale(k, k); box(c, -310, -62, 620, 124, 40, col); ctext(c, b[1], 0, 18, 52, ink); c.restore()
    def screen(s, t):
        k = max(i for i, (a, _) in enumerate(s.ui) if t >= a or i == 0); t0, st = s.ui[k]; u = t - t0; sf, c = canvas(SW, SH_); mid = SW / 2
        if st in ('ring', 'talk'):
            s.bg(c, '#1d3f73', '#0d1a33'); ctext(c, 'Kiruvchi qo‘ng‘iroq' if st == 'ring' else f'00:{int(7 + u):02d}', mid, 130, 46, '#b9cdf0')
            for i in range(3):
                q = ((t * .8 + i / 3) % 1); disc(c, mid, 330, 125 + 90 * q, '#7fb0ff', .22 * (1 - q))
            person(c, mid, 330, 130); ctext(c, 'Do‘stim', mid, 565, 92, '#ffffff')
            if st == 'ring':
                j = 10 * math.sin(t * 30); disc(c, 190, 745, 82, '#e2453c'); handset(c, 190, 745, 1., '#ffffff', True); disc(c, 530 + j * .4, 745, 82 + 6 * math.sin(t * 9), '#2fb457'); handset(c, 530 + j * .4, 745, 1., '#ffffff')
            else: s.bubble(c, t, 810); wave(c, 130, 665, 460, 120, t, '#8fc0ff')
        elif st == 'voice':
            s.bg(c, '#dfe8f4', '#c9d6e8'); box(c, 0, 0, SW, 210, 1, '#2a5298'); person(c, 105, 125, 58, '#7fa6e6'); ctext(c, 'Do‘stim', 190, 143, 56, '#ffffff', align='l')
            for y, w, x, col in ((290, 360, 40, '#ffffff'), (400, 300, 380, '#cfe8c9')): box(c, x, y, w, 80, 30, col); box(c, x + 34, y + 32, w - 110, 16, 8, '#9fb0c6')
            p0, p1 = s.shot['play']; pr = clamp((t - p0) / (p1 - p0)); on = smooth(p0 - .2, p0 + .1, t); box(c, 34, 540, 652, 250, 48, '#ffffff'); rr(c, 34, 540, 652, 250, 48); c.set_line_width(10); c.set_source_rgba(*hexa('#ff9d2e', on)); c.stroke()
            disc(c, 128, 640, 58, '#2a72e0'); c.set_source_rgba(1, 1, 1, 1)
            if 0 < pr < 1: c.rectangle(106, 612, 15, 56); c.rectangle(135, 612, 15, 56)
            else: c.move_to(110, 608); c.line_to(110, 672); c.line_to(160, 640); c.close_path()
            c.fill(); wave(c, 220, 640, 420, 120, None, '#2a72e0', 26, 3, 9, 1.5, pr if t > p0 else 0, '#2a4a80'); ctext(c, f'0:0{min(3, int(pr * 3.01))} / 0:03', 220, 752, 44, '#5b6b84', align='l')
            if pr >= 1:
                q = ease_out_back((t - p1) / .3); c.save(); c.translate(mid, 860); c.scale(q, q); box(c, -290, -60, 580, 120, 40, '#d8372e'); ctext(c, 'Ovoz nusxalandi', 0, 18, 54, '#ffffff'); c.restore()
        elif st in ('pay', 'stop', 'hang', 'ended'):
            s.bg(c, '#f2f5fa', '#dde4ef'); box(c, 0, 0, SW, 230, 1, '#1f8f4a' if st != 'ended' else '#5b6473'); person(c, 105, 138, 56, '#8fd3a8' if st != 'ended' else '#98a1b0')
            ctext(c, 'Do‘stim', 185, 128, 54, '#ffffff', align='l'); ctext(c, f'01:{int(12 + t):02d}' if st != 'ended' else 'Qo‘ng‘iroq tugadi', 185, 186, 40, '#e8fff0', align='l')
            if st != 'ended': pr = 1 + (.18 * math.sin(u * 14) if st == 'hang' else 0); disc(c, 622, 140, 62 * pr, '#e2453c'); handset(c, 622, 140, .72 * pr, '#ffffff', True)
            if st == 'pay' or st == 'stop':
                ctext(c, 'Pul o‘tkazish', mid, 315, 54, '#26324a'); box(c, 50, 350, 620, 170, 36, '#ffffff'); ctext(c, 'Summa', 90, 405, 38, '#7a879c', align='l'); ctext(c, '2 000 000 so‘m', 90, 485, 64, '#14213d', align='l')
                pu = 1 + .035 * math.sin(t * 11) if st == 'pay' else 1; c.save(); c.translate(mid, 612); c.scale(pu, pu); box(c, -310, -66, 620, 132, 44, '#2a72e0' if st == 'pay' else '#a9b3c4'); ctext(c, 'Yuborish', 0, 22, 62, '#ffffff'); c.restore()
                if st == 'pay': s.bubble(c, t, 790, '#ffd9d2', '#a31d14')
                if st == 'stop':
                    c.set_source_rgba(.95, .96, .98, .62 * smooth(0, .15, u)); c.rectangle(0, 230, SW, 1300); c.fill(); q = ease_out_back(u / .28); c.save(); c.translate(mid, 580); c.scale(q, q); a8 = [(230 * math.cos(math.pi / 8 + i * math.pi / 4), 230 * math.sin(math.pi / 8 + i * math.pi / 4)) for i in range(8)]
                    for kk, col in ((1.08, '#ffffff'), (1, '#d8251c')): c.new_path(); [c.line_to(x * kk, y * kk) for x, y in a8]; c.close_path(); c.set_source_rgba(*hexa(col)); c.fill()
                    ctext(c, 'TO‘XTANG', 0, 26, 74, '#ffffff'); c.restore()
            elif st == 'hang': ctext(c, 'Pul yuborilmadi', mid, 480, 62, '#26324a')
            else:
                ctext(c, 'Pul yuborilmadi', mid, 780, 62, '#1c7a3e'); q = ease_out_back(u / .3); c.save(); c.translate(mid, 540); c.scale(q, q); disc(c, 0, 0, 125, '#2fb457'); c.set_source_rgba(1, 1, 1, 1); c.set_line_width(26); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(-55, 5); c.line_to(-12, 48); c.line_to(62, -42); c.stroke(); c.restore()
        elif st == 'list':
            s.bg(c, '#f4f6fa', '#e4e9f2'); ctext(c, 'Kontaktlar', 50, 170, 72, '#14213d', align='l'); hl = smooth(0, .3, t - s.shot.get('hl', 9)); off = 150 * (1 - smooth(0, .9, t))
            for i, (n, col) in enumerate((('Akam', '#c98a3a'), ('Do‘stim', '#4f7fd6'), ('Ishxona', '#6a9a6e'), ('Qo‘shnim', '#a8689a'))):
                y = 235 + i * 215 + off
                if i == 1 and hl > 0: box(c, 24, y - 8, SW - 48, 204, 40, '#cfe6d6', hl)
                person(c, 125, y + 92, 66, col); ctext(c, n, 225, y + (76 if i == 1 else 112), 58, '#14213d', align='l')
                if i == 1: ctext(c, '+998 •• ••• •• ••', 225, y + 142, 42, '#56657d', align='l'); disc(c, 640, y + 92, 48, '#2fb457', .35 + .65 * hl); handset(c, 640, y + 92, .55, '#ffffff')
        elif st == 'dial':
            s.bg(c, '#1c7a4a', '#0b2f20'); ctext(c, 'Qo‘ng‘iroq qilinmoqda', mid, 170, 46, '#c8f0d8')
            for i in range(3): q = ((t * .9 + i / 3) % 1); disc(c, mid, 420, 135 + 120 * q, '#9ff0c0', .25 * (1 - q))
            person(c, mid, 420, 140); ctext(c, 'Do‘stim', mid, 670, 92, '#ffffff'); ctext(c, 'saqlangan raqam', mid, 740, 44, '#c8f0d8')
        elif st == 'secret':
            s.bg(c, '#24365f', '#101a33'); q = ease_out_back(t / .35); c.save(); c.translate(mid, 400); c.scale(q, q); c.set_line_width(34); c.set_source_rgba(*hexa('#ffd05a')); c.new_path(); c.arc(0, -62, 82, math.pi, 0); c.line_to(82, 0); c.move_to(-82, -62); c.line_to(-82, 0); c.stroke(); box(c, -135, -20, 270, 215, 40, '#ffd05a'); disc(c, 0, 70, 30, '#5a3f08'); c.rectangle(-11, 78, 22, 56); c.fill(); c.restore()
            ctext(c, 'Maxfiy so‘z', mid, 720, 72, '#ffffff'); n = int(clamp((t - .35) / .16, 0, 6))
            for i in range(6): disc(c, mid + (i - 2.5) * 84, 830, 26 if i < n else 12, '#ffd05a' if i < n else '#7385ad')
        for tp in s.shot.get('tap', []):
            q = (t - tp) / .4
            if -.12 < t - tp < .4: X, Y = ((622, 140) if any(z[1] == 'hang' for z in s.ui) else (640, 542)); q = clamp(q); disc(c, X, Y, 50 + 90 * q, '#ffffff', .7 * (1 - q))
        lum = {'ring': .8, 'talk': .7}.get(st, 1.); col = dict(ring='#5f9fff', talk='#5f9fff', dial='#5fe09a', stop='#ff6a5a', secret='#7f9fff').get(st, '#dfe8ff'); return surf2arr(sf), lum, col
    def frame(s, t, dur, i=0):
        v = lambda n: s.tr(n, t); T0 = t + s.ph; p = t / max(dur, .1); push = v('push') + .5 * p; ring = s.ui[0][1] == 'ring' and t < .95; vib = ring * (math.sin(t * 171) * .6 + math.sin(t * 247) * .4)
        cam = Cam((.55 - .5 * p + .05 * noise1(T0 * .5, 1), .25 + .04 * noise1(T0 * .6, 2), 13.4 - 1.1 * push), (0, -.12, 0), 27)
        tex, lum, col = s.screen(t); M = T(.05 * noise1(T0 * .7, 4) + .02 * vib, -.42 + .05 * noise1(T0 * .8, 5), 0) @ Rz(-.05 + .03 * noise1(T0 * .5, 6) + .008 * vib) @ Ry(.10 * noise1(T0 * .45, 7) - .06) @ Rx(-.07)
        sc = Scene(); sc.ambient((.075, .09, .135), (.05, .042, .045)); sc.light((3.5, 5, 5), '#ffbe7a', .9, ks=6, ref=6, shadow=0); sc.light((-5, 3, 4), '#6f93e6', .7, ref=6, shadow=0); sc.light((0, .3, 3.2), col, .55, ks=6, ref=3, shadow=0, spec=.3)
        sc.push(M); sc.group(); sc.box((0, 0, 0), (1.10, 2.21, .10), .09, mat('#14161c', 0, .28, .08)); sc.box((1.10, .7, 0), (.02, .26, .04), .015, mat('#2a2e38', 0, .3, .08)); grip(sc); sc.pop()
        o, d = live(sc, cam); f = s.back(cam, T0); over(f, o)
        # crisp screen: plane composited where nothing is in front of it
        o3 = (M @ V(0, 0, .104, 1))[:3]; ux, uy = M[:3, 0], M[:3, 1]; hw, hh = 1.03, 2.14; Hs = H_plane(cam, o3 - ux * hw + uy * hh, ux, -uy) @ np.diag([2 * hw / SW, 2 * hh / SH_, 1.]); Tm = _mask(); im = wplane(np.dstack([tex[..., :3], Tm]), Hs, border=cv2.BORDER_CONSTANT, interp=cv2.INTER_AREA)
        z0 = float(np.median(d[int(cam.proj(o3)[1]) - 40:int(cam.proj(o3)[1]) + 40, W // 2 - 40:W // 2 + 40])); near = blur((d < s.plane(cam, o3, M[:3, 2], z0) - .06).astype(F32), 1.2)[..., None]; a = im[..., 3:] * (1 - near); f *= 1 - a; f += im[..., :3] * a * (.92 * lum + .12)
        x, y, z = cam.proj(o3); glow_disc(f, x, y, 640, lin(col) * .035); sets.SNOWB[2].draw(f, Cam((0, 5.5, 20), (0, 5.4, 0), 30), T0, np.array([.6, .66, .8]) * .25, 9, .10)
        return finish(f, i, 1.05, bloom=.22, thr=1.0, vig=.42, tint=(.98, 1., 1.04), lift=(.004, .008, .024), sat=1.05)
    def plane(s, cam, o, n, z0):
        """distance map of the screen plane, as z along the camera axis (the renderer's depth)"""
        xx, yy = np.meshgrid((np.arange(W) + .5 - cam.cx) / cam.F, -(np.arange(H) + .5 - cam.cy) / cam.F); D = cam.f + xx[..., None] * cam.r + yy[..., None] * cam.u; return (((o - cam.pos) @ n) / (D @ n)).astype(F32)
    def back(s, cam, T0):
        if 'pb' not in _BG:
            L = street_layers(); a = np.zeros((960, 900, 3), F32); a[:] = lin('#101a34').astype(F32) * .8
            for l, y, k in zip(L, (40, 60, 0), (1., 1., 1.)): q = l[max(0, 1100 - 960 + y):, 300:1200]; q = q[:960]; r = a[:len(q)]; r *= 1 - q[..., 3:]; r += q[..., :3]
            a = cv2.resize(a, (1400, 2200)); a = blur(a, 30) * .75; r = np.random.default_rng(5)
            for n in range(26):
                x, y, R = int(r.uniform(0, 1400)), int(r.uniform(300, 1900)), int(r.uniform(35, 85)); lay = np.zeros(a.shape[:2], F32); cv2.circle(lay, (x, y), R, 1., -1, cv2.LINE_AA); a += blur(lay, 4)[..., None] * lin(('#ffb45a', '#ffd9a0', '#8fb8ff', '#ff8a5a')[n % 4]).astype(F32) * r.uniform(.06, .22)
            _BG['pb'] = a.astype(F32)
        return warp(_BG['pb'], 1.02, 40 * noise1(T0 * .25, 9) - cam.pos[0] * 60, 25 * noise1(T0 * .3, 10)).copy()
frame_ = lambda y, z, o: __import__('chars').frame(y, z, o)
def grip(sc):
    """right hand holding the phone from behind: palm at the back, fingers round the left edge, thumb round the right edge (nothing passes through the body: |x| < 1.10, |z| < .10)"""
    sk = vary(SKIN_Y, tex=None); nm = mat('#e2ab90', 0, .3, .06, sss=.6); sc.group()
    sc.box((.12, -1.55, -.55), (.86, .95, .24), .22, sk); sc.ell((.72, -1.75, -.42), (.50, .80, .28), sk, .25); sc.cone((.10, -2.3, -.60), (.22, -3.5, -.55), .62, .50, sk, .30, flat=(1.15, .85))
    tips = []
    for n, (y, l, r) in enumerate(((-.62, .02, .205), (-1.06, .08, .215), (-1.50, .04, .205), (-1.90, -.08, .175))):
        p = [V(-.60, y - .12, -.50), V(-1.24, y - .02, -.36), V(-1.37, y + .04, .02), V(-1.17, y + .09, .30), V(-.86 + l * -1, y + .12, .33)]
        sc.group(); sc.chain(p, [r * 1.08, r * 1.05, r, r * .94, r * .82], sk, .04); tips.append((p[4], nrm(p[4] - p[3]), r))
    sc.group(); p = [V(.80, -2.15, -.42), V(1.36, -1.72, -.16), V(1.40, -1.28, .22), V(1.10, -.86, .36)]; sc.chain(p, [.34, .27, .25, .20], sk, .06); tips.append((p[3], nrm(p[3] - p[2]), .24)); sc.group()
    for c, y, r in tips: z = nrm(V(0, 0, 1) - y * y[2]); m = np.eye(4); m[:3, 0] = np.cross(y, z); m[:3, 1] = y; m[:3, 2] = z; m[:3, 3] = c + y * r * .15 + z * r * .60; sc.add(0, m, (r * .56, r * .66, r * .28), nm, 0, 0, br=r)
    sc.group(); sc.cone((.22, -3.35, -.55), (.9, -6.2, -.4), .72, 1.0, HOODIE); sc.torus((.22, -3.30, -.55), .56, .17, vary(HOODIE, id=8, a=9, b=.02), 0, rot=frame_((.22, -.97, .02), (0, 0, 1), V(0, 0, 0)))
def _mask():
    if 'pm' not in _BG: sf, c = canvas(SW, SH_); box(c, 3, 3, SW - 6, SH_ - 6, 62, '#ffffff'); disc(c, SW / 2, 46, 17, '#000000'); _BG['pm'] = surf2arr(sf)[..., 3]
    return _BG['pm']

# =============== U: the stranger and his monitor ===============
MW, MH = 1200, 1400
class SetU:
    """frame: man | screen. man: faceless hooded figure on the phone, `red` = time the light turns red; screen: monitor, the real voice line is copied between t0 and t1"""
    TR = dict(push=0.)
    def __init__(s, shot): s.shot = shot; s.tr = tracks(shot, s.TR)
    def frame(s, t, dur, i=0): return s.man(t, dur, i) if s.shot.get('frame', 'man') == 'man' else s.monitor(t, dur, i)
    def man(s, t, dur, i):
        T0 = t + s.shot.get('phase', 0.); p = t / max(dur, .1); push = s.tr('push', t) + .4 * p; red = smooth(0, .18, t - s.shot.get('red', -1)); cam = Cam((-.9 + .7 * p, 5.35 + .02 * noise1(T0 * .6, 1), 11.6 - 1.7 * push), (.0, 5.0, 0), 31)
        f = np.zeros((H, W, 3), F32); f[:] = lin('#070a14').astype(F32) * .7
        sf, c = canvas(1080, 1920); wc = '#ff4a3a' if red > .5 else '#3fd0ff'
        for k, (y, n) in enumerate(((420, 26), (820, 26), (1220, 26))): wave(c, 60, y, 960, 300, T0 + k, wc, n, k * 5, 16, 1.2)
        a = surf2arr(sf); g = blur(a[..., :3] * a[..., 3:], 14) * .85 + blur(a[..., :3] * a[..., 3:], 60) * .7; f += warp(g, 1.1, -30 * p, 0)
        sc = Scene(); sc.ambient((.018, .022, .035), (.012, .012, .018)); k1 = lin('#3fb8ff') * (1 - red) + lin('#ff2a1c') * red
        for pos, pw in (((-4.2, 6.5, -2.6), 2.6), ((4.2, 6.2, -2.6), 2.6), ((-3.5, 5.5, 4.0), .55), ((.8, 3.0, 5.0), .16)): sc.lights.append(np.array([0, *pos, *(k1 * pw), 6, 0, 4.2, 1., 0], F32))
        import chars; keep = chars.HOODIE, chars.JEANS, chars.SKIN_Y; chars.SKIN_Y = mat('#1b1c22', 7, .6, .04, sheen=.3); chars.HOODIE = mat('#23242c', 7, .85, .02, a=.9, b=.11, sheen=.35)
        try: yigit(sc, Ry(.12), 0., yaw=-.10 + .05 * noise1(T0 * .7, 3), pitch=.10 + .05 * noise1(T0 * 2.4, 4), still=True, t=T0, legs=False, ear=True, hood=True)
        finally: chars.HOODIE, chars.JEANS, chars.SKIN_Y = keep
        o, d = live(sc, cam); over(f, o); return finish(f, i, 1.15, bloom=.6, thr=.7, vig=.6, lift=(.006, .006, .02), sat=1.08)
    def tex(s, t):
        a0, a1 = s.shot.get('t0', .4), s.shot.get('t1', 3.); q = clamp((t - a0) / (a1 - a0)); sf, c = canvas(MW, MH, '#0c1424'); box(c, 0, 0, MW, 120, 1, '#16233d')
        for i, col in enumerate(('#ff5f57', '#febc2e', '#28c840')): disc(c, 60 + i * 52, 60, 17, col)
        for y, lab, col, up, n in ((210, 'Asl ovoz', '#4fc3ff', 1., 0), (700, 'Sun’iy nusxa', '#ff7a45', q, 1)):
            box(c, 50, y, MW - 100, 420, 40, '#13203a'); ctext(c, lab, 100, y + 92, 68, col, align='l'); wave(c, 110, y + 255, MW - 220, 230, None, col, 40, 7, 14, 1.5, up if n else 1., '#5b7099')
            if n and 0 < q < 1: X = 110 + (MW - 220) * q; c.set_source_rgba(1, 1, 1, .9); c.rectangle(X - 3, y + 130, 6, 250); c.fill()
        c.set_source_rgba(1, 1, 1, .5 * (q < 1)); X = 110 + (MW - 220) * q
        ctext(c, f'{int(q * 100)}%', MW - 260, 792, 68, '#ffffff', align='l'); return surf2arr(sf)
    def monitor(s, t, dur, i):
        p = t / max(dur, .1); cam = Cam((1.5 - 1.5 * p, .6 + .03 * noise1(t * .5, 2), 18.8 - 1.4 * p), (.0, -.75, 0), 28); f = np.zeros((H, W, 3), F32); f[:] = lin('#070b16').astype(F32); glow_disc(f, 540, 700, 700, lin('#2a6fd0') * .10); hw, hh = 2.35, 2.35 * MH / MW; M = T(0, .55, 0) @ Ry(-.10)
        sc = Scene(); sc.ambient((.03, .035, .05), (.02, .02, .03)); sc.light((0, 1.0, 3.5), '#6fb4ff', .8, ks=6, ref=3.5, shadow=0); sc.light((-5, 4, 2), '#ff8a4a', .6, ref=5, shadow=0); sc.push(M); sc.group(); sc.box((0, 0, -.12), (hw + .12, hh + .12, .10), .08, mat('#16181f', 0, .35, .07)); sc.pop(); sc.group(); sc.box((0, -2.75, 1.0), (6, .10, 3.2), .05, mat('#241a16', 0, .35, .06)); sc.group(); sc.box((-.1, -2.58, 2.3), (1.7, .07, .55), .06, mat('#20232c', 0, .5, .05))
        for a in range(4):
            for b in range(12): sc.box((-1.62 + b * .275, -2.50, 1.94 + a * .24), (.11, .05, .09), .03, mat('#3a4152' if (a * 7 + b * 5) % 9 else '#5f86d0', 0, .5, .05))
        o, d = live(sc, cam); over(f, o); o3 = (M @ V(0, 0, 0, 1))[:3]; ux, uy = M[:3, 0], M[:3, 1]; im = wplane(s.tex(t), H_plane(cam, o3 - ux * hw + uy * hh, ux, -uy) @ np.diag([2 * hw / MW, 2 * hh / MH, 1.]), border=cv2.BORDER_CONSTANT, interp=cv2.INTER_AREA); f *= 1 - im[..., 3:]; f += im[..., :3] * im[..., 3:] * 1.05
        return finish(f, i, 1.08, bloom=.35, thr=.7, vig=.5, lift=(.005, .008, .022))
sets.SETS.update(P=SetP, U=SetU)

# =============== badges: "Obuna bo'ling" button (gets pressed) and a like heart ===============
def draw_badges(img, sc, t):
    for b in sc.get('badges', []):
        u = t - b['start']; L = b['end'] - b['start']
        if not 0 <= u < L: continue
        k = ease_out_back(u / .28) * (1 - smooth(L - .2, L, u)); X, Y = b.get('x', W / 2), b.get('y', 275); h_ = 220; sf, c = canvas(W, h_); c.translate(X, 110)
        if k < .02: continue
        if b['kind'] == 'sub':
            pr = 1 - .10 * math.exp(-((u - 1.0) / .09) ** 2); on = u > 1.02; c.scale(k * pr, k * pr); tx = 'Obuna bo‘ldingiz' if on else 'Obuna bo‘ling'; w = 470 if on else 400; box(c, -w / 2, -48 + 6, w, 96, 48, '#000000', .35); box(c, -w / 2, -48, w, 96, 48, '#3b4150' if on else '#e0241b'); ctext(c, tx, 0, 16, 46, '#ffffff')
            if not on or u < 1.35:   # pointer
                q = smooth(.35, .95, u); c.translate(lerp(230, 120, q), lerp(95, 34, q)); c.new_path(); [c.line_to(x, y) for x, y in ((0, 0), (0, 52), (13, 41), (22, 62), (33, 57), (24, 37), (41, 36))]; c.close_path(); c.set_source_rgba(1, 1, 1, 1); c.fill_preserve(); c.set_source_rgba(0, 0, 0, 1); c.set_line_width(4); c.stroke()
        else:
            be = 1 + .16 * math.exp(-((u % .8 - .3) / .09) ** 2); c.scale(k * be, k * be); col = '#ff2f45'
            for dy, cc, al in ((6, '#000000', .3), (0, col, 1)): c.new_path(); c.move_to(0, 58 + dy); c.curve_to(-95, -5 + dy, -62, -72 + dy, 0, -28 + dy); c.curve_to(62, -72 + dy, 95, -5 + dy, 0, 58 + dy); c.set_source_rgba(*hexa(cc, al)); c.fill()
        a = surf2arr(sf, False); y0 = int(Y - 110); r = img[y0:y0 + h_]; r *= 1 - a[..., 3:]; r += a[..., :3] * a[..., 3:]
