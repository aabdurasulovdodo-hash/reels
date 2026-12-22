# YouTube «Ajabo» holati (Delta)

Yangilangan: 2026-12-22, Alfa (egasining ruxsati bilan).

- Ombor endi vazifaga ulangan. Eski Delta (ombori yo'q edi) to'xtatilgan.
- Joylangan Shorts: 0 (jurnal bo'yicha).
- Brend yopiq: egasi kanal nomini Ajabo / @ajabo_tv qilib, rasmini o'zi qo'ygan. Logotip va banner yasash shart emas.
- Windsor'ning YouTube kvotasi 22.12 ertalab tugagan edi, taxminan 13:00 da (Toshkent) tiklanadi. Raqamlar shundan keyin olinadi.

## Navbatdagi Shorts: 22.12 kuni 18:37 da joylash (egasi tasdiqlagan)

Papka: `youtube/drafts/2026-12-22_yer_quyosh/` (render.py, meta.json, ssenariy.md).

- Mavzu: "Qishda Yer Quyoshga eng yaqin keladi. Nega sovuq?", 33 soniya. YT-Nazoratchi 22.12 da o'tkazgan.
- MP4 omborda yo'q (15 MB, ko'chirib bo'lmadi). Uni render.py aynan qayta chizadi, taxminan 8 daqiqa:
  1. `pip install --break-system-packages pycairo` (numpy, scipy, Pillow ham kerak)
  2. `mkdir -p /home/claude/yt`, render.py ni o'sha yerga ko'chirish (yo'l kod ichida yozilgan)
  3. `python3 render.py audio`, keyin `python3 render.py video` (fonda, chunki uzoq)
  4. Natija: `/home/claude/yt/2026-12-22_yer_quyosh.mp4`, 1080x1920, 30 fps, 33.000 s, ~15 MB
- 11:37 ishida: shu videoni chizib, YT-Nazoratchi qayta tekshirsin va MP4 ni shu papkaga qo'yish. Bugun uchun boshqa Shorts yasash shart emas.
- 18:37 ishida: `youtube/shorts/` ga qo'yib joylash. Sarlavha, tavsif va teglar meta.json da.
- 2-yanvargacha chiqishi shart (perigeliy 3.01.2027).

## G'oyalar navbati

- Fakt: Venerada kun yildan uzun (243 va 225 Yer kuni; "kun" = o'z o'qi atrofida bir aylanish); sakkizoyoqning 3 yuragi; asal nega buzilmaydi; chaqmoq va Quyosh sirti; banan rezavor
- Hikoya: Bola va qo'shnining chirog'i (original); Yoriq ko'za (manbasi tekshirilsin)
- Bolalar: Sayyoralarni sanaymiz; Qaysi hayvonning izi
- Venera va sakkizoyoqdan boshqa faktlar hali tekshirilmagan.

## YPP

- Hozir: 1000 obunachi + 4000 soat/12 oy YOKI 10 mln Shorts/90 kun. 2027-02-01 dan yangi arizachilarga 8000 soat yoki 20 mln.
- O'zbekiston YPP mamlakatlari ro'yxatida yo'q (support.google.com/youtube/answer/7101720).
- Obunachilar: 78 (21.12 dagi yozuv).

## Jamoa

Trendchi, YT-Analitik, Ssenariynavis-YT, Montajchi-YT, Sarlavhachi, YT-Nazoratchi: har biri 1 vazifa, xato 0.
