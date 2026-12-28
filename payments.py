"""
Платёжные интеграции GumStars v2:
- Coinso.io (СБП / карты РФ / P2P / крипто)
- CryptoBot (aiocryptopay)
- xRocket Pay (tg-invoices + webhook)
- Прямые переводы в сети TON (TON / USDT-TON / GRAM-TON + проверка через TonAPI)
"""

import base64
import hashlib
import hmac
import io
import logging
import time
import urllib.parse
import uuid
import aiohttp

from config import (
    COINSO_API_URL,
    COINSO_PROJECT_ID,
    COINSO_SECRET_KEY,
    CRYPTO_BOT_TOKEN,
    FALLBACK_USD_RUB,
    GRAM_VOLATILITY_BUFFER_PCT,
    MIN_COINSO_SBP_RUB,
    TON_API_KEY,
    TON_API_URL,
    TON_WALLET_ADDRESS,
    WEBAPP_URL,
    XROCKET_API_KEY,
    XROCKET_API_URL,
    XROCKET_WEBHOOK_SECRET,
    get_market_rates_cache,
    update_market_rates_cache,
)

logger = logging.getLogger(__name__)

# Адреса мастер-контрактов Jetton в сети TON
USDT_TON_JETTON = "EQCxE6mUtQJKFnGfaROTKOt1lZbDiiX1kCixRv7Nw2Id_sDs"
GRAM_TON_JETTON = "EQC47093oX5Xhb0xuk2lCr2RhS8rj-vul61u4W2UH5ORmG_O"

_RATE_CACHE: dict[str, tuple[float, float]] = {}


def _ton_addr_to_raw(addr: str) -> str:
    """Преобразует дружественный TON-адрес (EQ.../UQ...) в raw формат 'wc:hex' для надёжного сравнения с TonAPI."""
    s = str(addr or "").strip()
    if not s:
        return ""
    if ":" in s and len(s.split(":", 1)[1]) == 64:
        return s.lower()
    try:
        padded = s + "=" * (-len(s) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        if len(raw) == 36:
            wc = int.from_bytes(raw[1:2], "big", signed=True)
            return f"{wc}:{raw[2:34].hex()}"
    except Exception:
        pass
    return s.lower()


USDT_TON_JETTON_RAW = _ton_addr_to_raw(USDT_TON_JETTON)


def is_coinso_configured() -> bool:
    return bool(COINSO_PROJECT_ID and COINSO_SECRET_KEY)


def is_xrocket_configured() -> bool:
    return bool(XROCKET_API_KEY)


def is_ton_direct_configured() -> bool:
    return bool(TON_WALLET_ADDRESS)


def generate_ton_qr_png(payload: str) -> bytes | None:
    """Генерирует PNG с QR-кодом (для отправки в Telegram и отдачи по /api/qr)."""
    if not payload:
        return None
    try:
        import qrcode

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=3,
        )
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#000000", back_color="#ffffff")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception as e:
        logger.warning("QR generation failed: %s", e)
        return None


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
    """Проверка подписи Rocket-Pay-Signature от xRocket (поддержка v1 secret и legacy sha256(key))."""
    if not signature_header:
        return False
    sig = signature_header.strip().lower()
    if XROCKET_WEBHOOK_SECRET:
        for secret_bytes in (
            XROCKET_WEBHOOK_SECRET.encode("utf-8"),
            hashlib.sha256(XROCKET_WEBHOOK_SECRET.encode("utf-8")).digest(),
        ):
            expected_sec = hmac.new(secret_bytes, raw_body, hashlib.sha256).hexdigest()
            if hmac.compare_digest(expected_sec.lower(), sig):
                return True
    if XROCKET_API_KEY:
        secret = hashlib.sha256(XROCKET_API_KEY.encode("utf-8")).digest()
        expected = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected.lower(), sig)
    return False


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
    if amount_currency.upper() == "RUB" and float(amount) < MIN_COINSO_SBP_RUB:
        return {"ok": False, "error": f"Минимальная сумма СБП в Coinso - {MIN_COINSO_SBP_RUB} ₽"}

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


