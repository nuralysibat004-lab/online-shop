import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = (os.getenv("BOT_TOKEN") or os.getenv("TOKEN") or "").strip()
BOT_TOKEN = TOKEN

ALLOWED_ADMIN_IDS = os.getenv("ALLOWED_ADMIN_IDS", "7461353872")
DATABASE = os.getenv("DATABASE_URL", "sqlite:///bot_db.db")

PASSWORD = os.getenv("ADMIN_PASSWORD", "123")
ADMIN_PASSWORD = PASSWORD

# Крипто-шлюзы и автовыдача
CRYPTO_BOT_TOKEN = os.getenv("CRYPTO_BOT_TOKEN", "").strip()
XROCKET_API_KEY = (
    os.getenv("XROCKET_API_KEY")
    or os.getenv("XROCKET_API_TOKEN")
    or os.getenv("XROCKET_TOKEN")
    or os.getenv("ROCKET_PAY_KEY")
    or ""
).strip()
XROCKET_API_URL = os.getenv("XROCKET_API_URL", "https://pay.xrocket.tg/api").strip().rstrip("/")

# Прямые переводы в сети TON (TON / USDT-TON / GRAM-TON)
TON_WALLET_ADDRESS = os.getenv("TON_WALLET_ADDRESS", "").strip()
TON_API_URL = os.getenv("TON_API_URL", "https://tonapi.io/v2").strip().rstrip("/")
TON_API_KEY = os.getenv("TON_API_KEY", "").strip()

# Coinso.io (СБП / Карты РФ / P2P / Stars)
COINSO_PROJECT_ID = os.getenv("COINSO_PROJECT_ID", "").strip()
COINSO_SECRET_KEY = os.getenv("COINSO_SECRET_KEY", "").strip()
COINSO_API_URL = os.getenv("COINSO_API_URL", "https://coinso.io/api").strip().rstrip("/")

# Автовыдача Stars / Premium
GRAMIX_API_KEY = os.getenv("GRAMIX_API_KEY", "").strip()
FRAGMENT_API_KEY = os.getenv("FRAGMENT_API_KEY", "").strip()

# Канал отзывов и публичный URL сервиса на Render (для Mini App и вебхуков)
REVIEW_CHANNEL_ID = os.getenv("REVIEW_CHANNEL_ID", "@GumNyam1").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip().rstrip("/")

# Курс и лимиты выкупа звёзд (полуавтомат)
SELL_STARS_RATE_USDT = float(os.getenv("SELL_STARS_RATE_USDT", "0.0108"))
SELL_STARS_RATE_RUB = float(os.getenv("SELL_STARS_RATE_RUB", "0.95"))
SELL_STARS_MIN = int(os.getenv("SELL_STARS_MIN", "100"))
SELL_STARS_MAX = int(os.getenv("SELL_STARS_MAX", "2000"))

PORT = int(os.getenv("PORT", 8080))
