#!/usr/bin/env python3
"""Sigma carousel renderer for @har_kuni_ai_uz.

Usage:  python3 sigma/render.py <draft_dir> --dars N
Reads <draft_dir>/slides.json, writes <draft_dir>/slide_01.jpg ... (1080x1350, RGB, q92).

Slide types:
  cover    {title, subtitle, highlight?, confetti?}   confetti: true = festive spark dots
  tool     {num, title, url, use, free, prompt, note?}
  prompts  {title, items: [{num, title, prompt} x2]}
  compare  {title, bad, good, why?}                   YOMON / YAXSHI prompt cards + closing remark
  facts    {title, items: [{big, text, source?} x3]}  cards; source line (>= 26px) is optional
  cta      {title, subtitle, note?, highlight?}
  text     {title, subtitle | text}                   plain text slide
Optional "app" (where the prompt is pasted, e.g. "ChatGPT") prints "Qayerga: ChatGPT" on the
prompt card: on a `prompts` item (or on the slide, as the default for its items), `tool`
(TAYYOR PROMPT card) and `compare` (YAXSHI card). Without the key nothing is printed.
On every slide except the cover the headline's cap line sits at HEAD_CAP_Y.
[bracketed] placeholders are mint in prompts and compare.good. In prompts, compare and facts,
text that cannot fit raises ValueError. An unknown or missing type raises ValueError before
any image is written.
"""
import argparse
import json
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------- constants
W, H = 1080, 1350
SS = 2                      # supersampling factor
M = 90                      # outer margin (1x px)
FONT_DIR = "/usr/share/fonts/opentype/inter"

NAVY_TOP = (11, 16, 38)     # #0b1026
NAVY_BOT = (17, 26, 58)     # #111a3a
CARD = (24, 34, 74)         # lighter navy card
CARD_LINE = (44, 56, 108)
MINT = (34, 224, 176)       # #22e0b0
VIOLET = (139, 92, 246)     # #8b5cf6
VIOLET_LIGHT = (167, 139, 250)
WHITE = (255, 255, 255)
MUTED = (170, 179, 209)     # #aab3d1
RED = (255, 107, 122)       # "bad example" accent
RED_CARD = (50, 27, 56)     # red-tinted navy
RED_LINE = (112, 52, 82)
MINT_CARD = (17, 47, 72)    # mint-tinted navy
MINT_LINE = (32, 104, 112)
HANDLE = "@har_kuni_ai_uz"

CONTENT_TOP = 196           # below header
CONTENT_BOT = 1180          # above footer
HEAD_CAP_Y = 210            # top of the headline's capital letters on all inner slides

_font_cache = {}


def font(weight, size):
    name = {
        "regular": "Inter-Regular.otf", "medium": "Inter-Medium.otf",
        "semibold": "Inter-SemiBold.otf", "bold": "Inter-Bold.otf",
        "extrabold": "Inter-ExtraBold.otf", "black": "Inter-Black.otf",
        "dbold": "InterDisplay-Bold.otf", "dextra": "InterDisplay-ExtraBold.otf",
    }[weight]
    key = (name, int(round(size * SS)))
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(os.path.join(FONT_DIR, name), key[1])
    return _font_cache[key]


def p(v):
    return int(round(v * SS))


def strip_emoji(s):
    # never render emoji / pictographs (Inter lacks them)
    return re.sub(r"[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F\u200D]", "", s).strip()


# ---------------------------------------------------------------- text layout
def text_w(f, s):
    return f.getlength(s) / SS


def wrap_tokens(tokens, f, maxw):
    """tokens: list of (word, color). Returns list of lines (list of tokens).
    Breaks over-long words by characters so nothing overflows."""
    lines, cur, curw = [], [], 0.0
    sp = text_w(f, " ")
    for word, col in tokens:
        ww = text_w(f, word)
        if ww > maxw:  # hard-break very long word onto its own lines
            if cur:
                lines.append(cur)
                cur, curw = [], 0.0
            chunk = ""
            for ch in word:
                if chunk and text_w(f, chunk + ch) > maxw:
                    lines.append([(chunk, col)])
                    chunk = ch
                else:
                    chunk += ch
            word, ww = chunk, text_w(f, chunk)
        add = ww if not cur else sp + ww
        if cur and curw + add > maxw:
            lines.append(cur)
            cur, curw = [(word, col)], ww
        else:
            cur.append((word, col))
            curw += add
    if cur:
        lines.append(cur)
    return lines


def tokenize(text, color, highlight=None, hcolor=MINT):
    highlight = [h.lower() for h in (highlight or [])]
    out = []
    # split on ordinary whitespace only: a no-break space (U+00A0) keeps words on one line
    for w in re.split(r"[^\S\u00a0]+", text.strip()):
        if not w:
            continue
        # "10\u00a0ta" is highlighted as a unit when any of its words is highlighted
        hit = any(re.sub(r"[^\w’‘ʻ'-]", "", part).lower() in highlight
                  for part in w.split("\u00a0"))
        out.append((w, hcolor if hit else color))
    # keep a bare number glued to the next word ("15 ta") when same colour
    merged = []
    for w, c in out:
        if merged and re.fullmatch(r"\d+", merged[-1][0]) and merged[-1][1] == c:
            merged[-1] = (merged[-1][0] + "\u00a0" + w, c)
        else:
            merged.append((w, c))
    return merged


