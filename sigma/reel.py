#!/usr/bin/env python3
"""Sigma Reel renderer for @har_kuni_ai_uz (faceless, "screen-recording" style).

Usage:
  python3 sigma/reel.py <draft_dir> --dars N [--cover-only] [--stills 1,4,9 --out DIR]

Reads <draft_dir>/script.json (+ cover.json) and writes
  <draft_dir>/reel.mp4   1080x1920, 30 fps, H.264 crf20 yuv420p, AAC 128k 44.1 kHz, faststart
  <draft_dir>/cover.jpg  1080x1920, q92 (title kept inside the central 4:5 grid crop)

Optional per-scene keys in script.json (defaults = current look):
  chat_prompt: "prompt_note" (mint line under the input, "" hides it), "greeting"
  chat_answer: "answer_chip" (default "NAMUNA", "" hides it),
               "answer_style": "document" (default: bold 1st line + divider after the 2nd)
                               or "chat" (all lines equal, no divider)
               "answer_size": largest font size in "chat" style (default 46, shrinks to fit)
  chat_prompt: "prompt_mode": "type" (default, typed letter by letter) or "full" (whole prompt
               large and visible from the first frame, held for the scene, no typing),
               "prompt_highlight": [phrases marked one after another; "full" mode only]
               "prompt_size": largest font size in "full" mode (default 42, shrinks to fit)
               "prompt_live": true ("full" mode only, default false): after the last highlight
               the marked phrases brighten softly one by one until the cut, and a thin mint
               bar at the bottom edge of the card fills over the whole scene
  hook: "stamp_text" (text card under the headline) + "stamp" (short verdict, e.g. "AI", slammed
        onto that card as a red rubber stamp; long words shrink to fit and land under
        the text), "highlight_tone": "error" (red instead of mint);
        "stamp_title" instead of "stamp_text": generic document (title + blank placeholder lines)
  puzzle: "sentence_stat" / "fixed_stat": number 0..100 -> that card becomes a big count-up "N%"
          with a 10-dot bar (1 dot = 10%) and the text beside it; "sentence_tone" / "fixed_tone":
          "error" (red), "ok" (mint, default for fixed) or "neutral" (violet, default for sentence);
          "fixed_at": seconds after the cut when the solution card appears (default 0.27);
          "countdown": N (opening scene only) -> the "?" becomes N, N-1 ... 1, one per second,
          with a soft tick each ("countdown_tick": false mutes it);
          "label_accent": phrase of the label coloured yellow;
          "\\n" in "sentence": explicit line break (not together with "wrong_word")
  table: "label", "label_accent" (as in puzzle), "rows": [[name, value], ...], "total": [name, value],
         "countdown": N + "countdown_at": seconds after the cut when N appears (default 0).
         Solution scene: "wrong_row" (1-based, red from the first frame), "row_ref" (cell tag on
         that row, e.g. "B3"), "fixed_total" at "fixed_at" (default 1.0), "formula" +
         "fixed_formula" at "formula_at" (default 2.0). Same place and size in every table scene.
Optional cover.json keys: "icon": "doc" (default, CV sheet) | "chat" (speech bubbles) |
  "question" (text sheet with a "?" badge),
  "sub_highlight": [words coloured mint in the subtitle] (default ["bepul", "prompt"]).

Scene types: hook, chat_prompt (prompt_text), chat_answer (answer_lines), tip, cta,
  puzzle: "label", "sentence" [+ "wrong_word", "fixed", "reason" = the solution]. The sentence
          has the same place and size with or without the solution keys.
  myth:   "number", "myth", "truth", "source".
  table:  a small sum with a mistake (countdown scene), then the same table with the solution.
Scenes change with a hard cut: every scene shows its main content on its very first frame.
Brand look (colours, Inter fonts, glow background, 2x supersampling) is reused from render.py.
All text stays inside the Instagram safe zone x 120..960, y 236..1500.
Music: original lo-fi pad + soft kick/hat synthesised with numpy (no samples), mastered to
-14 LUFS with a static gain and a look-ahead true-peak limiter.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as rd  # noqa: E402
from render import (CARD_LINE, HANDLE, MINT, MUTED, NAVY_TOP, VIOLET, VIOLET_LIGHT,  # noqa: E402
                    WHITE, TextBlock, font, p, strip_emoji, text_w, wrap_tokens)


def tokenize(text, color, highlight=None, hcolor=MINT):
    """render.tokenize + keep a lone dash glued to the previous word (no line starts with —)."""
    out = []
    for w, c in rd.tokenize(text, color, highlight, hcolor):
        if out and w in ("—", "–", "-", "→", "·"):
            out[-1] = (out[-1][0] + "\u00a0" + w, out[-1][1])
        else:
            out.append((w, c))
    return out

# ---------------------------------------------------------------- geometry
W, H, FPS = 1080, 1920, 30
SAFE_L, SAFE_R, SAFE_T, SAFE_B = 120, 960, 250, 1500
CW = SAFE_R - SAFE_L                      # 840
PROG_Y, PROG_H = 236, 6                   # progress bar
PILL_Y, PILL_H = 266, 54                  # "AI darsi #N" pill row
HEAD_TOP, HEAD_BOT = 350, 530             # headline zone (chat scenes)
CARD_TOP, CARD_BOT = 562, 1322            # chat card
CARD_HEAD = 96                            # card header height
SUB_BOT, SUB_MIN_TOP = 1490, 1348         # subtitle box
TR = 0.2                                  # settle time after a hard cut (s)
TIP_BADGE_Y = 560                         # tip number badge top (fixed)
PROMPT_NOTE = "To‘liq prompt — post matnida"
CARD_FILL = (20, 28, 64)
DARK = (8, 12, 30)
RED = (255, 107, 107)
RED_LIGHT = (255, 176, 176)
YELLOW = (255, 214, 64)


# ---------------------------------------------------------------- easing
def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def e_out(k):
    k = clamp(k)
    return 1 - (1 - k) ** 3


def e_inout(k):
    k = clamp(k)
    return k * k * (3 - 2 * k)


def e_back(k, s=1.6):
    k = clamp(k) - 1
    return 1 + k * k * ((s + 1) * k + s)


# ---------------------------------------------------------------- drawing primitives
class Sprite:
    def __init__(self, img, x, y):
        self.img, self.x, self.y = img, x, y


class Canvas:
    """Transparent RGBA layer drawn at SSx, downsampled into a 1x Sprite."""

    def __init__(self, w, h):
        self.w, self.h = int(math.ceil(w)), int(math.ceil(h))
        self.im = Image.new("RGBA", (p(self.w), p(self.h)), (0, 0, 0, 0))

    def shape(self, fn, color, alpha=1.0, blur=0):
        m = Image.new("L", self.im.size, 0)
        fn(ImageDraw.Draw(m))
        if blur:
            m = m.filter(ImageFilter.GaussianBlur(p(blur)))
        if alpha < 1:
            m = m.point(lambda v: int(v * alpha + 0.5))
        layer = Image.new("RGBA", self.im.size, tuple(color) + (0,))
        layer.putalpha(m)
        self.im = Image.alpha_composite(self.im, layer)

    def rrect(self, box, r, color=None, alpha=1.0, outline=None, oalpha=1.0, width=1.5, blur=0):
        bx = [p(v) for v in box]
        if color is not None:
            self.shape(lambda d: d.rounded_rectangle(bx, radius=p(r), fill=255), color, alpha, blur)
        if outline is not None:
            self.shape(lambda d: d.rounded_rectangle(bx, radius=p(r), outline=255, width=p(width)),
                       outline, oalpha)

    def ellipse(self, box, color, alpha=1.0, blur=0, outline_w=None):
        bx = [p(v) for v in box]
        if outline_w:
            self.shape(lambda d: d.ellipse(bx, outline=255, width=p(outline_w)), color, alpha, blur)
        else:
            self.shape(lambda d: d.ellipse(bx, fill=255), color, alpha, blur)

    def poly(self, pts, color, alpha=1.0):
        self.shape(lambda d: d.polygon([(p(x), p(y)) for x, y in pts], fill=255), color, alpha)

    def text(self, xy, s, f, color, anchor="la", alpha=1.0):
        self.shape(lambda d: d.text((p(xy[0]), p(xy[1])), s, font=f, fill=255, anchor=anchor),
                   color, alpha)

    def spaced(self, x, y, s, f, color, track=2.2, anchor_center=False):
        tw = sum(text_w(f, ch) + track for ch in s) - track
        x0 = x - tw / 2 if anchor_center else x

        def fn(d):
            cx = x0
            for ch in s:
                d.text((p(cx), p(y)), ch, font=f, fill=255, anchor="la")
                cx += text_w(f, ch) + track
        self.shape(fn, color)
        return tw

    def block(self, tb, x, y, align="left"):
        """Draw a (multi-colour) TextBlock; one mask pass per colour."""
        cols = []
        for ln in tb.lines:
            for _, c in ln:
                if c not in cols:
                    cols.append(c)
        sp = text_w(tb.font, " ")
        for col in cols:
            def fn(d, col=col):
                for i, ln in enumerate(tb.lines):
                    lw = sum(text_w(tb.font, w) for w, _ in ln) + sp * (len(ln) - 1)
                    cx = x if align == "left" else x + (tb.maxw - lw) / 2
                    cy = y + i * tb.line_h
                    for w, c in ln:
                        if c == col:
                            d.text((p(cx), p(cy)), w, font=tb.font, fill=255, anchor="la")
                        cx += text_w(tb.font, w) + sp
            self.shape(fn, col)

    def gradient_bar(self, x, y, w, h, c1=MINT, c2=VIOLET):
        bw, bh = p(w), p(h)
        g = np.linspace(0, 1, bw, dtype=np.float32)[None, :, None]
        arr = np.repeat(np.array(c1, np.float32) * (1 - g) + np.array(c2, np.float32) * g, bh, 0)
        bar = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
        m = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, bw - 1, bh - 1], radius=bh // 2, fill=255)
        bar.putalpha(m)
        self.im.alpha_composite(bar, (p(x), p(y)))

    def sprite(self, x, y):
        im = self.im.convert("RGBa").resize((self.w, self.h), Image.LANCZOS).convert("RGBA")
        return Sprite(im, x, y)


def paste(fr, spr, alpha=1.0, dx=0.0, dy=0.0, scale=1.0, crop_w=None):
    if spr is None or alpha <= 0.004:
        return
    im, x, y = spr.img, spr.x + dx, spr.y + dy
    if crop_w is not None:  # reveal from horizontal centre
        w0 = im.size[0]
        cw = int(clamp(crop_w) * w0)
        if cw < 2:
            return
        l = (w0 - cw) // 2
        im = im.crop((l, 0, l + cw, im.size[1]))
        x += l
    if abs(scale - 1) > 1e-3:
        w0, h0 = im.size
        nw, nh = max(1, round(w0 * scale)), max(1, round(h0 * scale))
        im = im.convert("RGBa").resize((nw, nh), Image.BILINEAR).convert("RGBA")
        x += (w0 - nw) / 2
        y += (h0 - nh) / 2
    a = im.getchannel("A")
    if alpha < 0.996:
        a = a.point(lambda v: int(v * alpha + 0.5))
    fr.paste(im, (int(round(x)), int(round(y))), a)


def fit_block(tokens, weight, size, maxw, maxh, lh=1.1, max_lines=None, min_size=None):
    """Auto-shrink until the wrapped block fits maxw x maxh (never cut)."""
    s = size
    min_size = min_size or size * 0.45
    while True:
        tb = TextBlock(tokens, weight, s, maxw, lh=lh, max_lines=max_lines, min_size=s)
        if (tb.height <= maxh and tb.width() <= maxw + 0.5
                and (max_lines is None or len(tb.lines) <= max_lines)) or s <= min_size:
            return tb
        s -= 2


def lead_number(s):
    m = re.match(r"\s*(\d+)[.)]\s*(.*)", s)
    return (m.group(1), m.group(2)) if m else (None, s)


def bracket_colors(text, base=WHITE, hl=MINT):
    cols, depth = [], 0
    for ch in text:
        if ch == "[":
            depth += 1
        cols.append(hl if depth > 0 else base)
        if ch == "]":
            depth = max(0, depth - 1)
    return cols


def bracket_tokens(text, base=WHITE, hl=MINT):
    """Word tokens; a word is mint if it is (part of) a [placeholder]."""
    out, depth = [], 0
    for w in re.split(r"[ \t\n]+", text.strip()):   # keep U+00A0 unbroken
        inside = depth > 0 or "[" in w
        depth += w.count("[") - w.count("]")
        out.append((w, hl if inside else base))
    return out


# ---------------------------------------------------------------- shared pieces
def make_background(seed=3):
    old = rd.H
    rd.H = H
    try:
        bg = rd.background(seed=seed, variant="tr")
    finally:
        rd.H = old
    return bg.resize((W, H), Image.LANCZOS).convert("RGB")


def make_chrome(dars):
    c = Canvas(W, 80)
    f = font("bold", 26)
    label = f"AI darsi #{dars}"
    tw = text_w(f, label)
    px_ = 24
    c.rrect((SAFE_L, 0, SAFE_L + tw + 2 * px_, PILL_H), PILL_H / 2, MINT)
    c.text((SAFE_L + px_, PILL_H / 2), label, f, NAVY_TOP, anchor="lm")
    c.text((SAFE_R, PILL_H / 2), HANDLE, font("semibold", 27), MUTED, anchor="rm")
    return c.sprite(0, PILL_Y)


def make_progress():
    track = Canvas(CW, PROG_H)
    track.rrect((0, 0, CW, PROG_H), PROG_H / 2, WHITE, alpha=0.13)
    fill = Canvas(CW, PROG_H)
    fill.gradient_bar(0, 0, CW, PROG_H)
    return track.sprite(SAFE_L, PROG_Y), fill.sprite(SAFE_L, PROG_Y)


def make_headline(text, highlight=None):
    num, _ = lead_number(text)
    hl = list(highlight or []) + ([num] if num else [])
    toks = tokenize(strip_emoji(text), WHITE, hl)
    tb = fit_block(toks, "extrabold", 72, CW, HEAD_BOT - HEAD_TOP, lh=1.08, max_lines=2,
                   min_size=44)
    c = Canvas(CW, HEAD_BOT - HEAD_TOP)
    c.block(tb, 0, (c.h - tb.height) / 2)
    return c.sprite(SAFE_L, HEAD_TOP)


def make_subtitle(text):
    if not text:
        return None
    padx, pady = 30, 22
    maxh = SUB_BOT - SUB_MIN_TOP - 2 * pady
    tb = fit_block(tokenize(strip_emoji(text), WHITE), "semibold", 40, CW - 2 * padx, maxh,
                   lh=1.28, max_lines=2, min_size=26)
    bw = min(CW, tb.width() + 2 * padx)
    bh = tb.height + 2 * pady
    c = Canvas(bw, bh)
    c.rrect((0, 0, bw, bh), 26, DARK, alpha=0.78, outline=WHITE, oalpha=0.10)
    c.block(tb, (bw - tb.maxw) / 2, pady, align="center")
    return c.sprite((W - c.w) / 2, SUB_BOT - c.h)


def card_frame(right="avatar"):
    m = 40
    c = Canvas(CW + 2 * m, CARD_BOT - CARD_TOP + 2 * m)
    box = (m, m, m + CW, m + CARD_BOT - CARD_TOP)
    c.rrect((box[0], box[1] + 14, box[2], box[3] + 14), 40, (0, 0, 0), alpha=0.45, blur=18)
    c.rrect(box, 40, CARD_FILL, outline=CARD_LINE, width=1.5)
    # header: menu lines, "Gemini" label (plain text), avatar dot
    hx, hy = m + 34, m + CARD_HEAD / 2
    for i in (-9, 0, 9):
        c.rrect((hx, hy + i - 1.8, hx + 28, hy + i + 1.8), 1.8, MUTED)
    c.text((hx + 52, hy), "Gemini", font("bold", 34), WHITE, anchor="lm")
    if right == "avatar":
        c.ellipse((m + CW - 34 - 44, hy - 22, m + CW - 34, hy + 22), VIOLET)
        c.text((m + CW - 34 - 22, hy + 1), "A", font("bold", 22), WHITE, anchor="mm")
    c.rrect((m + 2, m + CARD_HEAD - 1, m + CW - 2, m + CARD_HEAD + 0.5), 0, CARD_LINE)
    return c.sprite(SAFE_L - m, CARD_TOP - m)


# ---------------------------------------------------------------- scenes
class Scene:
    def __init__(self, d, idx, ctx):
        self.d, self.idx, self.ctx = d, idx, ctx
        self.ts, self.te = float(d["t_start"]), float(d["t_end"])
        self.head = None
        self.sub = make_subtitle(d.get("subtitle", ""))

    def draw_common(self, fr, enter):
        dy = (1 - e_out(enter)) * 26
        paste(fr, self.head, dy=dy)
        paste(fr, self.sub, dy=dy * 0.5)

    def draw(self, fr, t, enter):
        """enter: 0..1 during the first TR seconds after the cut (1 for the opening scene)."""
        self.draw_common(fr, enter)


class HookScene(Scene):
    STAMP_AT = 0.75                           # the stamp lands here (s after the cut)
    STAMP_MAX_W = 760                         # longer verdicts ("YOMON") shrink to this width

    def __init__(self, d, idx, ctx):
        super().__init__(d, idx, ctx)
        self.hcolor = RED if d.get("highlight_tone") == "error" else MINT
        self.stamp = None
        if d.get("stamp") and (d.get("stamp_text") or d.get("stamp_title")):
            self.build_stamp(d)
            return
        text = strip_emoji(d["headline"])
        hl = [w for w in re.findall(r"\w+", text) if w.isdigit()]
        hl += [w for w in ("bepul", "daqiqada") if w in text.lower()]
        hl += d.get("highlight", [])
        top = SAFE_T + 90
        bot = (self.sub.y if self.sub else SAFE_B) - 60
        tb = fit_block(tokenize(text, WHITE, hl, self.hcolor), "extrabold", 112, CW, (bot - top) - 90,
                       lh=1.06, max_lines=5, min_size=60)
        c = Canvas(CW, tb.height + 8)
        c.block(tb, 0, 0, align="center")
        block_h = tb.height + 44 + 12
        y0 = top + (bot - top - block_h) / 2 - 20
        self.title = c.sprite(SAFE_L, y0)
        u = Canvas(240, 12)
        u.gradient_bar(0, 0, 240, 12)
        self.under = u.sprite((W - 240) / 2, y0 + tb.height + 44)

    # -- verdict stamp over a text card ----------------------------------------
    def build_stamp(self, d):
        tb = fit_block(tokenize(strip_emoji(d["headline"]), WHITE, d.get("highlight"), self.hcolor),
                       "extrabold", 84, CW, 300, lh=1.08, max_lines=4, min_size=54)
        c = Canvas(CW, 300)
        c.block(tb, 0, (300 - tb.height) / 2, align="center")
        self.title = c.sprite(SAFE_L, 350)
        y, m = 690, 40
        word, size = strip_emoji(d["stamp"]), 330

        def stamp_box(sz):
            return [v / SS_ for v in font("extrabold", sz).getbbox(word, anchor="la")]
        while size > 90 and stamp_box(size)[2] - stamp_box(size)[0] + 130 > self.STAMP_MAX_W:
            size -= 2
        self.wide = size < 330                # long verdict: text on top, stamp under it
        h = (self.sub.y if self.sub else SAFE_B) - 50 - y
        c = Canvas(CW + 2 * m, h + 2 * m)
        c.rrect((m, m + 12, m + CW, m + h + 12), 40, (0, 0, 0), alpha=0.45, blur=16)
        c.rrect((m, m, m + CW, m + h), 40, CARD_FILL, outline=CARD_LINE)
        self.sheet = c.sprite(SAFE_L - m, y - m)
        c = Canvas(CW, h)
        self.doc_title = None
        if d.get("stamp_title"):              # title stays readable, the rest are blank lines
            ttb = fit_block(tokenize(strip_emoji(d["stamp_title"]), WHITE), "bold", 58, CW - 80, 80,
                            max_lines=1, min_size=36)
            tc = Canvas(CW, 90)
            tc.block(ttb, 40, (90 - ttb.height) / 2, align="center")
            self.doc_title = tc.sprite(SAFE_L, y + 24)
            n = int((h - 150 - 30) // 56)
            for i in range(n):
                w = (CW - 100) * (0.55 if i == n - 1 else (1, 0.93, 0.97)[i % 3])
                c.rrect((50, 146 + i * 56, 50 + w, 146 + i * 56 + 20), 10, MUTED, alpha=0.6)
        else:
            body = fit_block([(w, WHITE) for w in strip_emoji(d["stamp_text"]).split()], "bold", 84,
                             CW - 80, 210 if self.wide else h - 80, lh=1.2, max_lines=7, min_size=44)
            c.block(body, 40, 32 if self.wide else (h - body.height) / 2, align="center")
        self.body = c.sprite(SAFE_L, y)
        c = Canvas(CW + 2 * m, h + 2 * m)
        c.rrect((m, m, m + CW, m + h), 40, outline=RED, width=4)
        self.edge = c.sprite(SAFE_L - m, y - m)
        self.scan_y0, self.scan_y1 = y + 16, y + h - 22
        c = Canvas(CW - 24, 6)
        c.rrect((0, 0, CW - 24, 6), 3, VIOLET_LIGHT)
        self.scan = c.sprite(SAFE_L + 12, 0)
        f, box = font("extrabold", size), stamp_box(size)
        w, bh = box[2] - box[0] + 130, box[3] - box[1] + 110
        c = Canvas(w + 2 * m, bh + 2 * m)
        c.rrect((m, m, m + w, m + bh), 44, (52, 20, 44), alpha=0.95, outline=RED, width=16)
        c.rrect((m + 28, m + 28, m + w - 28, m + bh - 28), 24, outline=RED, width=5)
        c.text((m + 65 - box[0], m + 55 - box[1]), word, f, RED)
        c.im = c.im.convert("RGBa").rotate(9, Image.BICUBIC, expand=True).convert("RGBA")
        c.w, c.h = round(c.im.size[0] / SS_), round(c.im.size[1] / SS_)
        sy = y + (h - c.h) / 2 + (52 if self.doc_title else 0)
        if self.wide and not self.doc_title:  # visible stamp edge ~20 px above the card's bottom
            sy = y + h - 20 - c.h + m
        self.stamp = c.sprite((W - c.w) / 2, sy)

    def draw_stamp(self, fr, lt):
        paste(fr, self.title)
        hit = lt - self.STAMP_AT
        dx = dy = 0.0
        if 0 <= hit < 0.3:                    # short shake of the sheet on impact
            a = 12 * (1 - hit / 0.3)
            dx, dy = a * math.sin(hit * 75), a * math.cos(hit * 60)
        paste(fr, self.sheet, dx=dx, dy=dy)
        paste(fr, self.body, 1 - (0.0 if self.wide else 0.6) * e_out(hit / 0.15), dx=dx, dy=dy)
        paste(fr, self.doc_title, dx=dx, dy=dy)
        if hit < 0 and self.doc_title:        # scans the blank lines, never crosses a real text
            k = e_inout(lt / self.STAMP_AT)
            paste(fr, self.scan, dy=self.scan_y0 + (self.scan_y1 - self.scan_y0) * k)
        if hit >= 0:
            paste(fr, self.edge, dx=dx, dy=dy)
        ks = clamp((hit + 0.13) / 0.13)       # falls in and lands exactly at STAMP_AT
        pulse = 0.025 * math.sin((hit - 0.9) * 4) if hit > 0.9 else 0
        paste(fr, self.stamp, ks, dx=dx, dy=dy, scale=1 + 0.9 * (1 - ks * ks) + pulse)
        paste(fr, self.sub)

    def draw(self, fr, t, enter):
        if self.stamp is not None:
            self.draw_stamp(fr, t - self.ts)
            return
        lt = t - self.ts          # title at full opacity from the first frame, small settle only
        paste(fr, self.title, scale=0.96 + 0.04 * e_out(lt / 0.4))
        paste(fr, self.under, crop_w=0.35 + 0.65 * e_out(lt / 0.4))
        paste(fr, self.sub)


LIVE_MINT = (196, 255, 236)                   # "prompt_live": lighter marker, navy text on it


class ChatPromptScene(Scene):
    PAD_X, PAD_Y, BTN = 30, 24, 64

    def __init__(self, d, idx, ctx):
        super().__init__(d, idx, ctx)
        self.head = make_headline(d["headline"])
        self.prompt = strip_emoji(d.get("prompt_text", ""))
        self.full = d.get("prompt_mode", "type") == "full"
        key = ("chatframe",)
        if key not in ctx:
            ctx[key] = card_frame("avatar")
        self.frame = ctx[key]
        if self.full:
            self.prompt = re.sub(r"(\d) (ta\b)", "\\1\u00a0\\2", self.prompt)
            self.build_full(d)
            return
        g = Canvas(CW, 60)
        g.text((CW / 2, 30), d.get("greeting", "Salom! Nimadan boshlaymiz?"), font("semibold", 38), MUTED,
               anchor="mm")
        self.greet = g.sprite(SAFE_L, CARD_TOP + CARD_HEAD + 70)
        # input bubble geometry + font fitted to the full prompt
        self.bx0, self.bx1 = SAFE_L + 26, SAFE_R - 26
        self.bub_bot = CARD_BOT - 26 - 46      # leaves a row for the mint note
        nc = Canvas(CW, 40)
        nc.text((CW / 2, 20), d.get("prompt_note", PROMPT_NOTE), font("semibold", 27), MINT, anchor="mm")
        self.note = nc.sprite(SAFE_L, CARD_BOT - 26 - 40)
        self.text_w = (self.bx1 - self.bx0) - self.PAD_X - (self.BTN + 30)
        max_h = (CARD_BOT - 72) - (CARD_TOP + CARD_HEAD + 150) - 2 * self.PAD_Y
        self.fit_prompt(34, self.text_w, max_h)
        self.cache = {}
        self.typing = None   # (t0, t1, n0, n1) set by link()
        self.send_at = None
        self.sent = None

    def fit_prompt(self, size, maxw, max_h):
        """Wrap the prompt at the largest font that fits; keeps the char span of every line."""
        while True:
            f = font("medium", size)
            lines = wrap_tokens([(w, WHITE) for w in re.split(r"[ \t\n]+", self.prompt.strip())], f, maxw)
            asc, desc = f.getmetrics()
            lh = size * 1.34
            hh = lh * (len(lines) - 1) + (asc + desc) / SS_
            if hh <= max_h or size <= 22:
                break
            size -= 1
        self.f, self.lh, self.asc_desc = f, lh, (asc + desc) / SS_
        self.spans, pos = [], 0
        for ln in lines:
            st = self.prompt.index(ln[0][0], pos)
            en = st
            for w, _ in ln:
                en = self.prompt.index(w, en) + len(w)
            self.spans.append((st, en))
            pos = en
        self.cols = bracket_colors(self.prompt)

    # -- prompt_mode "full" --------------------------------------------------
    def build_full(self, d):
        note = d.get("prompt_note", PROMPT_NOTE)
        self.note = None
        if note:
            nc = Canvas(CW, 44)
            nc.text((CW / 2, 22), note, font("semibold", 30), MINT, anchor="mm")
            self.note = nc.sprite(SAFE_L, CARD_BOT - 22 - 44)
        m, padx, pady = 22, 28, 24
        x0, y0 = SAFE_L + m, CARD_TOP + CARD_HEAD + m
        bw, bh = CW - 2 * m, CARD_BOT - m - (54 if note else 0) - y0
        self.fit_prompt(d.get("prompt_size", 42), bw - 2 * padx, bh - 2 * pady)
        th = self.lh * (len(self.spans) - 1) + self.asc_desc
        ty = (bh - th) / 2

        def draw_span(c, a, b, colors):
            """Draw prompt[a:b] in place on every wrapped line it touches."""
            for col in colors:
                def fn(dr, col=col):
                    for i, (st, en) in enumerate(self.spans):
                        j, stop = max(a, st), min(b, en)
                        while j < stop:
                            k = j
                            while k < stop and self.cols[k] == self.cols[j]:
                                k += 1
                            if len(colors) == 1 or self.cols[j] == col:
                                x = padx + self.f.getlength(self.prompt[st:j]) / SS_
                                dr.text((p(x), p(ty + i * self.lh)), self.prompt[j:k], font=self.f,
                                        fill=255, anchor="la")
                            j = k
                c.shape(fn, col)

        c = Canvas(bw, bh)
        c.rrect((0, 0, bw, bh), 32, (30, 40, 86), outline=(64, 78, 140), width=1.5)
        draw_span(c, 0, len(self.prompt), (WHITE, MINT))
        self.full_spr = c.sprite(x0, y0)
        # one overlay per phrase: mint marker behind navy text, line by line
        self.marks, self.glows = [], []
        self.live = bool(d.get("prompt_live", False))
        if self.live:
            tr, fl = Canvas(bw, 6), Canvas(bw, 6)
            tr.rrect((0, 0, bw, 6), 3, WHITE, alpha=0.13)
            fl.rrect((0, 0, bw, 6), 3, MINT)
            self.live_track = tr.sprite(x0, CARD_BOT - 14)
            self.live_fill = fl.sprite(x0, CARD_BOT - 14)
        for phrase in d.get("prompt_highlight", []):
            words = strip_emoji(phrase).split()
            hit = re.search(r"\s+".join(map(re.escape, words)), self.prompt) if words else None
            if not hit:
                print(f"WARNING: prompt_highlight not found in prompt_text: {phrase!r}", file=sys.stderr)
                continue
            a, b = hit.span()
            while b < len(self.prompt) and self.prompt[b] in ".,;:!?”)":
                b += 1                           # the marker must not hide closing punctuation

            def marker(color):
                c = Canvas(bw, bh)
                for i, (st, en) in enumerate(self.spans):
                    s0, s1 = max(a, st), min(b, en)
                    if s0 < s1:
                        xa = padx + self.f.getlength(self.prompt[st:s0]) / SS_
                        xb = padx + self.f.getlength(self.prompt[st:s1]) / SS_
                        y = ty + i * self.lh
                        c.rrect((xa - 6, y - 2, xb + 6, y + self.asc_desc + 2), 9, color)
                draw_span(c, a, b, (NAVY_TOP,))
                return c.sprite(x0, y0)
            self.marks.append(marker(MINT))
            if self.live:                        # same shape, lighter fill: text stays navy
                self.glows.append(marker(LIVE_MINT))

    def draw_full(self, fr, t):
        paste(fr, self.frame)
        paste(fr, self.full_spr)
        paste(fr, self.note)
        lt, dur = t - self.ts, self.te - self.ts
        first = min(1.0, dur * 0.2)
        step = min(1.4, (dur * 0.7 - first) / max(1, len(self.marks)))
        for i, mk in enumerate(self.marks):
            paste(fr, mk, e_out((lt - first - i * step) / 0.2))
        if self.live:
            self.draw_live(fr, lt, dur, first + max(0, len(self.marks) - 1) * step + 0.2)

    def draw_live(self, fr, lt, dur, t0):
        """prompt_live: soft light walking over the phrases from t0 to the cut + thin bar."""
        n, rest = len(self.glows), dur - t0
        if n and rest > 0.3 and lt > t0:
            slots = n * max(1, round(rest / (n * 0.8)))      # whole rounds, ~0.8 s a phrase
            u = (lt - t0) / rest * slots
            for s in (int(u) - 1, int(u)):                   # neighbours overlap a little
                k = (u - s) / 1.4
                if 0 <= s < slots and 0 < k < 1:
                    paste(fr, self.glows[s % n], math.sin(math.pi * k) ** 2)
        paste(fr, self.live_track)
        w = int(round(self.live_fill.img.size[0] * clamp(lt / dur)))
        if w >= 1:
            im = self.live_fill.img.crop((0, 0, w, self.live_fill.img.size[1]))
            fr.paste(im, (int(round(self.live_fill.x)), int(round(self.live_fill.y))),
                     im.getchannel("A"))

    # -- typing schedule ---------------------------------------------------
    def link(self, prev, nxt):
        if self.full:
            return
        N = len(self.prompt)

        def same(o):
            return isinstance(o, ChatPromptScene) and not o.full and o.prompt == self.prompt
        cont_prev, cont_next = same(prev), same(nxt)
        self.prompt_cont_in, self.prompt_cont_out = cont_prev, cont_next
        n0 = prev.typing[3] if cont_prev else 0
        if cont_next:
            words = list(re.finditer(r"\S+", self.prompt))
            n1 = words[min(3, len(words) - 1)].end()
        else:
            n1 = N
        t0 = self.ts + (0.15 if cont_prev else 0.8)
        t1 = self.te - (0.3 if cont_next else 1.15)
        self.typing = (t0, t1, n0, n1)
        self.slow = None
        if cont_prev and not cont_next and len(self.spans) > 2:
            ns = max(n0, self.spans[1][1])          # end of wrapped line 2
            ts_ = t0 + (ns - n0) / 20.0              # readable ~20 chars/s
            if ts_ < t1 - 0.8:
                self.slow = (ts_, ns)
        if not cont_next:
            self.send_at = self.te - 0.85
            self.sent = self.make_sent()

    def n_at(self, t):
        t0, t1, n0, n1 = self.typing
        if t <= t0:
            return n0
        if t >= t1:
            return n1
        if self.slow:
            ts_, ns = self.slow
            if t <= ts_:
                return int(round(n0 + (ns - n0) * (t - t0) / (ts_ - t0)))
            t0, n0 = ts_, ns
        u = (t - t0) / (t1 - t0)
        u = u + 0.012 * math.sin(u * 37)          # slightly uneven typing rhythm
        return int(round(n0 + (n1 - n0) * clamp(u)))

    def bubble(self, n, cursor):
        key = (n, cursor)
        if key in self.cache:
            return self.cache[key]
        nl = 1
        for i, (st, en) in enumerate(self.spans):
            if n > st:
                nl = i + 1
        bh = self.lh * (nl - 1) + self.asc_desc + 2 * self.PAD_Y
        bh = max(bh, self.BTN + 2 * 14)
        bw = self.bx1 - self.bx0
        c = Canvas(bw, bh)
        c.rrect((0, 0, bw, bh), min(36, bh / 2), (30, 40, 86), outline=(64, 78, 140), width=1.5)
        tx, ty = self.PAD_X, self.PAD_Y
        if n == 0:
            c.text((tx, ty), "Gemini’ga yozing", self.f, MUTED, alpha=0.8)
            cur_xy = (tx, ty)
        else:
            def fn_for(col):
                def fn(d):
                    for i, (st, en) in enumerate(self.spans):
                        if n <= st:
                            break
                        seg = self.prompt[st:min(en, n)]
                        y = ty + i * self.lh
                        j = 0
                        while j < len(seg):
                            k = j
                            while k < len(seg) and self.cols[st + k] == self.cols[st + j]:
                                k += 1
                            if self.cols[st + j] == col:
                                x = tx + self.f.getlength(seg[:j]) / SS_
                                d.text((p(x), p(y)), seg[j:k], font=self.f, fill=255, anchor="la")
                            j = k
                return fn
            for col in (WHITE, MINT):
                c.shape(fn_for(col), col)
            li = nl - 1
            st = self.spans[li][0]
            seg = self.prompt[st:n]
            cur_xy = (tx + self.f.getlength(seg) / SS_ + 3, ty + li * self.lh)
        if cursor:
            c.rrect((cur_xy[0], cur_xy[1] - 1, cur_xy[0] + 3.5, cur_xy[1] + self.asc_desc + 1),
                    1.5, MINT)
        # send button (bottom-right)
        bx, by = bw - 14 - self.BTN, bh - 14 - self.BTN
        active = n > 0
        c.ellipse((bx, by, bx + self.BTN, by + self.BTN), MINT if active else (60, 72, 120))
        cx, cy = bx + self.BTN / 2, by + self.BTN / 2
        arrow_col = NAVY_TOP if active else MUTED
        c.poly([(cx, cy - 16), (cx + 13, cy - 2), (cx + 4.5, cy - 2), (cx + 4.5, cy + 15),
                (cx - 4.5, cy + 15), (cx - 4.5, cy - 2), (cx - 13, cy - 2)], arrow_col)
        spr = c.sprite(self.bx0, self.bub_bot - c.h)
        self.cache[key] = spr
        return spr

    def make_sent(self):
        f = font("regular", 28)
        maxw = 640
        lines = wrap_tokens(bracket_tokens(self.prompt), f, maxw)
        tb = TextBlock(bracket_tokens(self.prompt), "regular", 28, maxw, lh=1.32, min_size=28)
        tb.lines = lines
        bw, bh = tb.width() + 52, tb.height + 40
        c = Canvas(bw, bh)
        c.rrect((0, 0, bw, bh), 28, VIOLET, alpha=0.28, outline=VIOLET_LIGHT, oalpha=0.55)
        c.block(tb, 26, 20)
        return c.sprite(SAFE_R - 26 - bw, CARD_TOP + CARD_HEAD + 28)

    def draw(self, fr, t, enter):
        self.draw_common(fr, enter)
        if self.full:
            self.draw_full(fr, t)
            return
        paste(fr, self.frame)
        sent_k = 0.0 if self.send_at is None else e_out((t - self.send_at - 0.12) / 0.35)
        greet_k = 0.0 if self.send_at is None else e_out((t - self.send_at) / 0.12)
        n = self.n_at(t)
        t0, t1, _, _ = self.typing
        typing_now = t0 <= t <= t1 + 0.05
        cursor = typing_now or (int(t * 2.2) % 2 == 0)
        if sent_k > 0:
            n, cursor = 0, False
        paste(fr, self.greet, 1 - greet_k)
        if not self.prompt_cont_out:   # final prompt scene: point to the caption
            paste(fr, self.note)
        paste(fr, self.bubble(n, cursor and sent_k == 0))
        if self.sent is not None and sent_k > 0:
            paste(fr, self.sent, sent_k, dy=(1 - sent_k) * 260)
        if self.send_at is not None:
            dt = t - self.send_at
            if -0.25 <= dt <= 0.5:
                bub = self.bubble(self.typing[3], False) if sent_k == 0 else self.bubble(0, False)
                bx = bub.x + bub.img.size[0] - 14 - self.BTN / 2
                by = bub.y + bub.img.size[1] - 14 - self.BTN / 2
                touch(fr, bx, by, dt, 1.0)


def touch(fr, cx, cy, dt, alpha):
    """Screen-recording style tap indicator + ripple."""
    ov = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    if dt < 0.2:
        k = e_out((dt + 0.25) / 0.2)
        r = 30
        d.ellipse((100 - r, 100 - r, 100 + r, 100 + r), fill=(255, 255, 255, int(110 * k * alpha)))
    if dt >= 0:
        k = clamp(dt / 0.45)
        r = 34 + 34 * e_out(k)
        d.ellipse((100 - r, 100 - r, 100 + r, 100 + r), outline=(34, 224, 176, int(220 * (1 - k) * alpha)),
                  width=4)
    fr.paste(ov, (int(cx - 100), int(cy - 100)), ov)


class ChatAnswerScene(Scene):

    def __init__(self, d, idx, ctx):
        super().__init__(d, idx, ctx)
        self.head = make_headline(d["headline"])
        key = ("chatframe",)
        if key not in ctx:
            ctx[key] = card_frame("avatar")
        self.frame = ctx[key]
        fch = font("bold", 22)
        lab = strip_emoji(d.get("answer_chip", "NAMUNA"))
        tw = sum(text_w(fch, ch) + 2 for ch in lab) - 2
        self.chip = None
        if lab:
            cw = max(170, math.ceil(tw + 36))
            chip = Canvas(cw, 44)
            chip.rrect((cw - tw - 36, 0, cw, 44), 22, MINT, alpha=0.16, outline=MINT, oalpha=0.7)
            chip.spaced(cw - tw - 18, 22 - 13, lab, fch, MINT, track=2)
            self.chip = chip.sprite(SAFE_R - 34 - 44 - 20 - cw, CARD_TOP + CARD_HEAD / 2 - 22)
        self.document = d.get("answer_style", "document") != "chat"
        self.lines = [re.sub(r"(\d) (\d)", "\\1\u00a0\\2", strip_emoji(s))
                      for s in d.get("answer_lines", [])]
        self.build_lines()

    def styled(self, i, s):
        if i == 0 and self.document:
            return [(w, WHITE) for w in s.split()], "bold"
        if s.startswith("•"):
            toks = [(w, WHITE) for w in s.split()]
            toks[0] = (toks[0][0], MINT)
            return toks, "regular"
        if "[" in s:
            return [(w, MINT if c == MINT else MUTED) for w, c in bracket_tokens(s, MUTED)], "regular"
        m = re.match(r"([^:]{2,16}):\s*(.*)", s)
        if m:
            lab = m.group(1).split()
            return [(w, MINT) for w in lab[:-1]] + [(lab[-1] + ":", MINT)] + \
                   [(w, WHITE) for w in m.group(2).split()], "regular"
        return [(w, WHITE) for w in s.split()], "regular"

    def build_lines(self):
        x0 = SAFE_L + 44
        maxw = CW - 88
        top = CARD_TOP + CARD_HEAD + 36
        avail = CARD_BOT - 36 - top
        for scale in [s / 100 for s in range(100, 50, -4)]:
            blocks = []
            for i, s in enumerate(self.lines):
                toks, wt = self.styled(i, s)
                size = (42 if i == 0 and self.document else (self.d.get("answer_size", 46) if not self.document else 33)) * scale
                indent = 26 if s.startswith("•") else 0
                tb = TextBlock(toks, wt, size, maxw - indent, lh=1.28, min_size=size)
                tb.lines = wrap_tokens(toks, tb.font, maxw - indent)   # natural wrap
                asc, desc = tb.font.getmetrics()
                tb.height = tb.line_h * (len(tb.lines) - 1) + (asc + desc) / SS_
                gap = (34 if i == 1 and self.document else 20 if self.document else 40) * scale
                blocks.append((tb, indent, gap))
            total = sum(b[0].height for b in blocks) + sum(b[2] for b in blocks[:-1])
            if total <= avail:
                break
        self.sprites, self.divider = [], None
        y = top + max(0, (avail - total) / 2) * 0.35
        for i, (tb, indent, gap) in enumerate(blocks):
            c = Canvas(tb.maxw + 4, tb.height + 6)
            c.block(tb, 0, 0)
            self.sprites.append(c.sprite(x0 + indent, y))
            y += tb.height
            if i == 1 and self.document and len(blocks) > 2:
                dv = Canvas(maxw, 3)
                dv.gradient_bar(0, 0, maxw, 3, MINT, CARD_LINE)
                self.divider = dv.sprite(x0, y + gap / 2 - 1)
            y += gap

    def draw(self, fr, t, enter):
        self.draw_common(fr, enter)
        lt = t - self.ts
        paste(fr, self.frame)
        paste(fr, self.chip)
        # the first line is there right after the cut, the rest follow one by one
        for i, spr in enumerate(self.sprites):
            k = e_out((lt - 0.2 - i * 0.5) / 0.3) if i else 1.0
            paste(fr, spr, k, dy=(1 - k) * 22)
            if i == 1 and self.divider is not None:
                paste(fr, self.divider, k, crop_w=k)


class TipScene(Scene):
    def __init__(self, d, idx, ctx):
        super().__init__(d, idx, ctx)
        num, text = lead_number(strip_emoji(d["headline"]))
        tips = ctx["tips"]
        n_i = tips.index(idx) + 1
        num = num or str(n_i)
        top, bot = SAFE_T + 80, (self.sub.y if self.sub else SAFE_B) - 50
        badge = 150
        kick_f = font("bold", 26)
        y0 = TIP_BADGE_Y                     # same badge position on every tip
        tb = fit_block(tokenize(text, WHITE), "extrabold", 86, CW,
                       bot - (y0 + badge + 46 + 30 + 34), lh=1.08, max_lines=4, min_size=54)
        mg = 90
        b = Canvas(badge + 2 * mg, badge + 2 * mg)
        b.ellipse((mg - 16, mg - 8, mg + badge + 16, mg + badge + 24), MINT, alpha=0.30, blur=22)
        b.ellipse((mg, mg, mg + badge, mg + badge), MINT)
        b.text((mg + badge / 2, mg + badge / 2 + 2), num, font("extrabold", 84), NAVY_TOP,
               anchor="mm")
        self.badge = b.sprite((W - b.w) / 2, y0 - mg)
        k = Canvas(CW, 34)
        k.spaced(CW / 2, 0, f"MASLAHAT {n_i}/{len(tips)}", kick_f, MINT, track=3,
                 anchor_center=True)
        self.kick = k.sprite(SAFE_L, y0 + badge + 46)
        c = Canvas(CW, tb.height + 8)
        c.block(tb, 0, 0, align="center")
        self.title = c.sprite(SAFE_L, y0 + badge + 46 + 30 + 34)

    def draw(self, fr, t, enter):
        lt = t - self.ts
        paste(fr, self.badge, scale=0.8 + 0.2 * e_back(lt / 0.3))
        paste(fr, self.kick)
        paste(fr, self.title, dy=(1 - e_out(enter)) * 40)
        paste(fr, self.sub, dy=(1 - e_out(enter)) * 20)


class CtaScene(Scene):
    def __init__(self, d, idx, ctx):
        super().__init__(d, idx, ctx)
        text = strip_emoji(d["headline"])
        top, bot = SAFE_T + 80, (self.sub.y if self.sub else SAFE_B) - 50
        tile_w, tile_h, gap = 300, 270, 48
        tb = fit_block(tokenize(text, WHITE, ["saqlang", "yuboring"]), "extrabold", 88, CW,
                       (bot - top) - tile_h - 80, lh=1.08, max_lines=4, min_size=54)
        block_h = tb.height + 80 + tile_h
        y0 = top + (bot - top - block_h) / 2
        c = Canvas(CW, tb.height + 8)
        c.block(tb, 0, 0, align="center")
        self.title = c.sprite(SAFE_L, y0)
        ty = y0 + tb.height + 80
        x1 = (W - 2 * tile_w - gap) / 2
        self.tiles = [self.tile("bookmark", "Saqlang", tile_w, tile_h),
                      self.tile("plane", "Yuboring", tile_w, tile_h)]
        self.tiles[0].x, self.tiles[0].y = x1 - 30, ty - 30
        self.tiles[1].x, self.tiles[1].y = x1 + tile_w + gap - 30, ty - 30

    def tile(self, icon, label, tw, th):
        m = 30
        c = Canvas(tw + 2 * m, th + 2 * m)
        c.rrect((m, m + 10, m + tw, m + th + 10), 36, (0, 0, 0), alpha=0.4, blur=14)
        c.rrect((m, m, m + tw, m + th), 36, CARD_FILL, outline=CARD_LINE, width=1.5)
        cx, cy = m + tw / 2, m + 104
        c.ellipse((cx - 70, cy - 70, cx + 70, cy + 70), (34, 46, 96))
        if icon == "bookmark":
            w2, h2 = 30, 42
            c.poly([(cx - w2, cy - h2), (cx + w2, cy - h2), (cx + w2, cy + h2), (cx, cy + h2 - 24),
                    (cx - w2, cy + h2)], MINT)
        else:
            A, B, C, D = (cx - 46, cy + 2), (cx + 46, cy - 40), (cx + 14, cy + 44), (cx - 4, cy + 10)
            c.poly([A, B, D], VIOLET_LIGHT)
            c.poly([D, B, C], VIOLET)
            c.poly([D, (cx - 2, cy + 36), (cx + 6, cy + 18)], (110, 70, 220))
        c.text((cx, m + th - 52), label, font("bold", 38), WHITE, anchor="mm")
        return c.sprite(0, 0)

    def draw(self, fr, t, enter):
        lt = t - self.ts
        paste(fr, self.title, dy=(1 - e_out(enter)) * 30)
        for i, tl in enumerate(self.tiles):
            bob = math.sin((lt - 1.2 - i * 0.5) * 2.6) * 6 if lt > 1.2 + i * 0.5 else 0
            paste(fr, tl, scale=0.85 + 0.15 * e_back((lt - i * 0.1) / 0.35), dy=bob)
        paste(fr, self.sub, dy=(1 - e_out(enter)) * 20)


def tag_pill(c, x, y, label, color, h=60, size=32):
    """Solid pill with navy capitals; returns its width."""
    f = font("extrabold", size)
    tw = sum(text_w(f, ch) + 2 for ch in label) - 2
    c.rrect((x, y, x + tw + 48, y + h), h / 2, color)
    box = f.getbbox(label, anchor="la")
    c.spaced(x + 24, y + h / 2 - (box[1] + box[3]) / 2 / SS_, label, f, NAVY_TOP, track=2)
    return tw + 48


TONES = {"error": RED, "ok": MINT, "neutral": VIOLET_LIGHT}


class StatCard:
    """Card with a big count-up percentage, its text beside it and a 10-dot bar (1 dot = 10%)."""
    PAD, NUM_W, DOT, COUNT, START = 40, 330, 44, 0.4, 0.8   # count-up: 80% -> 100% in 0.4 s

    def __init__(self, text, value, y, h, tone):
        self.value, self.col = clamp(float(value), 0, 100), TONES[tone]
        m, inner = 40, CW - 2 * self.PAD
        c = Canvas(CW + 2 * m, h + 2 * m)
        c.rrect((m, m + 12, m + CW, m + h + 12), 40, (0, 0, 0), alpha=0.45, blur=16)
        c.rrect((m, m, m + CW, m + h), 40, CARD_FILL)
        c.rrect((m, m, m + CW, m + h), 40, self.col, alpha=0.14, outline=self.col, width=4)
        row = h - 3 * 30 - self.DOT               # height of the number + text row
        # keep "9 foizini" together
        toks = [(w, WHITE) for w in re.sub(r"(\d) ", "\\1\u00a0", strip_emoji(text)).split(" ") if w]
        tb = fit_block(toks, "bold", 60, inner - self.NUM_W - 24, row, lh=1.16, max_lines=5,
                       min_size=36)
        c.block(tb, m + self.PAD + self.NUM_W + 24, m + 30 + (row - tb.height) / 2)
        dot_y = m + h - 30 - self.DOT
        gap = (inner - 10 * self.DOT) / 9
        xs = [i * (self.DOT + gap) for i in range(10)]
        for x in xs:
            c.ellipse((m + self.PAD + x, dot_y, m + self.PAD + x + self.DOT, dot_y + self.DOT),
                      WHITE, alpha=0.15)
        self.base = c.sprite(SAFE_L - m, y - m)
        c = Canvas(inner, self.DOT)
        for x in xs:
            c.ellipse((x, 0, x + self.DOT, self.DOT), self.col)
        self.dots, self.xs = c.sprite(SAFE_L + self.PAD, y + h - 30 - self.DOT), xs
        size = 190                                # one size for the whole count-up
        while max(text_w(font("extrabold", size), f"{n}%")      # widest value on the way up
                  for n in range(int(round(self.value)) + 1)) > self.NUM_W:
            size -= 2
        self.f, self.nx, self.ny, self.row, self.cache = \
            font("extrabold", size), SAFE_L + self.PAD, y + 30, row, {}

    def number(self, n):
        if n not in self.cache:
            c = Canvas(self.NUM_W + 20, self.row)
            box = self.f.getbbox("0", anchor="la")
            c.text((0, self.row / 2 - (box[1] + box[3]) / 2 / SS_), f"{n}%", self.f, self.col)
            self.cache[n] = c.sprite(self.nx, self.ny)
        return self.cache[n]

    def draw(self, fr, lt, alpha=1.0, dy=0.0):
        """lt: seconds since this card appeared."""
        v = self.value * (self.START + (1 - self.START) * e_out(lt / self.COUNT))
        paste(fr, self.base, alpha, dy=dy)
        paste(fr, self.number(int(round(v))), alpha, dy=dy)
        i = min(9, int(v / 10))
        w = int(round(self.xs[i] + self.DOT * (v / 10 - i)))
        if w >= 1:
            paste(fr, Sprite(self.dots.img.crop((0, 0, w, self.DOT)), self.dots.x, self.dots.y),
                  alpha, dy=dy)


def label_tokens(d, color):
    """Label of a puzzle / table scene; "label_accent" is yellow and never split by a wrap."""
    ltoks = tokenize(strip_emoji(d.get("label", "")), color)
    acc = strip_emoji(d.get("label_accent", "")).split()
    if acc:                                    # undo the "2 soniyada" glue before matching
        ltoks = [(x, col) for w, col in ltoks for x in w.split("\u00a0")]
    for i in range(len(ltoks) - len(acc) + 1 if acc else 0):
        if [w for w, _ in ltoks[i:i + len(acc)]] == acc:
            ltoks[i:i + len(acc)] = [("\u00a0".join(acc), YELLOW)]
            break
    return ltoks


def countdown_digits(count, y):
    """Discs N ... 1 (400 px sprites, disc 300 px): yellow, the last one red."""
    out = []
    for n in range(count, 0, -1):
        col = RED if n == 1 else YELLOW
        c = Canvas(400, 400)
        c.ellipse((50, 58, 350, 358), col, alpha=0.40, blur=20)
        c.ellipse((50, 50, 350, 350), col)
        f = font("extrabold", 230)
        box = f.getbbox(str(n), anchor="la")          # optical centre of the digit
        c.text((200 - (box[0] + box[2]) / 2 / SS_, 200 - (box[1] + box[3]) / 2 / SS_),
               str(n), f, NAVY_TOP)
        out.append(c.sprite((W - 400) / 2, y))
    return out


def countdown_bar(y):
    tr, fl = Canvas(CW, 16), Canvas(CW, 16)
    tr.rrect((0, 0, CW, 16), 8, WHITE, alpha=0.13)
    fl.rrect((0, 0, CW, 16), 8, VIOLET_LIGHT)
    return tr.sprite(SAFE_L, y), fl.sprite(SAFE_L, y)


def draw_bar(fr, bar, left):
    """left: share of the time that remains, 1..0."""
    paste(fr, bar[0])
    w = int(CW * clamp(left))
    if w >= 16:
        im = bar[1].img.crop((0, 0, w, 16))
        fr.paste(im, (SAFE_L, int(bar[1].y)), im.getchannel("A"))


class PuzzleScene(Scene):
    """Find-the-mistake card; with "fixed" the same card gets the solution under it."""
    LABEL_Y, LABEL_H = 360, 150
    CARD_Y, CARD_H = 545, 330                 # sentence card: identical in both variants
    FIX_Y, FIX_H = 915, 290
    STAT_H, STAT2_H = 370, 410                # stat card with a reason under it / one of two
    REASON_Y, REASON_H = 1240, 160
    PAD = 40

    def __init__(self, d, idx, ctx):
        super().__init__(d, idx, ctx)
        self.solved = bool(d.get("fixed"))
        inner = CW - 2 * self.PAD
        self.count = 0 if self.solved else int(d.get("countdown", 0))
        lab_y, lab_h = (334, 184) if self.count else (self.LABEL_Y, self.LABEL_H)
        c = Canvas(CW, lab_h)
        ltoks = label_tokens(d, MINT if self.solved else WHITE)
        tb = fit_block(ltoks, "extrabold", 108, CW, lab_h, lh=1.05, max_lines=2, min_size=50)
        c.block(tb, 0, (lab_h - tb.height) / 2, align="center")
        self.label = c.sprite(SAFE_L, lab_y)

        sent = strip_emoji(d.get("sentence", ""))
        if "\n" in sent:
            stb = self.fixed_lines(sent, inner, self.CARD_H - 50)
        else:
            stb = fit_block([(w, WHITE) for w in sent.split()], "bold", 116, inner,
                            self.CARD_H - 50, lh=1.14, max_lines=4, min_size=48)
        wrong = self.find_words(stb, d["wrong_word"]) if self.solved and d.get("wrong_word") else []
        self.sent_stat = self.fix_stat = None
        self.fix_at = float(d.get("fixed_at", 0.27))
        if d.get("sentence_stat") is not None:
            wrong = []
            both = d.get("fixed_stat") is not None and not d.get("reason")
            self.sent_stat = StatCard(sent, d["sentence_stat"], self.CARD_Y,
                                      self.STAT2_H if both else self.CARD_H,
                                      d.get("sentence_tone", "neutral"))
        self.card = self.sentence_card(stb, self.CARD_Y, self.CARD_H, CARD_LINE)
        self.card_wrong = self.strike = None
        if wrong:
            for li, a, b in wrong:
                for wi in range(a, b):
                    stb.lines[li][wi] = (stb.lines[li][wi][0], RED_LIGHT)
            self.card_wrong = self.sentence_card(stb, self.CARD_Y, self.CARD_H, CARD_LINE)
            self.strike = [self.strike_sprite(stb, *seg) for seg in wrong]
        self.fix = self.reason = None
        if self.solved:
            fixed = re.sub(r"\b(an?|the) ", "\\1\u00a0", strip_emoji(d["fixed"]))   # article + noun
            ftb = fit_block([(w, MINT) for w in fixed.split(" ") if w], "bold", stb.size,
                            inner, self.FIX_H - 40, lh=1.14, max_lines=4, min_size=48)
            self.fix = self.sentence_card(ftb, self.FIX_Y, self.FIX_H, MINT)
            reason_y = self.REASON_Y
            if d.get("fixed_stat") is not None:
                two = self.sent_stat is not None and not d.get("reason")
                self.fix_stat = StatCard(d["fixed"], d["fixed_stat"],
                                         self.CARD_Y + self.STAT2_H + 40 if two else self.FIX_Y,
                                         self.STAT2_H if two else self.STAT_H,
                                         d.get("fixed_tone", "ok"))
                reason_y += self.STAT_H - self.FIX_H
            if d.get("reason"):
                rtoks = tokenize(strip_emoji(d["reason"]), WHITE)
                if self.fix_stat:                 # the source stays on one line
                    glued = strip_emoji(d["reason"]).split("Manba: ")
                    rtoks = [(w, WHITE) for w in glued[0].split()]
                    rtoks += [("Manba: ".replace(" ", "\u00a0") + g.strip().replace(" ", "\u00a0"), WHITE)
                              for g in glued[1:]]
                rtb = fit_block(rtoks, "semibold", 50, CW,
                                self.REASON_H, lh=1.28, max_lines=3, min_size=34)
                c = Canvas(CW, self.REASON_H)
                c.block(rtb, 0, 0, align="center")
                self.reason = c.sprite(SAFE_L, reason_y)
        else:
            c = Canvas(300, 300)
            c.ellipse((50, 58, 250, 258), VIOLET, alpha=0.45, blur=22)
            c.ellipse((50, 50, 250, 250), VIOLET)
            c.text((150, 152), "?", font("extrabold", 136), WHITE, anchor="mm")
            self.q = c.sprite((W - 300) / 2, 920)
            self.digits = countdown_digits(self.count, 888)
            self.bar = countdown_bar(1306 if self.count else 1270)

    @staticmethod
    def fixed_lines(text, maxw, maxh):
        """Block with the line breaks of the script (a dialogue): shrinks, never re-wraps."""
        lines = [" ".join(ln.split()) for ln in text.split("\n") if ln.strip()]
        size = 116
        while size > 36 and (max(text_w(font("bold", size), ln) for ln in lines) > maxw
                             or size * 1.14 * len(lines) > maxh):
            size -= 2
        tb = TextBlock([(ln, WHITE) for ln in lines], "bold", size, maxw, lh=1.14, min_size=size)
        tb.lines = [[(ln, WHITE)] for ln in lines]
        tb.height = tb.line_h * (len(lines) - 1) + sum(tb.font.getmetrics()) / SS_
        return tb

    @staticmethod
    def find_words(tb, phrase):
        """First match of phrase in the wrapped block -> [(line, first word, last word + 1)]."""
        def norm(w):
            return re.sub(r"^\W+|\W+$", "", w).lower()
        want = [norm(w) for w in phrase.split()]
        flat = [(li, wi, norm(w)) for li, ln in enumerate(tb.lines) for wi, (w, _) in enumerate(ln)]
        for i in range(len(flat) - len(want) + 1 if want else 0):
            if [w for _, _, w in flat[i:i + len(want)]] == want:
                segs = {}
                for li, wi, _ in flat[i:i + len(want)]:
                    segs.setdefault(li, []).append(wi)
                return [(li, ws[0], ws[-1] + 1) for li, ws in segs.items()]
        print(f"WARNING: wrong_word not found in sentence: {phrase!r}", file=sys.stderr)
        return []

    def sentence_card(self, tb, y, h, line):
        m = 40
        c = Canvas(CW + 2 * m, h + 2 * m)
        c.rrect((m, m + 12, m + CW, m + h + 12), 40, (0, 0, 0), alpha=0.45, blur=16)
        c.rrect((m, m, m + CW, m + h), 40, CARD_FILL, outline=line, width=1.5 if line != MINT else 4)
        c.block(tb, m + self.PAD, m + (h - tb.height) / 2, align="center")
        return c.sprite(SAFE_L - m, y - m)

    def strike_sprite(self, tb, li, a, b):
        sp, ln = text_w(tb.font, " "), tb.lines[li]
        ws = [text_w(tb.font, w) for w, _ in ln]
        x = SAFE_L + self.PAD + (tb.maxw - sum(ws) - sp * (len(ln) - 1)) / 2 + sum(ws[:a]) + sp * a
        w = sum(ws[a:b]) + sp * (b - a - 1)
        y = self.CARD_Y + (self.CARD_H - tb.height) / 2 + li * tb.line_h + tb.asc - tb.size * 0.27
        c = Canvas(w + 28, 12)
        c.rrect((0, 0, w + 28, 12), 6, RED)
        return c.sprite(x - 14, y - 6)

    def draw(self, fr, t, enter):
        lt = t - self.ts
        paste(fr, self.label)
        if self.sent_stat:
            self.sent_stat.draw(fr, lt)
        else:
            paste(fr, self.card)
        if not self.solved:
            if self.count:                     # each digit lands big and settles
                i = int(clamp(math.floor(lt + 1e-6), 0, self.count - 1))
                paste(fr, self.digits[i], scale=1 + 0.16 * (1 - e_out((lt - i) / 0.4)))
            else:
                paste(fr, self.q, scale=1 + 0.07 * math.sin(lt * 2 * math.pi / 0.9))
            draw_bar(fr, self.bar, 1 - lt / (self.te - self.ts))
            return
        k = e_out((lt + 0.03) / 0.25)      # already striking on the first frame
        if self.card_wrong:
            paste(fr, self.card_wrong, k)
            for sprite in self.strike:
                if k > 0:
                    im = sprite.img.crop((0, 0, max(1, int(sprite.img.size[0] * k)), 12))
                    paste(fr, Sprite(im, sprite.x, sprite.y))
        kf = e_out((lt - self.fix_at) / 0.2)
        if self.fix_stat:
            self.fix_stat.draw(fr, lt - self.fix_at, kf, dy=(1 - kf) * 30)
        else:
            paste(fr, self.fix, kf, dy=(1 - kf) * 30)
        kr = e_out((lt - self.fix_at - 0.43) / 0.25)
        paste(fr, self.reason, kr, dy=(1 - kr) * 20)


class TableScene(Scene):
    """Small sum with a mistake; the solution scene draws the very same table and changes it."""
    LABEL_Y, LABEL_H = 334, 184
    TOP, MAX_H, ROW_H, TOTAL_EXTRA = 550, 515, 125, 15     # rows shrink when there are more than 3
    PAD = 44
    DIGIT_Y, BAR_Y = 1060, 1450               # disc = y 1110..1410
    FORM_Y, FORM_H = 1105, 340
    MOVE = 0.2                                # the old total makes room for the new one

    def __init__(self, d, idx, ctx):
        super().__init__(d, idx, ctx)
        rows, total = d["rows"], d["total"]
        self.wrong = int(d.get("wrong_row", 0))
        self.solved = self.wrong > 0 or bool(d.get("fixed_total"))
        self.count = 0 if self.solved else int(d.get("countdown", 0))
        self.count_at = float(d.get("countdown_at", 0))
        self.fix_at = float(d.get("fixed_at", 1.0))
        self.form_at = float(d.get("formula_at", 2.0))

        # one label size for all table scenes, so the cut does not make the text jump
        size = min(self.fit_label(x).size for x in ctx["tables"])
        tb = self.fit_label(d, size)
        c = Canvas(CW, self.LABEL_H)
        c.block(tb, 0, (self.LABEL_H - tb.height) / 2, align="center")
        self.label = c.sprite(SAFE_L, self.LABEL_Y)

        n = len(rows)
        rh = min(self.ROW_H, (self.MAX_H - self.TOTAL_EXTRA) / (n + 1))
        k = max(0.6, rh / self.ROW_H)
        th = rh + self.TOTAL_EXTRA
        h = n * rh + th
        m = 40
        c = Canvas(CW + 2 * m, h + 2 * m)
        c.rrect((m, m + 12, m + CW, m + h + 12), 40, (0, 0, 0), alpha=0.45, blur=16)
        c.rrect((m, m, m + CW, m + h), 40, CARD_FILL)
        inner = CW - 2 * self.PAD
        x0, x1 = m + self.PAD, m + CW - self.PAD
        vf = font("semibold", 70 * k)
        self.tag = None
        for i, (name, value) in enumerate(rows):
            y, bad = m + i * rh, i + 1 == self.wrong
            if bad:
                self.fill_row(c, m, y, rh, h, first=i == 0)
            ntb = fit_block([(w, RED_LIGHT if bad else WHITE) for w in strip_emoji(name).split()],
                            "semibold", 64 * k, inner * 0.55, rh - 10, max_lines=1, min_size=30)
            c.text((x0, y + rh / 2), " ".join(w for w, _ in ntb.lines[0]), ntb.font,
                   RED_LIGHT if bad else WHITE, anchor="lm")
            vw = self.number(c, x1, y + rh / 2, str(value), vf, RED_LIGHT if bad else WHITE)
            if bad and d.get("row_ref"):
                t = Canvas(200, 60)
                tw = tag_pill(t, 0, 0, strip_emoji(d["row_ref"]), RED, h=56, size=34)
                t.im, t.w = t.im.crop((0, 0, p(tw), t.im.size[1])), int(round(tw))
                self.tag = t.sprite(SAFE_L - m + x1 - vw - 28 - tw, self.TOP + i * rh + (rh - 56) / 2)
            if i:
                c.rrect((m, y - 1, m + CW, y + 1), 0, CARD_LINE)
        y = m + n * rh
        c.rrect((m, y - 3, m + CW, y + 3), 0, VIOLET_LIGHT)
        c.text((x0, y + th / 2), strip_emoji(total[0]), font("extrabold", 68 * k), WHITE, anchor="lm")
        c.rrect((m, m, m + CW, m + h), 40, outline=CARD_LINE, width=2)
        self.table = c.sprite(SAFE_L - m, self.TOP - m)

        # the total is a separate sprite: it moves left when the right one arrives
        ty, tf = self.TOP + n * rh, font("extrabold", 72 * k)
        self.total, tw = self.number_sprite(total[1], tf, WHITE, ty, th)
        self.total_red = self.fixed = self.strike = None
        if d.get("fixed_total"):
            self.total_red, _ = self.number_sprite(total[1], tf, RED_LIGHT, ty, th)
            self.fixed, fw = self.number_sprite(d["fixed_total"], tf, MINT, ty, th)
            self.shift = fw + 44
            c = Canvas(tw + 24, 8)
            c.rrect((0, 0, tw + 24, 8), 4, RED)
            self.strike = c.sprite(SAFE_R - self.PAD - tw - 12, ty + th / 2 - 4)
        self.form = self.form_card(d) if d.get("fixed_formula") else None
        if self.count:
            self.digits = countdown_digits(self.count, self.DIGIT_Y)
            self.bar = countdown_bar(self.BAR_Y)

    def fit_label(self, d, size=108):
        color = MINT if d.get("wrong_row") or d.get("fixed_total") else WHITE
        return fit_block(label_tokens(d, color), "extrabold", size, CW, self.LABEL_H, lh=1.05,
                         max_lines=2, min_size=50)

    @staticmethod
    def fill_row(c, m, y, rh, h, first):
        """Red row clipped to the card (only the first row touches rounded corners)."""
        def fn(dr):
            dr.rounded_rectangle([p(v) for v in (m, y, m + CW, y + rh)], radius=p(40) if first else 0,
                                 fill=255, corners=(True, True, False, False))
        c.shape(fn, RED, 0.24)

    @staticmethod
    def number(c, right, cy, s, f, color):
        """Right-aligned number with equal-width digits; returns its width. The first digit keeps
        its own width: a narrow 1 in a full cell would read as "1 500"."""
        cell = max(text_w(f, ch) for ch in "0123456789")
        ws = [cell if i and ch.isdigit() else text_w(f, ch) for i, ch in enumerate(s)]
        x = right - sum(ws)
        for ch, w in zip(s, ws):
            c.text((x + w / 2, cy), ch, f, color, anchor="mm")
            x += w
        return sum(ws)

    def number_sprite(self, value, f, color, y, h):
        c = Canvas(CW - 2 * self.PAD, h)
        w = self.number(c, c.w, h / 2, str(value), f, color)
        return c.sprite(SAFE_L + self.PAD, y), w

    def form_card(self, d):
        """Wrong formula struck through, the right one under it with the missing cell marked."""
        m, h = 40, self.FORM_H
        old, new, ref = d.get("formula", ""), d["fixed_formula"], d.get("row_ref", "")
        size = 88
        while size > 40 and max(text_w(font("bold", size), x) for x in (old, new)) > CW - 2 * self.PAD - 30:
            size -= 2
        f = font("bold", size)
        c = Canvas(CW + 2 * m, h + 2 * m)
        c.rrect((m, m + 12, m + CW, m + h + 12), 40, (0, 0, 0), alpha=0.45, blur=16)
        c.rrect((m, m, m + CW, m + h), 40, CARD_FILL, outline=MINT, width=4)
        cx, y1, y2 = m + CW / 2, m + h * 0.29, m + h * 0.70
        if old:
            w = text_w(f, old)
            c.text((cx, y1), old, f, RED_LIGHT, anchor="mm")
            c.rrect((cx - w / 2 - 14, y1 - 3.5, cx + w / 2 + 14, y1 + 3.5), 3.5, RED)
        else:
            y2 = m + h / 2
        i = new.rfind(ref) if ref else -1
        parts = [(new, False)] if i < 0 else [(new[:i], False), (ref, True), (new[i + len(ref):], False)]
        gap = 12                               # padding of the marker around the cell name
        x = cx - sum(text_w(f, s) + 2 * gap * mark for s, mark in parts) / 2
        for s, mark in parts:
            w = text_w(f, s)
            if mark:
                c.rrect((x, y2 - size * 0.56, x + w + 2 * gap, y2 + size * 0.56), 16, MINT)
                x += gap
            c.text((x, y2), s, f, NAVY_TOP if mark else MINT, anchor="lm")
            x += w + gap * mark
        return c.sprite(SAFE_L - m, self.FORM_Y - m)

    def draw(self, fr, t, enter):
        lt = t - self.ts
        paste(fr, self.label)
        paste(fr, self.table)
        if self.tag:
            paste(fr, self.tag, scale=1 + 0.25 * (1 - e_out(lt / 0.3)))
        hit = lt - self.fix_at + 1e-6
        if self.fixed is None or hit < 0:
            paste(fr, self.total)
        else:                                  # strike first, then step aside for the right total
            dx = -self.shift * e_inout((hit - 0.05) / self.MOVE)
            paste(fr, self.total_red, dx=dx)
            w = max(1, int(self.strike.img.size[0] * e_out((hit + 0.03) / 0.12)))
            im = self.strike.img.crop((0, 0, w, self.strike.img.size[1]))
            paste(fr, Sprite(im, self.strike.x, self.strike.y), dx=dx)
            paste(fr, self.fixed, clamp((hit - 0.05 - self.MOVE * 0.5) / 0.1))
        if self.count:
            ct = lt - self.count_at + 1e-6
            if ct >= 0:
                i = int(clamp(math.floor(ct), 0, self.count - 1))
                paste(fr, self.digits[i], scale=1 + 0.16 * (1 - e_out((ct - i) / 0.4)))
            draw_bar(fr, self.bar, 1 - ct / (self.te - self.ts - self.count_at))
        if self.form:
            k = e_out((lt - self.form_at + 0.03) / 0.2) if lt >= self.form_at - 1e-6 else 0
            paste(fr, self.form, k, dy=(1 - k) * 30)


class MythScene(Scene):
    """AFSONA card at once (screen middle); at +1.5 s it moves up and the HAQIQAT card joins."""
    TRUTH_AT, SRC_AT = 1.5, 1.9
    TOP, BOT = 340, 1500
    PAD, TAG_H, GAP = 44, 60, 36

    def __init__(self, d, idx, ctx):
        super().__init__(d, idx, ctx)
        inner = CW - 2 * self.PAD
        mtb = fit_block(tokenize(strip_emoji(d["myth"]), WHITE), "extrabold", 80, inner, 280,
                        lh=1.12, max_lines=3, min_size=48)
        ttb = fit_block(tokenize(strip_emoji(d["truth"]), WHITE), "semibold", 56, inner, 450,
                        lh=1.27, max_lines=7, min_size=38)
        num = str(d["number"]) if d.get("number") is not None else ""
        self.myth, mh = self.card(mtb, "AFSONA", RED, num)
        self.truth, th = self.card(ttb, "HAQIQAT", MINT, "")
        self.src, sh = None, 0
        if d.get("source"):
            stb = fit_block(tokenize(strip_emoji(d["source"]), MUTED), "medium", 36, CW, 90,
                            lh=1.25, max_lines=2, min_size=28)
            c = Canvas(CW, stb.height + 6)
            c.block(stb, 0, 0, align="center")
            self.src, sh = c.sprite(SAFE_L, 0), stb.height + 28
        y = self.TOP + (self.BOT - self.TOP - (mh + self.GAP + th + sh)) / 2
        self.y_mid = self.TOP + (self.BOT - self.TOP - mh) / 2 - 60
        self.y_myth, self.y_truth = y, y + mh + self.GAP
        self.y_src = self.y_truth + th + 28

    def card(self, tb, tag, color, num):
        m = 40
        h = self.PAD + self.TAG_H + 28 + tb.height + self.PAD - 6
        c = Canvas(CW + 2 * m, h + 2 * m)
        c.rrect((m, m + 12, m + CW, m + h + 12), 40, (0, 0, 0), alpha=0.45, blur=16)
        c.rrect((m, m, m + CW, m + h), 40, CARD_FILL, outline=color, width=3)
        x, y = m + self.PAD, m + self.PAD
        tag_pill(c, x, y, tag, color, h=self.TAG_H)
        if num:
            r_ = 38
            cx, cy = m + CW - self.PAD - r_, y + self.TAG_H / 2
            c.ellipse((cx - r_, cy - r_, cx + r_, cy + r_), color, alpha=0.18)
            c.text((cx, cy + 1), num, font("extrabold", 46), color, anchor="mm")
        c.block(tb, x, y + self.TAG_H + 28)
        return c.sprite(SAFE_L - m, -m), h

    def draw(self, fr, t, enter):
        lt = t - self.ts
        k = e_inout((lt - self.TRUTH_AT + 0.2) / 0.25)
        paste(fr, self.myth, dy=self.y_mid + (self.y_myth - self.y_mid) * k,
              scale=0.96 + 0.04 * e_out(enter))
        kt = e_out((lt - self.TRUTH_AT) / 0.25)
        paste(fr, self.truth, kt, dy=self.y_truth + (1 - kt) * 40)
        paste(fr, self.src, e_out((lt - self.SRC_AT) / 0.25), dy=self.y_src)


SCENE_TYPES = {"hook": HookScene, "chat_prompt": ChatPromptScene,
               "chat_answer": ChatAnswerScene, "tip": TipScene, "cta": CtaScene,
               "puzzle": PuzzleScene, "myth": MythScene, "table": TableScene}

SS_ = rd.SS


class Generic(Scene):
    def __init__(self, d, idx, ctx):
        super().__init__(d, idx, ctx)
        self.head = make_headline(d.get("headline", ""))


# ---------------------------------------------------------------- timeline
class Reel:
    def __init__(self, script, dars):
        self.bg = make_background()
        self.chrome = make_chrome(dars)
        self.ptrack, self.pfill = make_progress()
        ctx = {"tips": [i for i, s in enumerate(script) if s.get("type") == "tip"],
               "tables": [s for s in script if s.get("type") == "table"]}
        self.scenes = [SCENE_TYPES.get(s.get("type"), Generic)(s, i, ctx)
                       for i, s in enumerate(script)]
        for i, sc in enumerate(self.scenes):
            if isinstance(sc, ChatPromptScene):
                prev = self.scenes[i - 1] if i else None
                nxt = self.scenes[i + 1] if i + 1 < len(self.scenes) else None
                sc.link(prev, nxt)
        self.T = max(s.te for s in self.scenes)

    def frame(self, t):
        fr = self.bg.copy()
        i = 0
        for j, sc in enumerate(self.scenes):
            if sc.ts <= t + 1e-6:
                i = j
        sc = self.scenes[i]
        k = clamp((t - sc.ts) / TR) if i > 0 else 1.0
        sc.draw(fr, t, k)
        paste(fr, self.chrome)
        paste(fr, self.ptrack)
        w = int(round(CW * clamp(t / self.T)))
        if w >= 2:
            im = self.pfill.img.crop((0, 0, w, PROG_H))
            fr.paste(im, (SAFE_L, PROG_Y), im.getchannel("A"))
        return fr


# ---------------------------------------------------------------- music
def synth_music(dur, sr=44100, bpm=90, seed=11):
    rng = np.random.default_rng(seed)
    n = int(round(dur * sr))
    out = np.zeros((n, 2), np.float64)
    beat = 60.0 / bpm
    bar = 4 * beat
    mtof = lambda m: 440.0 * 2 ** ((m - 69) / 12)  # noqa: E731
    chords = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59, 62]]
    roots = [41, 40, 38, 36]
    seg = 2 * bar
    rel = 0.9
    for ci in range(int(math.ceil(dur / seg))):
        s0 = ci * seg
        i0 = int(s0 * sr)
        i1 = min(n, int((s0 + seg + rel) * sr))
        if i0 >= n:
            break
        tt = np.arange(i1 - i0) / sr
        env = np.minimum(1, tt / 0.9) * np.where(tt > seg, np.exp(-(tt - seg) / 0.3), 1.0)
        env *= 1 + 0.08 * np.sin(2 * np.pi * 0.35 * tt)
        for vi, m in enumerate(chords[ci % 4]):
            f = mtof(m)
            for det, pan in ((-6, 0.25 + 0.1 * vi), (6, 0.75 - 0.1 * vi)):
                ph = 2 * np.pi * f * 2 ** (det / 1200) * tt + rng.uniform(0, 6.28)
                sig = np.sin(ph) + 0.30 * np.sin(2 * ph) + 0.10 * np.sin(3 * ph)
                sig *= env * 0.055
                out[i0:i1, 0] += sig * (1 - pan)
                out[i0:i1, 1] += sig * pan
        # soft bass: root on beats 1 and 3 of each bar
        fb = mtof(roots[ci % 4])
        for b in range(4):
            bs = s0 + b * 2 * beat
            j0 = int(bs * sr)
            if j0 >= n:
                break
            j1 = min(n, int((bs + 2 * beat) * sr))
            tb = np.arange(j1 - j0) / sr
            eb = np.minimum(1, tb / 0.02) * np.exp(-tb / 0.7)
            sb = (np.sin(2 * np.pi * fb * tb) + 0.2 * np.sin(4 * np.pi * fb * tb)) * eb * 0.16
            out[j0:j1] += sb[:, None]
    # gentle Rhodes-like arpeggio (sparse) for movement
    for bi in range(int(dur / beat)):
        if bi % 2:
            continue
        ch = chords[(bi // 8) % 4]
        m = ch[(bi // 2) % len(ch)] + 12
        j0 = int((bi * beat + beat * 0.5) * sr)
        if j0 >= n:
            break
        j1 = min(n, j0 + int(1.4 * sr))
        tb = np.arange(j1 - j0) / sr
        f = mtof(m)
        sig = (np.sin(2 * np.pi * f * tb) + 0.25 * np.sin(4 * np.pi * f * tb) * np.exp(-tb * 6))
        sig *= np.exp(-tb * 3.2) * np.minimum(1, tb / 0.005) * 0.05
        pan = 0.35 if (bi // 2) % 2 else 0.65
        out[j0:j1, 0] += sig * (1 - pan)
        out[j0:j1, 1] += sig * pan
    # drums: soft kick (1, 3 and the "and" of 4 every other bar) + light hats on 8ths
    nbeats = int(dur / beat) + 1
    for bi in range(nbeats):
        hits = []
        if bi % 4 in (0, 2):
            hits.append(bi * beat)
        if bi % 8 == 7:
            hits.append(bi * beat + beat * 0.5)
        for ht in hits:
            j0 = int(ht * sr)
            if j0 >= n:
                continue
            j1 = min(n, j0 + int(0.45 * sr))
            tk = np.arange(j1 - j0) / sr
            fk = 48 + 70 * np.exp(-tk * 28)
            ph = 2 * np.pi * np.cumsum(fk) / sr
            k = np.sin(ph) * np.exp(-tk * 9) * np.minimum(1, tk / 0.002) * 0.34
            out[j0:j1] += k[:, None]
        for half in (0, 1):
            ht = bi * beat + half * beat * 0.5 + (0.03 if half else 0)  # tiny swing
            j0 = int(ht * sr)
            if j0 >= n:
                continue
            j1 = min(n, j0 + int(0.09 * sr))
            tk = np.arange(j1 - j0) / sr
            nz = rng.standard_normal(j1 - j0)
            nz = np.diff(np.concatenate([[0], nz]))          # crude high-pass
            hv = nz * np.exp(-tk * (55 if half else 75)) * (0.020 if half else 0.012)
            out[j0:j1, 0] += hv * 0.8
            out[j0:j1, 1] += hv
    # warm low-pass on the whole bed (FFT, 1-pole-ish response) + faint vinyl noise
    spec = np.fft.rfft(out, axis=0)
    fr_ = np.fft.rfftfreq(n, 1 / sr)
    spec *= (1 / np.sqrt(1 + (fr_ / 5200.0) ** 2))[:, None]
    out = np.fft.irfft(spec, n=n, axis=0)
    out += rng.standard_normal((n, 2)) * 0.0012
    # fades
    t = np.arange(n) / sr
    fade = np.minimum(1, t / 1.5) * np.minimum(1, (dur - t) / 2.0)
    out *= np.clip(fade, 0, 1)[:, None]
    return out


def write_wav(path, x, sr=44100):
    x = np.clip(x, -1, 1)
    data = (x * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())


def measure_lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else None


def measure_loudness(path):
    """(integrated LUFS, true peak dBTP) of a finished file."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    pk = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    return (float(i[-1]) if i else None), (float(pk[-1]) if pk else None)


