import asyncio
import io
import re
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from aiogram.types import BufferedInputFile
import datetime as dt
import time
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, field_validator, model_validator
from starlette.exceptions import HTTPException as StarletteHTTPException

from aiogram.exceptions import TelegramRetryAfter

from . import config, importer, pricing, sheets, stats
from .auth import validate_init_data
from .bot import CUSTOMER_MSG, STATUSES, bot, dp, notify_admins

WEBAPP = Path(__file__).resolve().parent.parent / "webapp"
ORDER_STATUSES = ["Yangi", *STATUSES.values()]
MSG = {  # foydalanuvchiga ko'rinadigan xatolar: (o'zbekcha, ruscha). HTTPException("@kalit") shu yerdan olinadi
    "need_tg": ("Telegram orqali oching", "Откройте через Telegram"),
    "forbidden": ("Ruxsat yo'q", "Нет доступа"),
    "no_product": ("Mahsulot topilmadi", "Товар не найден"),
    "no_set": ("Set topilmadi yoki hozir mavjud emas", "Набор не найден или недоступен"),
    "no_cat": ("Kategoriya topilmadi", "Категория не найдена"),
    "no_promo": ("Aksiya topilmadi", "Акция не найдена"),
    "no_order": ("Buyurtma topilmadi", "Заказ не найден"),
    "bad_status": ("Noto'g'ri holat", "Неверный статус"),
    "pick_color": ("Rangni tanlang: {name}", "Выберите цвет: {name}"),
    "bad_phone": ("Telefon raqami noto'g'ri", "Неверный номер телефона"),
    "need_loc": ("Lokatsiya yoki manzilni kiriting", "Укажите геолокацию или адрес"),
    "no_items": ("Savat bo'sh", "Корзина пуста"),
    "bad_qty": ("Miqdor noto'g'ri", "Неверное количество"),
    "bad_item": ("Mahsulot ma'lumoti noto'g'ri", "Неверные данные товара"),
    "price_changed": ("Narxlar yangilandi. Savatni tekshirib, qayta tasdiqlang.",
                      "Цены обновились. Проверьте корзину и подтвердите снова."),
    "too_many": ("Juda ko'p buyurtma. Birozdan keyin urinib ko'ring.", "Слишком много заказов. Попробуйте позже."),
    "import_big": ("Fayl juda katta (40 MB dan oshmasin)", "Файл слишком большой (не более 40 МБ)"),
    "import_busy": ("Boshqa import hali tugamadi, biroz kuting", "Другой импорт ещё идёт, подождите"),
    "no_job": ("Import topilmadi", "Импорт не найден"),
    "too_big": ("Rasm juda katta (12 MB dan oshmasin)", "Фото слишком большое (не более 12 МБ)"),
    "no_image": ("Rasm topilmadi yoki juda katta", "Фото не найдено или слишком большое"),
    "img_read": ("Rasmni o'qib bo'lmadi", "Не удалось прочитать фото"),
    "img_fail": ("Rasmni Telegram'ga saqlab bo'lmadi. Botga /start bosganingizni tekshiring.",
                 "Не удалось сохранить фото в Telegram. Убедитесь, что вы нажали /start в боте."),
    "no_storage": ("STORAGE_CHAT_ID yoki ADMIN_IDS sozlanmagan", "Не настроены STORAGE_CHAT_ID или ADMIN_IDS"),
    "cant_move": ("Surib bo'lmadi", "Не удалось переместить"),
    "bad_promo": ("Aksiya ma'lumotlari noto'g'ri", "Неверные данные акции"),
    "bad_set": ("Set ma'lumotlari noto'g'ri", "Неверные данные набора"),
    "bad_dates": ("Tugash sanasi boshlanish sanasidan oldin bo'lmasin", "Дата окончания не может быть раньше начала"),
    "bad_stock": ("Ombor soni noto'g'ri", "Неверное количество на складе"),
    "server": ("Server xatosi, birozdan keyin qayta urinib ko'ring", "Ошибка сервера, попробуйте позже"),
}


