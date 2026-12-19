"""Telegram post uchun brendli rasm-karta (1080x1350 JPEG).

Ishlatish:  python telegram/card.py <post.md> <out.jpg>
Faqat Pillow kerak. Shriftlar: telegram/assets/fonts (Poppins, OFL).
"""
import os, random, re, sys, zlib
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1350
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "assets", "fonts")
YELLOW = (255, 200, 61)
WHITE = (255, 255, 255)

# rukn -> (nom, fon rangi yuqori, fon rangi pastki, bokeh rangi)
RUKN = {
    "yangilik": ("YANGILIK", (18, 32, 58), (6, 12, 24), (90, 150, 255)),
    "maslahat": ("MASLAHAT", (20, 52, 44), (6, 18, 14), (110, 220, 170)),
    "tavsiya":  ("TAVSIYA",  (52, 30, 62), (16, 8, 22), (210, 140, 255)),
    "masal":    ("MASAL",    (58, 38, 18), (20, 12, 6), (255, 190, 90)),
    "hikoya":   ("HIKOYA",   (62, 34, 20), (18, 9, 5), (255, 170, 80)),
    "konkurs":  ("KONKURS",  (64, 14, 30), (20, 4, 10), (255, 200, 60)),
    "maqsad":   ("MAQSADIMIZ", (40, 30, 14), (12, 9, 4), (255, 205, 90)),
}

KEYWORDS = {
    "yangilik": ["yangilik", "xabar", "eshitdingizmi", "muhim"],
    "maslahat": ["maslahat", "usul", "qanday", "tez", "oson"],
    "tavsiya": ["tavsiya", "kitob", "ilova", "film"],
    "masal": ["masal", "rivoyat", "ezop", "afandi", "cho'p"],
    "konkurs": ["konkurs", "sovrin"],
}


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def fix_apos(s):
    # Shriftda ʻ yo'q: barcha o'/g' tutuqlarini ’ ga keltiramiz
    return re.sub(r"[ʻʼ‘'`]", "’", s)


def _clean_line(s):
    s = re.sub(r"^#{1,6}\s*", "", s.strip())
    s = s.replace("**", "").replace("__", "").strip("_* ")
    s = "".join(ch for ch in s if ord(ch) < 0x2000 or ch in "—–’«»…")
    return re.sub(r"\s+", " ", s).strip()


def parse(md_path):
    with open(md_path, encoding="utf-8") as fh:
        text = fh.read()
    text = re.split(r"^\s*\[tugmalar\]\s*$", text, flags=re.M)[0]
    lines = [l for l in (_clean_line(x) for x in text.splitlines()) if l]
    title = lines[0] if lines else ""
    sub = ""
    for l in lines[1:]:
        if l.lower().startswith(("manba", "#", "instagram", "telegram")):
            continue
        sub = l
        break
    if len(sub) > 150:
        sub = sub[:147].rsplit(" ", 1)[0] + "…"
    base = os.path.basename(md_path).lower()
    rukn = "konkurs" if "konkurs" in base else ("hikoya" if ("_pin" in base or "tanishtiruv" in base) else None)
    for key in ("maqsad", "konkurs", "yangilik", "maslahat", "tavsiya", "masal", "hikoya"):
        if rukn:
            break
        if key in base:
            rukn = key
    if not rukn:
        head = (title + " " + sub).lower()
        for key in ("konkurs", "yangilik", "tavsiya", "masal", "maslahat"):
            if any(k in head for k in KEYWORDS[key]):
                rukn = key
                break
    return fix_apos(title), fix_apos(sub), rukn or "hikoya"


