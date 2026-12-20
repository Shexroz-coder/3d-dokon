"""Google Sheets — mahsulotlar va buyurtmalar ombori.

Products varag'i ustunlari: id | name | price | photo | colors | description | active
  (+ avtomatik qo'shiladigan: category | name_ru | description_ru)
  photo    — vergul bilan ajratilgan rasmlar (Telegram file_id, to'liq havola yoki webapp/img dagi fayl nomi)
  colors   — vergul bilan ajratilgan ranglar
  active   — 1 ko'rinadi, 0 yashirin
  category — Categories varag'idagi id
  stock    — omborda tayyor turgan dona soni (0 = faqat buyurtma bo'yicha tayyorlanadi)
  lead_days— tayyorlash kunlari (bo'sh bo'lsa PREORDER_DAYS)
Orders, Categories, Promos (aksiyalar) va Sets (setlar) varaqlari avtomatik yaratiladi.
"""
import base64
import datetime as dt
import json
import os
import threading
import time

import gspread

from . import config
from .pricing import alloc_of

PRODUCT_FIELDS = ["id", "name", "price", "photo", "colors", "description", "active"]
ORDER_HEADERS = [
    "id", "sana", "user_id", "username", "ism", "telefon", "mahsulot_id",
    "mahsulot", "soni", "rang", "narx", "jami", "lat", "lon", "manzil",
    "izoh", "status", "til", "lines", "chegirma", "bonus", "yopilgan",
]
PROMO_HEADERS = ["id", "title_uz", "title_ru", "type", "products", "percent", "min_qty",
                 "bonus_product", "bonus_qty", "start", "end", "active"]
SET_HEADERS = ["id", "name_uz", "name_ru", "desc_uz", "desc_ru", "items", "price", "photo", "active", "sort"]
PRODUCT_EXTRA = ["category", "name_ru", "description_ru", "stock", "lead_days", "color_photos"]
CAT_HEADERS = ["id", "name_uz", "name_ru", "emoji", "sort"]
CAT_SEED = [
    ("Breloklar", "Брелоки", "🔑"),
    ("Qalamdonlar", "Подставки для ручек", "✏️"),
    ("Telefon ushlagichlar", "Держатели для телефона", "📱"),
    ("Uy-ro'zg'or buyumlari", "Товары для дома", "🏠"),
]
STATUS_COL = ORDER_HEADERS.index("status") + 1
DONE_STATES = ("Yetkazildi", "Bekor qilindi")
TASHKENT = dt.timezone(dt.timedelta(hours=5))  # server UTC'da bo'lsa ham buyurtma vaqti Toshkent vaqtida

_lock = threading.RLock()
_book = None
_cache = {"t": 0.0, "data": []}
_catcache = {"t": 0.0, "data": []}
_tcache: dict = {}   # promos / sets keshi: nom -> (vaqt, ma'lumot)
_ocache = {"t": 0.0, "data": []}


def _creds() -> dict:
    """GOOGLE_CREDS_JSON ni o'qiydi: JSON matni, base64 yoki fayl yo'li qabul qilinadi."""
    raw = (config.GOOGLE_CREDS_JSON or "").strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "'\"" and raw[1] == "{":
        raw = raw[1:-1].strip()
    candidates = [raw]
    try:
        candidates.append(base64.b64decode(raw, validate=True).decode())
    except Exception:
        pass
    if raw and "{" not in raw and os.path.isfile(raw):
        candidates.append(open(raw, encoding="utf-8").read())
    for c in candidates:
        try:
            d = json.loads(c)
            if isinstance(d, dict) and "private_key" in d:
                return d
        except ValueError:
            continue
    raise RuntimeError(
        "GOOGLE_CREDS_JSON noto'g'ri: service account .json faylining TO'LIQ mazmunini "
        "('{' dan '}' gacha) environment o'zgaruvchisiga joylang. "
        f"Hozirgi qiymat uzunligi: {len(raw)} belgi, boshi: {raw[:1]!r}"
    )


def _sh():
    global _book
    if _book is None:
        gc = gspread.service_account_from_dict(_creds())
        _book = gc.open_by_key(config.SHEET_ID)
    return _book