def lang_of(request: Request) -> str:
    return "ru" if request.headers.get("x-lang") == "ru" else "uz"


def tr(lang: str, key: str, **kw) -> str:
    s = MSG[key][1 if lang == "ru" else 0]
    return s.format(**kw) if kw else s


MAX_UPLOAD = 12 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 60_000_000


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    print("[startup]", await asyncio.to_thread(sheets.check_connection), flush=True)
    if not config.DISABLE_POLLING:
        await bot.delete_webhook(drop_pending_updates=False)
        task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
    yield
    if task:
        task.cancel()
    await bot.session.close()


app = FastAPI(lifespan=lifespan)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    """detail "@kalit" bo'lsa, X-Lang bo'yicha tarjima qilinadi."""
    d = exc.detail
    if isinstance(d, str) and d.startswith("@") and d[1:] in MSG:
        d = tr(lang_of(request), d[1:])
    return JSONResponse({"detail": d}, status_code=exc.status_code, headers=getattr(exc, "headers", None))


@app.exception_handler(pricing.OrderError)
async def order_error(request: Request, exc: pricing.OrderError):
    return JSONResponse({"detail": tr(lang_of(request), exc.key, **exc.kw)}, status_code=400)


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    """Kutilmagan xatoni logga yozadi. Admin'ga sababini ko'rsatadi, mijozga umumiy xabar."""
    import traceback
    print(f"[ERROR] {request.method} {request.url.path}: {type(exc).__name__}: {exc}", flush=True)
    traceback.print_exception(type(exc), exc, exc.__traceback__)
    try:
        admin = is_admin(get_user(request))
    except Exception:
        admin = False
    lang = lang_of(request)
    detail = f"Server xatosi: {type(exc).__name__}: {str(exc)[:200]}" if admin else tr(lang, "server")
    return JSONResponse({"detail": detail}, status_code=500)


# ------------------------------------------------------------------ auth
def get_user(request: Request):
    return validate_init_data(request.headers.get("x-init-data", ""), config.BOT_TOKEN)


def is_admin(user) -> bool:
    return bool(user and user["id"] in config.ADMIN_IDS)


def require_admin(request: Request):
    user = get_user(request)
    if not user:
        raise HTTPException(401, "@need_tg")
    if not is_admin(user):
        raise HTTPException(403, "@forbidden")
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
    return (await _shop(is_admin(get_user(request))))["products"]


async def _shop(admin: bool) -> dict:
    """Mijoz sahifasi uchun hamma narsa bitta so'rovda: mahsulotlar, kategoriyalar, aksiyalar, setlar."""
    def work():
        day = pricing.today()
        prods_all = sheets.products(True)
        by_id = {p["id"]: p for p in prods_all}
        promos = sheets.promos()
        visible = prods_all if admin else [p for p in prods_all if p["active"]]
        sets_pub = [pricing.public_set(s, by_id, config.PREORDER_DAYS) for s in sheets.sets()]
        if not admin:
            sets_pub = [s for s in sets_pub if s["active"] and not s["broken"] and s["items"]]
        pr_pub = [pricing.public_promo(p, day, by_id) for p in promos]
        if not admin:
            pr_pub = [p for p in pr_pub if p["live"]]
        return {
            "products": [pricing.public_product(p, promos, day, by_id, config.PREORDER_DAYS, admin) for p in visible],
            "cats": [{k: c[k] for k in ("id", "name_uz", "name_ru", "emoji")} for c in sheets.categories()],
            "promos": pr_pub,
            "sets": sets_pub,
            "today": day.isoformat(),
            "preorder_days": config.PREORDER_DAYS,
        }
    return await asyncio.to_thread(work)