def _extract_xrocket_inner(data) -> dict:
    if isinstance(data, dict):
        for k in ("data", "result", "invoice"):
            if isinstance(data.get(k), dict):
                return data[k]
        return data
    return {}


def _extract_xrocket_link(inner: dict) -> str:
    if not isinstance(inner, dict):
        return ""
    for k in ("link", "payUrl", "paymentUrl", "url", "tgLink", "botUrl", "botInvoiceUrl", "telegramBotLink"):
        val = inner.get(k)
        if isinstance(val, str) and val.strip().startswith("http"):
            return val.strip()
    links_obj = inner.get("links")
    if isinstance(links_obj, dict):
        for k in ("telegramBotLink", "tgLink", "botUrl", "payUrl", "webLink", "miniAppLink", "url", "link"):
            val = links_obj.get(k)
            if isinstance(val, str) and val.strip().startswith("http"):
                return val.strip()
    return ""


async def create_xrocket_invoice(
    amount: float,
    currency: str = "USDT",
    description: str = "",
    payload_str: str = "",
) -> dict:
    """
    Создаёт счёт на оплату через xRocket Pay.
    Поддерживает:
    1) Актуальный xRocket Pay API v1: POST https://pay.api.xrocket.exchange/api/v1/invoices (Bearer + payCurrencies)
    2) /tg-invoices на https://pay.xrocket.tg/api/tg-invoices (Bearer + Rocket-Pay-Key)
    """
    if not is_xrocket_configured():
        return {"ok": False, "error": "XROCKET_API_KEY не настроен"}

    cur = currency.upper().strip()
    amt_val = round(float(amount), 4)
    errors = []

    v1_base = (
        XROCKET_API_URL
        if "xrocket.exchange" in XROCKET_API_URL
        else "https://pay.api.xrocket.exchange/api/v1"
    ).rstrip("/")
    if not v1_base.endswith("/v1"):
        v1_base = "https://pay.api.xrocket.exchange/api/v1"

    v1_headers = {
        "Authorization": f"Bearer {XROCKET_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    v1_body = {
        "priceAmount": f"{amt_val}",
        "priceCurrency": cur,
        "payCurrencies": [cur],
        "description": (description or "GumStars Order")[:120],
        "clientInvoiceId": (payload_str or uuid.uuid4().hex)[:120],
        "expiresIn": 1800000,
    }

    tg_headers = {
        "Authorization": f"Bearer {XROCKET_API_KEY}",
        "Rocket-Pay-Key": XROCKET_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    tg_body = {
        "amount": amt_val,
        "currency": cur,
        "description": (description or "GumStars Order")[:120],
        "payload": payload_str[:255],
        "numPayments": 1,
        "expiredIn": 1800,
    }

    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            # 1. Актуальный xRocket Pay API v1 (/api/v1/invoices)
            try:
                async with session.post(f"{v1_base}/invoices", json=v1_body, headers=v1_headers) as resp1:
                    data1 = await resp1.json(content_type=None)
                    inner1 = _extract_xrocket_inner(data1)
                    link1 = _extract_xrocket_link(inner1)
                    if resp1.status in (200, 201) and link1:
                        return {
                            "ok": True,
                            "provider": "xrocket",
                            "api_mode": "v1",
                            "invoice_id": str(inner1.get("id") or inner1.get("invoiceId") or ""),
                            "url": link1,
                            "raw": inner1,
                        }
                    errors.append(f"v1 HTTP {resp1.status}: {data1}")
                    logger.warning("xRocket v1 HTTP %s: %s", resp1.status, data1)
            except Exception as e1:
                errors.append(f"v1 err: {e1}")
                logger.warning("xRocket v1 exception: %s", e1)

            # 2. Fallback на /tg-invoices (pay.xrocket.tg/api/tg-invoices) с Bearer + Rocket-Pay-Key
            tg_base = (
                XROCKET_API_URL
                if "pay.xrocket.tg" in XROCKET_API_URL
                else "https://pay.xrocket.tg/api"
            ).rstrip("/")
            if not tg_base.endswith("/api"):
                tg_base = f"{tg_base}/api"
            try:
                async with session.post(f"{tg_base}/tg-invoices", json=tg_body, headers=tg_headers) as resp2:
                    data2 = await resp2.json(content_type=None)
                    inner2 = _extract_xrocket_inner(data2)
                    link2 = _extract_xrocket_link(inner2)
                    if resp2.status in (200, 201) and link2:
                        return {
                            "ok": True,
                            "provider": "xrocket",
                            "api_mode": "tg",
                            "invoice_id": str(inner2.get("id") or inner2.get("invoiceId") or ""),
                            "url": link2,
                            "raw": inner2,
                        }
                    errors.append(f"tg HTTP {resp2.status}: {data2}")
                    logger.warning("xRocket tg-invoices HTTP %s: %s", resp2.status, data2)
            except Exception as e2:
                errors.append(f"tg err: {e2}")
                logger.warning("xRocket tg-invoices exception: %s", e2)
    except Exception as e:
        logger.error("xRocket session error: %s", e)
        return {"ok": False, "error": str(e)}

    return {"ok": False, "error": " | ".join(errors)[:400] or "xRocket error"}


async def check_cryptobot_invoice(invoice_id: str | int, cryptopay_client=None) -> dict:
    """Проверяет статус счёта CryptoBot (через AioCryptoPay и прямой HTTP fallback)."""
    inv_str = str(invoice_id or "").strip()
    if not inv_str or not inv_str.isdigit():
        return {"ok": False, "is_paid": False}
    inv_int = int(inv_str)

    if cryptopay_client is not None:
        try:
            res = await cryptopay_client.get_invoices(invoice_ids=inv_int)
            inv = res[0] if isinstance(res, list) and res else (None if isinstance(res, list) else res)
            if inv is not None:
                raw_st = getattr(inv.status, "value", inv.status)
                st = str(raw_st or "").strip().lower()
                return {"ok": True, "is_paid": st == "paid", "status": st}
        except Exception as e:
            logger.warning("CryptoBot get_invoices(%s) error: %s", inv_int, e)

    if not CRYPTO_BOT_TOKEN:
        return {"ok": False, "is_paid": False}

    headers = {"Crypto-Pay-API-Token": CRYPTO_BOT_TOKEN, "Accept": "application/json"}
    for base_url in ("https://pay.crypt.bot/api/getInvoices", "https://testnet-pay.crypt.bot/api/getInvoices"):
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                async with session.get(base_url, params={"invoice_ids": str(inv_int)}, headers=headers) as resp:
                    if resp.status != 200:
                        continue
                    data = await resp.json(content_type=None)
                    if not isinstance(data, dict) or not data.get("ok"):
                        continue
                    result = data.get("result") or {}
                    items = result.get("items") if isinstance(result, dict) else result
                    if isinstance(items, list) and items:
                        st = str(items[0].get("status") or "").strip().lower()
                        return {"ok": True, "is_paid": st == "paid", "status": st}
        except Exception as e:
            logger.warning("CryptoBot HTTP check (%s, %s) error: %s", base_url, inv_int, e)
    return {"ok": False, "is_paid": False}


async def check_xrocket_invoice(invoice_id: str) -> dict:
    """Проверяет статус инвойса xRocket Pay (v1 GET /invoice?invoiceId=... + fallback /tg-invoices/{id})"""
    if not is_xrocket_configured() or not invoice_id:
        return {"ok": False, "is_paid": False}

    paid_statuses = ("paid", "completed", "success", "succeeded", "finished")
    v1_headers = {
        "Authorization": f"Bearer {XROCKET_API_KEY}",
        "Accept": "application/json",
    }
    tg_headers = {
        "Authorization": f"Bearer {XROCKET_API_KEY}",
        "Rocket-Pay-Key": XROCKET_API_KEY,
        "Accept": "application/json",
    }

    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            # 1. Актуальный v1 endpoint: GET /api/v1/invoice?invoiceId=...
            try:
                async with session.get(
                    "https://pay.api.xrocket.exchange/api/v1/invoice",
                    params={"invoiceId": str(invoice_id)},
                    headers=v1_headers,
                ) as resp1:
                    if resp1.status == 200:
                        data1 = await resp1.json(content_type=None)
                        inner1 = _extract_xrocket_inner(data1)
                        st1 = str(inner1.get("status") or "").strip().lower()
                        if st1 or inner1.get("id") or inner1.get("invoiceId"):
                            is_paid1 = st1 in paid_statuses
                            if not is_paid1 and isinstance(inner1.get("payments"), list):
                                is_paid1 = any(
                                    str((p or {}).get("status") or "").strip().lower() in paid_statuses
                                    or bool((p or {}).get("paid"))
                                    for p in inner1["payments"]
                                )
                            return {
                                "ok": True,
                                "is_paid": is_paid1,
                                "payload": str(inner1.get("clientInvoiceId") or inner1.get("payload") or ""),
                                "data": inner1,
                            }
                    elif resp1.status not in (400, 404):
                        logger.warning("xRocket v1 check (%s) HTTP %s", invoice_id, resp1.status)
            except Exception as e1:
                logger.warning("xRocket v1 check (%s) error: %s", invoice_id, e1)

            # 2. Fallback на /tg-invoices/{id}
            try:
                async with session.get(
                    f"https://pay.xrocket.tg/api/tg-invoices/{invoice_id}",
                    headers=tg_headers,
                ) as resp2:
                    if resp2.status == 200:
                        data2 = await resp2.json(content_type=None)
                        inner2 = _extract_xrocket_inner(data2)
                        st2 = str(inner2.get("status") or "").strip().lower()
                        if st2 or inner2.get("id") or inner2.get("invoiceId"):
                            return {
                                "ok": True,
                                "is_paid": st2 in paid_statuses,
                                "payload": str(inner2.get("payload") or inner2.get("clientInvoiceId") or ""),
                                "data": inner2,
                            }
                    elif resp2.status not in (400, 404):
                        logger.warning("xRocket tg check (%s) HTTP %s", invoice_id, resp2.status)
            except Exception as e2:
                logger.warning("xRocket tg check (%s) error: %s", invoice_id, e2)
    except Exception as e:
        logger.warning("xRocket check (%s) error: %s", invoice_id, e)
    return {"ok": False, "is_paid": False}


async def refresh_market_rates(force: bool = False) -> dict:
    """
    Обновляет лайв-курсы GRAM (TON) и USD/RUB через TonAPI (и резервно CoinGecko), кэш 60 сек.
    """
    cur = get_market_rates_cache()
    now = time.time()
    if not force and cur.get("source") in ("tonapi", "coingecko") and (now - float(cur.get("updated_at") or 0)) < 60:
        return cur

    headers = {"Accept": "application/json"}
    if TON_API_KEY:
        headers["Authorization"] = f"Bearer {TON_API_KEY}"

    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as session:
            # 1. Основной источник: TonAPI (ключ в ответе бывает "TON" в верхнем регистре!)
            try:
                url = f"{TON_API_URL}/rates"
                params = {"tokens": "ton", "currencies": "usd,rub"}
                async with session.get(url, params=params, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json(content_type=None)
                        rates_obj = data.get("rates", {}) if isinstance(data, dict) else {}
                        ton_entry = rates_obj.get("TON") or rates_obj.get("ton")
                        if not ton_entry and isinstance(rates_obj, dict):
                            for k, v in rates_obj.items():
                                if str(k).strip().lower() in ("ton", "toncoin"):
                                    ton_entry = v
                                    break
                        ton_prices = (ton_entry or {}).get("prices") or {}
                        ton_usd = float(ton_prices.get("USD") or ton_prices.get("usd") or 0)
                        ton_rub = float(ton_prices.get("RUB") or ton_prices.get("rub") or 0)

                        if ton_usd > 0:
                            usd_rub = (ton_rub / ton_usd) if ton_rub > 0 else float(cur.get("usd_rub") or FALLBACK_USD_RUB)
                            _RATE_CACHE["TON"] = (ton_usd, now)
                            _RATE_CACHE["GRAM"] = (ton_usd, now)
                            return update_market_rates_cache(
                                ton_usd=ton_usd,
                                ton_rub=ton_rub if ton_rub > 0 else round(ton_usd * usd_rub, 2),
                                usd_rub=round(usd_rub, 4),
                                updated_at=now,
                                source="tonapi",
                            )
            except Exception as e1:
                logger.debug("TonAPI live rate error: %s", e1)

            # 2. Резервный источник: CoinGecko (the-open-network)
            try:
                cg_url = "https://api.coingecko.com/api/v3/simple/price"
                cg_params = {"ids": "the-open-network", "vs_currencies": "usd,rub"}
                async with session.get(cg_url, params=cg_params, headers={"Accept": "application/json"}) as resp2:
                    if resp2.status == 200:
                        cg = await resp2.json(content_type=None)
                        node = (cg or {}).get("the-open-network") or {}
                        ton_usd = float(node.get("usd") or 0)
                        ton_rub = float(node.get("rub") or 0)
                        if ton_usd > 0:
                            usd_rub = (ton_rub / ton_usd) if ton_rub > 0 else float(cur.get("usd_rub") or FALLBACK_USD_RUB)
                            _RATE_CACHE["TON"] = (ton_usd, now)
                            _RATE_CACHE["GRAM"] = (ton_usd, now)
                            return update_market_rates_cache(
                                ton_usd=ton_usd,
                                ton_rub=ton_rub if ton_rub > 0 else round(ton_usd * usd_rub, 2),
                                usd_rub=round(usd_rub, 4),
                                updated_at=now,
                                source="coingecko",
                            )
            except Exception as e2:
                logger.debug("CoinGecko live rate error: %s", e2)
    except Exception as e:
        logger.debug("Market rate refresh session fallback: %s", e)

    return cur


async def get_ton_usd_rate(token_symbol: str = "TON") -> float:
    """Возвращает актуальный курс GRAM (TON) или USDT в USD через TonAPI (с кэшем на 60 сек)."""
    sym = token_symbol.upper()
    if sym == "USDT":
        return 1.0

    rates = await refresh_market_rates()
    if sym in ("TON", "GRAM"):
        val = float(rates.get("ton_usd") or 0)
        if val > 0:
            return val

    cached = _RATE_CACHE.get(sym)
    if cached and float(cached[0]) > 0:
        return float(cached[0])

    return float(rates.get("ton_usd") or 0.99)


async def build_ton_direct_payment(
    usdt_amount: float,
    coin: str = "USDT",
    rate_usd_override: float | None = None,
) -> dict:
    """Формирует реквизиты, ton:// URI (для QR) и https://app.tonkeeper.com (для кнопок в WebView)."""
    if not is_ton_direct_configured():
        return {"ok": False, "error": "TON_WALLET_ADDRESS не настроен"}

    coin_up = coin.upper()
    rate_usd = rate_usd_override if (rate_usd_override and rate_usd_override > 0) else await get_ton_usd_rate(coin_up)
    volatility_buffer = 1.0 + max(0.0, float(GRAM_VOLATILITY_BUFFER_PCT)) / 100.0  # Зазор на волатильность и газ сети TON
    if coin_up == "USDT":
        coin_amount = round(float(usdt_amount), 2)
    else:  # GRAM / TON (нативная монета сети TON)
        coin_amount = round((float(usdt_amount) * volatility_buffer) / max(rate_usd, 0.05), 2)

    memo = f"GS-{uuid.uuid4().hex[:8].upper()}"
    encoded_memo = urllib.parse.quote(memo)

    if coin_up in ("TON", "GRAM"):
        nanotons = int(round(coin_amount * 1_000_000_000))
        query = f"amount={nanotons}&text={encoded_memo}"
    else:  # USDT (Jetton)
        micro_usdt = int(round(coin_amount * 1_000_000))
        query = f"jetton={USDT_TON_JETTON}&amount={micro_usdt}&text={encoded_memo}"

    ton_link = f"ton://transfer/{TON_WALLET_ADDRESS}?{query}"
    tonkeeper_url = f"https://app.tonkeeper.com/transfer/{TON_WALLET_ADDRESS}?{query}"

    return {
        "ok": True,
        "coin": "GRAM" if coin_up in ("GRAM", "TON") else coin_up,
        "amount": coin_amount,
        "usdt_amount": round(float(usdt_amount), 2),
        "wallet": TON_WALLET_ADDRESS,
        "memo": memo,
        "ton_link": ton_link,
        "tonkeeper_url": tonkeeper_url,
    }


def _is_usdt_jetton(jetton_info: dict) -> bool:
    jetton_sym = str(jetton_info.get("symbol") or "").strip().upper()
    jetton_name = str(jetton_info.get("name") or "").strip().upper()
    jetton_addr = str(jetton_info.get("address") or "").strip()
    jetton_raw = _ton_addr_to_raw(jetton_addr)
    if jetton_raw and USDT_TON_JETTON_RAW and jetton_raw == USDT_TON_JETTON_RAW:
        return True
    if USDT_TON_JETTON.lower() in jetton_addr.lower():
        return True
    # На TON официальный тикер Tether содержит знак тугрика: USD₮
    if any(tok in jetton_sym for tok in ("USDT", "USD₮")) or "TETHER" in jetton_name:
        return True
    return not jetton_sym


async def _check_toncenter_native(candidates: list[dict], wallet_norm: str) -> dict:
    """Резервная проверка входящих TON/GRAM-переводов через Toncenter v2 при сбое/429 TonAPI."""
    native_cands = [c for c in candidates if str(c.get("coin") or "").upper() in ("TON", "GRAM")]
    if not native_cands:
        return {"ok": False, "is_paid": False}
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            async with session.get(
                "https://toncenter.com/api/v2/getTransactions",
                params={"address": wallet_norm, "limit": 20},
                headers={"Accept": "application/json"},
            ) as resp:
                if resp.status != 200:
                    return {"ok": False, "is_paid": False}
                data = await resp.json(content_type=None)
                if not isinstance(data, dict) or not data.get("ok"):
                    return {"ok": False, "is_paid": False}
                for tx in data.get("result") or []:
                    in_msg = tx.get("in_msg") or {}
                    msg_txt = str(in_msg.get("message") or "").strip().upper()
                    if not msg_txt:
                        continue
                    amt = float(in_msg.get("value") or 0) / 1_000_000_000
                    for cand in native_cands:
                        exp_memo = str(cand.get("memo") or "").strip().upper()
                        min_amt = float(cand.get("amount") or 0) * 0.98
                        if exp_memo and msg_txt == exp_memo and amt >= min_amt:
                            tx_id = str((tx.get("transaction_id") or {}).get("hash") or "")
                            return {"ok": True, "is_paid": True, "coin": cand["coin"], "tx_hash": tx_id}
                return {"ok": True, "is_paid": False}
    except Exception as e:
        logger.warning("Toncenter fallback check error: %s", e)
        return {"ok": False, "is_paid": False}


async def check_ton_direct_candidates(candidates: list[dict]) -> dict:
    """
    Проверяет список вариантов прямой оплаты [{'coin': 'USDT'|'GRAM'|'TON', 'memo': ..., 'amount': ...}]
    за один запрос к TonAPI (чтобы не ловить HTTP 429 rate-limit).
    """
    clean_cands = [
        {
            "coin": str(c.get("coin") or "").upper(),
            "memo": str(c.get("memo") or "").strip().upper(),
            "amount": float(c.get("amount") or 0),
        }
        for c in (candidates or [])
        if c and c.get("memo") and float(c.get("amount") or 0) > 0
    ]
    if not is_ton_direct_configured() or not clean_cands:
        return {"ok": False, "is_paid": False}

    headers = {"Accept": "application/json"}
    if TON_API_KEY:
        headers["Authorization"] = f"Bearer {TON_API_KEY}"

    wallet_norm = TON_WALLET_ADDRESS.strip()
    wallet_raw = _ton_addr_to_raw(wallet_norm)

    try:
        url = f"{TON_API_URL}/accounts/{wallet_norm}/events"
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            async with session.get(url, params={"limit": 25}, headers=headers) as resp:
                if resp.status != 200:
                    logger.warning("TonAPI events HTTP %s for wallet %s", resp.status, wallet_norm[:12])
                    return await _check_toncenter_native(clean_cands, wallet_norm)
                data = await resp.json(content_type=None)
                for ev in data.get("events", []):
                    if ev.get("in_progress") or ev.get("is_scam"):
                        continue
                    for act in ev.get("actions", []):
                        if str(act.get("status") or "ok").lower() == "failed":
                            continue
                        atype = act.get("type")
                        if atype == "TonTransfer":
                            tt = act.get("TonTransfer", {})
                            rec_raw = _ton_addr_to_raw((tt.get("recipient") or {}).get("address") or "")
                            if wallet_raw and rec_raw and rec_raw != wallet_raw:
                                continue
                            comment = str(tt.get("comment") or "").strip().upper()
                            amt = float(tt.get("amount") or 0) / 1_000_000_000
                            for cand in clean_cands:
                                if cand["coin"] in ("TON", "GRAM") and comment == cand["memo"] and amt >= cand["amount"] * 0.98:
                                    return {"ok": True, "is_paid": True, "coin": cand["coin"], "tx_hash": ev.get("event_id", "")}
                        elif atype == "JettonTransfer":
                            jt = act.get("JettonTransfer", {})
                            rec_raw = _ton_addr_to_raw((jt.get("recipient") or {}).get("address") or "")
                            if wallet_raw and rec_raw and rec_raw != wallet_raw:
                                continue
                            comment = str(jt.get("comment") or "").strip().upper()
                            jetton_info = jt.get("jetton") or {}
                            decimals = int(jetton_info.get("decimals") or 6)
                            amt = float(jt.get("amount") or 0) / (10 ** decimals)
                            if not _is_usdt_jetton(jetton_info):
                                continue
                            for cand in clean_cands:
                                if cand["coin"] == "USDT" and comment == cand["memo"] and amt >= cand["amount"] * 0.98:
                                    return {"ok": True, "is_paid": True, "coin": "USDT", "tx_hash": ev.get("event_id", "")}
                return {"ok": True, "is_paid": False}
    except Exception as e:
        logger.warning("TonAPI transfer check error: %s", e)
        return await _check_toncenter_native(clean_cands, wallet_norm)


async def check_ton_direct_transfer(memo: str, expected_coin: str, expected_amount: float) -> dict:
    """
    Проверяет входящий перевод (TON/GRAM или USDT-TON) на TON_WALLET_ADDRESS с комментарием memo через TonAPI.
    Допускает погрешность 2% на округление.
    """
    return await check_ton_direct_candidates([
        {"coin": expected_coin, "memo": memo, "amount": expected_amount}
    ])