def limit_peaks(x, ceiling, block=64, reach=40):
    """Look-ahead true-peak limiter: 4x oversampled peaks, gain dips ~60 ms wide each side (smooth,
    so kicks are lowered rather than distorted); no delay, nothing else is touched."""
    n = len(x)
    spec = np.fft.rfft(x, axis=0)
    pad = np.zeros((2 * n + 1, x.shape[1]), complex)
    pad[:len(spec)] = spec
    peak = np.abs(np.fft.irfft(pad, n=4 * n, axis=0) * 4).max(axis=1)
    nb = n // block + 1
    peak = np.pad(peak, (0, nb * block * 4 - len(peak))).reshape(nb, -1).max(axis=1)
    gain = np.minimum(1.0, ceiling / np.maximum(peak, 1e-9))
    win = np.lib.stride_tricks.sliding_window_view
    low = win(np.pad(gain, reach + 1, constant_values=1.0), 2 * reach + 3).min(axis=1)
    ker = np.hanning(2 * reach + 3)[1:-1]
    smooth = np.convolve(np.pad(low, reach, mode="edge"), ker / ker.sum(), mode="valid")
    g = np.interp(np.arange(n), (np.arange(nb) + 0.5) * block, smooth)
    return x * g[:, None], float(20 * np.log10(g.min()))


