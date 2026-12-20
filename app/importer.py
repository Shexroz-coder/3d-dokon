"""Mahsulotlarni Excel (.xlsx) + rasmlar (.zip) orqali ommaviy kiritish.

Fayl formati:
  * .zip  — ichida bitta .xlsx va rasmlar (.jpg/.jpeg/.png/.webp), papkalar bo'lishi mumkin
  * .xlsx — rasmsiz yoki rasmlari http(s) havola bo'lgan holda

Ustunlar (nomlari moslashuvchan, katta-kichik harf farq qilmaydi):
  nom_uz*, nom_ru, narx*, kategoriya_uz, kategoriya_ru, tavsif_uz, tavsif_ru,
  ranglar, rasmlar, rang_rasmlari, ombor, tayyorlash_kun, faol
Bo'sh katak: yangi mahsulotda — bo'sh, mavjud mahsulotda — o'zgartirilmaydi.
Mahsulot nom_uz bo'yicha taqqoslanadi: bor bo'lsa yangilanadi, yo'q bo'lsa qo'shiladi.
"""
from __future__ import annotations

import io
import re
import zipfile

IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")
MAX_FILES = 600
MAX_UNZIPPED = 120 * 1024 * 1024
MAX_ROWS = 300

ALIASES = {
    "name": ["nom_uz", "nom", "nomi", "name", "name_uz", "название", "название_uz"],
    "name_ru": ["nom_ru", "name_ru", "название_ru", "название_рус", "ruscha_nom"],
    "price": ["narx", "narxi", "price", "цена", "narx_som"],
    "cat_uz": ["kategoriya_uz", "kategoriya", "category", "category_uz", "категория"],
    "cat_ru": ["kategoriya_ru", "category_ru", "категория_ru"],
    "description": ["tavsif_uz", "tavsif", "description", "description_uz", "описание"],
    "description_ru": ["tavsif_ru", "description_ru", "описание_ru"],
    "colors": ["ranglar", "rang", "colors", "цвета"],
    "photos": ["rasmlar", "rasm", "photos", "images", "фото"],
    "color_photos": ["rang_rasmlari", "rang_rasm", "color_photos", "фото_цветов"],
    "stock": ["ombor", "stock", "soni", "sklad", "склад"],
    "lead_days": ["tayyorlash_kun", "tayyorlash", "lead_days", "срок"],
    "active": ["faol", "active", "ko'rinsin", "korinsin", "активен"],
}

MSG = {
    "uz": {
        "no_xlsx": "Faylda Excel (.xlsx) topilmadi",
        "many_xlsx": "Zip ichida bir nechta Excel bor — faqat bittasi bo'lsin",
        "bad_file": "Fayl ochilmadi. .zip yoki .xlsx yuboring",
        "too_many_files": "Zip ichida fayllar juda ko'p",
        "too_big": "Zip juda katta",
        "no_header": "Birinchi qatorda ustun nomlari bo'lishi kerak (nom_uz va narx majburiy)",
        "no_rows": "Mahsulot qatorlari topilmadi",
        "too_many_rows": f"Bir martada {MAX_ROWS} tadan ko'p mahsulot kiritib bo'lmaydi",
        "name": "nom_uz bo'sh yoki 80 belgidan uzun",
        "name_ru": "nom_ru 80 belgidan uzun",
        "price": "narx noto'g'ri (0 dan 100 000 000 gacha son)",
        "desc": "tavsif 600 belgidan uzun",
        "dup": "'{v}' nomi faylda takrorlangan",
        "colors": "ranglar: ko'pi bilan 12 ta, har biri 30 belgidan qisqa",
        "photos": "rasmlar: ko'pi bilan 8 ta",
        "img_missing": "rasm topilmadi: {v}",
        "cp_format": "rang_rasmlari noto'g'ri: '{v}' (to'g'ri: Qora=1.jpg; Oq=2.jpg)",
        "cp_color": "rang_rasmlari: '{v}' rangi 'ranglar' ustunida yo'q",
        "stock": "ombor 0 dan 100 000 gacha butun son bo'lsin",
        "lead": "tayyorlash_kun 0 dan 365 gacha butun son bo'lsin",
        "active": "faol: ha yoki yo'q deb yozing",
        "img_bad": "rasm o'qilmadi: {v}",
        "img_fail": "rasm yuklanmadi: {v}",
    },
    "ru": {
        "no_xlsx": "В файле не найден Excel (.xlsx)",
        "many_xlsx": "В архиве несколько Excel — нужен только один",
        "bad_file": "Не удалось открыть файл. Отправьте .zip или .xlsx",
        "too_many_files": "Слишком много файлов в архиве",
        "too_big": "Архив слишком большой",
        "no_header": "В первой строке должны быть названия столбцов (nom_uz и narx обязательны)",
        "no_rows": "Строки с товарами не найдены",
        "too_many_rows": f"За один раз нельзя загрузить больше {MAX_ROWS} товаров",
        "name": "nom_uz пустое или длиннее 80 символов",
        "name_ru": "nom_ru длиннее 80 символов",
        "price": "неверная цена (число от 0 до 100 000 000)",
        "desc": "описание длиннее 600 символов",
        "dup": "Название '{v}' повторяется в файле",
        "colors": "ranglar: не более 12 цветов, каждый короче 30 символов",
        "photos": "rasmlar: не более 8 фото",
        "img_missing": "фото не найдено: {v}",
        "cp_format": "rang_rasmlari неверно: '{v}' (правильно: Qora=1.jpg; Oq=2.jpg)",
        "cp_color": "rang_rasmlari: цвета '{v}' нет в столбце 'ranglar'",
        "stock": "ombor — целое число от 0 до 100 000",
        "lead": "tayyorlash_kun — целое число от 0 до 365",
        "active": "faol: напишите ha или yo'q",
        "img_bad": "фото не читается: {v}",
        "img_fail": "фото не загрузилось: {v}",
    },
}