def check_connection() -> str:
    """Ishga tushganda Sheets ulanishini tekshiradi va logga aniq xabar yozadi."""
    try:
        n = len(_pws().get_all_values()) - 1
        return f"OK: Google Sheets ulandi, Products varag'ida {max(n, 0)} ta qator"
    except Exception as ex:
        return f"XATO: Google Sheets'ga ulanib bo'lmadi: {type(ex).__name__}: {ex}"


def _pws():
    return _sh().worksheet("Products")


def _need_cols(ws, n: int):
    """Varaqda kamida n ta ustun bo'lsin (aks holda Google "Range exceeds grid limits" xatosini beradi)."""
    if getattr(ws, "col_count", n) < n:
        ws.add_cols(n - ws.col_count)


def _orders_ws():
    sh = _sh()
    try:
        ws = sh.worksheet("Orders")
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet("Orders", rows=1000, cols=len(ORDER_HEADERS))
    hdr = ws.row_values(1)
    if not hdr:
        _need_cols(ws, len(ORDER_HEADERS))
        ws.append_row(ORDER_HEADERS)
    elif hdr != ORDER_HEADERS and hdr == ORDER_HEADERS[:len(hdr)]:
        # eski varaqqa yangi ustunlar (til, lines, ...) sarlavhasini qo'shadi
        _need_cols(ws, len(ORDER_HEADERS))
        ws.update(values=[ORDER_HEADERS], range_name="A1")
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
def _int_or_none(v):
    try:
        return int(float(str(v).strip())) if str(v).strip() else None
    except ValueError:
        return None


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
            "color_refs": _color_refs(r.get("color_photos", "")),
            "description": str(r.get("description", "")).strip(),
            "name_ru": str(r.get("name_ru", "")).strip(),
            "description_ru": str(r.get("description_ru", "")).strip(),
            "category": _int_or_none(r.get("category", "")),
            "stock": max(0, _int_or_none(r.get("stock", "")) or 0),
            "lead_days": _int_or_none(r.get("lead_days", "")) or None,
            "active": str(r.get("active", "1")).strip().lower() in ("1", "true", "ha", "yes", ""),
        })
    return out


def _color_refs(raw) -> dict:
    """color_photos ustuni: JSON {rang: rasm_ref}."""
    try:
        d = json.loads(str(raw or "").strip() or "{}")
    except ValueError:
        return {}
    return {str(k): str(v) for k, v in d.items() if isinstance(d, dict) and v} if isinstance(d, dict) else {}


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
    out = {
        "name": str(d["name"]).strip(),
        "price": int(d["price"]),
        "photo": ", ".join(d.get("photos", [])),
        "colors": ", ".join(d.get("colors", [])),
        "color_photos": json.dumps(d.get("color_refs") or {}, ensure_ascii=False) if d.get("color_refs") else "",
        "description": str(d.get("description", "")).strip(),
        "active": 1 if d.get("active", True) else 0,
        "category": d.get("category") or "",
        "name_ru": str(d.get("name_ru", "")).strip(),
        "description_ru": str(d.get("description_ru", "")).strip(),
    }
    # stock / lead_days: berilmasa (None) mavjud qiymat o'zgarmaydi
    if d.get("stock") is not None:
        out["stock"] = max(0, int(d["stock"]))
    if d.get("lead_days") is not None:
        out["lead_days"] = int(d["lead_days"]) or ""
    return out


def _ensure_cols(ws, headers: list, needed: list) -> list:
    """Sarlavhada yo'q ustunlarni varaq oxiriga qo'shadi (eski jadvallar buzilmaydi)."""
    headers = list(headers)
    for h in needed:
        if h not in headers:
            headers.append(h)
            _need_cols(ws, len(headers))
            ws.update_cell(1, len(headers), h)
    return headers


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
        headers = _ensure_cols(ws, [h.strip().lower() for h in vals[0]], PRODUCT_EXTRA)
        ids = [int(r[0]) for r in vals[1:] if r and str(r[0]).strip().isdigit()]
        pid = max(ids, default=0) + 1
        data = {"id": pid, "stock": 0, **_fmt(d)}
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
        headers = _ensure_cols(ws, [h.strip().lower() for h in vals[0]], PRODUCT_EXTRA)
        row = list(vals[idx - 1]) + [""] * (len(headers) - len(vals[idx - 1]))
        for k, v in {"id": pid, **_fmt(d)}.items():
            if k in headers:
                row[headers.index(k)] = v
        ws.update(values=[row], range_name=f"A{idx}", value_input_option="RAW")
        _invalidate()
        return True