@app.get("/api/shop")
async def api_shop(request: Request):
    return await _shop(is_admin(get_user(request)))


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
        raise HTTPException(413, "@too_big")
    raw = await request.body()
    if not raw or len(raw) > MAX_UPLOAD:
        raise HTTPException(400, "@no_image")
    try:
        jpeg = await asyncio.to_thread(_prepare_image, raw)
    except Exception:
        raise HTTPException(400, "@img_read")
    if not config.STORAGE_CHAT_ID:
        raise HTTPException(500, "@no_storage")
    try:
        msg = await bot.send_photo(
            config.STORAGE_CHAT_ID, BufferedInputFile(jpeg, "photo.jpg"), disable_notification=True
        )
    except Exception as ex:
        print("upload error:", ex)
        raise HTTPException(502, "@img_fail")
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
    color_refs: dict[str, str] = Field(default_factory=dict, max_length=12)   # rang -> rasm ref
    active: bool = True
    category: int | None = None
    name_ru: str = Field("", max_length=80)
    description_ru: str = Field("", max_length=600)
    stock: int | None = Field(None, ge=0, le=100_000)      # None — o'zgartirmaslik
    lead_days: int | None = Field(None, ge=0, le=365)      # 0 — standart (PREORDER_DAYS)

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


async def _clean_product(p: ProductIn) -> dict:
    """Mavjud bo'lmagan kategoriyani olib tashlaydi."""
    d = p.model_dump()
    d["color_refs"] = {c: r for c, r in d["color_refs"].items() if c in d["colors"] and r in d["photos"]}
    if d["category"] is not None:
        known = {c["id"] for c in await asyncio.to_thread(sheets.categories)}
        if d["category"] not in known:
            d["category"] = None
    return d


@app.post("/api/admin/products")
async def admin_add_product(p: ProductIn, _=Depends(require_admin)):
    pid = await asyncio.to_thread(sheets.add_product, await _clean_product(p))
    return {"ok": True, "id": pid}


@app.put("/api/admin/products/{pid}")
async def admin_update_product(pid: int, p: ProductIn, _=Depends(require_admin)):
    if not await asyncio.to_thread(sheets.update_product, pid, await _clean_product(p)):
        raise HTTPException(404, "@no_product")
    return {"ok": True}


@app.delete("/api/admin/products/{pid}")
async def admin_delete_product(pid: int, _=Depends(require_admin)):
    if not await asyncio.to_thread(sheets.delete_product, pid):
        raise HTTPException(404, "@no_product")
    return {"ok": True}


# ------------------------------------------------------------ kategoriyalar
class CategoryIn(BaseModel):
    name_uz: str = Field(min_length=1, max_length=40)
    name_ru: str = Field("", max_length=40)
    emoji: str = Field("", max_length=8)

    @field_validator("name_uz", "name_ru", "emoji")
    @classmethod
    def _strip(cls, v):
        return v.strip()

    @field_validator("name_uz")
    @classmethod
    def _need_name(cls, v):
        if not v:
            raise ValueError("Nom bo'sh bo'lmasin")
        return v


class MoveIn(BaseModel):
    dir: int = Field(ge=-1, le=1)


@app.get("/api/categories")
async def api_categories():
    cats = await asyncio.to_thread(sheets.categories)
    return [{k: c[k] for k in ("id", "name_uz", "name_ru", "emoji")} for c in cats]


@app.post("/api/admin/categories")
async def admin_add_category(c: CategoryIn, _=Depends(require_admin)):
    return {"ok": True, "id": await asyncio.to_thread(sheets.add_category, c.model_dump())}


@app.put("/api/admin/categories/{cid}")
async def admin_update_category(cid: int, c: CategoryIn, _=Depends(require_admin)):
    if not await asyncio.to_thread(sheets.update_category, cid, c.model_dump()):
        raise HTTPException(404, "@no_cat")
    return {"ok": True}


@app.delete("/api/admin/categories/{cid}")
async def admin_delete_category(cid: int, _=Depends(require_admin)):
    if not await asyncio.to_thread(sheets.delete_category, cid):
        raise HTTPException(404, "@no_cat")
    return {"ok": True}