class ImportError_(Exception):
    def __init__(self, msg):
        super().__init__(msg)
        self.msg = msg


def _norm(h) -> str:
    s = str(h or "").strip().lower().replace("’", "'").replace("`", "'")
    s = re.sub(r"[\s\-]+", "_", s)
    return s.strip("_*")


def _map_headers(row) -> dict:
    idx = {}
    flat = {a: k for k, al in ALIASES.items() for a in al}
    for i, h in enumerate(row):
        k = flat.get(_norm(h))
        if k and k not in idx:
            idx[k] = i
    return idx


def _cell(row, idx, key) -> str:
    i = idx.get(key)
    if i is None or i >= len(row) or row[i] is None:
        return ""
    v = row[i]
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _int(s: str):
    s = s.replace(" ", "").replace("\xa0", "").replace(",", "").replace("'", "")
    if not s:
        return None
    try:
        f = float(s)
    except ValueError:
        raise ValueError
    if f != int(f):
        raise ValueError
    return int(f)


def _split(s: str) -> list:
    return [x.strip() for x in re.split(r"[,;\n]+", s) if x.strip()]


def read_container(raw: bytes, lang: str):
    """-> (xlsx_bytes, {kichik_harf_nom: bayt})"""
    m = MSG[lang]
    if zipfile.is_zipfile(io.BytesIO(raw)) and not _looks_xlsx(raw):
        try:
            z = zipfile.ZipFile(io.BytesIO(raw))
        except zipfile.BadZipFile:
            raise ImportError_(m["bad_file"])
        infos = [i for i in z.infolist() if not i.is_dir()]
        if len(infos) > MAX_FILES:
            raise ImportError_(m["too_many_files"])
        if sum(i.file_size for i in infos) > MAX_UNZIPPED:
            raise ImportError_(m["too_big"])
        xl, imgs = [], {}
        for i in infos:
            parts = i.filename.replace("\\", "/").split("/")
            base = parts[-1]
            if "__MACOSX" in parts or base.startswith(".") or base.startswith("~$"):
                continue
            low = base.lower()
            if low.endswith(".xlsx"):
                xl.append(i)
            elif low.endswith(IMG_EXT):
                imgs.setdefault(low, i)
        if not xl:
            raise ImportError_(m["no_xlsx"])
        if len(xl) > 1:
            raise ImportError_(m["many_xlsx"])
        return z.read(xl[0]), {k: z.read(v) for k, v in imgs.items()}
    if _looks_xlsx(raw):
        return raw, {}
    raise ImportError_(m["bad_file"])


