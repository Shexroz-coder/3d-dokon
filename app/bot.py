import asyncio
import html

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo,
)

from . import config, sheets

bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

STATUSES = {
    "acc": "Qabul qilindi",
    "ship": "Yuborildi",
    "done": "Yetkazildi",
    "cancel": "Bekor qilindi",
}
CUSTOMER_MSG = {
    "Qabul qilindi": "✅ Buyurtmangiz #{id} qabul qilindi. Tez orada siz bilan bog'lanamiz.",
    "Yuborildi": "📦 Buyurtmangiz #{id} yuborildi. Pochta xizmati siz bilan bog'lanadi.",
    "Yetkazildi": "🎉 Buyurtmangiz #{id} yetkazildi. Xaridingiz uchun rahmat!",
    "Bekor qilindi": "❌ Buyurtmangiz #{id} bekor qilindi. Savollar bo'lsa yozing.",
}


def e(x) -> str:
    return html.escape(str(x))


def order_text(o: dict, status: str = "Yangi") -> str:
    uname = f"@{e(o['username'])}" if o.get("username") else "—"
    addr = e(o["address"]) if o.get("address") else "—"
    comment = e(o["comment"]) if o.get("comment") else "—"
    total = int(o["price"]) * int(o["qty"])
    return (
        f"🆕 <b>Buyurtma #{o['id']}</b>  [{e(status)}]\n\n"
        f"📦 {e(o['product'])}\n"
        f"🎨 Rang: {e(o['color']) or '—'}\n"
        f"🔢 Soni: {o['qty']}\n"
        f"💰 Jami: {total:,} so'm\n\n"
        f"👤 <a href=\"tg://user?id={o['user_id']}\">{e(o['name'])}</a> ({uname})\n"
        f"📞 {e(o['phone'])}\n"
        f"📍 Manzil: {addr}\n"
        f"💬 Izoh: {comment}"
    )


def admin_kb(order_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardButton
    return InlineKeyboardMarkup(inline_keyboard=[
        [b(text="✅ Qabul qilish", callback_data=f"o:{order_id}:acc"),
         b(text="📦 Yuborildi", callback_data=f"o:{order_id}:ship")],
        [b(text="🎉 Yetkazildi", callback_data=f"o:{order_id}:done"),
         b(text="❌ Bekor", callback_data=f"o:{order_id}:cancel")],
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
    await m.answer(
        f"Salom, {e(m.from_user.first_name)}! 👋\n3D printerda tayyorlangan mahsulotlar do'koniga xush kelibsiz.",
        reply_markup=kb,
    )


@dp.callback_query(F.data.startswith("o:"))
async def order_action(c: CallbackQuery):
    if c.from_user.id not in config.ADMIN_IDS:
        return await c.answer("Ruxsat yo'q", show_alert=True)
    _, oid, act = c.data.split(":")
    status = STATUSES[act]
    row = await asyncio.to_thread(sheets.set_status, int(oid), status)
    if not row:
        return await c.answer("Buyurtma topilmadi", show_alert=True)
    o = {
        "id": int(oid), "product": row["mahsulot"], "color": row["rang"],
        "qty": int(row["soni"] or 1), "price": int(row["narx"] or 0),
        "user_id": int(row["user_id"]), "name": row["ism"], "username": row["username"],
        "phone": row["telefon"], "address": row["manzil"], "comment": row["izoh"],
    }
    await c.message.edit_text(order_text(o, status), reply_markup=admin_kb(int(oid)))
    try:
        await bot.send_message(o["user_id"], CUSTOMER_MSG[status].format(id=oid))
    except Exception as ex:
        print("customer notify error:", ex)
    await c.answer(status)


@dp.message(Command("post"))
async def post(m: Message, command: CommandObject):
    """/post <mahsulot_id> <@kanal yoki chat_id> — e'lon (rasm + narx + tugma) joylaydi."""
    if m.from_user.id not in config.ADMIN_IDS:
        return
    parts = (command.args or "").split()
    if len(parts) != 2 or not parts[0].isdigit():
        return await m.answer("Foydalanish: <code>/post 3 @kanal_nomi</code>")
    p = await asyncio.to_thread(sheets.get_product, int(parts[0]))
    if not p:
        return await m.answer("Mahsulot topilmadi (Products varag'ini tekshiring).")
    link = f"https://t.me/{config.BOT_USERNAME}/{config.APP_SHORT_NAME}?startapp=p{p['id']}"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🛒 Buyurtma berish", url=link)]])
    caption = f"<b>{e(p['name'])}</b>"
    if p["description"]:
        short = p["description"][:140] + ("…" if len(p["description"]) > 140 else "")
        caption += f"\n{e(short)}"
    caption += f"\n\n💰 <b>{p['price']:,} so'm</b>".replace(",", " ")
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