@app.post("/api/admin/categories/{cid}/move")
async def admin_move_category(cid: int, m: MoveIn, _=Depends(require_admin)):
    if m.dir == 0 or not await asyncio.to_thread(sheets.move_category, cid, m.dir):
        raise HTTPException(400, "@cant_move")
    return {"ok": True}


# ---------------------------------------------------------------- ombor
class StockIn(BaseModel):
    delta: int | None = Field(None, ge=-1000, le=1000)
    value: int | None = Field(None, ge=0, le=100_000)


@app.post("/api/admin/products/{pid}/stock")
async def admin_stock(pid: int, s: StockIn, _=Depends(require_admin)):
    if s.delta is None and s.value is None:
        raise HTTPException(400, "@bad_stock")
    new = await asyncio.to_thread(sheets.adjust_stock, pid, s.delta, s.value)
    if new is None:
        raise HTTPException(404, "@no_product")
    return {"ok": True, "stock": new}


# ------------------------------------------------------------------ aksiyalar
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class PromoIn(BaseModel):
    title_uz: str = Field("", max_length=60)
    title_ru: str = Field("", max_length=60)
    type: Literal["percent", "bulk", "bonus"]
    products: list[int] = Field(default_factory=list, max_length=60)
    percent: int = Field(0, ge=0, le=90)
    min_qty: int = Field(1, ge=1, le=1000)
    bonus_product: int | None = None
    bonus_qty: int = Field(0, ge=0, le=100)
    start: str = ""
    end: str = ""
    active: bool = True

    @field_validator("title_uz", "title_ru")
    @classmethod
    def _strip(cls, v):
        return v.strip()

    @model_validator(mode="after")
    def _check(self):
        for d in (self.start, self.end):
            if d and not (_DATE.match(d) and _valid_date(d)):
                raise ValueError("sana")
        if self.start and self.end and self.end < self.start:
            raise ValueError("bad_dates")
        if self.type in ("percent", "bulk") and self.percent < 1:
            raise ValueError("foiz")
        if self.type == "bulk" and self.min_qty < 2:
            raise ValueError("min_qty")
        if self.type == "bonus" and not (self.bonus_product and self.bonus_qty >= 1):
            raise ValueError("bonus")
        if self.type != "bonus":
            self.bonus_product, self.bonus_qty = None, 0
        if self.type == "percent":
            self.min_qty = 1
        self.products = list(dict.fromkeys(self.products))
        return self


def _valid_date(s: str) -> bool:
    try:
        dt.date.fromisoformat(s)
        return True
    except ValueError:
        return False


async def _check_promo(p: PromoIn) -> dict:
    known = {x["id"] for x in await asyncio.to_thread(sheets.products, True)}
    if any(i not in known for i in p.products) or (p.bonus_product and p.bonus_product not in known):
        raise HTTPException(400, "@bad_promo")
    if p.start and p.end and p.end < p.start:
        raise HTTPException(400, "@bad_dates")
    return p.model_dump()


@app.post("/api/admin/promos")
async def admin_add_promo(p: PromoIn, _=Depends(require_admin)):
    return {"ok": True, "id": await asyncio.to_thread(sheets.add_promo, await _check_promo(p))}


@app.put("/api/admin/promos/{rid}")
async def admin_update_promo(rid: int, p: PromoIn, _=Depends(require_admin)):
    if not await asyncio.to_thread(sheets.update_promo, rid, await _check_promo(p)):
        raise HTTPException(404, "@no_promo")
    return {"ok": True}


@app.delete("/api/admin/promos/{rid}")
async def admin_delete_promo(rid: int, _=Depends(require_admin)):
    if not await asyncio.to_thread(sheets.delete_promo, rid):
        raise HTTPException(404, "@no_promo")
    return {"ok": True}