def master(path, x, target=-14.0, ceiling_db=-2.0):
    """Static gain + limiter to the target; the ceiling leaves 1 dB for AAC overshoot."""
    gain = 0.0
    write_wav(path, x)
    lufs, y, dip = measure_lufs(path), x, 0.0
    for _ in range(4):
        if lufs is None or abs(target - lufs) < 0.1:
            break
        gain += target - lufs
        y, dip = limit_peaks(x * 10 ** (gain / 20), 10 ** (ceiling_db / 20))
        write_wav(path, y)
        lufs = measure_lufs(path)
    print(f"master: gain {gain:+.1f} dB, deepest limiting {dip:.1f} dB", flush=True)
    return lufs


def add_ticks(x, times, sr=44100, amp=0.16):
    """Soft wood-block tick at every given second, mixed over the finished bed."""
    tk = np.arange(int(0.09 * sr)) / sr
    sig = (np.sin(2 * np.pi * 1250 * tk) + 0.35 * np.sin(2 * np.pi * 2900 * tk)) \
        * np.exp(-tk * 60) * np.minimum(1, tk / 0.001) * amp
    for tm in times:
        j = int(round(tm * sr))
        m = min(len(sig), len(x) - j)
        if m > 0:
            x[j:j + m] += sig[:m, None]
    return np.clip(x, -0.89, 0.89)


