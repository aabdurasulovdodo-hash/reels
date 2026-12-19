import json, os, urllib.request, urllib.parse
T = os.environ["TELEGRAM_BOT_TOKEN"]; CH = "@harkuni_birsahifa"
def api(m, d):
    r = urllib.request.urlopen(urllib.request.Request(f"https://api.telegram.org/bot{T}/{m}", data=urllib.parse.urlencode(d).encode()))
    j = json.loads(r.read()); 
    if not j.get("ok"): raise SystemExit("Telegram: " + str(j.get("description")))
    return j["result"]
chat = api("getChat", {"chat_id": CH})
pin = chat.get("pinned_message")
if not pin: raise SystemExit("Qadalgan xabar yo'q")
kb = {"inline_keyboard": [
    [{"text": "1️⃣ Kanalga a'zo bo'lish", "url": "https://t.me/harkuni_birsahifa"}],
    [{"text": "2️⃣ Botga o'tish — konkursda qatnashish 🎁", "url": "https://t.me/harkuni_birsahifa_bot?start=konkurs"}]]}
api("editMessageReplyMarkup", {"chat_id": CH, "message_id": pin["message_id"], "reply_markup": json.dumps(kb)})
print("Tugmalar qo'shildi:", pin["message_id"])
