import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import time
import urllib.parse
import uuid
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import LabeledPrice, MenuButtonDefault
from aiohttp import web

from catalog import get_miniapp_catalog, get_product_info
from config import (
    FEE_COINSO_PCT,
    FEE_CRYPTOBOT_PCT,
    FEE_XROCKET_PCT,
    GRAM_VOLATILITY_BUFFER_PCT,
    MIN_COINSO_SBP_RUB,
    PORT,
    SELL_STARS_MAX,
    SELL_STARS_MIN,
    SELL_STARS_RATE_RUB,
    SELL_STARS_RATE_USDT,
    TOKEN,
    WEBAPP_URL,
    get_market_rates_cache,
)
from handlers import (
    PENDING_ORDERS,
    bot_db,
    complete_draft_verification,
    create_unified_checkout_data,
    cryptopay,
    get_effective_lang,
    handle_coinso_webhook,
    handle_xrocket_webhook,
    process_successful_gateway_payment,
    rt,
)
from i18n import normalize_lang, t
from legal_pages import render_privacy_page, render_refund_page, render_terms_page
from payments import (
    check_coinso_status,
    check_cryptobot_invoice,
    check_ton_direct_candidates,
    check_xrocket_invoice,
    generate_ton_qr_png,
    get_ton_usd_rate,
    is_coinso_configured,
    is_ton_direct_configured,
    is_xrocket_configured,
    refresh_market_rates,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEBAPP_HTML_PATH = os.path.join(BASE_DIR, "webapp", "index.html")
WEBAPP_LOGO_PATH = os.path.join(BASE_DIR, "webapp", "logo.jpg")


def verify_telegram_init_data(init_data: str) -> dict | None:
    """Проверяет подпись Telegram WebApp initData по HMAC-SHA256 с BOT_TOKEN."""
    if not init_data or not TOKEN:
        return None
    try:
        parsed = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True, strict_parsing=False))
        received_hash = parsed.pop("hash", "")
        if not received_hash:
            return None
        data_check_string = "\n".join(f"{k}={parsed[k]}" for k in sorted(parsed.keys()))
        secret_key = hmac.new(b"WebAppData", TOKEN.encode("utf-8"), hashlib.sha256).digest()
        calculated_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calculated_hash, received_hash):
            return None
        user_raw = parsed.get("user")
        user_obj = json.loads(user_raw) if user_raw else {}
        return {"user": user_obj, "raw": parsed}
    except Exception:
        return None


def verify_webapp_fallback_auth(uid_raw, un_raw: str, sig_raw: str) -> dict | None:
    """Fallback-проверка подписи URL при запуске Mini App из ReplyKeyboardMarkup (где Telegram не передаёт initData)."""
    if not uid_raw or not sig_raw or not TOKEN:
        return None
    try:
        uid = int(str(uid_raw).strip())
        clean_un = str(un_raw or "").strip().lstrip("@")
        msg = f"gs:{uid}:{clean_un}".encode("utf-8")
        key = hashlib.sha256(f"GumStarsWebApp:{TOKEN}".encode("utf-8")).digest()
        expected = hmac.new(key, msg, hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(expected, str(sig_raw).strip().lower()):
            return None
        return {"user": {"id": uid, "username": clean_un}}
    except Exception:
        return None


def resolve_webapp_user(init_data: str, uid_raw="", un_raw: str = "", sig_raw: str = "") -> dict | None:
    verified = verify_telegram_init_data(init_data)
    if verified and verified.get("user", {}).get("id"):
        return verified
    return verify_webapp_fallback_auth(uid_raw, un_raw, sig_raw)


def _resolve_req_lang(lang_raw: str = "", uid_raw="", user_obj: dict | None = None) -> str:
    explicit = normalize_lang(lang_raw, "")
    if explicit:
        return explicit
    uid_val = None
    try:
        cand = (user_obj or {}).get("id") or uid_raw
        if cand is not None and str(cand).strip().isdigit():
            uid_val = int(str(cand).strip())
    except Exception:
        uid_val = None
    tg_code = str((user_obj or {}).get("language_code") or "")
    return get_effective_lang(uid_val, tg_code)


def _captcha_secret_key() -> bytes:
    return hashlib.sha256(f"GumStarsCaptcha:{TOKEN or 'local-dev'}".encode("utf-8")).digest()


def issue_miniapp_captcha() -> dict:
    payload = {
        "iat": round(time.time(), 3),
        "exp": int(time.time()) + 600,
        "n": uuid.uuid4().hex[:8],
    }
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_captcha_secret_key(), b64.encode("ascii"), hashlib.sha256).hexdigest()[:32]
    return {
        "ok": True,
        "token": f"{b64}.{sig}",
        "min_ms": 1400,
    }