def background(rukn, seed):
    _, top, bot, glow = RUKN[rukn]
    img = Image.new("RGB", (W, H), bot)
    px = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3))
        px.line([(0, y), (W, y)], fill=c)
    # bokeh: chorak o'lchamda chizib, xiralab kattalashtiramiz
    rnd = random.Random(seed)
    small = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(small)
    for _ in range(26):
        r = rnd.randint(6, 30)
        x, y = rnd.randint(-10, W // 4 + 10), rnd.randint(-10, H // 4 + 10)
        a = rnd.randint(30, 90)
        col = glow if rnd.random() < 0.7 else YELLOW
        d.ellipse([x - r, y - r, x + r, y + r], fill=col + (a,))
    small = small.filter(ImageFilter.GaussianBlur(3))
    big = small.resize((W, H), Image.LANCZOS)
    img = Image.alpha_composite(img.convert("RGBA"), big)
    # vinyetka
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse([-200, -150, W + 200, H + 150], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(160))
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 170))
    img = Image.composite(img, Image.alpha_composite(img, dark), vig)
    return img


def wrap(draw, words, fnt, maxw):
    lines, cur = [], []
    for w in words:
        test = " ".join(cur + [w])
        if draw.textlength(test, font=fnt) <= maxw or not cur:
            cur.append(w)
        else:
            lines.append(cur)
            cur = [w]
    if cur:
        lines.append(cur)
    return lines


def make(md_path, out_path):
    title, sub, rukn = parse(md_path)
    if not title:
        title = "Har kuni bir sahifa"
    img = background(rukn, zlib.crc32(os.path.basename(md_path).encode()))
    d = ImageDraw.Draw(img)
    margin = 96
    maxw = W - 2 * margin

    # tepada: brend
    d.text((W // 2, 92), "Har kuni bir sahifa", font=font("Poppins-Regular.ttf", 34),
           fill=(255, 255, 255, 200), anchor="mm")
    d.line([(W // 2 - 60, 128), (W // 2 + 60, 128)], fill=YELLOW, width=3)

    # rukn yorlig'i
    tag = RUKN[rukn][0]
    tf = font("Poppins-Bold.ttf", 30)
    tw = d.textlength(tag, font=tf)
    ty = 330
    d.rounded_rectangle([margin, ty, margin + tw + 48, ty + 58], radius=29, fill=YELLOW)
    d.text((margin + 24, ty + 29), tag, font=tf, fill=(30, 20, 10), anchor="lm")

    # sarlavha: o'lchamni moslab tanlaymiz
    words = title.split()
    for size in (96, 88, 80, 72, 64, 58, 52):
        f = font("Poppins-Bold.ttf", size)
        lines = wrap(d, words, f, maxw)
        lh = int(size * 1.22)
        if len(lines) * lh <= 640:
            break
    # kalit so'z: eng uzun so'z sariq
    clean = lambda w: re.sub(r"[^\w’]", "", w)
    key = max(words, key=lambda w: len(clean(w))) if words else ""
    y = ty + 110
    for ln in lines:
        x = margin
        for i, w in enumerate(ln):
            col = YELLOW if w == key else WHITE
            s = w + (" " if i < len(ln) - 1 else "")
            d.text((x + 3, y + 4), s, font=f, fill=(0, 0, 0, 120))
            d.text((x, y), s, font=f, fill=col)
            x += d.textlength(s, font=f)
        y += lh

    # izoh qatori (ikkinchi qator)
    if sub:
        sf = font("Poppins-Regular.ttf", 40)
        y += 30
        d.line([(margin, y), (margin + 80, y)], fill=YELLOW, width=4)
        y += 34
        for ln in wrap(d, sub.split(), sf, maxw)[:4]:
            d.text((margin, y), " ".join(ln), font=sf, fill=(235, 230, 220))
            y += 54

    # pastda: handle
    d.text((W // 2, H - 110), "@harkuni_birsahifa", font=font("Poppins-Bold.ttf", 36),
           fill=WHITE, anchor="mm")
    d.text((W // 2, H - 64), "t.me/harkuni_birsahifa", font=font("Poppins-Regular.ttf", 28),
           fill=(255, 255, 255, 170), anchor="mm")

    img.convert("RGB").save(out_path, "JPEG", quality=92)
    return out_path


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Ishlatish: python telegram/card.py <post.md> <out.jpg>")
    make(sys.argv[1], sys.argv[2])
    print("Karta:", sys.argv[2])
