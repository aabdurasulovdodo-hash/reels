# -*- coding: utf-8 -*-
"""Ajabo: obuna / layk eslatmalarini tayyor mp4 ustiga qo'yadi (ovoz o'zgarmaydi).
usage: PYTHONPATH=/tmp/pylibs python3 belgilar.py KIRISH.mp4 CHIQISH.mp4
KIRISH must be the clean render (render.py output), not a file that already has the reminders."""
import sys, os, math, subprocess
import numpy as np, cairo
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
EMOJI = '/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf'
RED, DARK, BLUE = (.94, .12, .17), (.16, .18, .22), (.10, .43, 1.0)
WHITE, GOLD = (1, 1, 1), (1.0, .77, .28)
# kind, start, end (s), centre x, y, text size, first label (None = default)
CFG = {
    '2026-12-24_chiroq': (28.0, [
        ('like', 15.2, 17.0, 800, 592, 35, 'LAYK BOSING'),
        ('sub', 19.5, 21.5, 288, 592, 28, None),
        ('sub', 25.2, 27.9, 540, 1556, 50, None)]),
    '2026-12-27_sakkizoyoq': (26.0, [
        ('like', 10.4, 12.2, 220, 700, 31, 'LAYK'),
        ('sub', 14.5, 16.3, 540, 606, 40, None),
        ('sub', 24.15, 25.9, 540, 1572, 50, None)]),
}


def cl(x): return max(0., min(1., x))
def ease(x): x = cl(x); return x * x * (3 - 2 * x)


