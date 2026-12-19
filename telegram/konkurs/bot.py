"""Referal konkurs boti (@harkuni_birsahifa_bot).

GitHub Actions har 10-15 daqiqada ishga tushiradi. getUpdates bilan yangi xabarlarni oladi,
holatni telegram/konkurs/state.json da saqlaydi (faqat Telegram id, ism, sonlar).
Token faqat TELEGRAM_BOT_TOKEN muhit o'zgaruvchisidan olinadi va hech qayerga chiqarilmaydi.
"""
import json, os, sys, time, datetime, urllib.request, urllib.parse, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state.json")
CONFIG = os.path.join(HERE, "config.json")
FLAG = os.path.join(HERE, "tasdiqlandi.txt")
DRAFT = os.path.join(HERE, "natija_draft.md")
TZ = datetime.timezone(datetime.timedelta(hours=5))

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()


class TgError(Exception):
    pass


def call(method, data=None, token=None):
    tok = token if token is not None else TOKEN
    payload = {}
    for k, v in (data or {}).items():
        payload[k] = json.dumps(v) if isinstance(v, (list, dict, bool)) else v
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{tok}/{method}",
        data=urllib.parse.urlencode(payload).encode())
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        try:
            res = json.load(e)
        except Exception:
            raise TgError(f"{method}: HTTP {e.code}")
    if not res.get("ok"):
        raise TgError(f"{method}: {res.get('description')}")
    return res["result"]


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def empty_state():
    # participants: user_id -> {name, link}
    # joins: joined_user_id -> referrer_id (bir marta)
    return {"offset": 0, "participants": {}, "joins": {}, "finished": False}


def now():
    return datetime.datetime.now(TZ)


def parse_dt(s):
    if not s:
        return None
    return datetime.datetime.fromisoformat(s).replace(tzinfo=TZ) if "+" not in s else datetime.datetime.fromisoformat(s)


def contest_window(cfg):
    return parse_dt(cfg.get("start")), parse_dt(cfg.get("end"))


def is_active(cfg, t=None):
    t = t or now()
    s, e = contest_window(cfg)
    return bool(s and e and s <= t < e)


def counts(state):
    c = {}
    for joined, ref in state["joins"].items():
        c[ref] = c.get(ref, 0) + 1
    return c


def rules_text(cfg):
    end = cfg.get("end") or "—"
    return (
        "Qoidalar: havolangiz orqali kanalga qo'shilgan har bir yangi obunachi sizga 1 ball. "
        "Faqat konkurs oxirigacha kanalda qolganlar hisoblanadi. Soxta va bot akkauntlar hisobga olinmaydi. "
        f"Konkurs tugashi: {end[:16].replace('T', ' ')}.\n"
        "Natijangizni bilish: /natija"
    )


