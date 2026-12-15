import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


def validate_init_data(init_data: str, token: str, max_age: int = 86400):
    """Telegram WebApp initData ni tekshiradi. Foydalanuvchi dict yoki None qaytaradi."""
    if not init_data:
        return None
    data = dict(parse_qsl(init_data, keep_blank_values=True))
    received = data.pop("hash", None)
    if not received:
        return None
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc, received):
        return None
    try:
        if time.time() - int(data.get("auth_date", "0")) > max_age:
            return None
        return json.loads(data["user"])
    except (KeyError, ValueError):
        return None
