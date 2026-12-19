import json, os, re, subprocess, sys, urllib.request, urllib.parse, html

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

def send_file(path):
    with open(path, encoding="utf-8") as fh:
        text = md_to_html(fh.read())
    msg = call("sendMessage", {"chat_id": CHAT, "text": text, "parse_mode": "HTML",
                               "disable_web_page_preview": "true"})
    print(f"Yuborildi: {path} (message_id={msg['message_id']})")
    if "_pin" in os.path.basename(path):
        call("pinChatMessage", {"chat_id": CHAT, "message_id": msg["message_id"],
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
