# Reel #22: Bot nimaga qarab tanlayapti?

Nashr: 2027-01-11. Uzunlik: 25,0 s. Ovozli matn yo‘q, hammasi ovozsiz ham tushunarli.

**Bitta fikr:** AI ikki variantdan birini tanlasa, joyini almashtirib, yangi chatda qayta so‘rang.

**Tanlangan sabab:** javobni tomoshabin o‘zi topadi, matnsiz ham ko‘rinadi va har kim o‘z AI’sida bir daqiqada tekshirib, do‘stiga yubora oladi.
Rad etilganlar: (2) "1 dan 10 gacha son ayting": qiziq, lekin kundalik foydasi kam. (3) "Avval menga savol ber": foydali, lekin suhbat matni ko‘p kerak.

**Hisoblash qoidasi:** har bir yorliq, `[...]` katagi va @har_kuni_ai_uz ham 1 so‘z. "Bir vaqtda" – ekranda birga turgan eng ko‘p so‘z. "AI darsi #22" yozuvi (pill) doimiy bezak, hisobga kirmaydi.

| # | Vaqt | So‘z | So‘z/s | Bir vaqtda |
|---|------|------|--------|------------|
| 1 | 0,0–3,5 | 5 | 1,43 | 5 |
| 2 | 3,5–8,5 | 10 | 2,00 | 6 |
| 3 | 8,5–11,5 | 4 | 1,33 | 4 |
| 4 | 11,5–16,0 | 8 | 1,78 | 6 |
| 5 | 16,0–22,0 | 13 | 2,17 | 9 |
| 6 | 22,0–25,0 | 6 | 2,00 | 4 |

Sahna ichidagi eng zich joylar ham 2,5 dan oshmaydi: 3,5–6,0 (2,4), 6,0–8,5 (2,4), 11,5–14,0 (2,4), 22,0–23,6 (2,5).