def make_music(path, dur, target=-18.0, ticks=()):
    x = synth_music(dur)
    x *= 0.3 / max(1e-9, np.abs(x).max())
    write_wav(path, x)
    for _ in range(2):
        lufs = measure_lufs(path)
        if lufs is None:
            break
        x *= 10 ** ((target - lufs) / 20)
        peak = np.abs(x).max()
        if peak > 0.89:                     # keep true-ish peak under -1 dBFS
            x *= 0.89 / peak
        write_wav(path, x)
    if ticks:
        x = add_ticks(x, ticks)
    return master(path, x)


# ---------------------------------------------------------------- cover
def doc_icon(c, y, icon_h):
    # CV document icon (shapes only) with mint check badge
    dx, dw, dh = W / 2 - 75, 150, icon_h - 10
    c.rrect((dx - 30, y + 10, dx + dw + 30, y + dh + 30), 40, VIOLET, alpha=0.30, blur=30)
    c.rrect((dx, y, dx + dw, y + dh), 22, (30, 40, 86), outline=(90, 104, 170), width=2.5)
    c.ellipse((dx + 24, y + 26, dx + 64, y + 66), VIOLET_LIGHT)
    c.rrect((dx + 76, y + 32, dx + dw - 22, y + 42), 5, WHITE, alpha=0.9)
    c.rrect((dx + 76, y + 52, dx + dw - 46, y + 60), 4, MUTED)
    for i in range(4):
        ly = y + 90 + i * 24
        c.rrect((dx + 24, ly, dx + dw - 24 - (i % 2) * 30, ly + 8), 4,
                MINT if i == 0 else MUTED, alpha=0.95 if i == 0 else 0.6)
    bx, by = dx + dw - 10, y + dh - 18
    c.ellipse((bx - 36, by - 36, bx + 36, by + 36), MINT)
    c.shape(lambda d: d.line([(p(bx - 16), p(by + 1)), (p(bx - 4), p(by + 13)), (p(bx + 18), p(by - 12))],
                             fill=255, width=p(8), joint="curve"), NAVY_TOP)


