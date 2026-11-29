"""
Платёжные интеграции GumStars v2:
- Coinso.io (СБП / карты РФ / P2P / крипто)
- CryptoBot (aiocryptopay)
- xRocket Pay (tg-invoices + webhook)
- Прямые переводы в сети TON (TON / USDT-TON / GRAM-TON + проверка через TonAPI)
"""

import hashlib
import hmac
import logging
import time
import urllib.parse
import uuid
import aiohttp

from config import (
    COINSO_API_URL,
    COINSO_PROJECT_ID,
    COINSO_SECRET_KEY,
    TON_API_KEY,
    TON_API_URL,
    TON_WALLET_ADDRESS,
    WEBAPP_URL,
    XROCKET_API_KEY,
    XROCKET_API_URL,
)

logger = logging.getLogger(__name__)

# Адреса мастер-контрактов Jetton в сети TON
USDT_TON_JETTON = "EQCxE6mUtQJKFnGfaROTKOt1lZbDiiX1kCixRv7Nw2Id_sDs"
GRAM_TON_JETTON = "EQC47093oX5Xhb0xuk2lCr2RhS8rj-vul61u4W2UH5ORmG_O"

_RATE_CACHE: dict[str, tuple[float, float]] = {}


def is_coinso_configured() -> bool:
    return bool(COINSO_PROJECT_ID and COINSO_SECRET_KEY)


def is_xrocket_configured() -> bool:
    return bool(XROCKET_API_KEY)


def is_ton_direct_configured() -> bool:
    return bool(TON_WALLET_ADDRESS)


def verify_coinso_signature(raw_body: bytes, signature_header: str) -> bool:
    """Проверка HMAC-SHA256 подписи X-Signature от Coinso.io"""
    if not COINSO_SECRET_KEY or not signature_header:
        return False
    expected = hmac.new(
        COINSO_SECRET_KEY.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected.lower(), signature_header.strip().lower())


def verify_xrocket_signature(raw_body: bytes, signature_header: str) -> bool:
    """Проверка подписи Rocket-Pay-Signature от xRocket"""
    if not XROCKET_API_KEY or not signature_header:
        return False
    secret = hashlib.sha256(XROCKET_API_KEY.encode("utf-8")).digest()
    expected = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.lower(), signature_header.strip().lower())


async def create_coinso_payment(
    order_id: str,
    amount: float,
    description: str,
    amount_currency: str = "RUB",
    payment_method: str = "sbp",
    email: str = "",
) -> dict:
    """Создаёт платёж через Coinso API (POST /payment/create)"""
    if not is_coinso_configured():
        return {"ok": False, "error": "Coinso.io не настроен (COINSO_PROJECT_ID / COINSO_SECRET_KEY)"}

    payload: dict = {
        "project_id": COINSO_PROJECT_ID,
        "amount": round(float(amount), 2),
        "amount_currency": amount_currency,
        "custom": str(order_id),
        "description": description[:240],
    }
    if payment_method:
        payload["payment_method"] = payment_method
    if email:
        payload["email"] = email[:120]
    if WEBAPP_URL:
        payload["webhook_url"] = f"{WEBAPP_URL}/coinso/webhook"
        payload["success_url"] = f"{WEBAPP_URL}/webapp?paid=1&order={urllib.parse.quote(order_id)}"
        payload["fail_url"] = f"{WEBAPP_URL}/webapp?paid=0&order={urllib.parse.quote(order_id)}"

    headers = {
        "Authorization": f"Bearer {COINSO_SECRET_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    url = f"{COINSO_API_URL}/payment/create"
    try:
        # Согласно документации Coinso, для СБП H2H таймаут должен быть >= 40 сек
        timeout = aiohttp.ClientTimeout(total=45)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, json=payload, headers=headers) as resp:
                data = await resp.json(content_type=None)
                inner = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
                if resp.status in (200, 201) and isinstance(inner, dict):
                    inv_id = str(
                        inner.get("uuid")
                        or inner.get("invoice_id")
                        or inner.get("id")
                        or inner.get("transaction_id")
                        or ""
                    ).strip()
                    pay_url = str(
                        inner.get("url")
                        or inner.get("payment_url")
                        or inner.get("pay_url")
                        or inner.get("redirect_url")
                        or ""
                    ).strip()
                    if inv_id or pay_url:
                        return {
                            "ok": True,
                            "provider": "coinso",
                            "invoice_id": inv_id or order_id,
                            "url": pay_url,
                            "raw": inner,
                        }
                logger.warning("Coinso create_payment HTTP %s: %s", resp.status, data)
                err_msg = (data.get("message") or data.get("error") if isinstance(data, dict) else str(data)) or f"HTTP {resp.status}"
                return {"ok": False, "error": f"Coinso: {err_msg}"}
    except Exception as e:
        logger.error("Coinso create_payment exception: %s", e)
        return {"ok": False, "error": str(e)}