def bulk_upsert(items: list) -> dict:
    """Ko'p mahsulotni bir martada yozadi (Google kvotasini tejash uchun: 1 o'qish + 1-2 yozish).

    item = {"d": mahsulot_dict, "blank": {_fmt kalitlari}} — nom (kichik harf) bo'yicha mavjud bo'lsa yangilanadi,
    `blank` dagi kalitlar yangilashda tegilmaydi. -> {"added": n, "updated": n, "ids": [...]}"""
    with _lock:
        ws = _pws()
        vals = ws.get_all_values()
        if not vals:
            ws.append_row(PRODUCT_FIELDS)
            vals = [PRODUCT_FIELDS]
        headers = _ensure_cols(ws, [h.strip().lower() for h in vals[0]], PRODUCT_EXTRA)
        ncol, nm = len(headers), headers.index("name")
        by_name = {}
        for i, r in enumerate(vals[1:], start=2):
            if r and len(r) > nm and str(r[0]).strip().isdigit():
                by_name.setdefault(str(r[nm]).strip().lower(), i)
        next_id = max([int(r[0]) for r in vals[1:] if r and str(r[0]).strip().isdigit()], default=0) + 1
        upd, new, ids = [], [], []
        for it in items:
            d, blank = it["d"], set(it.get("blank", ()))
            fmt = _fmt(d)
            idx = by_name.get(str(d["name"]).strip().lower())
            if idx is not None:
                row = list(vals[idx - 1]) + [""] * (ncol - len(vals[idx - 1]))
                for k, v in fmt.items():
                    if k in headers and k not in blank:
                        row[headers.index(k)] = v
                upd.append({"range": f"A{idx}", "values": [row]})
                ids.append(int(row[0]) if str(row[0]).strip().isdigit() else 0)
            else:
                data = {"id": next_id, "stock": 0, **fmt}
                new.append([data.get(h, "") for h in headers])
                ids.append(next_id)
                by_name[str(d["name"]).strip().lower()] = len(vals) + len(new)
                next_id += 1
        if upd:
            ws.batch_update(upd, value_input_option="RAW")
        if new:
            ws.append_rows(new, value_input_option="RAW")
        _invalidate()
        return {"added": len(new), "updated": len(upd), "ids": ids}


def delete_product(pid: int) -> bool:
    with _lock:
        ws = _pws()
        idx = _find_row(ws.get_all_values(), pid)
        if idx is None:
            return False
        ws.delete_rows(idx)
        _invalidate()
        return True


# ------------------------------------------------------------------- ombor
def _apply_stock(alloc: dict, sign: int):
    """Ombordan ayirish (sign=-1) yoki qaytarish (sign=+1). Natija 0 dan pastga tushmaydi."""
    alloc = {int(k): int(v) for k, v in (alloc or {}).items() if int(v)}
    if not alloc:
        return
    ws = _pws()
    vals = ws.get_all_values()
    if not vals:
        return
    headers = _ensure_cols(ws, [h.strip().lower() for h in vals[0]], PRODUCT_EXTRA)
    col = headers.index("stock")
    upd = []
    for pid, n in alloc.items():
        idx = _find_row(vals, pid)
        if idx is None:
            continue
        row = vals[idx - 1]
        cur = (_int_or_none(row[col]) if len(row) > col else 0) or 0
        upd.append({"range": gspread.utils.rowcol_to_a1(idx, col + 1), "values": [[max(0, cur + sign * n)]]})
    if upd:
        ws.batch_update(upd, value_input_option="RAW")
    _invalidate()