def chat_icon(c, y, icon_h):
    """Two speech bubbles (question in violet, answer in mint)."""
    x, b = W / 2 - 130, y + icon_h
    c.rrect((x - 10, y + 20, x + 270, b), 50, VIOLET, alpha=0.30, blur=30)
    c.poly([(x + 26, y + 90), (x + 70, y + 90), (x + 22, y + 134)], VIOLET)
    c.rrect((x, y, x + 180, y + 104), 30, VIOLET)
    for i in range(3):
        c.ellipse((x + 45 + i * 36, y + 43, x + 63 + i * 36, y + 61), WHITE)
    c.rrect((x + 80, b - 118, x + 260, b - 18), 30, MINT, outline=NAVY_TOP, width=5)
    c.poly([(x + 190, b - 34), (x + 234, b - 34), (x + 238, b + 6)], MINT)
    c.rrect((x + 110, b - 90, x + 230, b - 78), 6, NAVY_TOP)
    c.rrect((x + 110, b - 62, x + 192, b - 50), 6, NAVY_TOP)


def question_icon(c, y, icon_h):
    """Plain text sheet with a round "?" badge."""
    dx, dw, dh = W / 2 - 85, 160, icon_h - 10
    c.rrect((dx - 30, y + 10, dx + dw + 30, y + dh + 30), 40, VIOLET, alpha=0.30, blur=30)
    c.rrect((dx, y, dx + dw, y + dh), 22, (30, 40, 86), outline=(90, 104, 170), width=2.5)
    for i, w in enumerate((1, 0.85, 1, 0.6, 0.45)):
        ly = y + 32 + i * 30
        c.rrect((dx + 24, ly, dx + 24 + (dw - 48) * w, ly + 10), 5, WHITE if i == 0 else MUTED,
                alpha=0.9 if i == 0 else 0.6)
    bx, by, r_ = dx + dw - 2, y + dh - 46, 58
    c.ellipse((bx - r_ - 7, by - r_ - 7, bx + r_ + 7, by + r_ + 7), NAVY_TOP)
    c.ellipse((bx - r_, by - r_, bx + r_, by + r_), VIOLET)
    c.text((bx, by + 1), "?", font("extrabold", 82), WHITE, anchor="mm")


