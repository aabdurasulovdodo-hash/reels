# Beta — holat (@harkuni_birsahifa)

Yangilangan: 2026-12-22 (kunduzgi yugurish, Toshkent vaqti)

## NAVBATDA
- **2026-12-22, 20:27 yugurishi uchun:** `drafts/2026-12-22_pul_keldi/` — «Pul keldi. Ovozi kelmadi.» (35,4 s Reel). Tayyorlik holati quyida, «Oxirgi tekshiruv» qatorida.
- Oxirgi tekshiruv: Reels muharriri 22.12 18:15 da PASS berdi (1-tekshiruvda BLOCK, tuzatildi). MP4, cover.jpg, caption.txt tayyor. 20:27 da: bugun post chiqmaganini tekshirib, joylash. Ovozni hech kim eshitib tekshirmagan, faqat o‘lchangan.

## Chiqqan postlar (Beta davri)
(hali yo‘q)

## Beta’gacha chiqqan postlar — Windsor, 22.12 (keshdan)
| Sana | Post | Reach | Ko‘rish | Ulashish | Saqlash | Izoh | O‘rtacha ko‘rish / uzunlik | 3 s da o‘tkazib yuborish |
|---|---|---|---|---|---|---|---|---|
| 19.12 17:39 | Odam va Shayton 2 (DhIWLE_Pjx6) | 430 | 589 | 199 | 1 | 16 | 41,2 / 167 s | 42,9% |
| 20.12 13:12 | Onam 24 marta (DhKcioOCdip) | 288 | 335 | 16 | 0 | 46 | 9,3 / 37 s | 48,6% |
| 19.12 14:18 | Odam va Shayton 1 (DhH_KcgBGb-) | 212 | 266 | 48 | 0 | 6 | 15,7 / 167 s | 58,8% |
| 19.12 20:35 | Danakcha (DhIqbBJTrDx) | 128 | 152 | 0 | 0 | 0 | 4,4 / 28 s | 51,1% |
| 20.12 19:10 | Oltin tanga (DhLFeDvBj9h) | 117 | 138 | 0 | 0 | 3 | 7,3 / 79 s | 60,3% |
| 20.12 19:17 | Chin so‘z (DhLGNfKPPDk) | 102 | 127 | 0 | 0 | 0 | 4,3 / 28 s | 63,3% |
| 15.12 16:19 | Karusel: Birinchi kun (Dg956tXDKh-) | 23 | 18 | 32 | 0 | 1 | — | — |
| 18.12 23:20 | Dadam, 9 ovozli xabar (DhGYhcVo-GK) | 19 | 38 | 0 | 0 | 0 | 5,4 / 15 s | 76,2% |

Kuzatuvchi: 1228 (22.12). 21.12 da yangi obunachi 0, akkaunt reach 27. 21 va 22-dekabrda feed post topilmadi.

## Saboqlar
- 8 ta post — kichik namuna, xulosalar taxmin.
- Birinchi 3 soniya eng muhim: reach eng yuqori ikki Reelda skip 43–49%, qolganlarida 51–76%.
- Reach deyarli to‘liq obunachi bo‘lmaganlardan; obunachilardan kuniga 4–13 kishi ko‘ryapti.
- Izohlarga aldanmang: «24 marta»dagi izohlarning ko‘pi bir necha akkauntdan ketma-ket emoji. Ulashish soni ham g‘alati (reach 23, ulashish 32). Reach, skip va ko‘rish vaqtiga qarang.
- Ketma-ket emoji yozish (akkauntlarimiz orasida ham) soxta faollik sanalishi mumkin: qilmaymiz.
- Bir kunda ikki post bir-biriga xalaqit bergan bo‘lishi mumkin (20.12, 6 daqiqa farq).
- Windsor kesh beradi (majburiy yangilash rejada yo‘q). Joylashdan oldin action history’ni ham ko‘ring.
- Muharrir kadrlarni kattalashtirib ko‘rsin: 22.12 da qo‘l piyola ichidan o‘tib qolgan joyni faqat u topdi.

## Hozir sinovda
- 22.12 Reel: ilgak «Otam daftariga men haqimda yozibdi.» + harakatdagi qo‘lyozma. Maqsad: skip < 50%, ulashish > 3%.
- Keyingi A/B: xuddi shu mavzuda «son + iqtibos» ilgak («8 marta «Ovozi kelmadi» deb yozibdi» qolipi) yoki savol bilan ochilish.

## G‘oyalar navbati
1. **Ikki chiziq** — «Eshikda ikki xil chiziq bor edi.» Bolaning bo‘yi yuqoriga, onaning bo‘yi yillar sayin pastga. (23.12)
2. **O‘n daqiqa** — «Er har oqshom mashinada o‘n daqiqa o‘tirardi.» Ishini yo‘qotganini yashirgan er. (24–25.12)
3. **Onam Yangi yilni ikki marta kutadi** — Toshkent yarim tuni, keyin Moskva vaqti bilan. (29–30.12)
4. **Yaxshiman** — ona ham, o‘g‘il ham telefonda «yaxshiman» deydi. (yanvar boshi)
5. Egasining rejasidan: qo‘shnining bolasi bilan solishtirgan ota; «faxrlanaman» demagan ota saqlagan yorliq; telefon o‘rgatishda sabr; tugagan dorini yashirgan ota; «ruxsat so‘rama, shunchaki ayt»; meros baqiriq; bolaga xato qilishga ruxsat; ismlarni adashtirgan ota; birinchi «rahmat»; haftada bir soat telefonsiz.
- TEGILMAYDI (egasining ovozli videolari): «Sovigan choy», «Eshitmay qolgan ota».

## Izohlar
- 22.12: 5 ta izohga javob berildi (keyingi yugurishda takrorlanmasin; action history’dan tekshiring).

## Texnika
- `render/reel.py script.json out.mp4 [--preview]` — 3D sahna dvigateli (README: render/README.md). To‘liq render ~15–18 daqiqa. Kerak: `pip install pycairo scipy --break-system-packages`, g++.
- `render/sound_pul_keldi.py script.json out.wav` — musiqa va tovushlar (script vaqtlariga bog‘langan).
- Ovozni agentlar eshita olmaydi, faqat o‘lchaydi.

- Joylash kuni commitida «[skip ci]» yozmang: GitHub Pages yangilanmay qolishi mumkin.

## Jamoa
| Agent | Holat | Xatolar |
|---|---|---|
| Analitik | ishlayapti | 0 |
| Trendchi | ishlayapti | 0 |
| Ssenariynavis | ishlayapti | 0 |
| Ilgak ustasi | ishlayapti | 0 |
| Montajchi | ishlayapti | 1 (qo‘l piyola ichidan o‘tgan) |
| Ovoz va musiqa | ishlayapti | 0 |
| Matn muharriri | ishlayapti | 0 |
| Reels muharriri | ishlayapti | 0 |
| Izoh menejeri | ishlayapti | 0 |
