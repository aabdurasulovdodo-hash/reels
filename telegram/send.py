import json, os, re, subprocess, sys, urllib.request, urllib.parse, html, uuid

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT = os.environ.get("CHAT_ID", "@harkuni_birsahifa")

def require_token():
    if not TOKEN:
        sys.exit("XATO: TELEGRAM_BOT_TOKEN secret topilmadi yoki bo'sh (Settings > Secrets and variables > Actions).")

def files_to_send():
    if os.environ.get("EVENT") == "workflow_dispatch":
        f = (os.environ.get("INPUT_FILE") or "").strip()
        return [f] if f else []
    try:
        out = subprocess.check_output(["git", "diff", "--name-only", "--diff-filter=A", "HEAD~1", "HEAD"], text=True)
    except subprocess.CalledProcessError:
        return []
    return sorted(p for p in out.splitlines() if p.startswith("telegram/queue/") and p.endswith(".md"))

URL_RE = re.compile(r"(https?://\S+|(?<![\w/])t\.me/\S+)")


def split_buttons(text):
    """Matn oxiridagi [tugmalar] blokini ajratadi: 'Yozuv | URL' har qatorda."""
    m = re.search(r"^\s*\[tugmalar\]\s*$", text, flags=re.M)
    if not m:
        return text, None
    body, block = text[:m.start()], text[m.end():]
    rows = []
    for line in block.splitlines():
        if "|" not in line:
            continue
        label, url = [x.strip() for x in line.split("|", 1)]
        if label and url:
            if not url.startswith("http"):
                url = "https://" + url
            rows.append([{"text": label, "url": url}])
    return body.rstrip(), ({"inline_keyboard": rows} if rows else None)


def _link_line(line):
    """'Manba: https://..' -> <a href>Manba</a>; boshqa yalang'och URL -> qisqa havola."""
    def repl(mo):
        url = mo.group(1).rstrip(").,;")
        tail = mo.group(1)[len(url):]
        href = url if url.startswith("http") else "https://" + url
        return f'<a href="{html.escape(href)}">havola</a>' + tail
    m = re.match(r"^(\s*[-•]?\s*)([^:<>]{1,30}):\s*(\S+)\s*$", line)
    if m and URL_RE.fullmatch(m.group(3)):
        url = m.group(3)
        href = url if url.startswith("http") else "https://" + url
        return f'{m.group(1)}<a href="{html.escape(href)}">{m.group(2).strip()}</a>'
    return URL_RE.sub(repl, line)


def md_to_html(text):
    lines = []
    for line in text.splitlines():
        line = _link_line(html.escape(line, quote=False))
        m = re.match(r"^\s*#{1,6}\s+(.*)$", line)
        if m:
            line = "<b>" + m.group(1).replace("**", "") + "</b>"
        else:
            line = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)
        lines.append(line)
    return "\n".join(lines).strip()

def call(method, data):
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/{method}",
        data=urllib.parse.urlencode(data).encode(),
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        try:
            res = json.load(e)
        except Exception:
            sys.exit(f"XATO: Telegram {method} HTTP {e.code}")
    if not res.get("ok"):
        sys.exit(f"XATO: Telegram {method}: {res.get('description')}")
    return res["result"]

def call_multipart(method, fields, file_field, file_path, ctype="image/jpeg", timeout=60):
    boundary = uuid.uuid4().hex
    body = bytearray()
    for k, v in fields.items():
        body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n".encode()
        body += str(v).encode("utf-8") + b"\r\n"
    with open(file_path, "rb") as fh:
        data = fh.read()
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; "
             f"filename=\"{os.path.basename(file_path)}\"\r\nContent-Type: {ctype}\r\n\r\n").encode()
    body += data + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/{method}", data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        try:
            res = json.load(e)
        except Exception:
            sys.exit(f"XATO: Telegram {method} HTTP {e.code}")
    if not res.get("ok"):
        sys.exit(f"XATO: Telegram {method}: {res.get('description')}")
    return res["result"]


def image_for(path):
    """Post yonidagi JPG; bo'lmasa card.py bilan yaratiladi (quruq matn chiqmasin)."""
    jpg = os.path.splitext(path)[0] + ".jpg"
    if os.path.exists(jpg):
        return jpg
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import card
        card.make(path, jpg)
        print(f"Rasm yaratildi: {jpg}")
        return jpg
    except Exception as e:  # rasm yasalmasa ham post yo'qolmasin
        print(f"OGOHLANTIRISH: rasm yaratilmadi ({e}); faqat matn yuboriladi.")
        return None


def title_of(html_text):
    first = html_text.strip().splitlines()[0] if html_text.strip() else ""
    return first


def send_file(path):
    with open(path, encoding="utf-8") as fh:
        raw, kb = split_buttons(fh.read())
    text = md_to_html(raw)
    kbf = {"reply_markup": json.dumps(kb, ensure_ascii=False)} if kb else {}
    mp4 = os.path.splitext(path)[0] + ".mp4"
    has_video = os.path.exists(mp4)
    jpg = None if has_video else image_for(path)
    if has_video:
        # Post yonidagi MP4: video + caption (bot chegarasi: 50 MB, caption 1024 belgi).
        long_text = len(text) > 1024
        msg = call_multipart("sendVideo", {"chat_id": CHAT, "caption": title_of(text) if long_text else text,
                                           "parse_mode": "HTML", "supports_streaming": "true",
                                           "width": 1080, "height": 1920, **({} if long_text else kbf)},
                             "video", mp4, "video/mp4", 300)
        pin_id = msg["message_id"]
        if long_text:
            call("sendMessage", {"chat_id": CHAT, "text": text, "parse_mode": "HTML",
                                 "disable_web_page_preview": "true",
                                 "reply_parameters": json.dumps({"message_id": pin_id}), **kbf})
    elif jpg and len(text) <= 1024:
        msg = call_multipart("sendPhoto", {"chat_id": CHAT, "caption": text, "parse_mode": "HTML", **kbf},
                             "photo", jpg)
        pin_id = msg["message_id"]
    elif jpg:
        msg = call_multipart("sendPhoto", {"chat_id": CHAT, "caption": title_of(text),
                                           "parse_mode": "HTML"}, "photo", jpg)
        pin_id = msg["message_id"]
        call("sendMessage", {"chat_id": CHAT, "text": text, "parse_mode": "HTML",
                             "disable_web_page_preview": "true",
                             "reply_parameters": json.dumps({"message_id": pin_id}), **kbf})
    else:
        msg = call("sendMessage", {"chat_id": CHAT, "text": text, "parse_mode": "HTML",
                                   "disable_web_page_preview": "true", **kbf})
        pin_id = msg["message_id"]
    print(f"Yuborildi: {path} (message_id={pin_id}, rasm={'ha' if jpg else 'yoq'}, video={'ha' if has_video else 'yoq'})")
    if "_pin" in os.path.basename(path):
        call("pinChatMessage", {"chat_id": CHAT, "message_id": pin_id,
                                "disable_notification": "true"})
        print("Qadaldi.")
    return msg


if __name__ == "__main__":
    require_token()
    files = files_to_send()
    if not files:
        print("Yuboriladigan yangi fayl yo'q.")
    for path in files:
        send_file(path)