# --------------------------------------------------------------------- setlar
class SetItemIn(BaseModel):
    id: int
    qty: int = Field(1, ge=1, le=50)


class SetIn(BaseModel):
    name_uz: str = Field(min_length=1, max_length=70)
    name_ru: str = Field("", max_length=70)
    desc_uz: str = Field("", max_length=400)
    desc_ru: str = Field("", max_length=400)
    items: list[SetItemIn] = Field(min_length=1, max_length=12)
    price: int = Field(ge=0, le=100_000_000)
    photos: list[str] = Field(default_factory=list, max_length=4)
    active: bool = True

    @field_validator("name_uz", "name_ru", "desc_uz", "desc_ru")
    @classmethod
    def _strip(cls, v):
        return v.strip()

    @field_validator("name_uz")
    @classmethod
    def _need_name(cls, v):
        if not v:
            raise ValueError("Nom bo'sh bo'lmasin")
        return v

    @field_validator("photos")
    @classmethod
    def _photos(cls, v):
        if not all(_PHOTO_TOKEN.match(x) for x in v):
            raise ValueError("Rasm havolasi noto'g'ri")
        return v


async def _check_set(s: SetIn) -> dict:
    known = {x["id"] for x in await asyncio.to_thread(sheets.products, True)}
    merged: dict = {}
    for it in s.items:
        if it.id not in known:
            raise HTTPException(400, "@bad_set")
        merged[it.id] = min(50, merged.get(it.id, 0) + it.qty)
    d = s.model_dump()
    d["items"] = [{"id": k, "qty": v} for k, v in merged.items()]
    return d


@app.post("/api/admin/sets")
async def admin_add_set(s: SetIn, _=Depends(require_admin)):
    return {"ok": True, "id": await asyncio.to_thread(sheets.add_set, await _check_set(s))}


@app.put("/api/admin/sets/{rid}")
async def admin_update_set(rid: int, s: SetIn, _=Depends(require_admin)):
    if not await asyncio.to_thread(sheets.update_set, rid, await _check_set(s)):
        raise HTTPException(404, "@no_set")
    return {"ok": True}


@app.delete("/api/admin/sets/{rid}")
async def admin_delete_set(rid: int, _=Depends(require_admin)):
    if not await asyncio.to_thread(sheets.delete_set, rid):
        raise HTTPException(404, "@no_set")
    return {"ok": True}


# --------------------------------------------------------- admin: buyurtmalar
@app.get("/api/admin/orders")
async def admin_orders(view: Literal["active", "history"] = "active", _=Depends(require_admin)):
    return await asyncio.to_thread(sheets.list_orders, view, 200)


class StatusIn(BaseModel):
    status: str


@app.post("/api/admin/orders/{oid}/status")
async def admin_order_status(oid: int, s: StatusIn, _=Depends(require_admin)):
    if s.status not in ORDER_STATUSES:
        raise HTTPException(400, "@bad_status")
    row = await asyncio.to_thread(sheets.set_status, oid, s.status)
    if not row:
        raise HTTPException(404, "@no_order")
    texts = CUSTOMER_MSG.get(row.get("til") or "uz", CUSTOMER_MSG["uz"])
    text = texts.get(s.status)
    if text and s.status != row["prev"]:
        try:
            await bot.send_message(int(row["user_id"]), text.format(id=oid))
        except Exception as ex:
            print("customer notify error:", ex)
    row["jami"] = int(row.get("jami") or 0)
    return row


@app.get("/api/admin/stats")
async def admin_stats(_=Depends(require_admin)):
    def work():
        orders = sheets.orders_all(force=True)
        prods = sheets.products(True, force=True)
        return stats.compute(orders, prods, pricing.today(), config.LOW_STOCK)
    return await asyncio.to_thread(work)


# --------------------------------------------------------------- buyurtma
class ItemIn(BaseModel):
    kind: Literal["p", "s"] = "p"
    id: int
    qty: int = Field(1, ge=1, le=200)
    color: str = Field("", max_length=30)


