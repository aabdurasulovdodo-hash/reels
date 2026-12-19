# Referal konkurs (@harkuni_birsahifa_bot)

**Holat: tayyor, lekin O'CHIQ.** Hech narsa e'lon qilinmagan. Egasi qoidalarni tasdiqlagach yoqiladi.

## Qanday ishlaydi
- Qatnashchi botga `/start` (yoki `qatnashaman`) yozadi → bot kanal uchun `ref_<user_id>` nomli shaxsiy havola yaratadi va yuboradi.
- Kimdir shu havola orqali kanalga qo'shilsa (`chat_member` yangilanishi), havola egasiga 1 ball. Bir odam faqat bir marta, birinchi havola hisoblanadi; o'zini taklif qilish, botlar, allaqachon a'zo bo'lganlar hisoblanmaydi; faqat konkurs muddati ichidagi qo'shilishlar.
- `/natija` — qatnashchining joriy soni. `/reyting` — faqat `config.json` dagi `admins` (Telegram user id) uchun top-10.
- Konkurs tugagach (`end`), bot har bir hisoblangan obunachini `getChatMember` bilan qayta tekshiradi — **faqat kanalda qolganlar sanaladi**. `min_to_qualify` dan kam ball to'plaganlar g'olib bo'lmaydi.
- Natija avval `natija_draft.md` ga yoziladi. G'olib kanalga **faqat** `tasdiqlandi.txt` fayli mavjud bo'lganda e'lon qilinadi (egasi tasdig'i).

## Fayllar
- `bot.py` — mantiq (faqat standart kutubxona, urllib). Token faqat `TELEGRAM_BOT_TOKEN` secret'dan.
- `config.json` — `start`, `end` (Toshkent vaqti, `YYYY-MM-DDTHH:MM`), `winners`, `min_to_qualify`, `admins`.
- `state.json` — workflow avtomatik yozadi: `offset`, qatnashchilar (id, ism, havola), qo'shilishlar (id → kim orqali). Telefon raqami yoki boshqa shaxsiy ma'lumot saqlanmaydi.
- `elon_draft.md` + `elon_draft.jpg` — qoidalar posti qoralamasi (queue/schedule'ga QO'YILMAGAN).
- `.github/workflows/konkurs.yml` — har 10 daqiqada ishlaydi, lekin `yoqilgan.txt` bo'lmasa hech narsa qilmaydi.

## Yoqish tartibi (Alfa/Joylovchi)
1. `config.json` ga `start`, `end`, `admins` ni yozish.
2. `telegram/konkurs/yoqilgan.txt` faylini yaratish (bot javob bera boshlaydi).
3. `elon_draft.md` ni sanalar bilan to'ldirib, `telegram/queue/` ga `_pin` nomi bilan qo'yish (e'lon kanalga chiqadi va qadaladi).
4. Tugagach natijani `natija_draft.md` da tekshirib, egasi rozi bo'lsa `tasdiqlandi.txt` yaratish → keyingi ishga tushishda g'olib e'lon qilinadi.

## Cheklovlar (ochiq aytamiz)
- Bot doimiy server emas: GitHub Actions har ~10 daqiqada ishga tushadi, shuning uchun botning javobi **10–15 daqiqagacha kechikishi** mumkin; GitHub cron ba'zan undan ham kechikadi.
- Telegram yangilanishlarni faqat **24 soat** saqlaydi — workflow muntazam ishlashi shart (to'xtab qolsa, o'sha paytdagi qo'shilishlar yo'qoladi).
- Konkurs davomida boshqa hech bir tizim shu bot bilan `getUpdates` yoki webhook ishlatmasligi kerak (aks holda yangilanishlar bo'linadi).
- Havola orqali emas, qidiruvdan kelganlar hech kimga hisoblanmaydi.
- Sovrinni bot emas, tashkilotchi (egasi) o'zi topshiradi.
