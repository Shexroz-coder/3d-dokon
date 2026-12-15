"""Google Sheets — mahsulotlar va buyurtmalar ombori.

Products varag'i ustunlari: id | name | price | photo | colors | description | active
Orders varag'i ustunlari avtomatik yaratiladi.
"""
import datetime as dt
import json
import threading
import time

import gspread

from . import config

ORDER_HEADERS = [
    "id", "sana", "user_id", "username", "ism", "telefon", "mahsulot_id",
    "mahsulot", "soni", "rang", "narx", "jami", "lat", "lon", "manzil",
    "izoh", "status",
]
STATUS_COL = ORDER_HEADERS.index("status") + 1

_lock = threading.Lock()
_book = None
_cache = {"t": 0.0, "data": []}


def _sh():
    global _book
    if _book is None:
        gc = gspread.service_account_from_dict(json.loads(config.GOOGLE_CREDS_JSON))
        _book = gc.open_by_key(config.SHEET_ID)
    return _book


def _orders_ws():
    sh = _sh()
    try:
        ws = sh.worksheet("Orders")
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet("Orders", rows=1000, cols=len(ORDER_HEADERS))
    if not ws.row_values(1):
        ws.append_row(ORDER_HEADERS)
    return ws


def _photo_url(p: str) -> str:
    p = (p or "").strip()
    if not p or p.startswith("http"):
        return p
    return f"{config.WEBAPP_URL}/img/{p}"


def products(force: bool = False):
    with _lock:
        if not force and time.time() - _cache["t"] < 60 and _cache["data"]:
            return _cache["data"]
        rows = _sh().worksheet("Products").get_all_records()
        out = []
        for r in rows:
            if str(r.get("active", "1")).strip().lower() not in ("1", "true", "ha", "yes", ""):
                continue
            try:
                out.append({
                    "id": int(r["id"]),
                    "name": str(r["name"]),
                    "price": int(str(r["price"]).replace(" ", "").replace(",", "") or 0),
                    "photo": _photo_url(str(r.get("photo", ""))),
                    "colors": [c.strip() for c in str(r.get("colors", "")).split(",") if c.strip()],
                    "description": str(r.get("description", "")),
                })
            except (KeyError, ValueError):
                continue
        _cache.update(t=time.time(), data=out)
        return out


def get_product(pid: int):
    return next((p for p in products() if p["id"] == pid), None)


def add_order(o: dict) -> int:
    with _lock:
        ws = _orders_ws()
        order_id = max(len(ws.col_values(1)), 1)  # sarlavha qatori ham hisobda
        row = [
            order_id, dt.datetime.now().strftime("%Y-%m-%d %H:%M"), o["user_id"],
            o["username"], o["name"], o["phone"], o["product_id"], o["product"],
            o["qty"], o["color"], o["price"], o["price"] * o["qty"],
            o.get("lat", ""), o.get("lon", ""), o.get("address", ""),
            o.get("comment", ""), "Yangi",
        ]
        ws.append_row(row, value_input_option="USER_ENTERED")
        return order_id


def set_status(order_id: int, status: str):
    """Statusni yangilaydi va buyurtmani dict ko'rinishida qaytaradi (topilmasa None)."""
    with _lock:
        ws = _orders_ws()
        cell = ws.find(str(order_id), in_column=1)
        if not cell:
            return None
        ws.update_cell(cell.row, STATUS_COL, status)
        vals = ws.row_values(cell.row)
        vals += [""] * (len(ORDER_HEADERS) - len(vals))
        d = dict(zip(ORDER_HEADERS, vals))
        d["status"] = status
        return d
