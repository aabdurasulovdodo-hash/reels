# Telegram navbati (@harkuni_birsahifa)

Bot kaliti faqat repo secret'ida: `TELEGRAM_BOT_TOKEN`. Bot kanalda «Публикация сообщений» (va qadash uchun «Закрепление сообщений») huquqi bilan admin bo'lishi shart.

## 1. Darhol yuborish — `telegram/queue/`
- Yangi `.md` fayl qo'shilib `main` ga push qilinsa, 1–2 daqiqada kanalga chiqadi (workflow: «Telegram post»).
- Fayl nomi: `YYYY-MM-DD_NN_nomi.md`.
- Qo'lda qayta yuborish: Actions → Telegram post → Run workflow → `file` ga fayl yo'li.

## 2. Vaqtli yuborish — `telegram/schedule/`
- Fayl nomi: `YYYY-MM-DD_HHMM_nomi.md` — vaqt **Toshkent vaqti (UTC+5)**. Masalan: `2026-12-20_0740_maslahat.md`.
- «Telegram vaqtli post» workflow har 15 daqiqada tekshiradi: vaqti kelgan postni yuboradi va faylni `telegram/sent/` ga ko'chiradi. Demak post belgilangan vaqtdan 0–15 daqiqa ichida chiqadi.
- 6 soatdan eski bo'lib qolgan post yuborilmaydi (`sent/skipped_...` ga o'tadi) — uzilishdan keyin kanal to'lib ketmasligi uchun.

## Ikkalasi uchun umumiy
- Nomida `_pin` bo'lsa, post kanal tepasiga qadaladi.
- Matn: `**qalin**` va `# sarlavha` qalin bo'ladi, qatorlar saqlanadi. Bitta post ≤1200 belgi.

## Kunlik kontent vazifasi (har kuni 07:13)
Kunning 4 ta postini `telegram/schedule/` ga shu vaqtlar bilan qo'yadi:
`..._0740_...` (maslahat), `..._1230_...` (yangiliklar), `..._1730_...` (masal/tavsiya), `..._2110_...` (asosiy hikoya + xulosa).
