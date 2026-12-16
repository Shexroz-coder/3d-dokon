import asyncio
import io
import re
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from aiogram.types import BufferedInputFile
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, field_validator

from . import config, sheets
from .auth import validate_init_data
from .bot import CUSTOMER_MSG, STATUSES, bot, dp, notify_admins

WEBAPP = Path(__file__).resolve().parent.parent / "webapp"
ORDER_STATUSES = ["Yangi", *STATUSES.values()]
MAX_UPLOAD = 12 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 60_000_000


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


# ------------------------------------------------------------------ auth
def get_user(request: Request):
    return validate_init_data(request.headers.get("x-init-data", ""), config.BOT_TOKEN)


def is_admin(user) -> bool:
    return bool(user and user["id"] in config.ADMIN_IDS)


def require_admin(request: Request):
    user = get_user(request)
    if not user:
        raise HTTPException(401, "Telegram orqali oching")
    if not is_admin(user):
        raise HTTPException(403, "Ruxsat yo'q")
    return user


# ---------------------------------------------------------------- umumiy
def contact_info() -> dict:
    tg = config.CONTACT_TG.strip()
    if tg.startswith("http"):
        url = tg
        label = re.sub(r"^https?://(t|telegram)\.me/", "@", tg).rstrip("/")
    elif tg:
        name = tg.lstrip("@")
        url, label = f"https://t.me/{name}", f"@{name}"
    elif config.BOT_USERNAME:
        url, label = f"https://t.me/{config.BOT_USERNAME}", f"@{config.BOT_USERNAME}"
    else:
        url = label = ""
    phone = config.CONTACT_PHONE.strip()
    return {
        "phone": phone,
        "tel": re.sub(r"[^\d+]", "", phone),
        "tg_url": url,
        "tg_label": label,
    }


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/init")
async def api_init(request: Request):
    user = get_user(request)
    return {
        "config": {"store_name": config.STORE_NAME, "contact": contact_info()},
        "me": {
            "is_admin": is_admin(user),
            "name": (user or {}).get("first_name", ""),
            "logged_in": bool(user),
        },
    }


@app.get("/api/products")
async def api_products(request: Request):
    return await asyncio.to_thread(sheets.products, is_admin(get_user(request)))


# ---------------------------------------------------------------- rasmlar
def _prepare_image(raw: bytes) -> bytes:
    img = Image.open(io.BytesIO(raw))
    img.load()
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((1600, 1600))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85, optimize=True)
    return buf.getvalue()


def _resize(data: bytes, width: int) -> bytes:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80, optimize=True)
    return buf.getvalue()


@app.post("/api/admin/upload")
async def api_upload(request: Request, _=Depends(require_admin)):
    """Rasm baytlari so'rov tanasida keladi. Telegram'ga saqlanadi, file_id qaytariladi."""
    try:
        size = int(request.headers.get("content-length", "0"))
    except ValueError:
        size = 0
    if size > MAX_UPLOAD:
        raise HTTPException(413, "Rasm juda katta (12 MB dan oshmasin)")
    raw = await request.body()
    if not raw or len(raw) > MAX_UPLOAD:
        raise HTTPException(400, "Rasm topilmadi yoki juda katta")
    try:
        jpeg = await asyncio.to_thread(_prepare_image, raw)
    except Exception:
        raise HTTPException(400, "Rasmni o'qib bo'lmadi")
    if not config.STORAGE_CHAT_ID:
        raise HTTPException(500, "STORAGE_CHAT_ID yoki ADMIN_IDS sozlanmagan")
    try:
        msg = await bot.send_photo(
            config.STORAGE_CHAT_ID, BufferedInputFile(jpeg, "photo.jpg"), disable_notification=True
        )
    except Exception as ex:
        print("upload error:", ex)
        raise HTTPException(502, "Rasmni Telegram'ga saqlab bo'lmadi. Botga /start bosganingizni tekshiring.")
    return {"ref": msg.photo[-1].file_id}


_pcache: OrderedDict = OrderedDict()
_FID = re.compile(r"[A-Za-z0-9_-]{20,300}")


@app.get("/photo/{fid}")
async def api_photo(fid: str, w: int = 0):
    if not _FID.fullmatch(fid):
        raise HTTPException(404)
    w = w if w in (400, 800) else 0
    key = (fid, w)
    data = _pcache.get(key)
    if data is None:
        try:
            f = await bot.get_file(fid)
            buf = io.BytesIO()
            await bot.download_file(f.file_path, buf)
            data = buf.getvalue()
            if w:
                data = await asyncio.to_thread(_resize, data, w)
        except Exception as ex:
            print("photo error:", ex)
            raise HTTPException(404)
        _pcache[key] = data
        while len(_pcache) > 96:
            _pcache.popitem(last=False)
    else:
        _pcache.move_to_end(key)
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})


# ------------------------------------------------------- admin: mahsulotlar
_PHOTO_TOKEN = re.compile(r"^[A-Za-z0-9_\-./:%?=&~+@#]{1,400}$")


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    price: int = Field(ge=0, le=100_000_000)
    description: str = Field("", max_length=600)
    colors: list[str] = Field(default_factory=list, max_length=12)
    photos: list[str] = Field(default_factory=list, max_length=8)
    active: bool = True

    @field_validator("name")
    @classmethod
    def _name(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Nom bo'sh bo'lmasin")
        return v

    @field_validator("colors")
    @classmethod
    def _colors(cls, v):
        out = [c.strip() for c in v if c.strip()]
        if any(len(c) > 30 or "," in c for c in out):
            raise ValueError("Rang nomi noto'g'ri")
        return out

    @field_validator("photos")
    @classmethod
    def _photos(cls, v):
        if not all(_PHOTO_TOKEN.match(x) for x in v):
            raise ValueError("Rasm havolasi noto'g'ri")
        return v


@app.post("/api/admin/products")
async def admin_add_product(p: ProductIn, _=Depends(require_admin)):
    pid = await asyncio.to_thread(sheets.add_product, p.model_dump())
    return {"ok": True, "id": pid}


@app.put("/api/admin/products/{pid}")
async def admin_update_product(pid: int, p: ProductIn, _=Depends(require_admin)):
    if not await asyncio.to_thread(sheets.update_product, pid, p.model_dump()):
        raise HTTPException(404, "Mahsulot topilmadi")
    return {"ok": True}


@app.delete("/api/admin/products/{pid}")
async def admin_delete_product(pid: int, _=Depends(require_admin)):
    if not await asyncio.to_thread(sheets.delete_product, pid):
        raise HTTPException(404, "Mahsulot topilmadi")
    return {"ok": True}


# --------------------------------------------------------- admin: buyurtmalar
@app.get("/api/admin/orders")
async def admin_orders(_=Depends(require_admin)):
    return await asyncio.to_thread(sheets.list_orders, 60)


class StatusIn(BaseModel):
    status: str


@app.post("/api/admin/orders/{oid}/status")
async def admin_order_status(oid: int, s: StatusIn, _=Depends(require_admin)):
    if s.status not in ORDER_STATUSES:
        raise HTTPException(400, "Noto'g'ri holat")
    row = await asyncio.to_thread(sheets.set_status, oid, s.status)
    if not row:
        raise HTTPException(404, "Buyurtma topilmadi")
    text = CUSTOMER_MSG.get(s.status)
    if text:
        try:
            await bot.send_message(int(row["user_id"]), text.format(id=oid))
        except Exception as ex:
            print("customer notify error:", ex)
    return row


# --------------------------------------------------------------- buyurtma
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
    return FileResponse(WEBAPP / "index.html", headers={"Cache-Control": "no-cache"})