def adjust_stock(pid: int, delta=None, value=None):
    """Bitta mahsulot ombor sonini o'zgartiradi. Yangi qiymatni qaytaradi (topilmasa None)."""
    with _lock:
        ws = _pws()
        vals = ws.get_all_values()
        idx = _find_row(vals, pid) if vals else None
        if idx is None:
            return None
        headers = _ensure_cols(ws, [h.strip().lower() for h in vals[0]], PRODUCT_EXTRA)
        col = headers.index("stock")
        row = vals[idx - 1]
        cur = (_int_or_none(row[col]) if len(row) > col else 0) or 0
        new = max(0, int(value) if value is not None else cur + int(delta or 0))
        ws.update_cell(idx, col + 1, new)
        _invalidate()
        return new


# -------------------------------------------------------------- buyurtmalar
def _append_order(meta: dict, built: dict, summary: str) -> int:
    ws = _orders_ws()
    ids = [int(x) for x in ws.col_values(1)[1:] if str(x).strip().isdigit()]
    order_id = max(ids, default=0) + 1
    lines = built["lines"]
    units = sum(l["qty"] for l in lines if l["k"] != "b")
    bonus = ", ".join(f"{l['name']} ×{l['qty']}" for l in lines if l["k"] == "b")
    single = len([l for l in lines if l["k"] != "b"]) == 1
    first = next((l for l in lines if l["k"] != "b"), lines[0])
    row = [
        order_id, dt.datetime.now(TASHKENT).strftime("%Y-%m-%d %H:%M"), meta["user_id"],
        meta["username"], meta["name"], meta["phone"],
        first["id"] if single else "", summary, units,
        ", ".join(sorted({l["color"] for l in lines if l.get("color")})),
        first["unit"] if single else "", built["total"],
        meta.get("lat", ""), meta.get("lon", ""), meta.get("address", ""),
        meta.get("comment", ""), "Yangi", meta.get("lang", "uz"),
        json.dumps(lines, ensure_ascii=False, separators=(",", ":")), built["discount"], bonus, "",
    ]
    # RAW: "+998..." raqami songa aylanib "+" yo'qolmasligi uchun
    ws.append_row(row, value_input_option="RAW")
    _ocache["t"] = 0.0
    return order_id


def create_order(build, meta: dict, summarize):
    """Narxlash, ombordan ayirish va yozish BIR LOCK ichida — ikki mijoz bir xil omborni olib ketmasin."""
    with _lock:
        prods = {p["id"]: p for p in products(True, force=True)}
        built = build(prods, promos(force=True), sets(force=True))
        _apply_stock(built["alloc"], -1)
        try:
            oid = _append_order(meta, built, summarize(built["lines"]))
        except Exception:
            _apply_stock(built["alloc"], +1)
            raise
        return oid, built


def _norm_order(r: dict) -> dict:
    d = dict(r)
    d["id"] = _int_or_none(r.get("id", "")) or 0
    d["status"] = str(r.get("status", "")).strip() or "Yangi"
    d["jami"] = _int_or_none(r.get("jami", "")) or 0
    d["chegirma"] = _int_or_none(r.get("chegirma", "")) or 0
    d["telefon"] = str(r.get("telefon", ""))
    try:
        lines = json.loads(r.get("lines") or "[]")
        if not isinstance(lines, list):
            lines = []
    except ValueError:
        lines = []
    if not lines and r.get("mahsulot"):  # eski (savatsiz) buyurtma
        qty = _int_or_none(r.get("soni", "")) or 1
        lines = [{"k": "p", "id": _int_or_none(r.get("mahsulot_id", "")), "name": str(r.get("mahsulot", "")),
                  "name_ru": "", "qty": qty, "color": str(r.get("rang", "")), "unit": _int_or_none(r.get("narx", "")) or 0,
                  "total": d["jami"], "alloc": {}}]
    d["lines"] = lines
    return d


def orders_all(force: bool = False) -> list:
    with _lock:
        if force or time.time() - _ocache["t"] > 12:
            _ocache.update(t=time.time(), data=[_norm_order(r) for r in _orders_ws().get_all_records()])
        return list(_ocache["data"])


def list_orders(view: str = "active", limit: int = 200) -> list:
    """view: active — tugallanmagan; history — yetkazilgan va bekor qilingan (eng yangisi birinchi)."""
    rows = [o for o in orders_all(force=True) if (o["status"] in DONE_STATES) == (view == "history")]
    rows.sort(key=lambda o: o["id"], reverse=True)
    return rows[:limit]