def render_cover(cover, dars, path):
    old = rd.H
    rd.H = H
    try:
        img = rd.background(seed=5, variant="tl")
    finally:
        rd.H = old
    c = Canvas(W, H)
    title = strip_emoji(cover.get("title", ""))
    sub = strip_emoji(cover.get("subtitle", ""))
    hl = [w for w in re.findall(r"\w+", title) if w.isdigit()]
    hl += [w for w in ("bepul", "daqiqada") if w in title.lower()]
    hl += cover.get("highlight", [])
    # 4:5 grid crop = y 285..1635; Reel safe zone = y 250..1500 -> keep block in 380..1400
    top, bot = 400, 1390
    icon_h = 210
    for scale in [s / 100 for s in range(100, 50, -3)]:
        tb = TextBlock(tokenize(title, WHITE, hl), "extrabold", 128 * scale, CW, lh=1.04,
                       max_lines=4, min_size=72 * scale)
        if ": “" in title:      # quoted sentence starts on its own line, intro stays on one line
            intro, quote = title.split(": “", 1)
            parts = [wrap_tokens(tokenize(x, WHITE, hl), tb.font, CW) for x in (intro + ":", "“" + quote)]
            if len(parts[0]) > 1 and scale > 0.7:
                continue
            tb.lines = parts[0] + parts[1]
            tb.height = tb.line_h * (len(tb.lines) - 1) + sum(tb.font.getmetrics()) / SS_
        sb = TextBlock(tokenize(sub, MUTED, cover.get("sub_highlight", ["bepul", "prompt"])), "semibold", 46 * scale, CW,
                       lh=1.3, max_lines=3, min_size=34)
        total = icon_h + 56 + tb.height + 50 + 12 + 46 + sb.height
        if total <= bot - top and tb.width() <= CW:
            break
    y = top + (bot - top - total) / 2
    {"chat": chat_icon, "question": question_icon}.get(cover.get("icon"), doc_icon)(c, y, icon_h)
    y += icon_h + 56
    c.block(tb, SAFE_L, y, align="center")
    y += tb.height + 50
    c.gradient_bar((W - 240) / 2, y, 240, 12)
    y += 12 + 46
    c.block(sb, SAFE_L, y, align="center")
    # pill + handle (inside both the safe zone and the 4:5 crop)
    f = font("bold", 28)
    label = f"AI darsi #{dars}"
    tw = text_w(f, label)
    c.rrect(((W - tw) / 2 - 26, 300, (W + tw) / 2 + 26, 358), 29, MINT)
    c.text((W / 2, 329), label, f, NAVY_TOP, anchor="mm")
    c.text((W / 2, 1462), HANDLE, font("semibold", 30), MUTED, anchor="mm")
    img = img.convert("RGBA")
    img.alpha_composite(c.im)
    img.convert("RGB").resize((W, H), Image.LANCZOS).save(path, "JPEG", quality=92,
                                                          optimize=True, subsampling=0)
    return path


