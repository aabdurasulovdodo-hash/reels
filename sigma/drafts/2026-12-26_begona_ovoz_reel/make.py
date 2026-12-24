#!/usr/bin/env python3
""""Begona ovoz" Reel for @har_kuni_ai_uz: source video + our own "Obuna bo'ling" ending + cover.

  python3 make.py [--cover-only] [--stills 0,12,30 --out DIR]

Frames 0..CUT-1 come from the source; from frame CUT (first frame with a trace of the old end card)
to the end everything is redrawn here. Total length and the source audio stay the same; only a soft
synthesised click is mixed in at the button press.
"""
import argparse, math, os, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "sigma"))
import render as rd  # noqa: E402
from render import MINT, VIOLET, VIOLET_LIGHT, WHITE, HANDLE, font, p  # noqa: E402

SRC = os.path.join(ROOT, "birsahifa/drafts/2026-12-24_begona_ovoz/2026-12-24_begona_ovoz.mp4")
W, H, FPS = 1080, 1920, 30
rd.H = H                             # render.py is laid out for 4:5 slides
CUT, TOTAL = 1179, 1253              # 39.300 s; 74 new frames = 2.467 s
N = TOTAL - CUT
SS = rd.SS                           # everything is composed at 2x and reduced
DARK = (8, 12, 30)
CX, CY = 540, 850                    # button centre
BW, BH = 750, 180
HANDLE_Y = 1040
PRESS = 27                           # frame (from CUT) of the click
COVER_FRAME = 512


def clamp(v, a=0.0, b=1.0): return max(a, min(b, v))
def e_out(k): return 1 - (1 - clamp(k)) ** 3
def e_io(k): k = clamp(k); return k * k * (3 - 2 * k)


def spring(t, f=2.5, d=10.5):
    """0 -> 1 with a soft overshoot; t in seconds."""
    return 0.0 if t <= 0 else 1 - math.exp(-d * t) * math.cos(2 * math.pi * f * t)


