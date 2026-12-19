# Telegram navbati

- `telegram/queue/` papkasiga yangi `.md` fayl qo'shilib `main` ga push qilinsa, GitHub Actions uni @harkuni_birsahifa kanaliga yuboradi.
- Fayl nomi: `YYYY-MM-DD_NN_nomi.md`. Nomida `_pin` bo'lsa, post kanal tepasiga qadaladi.
- Matn: `**qalin**` va `# sarlavha` qalin bo'ladi, qatorlar saqlanadi.
- Bot kaliti faqat repo secret'ida: `TELEGRAM_BOT_TOKEN`. Bot kanalda «Публикация сообщений» huquqi bilan admin bo'lishi shart.
- Qo'lda qayta yuborish: Actions → Telegram post → Run workflow → `file` ga fayl yo'li.