def _looks_xlsx(raw: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            return "xl/workbook.xml" in z.namelist()
    except zipfile.BadZipFile:
        return False


def parse(raw: bytes, lang: str = "uz") -> dict:
    """-> {rows:[...], images:{...}, errors:[{row,msg}]}. Xatolar bo'lsa rows ishlatilmaydi."""
    import openpyxl
    lang = lang if lang in MSG else "uz"
    m = MSG[lang]
    xbytes, images = read_container(raw, lang)
    try:
        wb = openpyxl.load_workbook(io.BytesIO(xbytes), data_only=True, read_only=True)
    except Exception:
        raise ImportError_(m["bad_file"])
    ws = next((wb[n] for n in wb.sheetnames if _norm(n) in ("mahsulotlar", "products", "товары")), wb[wb.sheetnames[0]])
    it = ws.iter_rows(values_only=True)
    header = next(it, None)
    idx = _map_headers(header or [])
    if "name" not in idx or "price" not in idx:
        raise ImportError_(m["no_header"])
    errors, rows, seen = [], [], set()
    for n, r in enumerate(it, start=2):
        if r is None or all(c is None or str(c).strip() == "" for c in r):
            continue
        if str(r[0] or "").lstrip().startswith("#"):
            continue
        if len(rows) >= MAX_ROWS:
            raise ImportError_(m["too_many_rows"])
        errs = []
        e = lambda k, v="": errs.append({"row": n, "msg": m[k].format(v=v)})
        d = {"row": n}
        name = _cell(r, idx, "name")
        if not name or len(name) > 80:
            e("name")
        elif name.lower() in seen:
            e("dup", name)
        seen.add(name.lower())
        d["name"] = name
        try:
            price = _int(_cell(r, idx, "price"))
            if price is None or not (0 <= price <= 100_000_000):
                raise ValueError
        except ValueError:
            price = 0
            e("price")
        d["price"] = price
        d["name_ru"] = _cell(r, idx, "name_ru")
        if len(d["name_ru"]) > 80:
            e("name_ru")
        d["description"] = _cell(r, idx, "description")
        d["description_ru"] = _cell(r, idx, "description_ru")
        if len(d["description"]) > 600 or len(d["description_ru"]) > 600:
            e("desc")
        d["cat_uz"], d["cat_ru"] = _cell(r, idx, "cat_uz"), _cell(r, idx, "cat_ru")
        colors = _split(_cell(r, idx, "colors"))
        if len(colors) > 12 or any(len(c) > 30 for c in colors):
            e("colors")
        d["colors"] = colors
        # rasmlar (fayl nomlari yoki http havolalar)
        photos = _split(_cell(r, idx, "photos"))
        # rang -> rasm
        cmap = {}
        cp_raw = _cell(r, idx, "color_photos")
        for part in [x for x in re.split(r"[;\n]+", cp_raw) if x.strip()]:
            if "=" not in part:
                e("cp_format", part.strip())
                continue
            c, f = (x.strip() for x in part.split("=", 1))
            real = next((x for x in colors if x.lower() == c.lower()), None)
            if not real:
                e("cp_color", c)
                continue
            cmap[real] = f
            if f not in photos:
                photos.append(f)
        if len(photos) > 8:
            e("photos")

        def resolve(f):
            if re.match(r"^https?://", f, re.I):
                return f
            key = f.replace("\\", "/").split("/")[-1].lower()
            if key in images:
                return "file:" + key
            e("img_missing", f)
            return None
        res = {f: resolve(f) for f in dict.fromkeys(photos)}
        d["photos"] = [res[f] for f in photos if res.get(f)]
        d["color_refs"] = {c: res[f] for c, f in cmap.items() if res.get(f)}
        # ombor, tayyorlash, faol
        d["stock"] = d["lead_days"] = d["active"] = None
        try:
            v = _int(_cell(r, idx, "stock"))
            if v is not None and not (0 <= v <= 100_000):
                raise ValueError
            d["stock"] = v
        except ValueError:
            e("stock")
        try:
            v = _int(_cell(r, idx, "lead_days"))
            if v is not None and not (0 <= v <= 365):
                raise ValueError
            d["lead_days"] = v
        except ValueError:
            e("lead")
        a = _cell(r, idx, "active").lower().replace("’", "'")
        if a:
            if a in ("ha", "yes", "1", "true", "да", "+", "x", "✓"):
                d["active"] = True
            elif a in ("yo'q", "yoq", "yo`q", "no", "0", "false", "нет", "-"):
                d["active"] = False
            else:
                e("active")
        errors += errs
        rows.append(d)
    if not rows and not errors:
        raise ImportError_(m["no_rows"])
    return {"rows": rows, "images": images, "errors": errors}


def img_error(lang: str, key: str, name: str) -> str:
    return MSG.get(lang, MSG["uz"])[key].format(v=name)