# ------------------------------------------------------------ hand (signed distance shapes)
def make_hand():
    """Pointing cartoon hand, index fingertip at the returned anchor. Returns (RGBA image, anchor)."""
    ox, oy, w, h = 150, 50, 400, 580
    k = SS * 2
    yy, xx = np.mgrid[0:h * k, 0:w * k].astype(np.float32)
    x, y = (xx + .5) / k - ox, (yy + .5) / k - oy

    def cap(ax, ay, bx, by, r1, r2=None):
        r2 = r1 if r2 is None else r2
        vx, vy = bx - ax, by - ay
        t = np.clip(((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy), 0, 1)
        return np.hypot(x - ax - t * vx, y - ay - t * vy) - (r1 + (r2 - r1) * t)

    def box(x0, y0, x1, y1, r):
        qx = np.abs(x - (x0 + x1) / 2) - (x1 - x0) / 2 + r
        qy = np.abs(y - (y0 + y1) / 2) - (y1 - y0) / 2 + r
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r

    def smin(a, b, s):
        q = np.clip(.5 + .5 * (b - a) / s, 0, 1)
        return b + (a - b) * q - s * q * (1 - q)

    def aa(d): return np.clip(.5 - d * k / 2, 0, 1)

    index = cap(0, 32, 2, 230, 31, 35)
    mid, ring, pinky = cap(66, 186, 66, 260, 33), cap(127, 196, 125, 262, 31), cap(181, 214, 176, 268, 27)
    palm = box(-32, 210, 204, 392, 66)
    thumb = smin(cap(-74, 226, -44, 296, 27, 33), cap(-44, 296, 20, 350, 33, 44), 14)
    wrist = box(18, 340, 158, 480, 30)
    skin = smin(smin(palm, wrist, 40), index, 10)
    skin = smin(skin, thumb, 22)
    for f in (mid, ring, pinky):
        skin = smin(skin, f, 5)
    cuff = box(-4, 428, 180, 492, 24)
    sleeve = box(10, 470, 166, 524, 22)

    rgb = np.zeros(x.shape + (3,), np.float32) + np.array(DARK, np.float32)

    def paint(col, a):
        rgb[:] = rgb * (1 - a[..., None]) + np.asarray(col, np.float32) * a[..., None]

    LINE = 6.5
    # sleeve, cuff
    paint((88, 52, 190), aa(sleeve))
    # skin
    a_skin = aa(skin)
    paint(DARK, aa(skin - LINE))
    paint((255, 200, 160), a_skin)
    shade = np.clip((x * .8 + y * .25 - 95) / 170, 0, 1) * .5             # soft side shade
    paint((238, 158, 118), a_skin * shade)
    rim = np.clip(1 + skin / 13, 0, 1) * np.clip((x + 60) / 200, 0, 1)      # inner edge shade
    paint((226, 140, 104), a_skin * rim * .55)
    paint((255, 228, 200), aa(cap(-14, 40, -13, 170, 5)) * .75)             # highlight on the index
    # nail
    paint((255, 236, 224), aa(box(-15, 9, 17, 51, 15)))
    # finger creases
    for ax, ay, bx, by in ((34, 176, 35, 272), (97, 200, 96, 276), (155, 216, 153, 276)):
        paint((150, 78, 62), aa(cap(ax, ay, bx, by, 3.4, 2.4)) * a_skin)
    paint((196, 112, 84), aa(cap(-20, 318, 22, 292, 2.8, 2.0)) * a_skin * .8)  # thumb crease
    paint(DARK, aa(cuff - LINE))
    paint(MINT, aa(cuff))
    paint((22, 178, 142), aa(cuff) * np.clip((x - 90) / 90, 0, 1) * .8)
    paint((190, 255, 236), aa(cap(18, 446, 120, 446, 4)) * .8)
    # light keyline so the hand reads on navy
    alpha = aa(np.minimum(np.minimum(skin, cuff), sleeve) - LINE)
    im = Image.fromarray(np.dstack([rgb, alpha * 255]).clip(0, 255).astype(np.uint8), "RGBA")
    return im.resize((w * SS, h * SS), Image.LANCZOS), (ox * SS, oy * SS)


# ------------------------------------------------------------ button
PAD = 90


def make_button(done):
    w, h = p(BW + 2 * PAD), p(BH + 2 * PAD)
    box = [p(PAD), p(PAD), p(PAD + BW) - 1, p(PAD + BH) - 1]
    r = p(BH / 2)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle(box, radius=r, fill=255)
    glow = m.filter(ImageFilter.GaussianBlur(p(32))).point(lambda v: int(v * .60))
    im = Image.new("RGBA", (w, h), (MINT if done else VIOLET) + (0,))
    im.putalpha(glow)
    g = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    c1, c2 = ((64, 240, 196), (24, 204, 158)) if done else ((158, 116, 255), (116, 66, 232))
    arr = np.repeat(np.array(c1) * (1 - g) + np.array(c2) * g, w, 1)
    face = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
    face.putalpha(m)
    im.alpha_composite(face)
    d = ImageDraw.Draw(im)
    line = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    ImageDraw.Draw(line).rounded_rectangle([box[0] + p(5), box[1] + p(5), box[2] - p(5), box[3] - p(5)],
                                           radius=r - p(5), outline=(255, 255, 255, 80), width=p(3))
    im.alpha_composite(line)
    d = ImageDraw.Draw(im)
    f = font("bold", 69)
    cy = p(PAD + BH / 2)
    if done:
        s, col = "Obuna bo‘ldingiz", DARK
        tw, gap, ck = f.getlength(s), p(26), p(56)
        x0 = w / 2 - (tw + gap + ck) / 2
        d.text((x0, cy), s, font=f, fill=col, anchor="lm")
        a = x0 + tw + gap
        pts = [(a, cy + p(2)), (a + p(20), cy + p(22)), (a + p(56), cy - p(22))]
        d.line(pts, fill=col, width=p(12), joint="curve")
        for q in pts:
            d.ellipse([q[0] - p(6), q[1] - p(6), q[0] + p(6), q[1] + p(6)], fill=col)
    else:
        d.text((w / 2, cy), "Obuna bo‘ling", font=font("bold", 82), fill=WHITE, anchor="mm")
    return im


# ------------------------------------------------------------ compositing
def put(base, spr, anchor, xy, scale=1.0, rot=0.0, alpha=1.0):
    """Paste spr so that its anchor (2x px) lands on xy (1x px), scaled and rotated, subpixel."""
    if alpha <= 0 or scale <= .01:
        return
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    X, Y = xy[0] * SS, xy[1] * SS
    cs = [(ca * (cx - anchor[0]) * scale - sa * (cy - anchor[1]) * scale + X,
           sa * (cx - anchor[0]) * scale + ca * (cy - anchor[1]) * scale + Y)
          for cx in (0, spr.width) for cy in (0, spr.height)]
    x0, y0 = math.floor(min(c[0] for c in cs)), math.floor(min(c[1] for c in cs))
    x1, y1 = math.ceil(max(c[0] for c in cs)), math.ceil(max(c[1] for c in cs))
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, base.width), min(y1, base.height)
    if x1 <= x0 or y1 <= y0:
        return
    dx, dy = x0 - X, y0 - Y
    m = (ca / scale, sa / scale, (ca * dx + sa * dy) / scale + anchor[0],
         -sa / scale, ca / scale, (-sa * dx + ca * dy) / scale + anchor[1])
    # premultiplied resampling: no dark/bright fringes
    t = spr.convert("RGBa").transform((x1 - x0, y1 - y0), Image.AFFINE, m, Image.BICUBIC).convert("RGBA")
    if alpha < 1:
        t.putalpha(t.getchannel("A").point(lambda v: int(v * alpha + .5)))
    base.paste(t, (x0, y0), t)