def emoji(ch, outline=7):
    f = ImageFont.truetype(EMOJI, 109); im = Image.new('RGBA', (170, 170), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((85, 85), ch, font=f, embedded_color=True, anchor='mm')
    big = im.getchannel('A').filter(ImageFilter.MaxFilter(outline)).filter(ImageFilter.GaussianBlur(.8))
    o = Image.new('RGBA', im.size, (0, 0, 0, 255)); o.putalpha(big); o.alpha_composite(im); o = o.crop(o.getbbox())
    a = np.array(o).astype(np.float32); p = a[..., :3] * a[..., 3:] / 255
    b = np.dstack([p[..., 2], p[..., 1], p[..., 0], a[..., 3]]).astype(np.uint8).copy()
    return cairo.ImageSurface.create_for_data(b, cairo.FORMAT_ARGB32, b.shape[1], b.shape[0], b.shape[1] * 4)


def pill(c, w, h):
    r = h / 2; c.new_path(); c.arc(w / 2 - r, 0, r, -math.pi / 2, math.pi / 2); c.arc(-w / 2 + r, 0, r, math.pi / 2, 3 * math.pi / 2); c.close_path()


def bell(c, x, s, col, ang):
    c.save(); c.translate(x, -s * .5); c.rotate(ang); c.scale(s, s); c.set_source_rgb(*col)
    c.arc(0, .04, .085, 0, 7); c.fill()
    c.move_to(-.44, .80); c.curve_to(-.30, .66, -.32, .52, -.30, .38); c.curve_to(-.28, .16, -.14, .08, 0, .08)
    c.curve_to(.14, .08, .28, .16, .30, .38); c.curve_to(.32, .52, .30, .66, .44, .80); c.close_path(); c.fill()
    c.arc(0, .86, .12, 0, 7); c.fill(); c.restore()


def cursor(c, x, y, s, a):
    P = [(0, 0), (0, .86), (.20, .68), (.34, 1.0), (.49, .93), (.36, .63), (.62, .62)]
    c.push_group(); c.save(); c.translate(x, y); c.scale(s, s)
    for i, p in enumerate(P): (c.line_to if i else c.move_to)(*p)
    c.close_path(); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(.11); c.set_source_rgb(0, 0, 0); c.stroke_preserve()
    c.set_source_rgb(1, 1, 1); c.fill(); c.restore(); c.pop_group_to_source(); c.paint_with_alpha(a)


def badge(c, t, item, thumb):
    kind, t0, t1, x, y, fs, first = item; u = t - t0; L = t1 - t0
    if u < 0 or t >= t1: return
    a = ease(u / .18) * ease((t1 - t) / .18); press = .95 if kind == 'sub' else .85
    on = u >= press; k = cl((u - press) / .13) if on else 0
    c.select_font_face('Poppins', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(fs)
    tw = lambda s: c.text_extents(s).x_advance
    txts = ('OBUNA BO\u2018LING', 'OBUNA BO\u2018LDINGIZ') if kind == 'sub' else (first, 'RAHMAT!')
    h = fs * 2.05; ic = fs * (.85 if kind == 'sub' else 1.45); pad = fs * .72; gap = fs * .36
    width = lambda s: pad + ic + gap + tw(s) + ((gap * 1.2 + fs * .95) if kind == 'sub' else 0) + pad
    w = width(txts[0]) + (width(txts[1]) - width(txts[0])) * ease(k)
    sc = .85 + .15 * ease(u / .18) + .03 * math.sin(math.pi * cl((u - .1) / .25))
    sc *= 1 - .06 * math.sin(math.pi * cl((u - press + .13) / .26))
    c.push_group(); c.save(); c.translate(x, y + 14 * (1 - ease(u / .2))); c.scale(sc, sc)
    for i in range(8):                                     # soft shadow
        c.save(); c.translate(0, 4); pill(c, w + 2 * i, h + 2 * i); c.set_source_rgba(0, 0, 0, .055); c.fill(); c.restore()
    A, B = (RED, DARK) if kind == 'sub' else (DARK, BLUE)
    pill(c, w, h); c.set_source_rgb(*[p + (q - p) * k for p, q in zip(A, B)]); c.fill_preserve(); c.clip()
    s = txts[on]; ws = width(s); lx = -ws / 2 + pad
    if kind == 'sub':
        if on:
            c.set_source_rgb(*GOLD); c.set_line_width(fs * .17); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
            c.move_to(lx + ic * .02, ic * .04); c.line_to(lx + ic * .34, ic * .36); c.line_to(lx + ic * .92, -ic * .36); c.stroke()
        else:
            c.set_source_rgb(*WHITE); c.move_to(lx + ic * .1, -ic * .45); c.line_to(lx + ic * .9, 0); c.line_to(lx + ic * .1, ic * .45); c.close_path(); c.fill()
        ring = .22 * math.sin(22 * (u - press)) * math.exp(-4 * (u - press)) if on else 0
        bell(c, ws / 2 - pad - fs * .42, fs * 1.1, GOLD if on else WHITE, ring)
    else:
        q = ic * (1 + .22 * math.sin(math.pi * cl((u - press) / .3))) / thumb.get_height()
        c.save(); c.translate(lx + ic * .48, 0); c.rotate(-.22 * math.sin(math.pi * cl((u - press) / .3))); c.scale(q, q)
        c.set_source_surface(thumb, -thumb.get_width() / 2, -thumb.get_height() / 2); c.get_source().set_filter(cairo.FILTER_BEST); c.paint(); c.restore()
    c.set_source_rgb(*WHITE); c.move_to(lx + ic + gap, fs * .35); c.show_text(s); c.restore(); c.pop_group_to_source(); c.paint_with_alpha(a)
    if kind == 'sub':                                      # pointer comes from the lower right, presses, fades out fully
        m = ease((u - .45) / .4); ca = ease((u - .45) / .2) * (1 - ease((u - press - .15) / .2))
        if ca > 0: cursor(c, x + fs * (1.2 + 1.3 * (1 - m)), y + fs * (.35 + 1.2 * (1 - m)), fs * 1.25, ca)


def main(src, dst):
    dur, items = CFG[os.path.basename(os.path.dirname(os.path.abspath(__file__)))]; thumb = emoji('\U0001F44D')
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
        '-filter_complex', '[1:v]scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[o];[0:v][o]overlay=format=yuv420:eof_action=pass,format=yuv420p[v]',
        '-map', '[v]', '-map', '0:a', '-c:a', 'copy', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-g', '60', '-r', str(FPS),
        '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
    for n in range(round(dur * FPS)):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
        for it in items: badge(c, n / FPS + 1e-6, it, thumb)
        s.flush(); b = np.ndarray((H, W, 4), np.uint8, s.get_data()).copy(); m = b[..., 3] > 0
        if m.any():                                        # premultiplied -> straight alpha
            v = b[m].astype(np.float32); v[:, :3] = np.minimum(255, v[:, :3] * 255 / v[:, 3:] + .5); b[m] = v.astype(np.uint8)
        p.stdin.write(b.tobytes())
    p.stdin.close(); sys.exit(p.wait())


if __name__ == '__main__': main(*sys.argv[1:3])
