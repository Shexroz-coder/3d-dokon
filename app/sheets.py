"""Google Sheets — mahsulotlar va buyurtmalar ombori.

Products varag'i ustunlari: id | name | price | photo | colors | description | active
  photo   — vergul bilan ajratilgan rasmlar (Telegram file_id, to'liq havola yoki webapp/img dagi fayl nomi)
  colors  — vergul bilan ajratilgan ranglar
  active  — 1 ko'rinadi, 0 yashirin
Orders varag'i ustunlari avtomatik yaratiladi.
"""
import datetime as dt
import json
import threading
import time

import gspread

from . import config

PRODUCT_FIELDS = ["id", "name", "price", "photo", "colors", "description", "active"]
ORDER_HEADERS = [
    "id", "sana", "user_id", "username", "ism", "telefon", "mahsulot_id",
    "mahsulot", "soni", "rang", "narx", "jami", "lat", "lon", "manzil",
    "izoh", "status",
]
STATUS_COL = ORDER_HEADERS.index("status") + 1
TASHKENT = dt.timezone(dt.timedelta(hours=5))  # server UTC'da bo'lsa ham buyurtma vaqti Toshkent vaqtida

_lock = threading.RLock()
_book = None
_cache = {"t": 0.0, "data": []}


def _sh():
    global _book
    if _book is None:
        gc = gspread.service_account_from_dict(json.loads(config.GOOGLE_CREDS_JSON))
        _book = gc.open_by_key(config.SHEET_ID)
    return _book


def _pws():
    return _sh().worksheet("Products")


def _orders_ws():
    sh = _sh()
    try:
        ws = sh.worksheet("Orders")
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet("Orders", rows=1000, cols=len(ORDER_HEADERS))
    if not ws.row_values(1):
        ws.append_row(ORDER_HEADERS)
    return ws


def _invalidate():
    _cache["t"] = 0.0


# ---------------------------------------------------------------- rasmlar
def _split(s) -> list:
    return [x.strip() for x in str(s or "").replace("\n", ",").split(",") if x.strip()]


def is_file_id(token: str) -> bool:
    """Telegram file_id: havola ham emas, fayl nomi (nuqtali) ham emas."""
    return not token.startswith(("http://", "https://")) and "." not in token


def photo_url(token: str) -> str:
    t = token.strip()
    if t.startswith(("http://", "https://")):
        return t
    if "." in t:
        return f"{config.WEBAPP_URL}/img/{t}"
    return f"{config.WEBAPP_URL}/photo/{t}"


# ------------------------------------------------------------ mahsulotlar
def _load() -> list:
    out = []
    for r in _pws().get_all_records():
        try:
            pid = int(r["id"])
        except (KeyError, ValueError, TypeError):
            continue
        name = str(r.get("name", "")).strip()
        if not name:
            continue
        try:
            price = int(float(str(r.get("price", 0)).replace(" ", "").replace("\xa0", "").replace(",", "") or 0))
        except ValueError:
            price = 0
        refs = _split(r.get("photo", ""))
        out.append({
            "id": pid,
            "name": name,
            "price": price,
            "refs": refs,
            "photos": [photo_url(x) for x in refs],
            "colors": _split(r.get("colors", "")),
            "description": str(r.get("description", "")).strip(),
            "active": str(r.get("active", "1")).strip().lower() in ("1", "true", "ha", "yes", ""),
        })
    return out


def products(include_hidden: bool = False, force: bool = False) -> list:
    with _lock:
        if force or _cache["t"] == 0.0 or time.time() - _cache["t"] > 60:
            _cache.update(t=time.time(), data=_load())
        data = _cache["data"]
    return data if include_hidden else [p for p in data if p["active"]]


def get_product(pid: int):
    """Faqat ko'rinadigan (active) mahsulot — buyurtma uchun."""
    return next((p for p in products() if p["id"] == pid), None)


def _fmt(d: dict) -> dict:
    return {
        "name": str(d["name"]).strip(),
        "price": int(d["price"]),
        "photo": ", ".join(d.get("photos", [])),
        "colors": ", ".join(d.get("colors", [])),
        "description": str(d.get("description", "")).strip(),
        "active": 1 if d.get("active", True) else 0,
    }


def _find_row(vals: list, pid: int):
    """pid ustuni (1-ustun) bo'yicha aniq mos qatorning raqami (1 dan), topilmasa None."""
    for i, row in enumerate(vals[1:], start=2):
        if row and str(row[0]).strip() == str(pid):
            return i
    return None


def add_product(d: dict) -> int:
    with _lock:
        ws = _pws()
        vals = ws.get_all_values()
        if not vals:
            ws.append_row(PRODUCT_FIELDS)
            vals = [PRODUCT_FIELDS]
        headers = [h.strip().lower() for h in vals[0]]
        ids = [int(r[0]) for r in vals[1:] if r and str(r[0]).strip().isdigit()]
        pid = max(ids, default=0) + 1
        data = {"id": pid, **_fmt(d)}
        ws.append_row([data.get(h, "") for h in headers], value_input_option="RAW")
        _invalidate()
        return pid


def update_product(pid: int, d: dict) -> bool:
    with _lock:
        ws = _pws()
        vals = ws.get_all_values()
        if not vals:
            return False
        idx = _find_row(vals, pid)
        if idx is None:
            return False
        headers = [h.strip().lower() for h in vals[0]]
        row = list(vals[idx - 1]) + [""] * (len(headers) - len(vals[idx - 1]))
        for k, v in {"id": pid, **_fmt(d)}.items():
            if k in headers:
                row[headers.index(k)] = v
        ws.update(values=[row], range_name=f"A{idx}", value_input_option="RAW")
        _invalidate()
        return True


def delete_product(pid: int) -> bool:
    with _lock:
        ws = _pws()
        idx = _find_row(ws.get_all_values(), pid)
        if idx is None:
            return False
        ws.delete_rows(idx)
        _invalidate()
        return True


# -------------------------------------------------------------- buyurtmalar
def add_order(o: dict) -> int:
    with _lock:
        ws = _orders_ws()
        ids = [int(x) for x in ws.col_values(1)[1:] if str(x).strip().isdigit()]
        order_id = max(ids, default=0) + 1
        row = [
            order_id, dt.datetime.now(TASHKENT).strftime("%Y-%m-%d %H:%M"), o["user_id"],
            o["username"], o["name"], o["phone"], o["product_id"], o["product"],
            o["qty"], o["color"], o["price"], o["price"] * o["qty"],
            o.get("lat", ""), o.get("lon", ""), o.get("address", ""),
            o.get("comment", ""), "Yangi",
        ]
        # RAW: "+998..." raqami songa aylanib "+" yo'qolmasligi uchun
        ws.append_row(row, value_input_option="RAW")
        return order_id


def list_orders(limit: int = 60) -> list:
    with _lock:
        recs = _orders_ws().get_all_records()
    return list(reversed(recs))[:limit]


def set_status(order_id: int, status: str):
    """Statusni yangilaydi va buyurtmani dict ko'rinishida qaytaradi (topilmasa None)."""
    with _lock:
        ws = _orders_ws()
        ids = [str(x).strip() for x in ws.col_values(1)]
        try:
            row_no = ids.index(str(order_id)) + 1
        except ValueError:
            return None
        if row_no == 1:
            return None
        ws.update_cell(row_no, STATUS_COL, status)
        vals = ws.row_values(row_no)
        vals += [""] * (len(ORDER_HEADERS) - len(vals))
        d = dict(zip(ORDER_HEADERS, vals))
        d["status"] = status
        return d
