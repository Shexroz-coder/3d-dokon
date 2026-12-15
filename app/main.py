import asyncio
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, sheets
from .auth import validate_init_data
from .bot import bot, dp, notify_admins

WEBAPP = Path(__file__).resolve().parent.parent / "webapp"


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    if not config.DISABLE_POLLING:
        await bot.delete_webhook(drop_pending_updates=False)
        task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
    yield
    if task:
        task.cancel()
    await bot.session.close()


app = FastAPI(lifespan=lifespan)


class OrderIn(BaseModel):
    init_data: str
    product_id: int
    qty: int = Field(ge=1, le=50)
    color: str = ""
    phone: str
    address: str = Field("", max_length=300)
    comment: str = Field("", max_length=300)
    lat: float | None = None
    lon: float | None = None


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/products")
async def api_products():
    return await asyncio.to_thread(sheets.products)


@app.post("/api/order")
async def api_order(o: OrderIn):
    user = validate_init_data(o.init_data, config.BOT_TOKEN)
    if not user:
        raise HTTPException(401, "Telegram orqali oching")
    p = await asyncio.to_thread(sheets.get_product, o.product_id)
    if not p:
        raise HTTPException(404, "Mahsulot topilmadi")
    if p["colors"] and o.color not in p["colors"]:
        raise HTTPException(400, "Rangni tanlang")
    phone = re.sub(r"[^\d+]", "", o.phone)
    if not re.fullmatch(r"\+?\d{9,15}", phone):
        raise HTTPException(400, "Telefon raqami noto'g'ri")
    if o.lat is None and not o.address.strip():
        raise HTTPException(400, "Lokatsiya yoki manzilni kiriting")

    name = " ".join(filter(None, [user.get("first_name"), user.get("last_name")])) or "Mijoz"
    data = {
        "user_id": user["id"], "username": user.get("username", ""), "name": name,
        "phone": phone, "product_id": p["id"], "product": p["name"], "qty": o.qty,
        "color": o.color, "price": p["price"], "lat": o.lat if o.lat is not None else "",
        "lon": o.lon if o.lon is not None else "", "address": o.address.strip(),
        "comment": o.comment.strip(),
    }
    order_id = await asyncio.to_thread(sheets.add_order, data)
    await notify_admins({**data, "id": order_id})
    return {"ok": True, "order_id": order_id}


app.mount("/img", StaticFiles(directory=WEBAPP / "img"), name="img")


@app.get("/")
async def index():
    return FileResponse(WEBAPP / "index.html")