def verify_miniapp_captcha(token: str) -> bool:
    if not token or "." not in token:
        return False
    try:
        b64, sig = token.split(".", 1)
        expected_sig = hmac.new(_captcha_secret_key(), b64.encode("ascii"), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(expected_sig, sig.strip().lower()):
            return False
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        now = time.time()
        if int(payload.get("exp") or 0) < int(now):
            return False
        iat = float(payload.get("iat") or 0)
        if (now - iat) < 1.0:
            return False
        return True
    except Exception:
        return False


async def handle_health(_request: web.Request):
    return web.Response(text="Bot is running!")


async def start_web_server(bot: Bot):
    app = web.Application()
    app.router.add_get("/health", handle_health)

    async def serve_terms(_request: web.Request):
        return web.Response(
            text=render_terms_page(),
            content_type="text/html",
            charset="utf-8",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    async def serve_privacy(_request: web.Request):
        return web.Response(
            text=render_privacy_page(),
            content_type="text/html",
            charset="utf-8",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    async def serve_refund(_request: web.Request):
        return web.Response(
            text=render_refund_page(),
            content_type="text/html",
            charset="utf-8",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    async def coinso_webhook(request: web.Request):
        raw_body = await request.read()
        status_code, resp_json = await handle_coinso_webhook(bot, raw_body, dict(request.headers))
        return web.json_response(resp_json, status=status_code)

    async def xrocket_webhook(request: web.Request):
        raw_body = await request.read()
        status_code, resp_json = await handle_xrocket_webhook(bot, raw_body, dict(request.headers))
        return web.json_response(resp_json, status=status_code)

    async def serve_webapp(_request: web.Request):
        if os.path.exists(WEBAPP_HTML_PATH):
            return web.FileResponse(WEBAPP_HTML_PATH, headers={"Cache-Control": "no-store, no-cache, must-revalidate"})
        return web.Response(text="Bot is running!")

    async def serve_webapp_logo(_request: web.Request):
        if os.path.exists(WEBAPP_LOGO_PATH):
            return web.FileResponse(WEBAPP_LOGO_PATH)
        return web.Response(text="Logo not found", status=404)

    async def api_qr_code(request: web.Request):
        payload = str(request.query.get("data") or "").strip()
        if not payload or len(payload) > 800:
            return web.Response(text="Invalid QR payload", status=400)
        png_bytes = generate_ton_qr_png(payload)
        if not png_bytes:
            return web.Response(text="QR generator unavailable", status=503)
        return web.Response(
            body=png_bytes,
            content_type="image/png",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    async def api_miniapp_captcha(_request: web.Request):
        return web.json_response(issue_miniapp_captcha())

    async def api_miniapp_catalog(request: web.Request):
        req_lang = _resolve_req_lang(
            str(request.query.get("lang") or ""),
            request.query.get("uid") or "",
        )
        await refresh_market_rates()
        cat = get_miniapp_catalog(lang=req_lang)
        rates_now = get_market_rates_cache()
        ton_rate = float(rates_now.get("ton_usd") or 0.99)
        cat["gateways"] = {
            "coinso": is_coinso_configured() and req_lang not in ("en", "es"),
            "cryptobot": cryptopay is not None,
            "xrocket": is_xrocket_configured(),
            "ton_direct": is_ton_direct_configured(),
        }
        cat["pricing_rules"] = {
            "min_sbp_rub": MIN_COINSO_SBP_RUB,
            "fee_coinso_pct": FEE_COINSO_PCT,
            "fee_cryptobot_pct": FEE_CRYPTOBOT_PCT,
            "fee_xrocket_pct": FEE_XROCKET_PCT,
            "gram_buffer_pct": GRAM_VOLATILITY_BUFFER_PCT,
            "ton_usd_rate": ton_rate,
            "gram_usd_rate": ton_rate,
        }
        cat["sell_stars"] = {
            "rate_usdt": SELL_STARS_RATE_USDT,
            "rate_rub": SELL_STARS_RATE_RUB,
            "min": SELL_STARS_MIN,
            "max": SELL_STARS_MAX,
        }
        return web.json_response(cat)

    async def api_miniapp_order(request: web.Request):
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "Invalid JSON"}, status=400)

        req_lang = _resolve_req_lang(str(body.get("lang") or ""), body.get("uid") or "")
        init_data = str(body.get("initData") or "")
        verified = resolve_webapp_user(
            init_data,
            body.get("uid") or "",
            str(body.get("un") or ""),
            str(body.get("sig") or ""),
        )
        if not verified or not verified.get("user", {}).get("id"):
            return web.json_response({"ok": False, "error": t(req_lang, "api_open_from_bot")}, status=401)

        user_obj = verified["user"]
        req_lang = _resolve_req_lang(str(body.get("lang") or ""), user_obj=user_obj)

        if not verify_miniapp_captcha(str(body.get("captcha_token") or "")):
            return web.json_response({"ok": False, "error": t(req_lang, "api_captcha_fail")}, status=400)

        buyer_id = int(user_obj["id"])
        buyer_username = str(user_obj.get("username") or "")
        bot_db.add_user(buyer_id, username=buyer_username)

        prod_key = str(body.get("prod_key") or "").strip()
        if not get_product_info(prod_key, lang=req_lang):
            return web.json_response({"ok": False, "error": t(req_lang, "api_prod_not_found")}, status=404)

        target_user = str(body.get("target_user") or (f"@{buyer_username}" if buyer_username else str(buyer_id))).strip()
        details = str(body.get("details") or "").strip()
        method = str(body.get("method") or "").strip().lower() or None

        checkout = await create_unified_checkout_data(
            buyer_id=buyer_id,
            buyer_username=buyer_username,
            prod_key=prod_key,
            target_user=target_user,
            details=details,
            preferred_method=method,
            lang=req_lang,
        )
        if not checkout.get("ok"):
            return web.json_response(checkout, status=400)

        ton_opts_out = {}
        for c_key, c_info in (checkout.get("ton_options") or {}).items():
            item_copy = dict(c_info)
            if item_copy.get("ton_link"):
                item_copy["qr_url"] = f"/api/qr?data={urllib.parse.quote(item_copy['ton_link'], safe='')}"
            ton_opts_out[c_key] = item_copy

        return web.json_response({
            "ok": True,
            "order_id": checkout["order_id"],
            "product": checkout["product"],
            "options": checkout["options"],
            "ton_options": ton_opts_out,
            "crypto_only": checkout["crypto_only"],
        })

    async def api_miniapp_order_status(request: web.Request):
        order_id = str(request.query.get("order_id") or "").strip()
        init_data = str(request.headers.get("X-Telegram-Init-Data") or "")
        verified = resolve_webapp_user(
            init_data,
            request.headers.get("X-Webapp-Uid") or "",
            str(request.headers.get("X-Webapp-Un") or ""),
            str(request.headers.get("X-Webapp-Sig") or ""),
        )
        if not verified:
            return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)

        meta = bot_db.get_order_meta(order_id) or {}
        if meta.get("user_id") and int(meta["user_id"]) != int(verified["user"].get("id", 0)):
            return web.json_response({"ok": False, "error": "Forbidden"}, status=403)

        st = bot_db.get_transaction_status(order_id)
        if st == "completed":
            return web.json_response({"ok": True, "status": "completed"})
        if meta.get("paid"):
            return web.json_response({"ok": True, "status": "paid"})

        pending = PENDING_ORDERS.get(order_id) or {}
        if pending.get("processed"):
            return web.json_response({"ok": True, "status": "paid"})
        prov_hint = str(meta.get("payment_provider") or "").lower()
        # Проверяем шлюзы по запросу из Mini App
        coinso_id = pending.get("options", {}).get("coinso", {}).get("invoice_id") or (
            meta.get("payment_id") if ("coinso" in prov_hint or "сбп" in prov_hint) else None
        )
        if coinso_id and is_coinso_configured():
            c_res = await check_coinso_status(str(coinso_id))
            if c_res.get("is_paid"):
                await process_successful_gateway_payment(bot, order_id, "СБП")
                return web.json_response({"ok": True, "status": "paid"})

        cbot_id = pending.get("options", {}).get("cryptobot", {}).get("invoice_id") or (
            meta.get("payment_id") if "cryptobot" in prov_hint else None
        )
        if cbot_id and str(cbot_id).isdigit():
            cb_res = await check_cryptobot_invoice(cbot_id, cryptopay_client=cryptopay)
            if cb_res.get("is_paid"):
                await process_successful_gateway_payment(bot, order_id, "CryptoBot (USDT)")
                return web.json_response({"ok": True, "status": "paid"})

        xr_id = pending.get("options", {}).get("xrocket", {}).get("invoice_id") or (
            meta.get("payment_id") if "xrocket" in prov_hint else None
        )
        if xr_id and is_xrocket_configured():
            xr_res = await check_xrocket_invoice(str(xr_id))
            if xr_res.get("is_paid"):
                await process_successful_gateway_payment(bot, order_id, "xRocket (USDT)")
                return web.json_response({"ok": True, "status": "paid"})

        ton_opts = pending.get("ton_options") or {}
        ton_candidates = []
        seen_cands = set()
        pref = str(pending.get("preferred_method") or "").lower()
        coin_order = (
            ("GRAM", "TON", "USDT")
            if pref in ("gram", "ton")
            else ("USDT", "GRAM", "TON")
        )
        for coin in coin_order:
            info = ton_opts.get(coin)
            if info and info.get("memo") and float(info.get("amount") or 0) > 0:
                sig = (coin, str(info["memo"]).upper())
                if sig not in seen_cands:
                    seen_cands.add(sig)
                    ton_candidates.append({"coin": coin, "memo": info["memo"], "amount": float(info["amount"])})
        if meta.get("memo_code") and float(meta.get("coin_amount") or 0) > 0:
            m_coin = str(meta.get("coin") or ("GRAM" if "gram" in prov_hint else "USDT")).upper()
            sig = (m_coin, str(meta["memo_code"]).upper())
            if sig not in seen_cands:
                seen_cands.add(sig)
                ton_candidates.append({"coin": m_coin, "memo": meta["memo_code"], "amount": float(meta["coin_amount"])})

        if ton_candidates:
            t_res = await check_ton_direct_candidates(ton_candidates)
            if t_res.get("is_paid"):
                paid_coin = str(t_res.get("coin") or ton_candidates[0]["coin"])
                await process_successful_gateway_payment(bot, order_id, f"{paid_coin} (TON)")
                return web.json_response({"ok": True, "status": "paid"})

        return web.json_response({"ok": True, "status": st or "in_progress"})

    async def api_miniapp_sell_stars(request: web.Request):
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "Invalid JSON"}, status=400)

        req_lang = _resolve_req_lang(str(body.get("lang") or ""), body.get("uid") or "")
        verified = resolve_webapp_user(
            str(body.get("initData") or ""),
            body.get("uid") or "",
            str(body.get("un") or ""),
            str(body.get("sig") or ""),
        )
        if not verified or not verified.get("user", {}).get("id"):
            return web.json_response({"ok": False, "error": t(req_lang, "api_open_from_bot")}, status=401)

        user_obj = verified["user"]
        req_lang = _resolve_req_lang(str(body.get("lang") or ""), user_obj=user_obj)
        uid = int(user_obj["id"])
        uname = str(user_obj.get("username") or "")
        qty = int(body.get("stars_amount") or 0)
        payout_method = str(body.get("payout_method") or "usdt").strip().lower()
        if payout_method not in ("usdt", "sbp"):
            payout_method = "usdt"
        wallet = str(body.get("ton_wallet") or "").strip()
        phone = str(body.get("phone") or "").strip()
        bank_name = str(body.get("bank_name") or "").strip()
        card_raw = re.sub(r"[\s\-]+", "", str(body.get("card_number") or "").strip())

        if qty < SELL_STARS_MIN or qty > SELL_STARS_MAX:
            return web.json_response({"ok": False, "error": t(req_lang, "api_sell_range", min_s=SELL_STARS_MIN, max_s=SELL_STARS_MAX)}, status=400)

        req_id = f"SELL_{uuid.uuid4().hex[:8].upper()}"

        if payout_method == "sbp":
            phone_digits = re.sub(r"\D", "", phone)
            if len(bank_name) < 2:
                return web.json_response({"ok": False, "error": t(req_lang, "api_sell_bad_sbp_bank")}, status=400)
            if card_raw and (not card_raw.isdigit() or not (13 <= len(card_raw) <= 19)):
                return web.json_response({"ok": False, "error": t(req_lang, "api_sell_bad_sbp_card")}, status=400)
            if not card_raw and len(phone_digits) < 10:
                return web.json_response({"ok": False, "error": t(req_lang, "api_sell_bad_sbp_details")}, status=400)
            if phone and len(phone_digits) < 10:
                return web.json_response({"ok": False, "error": t(req_lang, "api_sell_bad_sbp_details")}, status=400)

            payout_rub = round(qty * SELL_STARS_RATE_RUB, 2)
            payout_usdt = 0.0
            bot_db.create_sell_request(
                req_id,
                uid,
                uname,
                phone,
                qty,
                payout_usdt=0.0,
                ton_wallet="",
                payout_method="sbp",
                payout_rub=payout_rub,
                bank_name=bank_name,
                card_number=card_raw,
            )
            invoice_desc = t(req_lang, "sell_invoice_desc_sbp", rub=payout_rub, bank=bank_name[:18], req_id=req_id)
        else:
            if not wallet or len(wallet) != 48 or not wallet.startswith(("EQ", "UQ", "kQ", "0Q")):
                return web.json_response({"ok": False, "error": t(req_lang, "api_sell_bad_wallet")}, status=400)
            payout_usdt = round(qty * SELL_STARS_RATE_USDT, 2)
            payout_rub = 0.0
            bot_db.create_sell_request(
                req_id,
                uid,
                uname,
                phone,
                qty,
                payout_usdt=payout_usdt,
                ton_wallet=wallet,
                payout_method="usdt",
                payout_rub=0.0,
            )
            invoice_desc = t(req_lang, "sell_invoice_desc", usdt=payout_usdt, wallet=wallet[:12], req_id=req_id)

        invoice_link = await bot.create_invoice_link(
            title=t(req_lang, "sell_invoice_title", qty=qty),
            description=invoice_desc,
            payload=f"sell_stars:{req_id}",
            currency="XTR",
            prices=[LabeledPrice(label=f"{qty} Stars", amount=qty)],
        )
        return web.json_response({
            "ok": True,
            "request_id": req_id,
            "payout_method": payout_method,
            "payout_usdt": payout_usdt,
            "payout_rub": payout_rub,
            "invoice_link": invoice_link,
        })

    async def api_miniapp_verify_draft(request: web.Request):
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "Invalid JSON"}, status=400)

        req_lang = _resolve_req_lang(str(body.get("lang") or ""), body.get("uid") or "")
        verified = resolve_webapp_user(
            str(body.get("initData") or ""),
            body.get("uid") or "",
            str(body.get("un") or ""),
            str(body.get("sig") or ""),
        )
        if not verified or not verified.get("user", {}).get("id"):
            return web.json_response({"ok": False, "error": t(req_lang, "api_open_verify_from_bot")}, status=401)

        req_lang = _resolve_req_lang(str(body.get("lang") or ""), user_obj=verified["user"])
        if not verify_miniapp_captcha(str(body.get("captcha_token") or "")):
            return web.json_response({"ok": False, "error": t(req_lang, "api_verify_fail")}, status=400)

        draft_id = str(body.get("draft_id") or "").strip()
        if not draft_id:
            return web.json_response({"ok": False, "error": t(req_lang, "api_no_draft")}, status=400)

        method_override = str(body.get("method") or "").strip().lower()
        res = await complete_draft_verification(
            bot,
            draft_id,
            int(verified["user"]["id"]),
            method_override=method_override,
            lang=req_lang,
        )
        return web.json_response(res, status=200 if res.get("ok") else 400)

    app.router.add_get("/", serve_webapp)
    app.router.add_post("/coinso/webhook", coinso_webhook)
    app.router.add_post("/xrocket/webhook", xrocket_webhook)
    app.router.add_get("/webapp", serve_webapp)
    app.router.add_get("/webapp/logo.jpg", serve_webapp_logo)
    app.router.add_get("/terms", serve_terms)
    app.router.add_get("/privacy", serve_privacy)
    app.router.add_get("/refund", serve_refund)
    app.router.add_get("/api/qr", api_qr_code)
    app.router.add_get("/api/miniapp/captcha", api_miniapp_captcha)
    app.router.add_post("/api/miniapp/verify-draft", api_miniapp_verify_draft)
    app.router.add_get("/api/miniapp/catalog", api_miniapp_catalog)
    app.router.add_post("/api/miniapp/order", api_miniapp_order)
    app.router.add_get("/api/miniapp/order/status", api_miniapp_order_status)
    app.router.add_post("/api/miniapp/sell-stars", api_miniapp_sell_stars)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logger.info(f"GumStars v2 web server & Mini App running on port {PORT}")