class OrderIn(BaseModel):
    init_data: str
    items: list[ItemIn] = Field(default_factory=list, max_length=30)
    product_id: int | None = None          # eski mijoz (bitta mahsulot) uchun
    qty: int = Field(1, ge=1, le=200)
    color: str = ""
    phone: str
    address: str = Field("", max_length=300)
    comment: str = Field("", max_length=300)
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)
    lang: str = "uz"
    expect_total: int | None = None


_recent: dict = {}   # user_id -> oxirgi buyurtma vaqtlari (spamdan himoya)
RATE_N, RATE_SEC = 6, 600


def _rate_ok(uid: int) -> bool:
    """Oxirgi 10 daqiqada muvaffaqiyatli buyurtmalar soni chegaradan oshmaganmi."""
    now = time.time()
    hist = [t for t in _recent.get(uid, []) if now - t < RATE_SEC]
    _recent[uid] = hist
    return len(hist) < RATE_N


def _rate_mark(uid: int):
    now = time.time()
    _recent.setdefault(uid, []).append(now)
    if len(_recent) > 5000:
        for k in [k for k, v in _recent.items() if not v or now - v[-1] > RATE_SEC]:
            _recent.pop(k, None)


@app.post("/api/order")
async def api_order(o: OrderIn):
    lang = "ru" if o.lang == "ru" else "uz"
    user = validate_init_data(o.init_data, config.BOT_TOKEN)
    if not user:
        raise HTTPException(401, tr(lang, "need_tg"))
    items = [i.model_dump() for i in o.items]
    if not items and o.product_id:
        items = [{"kind": "p", "id": o.product_id, "qty": o.qty, "color": o.color}]
    if not items:
        raise HTTPException(400, tr(lang, "no_items"))
    phone = re.sub(r"[^\d+]", "", o.phone)
    if not re.fullmatch(r"\+?\d{9,15}", phone):
        raise HTTPException(400, tr(lang, "bad_phone"))
    if o.lat is None and not o.address.strip():
        raise HTTPException(400, tr(lang, "need_loc"))
    if not _rate_ok(user["id"]):
        raise HTTPException(429, tr(lang, "too_many"))

    name = " ".join(filter(None, [user.get("first_name"), user.get("last_name")])) or "Mijoz"
    meta = {
        "user_id": user["id"], "username": user.get("username", ""), "name": name, "phone": phone,
        "lat": o.lat if o.lat is not None else "", "lon": o.lon if o.lon is not None else "",
        "address": o.address.strip(), "comment": o.comment.strip(), "lang": lang,
    }

    def build(prods, promos, raw_sets):
        sets_pub = {s["id"]: pricing.public_set(s, prods, config.PREORDER_DAYS) for s in raw_sets}
        built = pricing.build_order(items, prods, sets_pub, promos, pricing.today(), config.PREORDER_DAYS)
        if o.expect_total is not None and o.expect_total != built["total"]:
            raise pricing.OrderError("price_changed")
        return built

    try:
        order_id, built = await asyncio.to_thread(
            sheets.create_order, build, meta, lambda lines: pricing.summary_text(lines, "uz"))
    except pricing.OrderError as ex:   # xabar buyurtma tilida (X-Lang sarlavhasiga bog'liq emas)
        raise HTTPException(400, tr(lang, ex.key, **ex.kw))
    _rate_mark(user["id"])
    low = []
    try:
        fresh = {p["id"]: p for p in await asyncio.to_thread(sheets.products, True)}
        low = [{"name": fresh[pid]["name"], "stock": fresh[pid]["stock"]} for pid in built["alloc"]
               if pid in fresh and fresh[pid]["stock"] <= config.LOW_STOCK]
    except Exception as ex:
        print("low stock check error:", ex)
    await notify_admins({**meta, "id": order_id, "lines": built["lines"], "total": built["total"],
                         "discount": built["discount"], "preorder": built["preorder"],
                         "lead_days": built["lead_days"], "low": low})
    return {
        "ok": True, "order_id": order_id, "total": built["total"], "discount": built["discount"],
        "preorder": built["preorder"], "lead_days": built["lead_days"],
        "lines": [{k: l.get(k) for k in ("k", "id", "name", "name_ru", "qty", "color", "unit", "total", "ready")}
                  for l in built["lines"]],
    }