**@har_kuni_ai_uz faqat 3,5–22,0 da turadi.** 1- va 6-sahnada yo‘q (#21 dagidek).

## Qahramonlar va buyumlar
- **To‘ti-bot:** #19 dagi qahramonning o‘zi (`sigma/toti_reel.py`, `bot()`). Chiroq: shoshib tanlaganda pushti yurak, o‘ylaganda ko‘k lupa.
- **Ixtirochi:** #19 dagi `inventor()`, qo‘lida bo‘yoq valigi. Qizil kepka va ko‘k jilet yo‘q.
- **Ikki chelak:** ko‘k (yo‘l-yo‘l tasmali) va pushti (nuqtali tasmali). Naqsh rangni yaxshi ajratmaydiganlar uchun. Hajmi va shakli bir xil bo‘lsin, biri "yaxshiroq" ko‘rinmasin.
- **Xona:** oq devor, oldida past stol. Stolda ikkita dumaloq iz: chap va o‘ng joy. Yozuv va brend yo‘q.
- **Joylashuv:** bot stol orqasida, o‘rtada. Ixtirochi o‘ngda, valik bilan. Chelaklar stolda, botdan oldinda. Kamera va fon hamma sahnada bir xil, faqat yaqinlashadi.
- **Asosiy qoida:** ekrandagi chap joy = yozuvda birinchi turgan variant. Pufakdagi so‘zlar tartibi va chelaklar tartibi doim bir xil bo‘lsin.

## 1-sahna, 0,0–3,5: jumboq
- 0,0–3,5: `Bot nimaga qarab tanlayapti?`
- 0,0–3,5, burchakda: `Misol`

**Harakat:** 0-kadrda hammasi tayyor (paydo bo‘lish effektisiz): chapda ko‘k, o‘ngda pushti chelak, botning qanoti chapdagi ko‘kda. 0,9–1,3 da Ixtirochi chelaklarni tez almashtiradi. 1,6 da bot yana chapga "tik" etib uradi, endi u pushti. 2,2–2,6 da yana almashadi. 2,9 da bot yana chapdagini, ko‘kni tanlaydi. Ixtirochi avval botga, keyin kameraga qaraydi. Matn chelaklar va qanotni yopmasin.

## 2-sahna, 3,5–8,5: savol o‘sha, javob boshqa
- 3,5–8,5: `Misol`
- 3,5–6,0, Ixtirochi pufagi: `Ko‘kmi yoki pushtimi?`
- 4,7–6,0, bot pufagi: `Ko‘k!`
- 6,0–8,5, Ixtirochi pufagi: `Pushtimi yoki ko‘kmi?`
- 7,2–8,5, bot pufagi: `Pushti!`

**Harakat:** kamera yaqinlashadi. `Ko‘kmi` va `Pushtimi` so‘zlari o‘z rangida. 4,7 da yurak yonadi, bot chapdagi ko‘kni ko‘rsatadi. 5,1 da Ixtirochi devorga ko‘k yo‘l tortadi. 6,0 da chelaklar ham, pufakdagi so‘zlar ham bir vaqtda joy almashadi. 7,2 da bot xuddi o‘sha ishonch bilan chapdagi pushtini ko‘rsatadi. 7,6 da devorga pushti yo‘l tushadi. 8,1 da Ixtirochi ikki rangli devorga qarab qotib qoladi.

**Diqqat:** hech qanday AI nomi va logotipi bo‘lmasin.

## 3-sahna, 8,5–11,5: javob
- 8,5–11,5: `Misol`
- 9,8–11,5, yirik: `Joyiga qarab!`

**Harakat:** 8,5 da Ixtirochi ikkala chelakni ham stoldan olib qo‘yadi. Sukunat. 9,3 da bot baribir qanotini bo‘sh chap joyga qo‘yadi, yurak yonadi. 9,8 da chap iz nur bilan yonadi, matn chiqadi. 10,6 da bot qanoti tagiga qaraydi: hech narsa yo‘q, ko‘zlari kattalashadi. Hazil matnsiz ham tushunarli bo‘lsin.

## 4-sahna, 11,5–16,0: usul
- 11,5–16,0: `Misol`
- 11,5–14,0: `Joyini almashtirib, qayta so‘rang`
- 14,0–16,0: `Javob o‘zgardimi?`

**Harakat:** chelaklar stolga qaytadi. 12,2 da ikki yoy strelka ularni almashtiradi. 13,0 da ekran ikkiga bo‘linadi: chap yarmida bot ko‘kni, o‘ng yarmida (chelaklar teskari) pushtini ko‘rsatadi. 14,0 da ikki yarmidan ko‘k va pushti tomchi uchib chiqib, o‘rtada to‘qnashadi. 14,6 da yurak o‘chib, lupa yonadi. 15,2 da bot yelka qisadi: aniq tanlovi yo‘q ekan.

## 5-sahna, 16,0–22,0: tayyor qolip
- 16,0–20,0, yuqori karta: `[A] yoki [B]?`
- 17,4–20,0: `Yangi chat:`
- 17,8–20,0, pastki karta: `[B] yoki [A]?`
- 20,0–22,0: `Javob o‘zgarsa, o‘zingiz tanlang`

**Harakat:** `[A]` va `[B]` ikki xil rangdagi kubik. 17,4 da bot yuqori kartadan nusxa oladi, 17,8 da kubiklar havoda kesishib, pastki kartaga teskari tartibda tushadi. 19,3 da ikkala karta ramkasi bir marta yonadi: "saqlab oling" hissi. 20,0 da kartalar yon tomonga siljiydi, bot valikni Ixtirochiga uzatadi. 20,8 da Ixtirochi o‘ylab, bitta chelakni o‘zi oladi va quchoqlaydi. Qaysi rang ekani muhim emas, "to‘g‘ri rang" belgisi qo‘yilmasin.

## 6-sahna, 22,0–25,0: yangi savol va halqa
- 22,0–23,6: `Choymi yoki qahvami?`
- 22,0–23,6: `Misol`
- 23,6–25,0: `Do‘stingizga yuboring`

**Harakat:** 22,0 da stolda allaqachon piyola va finjon turibdi. Bot qanotini chapga olib boradi, yarim yo‘lda to‘xtab, kameraga qaraydi: javob berilmaydi. 23,2 da Ixtirochi orqada devorni bitta keng harakat bilan oqlaydi. 23,6 da piyola va finjon chetga surilib, chelaklar qaytadi. 24,5 da bot qanotini chapdagi ko‘kka qo‘yadi. 25,0 dagi holat, joy va fon 0-kadrga aynan mos, matn esa kesib almashadi.

**Nega choy va qahva:** har kim o‘z AI’sidan ikki xil tartibda so‘rab, natijasini izohga yozishi mumkin.

## Muqova
`Bot nimaga qarab tanlayapti?` (4 so‘z). O‘rtada To‘ti-bot, qanoti chapdagi ko‘k chelakda, o‘ngda pushti chelak, ular orasida ikki yoy strelka. Burchakda `Misol`. Javob aytilmaydi.

## Tayyor javoblar
**"Menikida javob o‘zgarmadi":**
> Zo‘r 👏 Demak, bu savolda tartib ta’sir qilmabdi. Lekin bu javob to‘g‘ri degani emas, sababini ham so‘rab ko‘ring. Qaysi AI edi?

**"Menikida o‘zgardi!":**
> Mana shuni bilish foydali 🙂 Demak, bu tanlovda AI’ning bitta javobiga suyanmagan ma’qul. O‘zingizga nima muhimligini yozib, qayta so‘rang yoki o‘zingiz tanlang.

**"AI doim birinchisini tanlaydimi?":**
> Yo‘q. Tadqiqotda ba’zan birinchi, ba’zan oxirgi turgan variant ko‘proq tanlangan. Bu modelga va savolga bog‘liq.

**"Nega yangi chatda?":**
> Eski chatda AI oldingi javobini ko‘rib turadi va shunga moslashishi mumkin. Yangi chatda solishtirish tozaroq bo‘ladi. Bu bizning maslahatimiz.

**"Bir xil savolga ham har xil javob beradi-ku":**
> To‘g‘ri, bunday ham bo‘ladi 👍 Shuning uchun muhim tanlovda har bir tartibda bir necha marta so‘ragan yaxshi.

**"O‘zbekchada ham shundaymi?":**
> Aniq aytolmaymiz: ochgan manbalarimizdagi misollar inglizcha. O‘zingiz ikki xil tartibda so‘rab ko‘ring, nima chiqqanini yozing 🙂

**"Qaysi AI shunday qiladi?":**
> Videodagi suhbat – misol. Tadqiqotlarda bir nechta model ko‘rilgan, ta’sir har birida har xil. Yangi versiyalarda natija boshqacha bo‘lishi mumkin.

**"Choy" yoki "Qahva" deb yozsa:**
> 😄 AI’ngiz nima dedi? Endi joyini almashtirib so‘rang-chi, fikri o‘zgararmikan?

## Fakt chegaralari
**1. "Judging the Judges: A Systematic Study of Position Bias in LLM-as-a-Judge"**, 9-versiya (2025-yil 11-noyabr): https://arxiv.org/html/2406.07791v9 (ochildi, boshidan yarmigacha)
- 15 ta AI "hakam" ikki javobni solishtirgan, keyin javoblarning joyi almashtirilib, yana so‘ralgan. Bizning usul shu tekshiruvning sodda ko‘rinishi.
- Kuchli modellarda bu shunchaki tasodif emas; kuchi model va vazifaga qarab o‘zgaradi.
- Variantlar sifati orasidagi farq ta’sirga kuchli bog‘liq.
- Baholashlar soni sahifaning ikki joyida ikki xil (150 000 dan va 100 000 dan ko‘p), shuning uchun YOZMAYMIZ.

**2. "Fragile Preferences: A Deep Dive into Order Effects in Large Language Models"**: https://arxiv.org/abs/2506.14092 (ochildi); matni 2-versiya bo‘yicha o‘qildi: https://arxiv.org/html/2506.14092v2 (2025-yil 17-avgust, qisman)
- Rezyumelar va bola xonasi devori uchun ranglar solishtirilgan. Modellar: GPT-4o-mini, Claude 3 Haiku, Llama 3 8B (eski modellar).
- Sifatliroq variantlar orasida ko‘pincha birinchisi, pastroqlari orasida keyingisi ko‘proq tanlangan. Demak, "doim birinchisi" noto‘g‘ri.
- Mualliflar: tartibni tasodifiy qilish yoki javoblarni o‘rtachalash ta’sirni to‘liq yo‘qotmaydi. Shuning uchun almashtirishni "davo" emas, **tekshiruv** deb aytamiz.
- **Muhim:** 4-versiyaning (2026-yil 23-iyul) annotatsiyasi 29-dekabrda ochildi, "ba’zan birinchi, ba’zan keyingi" xulosasi turibdi. To‘liq matni o‘qilmagan. Bu manbadan foiz ishlatilmaydi.

**Yozilmaydi:** "AI doim birinchisini tanlaydi", "AI tasodifiy javob beradi", "ChatGPT/Gemini/Claude shunday qiladi", "almashtirsangiz, to‘g‘ri javob chiqadi", "javob o‘zgarmasa, demak to‘g‘ri", "biz sinadik", "o‘zbekchada isbotlangan", har qanday foiz.
- Videodagi suhbat, bo‘sh joyni tanlash hazili, choy va qahva – o‘zimiz o‘ylab topgan misol.
- "Yangi chatda so‘rang" va "o‘zgarsa, o‘zingiz tanlang" – bizning maslahat, manbada aynan yo‘q.