# ---------------------------------------------------------------- main
def render_video(draft, dars, out_name="reel.mp4"):
    with open(os.path.join(draft, "script.json"), encoding="utf-8") as fh:
        script = json.load(fh)
    reel = Reel(script, dars)
    T = reel.T
    nframes = int(round(T * FPS))
    out = os.path.join(draft, out_name)
    with tempfile.TemporaryDirectory(dir=draft) as tmp:
        wav = os.path.join(tmp, "music.wav")
        tmp_out = os.path.join(tmp, "out.mp4")       # swapped in only when finished
        ticks = [sc.ts + getattr(sc, "count_at", 0.0) + i for sc in reel.scenes
                 if isinstance(sc, (PuzzleScene, TableScene))
                 and sc.d.get("countdown_tick", True) for i in range(sc.count)]
        lufs = make_music(wav, T, ticks=ticks)
        print(f"music: {lufs} LUFS", flush=True)
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-i", wav, "-map", "0:v", "-map", "1:a",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
               # convert RGB with the same matrix the stream is tagged with (default is bt601)
               "-vf", "scale=out_color_matrix=bt709:out_range=tv",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
               "-t", f"{T:.3f}", "-movflags", "+faststart", tmp_out]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for fi in range(nframes):
            proc.stdin.write(reel.frame(fi / FPS).tobytes())
            if fi % 150 == 0:
                print(f"frame {fi}/{nframes}", flush=True)
        proc.stdin.close()
        if proc.wait() != 0:
            raise SystemExit("ffmpeg failed")
        os.replace(tmp_out, out)
    lufs, peak = measure_loudness(out)
    print(f"final audio: {lufs} LUFS, true peak {peak} dBTP", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("draft_dir")
    ap.add_argument("--dars", type=int, required=True, help="lesson number shown in the pill")
    ap.add_argument("--cover-only", action="store_true")
    ap.add_argument("--stills", help="comma-separated times; write PNG previews only")
    ap.add_argument("--out", help="directory for --stills previews")
    a = ap.parse_args()
    draft = os.path.abspath(a.draft_dir)
    if a.stills:
        with open(os.path.join(draft, "script.json"), encoding="utf-8") as fh:
            reel = Reel(json.load(fh), a.dars)
        od = a.out or draft
        for s in a.stills.split(","):
            pth = os.path.join(od, f"preview_{float(s):05.2f}.png")
            reel.frame(float(s)).save(pth)
            print(pth)
        return
    cov = os.path.join(draft, "cover.json")
    if os.path.exists(cov):
        with open(cov, encoding="utf-8") as fh:
            print(render_cover(json.load(fh), a.dars, os.path.join(draft, "cover.jpg")))
    if not a.cover_only:
        print(render_video(draft, a.dars))


if __name__ == "__main__":
    main()