def set_status(order_id: int, status: str):
    """Statusni yangilaydi (+ yopilgan sana, ombor qaytarish). Buyurtmani dict qaytaradi, `prev` — oldingi holat."""
    with _lock:
        ws = _orders_ws()
        ids = [str(x).strip() for x in ws.col_values(1)]
        try:
            row_no = ids.index(str(order_id)) + 1
        except ValueError:
            return None
        if row_no == 1:
            return None
        vals = ws.row_values(row_no)
        vals += [""] * (len(ORDER_HEADERS) - len(vals))
        d = dict(zip(ORDER_HEADERS, vals))
        prev = d["status"] or "Yangi"
        closed = dt.datetime.now(TASHKENT).strftime("%Y-%m-%d %H:%M") if status in DONE_STATES else ""
        ws.batch_update([
            {"range": gspread.utils.rowcol_to_a1(row_no, ORDER_HEADERS.index("status") + 1), "values": [[status]]},
            {"range": gspread.utils.rowcol_to_a1(row_no, ORDER_HEADERS.index("yopilgan") + 1), "values": [[closed]]},
        ], value_input_option="RAW")
        try:
            lines = json.loads(d.get("lines") or "[]")
        except ValueError:
            lines = []
        alloc = alloc_of(lines)
        if status == "Bekor qilindi" and prev != "Bekor qilindi":
            _apply_stock(alloc, +1)       # bekor qilindi — tayyor mahsulot omborga qaytadi
        elif prev == "Bekor qilindi" and status != "Bekor qilindi":
            _apply_stock(alloc, -1)       # bekor qilingan buyurtma qayta ochildi
        d["status"], d["prev"], d["yopilgan"] = status, prev, closed
        d["lines"] = lines
        _ocache["t"] = 0.0
        return d


# --------------------------------------------------- aksiyalar va setlar (umumiy)
def _tws(name: str, headers: list):
    sh = _sh()
    try:
        ws = sh.worksheet(name)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(name, rows=200, cols=len(headers))
        ws.append_row(headers)
        return ws
    if not ws.row_values(1):
        _need_cols(ws, len(headers))
        ws.append_row(headers)
    return ws


def _cached(name: str, loader, force: bool = False):
    with _lock:
        hit = _tcache.get(name)
        if force or not hit or time.time() - hit[0] > 60:
            hit = (time.time(), loader())
            _tcache[name] = hit
        return list(hit[1])


def _t_add(name: str, headers: list, d: dict) -> int:
    with _lock:
        ws = _tws(name, headers)
        vals = ws.get_all_values()
        hdr = [h.strip().lower() for h in vals[0]]
        ids = [int(r[0]) for r in vals[1:] if r and str(r[0]).strip().isdigit()]
        rid = max(ids, default=0) + 1
        data = {"id": rid, **d}
        ws.append_row([data.get(h, "") for h in hdr], value_input_option="RAW")
        _tcache.pop(name, None)
        return rid


def _t_update(name: str, headers: list, rid: int, d: dict) -> bool:
    with _lock:
        ws = _tws(name, headers)
        vals = ws.get_all_values()
        idx = _find_row(vals, rid)
        if idx is None:
            return False
        hdr = [h.strip().lower() for h in vals[0]]
        row = list(vals[idx - 1]) + [""] * (len(hdr) - len(vals[idx - 1]))
        for k, v in d.items():
            if k in hdr and k != "id":
                row[hdr.index(k)] = v
        ws.update(values=[row], range_name=f"A{idx}", value_input_option="RAW")
        _tcache.pop(name, None)
        return True


def _t_delete(name: str, headers: list, rid: int) -> bool:
    with _lock:
        ws = _tws(name, headers)
        idx = _find_row(ws.get_all_values(), rid)
        if idx is None:
            return False
        ws.delete_rows(idx)
        _tcache.pop(name, None)
        return True


def _ids(v) -> list:
    return [int(x) for x in _split(v) if x.isdigit()]