async def check_coinso_status(invoice_uuid: str) -> dict:
    """Проверяет статус инвойса Coinso (GET /payment/status?uuid=...)"""
    if not is_coinso_configured() or not invoice_uuid:
        return {"ok": False, "is_paid": False}

    headers = {
        "Authorization": f"Bearer {COINSO_SECRET_KEY}",
        "Accept": "application/json",
    }
    url = f"{COINSO_API_URL}/payment/status"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
            async with session.get(url, params={"uuid": str(invoice_uuid)}, headers=headers) as resp:
                if resp.status != 200:
                    return {"ok": False, "is_paid": False}
                data = await resp.json(content_type=None)
                inner = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
                if not isinstance(inner, dict):
                    return {"ok": False, "is_paid": False}
                if inner.get("test_mode") is True:
                    return {"ok": True, "is_paid": False, "test_mode": True}
                st = str(inner.get("status") or "").strip().lower()
                is_paid = st in ("paid", "success", "completed")
                return {"ok": True, "is_paid": is_paid, "data": inner}
    except Exception as e:
        logger.warning("Coinso check_status (%s) error: %s", invoice_uuid, e)
        return {"ok": False, "is_paid": False}


def _xrocket_tg_base() -> str:
    base = XROCKET_API_URL.rstrip("/")
    return base if base.endswith("/api") else f"{base}/api"