class TextBlock:
    """Wrapped (optionally multi-colour) paragraph with auto-shrink."""

    def __init__(self, tokens, weight, size, maxw, lh=1.22, max_lines=None, min_size=None,
                 track=0):
        self.weight, self.maxw, self.lh, self.tokens = weight, maxw, lh, tokens
        min_size = min_size or size * 0.6
        s = size
        while True:
            f = font(weight, s)
            lines = wrap_tokens(tokens, f, maxw)
            widest = max((text_w(f, w) for w, _ in tokens), default=0)
            ok_lines = max_lines is None or len(lines) <= max_lines
            if (ok_lines and widest <= maxw) or s <= min_size:
                break
            s -= 2
        # avoid a lone orphan word on the last line: tighten width, same line count
        if len(lines) > 1 and len(lines[-1]) == 1:
            n = len(lines)
            tw_ = maxw
            widest = max(text_w(f, w) for w, _ in tokens)
            while tw_ - 10 > max(maxw * 0.72, widest):
                tw_ -= 10
                trial = wrap_tokens(tokens, f, tw_)
                if len(trial) != n:
                    break
                if len(trial[-1]) > 1:
                    lines = trial
                    break
        self.size, self.font, self.lines = s, f, lines
        asc, desc = f.getmetrics()
        self.asc = asc / SS
        self.line_h = s * lh
        # visual height: full lines + last line's descent trimmed
        self.height = self.line_h * (len(lines) - 1) + (asc + desc) / SS

    def width(self):
        sp = text_w(self.font, " ")
        return max(sum(text_w(self.font, w) for w, _ in ln) + sp * (len(ln) - 1)
                   for ln in self.lines)

    def draw(self, d, x, y, align="left"):
        sp = text_w(self.font, " ")
        for i, ln in enumerate(self.lines):
            lw = sum(text_w(self.font, w) for w, _ in ln) + sp * (len(ln) - 1)
            cx = x if align == "left" else x + (self.maxw - lw) / 2
            cy = y + i * self.line_h
            for w, col in ln:
                d.text((p(cx), p(cy)), w, font=self.font, fill=col, anchor="la")
                cx += text_w(self.font, w) + sp


def simple(text, weight, size, maxw, color=WHITE, **kw):
    return TextBlock(tokenize(text, color), weight, size, maxw, **kw)


# ---------------------------------------------------------------- background
def background(seed=0, variant="tr"):
    w, h = p(W), p(H)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = (yy / h * 0.8 + xx / w * 0.2)
    top, bot = np.array(NAVY_TOP, np.float32), np.array(NAVY_BOT, np.float32)
    arr = top[None, None, :] * (1 - t[..., None]) + bot[None, None, :] * t[..., None]

    def glow(cx, cy, r, color, alpha):
        dist = np.sqrt(((xx - cx) / r) ** 2 + ((yy - cy) / r) ** 2)
        a = np.clip(1 - dist, 0, 1) ** 2.2 * alpha
        return a[..., None] * (np.array(color, np.float32)[None, None, :] - arr)

    if variant == "tr":
        arr += glow(w * 0.92, h * 0.06, w * 0.75, VIOLET, 0.30)
        arr += glow(w * 0.02, h * 0.98, w * 0.55, MINT, 0.07)
    else:
        arr += glow(w * 0.10, h * 0.02, w * 0.70, VIOLET, 0.26)
        arr += glow(w * 0.98, h * 0.95, w * 0.55, MINT, 0.07)
    # subtle noise to avoid banding
    rng = np.random.default_rng(seed)
    arr += rng.normal(0, 1.4, arr.shape).astype(np.float32)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    # faint dot grid
    dots = Image.new("L", (w, h), 0)
    dd = ImageDraw.Draw(dots)
    step = p(36)
    r = p(1.6)
    for y in range(p(18), h, step):
        for x in range(p(18), w, step):
            dd.ellipse((x - r, y - r, x + r, y + r), fill=255)
    # fade dot grid: stronger top-right, vanishing elsewhere
    fade = np.clip(1 - np.sqrt(((xx - w) / (w * 0.9)) ** 2 + (yy / (h * 0.55)) ** 2), 0, 1)
    mask = (np.asarray(dots, np.float32) * fade * 0.10).astype(np.uint8)
    img.paste(Image.new("RGB", (w, h), (190, 200, 255)), (0, 0), Image.fromarray(mask, "L"))
    return img


def overlay_shape(img, draw_fn, color, alpha, blur=0):
    """Draw a shape on a mask and alpha-blend color into img."""
    m = Image.new("L", img.size, 0)
    draw_fn(ImageDraw.Draw(m))
    if blur:
        m = m.filter(ImageFilter.GaussianBlur(p(blur)))
    m = m.point(lambda v: int(v * alpha))
    img.paste(Image.new("RGB", img.size, color), (0, 0), m)


