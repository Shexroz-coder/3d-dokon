import asyncio
import html

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo,
)

from . import config, pricing, sheets

bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

STATUSES = {
    "acc": "Qabul qilindi",
    "prep": "Tayyorlanmoqda",
    "ship": "Yuborildi",
    "done": "Yetkazildi",
    "cancel": "Bekor qilindi",
}
CUSTOMER_MSG = {  # til -> holat -> matn
    "uz": {
        "Qabul qilindi": "✅ Buyurtmangiz #{id} qabul qilindi. Tez orada siz bilan bog'lanamiz.",
        "Tayyorlanmoqda": "🛠 Buyurtmangiz #{id} tayyorlanmoqda. Tayyor bo'lgach yuboramiz.",
        "Yuborildi": "📦 Buyurtmangiz #{id} yuborildi. Pochta xizmati siz bilan bog'lanadi.",
        "Yetkazildi": "🎉 Buyurtmangiz #{id} yetkazildi. Xaridingiz uchun rahmat!",
        "Bekor qilindi": "❌ Buyurtmangiz #{id} bekor qilindi. Savollar bo'lsa yozing.",
    },
    "ru": {
        "Qabul qilindi": "✅ Ваш заказ №{id} принят. Мы скоро свяжемся с вами.",
        "Tayyorlanmoqda": "🛠 Ваш заказ №{id} готовится. Отправим, как только будет готов.",
        "Yuborildi": "📦 Ваш заказ №{id} отправлен. Служба доставки свяжется с вами.",
        "Yetkazildi": "🎉 Ваш заказ №{id} доставлен. Спасибо за покупку!",
        "Bekor qilindi": "❌ Ваш заказ №{id} отменён. Если есть вопросы — напишите нам.",
    },
}


def e(x) -> str:
    return html.escape(str(x))


def money(n) -> str:
    return f"{int(n):,}".replace(",", " ")


def order_text(o: dict, status: str = "Yangi") -> str:
    uname = f"@{e(o['username'])}" if o.get("username") else "—"
    addr = e(o["address"]) if o.get("address") else "—"
    comment = e(o["comment"]) if o.get("comment") else "—"
    lines = o.get("lines") or []
    rows = []
    for l in lines:
        ready, qty = int(l.get("ready") or 0), int(l.get("qty") or 0)
        name = e(l.get("name", ""))
        col = f" ({e(l['color'])})" if l.get("color") else ""
        if l.get("k") == "b":
            rows.append(f"🎁 {name}{col} ×{qty} — sovg'a")
            continue
        mark = "✅" if ready >= qty else f"⏳ {ready}/{qty} tayyor"
        pct = f" <i>(-{l['pct']}%)</i>" if l.get("pct") and l.get("k") == "p" else ""
        kind = "🧩 " if l.get("k") == "s" else "📦 "
        rows.append(f"{kind}{name}{col} ×{qty} — {money(l.get('total', 0))}{pct}  {mark}")
        for part in l.get("parts") or []:
            rows.append(f"    · {e(part['name'])} ×{part['qty']}")
    preorder = any(int(l.get("ready") or 0) < int(l.get("qty") or 0) for l in lines)
    text = f"🆕 <b>Buyurtma #{o['id']}</b>  [{e(status)}]\n\n" + "\n".join(rows)
    if o.get("discount"):
        text += f"\n💸 Chegirma: -{money(o['discount'])} so'm"
    text += f"\n💰 <b>Jami: {money(o['total'])} so'm</b>"
    if preorder:
        text += "\n⏳ <b>Buyurtma bo'yicha tayyorlanadi</b>" + (f" (~{o['lead_days']} kun)" if o.get("lead_days") else "")
    text += (
        f"\n\n👤 <a href=\"tg://user?id={o['user_id']}\">{e(o['name'])}</a> ({uname})\n"
        f"📞 {e(o['phone'])}\n"
        f"📍 Manzil: {addr}\n"
        f"💬 Izoh: {comment}"
    )
    if o.get("low"):
        text += "\n\n⚠️ <b>Omborda kam qoldi:</b> " + ", ".join(f"{e(x['name'])} ({x['stock']})" for x in o["low"])
    return text


def admin_kb(order_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardButton
    return InlineKeyboardMarkup(inline_keyboard=[
        [b(text="✅ Qabul qilish", callback_data=f"o:{order_id}:acc"),
         b(text="🛠 Tayyorlanmoqda", callback_data=f"o:{order_id}:prep")],
        [b(text="📦 Yuborildi", callback_data=f"o:{order_id}:ship"),
         b(text="🎉 Yetkazildi", callback_data=f"o:{order_id}:done")],
        [b(text="❌ Bekor", callback_data=f"o:{order_id}:cancel")],
    ])


async def notify_admins(o: dict):
    for admin in config.ADMIN_IDS:
        try:
            await bot.send_message(admin, order_text(o), reply_markup=admin_kb(o["id"]))
            if o.get("lat") not in (None, "") and o.get("lon") not in (None, ""):
                await bot.send_location(admin, float(o["lat"]), float(o["lon"]))
        except Exception as ex:  # admin botni bloklagan bo'lishi mumkin
            print("admin notify error:", admin, ex)


@dp.message(Command("start"))
async def start(m: Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🛍 Do'konni ochish", web_app=WebAppInfo(url=config.WEBAPP_URL + "/"))
    ]])
    ru = (m.from_user.language_code or "").startswith("ru")
    if ru:
        kb.inline_keyboard[0][0].text = "🛍 Открыть магазин"
        text = f"Здравствуйте, {e(m.from_user.first_name)}! 👋\nДобро пожаловать в магазин изделий, напечатанных на 3D-принтере."
    else:
        text = f"Salom, {e(m.from_user.first_name)}! 👋\n3D printerda tayyorlangan mahsulotlar do'koniga xush kelibsiz."
    await m.answer(text, reply_markup=kb)