class Bot:
    """Telegram API chaqiruvlari `api` orqali — testda soxta funksiya beriladi."""

    def __init__(self, state, cfg, api):
        self.s = state
        self.cfg = cfg
        self.api = api
        self.channel = cfg.get("channel", "@harkuni_birsahifa")
        self.admins = {str(x) for x in cfg.get("admins", [])}

    def reply(self, chat_id, text):
        self.api("sendMessage", {"chat_id": chat_id, "text": text, "disable_web_page_preview": True})

    # --- xabarlar ---
    def on_message(self, m):
        chat = m.get("chat", {})
        if chat.get("type") != "private":
            return
        user = m.get("from") or {}
        if user.get("is_bot"):
            return
        uid = str(user.get("id"))
        text = (m.get("text") or "").strip()
        low = text.lower()
        cmd = low.split()[0].split("@")[0] if low else ""
        if cmd in ("/start", "qatnashaman"):
            self.join_contest(uid, user, chat["id"])
        elif cmd == "/natija":
            n = counts(self.s).get(uid, 0)
            if uid in self.s["participants"]:
                self.reply(chat["id"], f"Sizning havolangiz orqali qo'shilganlar: {n} ta.\n"
                                       "Yakuniy hisobda faqat kanalda qolganlar sanaladi.")
            else:
                self.reply(chat["id"], "Siz hali konkursda qatnashmayapsiz. Qatnashish uchun /start yozing.")
        elif cmd == "/reyting":
            if uid in self.admins:
                self.reply(chat["id"], self.ranking_text(limit=10) or "Hozircha natija yo'q.")
            else:
                self.reply(chat["id"], "Bu buyruq faqat admin uchun.")
        else:
            self.reply(chat["id"], "Konkursda qatnashish uchun /start, natijangiz uchun /natija yozing.")

    def join_contest(self, uid, user, chat_id):
        if not is_active(self.cfg):
            s, e = contest_window(self.cfg)
            if s and now() < s:
                self.reply(chat_id, "Konkurs hali boshlanmagan. Tez orada kanalda e'lon qilinadi.")
            elif e and now() >= e:
                self.reply(chat_id, "Konkurs yakunlangan. Natijalar kanalda e'lon qilinadi.")
            else:
                self.reply(chat_id, "Konkurs hali boshlanmagan. Tez orada kanalda e'lon qilinadi.")
            return
        p = self.s["participants"].get(uid)
        if not p:
            link = self.api("createChatInviteLink", {
                "chat_id": self.channel, "name": f"ref_{uid}", "creates_join_request": False})
            p = {"name": (user.get("first_name") or "")[:40], "link": link["invite_link"]}
            self.s["participants"][uid] = p
        self.reply(chat_id, f"Siz konkurs qatnashchisisiz! 🎉\n\nShaxsiy havolangiz:\n{p['link']}\n\n"
                            "Shu havolani do'stlaringizga yuboring.\n\n" + rules_text(self.cfg))

    # --- kanalga qo'shilish ---
    def on_chat_member(self, cm):
        chat = cm.get("chat", {})
        uname = ("@" + chat["username"]) if chat.get("username") else None
        if self.channel not in (uname, str(chat.get("id"))):
            return
        new = cm.get("new_chat_member", {})
        old = cm.get("old_chat_member", {})
        if new.get("status") != "member" or old.get("status") in ("member", "administrator", "creator"):
            return
        user = new.get("user", {})
        if user.get("is_bot"):
            return
        link = cm.get("invite_link") or {}
        name = link.get("name") or ""
        if not name.startswith("ref_"):
            return
        ref = name[4:]
        joined = str(user.get("id"))
        if joined == ref or ref not in self.s["participants"]:
            return
        if joined in self.s["joins"]:
            return  # bir odam faqat bir marta, birinchi havola hisoblanadi
        when = cm.get("date")
        s, e = contest_window(self.cfg)
        if when and s and e:
            t = datetime.datetime.fromtimestamp(when, TZ)
            if not (s <= t < e):
                return
        self.s["joins"][joined] = ref

    def process(self, updates):
        for u in updates:
            self.s["offset"] = max(self.s["offset"], u["update_id"] + 1)
            if "message" in u:
                self.on_message(u["message"])
            elif "chat_member" in u:
                self.on_chat_member(u["chat_member"])

    # --- natija ---
    def ranking(self, verify=False):
        c = {}
        for joined, ref in self.s["joins"].items():
            if verify:
                try:
                    st = self.api("getChatMember", {"chat_id": self.channel, "user_id": int(joined)})["status"]
                except TgError:
                    st = "left"
                if st not in ("member", "administrator", "creator"):
                    continue
            c[ref] = c.get(ref, 0) + 1
        return sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))

    def ranking_text(self, limit=10, rows=None):
        rows = rows if rows is not None else self.ranking()
        out = []
        for i, (ref, n) in enumerate(rows[:limit], 1):
            nm = self.s["participants"].get(ref, {}).get("name") or "Qatnashchi"
            out.append(f"{i}. {nm} (id {ref}) — {n} ta")
        return "\n".join(out)

    def finish(self, approved):
        rows = self.ranking(verify=True)
        winners = int(self.cfg.get("winners", 1))
        minimum = int(self.cfg.get("min_to_qualify", 1))
        rows_ok = [r for r in rows if r[1] >= minimum and str(r[0]) not in self.admins]
        lines = ["# Konkurs yakuniy natijasi (faqat kanalda qolganlar)", "",
                 self.ranking_text(limit=20, rows=rows) or "Natija yo'q."]
        with open(DRAFT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        if not approved:
            return "draft"
        if not rows_ok:
            text = "🏁 Konkurs yakunlandi. Afsuski, shartni bajargan qatnashchi bo'lmadi."
        else:
            win = rows_ok[:winners]
            parts = []
            for i, (ref, n) in enumerate(win, 1):
                nm = self.s["participants"].get(ref, {}).get("name") or "Qatnashchi"
                prizes = self.cfg.get("prizes", [])
                pz = f" — {prizes[i-1]}" if i <= len(prizes) else ""
                parts.append(f"{i}-o'rin: {nm} — {n} ta yangi obunachi{pz}")
            text = ("🏆 Konkurs g'oliblari aniqlandi!\n\n" + "\n".join(parts) +
                    "\n\nTabriklaymiz! Sovrin bo'yicha admin siz bilan bog'lanadi. "
                    "Qatnashgan hammaga rahmat 🤝")
            for ref, _ in win:
                try:
                    self.reply(int(ref), "Tabriklaymiz, siz konkurs g'olibisiz! 🎉 Admin tez orada siz bilan bog'lanadi.")
                except TgError:
                    pass
        self.api("sendMessage", {"chat_id": self.channel, "text": text})
        self.s["finished"] = True
        return "posted"


def main():
    if not TOKEN:
        sys.exit("XATO: TELEGRAM_BOT_TOKEN secret topilmadi.")
    cfg = load_json(CONFIG, {})
    state = load_json(STATE, empty_state())
    bot = Bot(state, cfg, call)
    try:
        updates = call("getUpdates", {"offset": state["offset"], "timeout": 0, "limit": 100,
                                      "allowed_updates": ["message", "chat_member"]})
    except TgError as e:
        sys.exit(f"XATO: {e}")
    bot.process(updates)
    _, end = contest_window(cfg)
    if end and now() >= end and not state.get("finished"):
        res = bot.finish(approved=os.path.exists(FLAG))
        print("Yakun:", res)
    save_json(STATE, state)
    print(f"OK: {len(updates)} ta yangilanish, qatnashchilar {len(state['participants'])}, "
          f"hisoblangan qo'shilishlar {len(state['joins'])}")


if __name__ == "__main__":
    main()
