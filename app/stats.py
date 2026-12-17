"""Savdo hisoboti (sof funksiya). "Sotuv" = holati «Yetkazildi» bo'lgan buyurtma
(to'lov yetkazilganda olinadi), sana — yopilgan sana (bo'lmasa buyurtma sanasi)."""
import datetime as dt

DONE, CANCEL = "Yetkazildi", "Bekor qilindi"


def _day(s: str):
    try:
        return dt.datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _agg(rows):
    return {"sum": sum(r["total"] for r in rows), "orders": len(rows), "units": sum(r["units"] for r in rows)}


def compute(orders: list, products: list, today: dt.date, low_stock: int = 3) -> dict:
    sales, pending, cancelled = [], [], 0
    for o in orders:
        st = o.get("status") or "Yangi"
        lines = o.get("lines") or []
        row = {
            "day": _day(o.get("yopilgan") or o.get("sana")) or _day(o.get("sana")),
            "total": int(o.get("jami") or 0),
            "units": sum(int(l.get("qty", 0)) for l in lines if l.get("k") != "b"),
            "lines": lines,
        }
        if st == DONE and row["day"]:
            sales.append(row)
        elif st == CANCEL:
            cancelled += 1
        else:
            pending.append(row)

    def between(a, b):
        return [r for r in sales if a <= r["day"] <= b]

    month_start = today.replace(day=1)
    week_start = today - dt.timedelta(days=today.weekday())
    summary = {
        "today": _agg(between(today, today)),
        "yesterday": _agg(between(today - dt.timedelta(days=1), today - dt.timedelta(days=1))),
        "week": _agg(between(week_start, today)),
        "month": _agg(between(month_start, today)),
        "all": _agg(sales),
    }
    last_month_end = month_start - dt.timedelta(days=1)
    summary["prev_month"] = _agg(between(last_month_end.replace(day=1), last_month_end))
    summary["prev_week"] = _agg(between(week_start - dt.timedelta(days=7), week_start - dt.timedelta(days=1)))

    daily = []
    for i in range(13, -1, -1):
        d = today - dt.timedelta(days=i)
        a = _agg(between(d, d))
        daily.append({"d": d.isoformat(), **a})

    weekly = []
    for i in range(7, -1, -1):
        ws = week_start - dt.timedelta(days=7 * i)
        a = _agg(between(ws, ws + dt.timedelta(days=6)))
        weekly.append({"d": ws.isoformat(), **a})

    monthly = []
    y, m = today.year, today.month
    months = []
    for _ in range(6):
        months.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    for (y, m) in reversed(months):
        a = _agg([r for r in sales if (r["day"].year, r["day"].month) == (y, m)])
        monthly.append({"d": f"{y}-{m:02d}", **a})

    by_name: dict = {}
    bonus_units = 0
    by_id = {p["id"]: p for p in products}
    for r in sales:
        for l in r["lines"]:
            if l.get("k") == "b":
                bonus_units += int(l.get("qty", 0))
                continue
            key = (l.get("k", "p"), l.get("id"))
            e = by_name.setdefault(key, {"k": key[0], "id": key[1], "name": l.get("name", ""), "name_ru": l.get("name_ru", ""),
                                        "units": 0, "sum": 0})
            p = by_id.get(l.get("id")) if key[0] == "p" else None
            if p:
                e["name"], e["name_ru"] = p["name"], p["name_ru"]
            e["units"] += int(l.get("qty", 0))
            e["sum"] += int(l.get("total", 0))
    top = sorted(by_name.values(), key=lambda e: (-e["units"], -e["sum"]))[:8]

    total_ready = sum(p["stock"] for p in products if p["active"])
    stock = {
        "ready_units": total_ready,
        "value": sum(p["stock"] * p["price"] for p in products if p["active"]),
        "out": sum(1 for p in products if p["active"] and p["stock"] <= 0),
        "low": [{"id": p["id"], "name": p["name"], "name_ru": p["name_ru"], "stock": p["stock"]}
                for p in sorted(products, key=lambda x: x["stock"]) if p["active"] and 0 < p["stock"] <= low_stock],
        "low_limit": low_stock,
    }
    return {
        "summary": summary, "daily": daily, "weekly": weekly, "monthly": monthly, "top": top,
        "pending": _agg(pending), "cancelled": cancelled, "bonus_units": bonus_units,
        "avg_check": (summary["all"]["sum"] // summary["all"]["orders"]) if summary["all"]["orders"] else 0,
        "stock": stock,
    }
