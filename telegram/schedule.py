"""Vaqtli navbat: telegram/schedule/YYYY-MM-DD_HHMM_slug.md (Toshkent vaqti, UTC+5)."""
import os, re, shutil, sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
import send  # noqa: E402

TZ = timezone(timedelta(hours=5))
SCHED = "telegram/schedule"
SENT = "telegram/sent"
MAX_AGE = timedelta(hours=6)
PAT = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{4})_.+\.md$")

def main():
    send.require_token()
    now = datetime.now(TZ)
    os.makedirs(SENT, exist_ok=True)
    due = []
    for name in sorted(os.listdir(SCHED)) if os.path.isdir(SCHED) else []:
        m = PAT.match(name)
        if not m:
            continue
        t = datetime.strptime(m.group(1) + m.group(2), "%Y-%m-%d%H%M").replace(tzinfo=TZ)
        if t <= now:
            due.append((t, name))
    if not due:
        print("Vaqti kelgan post yo'q.")
    moved = 0
    for t, name in due:
        src = os.path.join(SCHED, name)
        if now - t > MAX_AGE:
            print(f"OGOHLANTIRISH: {name} 6 soatdan eski — yuborilmadi, sent/ ga 'skipped_' bilan o'tkazildi.")
            dst_prefix = "skipped_"
        else:
            send.send_file(src)
            dst_prefix = ""
        for ext in (".md", ".jpg", ".mp4"):
            f = os.path.splitext(src)[0] + ext
            if os.path.exists(f):
                shutil.move(f, os.path.join(SENT, dst_prefix + os.path.basename(f)))
        moved += 1
    print(f"MOVED={moved}")

if __name__ == "__main__":
    main()