# ------------------------------------------------------------------ aksiyalar
def _load_promos() -> list:
    out = []
    for r in _tws("Promos", PROMO_HEADERS).get_all_records():
        rid = _int_or_none(r.get("id", ""))
        typ = str(r.get("type", "")).strip().lower()
        if rid is None or typ not in ("percent", "bulk", "bonus"):
            continue
        out.append({
            "id": rid, "title_uz": str(r.get("title_uz", "")).strip(), "title_ru": str(r.get("title_ru", "")).strip(),
            "type": typ, "products": _ids(r.get("products", "")),
            "percent": min(90, max(0, _int_or_none(r.get("percent", "")) or 0)),
            "min_qty": max(1, _int_or_none(r.get("min_qty", "")) or 1),
            "bonus_product": _int_or_none(r.get("bonus_product", "")),
            "bonus_qty": max(0, _int_or_none(r.get("bonus_qty", "")) or 0),
            "start": str(r.get("start", "")).strip()[:10], "end": str(r.get("end", "")).strip()[:10],
            "active": str(r.get("active", "1")).strip().lower() in ("1", "true", "ha", "yes", ""),
        })
    return out


def promos(include_inactive: bool = True, force: bool = False) -> list:
    data = _cached("Promos", _load_promos, force)
    return data if include_inactive else [p for p in data if p["active"]]


def _promo_row(d: dict) -> dict:
    return {
        "title_uz": d["title_uz"], "title_ru": d["title_ru"], "type": d["type"],
        "products": ", ".join(str(i) for i in d["products"]), "percent": d["percent"], "min_qty": d["min_qty"],
        "bonus_product": d["bonus_product"] or "", "bonus_qty": d["bonus_qty"],
        "start": d["start"], "end": d["end"], "active": 1 if d["active"] else 0,
    }


def add_promo(d: dict) -> int:
    return _t_add("Promos", PROMO_HEADERS, _promo_row(d))


def update_promo(rid: int, d: dict) -> bool:
    return _t_update("Promos", PROMO_HEADERS, rid, _promo_row(d))


def delete_promo(rid: int) -> bool:
    return _t_delete("Promos", PROMO_HEADERS, rid)


# --------------------------------------------------------------------- setlar
def _load_sets() -> list:
    out = []
    for r in _tws("Sets", SET_HEADERS).get_all_records():
        rid = _int_or_none(r.get("id", ""))
        name = str(r.get("name_uz", "")).strip()
        if rid is None or not name:
            continue
        items = []
        for part in _split(r.get("items", "")):
            a, _, b = part.partition(":")
            if a.strip().isdigit():
                items.append((int(a), max(1, int(b)) if b.strip().isdigit() else 1))
        refs = _split(r.get("photo", ""))
        out.append({
            "id": rid, "name_uz": name, "name_ru": str(r.get("name_ru", "")).strip(),
            "desc_uz": str(r.get("desc_uz", "")).strip(), "desc_ru": str(r.get("desc_ru", "")).strip(),
            "items": items, "refs": refs, "photos": [photo_url(x) for x in refs],
            "price": max(0, _int_or_none(r.get("price", "")) or 0),
            "active": str(r.get("active", "1")).strip().lower() in ("1", "true", "ha", "yes", ""),
            "sort": _int_or_none(r.get("sort", "")) or 0,
        })
    out.sort(key=lambda x: (x["sort"], x["id"]))
    return out


def sets(include_inactive: bool = True, force: bool = False) -> list:
    data = _cached("Sets", _load_sets, force)
    return data if include_inactive else [s for s in data if s["active"]]


def _set_row(d: dict) -> dict:
    return {
        "name_uz": d["name_uz"], "name_ru": d["name_ru"], "desc_uz": d["desc_uz"], "desc_ru": d["desc_ru"],
        "items": ", ".join(f"{i['id']}:{i['qty']}" for i in d["items"]), "price": d["price"],
        "photo": ", ".join(d["photos"]), "active": 1 if d["active"] else 0,
    }


def add_set(d: dict) -> int:
    top = max((x["sort"] for x in sets()), default=0)
    return _t_add("Sets", SET_HEADERS, {**_set_row(d), "sort": top + 10})


def update_set(rid: int, d: dict) -> bool:
    return _t_update("Sets", SET_HEADERS, rid, _set_row(d))


def delete_set(rid: int) -> bool:
    return _t_delete("Sets", SET_HEADERS, rid)


