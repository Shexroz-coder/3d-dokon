import os

BOT_TOKEN = os.environ["BOT_TOKEN"]
BOT_USERNAME = os.environ.get("BOT_USERNAME", "").lstrip("@")
APP_SHORT_NAME = os.environ.get("APP_SHORT_NAME", "shop")
ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip()]
SHEET_ID = os.environ["SHEET_ID"]
GOOGLE_CREDS_JSON = os.environ["GOOGLE_CREDS_JSON"]
WEBAPP_URL = os.environ.get("WEBAPP_URL", "").rstrip("/")
DISABLE_POLLING = os.environ.get("DISABLE_POLLING") == "1"

# Do'kon nomi va mijoz bog'lanishi uchun kontaktlar
STORE_NAME = os.environ.get("STORE_NAME", "3D Do'kon")
CONTACT_PHONE = os.environ.get("CONTACT_PHONE", "")      # masalan +998901234567
CONTACT_TG = os.environ.get("CONTACT_TG", "")            # @username yoki https://t.me/username

# Yuklangan rasmlar Telegram'da saqlanadi (bepul va doimiy).
# Bo'sh bo'lsa birinchi adminning shaxsiy chati ishlatiladi.
_storage = os.environ.get("STORAGE_CHAT_ID", "").strip()
STORAGE_CHAT_ID = int(_storage) if _storage else (ADMIN_IDS[0] if ADMIN_IDS else 0)

# Ombor: tayyor bo'lmagan mahsulot necha kunda tayyorlanadi (mahsulotda alohida ko'rsatilmasa)
PREORDER_DAYS = int(os.environ.get("PREORDER_DAYS", "3") or 3)
# Omborda shu sondan kam qolsa "kam qoldi" deb belgilanadi va adminga ogohlantirish boradi
LOW_STOCK = int(os.environ.get("LOW_STOCK", "3") or 3)