@app.get("/api/my/orders")
async def my_orders(request: Request):
    """Mijozning o'z buyurtmalari (eng yangisi birinchi)."""
    user = get_user(request)
    if not user:
        raise HTTPException(401, "@need_tg")
    def work():
        mine = [o for o in sheets.orders_all() if str(o.get("user_id")) == str(user["id"])]
        mine.sort(key=lambda o: o["id"], reverse=True)
        return [{"id": o["id"], "sana": o.get("sana", ""), "status": o["status"], "jami": o["jami"], "chegirma": o["chegirma"],
                 "lines": [{k: l.get(k) for k in ("k", "name", "name_ru", "qty", "color", "total")} for l in o["lines"]]}
                for o in mine[:40]]
    return await asyncio.to_thread(work)


ASSETS = {"app.css", "app.js", "i18n.js", "admin.js", "shablon.xlsx"}


# ------------------------------------------------------- ommaviy import (Excel + rasmlar)
MAX_IMPORT = 40 * 1024 * 1024
_jobs: OrderedDict = OrderedDict()
_job_tasks: set = set()


async def _upload_jpeg(jpeg: bytes):
    for _ in range(4):
        try:
            msg = await bot.send_photo(config.STORAGE_CHAT_ID, BufferedInputFile(jpeg, "photo.jpg"), disable_notification=True)
            return msg.photo[-1].file_id
        except TelegramRetryAfter as ex:
            await asyncio.sleep(min(ex.retry_after + 1, 30))
        except Exception as ex:
            print("import upload error:", ex)
            await asyncio.sleep(1.5)
    return None


async def _run_import(job: dict, parsed: dict, lang: str):
    try:
        rows, images, warns = parsed["rows"], parsed["images"], []
        used = list(dict.fromkeys(x for r in rows for x in r["photos"] if x.startswith("file:")))
        job.update(phase="images", total=len(used), done=0)
        refs = {}
        for key in used:
            name = key[5:]
            try:
                jpeg = await asyncio.to_thread(_prepare_image, images[name])
            except Exception:
                warns.append(importer.img_error(lang, "img_bad", name)); refs[key] = None; job["done"] += 1
                continue
            ref = await _upload_jpeg(jpeg)
            if not ref:
                warns.append(importer.img_error(lang, "img_fail", name))
            refs[key] = ref
            job["done"] += 1
        job.update(phase="save")
        cats = await asyncio.to_thread(sheets.categories, True)
        cmap = {}
        for c in cats:
            cmap.setdefault(c["name_uz"].strip().lower(), c["id"])
            if c.get("name_ru"):
                cmap.setdefault(c["name_ru"].strip().lower(), c["id"])
        made = 0

        async def cat_id(uz, ru):
            nonlocal made
            for n in (uz, ru):
                if n and n.strip().lower() in cmap:
                    return cmap[n.strip().lower()]
            if not (uz or ru):
                return None
            cid = await asyncio.to_thread(sheets.add_category, {"name_uz": (uz or ru)[:40], "name_ru": (ru or "")[:40], "emoji": ""})
            made += 1
            for n in (uz, ru):
                if n:
                    cmap[n.strip().lower()] = cid
            return cid
        items = []
        for r in rows:
            res = lambda x: refs.get(x, x) if x.startswith("file:") else x
            photos = [p for p in (res(x) for x in r["photos"]) if p]
            cref = {c: res(x) for c, x in r["color_refs"].items() if res(x)}
            cid = await cat_id(r["cat_uz"], r["cat_ru"])
            d = {"name": r["name"], "price": r["price"], "photos": photos, "colors": r["colors"], "color_refs": cref,
                 "description": r["description"], "name_ru": r["name_ru"], "description_ru": r["description_ru"],
                 "category": cid, "stock": r["stock"], "lead_days": r["lead_days"],
                 "active": True if r["active"] is None else r["active"]}
            blank = set()
            if not photos: blank |= {"photo", "color_photos"}
            if not r["colors"]: blank.add("colors")
            if not r["description"]: blank.add("description")
            if not r["name_ru"]: blank.add("name_ru")
            if not r["description_ru"]: blank.add("description_ru")
            if cid is None: blank.add("category")
            if r["active"] is None: blank.add("active")
            items.append({"d": d, "blank": blank})
        out = await asyncio.to_thread(sheets.bulk_upsert, items)
        job.update(phase="done", status="done", result={"added": out["added"], "updated": out["updated"],
                   "cats": made, "images": sum(1 for v in refs.values() if v), "warnings": warns})
    except Exception as ex:
        print("import error:", repr(ex))
        job.update(phase="error", status="error", error=str(ex)[:200])