def particles():
    rng = np.random.default_rng(26)
    out = []
    cols = [MINT, VIOLET_LIGHT, WHITE, MINT, VIOLET]
    for i in range(44):
        # start on the button outline, fly outward
        a = 2 * math.pi * (i + rng.uniform(-.3, .3)) / 44
        out.append(dict(x=CX + math.cos(a) * BW * .46, y=CY + math.sin(a) * BH * .46,
                        vx=math.cos(a) * rng.uniform(120, 260), vy=math.sin(a) * rng.uniform(300, 560) - 90,
                        r=rng.uniform(6, 13), col=cols[i % 5], life=rng.uniform(.55, .85), kind=i % 3,
                        rot=rng.uniform(0, 6.3), vr=rng.uniform(-7, 7)))
    return out


class Ending:
    def __init__(self):
        bg = rd.background(3, "tr").convert("RGB")
        yy, xx = np.mgrid[0:bg.height, 0:bg.width].astype(np.float32)
        dist = np.hypot((xx - CX * SS) / (760 * SS), (yy - CY * SS) / (620 * SS))
        a = (np.clip(1 - dist, 0, 1) ** 1.8 * .36)[..., None]
        arr = np.asarray(bg, np.float32)
        arr = arr * (1 - a) + np.array(VIOLET, np.float32) * a
        self.bg = Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB")
        self.b0, self.b1 = make_button(False), make_button(True)
        self.ba = (self.b0.width / 2, self.b0.height / 2)
        self.flash = Image.new("RGBA", self.b0.size, (255, 255, 255, 0))
        ImageDraw.Draw(self.flash).rounded_rectangle([p(PAD), p(PAD), p(PAD + BW) - 1, p(PAD + BH) - 1],
                                                     radius=p(BH / 2), fill=WHITE + (255,))
        self.hand, self.ha = make_hand()
        f = font("bold", 58)
        self.h = Image.new("RGBA", (int(f.getlength(HANDLE)) + p(20), p(100)), (255, 255, 255, 0))
        ImageDraw.Draw(self.h).text((self.h.width / 2, p(50)), HANDLE, font=f, fill=WHITE, anchor="mm")
        self.parts = particles()

    def frame(self, i):
        im = self.bg.copy()
        t, tp = i / FPS, (i - PRESS) / FPS
        # button scale: pop, squeeze under the finger, bounce back
        s = .30 + .70 * spring(t + 2 / FPS)
        if -3 <= i - PRESS < 0:
            s *= 1 - .07 * e_io((i - PRESS + 3) / 3)
        elif tp >= 0:
            s *= 1 - .07 * math.exp(-9 * tp) * math.cos(2 * math.pi * 2.8 * tp)
        # ring wave behind the button
        if 0 <= tp < .5:
            k = e_out(tp / .5)
            g = 6 + 74 * k
            ov = Image.new("RGBA", im.size, MINT + (0,))
            ImageDraw.Draw(ov).rounded_rectangle(
                [p(CX - BW / 2 - g), p(CY - BH / 2 - g), p(CX + BW / 2 + g), p(CY + BH / 2 + g)],
                radius=p(BH / 2 + g), outline=MINT + (int(170 * (1 - k)),), width=p(6))
            im.paste(ov, (0, 0), ov)
        self.draw_parts(im, tp)
        put(im, self.b0 if tp < 0 else self.b1, self.ba, (CX, CY), s)
        if 0 <= i - PRESS < 4:                         # short flash hides the label swap
            put(im, self.flash, self.ba, (CX, CY), s, alpha=(.6, .38, .2, .08)[i - PRESS])
        ka = e_out((t - .10) / .25)
        put(im, self.h, (self.h.width / 2, self.h.height / 2), (CX, HANDLE_Y + 24 * (1 - ka)), alpha=ka)
        self.draw_hand(im, i)
        return im.resize((W, H), Image.LANCZOS)

    def draw_parts(self, im, tp):
        if tp < 0:
            return
        d = ImageDraw.Draw(im, "RGBA")
        for q in self.parts:
            k = tp / q["life"]
            if k >= 1:
                continue
            e = (1 - math.exp(-3.2 * tp)) / 3.2 * 1.6
            x, y = (q["x"] + q["vx"] * e) * SS, (q["y"] + q["vy"] * e + 230 * tp * tp) * SS
            r = q["r"] * SS * (1 - k ** 3)
            col = q["col"] + (int(255 * (1 - k ** 4)),)
            if q["kind"] == 0:
                d.ellipse([x - r, y - r, x + r, y + r], fill=col)
            else:
                a = q["rot"] + q["vr"] * tp
                n, r2 = (4, 1.0) if q["kind"] == 1 else (8, .42)     # diamond / 4-point spark
                pts = [(x + math.cos(a + 2 * math.pi * j / n) * r * 1.35 * (r2 if j % 2 else 1),
                        y + math.sin(a + 2 * math.pi * j / n) * r * 1.35 * (r2 if j % 2 else 1))
                       for j in range(n)]
                d.polygon(pts, fill=col)

    def draw_hand(self, im, i):
        tip = (CX + 175, CY + 48)                      # touch point: right-lower part of the button
        start, hover, out = (1010, 2010), (tip[0] + 26, tip[1] + 62), (1100, 2050)
        t0 = 8
        if i < t0:
            return
        if i <= PRESS - 5:                             # fly in along a gentle arc
            k = e_out((i - t0) / (PRESS - 5 - t0))
            x = start[0] + (hover[0] - start[0]) * k + 40 * math.sin(math.pi * k)
            y = start[1] + (hover[1] - start[1]) * k
            s, rot = 1.06, -24 + 6 * (1 - k)
        elif i <= PRESS + 3:                           # press and stay down
            k = e_io((i - PRESS + 5) / 5)
            x, y = hover[0] + (tip[0] - hover[0]) * k, hover[1] + (tip[1] - hover[1]) * k
            s, rot = 1.06 - .06 * k, -24
        else:                                          # leave
            k = clamp((i - PRESS - 3) / 14) ** 2
            if k >= 1:
                return
            x, y = tip[0] + (out[0] - tip[0]) * k, tip[1] + (out[1] - tip[1]) * k
            s, rot = 1 + .06 * math.sqrt(k), -24 + 8 * k
        put(im, self.hand, self.ha, (x, y), s, rot)