# ---------------------------------------------------------------- chrome
def rrect(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle([p(box[0]), p(box[1]), p(box[2]), p(box[3])], radius=p(r),
                        fill=fill, outline=outline, width=p(width) if outline else 0)


def draw_chrome(img, d, idx, total, dars, show_hint=False):
    # pill top-left
    f = font("bold", 27)
    label = f"AI darsi #{dars}"
    tw = text_w(f, label)
    ph, px_ = 58, 26
    rrect(d, (M, M, M + tw + 2 * px_, M + ph), ph / 2, fill=MINT)
    d.text((p(M + px_), p(M + ph / 2)), label, font=f, fill=NAVY_TOP, anchor="lm")
    # counter top-right
    fc = font("semibold", 30)
    txt = f"{idx}/{total}" + ("" if idx == total else "  →")
    d.text((p(W - M), p(M + ph / 2)), txt, font=fc, fill=MUTED, anchor="rm")
    # footer handle
    fh = font("medium", 28)
    d.text((p(M), p(H - M)), HANDLE, font=fh, fill=MUTED, anchor="ls")
    if show_hint:
        fhint = font("semibold", 30)
        d.text((p(W - M), p(H - M)), "Varaqlang  →", font=fhint, fill=MINT, anchor="rs")


def info_dot(d, x, y, size, color=MUTED):
    """Circle with an 'i' drawn from shapes (no glyph dependency)."""
    r = size / 2
    cx, cy = x + r, y + r
    d.ellipse([p(cx - r), p(cy - r), p(cx + r), p(cy + r)], outline=color, width=p(2.4))
    d.ellipse([p(cx - 2), p(cy - r * 0.52 - 2), p(cx + 2), p(cy - r * 0.52 + 2)], fill=color)
    d.rounded_rectangle([p(cx - 1.6), p(cy - r * 0.18), p(cx + 1.6), p(cy + r * 0.55)],
                        radius=p(1.6), fill=color)


def gradient_bar(img, x, y, w, h):
    bw, bh = p(w), p(h)
    g = np.linspace(0, 1, bw, dtype=np.float32)[None, :, None]
    a, b = np.array(MINT, np.float32), np.array(VIOLET, np.float32)
    arr = np.repeat(a * (1 - g) + b * g, bh, axis=0).astype(np.uint8)
    bar = Image.fromarray(arr, "RGB")
    m = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, bw - 1, bh - 1], radius=bh // 2, fill=255)
    img.paste(bar, (p(x), p(y)), m)


# ---------------------------------------------------------------- layout engine
def stack(blocks, top=CONTENT_TOP, bot=CONTENT_BOT, center=True, max_extra=36):
    """blocks: list of (height, draw_fn(y), gap_after). Returns start y list."""
    total = sum(b[0] for b in blocks) + sum(b[2] for b in blocks[:-1])
    avail = bot - top
    left = avail - total
    gaps = len(blocks) - 1
    extra = min(max_extra, max(0, left) / (gaps + 2)) if gaps else 0
    y = top + (max(0, left - extra * gaps) / 2 if center else 0)
    for i, (h, fn, g) in enumerate(blocks):
        fn(y)
        y += h + (g + extra if i < len(blocks) - 1 else 0)
    return total <= avail


def fits(blocks, top=CONTENT_TOP, bot=CONTENT_BOT):
    return sum(b[0] for b in blocks) + sum(b[2] for b in blocks[:-1]) <= bot - top


def head_top(tb, inset=0):
    """Start y of the first block so that headline `tb` (drawn `inset` px below the block's
    top) has its capital letters at HEAD_CAP_Y, whatever its font size."""
    return HEAD_CAP_Y - tb.font.getbbox("H", anchor="la")[1] / SS - inset


def stack_pinned(blocks, top, bot=CONTENT_BOT, max_extra=24, grow=(), max_grow=48):
    """Like stack(), but the first block always starts at `top`. Spare height goes to the gaps
    first, then into the blocks listed in `grow`, whose draw_fn is called as fn(y, extra_h)."""
    left = max(0, bot - top - sum(b[0] for b in blocks) - sum(b[2] for b in blocks[:-1]))
    gaps = len(blocks) - 1
    extra = min(max_extra, left / (gaps + len(grow))) if gaps else 0
    grown = min(max_grow, (left - extra * gaps) / len(grow)) if grow else 0
    y = top
    for i, (h, fn, g) in enumerate(blocks):
        if i in grow:
            fn(y, grown)
            h += grown
        else:
            fn(y)
        y += h + g + extra


def app_block(app, maxw, color, size=30):
    """One-line "Qayerga: <app>" label for a prompt card, or None when there is no app."""
    app = strip_emoji(app or "")
    if not app:
        return None
    b = TextBlock([("Qayerga:", MUTED)] + tokenize(app, color), "semibold", size, maxw,
                  max_lines=1, min_size=26)
    if not block_ok(b, 1):
        raise ValueError(f"'app' {app!r} does not fit on one line, shorten it")
    return b


def draw_confetti(img, avoid, seed=2027, count=30):
    """Sparse festive dots, dashes and sparks that keep clear of the `avoid` boxes (1x px)."""
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(img, "RGBA")
    colors = [MINT, VIOLET_LIGHT, WHITE, VIOLET]
    placed = []
    for _ in range(6000):
        if len(placed) >= count:
            break
        x, y = rng.uniform(24, W - 24), rng.uniform(24, H - 24)
        # dense in the top-right corner, fading out towards the title
        near = max(0.0, 1 - float(np.hypot((W - x) / 950, y / 800)))
        if rng.random() > near:
            continue
        size = rng.uniform(4, 8) + 4 * near
        gap = size + 22
        if any(a - gap < x < c + gap and b - gap < y < e + gap for a, b, c, e in avoid):
            continue
        if any(np.hypot(x - u, y - v) < 62 for u, v in placed):
            continue
        kind, ang = len(placed) % 4, rng.uniform(0, np.pi)
        fill = colors[int(rng.integers(len(colors)))] + (int(120 + 110 * min(1, near * 1.6)),)
        placed.append((x, y))
        if kind == 1:        # short paper strip
            dx, dy = np.cos(ang), np.sin(ang)
            a, b = size * 1.3, size * 0.45
            pts = [(a, b), (a, -b), (-a, -b), (-a, b)]
            d.polygon([(p(x + u * dx - v * dy), p(y + u * dy + v * dx)) for u, v in pts],
                      fill=fill)
        elif kind == 3:      # four-point spark
            pts = [(size * (1.7 if k % 2 == 0 else 0.42), k * np.pi / 4) for k in range(8)]
            d.polygon([(p(x + r * np.cos(t)), p(y + r * np.sin(t))) for r, t in pts], fill=fill)
        else:                # dot
            r = size * 0.62
            d.ellipse([p(x - r), p(y - r), p(x + r), p(y + r)], fill=fill)


