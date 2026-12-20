# 3D Do'kon — Telegram mini app

Kanal/guruhdagi e'londan tugma orqali mini app ochiladi → mijoz buyurtma beradi (telefon, soni, rangi, lokatsiya) → bot adminga yuboradi → admin holatni o'zgartiradi, mijozga avtomatik xabar boradi.

**Ikki rejim, bitta havola:**
- **Mijoz** — chiroyli katalog, ko'p rasmli galereya, katta narx, qisqa ma'lumot, buyurtma, aloqa (telefon + Telegram).
- **Admin** (`ADMIN_IDS` dagilar) — o'sha mini appning o'zida: mahsulot qo'shish/tahrirlash/yashirish/o'chirish, bir mahsulotga 8 tagacha rasm yuklash, buyurtmalar ro'yxati va holatini o'zgartirish.

Mahsulotlar va buyurtmalar Google Sheets'da saqlanadi (qo'lda ham tahrirlash mumkin), rasmlar Telegram'da saqlanadi (bepul, serverga bog'liq emas).

## 1. Google Sheets

1. Yangi Google Sheet oching, birinchi varaq nomi **Products**, birinchi qator (aynan shu nomlar):

| id | name | price | photo | colors | description | active |
|----|------|-------|-------|--------|-------------|--------|

   Mahsulotlarni endi mini app ichidan qo'shasiz, Sheet'ga qo'lda yozish shart emas. (`photo` — vergul bilan rasmlar, `active` — 1 ko'rinadi, 0 yashirin.)
2. **Orders** varag'i avtomatik yaratiladi.
3. Google Cloud Console → yangi loyiha → **Google Sheets API** ni yoqing → *Service Account* → *Keys → JSON* yuklab oling.
4. Sheet'ni service account emailiga (`...@...iam.gserviceaccount.com`) **Editor** qilib ulashing.
5. `SHEET_ID` — Sheet havolasidagi `/d/` va `/edit` orasidagi qism.

## 2. Telegram bot

1. @BotFather → `/newbot` → token (`BOT_TOKEN`).
2. Botni ishga tushirib `/id` yozing — o'zingizning ID'ingiz (`ADMIN_IDS`).
3. **Muhim:** admin botga bir marta `/start` bosgan bo'lishi kerak, aks holda rasm yuklanmaydi (rasmlar shu chatga saqlanadi). Xohlasangiz alohida yopiq kanal yarating, botni u yerda admin qiling va kanal ID'sini `STORAGE_CHAT_ID` ga yozing.
4. @BotFather → `/newapp` → botni tanlang, **Web App URL** = server manzili (`https://...`), **short name** = `shop`.
5. Botni e'lon joylaydigan kanal/guruhga **admin** qiling.

## 3. Sozlamalar (environment variables)

```
BOT_TOKEN=...
BOT_USERNAME=sizning_botingiz
APP_SHORT_NAME=shop
ADMIN_IDS=123456789,987654321
SHEET_ID=...
GOOGLE_CREDS_JSON={...service account JSON bir qatorda...}
WEBAPP_URL=https://sizning-domen.example
STORE_NAME=3D Do'kon
CONTACT_PHONE=+998901234567
CONTACT_TG=@admin_username
```

`CONTACT_PHONE` va `CONTACT_TG` mijozga "Bog'lanish" kartasida ko'rinadi (telefonga bosilsa qo'ng'iroq, Telegram'ga bosilsa chat ochiladi). `CONTACT_TG` bo'sh qolsa botning o'zi ko'rsatiladi.

## 4. Ishga tushirish

Lokal sinash:
```
pip install -r requirements.txt
export $(grep -v '^#' .env | xargs)
uvicorn app.main:app --port 8000
```
Mini app HTTPS talab qiladi, lokalda `cloudflared tunnel --url http://localhost:8000` ishlating va chiqqan HTTPS manzilni `WEBAPP_URL` va BotFather'ga qo'ying.

Serverga (Docker): `docker build -t shop . && docker run --env-file .env -p 8000:8000 shop`

**Tekin hosting.** Render, Koyeb kabi tekin tariflar so'rov bo'lmasa serverni "uxlatadi", birinchi ochilish sekin bo'ladi. Buni oldini olish uchun `https://SIZNING-DOMEN/health` manzilini UptimeRobot (tekin) orqali har 5 daqiqada ping qildiring. Tekin tariflarda disk doimiy emas, shuning uchun rasmlar serverda emas, Telegram'da saqlanadi. Tarif shartlari o'zgarib turadi, tanlashdan oldin tekshiring.

## 5. Kundalik ishlatish

