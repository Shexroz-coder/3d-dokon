# 3D Do'kon — Telegram mini app

Kanal/guruhdagi e'londan tugma orqali mini app ochiladi → mijoz buyurtma beradi (telefon, soni, rangi, lokatsiya) → bot adminga yuboradi → admin tugmalar orqali holatni o'zgartiradi, mijozga avtomatik xabar boradi. Ma'lumotlar Google Sheets'da.

## 1. Google Sheets

1. Yangi Google Sheet oching, birinchi varaq nomi **Products**. Birinchi qator (aynan shu nomlar):

| id | name | price | photo | colors | description | active |
|----|------|-------|-------|--------|-------------|--------|
| 1 | Telefon tagligi | 45000 | https://.../rasm.jpg | Qora, Oq, Qizil | PLA, 12 sm | 1 |

   - `photo` — to'liq rasm havolasi yoki `webapp/img/` papkasiga qo'ygan fayl nomi (masalan `stand.jpg`)
   - `colors` — vergul bilan; bo'sh qolsa rang tanlanmaydi
   - `active` — `1` ko'rinadi, `0` yashirin
2. **Orders** varag'i avtomatik yaratiladi.
3. Google Cloud Console → yangi loyiha → **Google Sheets API** ni yoqing → *Service Account* yarating → *Keys → JSON* yuklab oling.
4. Sheet'ni service account email'iga (`...@...iam.gserviceaccount.com`) **Editor** sifatida ulashing.
5. `SHEET_ID` — Sheet havolasidagi `/d/` va `/edit` orasidagi qism.

## 2. Telegram bot

1. @BotFather → `/newbot` → token oling (`BOT_TOKEN`).
2. @BotFather → `/newapp` → botni tanlang, **Web App URL** — server manzilingiz (`https://...`), **short name** — masalan `shop`. Shunda havola `https://t.me/BOT_USERNAME/shop` bo'ladi.
3. Admin ID'ni bilish uchun botga `/id` yozing (avval ishga tushiring).
4. Botni e'lon joylaydigan kanal/guruhga **admin** qiling.

## 3. Sozlamalar (environment variables)

```
BOT_TOKEN=...
BOT_USERNAME=sizning_botingiz
APP_SHORT_NAME=shop
ADMIN_IDS=123456789,987654321
SHEET_ID=...
GOOGLE_CREDS_JSON={...service account JSON bir qatorda...}
WEBAPP_URL=https://sizning-domen.example
```

## 4. Ishga tushirish

Lokal sinash:
```
pip install -r requirements.txt
export $(grep -v '^#' .env | xargs)   # yoki o'zgaruvchilarni qo'lda kiriting
uvicorn app.main:app --port 8000
```
Mini app HTTPS talab qiladi, lokalda sinash uchun `cloudflared tunnel --url http://localhost:8000` ishlating va chiqqan HTTPS manzilni `WEBAPP_URL` va BotFather'ga qo'ying.

Serverga (Docker): `docker build -t shop . && docker run --env-file .env -p 8000:8000 shop`

**Tekin hosting.** Render, Koyeb kabi tekin tariflar ko'pincha ma'lum vaqt so'rov bo'lmasa serverni "uxlatadi" va birinchi ochilish sekin bo'ladi. Buni oldini olish uchun `https://SIZNING-DOMEN/health` manzilini UptimeRobot (tekin) orqali har 5 daqiqada ping qildiring. Tarif shartlari o'zgarib turadi, tanlashdan oldin tekshiring.

## 5. E'lon joylash

Botga (admin akkauntdan):
```
/post 1 @kanal_nomi
```
Kanalga rasm + narx + "🛒 Buyurtma berish" tugmasi chiqadi, bosilganda mini app shu mahsulot ochilgan holda ochiladi.

## Buyurtma holatlari

Adminga kelgan xabarda tugmalar: ✅ Qabul qilish · 📦 Yuborildi · 🎉 Yetkazildi · ❌ Bekor. Bosilganda Sheet'dagi `status` yangilanadi va mijozga Telegram'da xabar boradi. Mijoz ismi bosilsa, u bilan to'g'ridan-to'g'ri chat ochiladi.

## Eslatma

- Bot hozir polling rejimida ishlaydi — faqat **bitta nusxa** ishlashi kerak.
- Lokatsiya tugmasi Telegram 8.0+ da mini app ichida ishlaydi, eski versiyada brauzer lokatsiyasi yoki qo'lda manzil yoziladi.
- Mijozlar ro'yxati Orders varag'ida (user_id, username bilan) saqlanadi.