@app.post("/api/admin/import")
async def api_import(request: Request, user=Depends(require_admin)):
    """Tanasi: .zip (Excel + rasmlar) yoki .xlsx. Tekshiruvdan o'tsa fon vazifasi boshlanadi."""
    lang = lang_of(request)
    try:
        size = int(request.headers.get("content-length", "0"))
    except ValueError:
        size = 0
    if size > MAX_IMPORT:
        raise HTTPException(413, "@import_big")
    if any(j["status"] == "run" for j in _jobs.values()):
        raise HTTPException(409, "@import_busy")
    raw = await request.body()
    if not raw or len(raw) > MAX_IMPORT:
        raise HTTPException(413, "@import_big")
    if not config.STORAGE_CHAT_ID:
        raise HTTPException(500, "@no_storage")
    try:
        parsed = await asyncio.to_thread(importer.parse, raw, lang)
    except importer.ImportError_ as ex:
        return JSONResponse({"ok": False, "errors": [{"row": 0, "msg": ex.msg}]}, status_code=422)
    if parsed["errors"]:
        return JSONResponse({"ok": False, "errors": parsed["errors"][:60], "more": max(0, len(parsed["errors"]) - 60)}, status_code=422)
    have = {p["name"].strip().lower() for p in await asyncio.to_thread(sheets.products, True, True)}
    n_upd = sum(1 for r in parsed["rows"] if r["name"].strip().lower() in have)
    jid = "j%d" % int(time.time() * 1000)
    job = {"status": "run", "phase": "images", "done": 0, "total": 0, "user": user["id"]}
    _jobs[jid] = job
    while len(_jobs) > 12:
        _jobs.popitem(last=False)
    t = asyncio.create_task(_run_import(job, parsed, lang))
    _job_tasks.add(t); t.add_done_callback(_job_tasks.discard)
    return {"ok": True, "job": jid, "rows": len(parsed["rows"]), "update": n_upd, "new": len(parsed["rows"]) - n_upd,
            "images": len({x for r in parsed["rows"] for x in r["photos"]})}


@app.get("/api/admin/import/{jid}")
async def api_import_status(jid: str, _=Depends(require_admin)):
    j = _jobs.get(jid)
    if not j:
        raise HTTPException(404, "@no_job")
    return {k: v for k, v in j.items() if k != "user"}


@app.get("/assets/{name}")
async def asset(name: str):
    if name not in ASSETS:
        raise HTTPException(404)
    return FileResponse(WEBAPP / name, headers={"Cache-Control": "no-cache"})

app.mount("/img", StaticFiles(directory=WEBAPP / "img"), name="img")


@app.get("/")
async def index():
    return FileResponse(WEBAPP / "index.html", headers={"Cache-Control": "no-cache"})