def accent_card(img, d, y, h, accent, fill=CARD, line=CARD_LINE, border=8):
    """Full-width rounded card with a coloured left edge."""
    from PIL import ImageChops
    rrect(d, (M, y, W - M, y + h), 28, fill=fill, outline=line, width=1.5)
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([p(M), p(y), p(W - M), p(y + h)], radius=p(28), fill=255)
    strip = Image.new("L", img.size, 0)
    ImageDraw.Draw(strip).rectangle([p(M), p(y), p(M + border), p(y + h)], fill=255)
    img.paste(Image.new("RGB", img.size, accent), (0, 0), ImageChops.multiply(m, strip))


def block_ok(b, max_lines=None):
    """True when no single word is wider than the block and the line limit is respected."""
    return (all(text_w(b.font, w) <= b.maxw for w, _ in b.tokens)
            and (max_lines is None or len(b.lines) <= max_lines))


# ---------------------------------------------------------------- slides
CW = W - 2 * M   # content width = 900


def render_cover(img, d, s, tools):
    hl = s.get("highlight")
    title = strip_emoji(s["title"])
    if hl is None:
        hl = [w for w in re.findall(r"\w+", title) if w.isdigit()]
    num = next((w for w in re.findall(r"\d+", title)), None)

    # decorative giant numeral, top-right, very faint
    if num:
        fbig = font("dextra", 640)
        def dn(m):
            m.text((p(W - 30), p(170)), num, font=fbig, fill=255, anchor="ra")
        overlay_shape(img, dn, VIOLET, 0.10)

    for scale in [i / 100 for i in range(100, 55, -3)]:
        tb = TextBlock(tokenize(title, WHITE, hl), "extrabold", 112 * scale, CW, lh=1.08,
                       max_lines=4, min_size=64)
        sb = simple(strip_emoji(s.get("subtitle", "")), "regular", 40 * scale, CW, MUTED,
                    lh=1.35, min_size=34)
        # tool chips
        fchip = font("semibold", max(28, 30 * scale))
        chip_h = 62 * max(0.92, scale)
        chips = []
        for t in tools:
            lab = t["title"]
            nw = text_w(fchip, str(t["num"]))
            cw = 22 + nw + 14 + text_w(fchip, lab) + 24
            chips.append((t["num"], lab, cw, nw))
        rows, cur, curw = [], [], 0
        for c in chips:
            add = c[2] + (14 if cur else 0)
            if cur and curw + add > CW:
                rows.append(cur); cur, curw = [c], c[2]
            else:
                cur.append(c); curw += add
        if cur:
            rows.append(cur)
        chips_h = len(rows) * chip_h + (len(rows) - 1) * 14 if rows else 0
        kicker_f = font("semibold", 28)

        def draw_kicker(y):
            d.text((p(M), p(y)), "TALABALAR UCHUN QO‘LLANMA", font=kicker_f, fill=MINT,
                   anchor="la")

        def draw_chips(y, rows=rows, fchip=fchip, chip_h=chip_h):
            for r_i, row in enumerate(rows):
                x = M
                cy = y + r_i * (chip_h + 14)
                for n, lab, cw, nw in row:
                    rrect(d, (x, cy, x + cw, cy + chip_h), chip_h / 2, fill=CARD,
                          outline=CARD_LINE, width=1.5)
                    d.text((p(x + 22), p(cy + chip_h / 2)), str(n), font=fchip, fill=MINT,
                           anchor="lm")
                    d.text((p(x + 22 + nw + 14), p(cy + chip_h / 2)), lab, font=fchip,
                           fill=WHITE, anchor="lm")
                    x += cw + 14

        blocks = [
            (tb.height, lambda y, tb=tb: tb.draw(d, M, y), 40),
            (10, lambda y: gradient_bar(img, M, y, 180, 10), 40),
            (sb.height, lambda y, sb=sb: sb.draw(d, M, y), 64),
        ]
        if rows:
            blocks.append((chips_h, draw_chips, 0))
        if fits(blocks):
            break
    if s.get("confetti"):
        # same positions as the real stack() call below, recorded without drawing
        ys = []
        stack([(b[0], ys.append, b[2]) for b in blocks], max_extra=30)
        sp = text_w(tb.font, " ")
        avoid = [(M, ys[0] + i * tb.line_h,
                  M + sum(text_w(tb.font, w) + sp for w, _ in ln), ys[0] + (i + 1) * tb.line_h)
                 for i, ln in enumerate(tb.lines)]
        avoid.append((M, ys[1], M + 180, ys[1] + 10))
        avoid += [(M, y, W - M, y + b[0]) for y, b in list(zip(ys, blocks))[2:]]
        avoid += [(M, M, M + 220, M + 58), (W - M - 110, M, W - M, M + 58),
                  (M, H - M - 40, W - M, H - M + 10)]
        draw_confetti(img, avoid)
    stack(blocks, max_extra=30)


