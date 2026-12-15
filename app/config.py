import os

BOT_TOKEN = os.environ["BOT_TOKEN"]
BOT_USERNAME = os.environ.get("BOT_USERNAME", "").lstrip("@")
APP_SHORT_NAME = os.environ.get("APP_SHORT_NAME", "shop")
ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip()]
SHEET_ID = os.environ["SHEET_ID"]
GOOGLE_CREDS_JSON = os.environ["GOOGLE_CREDS_JSON"]
WEBAPP_URL = os.environ.get("WEBAPP_URL", "").rstrip("/")
DISABLE_POLLING = os.environ.get("DISABLE_POLLING") == "1"
