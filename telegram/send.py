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

def md_to_html(text):
    lines = []
    for line in text.splitlines():
        line = html.escape(line, quote=False)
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

def call_multipart(method, fields, file_field, file_path):
    boundary = uuid.uuid4().hex
    body = bytearray()
    for k, v in fields.items():
        body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n".encode()
        body += str(v).encode("utf-8") + b"\r\n"
    with open(file_path, "rb") as fh:
        data = fh.read()
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; "
             f"filename=\"{os.path.basename(file_path)}\"\r\nContent-Type: image/jpeg\r\n\r\n").encode()
    body += data + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/{method}", data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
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
        text = md_to_html(fh.read())
    jpg = image_for(path)
    if jpg and len(text) <= 1024:
        msg = call_multipart("sendPhoto", {"chat_id": CHAT, "caption": text, "parse_mode": "HTML"},
                             "photo", jpg)
        pin_id = msg["message_id"]
    elif jpg:
        msg = call_multipart("sendPhoto", {"chat_id": CHAT, "caption": title_of(text),
                                           "parse_mode": "HTML"}, "photo", jpg)
        pin_id = msg["message_id"]
        call("sendMessage", {"chat_id": CHAT, "text": text, "parse_mode": "HTML",
                             "disable_web_page_preview": "true",
                             "reply_parameters": json.dumps({"message_id": pin_id})})
    else:
        msg = call("sendMessage", {"chat_id": CHAT, "text": text, "parse_mode": "HTML",
                                   "disable_web_page_preview": "true"})
        pin_id = msg["message_id"]
    print(f"Yuborildi: {path} (message_id={pin_id}, rasm={'ha' if jpg else 'yoq'})")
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