async def auto_poll_pending_orders(bot: Bot):
    """Фоновое авто-подтверждение оплат и обновление лайв-курсов GRAM/TON."""
    last_rate_sync = 0.0
    while True:
        await asyncio.sleep(10)
        now = time.time()
        if (now - last_rate_sync) >= 60:
            last_rate_sync = now
            try:
                await refresh_market_rates()
            except Exception as e:
                logger.debug("Background market rates refresh error: %s", e)
        for order_id, pending in list(PENDING_ORDERS.items()):
            try:
                if pending.get("processed"):
                    continue
                created_at = float(pending.get("created_at") or now)
                if (now - created_at) > 2400:
                    PENDING_ORDERS.pop(order_id, None)
                    continue

                meta = bot_db.get_order_meta(order_id) or {}
                if meta.get("paid") or bot_db.get_transaction_status(order_id) == "completed":
                    pending["processed"] = True
                    continue

                opts = pending.get("options") or {}
                ton_opts = pending.get("ton_options") or {}

                xr_id = opts.get("xrocket", {}).get("invoice_id")
                if xr_id and is_xrocket_configured():
                    xr_res = await check_xrocket_invoice(str(xr_id))
                    if xr_res.get("is_paid"):
                        await process_successful_gateway_payment(bot, order_id, "xRocket (USDT)")
                        continue

                cbot_id = opts.get("cryptobot", {}).get("invoice_id")
                if cbot_id and str(cbot_id).isdigit():
                    cb_res = await check_cryptobot_invoice(cbot_id, cryptopay_client=cryptopay)
                    if cb_res.get("is_paid"):
                        await process_successful_gateway_payment(bot, order_id, "CryptoBot (USDT)")
                        continue

                coinso_id = opts.get("coinso", {}).get("invoice_id")
                if coinso_id and is_coinso_configured():
                    c_res = await check_coinso_status(str(coinso_id))
                    if c_res.get("is_paid"):
                        await process_successful_gateway_payment(bot, order_id, "СБП")
                        continue

                pref = str(pending.get("preferred_method") or "").lower()
                coins_to_check = (
                    ["GRAM", "TON"] if pref in ("gram", "ton")
                    else ["USDT"] if pref == "usdt"
                    else ["USDT", "GRAM", "TON"]
                )
                ton_cands = []
                for coin in coins_to_check:
                    info = ton_opts.get(coin)
                    if info and info.get("memo") and float(info.get("amount") or 0) > 0:
                        ton_cands.append({"coin": coin, "memo": info["memo"], "amount": float(info["amount"])})
                if ton_cands:
                    t_res = await check_ton_direct_candidates(ton_cands)
                    if t_res.get("is_paid"):
                        paid_coin = str(t_res.get("coin") or ton_cands[0]["coin"])
                        await process_successful_gateway_payment(bot, order_id, f"{paid_coin} (TON)")
                        continue
            except Exception as e:
                logger.warning("Auto-poller error for %s: %s", order_id, e)
            await asyncio.sleep(0.25)


async def main():
    if not TOKEN:
        raise ValueError("BOT_TOKEN (или TOKEN) не задан в переменных окружения Render!")

    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await start_web_server(bot)

    dp = Dispatcher()
    dp.include_router(rt)

    await refresh_market_rates(force=True)
    try:
        await bot.set_chat_menu_button(menu_button=MenuButtonDefault())
    except Exception as e:
        logger.warning("set_chat_menu_button error: %s", e)

    await bot.delete_webhook(drop_pending_updates=True)
    asyncio.create_task(auto_poll_pending_orders(bot))
    logger.info("GumStars v2 bot polling started!")
    await dp.start_polling(bot, drop_pending_updates=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Завершение работы")