# ------------------------------------------------------------- kategoriyalar
def _cats_ws():
    sh = _sh()
    try:
        return sh.worksheet("Categories")
    except gspread.WorksheetNotFound:
        pass
    ws = sh.add_worksheet("Categories", rows=100, cols=len(CAT_HEADERS))
    ws.append_row(CAT_HEADERS)
    for i, (uz, ru, emoji) in enumerate(CAT_SEED, start=1):
        ws.append_row([i, uz, ru, emoji, i * 10], value_input_option="RAW")
    return ws


def _load_cats() -> list:
    out = []
    for r in _cats_ws().get_all_records():
        cid = _int_or_none(r.get("id", ""))
        name = str(r.get("name_uz", "")).strip()
        if cid is None or not name:
            continue
        out.append({
            "id": cid,
            "name_uz": name,
            "name_ru": str(r.get("name_ru", "")).strip(),
            "emoji": str(r.get("emoji", "")).strip(),
            "sort": _int_or_none(r.get("sort", "")) or 0,
        })
    out.sort(key=lambda c: (c["sort"], c["id"]))
    return out


def categories(force: bool = False) -> list:
    with _lock:
        if force or _catcache["t"] == 0.0 or time.time() - _catcache["t"] > 60:
            _catcache.update(t=time.time(), data=_load_cats())
        return list(_catcache["data"])


def _cat_invalidate():
    _catcache["t"] = 0.0


def add_category(d: dict) -> int:
    with _lock:
        ws = _cats_ws()
        vals = ws.get_all_values()
        headers = [h.strip().lower() for h in vals[0]]
        ids = [int(r[0]) for r in vals[1:] if r and str(r[0]).strip().isdigit()]
        cid = max(ids, default=0) + 1
        top = max((c["sort"] for c in _load_cats()), default=0)
        data = {"id": cid, "name_uz": d["name_uz"], "name_ru": d.get("name_ru", ""),
                "emoji": d.get("emoji", ""), "sort": top + 10}
        ws.append_row([data.get(h, "") for h in headers], value_input_option="RAW")
        _cat_invalidate()
        return cid


def update_category(cid: int, d: dict) -> bool:
    with _lock:
        ws = _cats_ws()
        vals = ws.get_all_values()
        idx = _find_row(vals, cid)
        if idx is None:
            return False
        headers = [h.strip().lower() for h in vals[0]]
        row = list(vals[idx - 1]) + [""] * (len(headers) - len(vals[idx - 1]))
        for k in ("name_uz", "name_ru", "emoji"):
            if k in headers:
                row[headers.index(k)] = d.get(k, "")
        if "id" in headers:
            row[headers.index("id")] = cid
        ws.update(values=[row], range_name=f"A{idx}", value_input_option="RAW")
        _cat_invalidate()
        return True


def delete_category(cid: int) -> bool:
    with _lock:
        ws = _cats_ws()
        idx = _find_row(ws.get_all_values(), cid)
        if idx is None:
            return False
        ws.delete_rows(idx)
        _cat_invalidate()
        return True


def move_category(cid: int, direction: int) -> bool:
    """Kategoriyani ro'yxatda yuqoriga (-1) yoki pastga (+1) suradi."""
    with _lock:
        cats = _load_cats()
        i = next((k for k, c in enumerate(cats) if c["id"] == cid), None)
        j = None if i is None else i + direction
        if i is None or j < 0 or j >= len(cats):
            return False
        cats[i], cats[j] = cats[j], cats[i]
        new_sort = {c["id"]: (k + 1) * 10 for k, c in enumerate(cats)}
        ws = _cats_ws()
        vals = ws.get_all_values()
        headers = [h.strip().lower() for h in vals[0]]
        col = headers.index("sort") + 1
        column = []
        for row in vals[1:]:
            rid = _int_or_none(row[0]) if row else None
            old = row[col - 1] if len(row) >= col else ""
            column.append([new_sort.get(rid, old)])
        letter = gspread.utils.rowcol_to_a1(1, col)[:-1]
        ws.update(values=column, range_name=f"{letter}2:{letter}{len(vals)}", value_input_option="RAW")
        _cat_invalidate()
        return True