**Mahsulot qo'shish.** Botdagi "🛍 Do'konni ochish" tugmasi orqali mini appni oching (admin bo'lsangiz yuqorida "ADMIN" belgisi va pastda "Do'kon / Buyurtmalar" paneli ko'rinadi) → **+ Mahsulot** → rasmlarni tanlang (bir nechta bo'ladi, birinchisi asosiy), nomi, narxi, qisqa ma'lumot, ranglarni kiriting → Saqlash.

**Tahrirlash.** Kartadagi ✎ tugmasi. U yerdan mahsulotni yashirish (do'konda ko'rinmaydi) yoki o'chirish mumkin.

**E'lon joylash.** Botga (admin akkauntdan):
```
/post 1 @kanal_nomi
```
Kanalga rasm + narx + "🛒 Buyurtma berish" tugmasi chiqadi, bosilganda mini app shu mahsulot ochilgan holda ochiladi. Mahsulot raqami (`1`) Sheet'dagi `id` ustunida.

**Buyurtmalar.** Yangi buyurtma kelganda botdan xabar (lokatsiya bilan) keladi. Mini app ichidagi "Buyurtmalar" bo'limida ham ro'yxat bor: ✅ Qabul qilish · 📦 Yuborildi · 🎉 Yetkazildi · ❌ Bekor. Bosilganda Sheet'dagi `status` yangilanadi va mijozga Telegram'da xabar boradi. Mijoz telefoni, Telegram havolasi va xarita havolasi shu yerda.

## 6. Yangiliklar (v4)

- **Bitta tugma bilan til (UZ/RU) va tun/kun rejimi** — tanlov eslab qolinadi. Mahsulotlarga ruscha nom/tavsif ixtiyoriy kiritiladi.
- **Aksiyalar** (Boshqaruv → Aksiyalar): foizli chegirma (sana oralig'i bilan), "kamida N dona olsangiz -X%", va **bonus** ("N dona olsangiz bitta kichik mahsulot sovg'a"). Chegirmalar qo'shilmaydi, eng yaxshisi qo'llanadi.
- **Tayyor setlar** (Boshqaruv → Setlar): bir nechta mahsulot qat'iy narxda; mijoz qancha tejashi ko'rsatiladi.
- **Ombor** (Boshqaruv → Ombor): tayyor mahsulot soni. Tayyor bo'lmasa ham buyurtma qilish mumkin — "buyurtma bo'yicha tayyorlanadi" (`PREORDER_DAYS` kun yoki mahsulotdagi `lead_days`).
- **Hisobot**: bugun/hafta/oy savdo, kunlik–haftalik–oylik grafik, eng ko'p sotilganlar, ombor qiymati. Savdo = status "Yetkazildi".
- **Tarix**: "Yetkazildi" va "Bekor qilindi" buyurtmalar Tarix bo'limiga o'tadi. Bekor qilinsa ombor qaytariladi.
- Buyurtma holatlari: Yangi → Qabul qilindi → Tayyorlanmoqda → Yuborildi → Yetkazildi.
- `/post ID @kanal ru` — ruscha e'lon.

**Sheet o'zgarishlari (avtomatik).** `Products`ga `stock`, `lead_days`, `color_photos` ustunlari qo'shiladi; yangi `Promos` va `Sets` varaqlari yaratiladi; `Orders` ga `til, lines, chegirma, bonus, yopilgan` ustunlari qo'shiladi (eski buyurtmalar saqlanadi). Qo'lda hech narsa qilish shart emas.

**Yangi sozlamalar:** `PREORDER_DAYS` (standart 3), `LOW_STOCK` (standart 3).

## 7. Ommaviy import (Excel + rasmlar)

Boshqaruv → **Import (Excel)**: «Namuna (Excel)» tugmasi bilan `shablon.xlsx` ni yuklab oling, har bir mahsulot — bitta qator (nom_uz, nom_ru, narx, kategoriya, tavsif, ranglar, rasmlar, rang_rasmlari, ombor, tayyorlash_kun, faol). Excel va rasmlarni **bitta ZIP** qilib yuboring. Xato bo'lsa qator raqami bilan ko'rsatiladi va hech narsa kiritilmaydi. Nomi bir xil mahsulot yangilanadi, bo'sh katak mavjud ma'lumotni o'zgartirmaydi, yo'q kategoriya avtomatik yaratiladi. Yangi kutubxona: `openpyxl` (requirements.txt da).

## Eslatma

- Bot polling rejimida ishlaydi — faqat **bitta nusxa** ishlashi kerak.
- Lokatsiya tugmasi Telegram 8.0+ da ishlaydi, eski versiyada brauzer lokatsiyasi yoki qo'lda manzil.
- Admin huquqi faqat server tomonida `ADMIN_IDS` bo'yicha tekshiriladi, boshqalar admin amallarini bajara olmaydi.
- Buyurtma vaqti Toshkent vaqtida yoziladi.
