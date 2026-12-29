import math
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
XROCKET_API_URL = os.getenv("XROCKET_API_URL", "https://pay.api.xrocket.exchange/api/v1").strip().rstrip("/")
XROCKET_WEBHOOK_SECRET = os.getenv("XROCKET_WEBHOOK_SECRET", "").strip()

# Прямые переводы в сети TON (TON / USDT-TON / GRAM-TON)
TON_WALLET_ADDRESS = os.getenv("TON_WALLET_ADDRESS", "").strip()
TON_API_URL = os.getenv("TON_API_URL", "https://tonapi.io/v2").strip().rstrip("/")
TON_API_KEY = os.getenv("TON_API_KEY", "").strip()

# Coinso.io (СБП / Карты РФ / P2P / Stars)
COINSO_PROJECT_ID = os.getenv("COINSO_PROJECT_ID", "").strip()
COINSO_SECRET_KEY = os.getenv("COINSO_SECRET_KEY", "").strip()
COINSO_API_URL = os.getenv("COINSO_API_URL", "https://coinso.io/api").strip().rstrip("/")

# Ограничения и комиссии платёжных шлюзов
MIN_COINSO_SBP_RUB = int(os.getenv("MIN_COINSO_SBP_RUB", "100"))
FEE_COINSO_PCT = float(os.getenv("FEE_COINSO_PCT", "9.0"))
FEE_CRYPTOBOT_PCT = float(os.getenv("FEE_CRYPTOBOT_PCT", "3.0"))
FEE_XROCKET_PCT = float(os.getenv("FEE_XROCKET_PCT", "1.5"))


def calc_gateway_rub(base_rub: float, provider: str = "coinso") -> int:
    """Рассчитывает сумму в рублях с полной компенсацией комиссии шлюза (Coinso СБП 9%)."""
    amt = float(base_rub or 0)
    if amt <= 0:
        return 0
    if provider.lower().strip() == "coinso" and 0 < FEE_COINSO_PCT < 100:
        return int(math.ceil(amt / (1.0 - FEE_COINSO_PCT / 100.0)))
    return int(round(amt))


def calc_gateway_usdt(base_usdt: float, provider: str) -> float:
    """Рассчитывает итоговую сумму в USDT с учётом комиссии шлюза."""
    amt = float(base_usdt or 0)
    if amt <= 0:
        return 0.0
    p = provider.lower().strip()
    if p == "cryptobot":
        return round(amt * (1.0 + FEE_CRYPTOBOT_PCT / 100.0), 2)
    if p == "xrocket":
        return round(amt * (1.0 + FEE_XROCKET_PCT / 100.0), 2)
    return round(amt, 2)


# Автовыдача Stars / Premium
GRAMIX_API_KEY = os.getenv("GRAMIX_API_KEY", "").strip()
FRAGMENT_API_KEY = os.getenv("FRAGMENT_API_KEY", "").strip()

# Тестовый режим цен (0.01 USDT / минимальные цены для проверки шлюзов, без реальной траты Gramix)
TEST_PRICES_MODE = os.getenv("TEST_PRICES_MODE", "0").strip().lower() in ("1", "true", "yes", "on")
_RUNTIME_TEST_MODE: bool | None = None


def is_test_prices_active() -> bool:
    if _RUNTIME_TEST_MODE is not None:
        return _RUNTIME_TEST_MODE
    return TEST_PRICES_MODE


def set_runtime_test_mode(enabled: bool | None) -> bool:
    global _RUNTIME_TEST_MODE
    _RUNTIME_TEST_MODE = enabled
    return is_test_prices_active()