def labelled_row(label, value, scale, label_w):
    fl = font("semibold", 34 * max(scale, 1.0) if scale >= 1 else 34)
    vb = simple(value, "regular", max(34, 38 * scale), CW - label_w, WHITE, lh=1.3,
                min_size=34)
    h = max(vb.height, 34 * 1.2)

    def draw(y, d):
        # baseline-align label with first value line
        d.text((p(M), p(y + vb.asc)), label, font=fl, fill=MINT, anchor="ls")
        vb.draw(d, M + label_w, y)
    return h, draw


def render_tool(img, d, s):
    for scale in [i / 100 for i in range(100, 70, -3)]:
        circ = 116 * max(scale, 0.85)
        tx = M + circ + 32
        tb = simple(strip_emoji(s["title"]), "extrabold", 80 * scale, W - M - tx, WHITE,
                    lh=1.05, max_lines=2, min_size=56)
        fu = font("semibold", max(32, 34 * scale))
        url = strip_emoji(s.get("url", ""))
        ub = simple(url, "semibold", max(32, 34 * scale), W - M - tx, VIOLET_LIGHT, lh=1.2,
                    max_lines=2, min_size=28)
        head_h = max(circ, tb.height + 14 + ub.height)
        top = head_top(tb, (head_h - tb.height - 14 - ub.height) / 2)

        def draw_head(y, tb=tb, ub=ub, circ=circ, tx=tx, head_h=head_h):
            cy = y + head_h / 2
            d.ellipse([p(M), p(cy - circ / 2), p(M + circ), p(cy + circ / 2)], fill=MINT)
            fn = font("extrabold", circ * 0.52)
            d.text((p(M + circ / 2), p(cy + 1)), str(s["num"]), font=fn, fill=NAVY_TOP,
                   anchor="mm")
            ty = cy - (tb.height + 14 + ub.height) / 2
            tb.draw(d, tx, ty)
            ub.draw(d, tx, ty + tb.height + 14)

        label_w = 236
        r1h, r1d = labelled_row("Nima uchun:", strip_emoji(s["use"]), scale, label_w)
        r2h, r2d = labelled_row("Bepul:", strip_emoji(s["free"]), scale, label_w)

        # prompt card
        pad = 40 * max(scale, 0.85)
        border = 8
        inner_w = CW - 2 * pad - border
        fl = font("bold", 26)
        pb = simple(strip_emoji(s["prompt"]), "medium", max(34, 40 * scale), inner_w, WHITE,
                    lh=1.36, min_size=34)
        card_h = pad + 30 + 22 + pb.height + pad
        # 270 = "TAYYOR PROMPT" label and a gap
        ab = app_block(s.get("app"), inner_w - 270, MINT, 28)

        def draw_card(y, eh, pb=pb, pad=pad, card_h=card_h, inner_w=inner_w, ab=ab):
            card_h, pad = card_h + eh, pad + eh / 2
            rrect(d, (M, y, W - M, y + card_h), 28, fill=CARD, outline=CARD_LINE, width=1.5)
            # mint left border (clipped to rounded card)
            m = Image.new("L", img.size, 0)
            ImageDraw.Draw(m).rounded_rectangle([p(M), p(y), p(W - M), p(y + card_h)],
                                                radius=p(28), fill=255)
            strip = Image.new("L", img.size, 0)
            ImageDraw.Draw(strip).rectangle([p(M), p(y), p(M + border), p(y + card_h)],
                                            fill=255)
            from PIL import ImageChops
            img.paste(Image.new("RGB", img.size, MINT), (0, 0), ImageChops.multiply(m, strip))
            lx = W - M - (CW - border - inner_w) / 2 - inner_w
            # label with letter spacing
            x = lx
            for ch in "TAYYOR PROMPT":
                d.text((p(x), p(y + pad)), ch, font=fl, fill=MINT, anchor="la")
                x += text_w(fl, ch) + 2.2
            if ab:
                ab.draw(d, lx + inner_w - ab.width(), y + pad + fl.getmetrics()[0] / SS - ab.asc)
            pb.draw(d, lx, y + pad + 30 + 22)

        blocks = [
            (head_h, draw_head, 44),
            (r1h, lambda y, f=r1d: f(y, d), 22),
            (r2h, lambda y, f=r2d: f(y, d), 40),
            (card_h, draw_card, 34),
        ]
        note = strip_emoji(s.get("note", "") or "")
        if note:
            nb = simple(note, "regular", 34, CW - 50, MUTED, lh=1.3, min_size=30)

            def draw_note(y, nb=nb):
                info_dot(d, M, y + (34 * 1.2 - 30) / 2 + 2, 30)
                nb.draw(d, M + 50, y)
            blocks.append((nb.height, draw_note, 0))
        if fits(blocks, top):
            break
    stack_pinned(blocks, top, max_extra=24, grow=(3,))