# ------------------------------------------------------------ audio
def mix_click(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", SRC, "-map", "0:a", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    sr = 48000
    n = int(.12 * sr)
    t = np.arange(n) / sr
    nz = np.random.default_rng(1).normal(0, 1, n)
    nz = np.convolve(nz, np.ones(5) / 5, "same")
    c = (.5 * np.sin(2 * np.pi * (900 * t - 1800 * t * t)) * np.exp(-t * 75) + .35 * nz * np.exp(-t * 420)
         + .22 * np.sin(2 * np.pi * 1760 * t) * np.exp(-t * 45)) * np.clip(t * 2000, 0, 1) * .20
    s0 = int((CUT + PRESS) / FPS * sr)
    a[s0:s0 + n] += c[:, None].astype(np.float32)
    with wave.open(path, "wb") as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(sr)
        f.writeframes((a.clip(-1, 1) * 32767).round().astype("<i2").tobytes())


# ------------------------------------------------------------ cover
def cover():
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", SRC, "-vf", f"select=eq(n\\,{COVER_FRAME})",
                          "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"],
                         capture_output=True, check=True).stdout
    import io
    fr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB"), np.float32)
    dy = 240                                            # move the figure into the 4:5 crop
    # extend the dark backdrop upwards: colour of the top rows, blurred sideways, with matching grain
    row = np.tile(fr[:4].mean(0)[None], (64, 1, 1)).astype(np.uint8)
    row = np.asarray(Image.fromarray(row).filter(ImageFilter.GaussianBlur(30)), np.float32)[32]
    top = np.tile(row[None], (dy, 1, 1)) + np.random.default_rng(2).normal(0, 1.2, (dy, W, 1))
    arr = np.vstack([top, fr])[:H]
    y = np.arange(H, dtype=np.float32)[:, None, None]
    # solid navy below the chest hides the source subtitle completely
    k = np.clip((y - 1000) / 330, 0, 1)
    k = k * k * (3 - 2 * k)
    arr = arr * (1 - k) + np.array((9, 12, 30), np.float32) * k
    xx = np.arange(W, dtype=np.float32)[None, :, None]
    g = np.clip(1 - np.hypot((xx - 540) / 900, (y - 1900) / 520), 0, 1) ** 1.8 * .30     # violet glow
    arr = arr * (1 - g) + np.array(VIOLET, np.float32) * g
    arr += np.random.default_rng(3).normal(0, 1.0, (H, W, 1))
    im = Image.fromarray(arr.clip(0, 255).astype(np.uint8)).resize((W * SS, H * SS), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    f = font("extrabold", 102)
    d.text((p(540), p(1235)), "Do‘stingiz ovozi.", font=f, fill=WHITE, anchor="mm")
    d.text((p(540), p(1360)), "Lekin u emas.", font=f, fill=MINT, anchor="mm")
    rd.gradient_bar(im, 420, 1452, 240, 12)
    d.text((p(540), p(1530)), HANDLE, font=font("bold", 44), fill=(214, 220, 240), anchor="mm")
    im.resize((W, H), Image.LANCZOS).save(os.path.join(HERE, "cover.jpg"), quality=94, subsampling=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cover-only", action="store_true")
    ap.add_argument("--stills"); ap.add_argument("--out", default=".")
    a = ap.parse_args()
    if a.stills:
        e = Ending()
        for i in map(int, a.stills.split(",")):
            e.frame(i).save(os.path.join(a.out, f"e{i:03d}.png"))
        return
    cover()
    if a.cover_only:
        return
    e = Ending()
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, "a.wav")
        mix_click(wav)
        bt = "in_range=pc:out_range=tv:out_color_matrix=bt709"
        fc = (f"[0:v]trim=end_frame={CUT},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[a];"
              f"[1:v]scale={bt},format=yuv420p,setsar=1[b];[a][b]concat=n=2:v=1,fps={FPS}[v]")
        rawf = os.path.join(td, "end.rgb")
        with open(rawf, "wb") as fh:
            for i in range(N):
                fh.write(e.frame(i).tobytes())
        # two-pass at 8.1 Mbit/s (same rate as the source): a plain crf encode goes over the 45 MB limit
        inp = ["ffmpeg", "-y", "-v", "error", "-i", SRC, "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{W}x{H}", "-r", str(FPS), "-i", rawf, "-i", wav, "-filter_complex", fc, "-map", "[v]"]
        enc = ["-c:v", "libx264", "-preset", "medium", "-b:v", "8100k", "-maxrate", "16M", "-bufsize", "16M",
               "-pix_fmt", "yuv420p", "-profile:v", "high", "-color_range", "tv", "-colorspace", "bt709",
               "-color_primaries", "bt709", "-color_trc", "bt709", "-passlogfile", os.path.join(td, "x")]
        subprocess.run(inp + enc + ["-pass", "1", "-an", "-f", "null", "-"], check=True)
        subprocess.run(inp + ["-map", "2:a"] + enc + [
            "-pass", "2", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-map_metadata", "-1",
            "-movflags", "+faststart", os.path.join(HERE, "reel.mp4")], check=True)


if __name__ == "__main__":
    main()