@dp.callback_query(F.data.startswith("o:"))
async def order_action(c: CallbackQuery):
    if c.from_user.id not in config.ADMIN_IDS:
        return await c.answer("Ruxsat yo'q", show_alert=True)
    _, oid, act = c.data.split(":")
    status = STATUSES[act]
    row = await asyncio.to_thread(sheets.set_status, int(oid), status)
    if not row:
        return await c.answer("Buyurtma topilmadi", show_alert=True)
    lines = row["lines"] or [{"k": "p", "name": row["mahsulot"], "qty": int(row["soni"] or 1), "color": row["rang"],
                              "total": int(row["jami"] or 0), "ready": int(row["soni"] or 1)}]
    o = {
        "id": int(oid), "lines": lines, "total": int(row["jami"] or 0), "discount": int(row["chegirma"] or 0),
        "user_id": int(row["user_id"]), "name": row["ism"], "username": row["username"],
        "phone": row["telefon"], "address": row["manzil"], "comment": row["izoh"],
    }
    try:
        await c.message.edit_text(order_text(o, status), reply_markup=admin_kb(int(oid)))
    except Exception as ex:  # "message is not modified" va h.k.
        print("edit_text:", ex)
    texts = CUSTOMER_MSG.get(row.get("til") or "uz", CUSTOMER_MSG["uz"])
    if status != row["prev"]:
        try:
            await bot.send_message(o["user_id"], texts[status].format(id=oid))
        except Exception as ex:
            print("customer notify error:", ex)
    await c.answer(status)


@dp.message(Command("post"))
async def post(m: Message, command: CommandObject):
    """/post <mahsulot_id> <@kanal yoki chat_id> [ru] — e'lon (rasm + narx + tugma) joylaydi."""
    if m.from_user.id not in config.ADMIN_IDS:
        return
    parts = (command.args or "").split()
    if len(parts) not in (2, 3) or not parts[0].isdigit() or (len(parts) == 3 and parts[2] not in ("ru", "uz")):
        return await m.answer("Foydalanish: <code>/post 3 @kanal_nomi</code>\nRuscha e'lon: <code>/post 3 @kanal_nomi ru</code>")
    ru = len(parts) == 3 and parts[2] == "ru"
    p = await asyncio.to_thread(sheets.get_product, int(parts[0]))
    if not p:
        return await m.answer("Mahsulot topilmadi (Products varag'ini tekshiring).")
    link = f"https://t.me/{config.BOT_USERNAME}/{config.APP_SHORT_NAME}?startapp=p{p['id']}" + ("_ru" if ru else "")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text="🛒 Заказать" if ru else "🛒 Buyurtma berish", url=link)]])
    name = (p.get("name_ru") or p["name"]) if ru else p["name"]
    desc = (p.get("description_ru") or p["description"]) if ru else p["description"]
    caption = f"<b>{e(name)}</b>"
    if desc:
        short = desc[:140] + ("…" if len(desc) > 140 else "")
        caption += f"\n{e(short)}"
    cur = "сум" if ru else "so'm"
    pub = pricing.public_product(p, await asyncio.to_thread(sheets.promos), pricing.today(),
                                 {x["id"]: x for x in await asyncio.to_thread(sheets.products, True)}, config.PREORDER_DAYS)
    if pub["sale_pct"]:
        caption += f"\n\n🔥 <s>{money(p['price'])}</s> → <b>{money(pub['sale_price'])} {cur}</b> (-{pub['sale_pct']}%)"
    else:
        caption += f"\n\n💰 <b>{money(p['price'])} {cur}</b>"
    if p["stock"] > 0:
        caption += "\n✅ " + (f"В наличии: {p['stock']} шт." if ru else f"Omborda bor: {p['stock']} dona")
    else:
        caption += "\n⏳ " + ("Под заказ" if ru else "Buyurtma bo'yicha tayyorlanadi")
    if p["colors"]:
        caption += f"\n🎨 {e(', '.join(p['colors']))}"
    try:
        photo = ""
        if p["refs"]:
            first = p["refs"][0]
            photo = first if sheets.is_file_id(first) else p["photos"][0]
        if photo:
            await bot.send_photo(parts[1], photo, caption=caption, reply_markup=kb)
        else:
            await bot.send_message(parts[1], caption, reply_markup=kb)
        await m.answer("✅ E'lon joylandi.")
    except Exception as ex:
        await m.answer(f"Xatolik: {e(ex)}\nBot kanal/guruhda admin ekanini tekshiring.")


@dp.message(Command("id"))
async def my_id(m: Message):
    await m.answer(f"Sizning ID: <code>{m.from_user.id}</code>")