def render_cta(img, d, s):
    hl = s.get("highlight", ["saqlang"])
    for scale in [i / 100 for i in range(100, 60, -3)]:
        tb = TextBlock(tokenize(strip_emoji(s["title"]), WHITE, hl), "extrabold", 90 * scale,
                       CW, lh=1.08, max_lines=4, min_size=60)
        pad = 38
        sb = simple(strip_emoji(s.get("subtitle", "")), "semibold", max(34, 40 * scale),
                    CW - 2 * pad - 8, WHITE, lh=1.36, min_size=34)
        card_h = pad + sb.height + pad

        def draw_card(y, eh, sb=sb, card_h=card_h):
            card_h += eh
            rrect(d, (M, y, W - M, y + card_h), 28, fill=CARD, outline=CARD_LINE, width=1.5)
            from PIL import ImageChops
            m = Image.new("L", img.size, 0)
            ImageDraw.Draw(m).rounded_rectangle([p(M), p(y), p(W - M), p(y + card_h)],
                                                radius=p(28), fill=255)
            strip = Image.new("L", img.size, 0)
            ImageDraw.Draw(strip).rectangle([p(M), p(y), p(M + 8), p(y + card_h)], fill=255)
            img.paste(Image.new("RGB", img.size, VIOLET), (0, 0), ImageChops.multiply(m, strip))
            sb.draw(d, M + 8 + pad, y + pad + eh / 2)

        rows = ["Saqlang", "Yuboring", "Izoh qoldiring"]
        fr = font("bold", 40)
        row_h = 76
        rows_h = len(rows) * row_h + (len(rows) - 1) * 12

        def draw_rows(y):
            for i, r in enumerate(rows):
                ry = y + i * (row_h + 12)
                rrect(d, (M, ry, W - M, ry + row_h), row_h / 2, outline=CARD_LINE, width=1.5,
                      fill=(19, 28, 62))
                cx, cy = M + 40, ry + row_h / 2
                d.ellipse([p(cx - 9), p(cy - 9), p(cx + 9), p(cy + 9)], fill=MINT)
                d.text((p(M + 72), p(cy)), r, font=fr, fill=WHITE, anchor="lm")
                d.text((p(W - M - 36), p(cy)), f"0{i + 1}", font=font("semibold", 28),
                       fill=MUTED, anchor="rm")

        blocks = [
            (tb.height, lambda y, tb=tb: tb.draw(d, M, y), 30),
            (10, lambda y: gradient_bar(img, M, y, 180, 10), 34),
            (card_h, draw_card, 30),
        ]
        note = strip_emoji(s.get("note", "") or "")
        if note:
            nb = simple(note, "regular", 34, CW - 50, MUTED, lh=1.3, min_size=30)

            def draw_note(y, nb=nb):
                info_dot(d, M, y + (34 * 1.2 - 30) / 2 + 2, 30)
                nb.draw(d, M + 50, y)
            blocks.append((nb.height, draw_note, 36))
        blocks.append((rows_h, draw_rows, 0))
        if fits(blocks, head_top(tb)):
            break
    stack_pinned(blocks, head_top(tb), max_extra=24, grow=(2,))


class PromptBlock(TextBlock):
    """TextBlock that paints [bracketed] placeholders (also multi-word ones) in hcolor."""

    def __init__(self, text, weight, size, maxw, color=WHITE, hcolor=MINT, **kw):
        self.hcolor = hcolor
        super().__init__(tokenize(text, color), weight, size, maxw, **kw)

    def draw(self, d, x, y, align="left"):
        sp = text_w(self.font, " ")
        inside = False
        for i, ln in enumerate(self.lines):
            cx, cy = x, y + i * self.line_h
            for w, col in ln:
                wx = cx
                for seg in re.findall(r"\[[^\]]*\]?|[^\[\]]+\]?|\]", w):
                    if seg.startswith("["):
                        inside = True
                    d.text((p(wx), p(cy)), seg, font=self.font,
                           fill=self.hcolor if inside else col, anchor="la")
                    wx += text_w(self.font, seg)
                    if seg.endswith("]"):
                        inside = False
                cx += text_w(self.font, w) + sp


