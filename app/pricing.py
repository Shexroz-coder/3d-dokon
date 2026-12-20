"""Narx hisoblash (sof funksiyalar): aksiyalar, miqdor chegirmalari, bonuslar, setlar, ombor.

Frontend (webapp/app.js) dagi priceFor() aynan shu qoidalarni takrorlaydi.
Qoidalar:
  * percent — tanlangan mahsulotlarga (yoki hammasiga) foizli chegirma, sanalar oralig'ida;
  * bulk    — mahsulotdan kamida min_qty dona olinsa foizli chegirma;
  * bonus   — mahsulotdan kamida min_qty dona olinsa bonus_qty dona sovg'a (bonus_product);
  * bir mahsulotga eng katta foiz qo'llanadi (chegirmalar qo'shilmaydi);
  * chegirmali narx 100 so'mgacha yaxlitlanadi (butun sonlar bilan, JS bilan bir xil natija).
"""
import datetime as dt

TASHKENT = dt.timezone(dt.timedelta(hours=5))
MAX_LINE_QTY = 50
MAX_SET_QTY = 20


class OrderError(Exception):
    """key — main.MSG dagi xabar kaliti."""

    def __init__(self, key: str, **kw):
        super().__init__(key)
        self.key = key
        self.kw = kw


def today() -> dt.date:
    return dt.datetime.now(TASHKENT).date()