# Канал отзывов и публичный URL сервиса на Render (для Mini App и вебхуков)
REVIEW_CHANNEL_ID = os.getenv("REVIEW_CHANNEL_ID", "@GumStars").strip()
WEBAPP_URL = (os.getenv("WEBAPP_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")

# Обязательная подписка на публичный канал при старте бота (можно также менять через /setchannel)
REQUIRED_CHANNEL_ID = os.getenv("REQUIRED_CHANNEL_ID", REVIEW_CHANNEL_ID).strip()
REQUIRED_CHANNEL_URL = os.getenv("REQUIRED_CHANNEL_URL", "").strip()

# Курс и лимиты выкупа звёзд (полуавтомат)
SELL_STARS_RATE_USDT = float(os.getenv("SELL_STARS_RATE_USDT", "0.0108"))
SELL_STARS_RATE_RUB = float(os.getenv("SELL_STARS_RATE_RUB", "0.95"))
SELL_STARS_MIN = int(os.getenv("SELL_STARS_MIN", "100"))
SELL_STARS_MAX = int(os.getenv("SELL_STARS_MAX", "2000"))

# === ДИНАМИЧЕСКОЕ ЦЕНООБРАЗОВАНИЕ STARS ПО ЛАЙВ-КУРСУ GRAM/TON ===
LIVE_GRAM_PRICING = os.getenv("LIVE_GRAM_PRICING", "1").strip().lower() in ("1", "true", "yes", "on")
STAR_COST_USD = float(os.getenv("STAR_COST_USD", "0.0150"))
LIVE_BUFFER_PCT = float(os.getenv("LIVE_BUFFER_PCT", "2.5"))
LIVE_PROFIT_MIN_RUB = float(os.getenv("LIVE_PROFIT_MIN_RUB", "7.0"))
LIVE_PROFIT_PCT = float(os.getenv("LIVE_PROFIT_PCT", "8.0"))
GRAM_VOLATILITY_BUFFER_PCT = float(os.getenv("GRAM_VOLATILITY_BUFFER_PCT", "7.0"))
FALLBACK_USD_RUB = float(os.getenv("FALLBACK_USD_RUB", "83.0"))

_RUNTIME_PRICING_CFG: dict = {
    "enabled": LIVE_GRAM_PRICING,
    "star_cost_usd": STAR_COST_USD,
    "buffer_pct": LIVE_BUFFER_PCT,
    "profit_min_rub": LIVE_PROFIT_MIN_RUB,
    "profit_pct": LIVE_PROFIT_PCT,
}

_MARKET_RATES_CACHE: dict = {
    "ton_usd": 0.99,
    "ton_rub": round(0.99 * FALLBACK_USD_RUB, 2),
    "gram_jetton_usd": 0.005,
    "gram_jetton_rub": round(0.005 * FALLBACK_USD_RUB, 4),
    "usd_rub": FALLBACK_USD_RUB,
    "updated_at": 0.0,
    "source": "fallback",
}


def get_live_pricing_config() -> dict:
    return dict(_RUNTIME_PRICING_CFG)


def set_live_pricing_config(**kwargs) -> dict:
    if "enabled" in kwargs and kwargs["enabled"] is not None:
        _RUNTIME_PRICING_CFG["enabled"] = bool(kwargs["enabled"])
    for k in ("star_cost_usd", "buffer_pct", "profit_min_rub", "profit_pct"):
        if k in kwargs and kwargs[k] is not None:
            _RUNTIME_PRICING_CFG[k] = max(0.0, float(kwargs[k]))
    return dict(_RUNTIME_PRICING_CFG)


def get_market_rates_cache() -> dict:
    return dict(_MARKET_RATES_CACHE)


def update_market_rates_cache(**kwargs) -> dict:
    for k, v in kwargs.items():
        if v is not None:
            _MARKET_RATES_CACHE[k] = v
    return dict(_MARKET_RATES_CACHE)


# === РУЧНОЕ ПЕРЕОПРЕДЕЛЕНИЕ ЦЕН РАЗДЕЛОВ И ПАКЕТОВ (/price, /prices) ===
_PRICE_OVERRIDES: dict[str, dict] = {}


def get_price_overrides() -> dict[str, dict]:
    return {k: dict(v) for k, v in _PRICE_OVERRIDES.items()}


def set_price_override(prod_key: str, rub: float | None = None, usdt: float | None = None) -> dict:
    entry: dict = {}
    if rub is not None:
        entry["rub"] = max(1, int(round(float(rub))))
    if usdt is not None:
        entry["usdt"] = round(max(0.01, float(usdt)), 2)
    if entry:
        _PRICE_OVERRIDES[str(prod_key)] = entry
    return dict(_PRICE_OVERRIDES.get(str(prod_key), {}))


def clear_price_override(prod_key: str | None = None) -> None:
    if prod_key is None:
        _PRICE_OVERRIDES.clear()
    else:
        _PRICE_OVERRIDES.pop(str(prod_key), None)


def replace_price_overrides(new_map: dict | None) -> dict[str, dict]:
    _PRICE_OVERRIDES.clear()
    if isinstance(new_map, dict):
        for k, v in new_map.items():
            if isinstance(v, dict):
                entry: dict = {}
                if v.get("rub") is not None:
                    entry["rub"] = max(1, int(round(float(v["rub"]))))
                if v.get("usdt") is not None:
                    entry["usdt"] = round(max(0.01, float(v["usdt"])), 2)
                if entry:
                    _PRICE_OVERRIDES[str(k)] = entry
    return get_price_overrides()


PORT = int(os.getenv("PORT", 8080))

