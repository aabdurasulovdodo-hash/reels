#!/usr/bin/env python3
"""python3 reel.py script.json out.mp4 [--preview] [--from s --to s] [--still t out.jpg]
script.json: see README.md in this folder."""
import sys, os, json, time, argparse, subprocess, tempfile, multiprocessing as mp
import sets, sets2, sets3, sets4, sets5, sets6, sets7, engine
from engine import *

def load(p):
    sc = json.load(open(p)); sh = sc['shots']; sets4.SLEEVE = sc.get('sleeve', 0)
    for a, b in zip(sh, sh[1:]): a.setdefault('end', b['start'])
    sc.setdefault('duration', sh[-1].get('end')); sh[-1].setdefault('end', sc['duration']); return sc

_tc = {}
def text_sprite(tx):
    key = json.dumps(tx, sort_keys=True, ensure_ascii=False)
    if key in _tc: return _tc[key]
    size = tx.get('size', 76); assert size >= 64 or tx.get('small'), 'text too small'
    mw = W - 2 * 90 - (60 if tx.get('plate') else 0); base = {'white': '#ffffff', 'warm': '#ffd777'}.get(tx.get('color', 'white'), tx.get('color', '#ffffff')); hi = '#ffd05a'
    sf, c = canvas(8, 8); c.select_font_face(tx.get('font', 'Montserrat'), cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size); adv = lambda s: c.text_extents(s).x_advance
    lines = []; on = False
    for para in tx['text'].split('\n'):
        cur = []; w = 0
        for word in para.split(' '):
            st = word.startswith('*'); on = on or st; clean = word.replace('*', ''); a = adv(clean); sp = adv(' ') if cur else 0
            if cur and w + sp + a > mw: lines.append((cur, w)); cur = []; w = 0; sp = 0
            cur.append((clean, on, a)); w += sp + a
            if '*' in word[1:]: on = False
        lines.append((cur, w))
    lh = size * 1.22; hh = int(lh * len(lines) + 120); sf, c = canvas(W, hh); c.select_font_face(tx.get('font', 'Montserrat'), cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size); sp = adv(' ')
    for i, (ws, w) in enumerate(lines):
        x = (W - w) / 2; y = 60 + lh * i + size * .92
        for wd, h_, a in ws: c.set_source_rgba(*hexa(hi if h_ else base)); c.move_to(x, y); c.show_text(wd); x += a + sp
    a = surf2arr(sf, False); al = a[..., 3]; rgb = a[..., :3] * al[..., None]; sh = np.maximum(cv2.GaussianBlur(al, (0, 0), 5) * 1.25, cv2.GaussianBlur(al, (0, 0), 20) * 1.25).clip(0, .82)
    if tx.get('plate'):
        pw = max(w for _, w in lines) / 2 + 40; sf, c = canvas(W, hh); x0, y0, x1, y1, r = W / 2 - pw, 60 - 22, W / 2 + pw, hh - 60 + 26, 34; c.new_path()
        for cx, cy, a0 in ((x1 - r, y0 + r, -.5), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, .5), (x0 + r, y0 + r, 1)): c.arc(cx, cy, r, a0 * math.pi, (a0 + .5) * math.pi)
        c.close_path(); c.set_source_rgba(0, 0, 0, .58); c.fill(); sh = np.maximum(sh * .5, surf2arr(sf, False)[..., 3])
    _tc[key] = (rgb.astype(F32), al.astype(F32), sh.astype(F32)); return _tc[key]
def draw_texts(img, sc, t):
    for tx in sc.get('texts', []):
        if not tx['start'] <= t < tx['end']: continue
        rgb, al, sh = text_sprite(tx); D = .18; i = 1. if tx['start'] <= 0.01 else smooth(0, D, t - tx['start'] + 1 / 60); o = smooth(0, D * .8, tx['end'] - t); a = min(i, o); y = int(tx.get('y', 300) - 60 + 22 * (1 - i)); h = al.shape[0]
        y0, y1 = max(0, y), min(H, y + h); q = slice(y0 - y, y1 - y); r = img[y0:y1]; r *= 1 - (sh[q] * a)[..., None]; r *= 1 - (al[q] * a)[..., None]; r += rgb[q] * a
_S = {}
def shot_obj(sc, k):
    if k not in _S: _S[k] = sets.SETS[sc['shots'][k]['set']](sc['shots'][k])
    return _S[k]
def frame(sc, i):
    t = i / FPS; sh = sc['shots']; k = max([n for n, s in enumerate(sh) if s['start'] <= t + 1e-6] or [0]); s = sh[k]; img = shot_obj(sc, k).frame(t - s['start'], s['end'] - s['start'], i); xf = s.get('xf', .3)
    if k and t - s['start'] < xf:
        p = sh[k - 1]; w = smooth(0, xf, t - s['start'] + .5 / FPS)
        if w < .999: img = img * w + shot_obj(sc, k - 1).frame(t - p['start'], p['end'] - p['start'], i) * (1 - w)
    fo = sc.get('fade_out', 0)
    if fo: img *= smooth(0, fo, sc['duration'] - t)
    sets2.draw_badges(img, sc, t); draw_texts(img, sc, t); sets4.draw_part(img, sc, t); sets3.draw_end(img, sc, t); return to8(img)
def seg(a):
    sc, f0, f1, out, pv = a; vf = ['-vf', 'scale=540:960'] if pv else []; tmp = out + '.tmp.mp4'
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', *vf, '-c:v', 'libx264', '-preset', 'veryfast' if pv else 'medium', '-crf', '23' if pv else '18', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-g', '60', '-threads', '2', tmp], stdin=subprocess.PIPE); t0 = time.time()
    step = 2 if pv else 1; last = None
    for i in range(f0, f1):
        if last is None or (i - f0) % step == 0: last = frame(sc, i).tobytes()
        ff.stdin.write(last)
    ff.stdin.close(); assert ff.wait() == 0; os.replace(tmp, out); print(f'  frames {f0}-{f1}: {(time.time() - t0) / (f1 - f0):.2f} s/frame', flush=True); return out
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('script'); ap.add_argument('out'); ap.add_argument('--preview', action='store_true'); ap.add_argument('--from', dest='a', type=float, default=0); ap.add_argument('--to', dest='b', type=float); ap.add_argument('--still', type=float); g = ap.parse_args(); sc = load(g.script)
    if g.preview: sets.SS = .42
    if g.still is not None: cv2.imwrite(g.out, frame(sc, round(g.still * FPS))[..., ::-1], [1, 92]); return
    f0, f1 = round(g.a * FPS), round((g.b or sc['duration']) * FPS); n = max(1, round((f1 - f0) / 75)); cuts = [f0 + (f1 - f0) * j // n for j in range(n + 1)]; d = tempfile.mkdtemp(prefix='reel_'); t0 = time.time(); sets.room_bake(); sets.street_layers()
    with mp.get_context('fork').Pool(2) as p: parts = p.map(seg, [(sc, a, b, f'{d}/{j:03d}.mp4', g.preview) for j, (a, b) in enumerate(zip(cuts, cuts[1:]))], chunksize=1)
    open(f'{d}/l.txt', 'w').write(''.join(f"file '{x}'\n" for x in parts)); tmp = g.out + '.tmp.mp4'
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{d}/l.txt', '-c', 'copy', '-movflags', '+faststart', tmp]); os.replace(tmp, g.out); print(f'done {g.out} in {time.time() - t0:.0f} s')
if __name__ == '__main__': main()