def discounted(base: int, pct: int) -> int:
    if pct <= 0:
        return base
    return ((base * (100 - pct)) // 100 + 50) // 100 * 100


def _date(s):
    try:
        return dt.date.fromisoformat(str(s)) if s else None
    except ValueError:
        return None


def promo_live(pr: dict, day: dt.date) -> bool:
    if not pr.get("active"):
        return False
    s, e = _date(pr.get("start")), _date(pr.get("end"))
    return (s is None or day >= s) and (e is None or day <= e)


def applies(pr: dict, pid: int) -> bool:
    return not pr.get("products") or pid in pr["products"]


def best_discount(pid: int, qty: int, promos: list, day: dt.date):
    """(foiz, aksiya) — shu mahsulot va miqdor uchun eng katta chegirma."""
    best, who = 0, None
    for pr in promos:
        if not promo_live(pr, day) or not applies(pr, pid):
            continue
        if pr["type"] == "percent" or (pr["type"] == "bulk" and qty >= pr["min_qty"]):
            if pr["percent"] > best:
                best, who = pr["percent"], pr
    return best, who


def bonuses_for(pid: int, qty: int, promos: list, day: dt.date) -> list:
    return [pr for pr in promos
            if pr["type"] == "bonus" and promo_live(pr, day) and applies(pr, pid)
            and qty >= pr["min_qty"] and pr.get("bonus_product") and pr.get("bonus_qty", 0) > 0]


# ------------------------------------------------------------ ommaviy ko'rinish
def lead_of(p: dict, default_days: int) -> int:
    return p.get("lead_days") or default_days


def public_product(p: dict, promos: list, day: dt.date, by_id: dict, default_days: int, admin: bool = False) -> dict:
    """Mijozga yuboriladigan mahsulot: chegirma, miqdor chegirmalari, bonuslar, ombor."""
    flat, who = best_discount(p["id"], 1, [x for x in promos if x["type"] == "percent"], day)
    tiers = sorted(
        ({"min": x["min_qty"], "pct": x["percent"], "title_uz": x["title_uz"], "title_ru": x["title_ru"]}
         for x in promos if x["type"] == "bulk" and promo_live(x, day) and applies(x, p["id"])),
        key=lambda t: t["min"])
    bonus = []
    for x in promos:
        if x["type"] == "bonus" and promo_live(x, day) and applies(x, p["id"]) and x.get("bonus_product") in by_id and x["bonus_qty"] > 0:
            bp = by_id[x["bonus_product"]]
            bonus.append({"min": x["min_qty"], "qty": x["bonus_qty"], "pid": bp["id"], "name": bp["name"],
                          "name_ru": bp["name_ru"], "title_uz": x["title_uz"], "title_ru": x["title_ru"]})
    bonus.sort(key=lambda b: b["min"])
    out = {k: p[k] for k in ("id", "name", "name_ru", "price", "photos", "colors", "description",
                              "description_ru", "category", "active", "stock")}
    refs = p["refs"]
    out["color_photos"] = {c: refs.index(r) for c, r in (p.get("color_refs") or {}).items() if r in refs and c in p["colors"]}
    if admin:
        out["refs"] = p["refs"]
        out["lead_days_raw"] = p.get("lead_days")
    out.update(
        lead_days=lead_of(p, default_days),
        sale_pct=flat,
        sale_price=discounted(p["price"], flat),
        sale_title_uz=who["title_uz"] if who else "",
        sale_title_ru=who["title_ru"] if who else "",
        sale_end=(who or {}).get("end", "") if who else "",
        tiers=tiers,
        bonuses=bonus,
    )
    return out


def public_set(s: dict, by_id: dict, default_days: int) -> dict:
    items, full, ready, lead, broken = [], 0, True, 0, False
    for pid, q in s["items"]:
        p = by_id.get(pid)
        if not p:
            broken = True
            continue
        full += p["price"] * q
        if p["stock"] < q:
            ready = False
            lead = max(lead, lead_of(p, default_days))
        items.append({"id": pid, "qty": q, "name": p["name"], "name_ru": p["name_ru"],
                      "photo": p["photos"][0] if p["photos"] else "", "price": p["price"],
                      "stock": p["stock"]})
    save = max(0, full - s["price"])
    return {
        "id": s["id"], "name": s["name_uz"], "name_ru": s["name_ru"], "desc": s["desc_uz"], "desc_ru": s["desc_ru"],
        "price": s["price"], "full": full, "save": save, "pct": round(save * 100 / full) if full else 0,
        "photos": s["photos"], "refs": s["refs"], "items": items, "active": s["active"],
        "ready": ready and not broken, "lead_days": lead, "broken": broken,
    }


def public_promo(pr: dict, day: dt.date, by_id: dict) -> dict:
    d = dict(pr)
    d["live"] = promo_live(pr, day)
    bp = by_id.get(pr.get("bonus_product"))
    d["bonus_name"], d["bonus_name_ru"] = (bp["name"], bp["name_ru"]) if bp else ("", "")
    return d


# ------------------------------------------------------------ buyurtma qatorlari
def build_order(items: list, prods: dict, sets: dict, promos: list, day: dt.date, default_days: int) -> dict:
    """Savatni narxlaydi va ombordan ajratadi. prods/sets — id bo'yicha lug'at.

    Qaytaradi: {lines, total, discount, alloc, lead_days, preorder}
    OrderError(key) — mijozga ko'rsatiladigan xato.
    """
    # 1) bir xil qatorlarni birlashtirish
    merged: dict = {}
    for it in items:
        kind, iid, qty, color = it["kind"], int(it["id"]), int(it["qty"]), (it.get("color") or "").strip()
        if qty < 1:
            raise OrderError("bad_qty")
        if kind == "s":
            color = ""
        key = (kind, iid, color)
        merged[key] = merged.get(key, 0) + qty
    if not merged:
        raise OrderError("no_items")

    # 2) tekshirish
    prod_qty: dict = {}
    for (kind, iid, color), qty in merged.items():
        if kind == "p":
            p = prods.get(iid)
            if not p or not p["active"]:
                raise OrderError("no_product")
            if p["colors"] and color not in p["colors"]:
                raise OrderError("pick_color", name=p["name"])
            if qty > MAX_LINE_QTY * 4:
                raise OrderError("bad_qty")
            prod_qty[iid] = prod_qty.get(iid, 0) + qty
        elif kind == "s":
            s = sets.get(iid)
            if not s or not s["active"] or s["broken"]:
                raise OrderError("no_set")
            if qty > MAX_SET_QTY:
                raise OrderError("bad_qty")
        else:
            raise OrderError("bad_item")

    remaining = {pid: p["stock"] for pid, p in prods.items()}
    alloc: dict = {}
    lead = 0

    def take(pid: int, need: int):
        nonlocal lead
        got = min(need, remaining.get(pid, 0))
        remaining[pid] = remaining.get(pid, 0) - got
        if got:
            alloc[pid] = alloc.get(pid, 0) + got
        if got < need:
            lead = max(lead, lead_of(prods[pid], default_days))
        return got

    lines, total, discount = [], 0, 0
    bonus_done = set()
    bonus_lines = []
    for (kind, iid, color), qty in merged.items():
        if kind == "p":
            p = prods[iid]
            pct, who = best_discount(iid, prod_qty[iid], promos, day)
            unit = discounted(p["price"], pct)
            ready = take(iid, qty)
            line = {"k": "p", "id": iid, "name": p["name"], "name_ru": p["name_ru"], "qty": qty, "color": color,
                    "base": p["price"], "unit": unit, "pct": pct, "total": unit * qty,
                    "promo": who["title_uz"] if who else "", "promo_ru": who["title_ru"] if who else "",
                    "ready": ready, "alloc": {str(iid): ready} if ready else {}}
            lines.append(line)
            total += line["total"]
            discount += (p["price"] - unit) * qty
            if iid not in bonus_done:
                bonus_done.add(iid)
                for pr in bonuses_for(iid, prod_qty[iid], promos, day):
                    bp = prods.get(pr["bonus_product"])
                    if not bp or not bp["active"]:
                        continue
                    got = take(bp["id"], pr["bonus_qty"])
                    bonus_lines.append({"k": "b", "id": bp["id"], "name": bp["name"], "name_ru": bp["name_ru"],
                                        "qty": pr["bonus_qty"], "color": "", "base": bp["price"], "unit": 0, "pct": 100,
                                        "total": 0, "promo": pr["title_uz"], "promo_ru": pr["title_ru"], "ready": got,
                                        "alloc": {str(bp["id"]): got} if got else {}, "for": iid})
        else:
            s = sets[iid]
            parts, a_ok = [], True
            line_alloc: dict = {}
            for it in s["items"]:
                need = it["qty"] * qty
                got = take(it["id"], need)
                if got:
                    line_alloc[str(it["id"])] = line_alloc.get(str(it["id"]), 0) + got
                a_ok = a_ok and got >= need
                parts.append({"id": it["id"], "name": it["name"], "name_ru": it["name_ru"], "qty": it["qty"] * qty, "ready": got})
            line = {"k": "s", "id": iid, "name": s["name"], "name_ru": s["name_ru"], "qty": qty, "color": "",
                    "base": s["full"], "unit": s["price"], "pct": s["pct"], "total": s["price"] * qty,
                    "promo": "", "promo_ru": "", "ready": qty if a_ok else 0, "alloc": line_alloc, "parts": parts}
            lines.append(line)
            total += line["total"]
            discount += max(0, s["full"] - s["price"]) * qty
    lines.extend(bonus_lines)
    all_ready = all(l["ready"] >= l["qty"] for l in lines)
    return {"lines": lines, "total": total, "discount": discount, "alloc": alloc,
            "lead_days": 0 if all_ready else (lead or default_days), "preorder": not all_ready}


def alloc_of(lines: list) -> dict:
    out: dict = {}
    for l in lines:
        for k, v in (l.get("alloc") or {}).items():
            out[int(k)] = out.get(int(k), 0) + int(v)
    return out


def summary_text(lines: list, lang: str = "uz") -> str:
    parts = []
    for l in lines:
        n = (l.get("name_ru") if lang == "ru" else "") or l["name"]
        s = f"{n} ×{l['qty']}"
        if l.get("color"):
            s += f" ({l['color']})"
        if l["k"] == "b":
            s = "🎁 " + s
        parts.append(s)
    return ", ".join(parts)