def render_prompts(img, d, s):
    """Slide title + stacked prompt cards (designed for two items, ~190 chars each)."""
    from PIL import ImageChops
    items = s.get("items") or []
    if not items:
        raise ValueError("prompts slide: 'items' is empty")
    title = strip_emoji(s.get("title", ""))
    border, gap, badge_gap = 8, 30, 22
    ok = False
    # a single prompt gets slightly larger text and an airier card, so that it matches the
    # two-card slides without leaving half of the slide empty
    single = len(items) == 1
    body_lh, body_gap = (1.6, 56) if single else (1.36, 22)
    for scale in [i / 100 for i in range(116 if single else 100, 74, -2)]:
        pad = 36 * max(scale, 0.8)
        badge = 72 * max(scale, 0.85)
        inner_w = CW - border - 2 * pad
        tb = simple(title, "extrabold", 68 * min(scale, 1), CW, lh=1.1, max_lines=2,
                    min_size=48) if title else None
        cards = []
        for it in items:
            hb = simple(strip_emoji(it["title"]), "bold", 42 * scale,
                        inner_w - badge - badge_gap, lh=1.15, max_lines=2, min_size=34)
            pb = PromptBlock(strip_emoji(it["prompt"]), "medium", max(30, 38 * scale),
                             inner_w, lh=body_lh, min_size=30)
            ab = app_block(it.get("app", s.get("app")), inner_w - badge - badge_gap,
                           MINT if len(cards) % 2 == 0 else VIOLET_LIGHT, 30 * scale)
            head_h = max(badge, hb.height + (4 + ab.height if ab else 0))
            cards.append((it, hb, pb, head_h, pad + head_h + body_gap + pb.height + pad, ab))
        # equal card heights when there is room for it
        used = (tb.height + 44 if tb else 0) + gap * (len(cards) - 1)
        top = head_top(tb) if tb else CONTENT_TOP
        room = CONTENT_BOT - top - used
        tallest = max(c[4] for c in cards)
        equal = tallest * len(cards) <= room
        ok = (sum(c[4] for c in cards) <= room
              and (tb is None or len(tb.lines) <= 2)
              and all(len(c[1].lines) <= 2 for c in cards))
        if ok:
            break
    if not ok:
        raise ValueError(f"prompts slide {title!r}: text does not fit even at 30px, shorten it")

    def draw_card(y, eh, i, card, h):
        it, hb, pb, head_h, _, ab = card
        h += eh
        accent, on_accent = (MINT, NAVY_TOP) if i % 2 == 0 else (VIOLET, WHITE)
        rrect(d, (M, y, W - M, y + h), 28, fill=CARD, outline=CARD_LINE, width=1.5)
        m = Image.new("L", img.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([p(M), p(y), p(W - M), p(y + h)],
                                            radius=p(28), fill=255)
        strip = Image.new("L", img.size, 0)
        ImageDraw.Draw(strip).rectangle([p(M), p(y), p(M + border), p(y + h)], fill=255)
        img.paste(Image.new("RGB", img.size, accent), (0, 0), ImageChops.multiply(m, strip))
        y += eh / 2
        x, cy = M + border + pad, y + pad + head_h / 2
        d.ellipse([p(x), p(cy - badge / 2), p(x + badge), p(cy + badge / 2)], fill=accent)
        num = str(it.get("num", i + 1))
        d.text((p(x + badge / 2), p(cy + 1)), num,
               font=font("extrabold", badge * (0.52 if len(num) < 2 else 0.46)),
               fill=on_accent, anchor="mm")
        hy = cy - (hb.height + (4 + ab.height if ab else 0)) / 2
        hb.draw(d, x + badge + badge_gap, hy)
        if ab:
            ab.draw(d, x + badge + badge_gap, hy + hb.height + 4)
        pb.draw(d, x, y + pad + head_h + body_gap)

    blocks = [(tb.height, lambda y: tb.draw(d, M, y), 44)] if tb else []
    for i, c in enumerate(cards):
        h = tallest if equal else c[4]
        blocks.append((h, lambda y, eh, i=i, c=c, h=h: draw_card(y, eh, i, c, h), gap))
    first = 1 if tb else 0
    stack_pinned(blocks, top, max_extra=20, grow=range(first, len(blocks)),
                 max_grow=150 if single else 48)


def render_compare(img, d, s):
    """Weak prompt (small red card) against a specific one (large mint card), then `why`."""
    title = strip_emoji(s.get("title", ""))
    bad, good = strip_emoji(s.get("bad", "")), strip_emoji(s.get("good", ""))
    why = strip_emoji(s.get("why", "") or "")
    if not (title and bad and good):
        raise ValueError("compare slide: 'title', 'bad' and 'good' are required")
    border, ic, head_gap = 8, 44, 20
    for scale in [i / 100 for i in range(100, 68, -2)]:
        pad = 38 * max(scale, 0.8)
        inner_w = CW - border - 2 * pad
        tb = simple(title, "extrabold", 68 * scale, CW, lh=1.1, max_lines=2, min_size=48)
        bb = simple(bad, "medium", max(30, 36 * scale), inner_w, (226, 205, 220), lh=1.36,
                    min_size=30)
        ab = app_block(s.get("app"), inner_w - 240, MINT)   # 240 = icon, "YAXSHI" and a gap
        gb = PromptBlock(good, "medium", max(32, 42 * scale), inner_w, lh=1.38, min_size=32)
        blocks = [
            (tb.height, lambda y: tb.draw(d, M, y), 44),
            (2 * pad + ic + head_gap + bb.height,
             lambda y, eh: draw_card(y, eh, bb, "YOMON", RED, RED_CARD, RED_LINE), 28),
            (2 * pad + ic + head_gap + gb.height,
             lambda y, eh: draw_card(y, eh, gb, "YAXSHI", MINT, MINT_CARD, MINT_LINE, ab), 36),
        ]
        ok = block_ok(tb, 2) and block_ok(bb) and block_ok(gb)
        if why:
            wb = simple(why, "medium", max(30, 36 * scale), CW - 50, MUTED, lh=1.32, min_size=30)
            ok = ok and block_ok(wb)

            def draw_why(y):
                info_dot(d, M, y + (wb.size * 1.2 - 30) / 2 + 1, 30)
                wb.draw(d, M + 50, y)
            blocks.append((wb.height, draw_why, 0))
        ok = ok and fits(blocks, head_top(tb))
        if ok:
            break
    if not ok:
        raise ValueError(f"compare slide {title!r}: text does not fit, shorten it")

    def draw_card(y, eh, body, label, accent, fill, line, ab=None):
        accent_card(img, d, y, 2 * pad + ic + head_gap + body.height + eh, accent, fill, line,
                    border)
        y += eh / 2
        x, cy = M + border + pad, y + pad + ic / 2
        cx, k = x + ic / 2, ic * 0.17
        d.ellipse([p(x), p(cy - ic / 2), p(x + ic), p(cy + ic / 2)], fill=accent)
        if accent == RED:
            strokes = [[(-k, -k), (k, k)], [(-k, k), (k, -k)]]
        else:
            strokes = [[(-k * 1.25, k * 0.1), (-k * 0.3, k), (k * 1.3, -k * 0.85)]]
        for st in strokes:
            pts = [(p(cx + u), p(cy + v)) for u, v in st]
            d.line(pts, fill=NAVY_TOP, width=p(4.4), joint="curve")
            for u, v in (pts[0], pts[-1]):
                d.ellipse([u - p(2.2), v - p(2.2), u + p(2.2), v + p(2.2)], fill=NAVY_TOP)
        fl, lx = font("bold", 30), x + ic + 16
        for ch in label:
            d.text((p(lx), p(cy)), ch, font=fl, fill=accent, anchor="lm")
            lx += text_w(fl, ch) + 2.2
        if ab:
            ab.draw(d, x + inner_w - ab.width(), cy - ab.height / 2)
        body.draw(d, x, y + pad + ic + head_gap)

    stack_pinned(blocks, head_top(tb), max_extra=24, grow=(1, 2))


def render_facts(img, d, s):
    """Slide title + research cards: big figure, explanation, small source line."""
    items = s.get("items") or []
    title = strip_emoji(s.get("title", ""))
    if not items or any(not it.get(k) for it in items for k in ("big", "text")):
        raise ValueError(f"facts slide {title!r}: every item needs 'big' and 'text'")
    border, gap = 8, 18
    for scale in [i / 100 for i in range(100, 74, -2)]:
        pad = 32 * max(scale, 0.8)
        inner_w = CW - border - 2 * pad
        # the title shrinks less than the cards so it matches the neighbouring slides
        tb = simple(title, "extrabold", 68 * max(scale, 0.94), CW, lh=1.1, max_lines=2, min_size=48)
        cards, ok = [], block_ok(tb, 2)
        for i, it in enumerate(items):
            bb = simple(strip_emoji(it["big"]), "extrabold", 60 * scale, inner_w,
                        MINT if i % 2 == 0 else VIOLET_LIGHT, lh=1.1, max_lines=1, min_size=44)
            xb = simple(strip_emoji(it["text"]), "medium", max(30, 40 * scale), inner_w,
                        lh=1.32, min_size=30)
            src = strip_emoji(it.get("source") or "")
            sb = simple(src, "regular", max(26, 28 * scale), inner_w,
                        MUTED, lh=1.3, max_lines=2, min_size=26) if src else None
            ok = ok and block_ok(bb, 1) and block_ok(xb) and (sb is None or block_ok(sb, 2))
            cards.append((bb, xb, sb, 2 * pad + bb.height + 8 + xb.height
                          + (12 + sb.height if sb else 0)))
        blocks = [(tb.height, lambda y: tb.draw(d, M, y), 34)]
        blocks += [(c[3], lambda y, eh, i=i, c=c: draw_card(y, eh, i, c), gap)
                   for i, c in enumerate(cards)]
        ok = ok and fits(blocks, head_top(tb))
        if ok:
            break
    if not ok:
        raise ValueError(f"facts slide {title!r}: text does not fit, shorten it")

    def draw_card(y, eh, i, card):
        bb, xb, sb, h = card
        accent_card(img, d, y, h + eh, MINT if i % 2 == 0 else VIOLET, border=border)
        x, y = M + border + pad, y + pad + eh / 2
        bb.draw(d, x, y)
        xb.draw(d, x, y + bb.height + 8)
        if sb:
            sb.draw(d, x, y + bb.height + 8 + xb.height + 12)

    stack_pinned(blocks, head_top(tb), max_extra=16, grow=range(1, len(blocks)),
                 max_grow=48 if len(cards) > 2 else 120)


def render_generic(img, d, s):
    tb = simple(strip_emoji(s.get("title", "")), "extrabold", 88, CW, lh=1.1, max_lines=4)
    bb = simple(strip_emoji(s.get("subtitle", s.get("text", ""))), "regular", 40, CW, MUTED,
                lh=1.36, min_size=34)
    stack_pinned([(tb.height, lambda y: tb.draw(d, M, y), 40),
                  (bb.height, lambda y: bb.draw(d, M, y), 0)], head_top(tb))


# ---------------------------------------------------------------- main
SLIDE_TYPES = ("cover", "tool", "prompts", "compare", "facts", "cta", "text")


def render(draft_dir, dars):
    with open(os.path.join(draft_dir, "slides.json"), encoding="utf-8") as fh:
        slides = json.load(fh)
    tools = [s for s in slides if s.get("type") == "tool"]
    total = len(slides)
    for i, s in enumerate(slides, 1):
        if s.get("type") not in SLIDE_TYPES:
            raise ValueError(f"slide {i}: unknown type {s.get('type')!r}, "
                             f"expected one of {', '.join(SLIDE_TYPES)}")
    out = []
    for i, s in enumerate(slides, 1):
        img = background(seed=i, variant="tr" if i % 2 else "tl")
        d = ImageDraw.Draw(img)
        t = s.get("type")
        if t == "cover":
            render_cover(img, d, s, tools)
        elif t == "tool":
            render_tool(img, d, s)
        elif t == "cta":
            render_cta(img, d, s)
        elif t == "prompts":
            render_prompts(img, d, s)
        elif t == "compare":
            render_compare(img, d, s)
        elif t == "facts":
            render_facts(img, d, s)
        else:  # "text"
            render_generic(img, d, s)
        draw_chrome(img, d, i, total, dars, show_hint=(t == "cover"))
        final = img.resize((W, H), Image.LANCZOS).convert("RGB")
        path = os.path.join(draft_dir, f"slide_{i:02d}.jpg")
        final.save(path, "JPEG", quality=92, optimize=True, subsampling=0)
        out.append(path)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("draft_dir")
    ap.add_argument("--dars", type=int, required=True, help="lesson number shown in the pill")
    a = ap.parse_args()
    for pth in render(a.draft_dir, a.dars):
        print(pth)


if __name__ == "__main__":
    main()