async def create_xrocket_invoice(
    amount: float,
    currency: str = "USDT",
    description: str = "",
    payload_str: str = "",
) -> dict:
    """Создаёт счёт на оплату через xRocket Pay (поддерживает /api/tg-invoices и v1 Exchange Pay API)"""
    if not is_xrocket_configured():
        return {"ok": False, "error": "XROCKET_API_KEY не настроен"}

    api_base = _xrocket_tg_base()
    headers = {
        "Rocket-Pay-Key": XROCKET_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    body = {
        "amount": round(float(amount), 4),
        "currency": currency,
        "description": description[:120],
        "payload": payload_str[:255],
        "numPayments": 1,
        "expiredIn": 1800,
    }
    url = f"{api_base}/tg-invoices"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
            async with session.post(url, json=body, headers=headers) as resp:
                data = await resp.json(content_type=None)
                inner = (
                    (data.get("data") or data.get("result") or data)
                    if isinstance(data, dict)
                    else None
                )
                link = (
                    str(inner.get("link") or inner.get("payUrl") or inner.get("url") or "").strip()
                    if isinstance(inner, dict)
                    else ""
                )
                if resp.status in (200, 201) and link:
                    return {
                        "ok": True,
                        "provider": "xrocket",
                        "invoice_id": str(inner.get("id") or ""),
                        "url": link,
                        "raw": inner,
                    }
                logger.warning("xRocket tg-invoices HTTP %s (%s): %s", resp.status, url, data)

            # 2. Fallback на новый xRocket Exchange Pay API v1 (Bearer / Rocket-Pay-Key)
            v1_headers = {
                "Authorization": f"Bearer {XROCKET_API_KEY}",
                "Rocket-Pay-Key": XROCKET_API_KEY,
                "Content-Type": "application/json",
                "Accept": "application/json",
            }
            v1_body = {
                "priceCurrency": currency,
                "priceAmount": str(round(float(amount), 4)),
                "description": description[:120],
                "clientInvoiceId": payload_str[:120],
                "expiresIn": 1800000,
            }
            async with session.post("https://pay.api.xrocket.exchange/api/v1/invoices", json=v1_body, headers=v1_headers) as resp2:
                data2 = await resp2.json(content_type=None)
                inner2 = (
                    (data2.get("data") or data2.get("result") or data2)
                    if isinstance(data2, dict)
                    else None
                )
                link2 = (
                    str(inner2.get("link") or inner2.get("url") or inner2.get("payUrl") or "").strip()
                    if isinstance(inner2, dict)
                    else ""
                )
                if resp2.status in (200, 201) and link2:
                    return {
                        "ok": True,
                        "provider": "xrocket",
                        "invoice_id": str(inner2.get("id") or ""),
                        "url": link2,
                        "raw": inner2,
                    }
                logger.warning("xRocket v1 invoice HTTP %s: %s", resp2.status, data2)
                return {"ok": False, "error": f"xRocket HTTP {resp2.status}"}
    except Exception as e:
        logger.error("xRocket create invoice exception: %s", e)
        return {"ok": False, "error": str(e)}


async def check_xrocket_invoice(invoice_id: str) -> dict:
    """Проверяет статус инвойса xRocket Pay (GET /api/tg-invoices/{id} + v1 fallback)"""
    if not is_xrocket_configured() or not invoice_id:
        return {"ok": False, "is_paid": False}

    api_base = _xrocket_tg_base()
    headers = {
        "Rocket-Pay-Key": XROCKET_API_KEY,
        "Accept": "application/json",
    }
    url = f"{api_base}/tg-invoices/{invoice_id}"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as session:
            async with session.get(url, headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    inner = (data.get("data") or data.get("result") or data) if isinstance(data, dict) else {}
                    st = str((inner or {}).get("status") or "").strip().lower()
                    return {
                        "ok": True,
                        "is_paid": st in ("paid", "completed", "success"),
                        "payload": str((inner or {}).get("payload") or ""),
                        "data": inner,
                    }

            v1_headers = {
                "Authorization": f"Bearer {XROCKET_API_KEY}",
                "Rocket-Pay-Key": XROCKET_API_KEY,
                "Accept": "application/json",
            }
            async with session.get(f"https://pay.api.xrocket.exchange/api/v1/invoices/{invoice_id}", headers=v1_headers) as resp2:
                if resp2.status == 200:
                    data2 = await resp2.json(content_type=None)
                    inner2 = (data2.get("data") or data2.get("result") or data2) if isinstance(data2, dict) else {}
                    st2 = str((inner2 or {}).get("status") or "").strip().lower()
                    return {
                        "ok": True,
                        "is_paid": st2 in ("paid", "completed", "success"),
                        "payload": str((inner2 or {}).get("clientInvoiceId") or ""),
                        "data": inner2,
                    }
    except Exception as e:
        logger.warning("xRocket check (%s) error: %s", invoice_id, e)
    return {"ok": False, "is_paid": False}


async def get_ton_usd_rate(token_symbol: str = "TON") -> float:
    """Возвращает актуальный курс TON / Gram в USD через TonAPI (с кэшем на 120 сек)"""
    sym = token_symbol.upper()
    if sym == "USDT":
        return 1.0

    cached = _RATE_CACHE.get(sym)
    if cached and (time.time() - cached[1]) < 120:
        return cached[0]

    # В актуальном Telegram Wallet / Tonkeeper нативная монета TON переименована в Gram (GRAM)
    token_id = "ton" if sym in ("TON", "GRAM") else GRAM_TON_JETTON
    headers = {"Accept": "application/json"}
    if TON_API_KEY:
        headers["Authorization"] = f"Bearer {TON_API_KEY}"

    try:
        url = f"{TON_API_URL}/rates"
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as session:
            async with session.get(url, params={"tokens": token_id, "currencies": "usd"}, headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    price = (
                        data.get("rates", {})
                        .get(token_id, {})
                        .get("prices", {})
                        .get("USD")
                    )
                    if price and float(price) > 0:
                        val = float(price)
                        _RATE_CACHE[sym] = (val, time.time())
                        return val
    except Exception as e:
        logger.debug("TonAPI rate lookup (%s) fallback: %s", sym, e)

    return 0.95


async def build_ton_direct_payment(usdt_amount: float, coin: str = "USDT") -> dict:
    """Формирует реквизиты и deep-link для прямой оплаты в сети TON"""
    if not is_ton_direct_configured():
        return {"ok": False, "error": "TON_WALLET_ADDRESS не настроен"}

    coin_up = coin.upper()
    rate_usd = await get_ton_usd_rate(coin_up)
    volatility_buffer = 1.07  # +7% зазор на волатильность курса нестейблкоина (Gram / TON)
    if coin_up == "USDT":
        coin_amount = round(float(usdt_amount), 2)
    else:  # TON / GRAM (нативная монета сети TON, ~78 ₽)
        coin_amount = round((float(usdt_amount) * volatility_buffer) / max(rate_usd, 0.05), 2)

    memo = f"GS-{uuid.uuid4().hex[:8].upper()}"
    encoded_memo = urllib.parse.quote(memo)

    if coin_up in ("TON", "GRAM"):
        nanotons = int(round(coin_amount * 1_000_000_000))
        ton_link = f"ton://transfer/{TON_WALLET_ADDRESS}?amount={nanotons}&text={encoded_memo}"
    else:  # USDT (Jetton)
        micro_usdt = int(round(coin_amount * 1_000_000))
        ton_link = f"ton://transfer/{TON_WALLET_ADDRESS}?jetton={USDT_TON_JETTON}&amount={micro_usdt}&text={encoded_memo}"

    return {
        "ok": True,
        "coin": coin_up,
        "amount": coin_amount,
        "usdt_amount": round(float(usdt_amount), 2),
        "wallet": TON_WALLET_ADDRESS,
        "memo": memo,
        "ton_link": ton_link,
    }


async def check_ton_direct_transfer(memo: str, expected_coin: str, expected_amount: float) -> dict:
    """
    Проверяет входящий перевод на TON_WALLET_ADDRESS с комментарием memo через TonAPI.
    Допускает погрешность 2% на округление.
    """
    if not is_ton_direct_configured() or not memo:
        return {"ok": False, "is_paid": False}

    headers = {"Accept": "application/json"}
    if TON_API_KEY:
        headers["Authorization"] = f"Bearer {TON_API_KEY}"

    min_amt = float(expected_amount) * 0.98
    coin_up = expected_coin.upper()
    wallet_norm = TON_WALLET_ADDRESS.strip()

    try:
        url = f"{TON_API_URL}/accounts/{wallet_norm}/events"
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            async with session.get(url, params={"limit": 20}, headers=headers) as resp:
                if resp.status != 200:
                    return {"ok": False, "is_paid": False}
                data = await resp.json(content_type=None)
                for ev in data.get("events", []):
                    if ev.get("in_progress"):
                        continue
                    for act in ev.get("actions", []):
                        atype = act.get("type")
                        if atype == "TonTransfer" and coin_up in ("TON", "GRAM"):
                            tt = act.get("TonTransfer", {})
                            comment = str(tt.get("comment") or "").strip()
                            amt = float(tt.get("amount") or 0) / 1_000_000_000
                            if comment == memo and amt >= min_amt:
                                return {"ok": True, "is_paid": True, "tx_hash": ev.get("event_id", "")}
                        elif atype == "JettonTransfer" and coin_up == "USDT":
                            jt = act.get("JettonTransfer", {})
                            comment = str(jt.get("comment") or "").strip()
                            jetton_sym = str((jt.get("jetton") or {}).get("symbol") or "").upper()
                            decimals = int((jt.get("jetton") or {}).get("decimals") or 6)
                            amt = float(jt.get("amount") or 0) / (10 ** decimals)
                            if comment == memo and amt >= min_amt and ("USDT" in jetton_sym or not jetton_sym):
                                return {"ok": True, "is_paid": True, "tx_hash": ev.get("event_id", "")}
    except Exception as e:
        logger.warning("TonAPI transfer check (%s) error: %s", memo, e)

    return {"ok": True, "is_paid": False}
