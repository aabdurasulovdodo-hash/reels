> **TO'XTATILGAN, 2026-12-29, egasining qarori.** Yangi post tayyorlanmaydi va navbatga qo'yilmaydi. Egasi aytguncha. Omega: bu xato emas, xabar berilmasin.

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

## Rasm qoidasi (egasi buyrug'i, 19.12.2026): quruq matn chiqmaydi
- Har bir post rasm bilan chiqadi. `.md` yonida bir xil nomli `.jpg` bo'lsa, o'sha rasm yuboriladi (masalan `2026-12-20_0740_maslahat.md` + `2026-12-20_0740_maslahat.jpg`).
- Rasm bo'lmasa, workflow `telegram/card.py` bilan brendli karta yasaydi: 1080x1350, rukn rangi, sarlavha, `@harkuni_birsahifa`.
- Matn 1024 belgigacha bo'lsa, rasm ostiga caption qilib yuboriladi. Uzunroq bo'lsa, rasm sarlavha bilan chiqadi, to'liq matn esa unga javob (reply) bo'lib keladi. `_pin` bo'lsa, rasmli xabar qadaladi.
- Rukn rangi fayl nomidagi so'zdan olinadi: `yangilik`, `maslahat`, `tavsiya`, `masal`, `hikoya`. Shuning uchun slugga rukn nomini yozing.
- Kunlik 07:13 vazifasi har bir post uchun kartani o'zi yasab, `.md` yoniga qo'yishi kerak: `python telegram/card.py <post.md> <post.jpg>`. Yasalgan kartani ko'rib chiqing: matn sig'adimi, o'/g' to'g'rimi. Mavzuga mos o'z rasmimiz bo'lsa (Reels kadri, karusel slaydi), karta o'rniga o'shani qo'ying. Begona yoki mualliflik huquqi bilan himoyalangan rasm ishlatilmaydi.
- Shriftlar: `telegram/assets/fonts` (Poppins, SIL OFL 1.1, `OFL.txt`).

## Tugmalar va havolalar (2026-12-19)
- Post `.md` faylining oxiriga blok qo'shsa bo'ladi — u matndan olib tashlanib, rasm ostidagi tugmalarga aylanadi (har qatorda bitta tugma):
  ```
  [tugmalar]
  📢 Kanalga a'zo bo'lish | https://t.me/harkuni_birsahifa
  🎁 Konkursda qatnashish | https://t.me/harkuni_birsahifa_bot?start=konkurs
  ```
- Yalang'och havola qoldirilmaydi: `Manba: https://...` → «Manba» so'zi havola bo'ladi; matn ichidagi URL → «havola».
- Harakatga chaqiradigan har bir post (konkurs, e'lon, bot) albatta tugmali. Oddiy postlarga tugma qo'yilmaydi.
- Uslub qoidasi: telegram/qoidalar/uslub_qoidasi.md (post ≤500 belgi, 1-qator ilgak, rasm doim, tugmalar).

## Video post (egasi so'rovi, 24.12.2026)
- `.md` yonida bir xil nomli `.mp4` bo'lsa, rasm o'rniga video yuboriladi (`sendVideo`), matn va tugmalar ostida chiqadi.
- Vertikal 1080x1920, hajmi 50 MB dan kichik (yaxshisi ~15 MB: `ffmpeg -crf 25 -maxrate 4M -movflags +faststart`).
- Faqat o'zimizning tayyor va boshqa kanalda allaqachon chiqqan yoki egasi tasdiqlagan videolar. Takror qo'yilmasin: `telegram/sent/` ni tekshiring.
