import asyncio
import hashlib
import hmac
import html
import json
import logging
import os
import random
import re
import time
import urllib.parse
import uuid
from datetime import datetime
from types import SimpleNamespace

import aiohttp
from aiocryptopay import AioCryptoPay, Networks
from aiogram import BaseMiddleware, Bot, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    KeyboardButton,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from catalog import (
    DELIVERY_TEMPLATES,
    ESIM_CARD_GUIDE,
    ESIM_COUNTRIES,
    PRICES,
    VPN_PLATFORM_GUIDES,
    compute_live_stars_quote,
    get_delivery_template,
    get_esim_card_guide,
    get_esim_countries,
    get_esim_products_by_country,
    get_product_info,
    get_vpn_platform_guide,
)
from config import (
    ADMIN_PASSWORD,
    ALLOWED_ADMIN_IDS,
    CRYPTO_BOT_TOKEN,
    DATABASE,
    FALLBACK_USD_RUB,
    FEE_COINSO_PCT,
    FEE_CRYPTOBOT_PCT,
    FEE_XROCKET_PCT,
    FRAGMENT_API_KEY,
    GRAMIX_API_KEY,
    GRAM_VOLATILITY_BUFFER_PCT,
    MIN_COINSO_SBP_RUB,
    REQUIRED_CHANNEL_ID,
    REQUIRED_CHANNEL_URL,
    REVIEW_CHANNEL_ID,
    SELL_STARS_MAX,
    SELL_STARS_MIN,
    SELL_STARS_RATE_RUB,
    SELL_STARS_RATE_USDT,
    TOKEN,
    WEBAPP_URL,
    calc_gateway_rub,
    calc_gateway_usdt,
    clear_price_override,
    get_live_pricing_config,
    get_market_rates_cache,
    get_price_overrides,
    is_test_prices_active,
    replace_price_overrides,
    set_live_pricing_config,
    set_price_override,
    set_runtime_test_mode,
)
from db import BotDB
from i18n import (
    ALL_BTN_TEXTS,
    LANG_LABELS,
    SUPPORTED_LANGS,
    btn_text,
    normalize_lang,
    t,
)
from payments import (
    build_ton_direct_payment,
    check_coinso_status,
    check_cryptobot_invoice,
    check_ton_direct_transfer,
    check_xrocket_invoice,
    create_coinso_payment,
    create_xrocket_invoice,
    generate_ton_qr_png,
    get_ton_usd_rate,
    is_coinso_configured,
    is_ton_direct_configured,
    is_xrocket_configured,
    refresh_market_rates,
    verify_coinso_signature,
    verify_xrocket_signature,
)

logger = logging.getLogger(__name__)

VPN_GUIDES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vpn_guides")
VPN_ISSUED_KEYS: dict[str, str] = {}


def _store_vpn_order_key(order_id: str, vpn_key: str):
    oid = str(order_id or "").strip()
    val = str(vpn_key or "").strip()
    if not oid or not val:
        return
    VPN_ISSUED_KEYS[oid] = val
    try:
        bot_db.set_setting(f"vpn_order_key_{oid}", val)
    except Exception:
        pass


def _get_vpn_order_key(order_id: str) -> str:
    oid = str(order_id or "").strip()
    if not oid:
        return ""
    if VPN_ISSUED_KEYS.get(oid):
        return VPN_ISSUED_KEYS[oid]
    try:
        val = bot_db.get_setting(f"vpn_order_key_{oid}", "")
        if val:
            VPN_ISSUED_KEYS[oid] = val
            return val
    except Exception:
        pass
    try:
        val2 = bot_db.get_vpn_key_by_order(oid)
        if val2:
            VPN_ISSUED_KEYS[oid] = val2
            return val2
    except Exception:
        pass
    return ""


def _vpn_os_picker_keyboard(
    order_id: str,
    lang: str = "ru",
    exclude_os: str = "",
    include_back: bool = True,
) -> InlineKeyboardMarkup:
    oid = str(order_id or "").strip()
    rows: list[list[InlineKeyboardButton]] = []
    other_btns: list[InlineKeyboardButton] = []
    for os_key in ("ios", "android", "windows"):
        if os_key == exclude_os:
            continue
        g = get_vpn_platform_guide(os_key, lang)
        btn = InlineKeyboardButton(text=g["label"], callback_data=f"vpn_os_{os_key}_{oid}")
        if exclude_os:
            other_btns.append(btn)
        else:
            rows.append([btn])
    if other_btns:
        rows.append(other_btns)
    if include_back:
        rows.append([InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


MIN_WITHDRAW = 50
REFERRAL_BONUS = 50
REFERRAL_MIN_AMOUNT = 300  # Бонус 50 звёзд начисляется при первой покупке друга от 300 ₽

ADMIN_IDS = [int(x.strip()) for x in ALLOWED_ADMIN_IDS.split(",") if x.strip().isdigit()]
ADMIN_ID = ADMIN_IDS[0] if ADMIN_IDS else 7461353872

cryptopay = (
    AioCryptoPay(token=CRYPTO_BOT_TOKEN, network=Networks.MAIN_NET)
    if CRYPTO_BOT_TOKEN
    else None
)
FRAGMENT_API_URL = os.getenv(
    "FRAGMENT_API_URL", "https://api.fragment-api.com/api/v1/partner"
)
admin_bot = (
    Bot(token=os.getenv("ADMIN_BOT_TOKEN", ""))
    if os.getenv("ADMIN_BOT_TOKEN")
    else None
)

rt = Router()
bot_db = BotDB(DATABASE)
PENDING_ORDERS: dict[str, dict] = {}
PENDING_DRAFTS: dict[str, dict] = {}
CAPTCHA_POOL = [
    ("⭐", "Звезду"),
    ("💎", "Кристалл"),
    ("🚀", "Ракету"),
    ("🛡", "Щит"),
]
ORDER_PROCESS_LOCKS: dict[str, asyncio.Lock] = {}
USER_CHECKOUT_INFLIGHT: set[int] = set()


def sync_live_pricing_from_db():
    """Загружает сохранённые админ-настройки динамического курса из БД поверх env."""
    try:
        ov: dict = {}
        en_raw = bot_db.get_setting("live_gram_pricing", "").strip().lower()
        if en_raw in ("1", "true", "on", "yes"):
            ov["enabled"] = True
        elif en_raw in ("0", "false", "off", "no"):
            ov["enabled"] = False
        for db_key, cfg_key in (
            ("live_profit_min_rub", "profit_min_rub"),
            ("live_profit_pct", "profit_pct"),
            ("live_buffer_pct", "buffer_pct"),
            ("star_cost_usd", "star_cost_usd"),
        ):
            raw = bot_db.get_setting(db_key, "").strip()
            if raw:
                try:
                    ov[cfg_key] = float(raw.replace(",", "."))
                except ValueError:
                    pass
        if ov:
            set_live_pricing_config(**ov)
    except Exception as e:
        logger.debug("sync_live_pricing_from_db skipped: %s", e)


def sync_price_overrides_from_db():
    """Загружает сохранённые админом цены пакетов и разделов из БД."""
    try:
        raw = bot_db.get_setting("price_overrides_json", "").strip()
        if raw:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                replace_price_overrides(parsed)
    except Exception as e:
        logger.debug("sync_price_overrides_from_db skipped: %s", e)


def _save_price_overrides_to_db():
    try:
        bot_db.set_setting(
            "price_overrides_json",
            json.dumps(get_price_overrides(), ensure_ascii=False),
        )
    except Exception as e:
        logger.warning("save_price_overrides error: %s", e)


sync_live_pricing_from_db()
sync_price_overrides_from_db()

OFERTA_URL = os.getenv(
    "OFERTA_URL",
    "https://telegra.ph/Publichnaya-oferta-i-Politika-vozvrata-GumStars-12-05",
).strip()
DOCS_URL = os.getenv(
    "DOCS_URL",
    "https://telegra.ph/Dokumenty-servisa-i-Politika-konfidencialnosti-GumStars-12-05",
).strip()
_BASE_WEB_URL = (WEBAPP_URL or "").rstrip("/")
TERMS_URL = os.getenv("TERMS_URL", f"{_BASE_WEB_URL}/terms" if _BASE_WEB_URL else OFERTA_URL).strip()
PRIVACY_URL = os.getenv("PRIVACY_URL", f"{_BASE_WEB_URL}/privacy" if _BASE_WEB_URL else DOCS_URL).strip()
REFUND_URL = os.getenv("REFUND_URL", f"{_BASE_WEB_URL}/refund" if _BASE_WEB_URL else OFERTA_URL).strip()


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID or user_id in ADMIN_IDS


def get_effective_lang(user_id: int | None = None, tg_lang_code: str = "") -> str:
    if user_id:
        saved = bot_db.get_user_lang(int(user_id))
        if saved in SUPPORTED_LANGS:
            return saved
    return normalize_lang(tg_lang_code, "ru")


def _event_lang(event) -> str:
    user = getattr(event, "from_user", None)
    if not user:
        return "ru"
    return get_effective_lang(getattr(user, "id", None), getattr(user, "language_code", "") or "")


def get_required_channel() -> tuple[str, str]:
    db_ch = bot_db.get_setting("required_channel_id", "").strip()
    if db_ch.upper() in ("OFF", "0", "NONE", "FALSE", "DISABLED"):
        return ("", "")
    ch_id = db_ch or REQUIRED_CHANNEL_ID
    if not ch_id or ch_id.upper() in ("OFF", "0", "NONE", "FALSE", "DISABLED"):
        return ("", "")
    db_url = bot_db.get_setting("required_channel_url", "").strip()
    ch_url = db_url or REQUIRED_CHANNEL_URL
    if not ch_url:
        if ch_id.startswith("@"):
            ch_url = f"https://t.me/{ch_id.lstrip('@')}"
        elif not ch_id.startswith("-") and not ch_id.isdigit():
            ch_url = f"https://t.me/{ch_id.lstrip('@')}"
    return (ch_id, ch_url)


def _parse_chat_target(raw_id: str):
    s = str(raw_id or "").strip()
    if s.startswith("https://t.me/") or s.startswith("http://t.me/"):
        slug = s.split("t.me/", 1)[1].split("/", 1)[0].split("?", 1)[0].strip()
        if slug and not slug.startswith("+"):
            return f"@{slug.lstrip('@')}"
    if (s.startswith("-") and s[1:].isdigit()) or s.isdigit():
        return int(s)
    return s if s.startswith("@") else f"@{s}"


async def check_user_subscribed(bot_obj: Bot, user_id: int) -> tuple[bool, str, str]:
    ch_id, ch_url = get_required_channel()
    if not ch_id:
        return (True, "", "")
    try:
        member = await bot_obj.get_chat_member(chat_id=_parse_chat_target(ch_id), user_id=int(user_id))
        status = str(getattr(member, "status", "") or "").lower()
        if "." in status:
            status = status.split(".")[-1]
        is_ok = status in ("member", "administrator", "creator") or (
            status == "restricted" and bool(getattr(member, "is_member", False))
        )
        return (is_ok, ch_id, ch_url)
    except Exception as e:
        logger.warning("check_user_subscribed error (channel=%s, user=%s): %s", ch_id, user_id, e)
        # Не блокируем весь магазин, если бот потерял админку в канале
        return (True, ch_id, ch_url)


async def send_subscribe_gate(event: Message | CallbackQuery, lang: str, ch_id: str = "", ch_url: str = ""):
    if not ch_id:
        ch_id, ch_url = get_required_channel()
    rows = []
    if ch_url:
        rows.append([InlineKeyboardButton(text=t(lang, "btn_subscribe_channel"), url=ch_url)])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_check_sub"), callback_data="check_sub")])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_lang"), callback_data="open_lang_menu")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    text = t(lang, "sub_gate_text")
    if isinstance(event, CallbackQuery):
        await safe_edit(event, text, kb)
        try:
            await event.answer()
        except Exception:
            pass
    else:
        await event.answer(text, reply_markup=kb, parse_mode="HTML")


async def send_language_picker(event: Message | CallbackQuery, lang: str = "ru"):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=LANG_LABELS["ru"], callback_data="set_lang_ru"),
                InlineKeyboardButton(text=LANG_LABELS["en"], callback_data="set_lang_en"),
            ],
            [
                InlineKeyboardButton(text=LANG_LABELS["es"], callback_data="set_lang_es"),
                InlineKeyboardButton(text=LANG_LABELS["uk"], callback_data="set_lang_uk"),
            ],
        ]
    )
    text = t(lang, "lang_choose_title")
    if isinstance(event, CallbackQuery):
        await safe_edit(event, text, kb)
        try:
            await event.answer()
        except Exception:
            pass
    else:
        await event.answer(text, reply_markup=kb, parse_mode="HTML")


class SubscriptionGateMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if not user:
            return await handler(event, data)

        if isinstance(event, Message):
            if getattr(event, "successful_payment", None):
                return await handler(event, data)
            txt = (event.text or "").strip()
            if txt.startswith(("/start", "/lang", "/language")):
                return await handler(event, data)
            if is_admin(user.id) and txt.startswith(
                ("/admin", "/setchannel", "/channel", "/rates", "/margin", "/debug_pay", "/testmode", "/refund_stars", "/check")
            ):
                return await handler(event, data)
        elif isinstance(event, CallbackQuery):
            cb_data = event.data or ""
            if cb_data in ("check_sub", "open_lang_menu") or cb_data.startswith("set_lang_"):
                return await handler(event, data)

        bot_obj = data.get("bot") or getattr(event, "bot", None)
        if bot_obj:
            is_sub, ch_id, ch_url = await check_user_subscribed(bot_obj, user.id)
            if not is_sub:
                lang = get_effective_lang(user.id, getattr(user, "language_code", "") or "")
                await send_subscribe_gate(event, lang, ch_id, ch_url)
                return None
        return await handler(event, data)


rt.message.middleware(SubscriptionGateMiddleware())
rt.callback_query.middleware(SubscriptionGateMiddleware())


class WithdrawState(StatesGroup):
    waiting_for_amount = State()


class BuySteps(StatesGroup):
    choosing_category = State()
    choosing_recipient = State()
    entering_username = State()
    entering_details = State()
    choosing_product = State()


class SellStarsSteps(StatesGroup):
    entering_amount = State()
    choosing_method = State()
    entering_wallet = State()
    entering_bank = State()
    entering_card = State()
    sharing_phone = State()


class AdminReplyState(StatesGroup):
    waiting_for_text = State()


class UserStates(StatesGroup):
    waiting_for_support = State()


def get_balance(user_id: int) -> int:
    user_data = bot_db.get_user(user_id)
    return user_data[0] if user_data and user_data[0] is not None else 0


def set_balance(user_id: int, new_balance: int) -> None:
    bot_db.update_balance(user_id, new_balance)


def get_referrals_count(user_id: int) -> int:
    try:
        return bot_db.count_referrals(user_id)
    except Exception:
        logger.exception("count_referrals failed (user_id=%s)", user_id)
        return 0


async def _grant_referral_bonus_if_eligible(bot_obj: Bot, buyer_id: int, rub_price: float) -> None:
    """Начисляет реферальный бонус 50 ⭐ пригласившему при первой покупке друга от 300 ₽"""
    try:
        if not buyer_id or float(rub_price or 0) < REFERRAL_MIN_AMOUNT:
            return
        user_record = bot_db.get_user(buyer_id)
        if not user_record or len(user_record) <= 1 or not user_record[1]:
            return
        referrer_id = int(user_record[1])
        if bot_db.has_received_bonus_for(buyer_id):
            return

        ref_user = bot_db.get_user(referrer_id)
        ref_current_balance = ref_user[0] if ref_user and ref_user[0] is not None else 0
        bot_db.update_balance(referrer_id, ref_current_balance + REFERRAL_BONUS)
        bot_db.mark_bonus_received(buyer_id)
        try:
            ref_lang = get_effective_lang(referrer_id)
            await bot_obj.send_message(
                referrer_id,
                t(ref_lang, "ref_bonus_notify", min_amt=REFERRAL_MIN_AMOUNT, bonus=REFERRAL_BONUS),
                parse_mode="HTML",
            )
        except Exception as send_err:
            logger.warning("Не удалось уведомить реферера %s: %s", referrer_id, send_err)
    except Exception as e:
        logger.error("Ошибка начисления реферального бонуса: %s", e)


async def safe_edit(event: CallbackQuery | Message, text: str, reply_markup=None) -> None:
    msg = event.message if isinstance(event, CallbackQuery) else event
    if not msg:
        return

    is_photo = bool(getattr(msg, "photo", None) or getattr(msg, "caption", None) is not None)
    if is_photo:
        if len(text) <= 980:
            try:
                await msg.edit_caption(caption=text, reply_markup=reply_markup, parse_mode="HTML")
                return
            except Exception as e:
                if "message is not modified" in str(e).lower():
                    return
                logger.debug("safe_edit edit_caption fallback: %s", e)
    else:
        try:
            await msg.edit_text(text, reply_markup=reply_markup, parse_mode="HTML")
            return
        except Exception as e:
            err = str(e).lower()
            if "message is not modified" in err:
                return
            if "message to edit has no text" in err or "message is not a text" in err:
                if len(text) <= 980:
                    try:
                        await msg.edit_caption(caption=text, reply_markup=reply_markup, parse_mode="HTML")
                        return
                    except Exception:
                        pass

    new_msg = None
    try:
        new_msg = await msg.bot.send_message(
            chat_id=msg.chat.id, text=text, reply_markup=reply_markup, parse_mode="HTML"
        )
    except Exception as e:
        logger.warning("safe_edit HTML error: %s", e)
        try:
            new_msg = await msg.bot.send_message(
                chat_id=msg.chat.id, text=re.sub(r"<[^>]+>", "", text), reply_markup=reply_markup
            )
        except Exception as e2:
            logger.error("safe_edit plain text error: %s", e2)

    if new_msg:
        try:
            await msg.delete()
        except Exception:
            pass


# === БАННЕРЫ РАЗДЕЛОВ ===
BANNERS_FILE = "banners.json"

SECTION_PATTERNS = {
    "menu": ["menu", "меню"],
    "stars": ["star", "звезд"],
    "vpn": ["vpn", "впн"],
    "esim": ["esim", "есим", "sim"],
    "subs": ["subs", "sub", "подписк"],
    "sell_stars": ["sell", "выкуп", "продать"],
    "orders": ["order", "заказ"],
    "profile": ["profile", "профил"],
    "reviews": ["review", "отзыв"],
    "referrals": ["referral", "ref", "рефер"],
    "support": ["support", "поддерж"],
    "other": ["other", "прочее"],
}

SECTION_NAMES_RU = {
    "menu": "🏠 Главное меню",
    "stars": "⭐ Звёзды & Premium",
    "vpn": "🛡 VPN",
    "esim": "🌍 eSIM",
    "subs": "🎬 Подписки",
    "sell_stars": "💸 Продать звёзды",
    "orders": "📦 Мои заказы",
    "profile": "👤 Профиль",
    "reviews": "💬 Отзывы",
    "referrals": "👥 Рефералы",
    "support": "🛟 Поддержка",
    "other": "⚙️ Прочее",
}


def load_banners() -> dict:
    banners = {}
    try:
        db_banners = bot_db.get_all_banners()
        if db_banners:
            banners.update(db_banners)
    except Exception:
        pass
    if os.path.exists(BANNERS_FILE):
        try:
            with open(BANNERS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    banners.update(data)
        except Exception:
            pass
    return banners


def save_banner_file_id(name: str, file_id: str) -> None:
    try:
        bot_db.set_banner(name, file_id)
    except Exception as e:
        logger.error("save_banner_file_id error: %s", e)

    banners = load_banners()
    banners[name] = file_id
    try:
        with open(BANNERS_FILE, "w", encoding="utf-8") as f:
            json.dump(banners, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def get_banner(name: str, lang: str = "ru"):
    l = normalize_lang(lang, "ru")
    banners = load_banners()
    base_dir = os.path.dirname(os.path.abspath(__file__))

    if l != "ru":
        lkey = f"{l}:{name}"
        try:
            db_file_id = bot_db.get_banner(lkey)
            if db_file_id:
                return db_file_id
        except Exception:
            pass
        if lkey in banners and banners[lkey]:
            return banners[lkey]
        for folder in [
            os.path.join(base_dir, "banners", l),
            os.path.join("banners", l),
        ]:
            for ext in [".jpg", ".jpeg", ".png"]:
                p = os.path.join(folder, f"{name}{ext}")
                if os.path.exists(p):
                    try:
                        return FSInputFile(p)
                    except Exception:
                        pass

    try:
        db_file_id = bot_db.get_banner(name)
        if db_file_id:
            return db_file_id
    except Exception:
        pass
    if name in banners and banners[name]:
        return banners[name]
    for folder in [
        os.path.join(base_dir, "banners"),
        "banners",
        os.path.join(base_dir, "images"),
        "images",
        "public/images",
        ".",
    ]:
        for ext in [".jpg", ".jpeg", ".png"]:
            p = os.path.join(folder, f"{name}{ext}")
            if os.path.exists(p):
                try:
                    return FSInputFile(p)
                except Exception:
                    pass
    return None


@rt.message(F.photo, F.caption.startswith(("/banner", "/setbanner")))
@rt.message(F.text.startswith(("/banner", "/setbanner")))
async def set_banner_handler(message: Message):
    text_content = (message.caption or message.text or "").strip()
    parts = text_content.split()
    user_id = message.from_user.id
    allowed = is_admin(user_id) or (
        ADMIN_PASSWORD and any(p == ADMIN_PASSWORD for p in parts[2:])
    )
    if not allowed:
        return

    if len(parts) < 2:
        sections_list = "\n".join(
            [f"• <code>/banner {k} [ru|en|es|uk]</code> - {v}" for k, v in SECTION_NAMES_RU.items()]
        )
        await message.answer(
            "🖼 <b>Установка баннеров разделов из Telegram</b>\n\n"
            f"<blockquote>{sections_list}</blockquote>",
            parse_mode="HTML",
        )
        return

    raw_sec = parts[1].strip().lower()
    target_sec = None
    for sec_key, aliases in SECTION_PATTERNS.items():
        if raw_sec == sec_key or raw_sec in aliases:
            target_sec = sec_key
            break

    if not target_sec:
        await message.answer(
            f"❌ Неизвестный раздел: <code>{html.escape(raw_sec)}</code>.\n"
            f"Доступны: <code>{', '.join(SECTION_NAMES_RU.keys())}</code>",
            parse_mode="HTML",
        )
        return

    target_lang = "ru"
    if len(parts) >= 3 and parts[2].strip().lower() in ("ru", "en", "es", "uk", "ua"):
        target_lang = normalize_lang(parts[2], "ru")

    photo_obj = (
        message.photo[-1]
        if message.photo
        else (message.reply_to_message.photo[-1] if message.reply_to_message and message.reply_to_message.photo else None)
    )
    if not photo_obj:
        await message.answer(
            f"❌ Прикрепите картинку с подписью <code>/banner {target_sec}</code>.",
            parse_mode="HTML",
        )
        return

    save_key = f"{target_lang}:{target_sec}" if target_lang != "ru" else target_sec
    save_banner_file_id(save_key, photo_obj.file_id)
    await message.answer(
        f"✅ <b>Баннер для «{SECTION_NAMES_RU[target_sec]}» ({target_lang.upper()}) сохранён в БД!</b>",
        parse_mode="HTML",
    )


@rt.message(Command("banners"))
async def cmd_banners_status(message: Message):
    if not is_admin(message.from_user.id):
        return
    lines = ["<b>📊 Статус баннеров разделов (RU / EN / ES / UK)</b>\n"]
    for key, title in SECTION_NAMES_RU.items():
        statuses = []
        for l in SUPPORTED_LANGS:
            b = get_banner(key, l)
            tag = "📁" if isinstance(b, FSInputFile) else ("☁️" if b else "❌")
            statuses.append(f"{l.upper()}:{tag}")
        lines.append(f"• {title}: {' '.join(statuses)} (<code>/banner {key}</code>)")
    await message.answer("\n".join(lines), parse_mode="HTML")


@rt.message(Command("setchannel"))
async def cmd_set_channel(message: Message, command: CommandObject = None):
    """Настройка обязательной подписки на публичный канал: /setchannel @channel [url] или /setchannel off"""
    if not is_admin(message.from_user.id):
        return
    raw = (command.args or "").strip() if command else ""
    parts = raw.split()
    if not parts:
        ch_id, ch_url = get_required_channel()
        cur_status = f"<code>{html.escape(ch_id)}</code> ({html.escape(ch_url or 'нет ссылки')})" if ch_id else "⛔ Выключена"
        await message.answer(
            "📢 <b>Обязательная подписка на канал</b>\n\n"
            f"<blockquote>Текущий статус: {cur_status}</blockquote>\n\n"
            "Команды:\n"
            "• <code>/setchannel @ваш_канал</code> - включить проверку\n"
            "• <code>/setchannel -1001234567890 https://t.me/+invite</code> - для канала по ID\n"
            "• <code>/setchannel off</code> - отключить проверку\n"
            "• <code>/channel</code> - проверить права бота в канале",
            parse_mode="HTML",
        )
        return

    arg0 = parts[0].strip()
    if arg0.lower() in ("off", "0", "none", "выкл", "нет", "disable"):
        bot_db.set_setting("required_channel_id", "OFF")
        bot_db.set_setting("required_channel_url", "")
        await message.answer("✅ <b>Проверка подписки на канал ОТКЛЮЧЕНА.</b>", parse_mode="HTML")
        return

    ch_target = _parse_chat_target(arg0)
    ch_id_save = str(ch_target)
    explicit_url = parts[1].strip() if len(parts) >= 2 else ""
    if not explicit_url and isinstance(ch_target, str) and ch_target.startswith("@"):
        explicit_url = f"https://t.me/{ch_target.lstrip('@')}"

    warn_line = ""
    try:
        chat_obj = await message.bot.get_chat(ch_target)
        if getattr(chat_obj, "invite_link", None) and not explicit_url:
            explicit_url = chat_obj.invite_link
        if getattr(chat_obj, "username", None) and not explicit_url:
            explicit_url = f"https://t.me/{chat_obj.username}"
        me = await message.bot.get_me()
        bot_member = await message.bot.get_chat_member(ch_target, me.id)
        bst = str(getattr(bot_member, "status", "") or "").lower().split(".")[-1]
        if bst not in ("administrator", "creator"):
            warn_line = "\n\n⚠️ <b>Важно:</b> добавьте этого бота в <b>администраторы канала</b>, иначе Telegram не позволит проверять подписку пользователей!"
    except Exception as e:
        warn_line = (
            f"\n\n⚠️ <b>Предупреждение:</b> не удалось проверить канал (<code>{html.escape(str(e))}</code>).\n"
            "Убедитесь, что канал публичный/верный и бот добавлен в его администраторы."
        )

    bot_db.set_setting("required_channel_id", ch_id_save)
    bot_db.set_setting("required_channel_url", explicit_url)
    await message.answer(
        f"✅ <b>Обязательный канал сохранён!</b>\n\n"
        f"<blockquote>📢 Канал: <code>{html.escape(ch_id_save)}</code>\n"
        f"🔗 Ссылка: {html.escape(explicit_url or 'не указана')}</blockquote>"
        f"{warn_line}",
        parse_mode="HTML",
    )


@rt.message(Command("channel"))
async def cmd_channel_status(message: Message):
    if not is_admin(message.from_user.id):
        return
    ch_id, ch_url = get_required_channel()
    if not ch_id:
        await message.answer(
            "📢 Обязательная подписка сейчас <b>выключена</b>.\nВключить: <code>/setchannel @ваш_канал</code>",
            parse_mode="HTML",
        )
        return
    perm_txt = "⏳ Проверяем..."
    try:
        me = await message.bot.get_me()
        bm = await message.bot.get_chat_member(_parse_chat_target(ch_id), me.id)
        bst = str(getattr(bm, "status", "") or "").lower().split(".")[-1]
        perm_txt = "✅ Бот администратор (проверка работает)" if bst in ("administrator", "creator") else f"⚠️ Статус бота: {bst} (дайте боту админку в канале!)"
    except Exception as e:
        perm_txt = f"❌ Ошибка доступа: {html.escape(str(e))}"
    await message.answer(
        "📢 <b>Статус проверки подписки</b>\n\n"
        f"<blockquote>• Канал: <code>{html.escape(ch_id)}</code>\n"
        f"• Ссылка: {html.escape(ch_url or '-')}\n"
        f"• Права бота: {perm_txt}</blockquote>",
        parse_mode="HTML",
    )


@rt.message(Command("debug_pay"))
async def cmd_debug_pay(message: Message):
    """Диагностика платёжных шлюзов для администратора."""
    if not is_admin(message.from_user.id):
        return
    status_msg = await message.answer("🔍 Проверяем платёжные шлюзы...")
    xr_res = await create_xrocket_invoice(1.0, "USDT", "GumStars test invoice", f"TEST_{uuid.uuid4().hex[:6]}") if is_xrocket_configured() else {"ok": False, "error": "XROCKET_API_KEY не задан"}
    rates = await refresh_market_rates(force=True)
    ton_usd = float(rates.get("ton_usd") or 0.0)
    ton_rub = float(rates.get("ton_rub") or 0.0)
    usd_rub = float(rates.get("usd_rub") or FALLBACK_USD_RUB)
    cbot_status = "✅ Подключён" if cryptopay is not None else "❌ CRYPTO_BOT_TOKEN не задан"
    coinso_status = "✅ Настроен" if is_coinso_configured() else "⏸ Не задан (COINSO_PROJECT_ID / COINSO_SECRET_KEY)"
    xr_status = (
        f"✅ Работает ({xr_res.get('api_mode', 'api')})"
        if xr_res.get("ok")
        else f"❌ Ошибка: {xr_res.get('error', 'unknown')}"
    )
    ton_status = (
        f"✅ Кошелёк задан (1 GRAM [TON] ≈ ${ton_usd:.2f} / {ton_rub:.0f} ₽ | USD ≈ {usd_rub:.2f} ₽)"
        if is_ton_direct_configured()
        else "❌ TON_WALLET_ADDRESS не задан"
    )
    gramix_status = "✅ Задан" if (GRAMIX_API_KEY or FRAGMENT_API_KEY) else "❌ GRAMIX_API_KEY не задан"
    webapp_status = f"✅ {WEBAPP_URL}" if WEBAPP_URL else "❌ WEBAPP_URL не задан"

    await status_msg.edit_text(
        "<b>🛠 Диагностика GumStars</b>\n\n"
        f"<blockquote>"
        f"• <b>xRocket Pay:</b> {html.escape(xr_status)}\n"
        f"• <b>CryptoBot:</b> {html.escape(cbot_status)}\n"
        f"• <b>TON / GRAM / USDT:</b> {html.escape(ton_status)}\n"
        f"• <b>СБП (Coinso):</b> {html.escape(coinso_status)}\n"
        f"• <b>Gramix (автовыдача ⭐):</b> {html.escape(gramix_status)}\n"
        f"• <b>Mini App URL:</b> {html.escape(webapp_status)}"
        f"</blockquote>",
        parse_mode="HTML",
    )


def _fmt_gram(val: float) -> str:
    v = float(val or 0)
    if v >= 20:
        return str(int(round(v)))
    if v <= 0:
        return "0"
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _format_live_rates_report() -> str:
    cfg = get_live_pricing_config()
    rates = get_market_rates_cache()
    ton_usd = float(rates.get("ton_usd") or 0.0)
    ton_rub = float(rates.get("ton_rub") or 0.0)
    usd_rub = float(rates.get("usd_rub") or FALLBACK_USD_RUB)
    src = str(rates.get("source") or "fallback")
    mode_lbl = "✅ Лайв-курс ВКЛ" if cfg.get("enabled") else "⏸ Фикс из каталога (Лайв ВЫКЛ)"

    pack_lines = []
    for qty in (50, 100, 150, 250, 500, 1000, 2500):
        q = compute_live_stars_quote(qty)
        pinfo = get_product_info(f"prod_stars_{qty}", "ru") or q
        eff_rub = int(round(float(pinfo.get("amount") or q["amount"])))
        eff_usdt = float(pinfo.get("usdt") or q["usdt"])
        eff_gram = float(pinfo.get("gram_est") or q["gram_est"])
        eff_profit = round(eff_rub - float(q["cost_rub"]), 2)
        man_tag = " [фикс]" if pinfo.get("is_manual_price") else ""
        sbp_tot = calc_gateway_rub(eff_rub, "coinso")
        cbot_tot = calc_gateway_usdt(eff_usdt, "cryptobot")
        pack_lines.append(
            f"• <b>{qty} ⭐</b>: <b>{eff_rub} ₽</b>{man_tag} ({eff_usdt:.2f}$ / ~{_fmt_gram(eff_gram)} GRAM) | "
            f"+<b>{eff_profit:.1f} ₽</b> чистыми | СБП {sbp_tot} ₽ / CB {cbot_tot:.2f}$"
        )

    svc_lines = []
    for sk in ("prod_prem_3", "prod_vpn_1", "prod_sub_yt_1", "prod_esim_turkey_7d_1gb"):
        sp = get_product_info(sk, "ru")
        if sp:
            svc_lines.append(
                f"• {html.escape(sp['title'])}: <b>{int(round(sp['amount']))} ₽</b> "
                f"(${float(sp['usdt']):.2f} / ~{_fmt_gram(sp.get('gram_est') or 0)} GRAM)"
            )

    return (
        "<b>📈 Лайв-курс GRAM (TON) и маржа</b>\n\n"
        f"<blockquote>"
        f"• Режим: <b>{mode_lbl}</b> (источник: <code>{html.escape(src)}</code>)\n"
        f"• 1 GRAM (TON): <b>${ton_usd:.3f}</b> ≈ <b>{ton_rub:.2f} ₽</b>\n"
        f"• Индексный курс USD/RUB: <b>{usd_rub:.2f} ₽</b>\n"
        f"• Себестоимость 1 ⭐: <b>${cfg['star_cost_usd']:.4f}</b> | "
        f"Зазор спреда/газа: <b>+{cfg['buffer_pct']:g}%</b>\n"
        f"• Целевая чистая прибыль Stars: от <b>{cfg['profit_min_rub']:g} ₽</b> "
        f"(или <b>{cfg['profit_pct']:g}%</b> на крупных пакетах)\n"
        f"• Поверх витрины шлюзы добавляют свои % (СБП +{FEE_COINSO_PCT:g}%, CryptoBot +{FEE_CRYPTOBOT_PCT:g}%, GRAM +{GRAM_VOLATILITY_BUFFER_PCT:g}%)"
        f"</blockquote>\n\n"
        "<b>⭐ Лайв-пакеты Stars:</b>\n"
        f"<blockquote>" + "\n".join(pack_lines) + "</blockquote>\n\n"
        "<b>🧩 Примеры услуг по лайв-курсу:</b>\n"
        f"<blockquote>" + "\n".join(svc_lines) + "</blockquote>\n\n"
        "<i>Управление: <code>/margin 10</code> (мин. прибыль ₽), <code>/margin 10 8</code> (₽ и %), "
        "<code>/margin buffer 2.5</code>, <code>/margin cost 0.015</code>, <code>/margin on|off</code></i>"
    )


@rt.message(Command("rates"))
async def cmd_live_rates(message: Message):
    if not is_admin(message.from_user.id):
        return
    await refresh_market_rates(force=True)
    await message.answer(_format_live_rates_report(), parse_mode="HTML")


@rt.message(Command("margin"))
async def cmd_margin_config(message: Message, command: CommandObject = None):
    if not is_admin(message.from_user.id):
        return
    raw = (command.args or "").strip() if command else ""
    parts = raw.split()
    await refresh_market_rates()
    if not parts:
        await message.answer(_format_live_rates_report(), parse_mode="HTML")
        return

    cmd0 = parts[0].lower()
    if cmd0 in ("on", "1", "true", "вкл"):
        set_live_pricing_config(enabled=True)
        bot_db.set_setting("live_gram_pricing", "1")
    elif cmd0 in ("off", "0", "false", "выкл"):
        set_live_pricing_config(enabled=False)
        bot_db.set_setting("live_gram_pricing", "0")
    elif cmd0 == "buffer" and len(parts) >= 2:
        try:
            val = max(0.0, float(parts[1].replace(",", ".")))
            set_live_pricing_config(buffer_pct=val)
            bot_db.set_setting("live_buffer_pct", str(val))
        except ValueError:
            await message.answer("❌ Укажите число процентов, например: <code>/margin buffer 2.5</code>", parse_mode="HTML")
            return
    elif cmd0 == "cost" and len(parts) >= 2:
        try:
            val = max(0.001, float(parts[1].replace(",", ".")))
            set_live_pricing_config(star_cost_usd=val)
            bot_db.set_setting("star_cost_usd", str(val))
        except ValueError:
            await message.answer("❌ Укажите стоимость 1 звезды в USD, например: <code>/margin cost 0.015</code>", parse_mode="HTML")
            return
    else:
        try:
            min_rub = max(0.0, float(parts[0].replace(",", ".")))
            set_live_pricing_config(profit_min_rub=min_rub, enabled=True)
            bot_db.set_setting("live_profit_min_rub", str(min_rub))
            bot_db.set_setting("live_gram_pricing", "1")
            if len(parts) >= 2:
                pct = max(0.0, float(parts[1].replace(",", ".")))
                set_live_pricing_config(profit_pct=pct)
                bot_db.set_setting("live_profit_pct", str(pct))
        except ValueError:
            await message.answer(
                "❌ Формат: <code>/margin 10</code>, <code>/margin 10 8</code>, "
                "<code>/margin buffer 2.5</code>, <code>/margin cost 0.015</code> или <code>/margin on|off</code>",
                parse_mode="HTML",
            )
            return

    await message.answer("✅ <b>Настройки маржи обновлены!</b>\n\n" + _format_live_rates_report(), parse_mode="HTML")


_PRICE_SECTIONS = {
    "stars": ("⭐ Telegram Stars", "stars"),
    "premium": ("💎 Telegram Premium", "premium"),
    "vpn": ("🛡 VPN (Нидерланды)", "vpn"),
    "subs": ("🎬 Подписки", "subscription"),
    "esim": ("🌍 eSIM", "esim"),
}

_SECTION_ALIASES = {
    "stars": "stars", "star": "stars", "звезды": "stars", "звёзды": "stars", "звезда": "stars",
    "prem": "premium", "premium": "premium", "прем": "premium", "премиум": "premium",
    "vpn": "vpn", "впн": "vpn",
    "sub": "subs", "subs": "subs", "subscription": "subs", "subscriptions": "subs", "подписка": "subs", "подписки": "subs",
    "esim": "esim", "sim": "esim", "есим": "esim", "сим": "esim",
}

_ESIM_COUNTRY_ALIASES = {
    "turkey": "turkey", "tr": "turkey", "турция": "turkey",
    "china": "china", "cn": "china", "китай": "china",
    "thailand": "thailand", "th": "thailand", "тай": "thailand", "таиланд": "thailand",
    "georgia": "georgia", "ge": "georgia", "грузия": "georgia",
    "vietnam": "vietnam", "vn": "vietnam", "вьетнам": "vietnam",
    "europe": "europe", "eu": "europe", "европа": "europe",
    "global": "global", "gl": "global", "глобал": "global",
}


def _short_price_cmd_hint(prod_key: str, meta: dict) -> str:
    ptype = meta.get("type")
    if ptype == "stars":
        return f"stars {meta.get('quantity')}"
    if ptype == "premium":
        return f"prem {meta.get('months')}"
    if ptype == "vpn":
        return f"vpn {meta.get('months')}"
    if ptype == "subscription":
        svc = meta.get("service")
        return {"youtube": "yt", "spotify": "sp", "netflix": "nf"}.get(svc, prod_key)
    if ptype == "esim":
        country = meta.get("country", "")
        parts = prod_key.split("_")
        dur = next((p for p in parts if p.endswith("d") and p[:-1].isdigit()), "")
        return f"esim {country} {dur}".strip()
    return prod_key


def _section_products(sec_key: str) -> list[tuple[str, dict]]:
    _, target_type = _PRICE_SECTIONS[sec_key]
    return [(k, v) for k, v in PRICES.items() if v.get("type") == target_type]


def _prices_section_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⭐ Stars", callback_data="prices_sec_stars"),
                InlineKeyboardButton(text="💎 Premium", callback_data="prices_sec_premium"),
            ],
            [
                InlineKeyboardButton(text="🛡 VPN", callback_data="prices_sec_vpn"),
                InlineKeyboardButton(text="🎬 Подписки", callback_data="prices_sec_subs"),
                InlineKeyboardButton(text="🌍 eSIM", callback_data="prices_sec_esim"),
            ],
            [InlineKeyboardButton(text="🔄 Сбросить все ручные цены", callback_data="prices_reset_all")],
        ]
    )


def _format_prices_section_text(sec_key: str | None = None) -> str:
    overrides = get_price_overrides()
    if not sec_key or sec_key not in _PRICE_SECTIONS:
        lines = [
            "<b>💰 Управление ценами разделов и пакетов</b>\n",
            f"<blockquote>• Ручных правок активно: <b>{len(overrides)}</b>\n"
            "• <b>Цена пакета (₽):</b> <code>/price vpn 1 199</code>\n"
            "• <b>Цена в $:</b> <code>/price esim global 7d 7.5$</code>\n"
            "• <b>Подписки:</b> <code>/price yt 349</code>, <code>/price sp 450</code>, <code>/price nf 490</code>\n"
            "• <b>Весь раздел в %:</b> <code>/price vpn +10%</code> или <code>/price esim -5%</code>\n"
            "• <b>Сброс:</b> <code>/price reset vpn 1</code> | <code>/price reset vpn</code> | <code>/price reset all</code></blockquote>\n\n"
            "Выберите раздел ниже или введите <code>/prices &lt;раздел&gt;</code>:",
        ]
        return "\n".join(lines)

    title, _ = _PRICE_SECTIONS[sec_key]
    items = _section_products(sec_key)
    lines = [f"<b>{title} - текущие цены</b>\n"]
    block = []
    for k, meta in items:
        info = get_product_info(k, "ru") or dict(meta)
        mark = " 🔒[фикс]" if k in overrides else ""
        if info.get("crypto_only"):
            price_str = f"<b>${float(info.get('usdt') or 0):.2f}</b>"
        else:
            price_str = f"<b>{int(round(float(info.get('amount') or 0)))} ₽</b> (${float(info.get('usdt') or 0):.2f})"
        hint = _short_price_cmd_hint(k, meta)
        block.append(f"• {html.escape(info['title'])}: {price_str}{mark}\n  └ <code>/price {hint} НОВАЯ_ЦЕНА</code>")
    lines.append("<blockquote>" + "\n".join(block) + "</blockquote>")
    lines.append(f"\n<i>Весь раздел: <code>/price {sec_key} +10%</code> | Сброс: <code>/price reset {sec_key}</code></i>")
    return "\n".join(lines)


def _resolve_product_from_tokens(tokens: list[str]) -> tuple[str | None, list[str]]:
    if not tokens:
        return None, []
    t0 = tokens[0].strip().lower()
    if t0 in PRICES:
        return t0, tokens[1:]
    if t0 in ("yt", "youtube", "ютуб"):
        return "prod_sub_yt_1", tokens[1:]
    if t0 in ("sp", "spotify", "спотифай"):
        return "prod_sub_sp_1", tokens[1:]
    if t0 in ("nf", "netflix", "нетфликс"):
        return "prod_sub_nf_1", tokens[1:]

    m_compact = re.fullmatch(r"(stars|star|prem|premium|vpn)(\d+)", t0)
    if m_compact:
        pref, num = m_compact.group(1), m_compact.group(2)
        if pref.startswith("star") and f"prod_stars_{num}" in PRICES:
            return f"prod_stars_{num}", tokens[1:]
        if pref.startswith("prem") and f"prod_prem_{num}" in PRICES:
            return f"prod_prem_{num}", tokens[1:]
        if pref == "vpn" and f"prod_vpn_{num}" in PRICES:
            return f"prod_vpn_{num}", tokens[1:]

    sec = _SECTION_ALIASES.get(t0)
    if sec == "stars" and len(tokens) >= 2 and tokens[1].isdigit():
        k = f"prod_stars_{tokens[1]}"
        if k in PRICES:
            return k, tokens[2:]
    if sec == "premium" and len(tokens) >= 2 and tokens[1].isdigit():
        k = f"prod_prem_{tokens[1]}"
        if k in PRICES:
            return k, tokens[2:]
    if sec == "vpn" and len(tokens) >= 2 and tokens[1].isdigit():
        k = f"prod_vpn_{tokens[1]}"
        if k in PRICES:
            return k, tokens[2:]
    if sec == "subs" and len(tokens) >= 2:
        sub_tok = tokens[1].lower()
        if sub_tok in ("yt", "youtube", "ютуб"):
            return "prod_sub_yt_1", tokens[2:]
        if sub_tok in ("sp", "spotify", "спотифай"):
            return "prod_sub_sp_1", tokens[2:]
        if sub_tok in ("nf", "netflix", "нетфликс"):
            return "prod_sub_nf_1", tokens[2:]
    if sec == "esim" and len(tokens) >= 3:
        c_code = _ESIM_COUNTRY_ALIASES.get(tokens[1].lower())
        d_raw = tokens[2].lower().rstrip("дd")
        if c_code and d_raw.isdigit():
            dur_tag = f"_{d_raw}d_"
            for k, v in PRICES.items():
                if v.get("type") == "esim" and v.get("country") == c_code and dur_tag in k:
                    return k, tokens[3:]

    return None, tokens


@rt.message(Command("prices"))
async def cmd_prices_overview(message: Message, command: CommandObject = None):
    if not is_admin(message.from_user.id):
        return
    await refresh_market_rates()
    arg = ((command.args or "") if command else "").strip().lower()
    sec_key = _SECTION_ALIASES.get(arg) if arg else None
    await message.answer(
        _format_prices_section_text(sec_key),
        reply_markup=_prices_section_kb(),
        parse_mode="HTML",
    )


@rt.callback_query(F.data.startswith("prices_sec_"))
async def cb_prices_section(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Только для администратора.", show_alert=True)
        return
    sec_key = callback.data.replace("prices_sec_", "", 1)
    await refresh_market_rates()
    await safe_edit(callback, _format_prices_section_text(sec_key), _prices_section_kb())
    await callback.answer()


@rt.callback_query(F.data == "prices_reset_all")
async def cb_prices_reset_all(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Только для администратора.", show_alert=True)
        return
    clear_price_override(None)
    _save_price_overrides_to_db()
    await safe_edit(
        callback,
        "✅ <b>Все ручные цены сброшены!</b>\n\n" + _format_prices_section_text(None),
        _prices_section_kb(),
    )
    await callback.answer("Сброшено!")


@rt.message(Command("price"))
async def cmd_set_price(message: Message, command: CommandObject = None):
    if not is_admin(message.from_user.id):
        return
    await refresh_market_rates()
    raw = (command.args or "").strip() if command else ""
    parts = raw.split()
    if not parts:
        await message.answer(
            _format_prices_section_text(None),
            reply_markup=_prices_section_kb(),
            parse_mode="HTML",
        )
        return

    # 1) Сброс цен: /price reset <all|раздел|товар> или /price <товар|раздел> reset
    if parts[0].lower() in ("reset", "сброс") or parts[-1].lower() in ("reset", "сброс"):
        target_tokens = parts[1:] if parts[0].lower() in ("reset", "сброс") else parts[:-1]
        if not target_tokens or target_tokens[0].lower() in ("all", "всё", "все"):
            clear_price_override(None)
            _save_price_overrides_to_db()
            await message.answer("✅ <b>Все ручные цены сброшены к базовому каталогу и лайв-курсу.</b>", parse_mode="HTML")
            return
        sec_reset = _SECTION_ALIASES.get(target_tokens[0].lower()) if len(target_tokens) == 1 else None
        if sec_reset:
            for k, _ in _section_products(sec_reset):
                clear_price_override(k)
            _save_price_overrides_to_db()
            await message.answer(
                f"✅ <b>Цены раздела «{_PRICE_SECTIONS[sec_reset][0]}» сброшены к значениям по умолчанию.</b>",
                parse_mode="HTML",
            )
            return
        prod_k, _ = _resolve_product_from_tokens(target_tokens)
        if prod_k:
            clear_price_override(prod_k)
            _save_price_overrides_to_db()
            info = get_product_info(prod_k, "ru") or PRICES[prod_k]
            await message.answer(
                f"✅ <b>Цена сброшена:</b> {html.escape(info['title'])} "
                f"(теперь <b>{int(round(float(info.get('amount') or 0)))} ₽</b> / ${float(info.get('usdt') or 0):.2f})",
                parse_mode="HTML",
            )
            return
        await message.answer("❌ Не найден пакет или раздел для сброса. Посмотрите ключи через <code>/prices</code>.", parse_mode="HTML")
        return

    # 2) Массовое изменение раздела в %: /price [section] <раздел> <+10% | -5%>
    sec_tokens = parts[1:] if parts[0].lower() in ("section", "раздел") else parts
    sec_key = _SECTION_ALIASES.get(sec_tokens[0].lower()) if len(sec_tokens) >= 2 else None
    if sec_key and sec_tokens[1].endswith("%"):
        try:
            pct = float(sec_tokens[1].rstrip("%").replace(",", "."))
        except ValueError:
            await message.answer("❌ Укажите процент, например: <code>/price vpn +10%</code> или <code>/price esim -5%</code>", parse_mode="HTML")
            return
        factor = 1.0 + pct / 100.0
        if factor <= 0.05:
            await message.answer("❌ Слишком большая скидка (ниже -95%).")
            return
        updated_lines = []
        for k, meta in _section_products(sec_key):
            cur = get_product_info(k, "ru") or dict(meta)
            if cur.get("crypto_only"):
                new_usdt = round(max(0.1, float(cur.get("usdt") or 1.0) * factor), 2)
                set_price_override(k, usdt=new_usdt)
                updated_lines.append(f"• {html.escape(cur['title'])}: <b>${new_usdt:.2f}</b>")
            else:
                new_rub = max(1, int(round(float(cur.get("amount") or 10) * factor)))
                set_price_override(k, rub=new_rub)
                updated_lines.append(f"• {html.escape(cur['title'])}: <b>{new_rub} ₽</b>")
        _save_price_overrides_to_db()
        await message.answer(
            f"✅ <b>Цены раздела «{_PRICE_SECTIONS[sec_key][0]}» изменены на {pct:+g}%:</b>\n\n"
            "<blockquote>" + "\n".join(updated_lines[:20]) + "</blockquote>",
            parse_mode="HTML",
        )
        return

    # 3) Точечная цена конкретного пакета: /price <товар> <цена>
    prod_key, val_tokens = _resolve_product_from_tokens(parts)
    if not prod_key or not val_tokens:
        await message.answer(
            "❌ Не понял товар или цену.\n\n"
            "<b>Примеры:</b>\n"
            "• <code>/price stars 50 85</code>\n"
            "• <code>/price prem 3 1250</code>\n"
            "• <code>/price vpn 1 199</code>\n"
            "• <code>/price yt 349</code> | <code>/price sp 450</code> | <code>/price nf 490</code>\n"
            "• <code>/price esim turkey 7d 180</code>\n"
            "• <code>/price esim global 7d 7.5$</code>\n"
            "• <code>/price vpn +10%</code> (весь раздел)\n"
            "• <code>/prices</code> (посмотреть все ключи)",
            parse_mode="HTML",
        )
        return

    val_raw = val_tokens[0].strip().lower()
    is_usd = val_raw.endswith(("$", "usd", "usdt"))
    num_str = val_raw.rstrip("$usdtrubр ").replace(",", ".")
    try:
        num_val = float(num_str)
    except ValueError:
        await message.answer("❌ Укажите число, например: <code>199</code> или <code>7.5$</code>", parse_mode="HTML")
        return
    if num_val <= 0:
        await message.answer("❌ Цена должна быть больше 0.")
        return

    meta = PRICES[prod_key]
    if meta.get("crypto_only") or is_usd:
        set_price_override(prod_key, usdt=round(num_val, 2))
    else:
        set_price_override(prod_key, rub=int(round(num_val)))
    _save_price_overrides_to_db()

    updated = get_product_info(prod_key, "ru") or meta
    if updated.get("crypto_only"):
        p_txt = f"<b>${float(updated.get('usdt') or 0):.2f}</b>"
    else:
        p_txt = f"<b>{int(round(float(updated.get('amount') or 0)))} ₽</b> (${float(updated.get('usdt') or 0):.2f})"
    await message.answer(
        f"✅ <b>Цена обновлена!</b>\n\n"
        f"<blockquote>📦 <b>{html.escape(updated['title'])}</b>\n"
        f"💰 Новая цена: {p_txt}\n"
        f"🔄 Сброс: <code>/price reset {prod_key}</code></blockquote>",
        parse_mode="HTML",
    )


async def send_section(
    event: Message | CallbackQuery,
    banner_name: str,
    caption: str,
    reply_markup=None,
    lang: str | None = None,
):
    eff_lang = lang or _event_lang(event)
    banner = get_banner(banner_name, lang=eff_lang)
    if isinstance(event, CallbackQuery):
        msg = event.message
        chat_id = msg.chat.id if msg else event.from_user.id
        if banner:
            try:
                if msg:
                    await msg.delete()
            except Exception:
                pass
            try:
                await event.bot.send_photo(
                    chat_id=chat_id,
                    photo=banner,
                    caption=caption[:1024],
                    reply_markup=reply_markup,
                    parse_mode="HTML",
                )
                try:
                    await event.answer()
                except Exception:
                    pass
                return
            except Exception as e:
                logger.warning("send_photo error (%s): %s", banner_name, e)
        await safe_edit(event, caption, reply_markup)
        try:
            await event.answer()
        except Exception:
            pass
    else:
        if banner:
            try:
                await event.answer_photo(
                    photo=banner,
                    caption=caption[:1024],
                    reply_markup=reply_markup,
                    parse_mode="HTML",
                )
                return
            except Exception as e:
                logger.warning("answer_photo error (%s): %s", banner_name, e)
        await event.answer(caption, reply_markup=reply_markup, parse_mode="HTML")


def make_webapp_auth_params(user_id: int | None = None, username: str = "", lang: str | None = None) -> str:
    l = normalize_lang(lang or (bot_db.get_user_lang(int(user_id)) if user_id else ""), "ru")
    if not user_id:
        return f"&lang={l}"
    clean_un = (username or "").strip().lstrip("@")
    if not TOKEN:
        return f"&uid={int(user_id)}&un={urllib.parse.quote(clean_un)}&lang={l}"
    msg = f"gs:{int(user_id)}:{clean_un}".encode("utf-8")
    key = hashlib.sha256(f"GumStarsWebApp:{TOKEN}".encode("utf-8")).digest()
    sig = hmac.new(key, msg, hashlib.sha256).hexdigest()[:32]
    return f"&uid={int(user_id)}&un={urllib.parse.quote(clean_un)}&sig={sig}&lang={l}"


def _reply_webapp_btn(label: str, tab: str, user_id: int | None = None, username: str = "", lang: str = "ru") -> KeyboardButton:
    if WEBAPP_URL:
        auth_q = make_webapp_auth_params(user_id, username, lang)
        return KeyboardButton(text=label, web_app=WebAppInfo(url=f"{WEBAPP_URL}/webapp?tab={tab}&single=1{auth_q}"))
    return KeyboardButton(text=label)


def get_main_reply_keyboard(user_id: int | None = None, username: str = "", lang: str | None = None):
    l = lang or (get_effective_lang(user_id) if user_id else "ru")
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=btn_text(l, "stars")),
                _reply_webapp_btn(btn_text(l, "vpn"), "vpn", user_id, username, l),
            ],
            [
                _reply_webapp_btn(btn_text(l, "esim"), "esim", user_id, username, l),
                _reply_webapp_btn(btn_text(l, "subs"), "subs", user_id, username, l),
            ],
            [
                _reply_webapp_btn(btn_text(l, "sell"), "sell", user_id, username, l),
                KeyboardButton(text=btn_text(l, "orders")),
            ],
            [
                KeyboardButton(text=btn_text(l, "profile")),
                KeyboardButton(text=btn_text(l, "referrals")),
            ],
            [
                KeyboardButton(text=btn_text(l, "reviews")),
                KeyboardButton(text=btn_text(l, "support")),
            ],
        ],
        resize_keyboard=True,
        input_field_placeholder=t(l, "placeholder_menu"),
    )


def get_webapp_inline_button(section: str = "", user_id: int | None = None, username: str = "", lang: str | None = None) -> list[InlineKeyboardButton]:
    if not WEBAPP_URL or not section:
        return []
    l = lang or (get_effective_lang(user_id) if user_id else "ru")
    key_map = {
        "vpn": "btn_webapp_vpn",
        "esim": "btn_webapp_esim",
        "subs": "btn_webapp_subs",
        "sell": "btn_webapp_sell",
    }
    if section not in key_map:
        return []
    label = t(l, key_map[section])
    auth_q = make_webapp_auth_params(user_id, username, l)
    url = f"{WEBAPP_URL}/webapp?tab={section}&single=1{auth_q}"
    return [InlineKeyboardButton(text=label, web_app=WebAppInfo(url=url))]


def back_keyboard(lang: str = "ru"):
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")]]
    )


def get_other_inline_keyboard(lang: str = "ru"):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t(lang, "btn_oferta"), url=TERMS_URL)],
            [InlineKeyboardButton(text=t(lang, "btn_privacy"), url=PRIVACY_URL)],
            [InlineKeyboardButton(text=t(lang, "btn_refund"), url=REFUND_URL)],
            [InlineKeyboardButton(text=t(lang, "btn_support_dm"), url="https://t.me/bull9bull")],
            [InlineKeyboardButton(text=t(lang, "btn_contacts"), callback_data="show_contacts_only")],
            [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
        ]
    )


def _format_menu_caption(user_name: str, balance: int, ref_link: str | None = None, lang: str = "ru") -> str:
    header = t(lang, "menu_header", user_name=user_name)
    methods_active = ["CryptoBot", "TON/USDT/GRAM"]
    if is_coinso_configured() and lang not in ("en", "es"):
        methods_active.insert(0, t(lang, "payment_sbp"))
    if is_xrocket_configured():
        methods_active.append("xRocket")
    methods_str = ", ".join(methods_active)

    if ref_link:
        info_block = t(
            lang,
            "menu_info_ref",
            balance=balance,
            bonus=REFERRAL_BONUS,
            min_amt=REFERRAL_MIN_AMOUNT,
            ref_link=ref_link,
        )
    else:
        info_block = t(lang, "menu_info_plain", balance=balance, methods=methods_str)
    footer = t(lang, "menu_footer")
    return header + info_block + footer


# === АДМИН-УВЕДОМЛЕНИЯ И ПОМОЩНИКИ ===
async def notify_admin_order(
    bot_obj: Bot,
    order_type: str,
    product_title: str,
    buyer,
    amount_str: str,
    method: str,
    status: str,
    extra: str = "",
    order_id: str = "",
    buyer_id_override: int = 0,
    template_hint: str = "",
):
    buyer_id = getattr(buyer, "id", None) or buyer_id_override or "Неизвестен"
    buyer_label = (
        f"@{buyer.username}"
        if getattr(buyer, "username", None)
        else html.escape(getattr(buyer, "first_name", "Клиент") or "Клиент")
    )

    text = (
        f"🔔 <b>[ЗАКАЗ] {html.escape(order_type)}</b>\n\n"
        f"<blockquote>"
        f"📦 <b>Товар:</b> {html.escape(product_title)}\n"
        f"👤 <b>Покупатель:</b> {buyer_label} (ID: <code>{buyer_id}</code>)\n"
        f"💰 <b>Сумма:</b> <b>{html.escape(amount_str)}</b>\n"
        f"💳 <b>Оплата:</b> {html.escape(method)}\n"
        f"📊 <b>Статус:</b> {html.escape(status)}"
        f"</blockquote>"
    )
    if extra:
        text += f"\n\nℹ️ <i>{html.escape(extra)}</i>"
    if buyer_id and str(buyer_id).isdigit():
        text += (
            f"\n\n💬 Быстрый ответ (текст или фото QR): "
            f"<code>/reply {buyer_id} Ваш текст</code>"
        )

    rows = []
    if order_id and str(buyer_id).isdigit():
        if template_hint and template_hint in DELIVERY_TEMPLATES:
            rows.append([
                InlineKeyboardButton(
                    text=DELIVERY_TEMPLATES[template_hint]["btn"],
                    callback_data=f"admin_tpl_{template_hint}_{buyer_id}_{order_id}",
                )
            ])
        rows.append([
            InlineKeyboardButton(
                text="✉️ Ответить клиенту",
                callback_data=f"admin_reply_{buyer_id}_{order_id}",
            )
        ])
    if order_id:
        rows.append([
            InlineKeyboardButton(
                text="✅ Отметить выполненным",
                callback_data=f"admin_comp_{order_id}",
            )
        ])
    reply_markup = InlineKeyboardMarkup(inline_keyboard=rows) if rows else None

    for aid in list(set([ADMIN_ID] + ADMIN_IDS)):
        try:
            await bot_obj.send_message(
                chat_id=aid, text=text, reply_markup=reply_markup, parse_mode="HTML"
            )
        except Exception as e:
            logger.error("Notify admin %s error: %s", aid, e)


async def publish_to_reviews_channel(order_id, product_title, buyer, target_user, amount_rub):
    if not admin_bot:
        return
    now = datetime.now().strftime("%d.%m.%Y %H:%M")
    buyer_label = (
        f"@{buyer.username}"
        if getattr(buyer, "username", None)
        else html.escape(getattr(buyer, "first_name", None) or "Без имени")
    )
    text = (
        f"<b>📦 ЗАКАЗ #{html.escape(str(order_id))}</b>\n\n"
        f"<blockquote>"
        f"📊 <b>Статус:</b> ✅ Оформлен\n"
        f"👤 <b>Покупатель:</b> {buyer_label} (ID: <code>{getattr(buyer, 'id', '-')}</code>)\n"
        f"🛍 <b>Товар:</b> {html.escape(str(product_title))}\n"
        f"💰 <b>Сумма:</b> <b>{amount_rub}</b>\n"
        f"🎯 <b>Получатель:</b> <code>{html.escape(str(target_user))}</code>\n"
        f"📅 <b>Дата:</b> {now}"
        f"</blockquote>"
    )
    try:
        raw_ch = REVIEW_CHANNEL_ID.strip()
        ch = int(raw_ch) if raw_ch.startswith("-") or raw_ch.isdigit() else raw_ch
        await admin_bot.send_message(ch, text, parse_mode="HTML")
    except Exception as e:
        logger.warning("publish_to_reviews_channel error: %s", e)


# === АДМИН КОМАНДЫ ===
async def _send_admin_reply_payload(message: Message, target_uid: int, text_body: str = ""):
    buyer_lang = get_effective_lang(target_uid)
    vpn_prefixes = ("vless://", "vmess://", "trojan://", "ss://", "hy2://", "hysteria2://")
    is_vpn_key = bool(text_body and any(p in text_body for p in vpn_prefixes))
    caption_html = (
        t(buyer_lang, "buyer_msg_caption", body=html.escape(text_body))
        if text_body
        else t(buyer_lang, "buyer_delivery_caption")
    )
    if message.photo:
        await message.bot.send_photo(
            chat_id=target_uid,
            photo=message.photo[-1].file_id,
            caption=caption_html,
            parse_mode="HTML",
        )
    elif message.document:
        await message.bot.send_document(
            chat_id=target_uid,
            document=message.document.file_id,
            caption=caption_html,
            parse_mode="HTML",
        )
    elif message.reply_to_message and (message.reply_to_message.photo or message.reply_to_message.document):
        src = message.reply_to_message
        if src.photo:
            await message.bot.send_photo(
                chat_id=target_uid,
                photo=src.photo[-1].file_id,
                caption=caption_html,
                parse_mode="HTML",
            )
        else:
            await message.bot.send_document(
                chat_id=target_uid,
                document=src.document.file_id,
                caption=caption_html,
                parse_mode="HTML",
            )
    elif is_vpn_key:
        man_oid = f"MAN_{uuid.uuid4().hex[:8].upper()}"
        _store_vpn_order_key(man_oid, text_body)
        await message.bot.send_message(
            chat_id=target_uid,
            text=t(
                buyer_lang,
                "buyer_vpn_key_msg",
                vpn_key=html.escape(text_body),
                guide=get_delivery_template("vpn", buyer_lang)["text"],
            ),
            reply_markup=_vpn_os_picker_keyboard(man_oid, buyer_lang, include_back=True),
            disable_web_page_preview=True,
            parse_mode="HTML",
        )
    else:
        await message.bot.send_message(
            chat_id=target_uid,
            text=t(buyer_lang, "buyer_msg_caption", body=html.escape(text_body)),
            parse_mode="HTML",
        )


@rt.message(Command("reply"))
async def cmd_admin_reply(message: Message, command: CommandObject = None):
    """Отправка ответа или фото/QR покупателю: /reply @user Текст или фото с подписью /reply 123456"""
    if not is_admin(message.from_user.id):
        return

    raw_args = (command.args or "").strip() if command else ""
    has_media = bool(message.photo or message.document)
    reply_has_media = bool(message.reply_to_message and (message.reply_to_message.photo or message.reply_to_message.document))

    # 1) Если админ сделал Reply на уведомление бота (с ID покупателя)
    if message.reply_to_message:
        src_text = message.reply_to_message.text or message.reply_to_message.caption or ""
        m = re.search(r"ID:\s*(\d{5,15})", src_text)
        first_tok = raw_args.split()[0] if raw_args else ""
        if m and not first_tok.startswith("@") and not first_tok.isdigit():
            if raw_args or has_media:
                target_uid = int(m.group(1))
                try:
                    await _send_admin_reply_payload(message, target_uid, raw_args)
                    await message.answer(f"✅ Доставлено пользователю <code>{target_uid}</code>.", parse_mode="HTML")
                    return
                except Exception as e:
                    await message.answer(f"❌ Не удалось отправить: <code>{html.escape(str(e))}</code>", parse_mode="HTML")
                    return

    parts = raw_args.split(maxsplit=1) if raw_args else []
    target_raw = parts[0] if len(parts) >= 1 else ""
    body = parts[1].strip() if len(parts) >= 2 else ""

    if not target_raw or (not body and not has_media and not reply_has_media):
        await message.answer(
            "✉️ <b>Быстрый ответ или отправка фото/QR клиенту:</b>\n\n"
            "<blockquote>"
            "• Текст: <code>/reply &lt;ID | @username&gt; &lt;текст&gt;</code>\n"
            "• Фото / QR-код eSIM: прикрепите фото и в подписи укажите <code>/reply &lt;ID | @username&gt; [комментарий]</code>\n"
            "• Либо сделайте Reply на уведомление о заказе с текстом <code>/reply &lt;текст&gt;</code> или с фото <code>/reply</code>"
            "</blockquote>",
            parse_mode="HTML",
        )
        return

    target_uid = bot_db.resolve_user_id(target_raw)
    if not target_uid:
        await message.answer(
            f"❌ Пользователь <code>{html.escape(target_raw)}</code> не найден в базе. Укажите его числовой ID.",
            parse_mode="HTML",
        )
        return

    try:
        await _send_admin_reply_payload(message, target_uid, body)
        await message.answer(
            f"✅ <b>Отправлено пользователю <code>{target_uid}</code>!</b>",
            parse_mode="HTML",
        )
    except Exception as e:
        await message.answer(f"❌ Ошибка отправки: <code>{html.escape(str(e))}</code>", parse_mode="HTML")


@rt.message(Command("templates"))
async def cmd_admin_templates(message: Message):
    if not is_admin(message.from_user.id):
        return
    blocks = []
    for k, tpl in DELIVERY_TEMPLATES.items():
        blocks.append(f"<b>[{k}] {tpl['btn']}</b>\n{tpl['text']}")
    await message.answer("\n\n──────────\n\n".join(blocks), parse_mode="HTML")


@rt.message(Command("addvpn"))
async def cmd_admin_add_vpn(message: Message, command: CommandObject = None):
    """Загрузка ключей VPN в автовыдачу: /addvpn <1|3|6> <ключ1>\\n<ключ2>..."""
    if not is_admin(message.from_user.id):
        return
    raw_args = (command.args or "").strip() if command else ""
    parts = raw_args.split(maxsplit=1) if raw_args else []
    if len(parts) < 2 or parts[0] not in ("1", "3", "6"):
        stock = bot_db.get_vpn_stock_counts()
        await message.answer(
            "🛡 <b>Загрузка ключей VPN для автовыдачи</b>\n\n"
            "<blockquote>Формат: <code>/addvpn &lt;1|3|6&gt; vless://...</code>\n"
            "Можно вставить сразу несколько ключей с новой строки.</blockquote>\n\n"
            f"📦 <b>Текущий остаток:</b> 1 мес - <b>{stock[1]}</b> шт. | 3 мес - <b>{stock[3]}</b> шт. | 6 мес - <b>{stock[6]}</b> шт.",
            parse_mode="HTML",
        )
        return

    months = int(parts[0])
    keys = [line.strip() for line in parts[1].splitlines() if line.strip()]
    added = bot_db.add_vpn_keys(months, keys)
    stock = bot_db.get_vpn_stock_counts()
    await message.answer(
        f"✅ Загружено <b>{added}</b> ключ(ей) на тариф <b>{months} мес.</b>\n\n"
        f"📦 <b>Остаток на складе:</b>\n"
        f"• 1 мес: <b>{stock[1]}</b> шт.\n"
        f"• 3 мес: <b>{stock[3]}</b> шт.\n"
        f"• 6 мес: <b>{stock[6]}</b> шт.",
        parse_mode="HTML",
    )


@rt.message(Command("vpnstock"))
async def cmd_admin_vpn_stock(message: Message):
    if not is_admin(message.from_user.id):
        return
    stock = bot_db.get_vpn_stock_counts()
    await message.answer(
        "📦 <b>Склад ключей VPN (автовыдача):</b>\n\n"
        f"<blockquote>• 1 месяц: <b>{stock[1]}</b> шт.\n"
        f"• 3 месяца: <b>{stock[3]}</b> шт.\n"
        f"• 6 месяцев: <b>{stock[6]}</b> шт.</blockquote>\n\n"
        "Добавить ключи: <code>/addvpn 1 vless://...</code>",
        parse_mode="HTML",
    )


@rt.message(Command("testmode"))
async def cmd_admin_testmode(message: Message, command: CommandObject = None):
    """Переключение тестовых цен (0.01 USDT / мин. СБП) без перезапуска бота."""
    if not is_admin(message.from_user.id):
        return
    arg = ((command.args if command else "") or "").strip().lower()
    if arg in ("on", "1", "вкл", "да"):
        active = set_runtime_test_mode(True)
    elif arg in ("off", "0", "выкл", "нет"):
        active = set_runtime_test_mode(False)
    else:
        active = set_runtime_test_mode(not is_test_prices_active())

    state_txt = "🧪 <b>ВКЛЮЧЕН</b> (везде 0.01 USDT / 1 ⭐ тест, без списания Gramix)" if active else "🚀 <b>ВЫКЛЮЧЕН</b> (боевые цены)"
    await message.answer(
        f"⚙️ <b>Тестовый режим цен:</b> {state_txt}\n\n"
        f"• Команды: <code>/testmode on</code>, <code>/testmode off</code>\n"
        f"• Быстрая проверка экрана после оплаты: <code>/testpay</code>",
        parse_mode="HTML",
    )


@rt.message(Command("testpay"))
async def cmd_admin_testpay(message: Message):
    """Показывает админу точный сценарий после оплаты для любого типа товара (без траты денег)."""
    if not is_admin(message.from_user.id):
        return
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⭐ 1 звезда (тест автовыдачи)", callback_data="testpay_stars1")],
            [InlineKeyboardButton(text="💎 Premium 3 мес (полуавтомат, СБП до 24ч)", callback_data="testpay_prem3")],
            [InlineKeyboardButton(text="🛡 VPN 1 мес (автовыдача ключа + гайд)", callback_data="testpay_vpn1")],
            [InlineKeyboardButton(text="🌍 eSIM Турция (ручная выдача + QR /reply)", callback_data="testpay_esim1")],
            [InlineKeyboardButton(text="▶️ Подписка YouTube (ручная выдача)", callback_data="testpay_yt1")],
        ]
    )
    mode_label = "🧪 Тест-цены ВКЛ" if is_test_prices_active() else "🚀 Боевые цены"
    await message.answer(
        f"<b>🧪 Тест экрана после оплаты ({mode_label})</b>\n\n"
        "<blockquote>Нажмите любую кнопку ниже - бот симулирует успешную оплату и пришлёт вам оба сообщения как в бою: "
        "уведомление покупателю и карточку администратора (без списания баланса и без публикации в канал отзывов).</blockquote>",
        reply_markup=kb,
        parse_mode="HTML",
    )


@rt.callback_query(F.data.startswith("testpay_"))
async def admin_testpay_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Только для администратора.", show_alert=True)
        return
    kind = callback.data.replace("testpay_", "", 1)
    sample_map = {
        "stars1": ("prod_stars_50", "1 Telegram Star [ТЕСТ · автовыдача]", 1, "stars", ""),
        "prem3": ("prod_prem_3", "Telegram Premium 3 мес [ТЕСТ]", 0, "premium", ""),
        "vpn1": ("prod_vpn_1", None, 0, "vpn", ""),
        "esim1": ("prod_esim_turkey_7d_1gb", None, 0, "esim", ""),
        "yt1": ("prod_sub_yt_1", None, 0, "subscription", "@test_buyer (индивидуальная ссылка)"),
    }
    if kind not in sample_map:
        await callback.answer("❌ Неизвестный тест", show_alert=True)
        return
    prod_key, title_ovr, qty_ovr, _, details = sample_map[kind]
    pinfo = dict(PRICES.get(prod_key) or {"title": prod_key, "type": "other", "amount": 0, "usdt": 0.01})
    pinfo["is_test_price"] = True
    pinfo["usdt"] = 0.01
    if title_ovr:
        pinfo["title"] = title_ovr
    if qty_ovr:
        pinfo["quantity"] = qty_ovr

    order_id = f"TEST_{uuid.uuid4().hex[:8].upper()}"
    target_user = f"@{callback.from_user.username}" if callback.from_user.username else str(callback.from_user.id)
    PENDING_ORDERS[order_id] = {
        "order_id": order_id,
        "prod_key": prod_key,
        "target_user": target_user,
        "details": details,
        "user_id": callback.from_user.id,
        "username": callback.from_user.username or "",
        "product_override": pinfo,
        "created_at": time.time(),
        "processed": False,
    }
    bot_db.save_order_meta(
        order_id=order_id,
        user_id=callback.from_user.id,
        username=callback.from_user.username or "",
        prod_key=prod_key,
        target_user=target_user,
        rub_price=1,
        payment_provider="🧪 Тест-оплата",
        details=details,
    )
    bot_db.add_transaction(
        order_id=order_id,
        user_id=callback.from_user.id,
        amount=0.01,
        provider="🧪 Тест-оплата",
        status="in_progress",
    )
    await callback.answer("🧪 Запускаем тест после оплаты...")
    await process_successful_gateway_payment(
        callback.bot,
        order_id,
        "🧪 Тест-оплата (0.01 USDT)",
        callback.from_user,
        simulate_test=True,
    )


@rt.callback_query(F.data.startswith("test_sim_pay_"))
async def admin_test_sim_order_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Только для администратора.", show_alert=True)
        return
    order_id = callback.data.replace("test_sim_pay_", "", 1)
    if bot_db.get_transaction_status(order_id) == "completed":
        await callback.answer("✅ Заказ уже подтверждён!", show_alert=True)
        return
    await callback.answer("🧪 Симулируем подтверждение оплаты...")
    await process_successful_gateway_payment(
        callback.bot,
        order_id,
        "🧪 Тест-оплата (админ)",
        callback.from_user,
        simulate_test=True,
    )


@rt.callback_query(F.data.startswith("admin_tpl_"))
async def admin_send_template_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Только для администратора.", show_alert=True)
        return
    # format: admin_tpl_<tplKey>_<buyerId>_<orderId>
    rest = callback.data.replace("admin_tpl_", "", 1)
    parts = rest.split("_", 2)
    if len(parts) < 3:
        await callback.answer("❌ Ошибка параметров.", show_alert=True)
        return
    tpl_key, buyer_id_str, ord_id = parts[0], parts[1], parts[2]
    if tpl_key not in DELIVERY_TEMPLATES or not buyer_id_str.isdigit():
        await callback.answer("❌ Шаблон или получатель не найден.", show_alert=True)
        return
    buyer_lang = get_effective_lang(int(buyer_id_str))
    tpl = get_delivery_template(tpl_key, buyer_lang)
    try:
        await callback.bot.send_message(
            chat_id=int(buyer_id_str),
            text=tpl["text"],
            parse_mode="HTML",
        )
        await callback.answer(f"✅ Шаблон [{tpl_key}] отправлен клиенту! Заказ #{ord_id}", show_alert=True)
    except Exception as e:
        await callback.answer(f"❌ Ошибка: {e}", show_alert=True)


@rt.callback_query(F.data.startswith("admin_reply_"))
async def admin_reply_button_callback(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Только для администратора.", show_alert=True)
        return
    rest = callback.data.replace("admin_reply_", "", 1)
    parts = rest.split("_", 1)
    if not parts[0].isdigit():
        await callback.answer("❌ Неверный ID покупателя.", show_alert=True)
        return
    buyer_id = int(parts[0])
    ord_id = parts[1] if len(parts) > 1 else ""
    await state.set_state(AdminReplyState.waiting_for_text)
    await state.update_data(reply_buyer_id=buyer_id, reply_order_id=ord_id)
    await callback.message.answer(
        f"✍️ Введите текст для покупателя <code>{buyer_id}</code> (заказ <code>#{html.escape(ord_id)}</code>).\n"
        f"Сюда можно сразу вставить ключ <code>vless://...</code>, код eSIM или данные аккаунта:",
        parse_mode="HTML",
    )
    await callback.answer()


@rt.message(AdminReplyState.waiting_for_text)
async def admin_reply_state_submit(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    buyer_id = data.get("reply_buyer_id")
    ord_id = data.get("reply_order_id", "")
    await state.clear()

    text_val = (message.text or message.caption or "").strip()
    if not buyer_id:
        return
    try:
        if message.photo or message.document:
            await message.copy_to(chat_id=int(buyer_id))
        else:
            buyer_lang = get_effective_lang(int(buyer_id))
            vpn_prefixes = ("vless://", "vmess://", "trojan://", "ss://", "hy2://", "hysteria2://")
            is_vpn_key = bool(text_val and any(p in text_val for p in vpn_prefixes))
            key_oid = str(ord_id or f"MAN_{uuid.uuid4().hex[:8].upper()}")
            if is_vpn_key:
                _store_vpn_order_key(key_oid, text_val)
            await message.bot.send_message(
                chat_id=int(buyer_id),
                text=(
                    t(
                        buyer_lang,
                        "buyer_order_vpn_key_msg",
                        order_id=html.escape(str(ord_id)),
                        vpn_key=html.escape(text_val),
                        guide=get_delivery_template("vpn", buyer_lang)["text"],
                    )
                    if is_vpn_key
                    else t(
                        buyer_lang,
                        "buyer_order_msg",
                        order_id=html.escape(str(ord_id)),
                        body=html.escape(text_val),
                    )
                ),
                reply_markup=_vpn_os_picker_keyboard(key_oid, buyer_lang, include_back=True) if is_vpn_key else None,
                disable_web_page_preview=is_vpn_key,
                parse_mode="HTML",
            )
        if ord_id:
            bot_db.complete_order(str(ord_id))
        await message.answer(
            f"✅ <b>Ответ отправлен клиенту <code>{buyer_id}</code>, заказ <code>#{html.escape(str(ord_id))}</code> отмечен выполненным!</b>",
            parse_mode="HTML",
        )
    except Exception as e:
        await message.answer(f"❌ Не удалось отправить: <code>{html.escape(str(e))}</code>", parse_mode="HTML")


@rt.message(Command("broadcast"))
@rt.message(Command("send_all"))
async def cmd_broadcast(message: Message, command: CommandObject = None):
    if not is_admin(message.from_user.id):
        return
    text_to_send = (command.args or "").strip() if command else ""
    reply_msg = message.reply_to_message
    if not text_to_send and not reply_msg:
        await message.answer(
            "📢 <code>/broadcast Текст рассылки</code> (или Reply на пост/фото)",
            parse_mode="HTML",
        )
        return

    all_users = bot_db.get_all_user_ids()
    if not all_users:
        await message.answer("❌ В базе нет пользователей.")
        return

    status_msg = await message.answer(f"⏳ Рассылка для {len(all_users)} чел...")
    success_count = 0
    blocked_count = 0
    for uid in all_users:
        try:
            if reply_msg:
                await reply_msg.copy_to(chat_id=uid)
            else:
                await message.bot.send_message(chat_id=uid, text=text_to_send, parse_mode="HTML")
            success_count += 1
            await asyncio.sleep(0.04)
        except Exception:
            blocked_count += 1
    await status_msg.edit_text(
        f"✅ Рассылка завершена! Доставлено: <b>{success_count}</b>, заблокировали: <b>{blocked_count}</b>.",
        parse_mode="HTML",
    )


@rt.message(Command("setbalance"))
@rt.message(Command("set_balance"))
async def cmd_set_balance(message: Message, command: CommandObject = None):
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    args = (command.args or "").strip().split() if command else []
    if not args:
        await message.answer(
            f"Формат: <code>/setbalance &lt;ID&gt; &lt;звёзды&gt;</code>\nВаш баланс: <b>{get_balance(user_id)}</b> ⭐",
            parse_mode="HTML",
        )
        return
    try:
        if len(args) == 1:
            target_id, amount = user_id, int(args[0])
        else:
            target_id, amount = int(args[0]), int(args[1])
    except ValueError:
        await message.answer("❌ Неверный формат чисел.")
        return
    bot_db.update_balance(target_id, amount)
    await message.answer(f"✅ Баланс <code>{target_id}</code>: <b>{amount} ⭐</b>", parse_mode="HTML")


@rt.message(Command("debug_db"))
async def debug_db_command(message: Message):
    if not is_admin(message.from_user.id):
        return
    rows = bot_db._run(
        "SELECT order_id, user_id, amount, provider, status FROM transactions ORDER BY id DESC LIMIT 5;",
        fetch="all",
    )
    lines = [
        f"<b>🔍 БД:</b> {'PostgreSQL' if bot_db.is_postgres else 'SQLite'}",
        f"• Последние заказы ({len(rows or [])}):",
    ]
    for r in rows or []:
        lines.append(f"  └ <code>{html.escape(str(r))}</code>")
    await message.answer("\n".join(lines), parse_mode="HTML")


@rt.message(Command("complete"))
@rt.message(Command("done"))
async def cmd_complete_order(message: Message, command: CommandObject = None):
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    args = (command.args or "").strip() if command else ""
    if not args:
        await message.answer("Укажите ID заказа: <code>/complete &lt;order_id&gt;</code>", parse_mode="HTML")
        return
    target_ord_id = args.split()[0]
    buyer_id = bot_db.complete_order(target_ord_id)
    await message.answer(f"✅ Заказ <code>{html.escape(target_ord_id)}</code> переведён в «Выполненные»!", parse_mode="HTML")
    if buyer_id:
        try:
            buyer_lang = get_effective_lang(int(buyer_id))
            await message.bot.send_message(
                chat_id=buyer_id,
                text=t(buyer_lang, "buyer_order_completed", order_id=html.escape(target_ord_id)),
                parse_mode="HTML",
            )
        except Exception:
            pass


@rt.callback_query(F.data.startswith("admin_comp_"))
async def admin_complete_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Только для администратора.", show_alert=True)
        return
    ord_id = callback.data.replace("admin_comp_", "", 1)
    buyer_id = bot_db.complete_order(ord_id)
    try:
        await callback.answer("✅ Заказ отмечен выполненным!", show_alert=True)
    except Exception:
        pass
    try:
        base_text = html.escape(callback.message.text or "")
        await safe_edit(callback, base_text + f"\n\n<b>✅ ЗАКАЗ #{html.escape(ord_id)} ВЫПОЛНЕН!</b>", None)
    except Exception:
        pass
    if buyer_id:
        try:
            buyer_lang = get_effective_lang(int(buyer_id))
            await callback.bot.send_message(
                chat_id=buyer_id,
                text=t(buyer_lang, "buyer_order_completed_short", order_id=html.escape(ord_id)),
                parse_mode="HTML",
            )
        except Exception:
            pass


@rt.callback_query(F.data.startswith("admin_sell_paid_"))
async def admin_sell_paid_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Только для администратора.", show_alert=True)
        return
    req_id = callback.data.replace("admin_sell_paid_", "", 1)
    req = bot_db.get_sell_request(req_id)
    bot_db.mark_sell_payout_completed(req_id)
    bot_db.complete_order(req_id)

    try:
        await callback.answer("✅ Выплата подтверждена!", show_alert=True)
    except Exception:
        pass
    try:
        base_text = html.escape(callback.message.text or "")
        await safe_edit(callback, base_text + f"\n\n<b>💸 ВЫПЛАТА #{html.escape(req_id)} ОТПРАВЛЕНА!</b>", None)
    except Exception:
        pass
    if req and req.get("user_id"):
        try:
            buyer_lang = get_effective_lang(int(req["user_id"]))
            if req.get("payout_method") == "sbp":
                card_disp = req.get("card_number") or "—"
                phone_disp = req.get("phone") or "—"
                msg_text = t(
                    buyer_lang,
                    "buyer_sell_paid_sbp",
                    req_id=html.escape(req_id),
                    stars=req["stars_amount"],
                    rub=req.get("payout_rub") or round(req["stars_amount"] * SELL_STARS_RATE_RUB, 2),
                    bank=html.escape(req.get("bank_name") or "—"),
                    card=html.escape(card_disp),
                    phone=html.escape(phone_disp),
                )
            else:
                msg_text = t(
                    buyer_lang,
                    "buyer_sell_paid",
                    req_id=html.escape(req_id),
                    stars=req["stars_amount"],
                    usdt=req["payout_usdt"],
                    wallet=html.escape(req["ton_wallet"]),
                )
            await callback.bot.send_message(
                chat_id=req["user_id"],
                text=msg_text,
                parse_mode="HTML",
            )
        except Exception:
            pass


@rt.message(Command("refund_stars"))
async def cmd_refund_stars(message: Message, command: CommandObject = None):
    user_id = message.from_user.id
    if not is_admin(user_id):
        return
    raw_args = ((command.args or "") if command else "").strip().split()
    if not raw_args:
        await message.answer(
            "↩️ <code>/refund_stars &lt;user_id&gt; [charge_id]</code>",
            parse_mode="HTML",
        )
        return
    try:
        target_id = int(raw_args[0])
    except ValueError:
        await message.answer("❌ Неверный user_id.")
        return

    explicit_charge_id = raw_args[1] if len(raw_args) > 1 else None
    status_msg = await message.answer(f"🔍 Возврат звёзд <code>{target_id}</code>...", parse_mode="HTML")
    try:
        if explicit_charge_id:
            await message.bot.refund_star_payment(
                user_id=target_id, telegram_payment_charge_id=explicit_charge_id
            )
            await status_msg.edit_text(f"✅ Звёзды возвращены пользователю <code>{target_id}</code>!", parse_mode="HTML")
            return
        star_txs = await message.bot.get_star_transactions()
        for tx in getattr(star_txs, "transactions", []) or []:
            src = getattr(getattr(tx, "source", None), "user", None)
            if getattr(src, "id", None) == target_id:
                await message.bot.refund_star_payment(user_id=target_id, telegram_payment_charge_id=tx.id)
                await status_msg.edit_text(f"✅ Возвращено <b>{tx.amount} ⭐</b> пользователю <code>{target_id}</code>.", parse_mode="HTML")
                return
        await status_msg.edit_text(f"⚠️ Транзакция от <code>{target_id}</code> не найдена.", parse_mode="HTML")
    except Exception as e:
        await status_msg.edit_text(f"❌ Ошибка возврата: <code>{html.escape(str(e))}</code>", parse_mode="HTML")


# === СТАРТ, ВЫБОР ЯЗЫКА, ПОДПИСКА И НАВИГАЦИЯ ===
@rt.message(Command("lang"))
@rt.message(Command("language"))
async def cmd_lang(message: Message):
    await send_language_picker(message, _event_lang(message))


@rt.callback_query(F.data == "open_lang_menu")
async def open_lang_menu_callback(callback: CallbackQuery):
    await send_language_picker(callback, _event_lang(callback))


@rt.callback_query(F.data.startswith("set_lang_"))
async def set_lang_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    username = callback.from_user.username or ""
    lang = normalize_lang(callback.data.replace("set_lang_", "", 1), "ru")
    bot_db.add_user(user_id, username=username)
    bot_db.set_user_lang(user_id, lang)
    try:
        await callback.answer(t(lang, "lang_updated_alert"))
    except Exception:
        pass

    is_sub, ch_id, ch_url = await check_user_subscribed(callback.bot, user_id)
    if not is_sub:
        await send_subscribe_gate(callback, lang, ch_id, ch_url)
        return

    user_name = html.escape(callback.from_user.first_name or t(lang, "friend_default"))
    balance = get_balance(user_id)
    bot_username = (await callback.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
    text = _format_menu_caption(user_name, balance, ref_link, lang=lang)
    try:
        await callback.message.delete()
    except Exception:
        pass
    await send_section(
        callback,
        "menu",
        text,
        get_main_reply_keyboard(user_id, username, lang=lang),
        lang=lang,
    )


@rt.callback_query(F.data == "check_sub")
async def check_sub_callback(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    username = callback.from_user.username or ""
    lang = _event_lang(callback)
    is_sub, _, _ = await check_user_subscribed(callback.bot, user_id)
    if not is_sub:
        await callback.answer(t(lang, "sub_not_found_alert"), show_alert=True)
        return
    await state.clear()
    try:
        await callback.answer(t(lang, "sub_confirmed_alert"))
    except Exception:
        pass

    user_name = html.escape(callback.from_user.first_name or t(lang, "friend_default"))
    balance = get_balance(user_id)
    bot_username = (await callback.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
    text = _format_menu_caption(user_name, balance, ref_link, lang=lang)
    try:
        await callback.message.delete()
    except Exception:
        pass
    await send_section(
        callback,
        "menu",
        text,
        get_main_reply_keyboard(user_id, username, lang=lang),
        lang=lang,
    )


@rt.message(Command("start"))
async def start_handler(message: Message, state: FSMContext, command: CommandObject = None):
    await state.clear()
    user_id = message.from_user.id
    username = message.from_user.username or ""
    try:
        bot_db.cancel_pending_orders(user_id=user_id)
    except Exception:
        pass

    referrer_id = None
    args = command.args if command else None
    if args and args.startswith("ref_"):
        try:
            parsed_id = int(args[4:])
            if parsed_id != user_id:
                referrer_id = parsed_id
        except ValueError:
            pass

    is_new = not bot_db.get_user(user_id)
    if is_new:
        if referrer_id:
            bot_db.add_user(referrer_id)
            bot_db.add_user(user_id, referrer_id, username=username)
            try:
                ref_lang = get_effective_lang(referrer_id)
                ref_friend_name = html.escape(message.from_user.first_name or t(ref_lang, "friend_default"))
                await message.bot.send_message(
                    referrer_id,
                    t(ref_lang, "new_ref_notify", user_name=ref_friend_name),
                    parse_mode="HTML",
                )
            except Exception:
                pass
        else:
            bot_db.add_user(user_id, username=username)
    elif username:
        bot_db.update_username(user_id, username)

    saved_lang = bot_db.get_user_lang(user_id)
    if saved_lang not in SUPPORTED_LANGS:
        detected = normalize_lang(getattr(message.from_user, "language_code", "") or "", "ru")
        await send_language_picker(message, detected)
        return

    is_sub, ch_id, ch_url = await check_user_subscribed(message.bot, user_id)
    if not is_sub:
        await send_subscribe_gate(message, saved_lang, ch_id, ch_url)
        return

    user_name = html.escape(message.from_user.first_name or t(saved_lang, "friend_default"))
    balance = get_balance(user_id)
    bot_username = (await message.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
    text = _format_menu_caption(user_name, balance, ref_link, lang=saved_lang)

    await send_section(
        message,
        "menu",
        text,
        get_main_reply_keyboard(user_id, username, lang=saved_lang),
        lang=saved_lang,
    )


@rt.callback_query(F.data == "back_to_menu")
@rt.callback_query(F.data == "cancel_current_order")
@rt.callback_query(F.data.startswith("cancel_order_"))
async def back_to_menu_callback(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    lang = _event_lang(callback)
    target_ord = (
        callback.data.replace("cancel_order_", "", 1)
        if callback.data.startswith("cancel_order_")
        else None
    )
    try:
        if target_ord and target_ord != "cancel_current_order":
            bot_db.cancel_order(target_ord)
        bot_db.cancel_pending_orders(user_id=user_id)
    except Exception:
        pass
    await state.clear()

    if callback.data.startswith("cancel_order_") or callback.data == "cancel_current_order":
        try:
            await callback.answer(t(lang, "order_cancelled_alert"), show_alert=True)
        except Exception:
            pass
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=t(lang, "btn_my_orders"), callback_data="my_orders")],
                [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
            ]
        )
        await safe_edit(callback, t(lang, "order_cancelled_msg"), kb)
        return

    user_name = html.escape(callback.from_user.first_name or t(lang, "friend_default"))
    text = _format_menu_caption(user_name, get_balance(user_id), lang=lang)
    try:
        await callback.message.delete()
    except Exception:
        pass
    await send_section(
        callback,
        "menu",
        text,
        get_main_reply_keyboard(user_id, callback.from_user.username or "", lang=lang),
        lang=lang,
    )


@rt.message(F.text.in_(ALL_BTN_TEXTS["menu"]))
async def text_main_menu(message: Message, state: FSMContext):
    user_id = message.from_user.id
    lang = _event_lang(message)
    if message.from_user.username:
        bot_db.update_username(user_id, message.from_user.username)
    try:
        bot_db.cancel_pending_orders(user_id=user_id)
    except Exception:
        pass
    await state.clear()
    user_name = html.escape(message.from_user.first_name or t(lang, "friend_default"))
    text = _format_menu_caption(user_name, get_balance(user_id), lang=lang)
    await send_section(
        message,
        "menu",
        text,
        get_main_reply_keyboard(user_id, message.from_user.username or "", lang=lang),
        lang=lang,
    )


# === 1. ЗВЁЗДЫ И TELEGRAM PREMIUM ===
@rt.message(F.text.in_(ALL_BTN_TEXTS["stars"]))
async def text_stars(message: Message, state: FSMContext):
    await state.clear()
    lang = _event_lang(message)
    rows = [
        [InlineKeyboardButton(text=t(lang, "btn_buy_stars"), callback_data="cat_stars")],
        [InlineKeyboardButton(text=t(lang, "btn_buy_premium"), callback_data="cat_premium")],
        [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
    ]
    await send_section(
        message,
        "stars",
        t(lang, "stars_section_text"),
        InlineKeyboardMarkup(inline_keyboard=rows),
        lang=lang,
    )


@rt.callback_query(F.data == "menu_stars")
async def menu_stars_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    lang = _event_lang(callback)
    rows = [
        [InlineKeyboardButton(text=t(lang, "btn_buy_stars"), callback_data="cat_stars")],
        [InlineKeyboardButton(text=t(lang, "btn_buy_premium"), callback_data="cat_premium")],
        [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
    ]
    await safe_edit(
        callback,
        t(lang, "stars_menu_edit"),
        InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await callback.answer()


@rt.callback_query(F.data.in_({"cat_stars", "cat_premium"}))
async def process_category(callback: CallbackQuery, state: FSMContext):
    lang = _event_lang(callback)
    category = "stars" if callback.data == "cat_stars" else "premium"
    await state.update_data(category=category)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t(lang, "btn_rec_self"), callback_data="recipient_self")],
            [InlineKeyboardButton(text=t(lang, "btn_rec_friend"), callback_data="recipient_friend")],
            [InlineKeyboardButton(text=t(lang, "btn_back"), callback_data="menu_stars")],
        ]
    )
    await safe_edit(callback, t(lang, "ask_recipient"), kb)
    await state.set_state(BuySteps.choosing_recipient)
    await callback.answer()


@rt.callback_query(BuySteps.choosing_recipient, F.data == "recipient_self")
async def recipient_self(callback: CallbackQuery, state: FSMContext):
    raw_target = callback.from_user.username or str(callback.from_user.id)
    user_target = f"@{raw_target.lower()}" if not raw_target.isdigit() else raw_target
    await state.update_data(target_user=user_target, details="")
    await show_stars_or_premium_products(callback, state)
    await callback.answer()


@rt.callback_query(BuySteps.choosing_recipient, F.data == "recipient_friend")
async def recipient_friend(callback: CallbackQuery, state: FSMContext):
    lang = _event_lang(callback)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "btn_back"), callback_data="menu_stars")]])
    await safe_edit(callback, t(lang, "ask_friend_username"), kb)
    await state.set_state(BuySteps.entering_username)
    await callback.answer()


@rt.message(BuySteps.entering_username)
async def process_username_input(message: Message, state: FSMContext):
    lang = _event_lang(message)
    clean_username = (message.text or "").strip().lstrip("@").lower()
    if len(clean_username) < 4 or not re.fullmatch(r"[a-z0-9_]{4,32}", clean_username):
        await message.answer(t(lang, "invalid_username"))
        return
    await state.update_data(target_user=f"@{clean_username}", details="")
    await show_stars_or_premium_products(message, state)


async def show_stars_or_premium_products(event: Message | CallbackQuery, state: FSMContext):
    lang = _event_lang(event)
    data = await state.get_data()
    category = data.get("category")
    await refresh_market_rates()
    if category == "stars":
        star_rows = []
        for qty in (50, 100, 150, 250, 500, 1000, 2500):
            pk = f"prod_stars_{qty}"
            pinfo = get_product_info(pk, lang=lang) or {}
            rub_val = int(round(float(pinfo.get("amount") or 0)))
            usdt_val = float(pinfo.get("usdt") or 0)
            gram_val = _fmt_gram(float(pinfo.get("gram_est") or 0))
            star_rows.append([
                InlineKeyboardButton(
                    text=t(lang, "stars_pack_btn", qty=qty, rub=rub_val, usdt=usdt_val, gram=gram_val),
                    callback_data=pk,
                )
            ])
        star_rows.append([InlineKeyboardButton(text=t(lang, "btn_back"), callback_data="menu_stars")])
        kb = InlineKeyboardMarkup(inline_keyboard=star_rows)
        text = t(lang, "stars_pack_title")
    else:
        prem_rows = []
        for months in (3, 6, 12):
            pk = f"prod_prem_{months}"
            pinfo = get_product_info(pk, lang=lang) or {}
            rub_val = int(round(float(pinfo.get("amount") or 0)))
            usdt_val = float(pinfo.get("usdt") or 0)
            gram_val = _fmt_gram(float(pinfo.get("gram_est") or 0))
            prem_rows.append([
                InlineKeyboardButton(
                    text=t(lang, "prem_pack_btn", months=months, rub=rub_val, usdt=usdt_val, gram=gram_val),
                    callback_data=pk,
                )
            ])
        prem_rows.append([InlineKeyboardButton(text=t(lang, "btn_back"), callback_data="menu_stars")])
        kb = InlineKeyboardMarkup(inline_keyboard=prem_rows)
        text = t(lang, "prem_pack_title")
    await state.set_state(BuySteps.choosing_product)
    if isinstance(event, CallbackQuery):
        await safe_edit(event, text, kb)
    else:
        await event.answer(text, reply_markup=kb, parse_mode="HTML")


# === 2. VPN (VLESS Reality · Нидерланды, Амстердам) ===
@rt.message(F.text.in_(ALL_BTN_TEXTS["vpn"]))
async def text_vpn(message: Message, state: FSMContext):
    await state.clear()
    lang = _event_lang(message)
    await refresh_market_rates()
    rows = []
    for btn_key, pk in (("vpn_1m", "prod_vpn_1"), ("vpn_3m", "prod_vpn_3"), ("vpn_6m", "prod_vpn_6")):
        pinfo = get_product_info(pk, lang=lang) or {}
        rub_val = int(round(float(pinfo.get("amount") or 0)))
        usdt_val = float(pinfo.get("usdt") or 0)
        gram_val = _fmt_gram(float(pinfo.get("gram_est") or 0))
        rows.append([InlineKeyboardButton(text=t(lang, btn_key, rub=rub_val, usdt=usdt_val, gram=gram_val), callback_data=pk)])
    wbtn = get_webapp_inline_button("vpn", message.from_user.id, message.from_user.username or "", lang=lang)
    if wbtn:
        rows.append(wbtn)
    rows.append([InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")])
    await send_section(
        message,
        "vpn",
        t(lang, "vpn_section_text"),
        InlineKeyboardMarkup(inline_keyboard=rows),
        lang=lang,
    )


@rt.callback_query(F.data.startswith("vpn_os_"))
async def vpn_os_guide_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    parts = callback.data.split("_", 3)
    if len(parts) < 4:
        await callback.answer("❌", show_alert=False)
        return
    os_key = parts[2].lower()
    order_id = parts[3]
    if os_key not in VPN_PLATFORM_GUIDES:
        await callback.answer("❌", show_alert=False)
        return

    await callback.answer()
    guide = get_vpn_platform_guide(os_key, lang)
    media: list[InputMediaPhoto] = []
    for idx, fname in enumerate(guide["photos"]):
        fpath = os.path.join(VPN_GUIDES_DIR, fname)
        if not os.path.isfile(fpath):
            continue
        media.append(
            InputMediaPhoto(
                media=FSInputFile(fpath),
                caption=guide["caption"] if idx == 0 else None,
                parse_mode="HTML" if idx == 0 else None,
            )
        )

    if len(media) == 1:
        try:
            await callback.message.bot.send_photo(
                chat_id=callback.from_user.id,
                photo=media[0].media,
                caption=media[0].caption,
                parse_mode="HTML",
            )
        except Exception as e:
            logger.warning("Failed to send VPN photo guide (%s): %s", os_key, e)
    elif media:
        try:
            await callback.message.bot.send_media_group(
                chat_id=callback.from_user.id,
                media=media,
            )
        except Exception as e:
            logger.warning("Failed to send VPN photo guide (%s): %s", os_key, e)

    vpn_key = _get_vpn_order_key(order_id)
    if vpn_key:
        follow_text = t(
            lang,
            "vpn_os_key_msg",
            app=html.escape(guide["app"]),
            url=html.escape(guide["url"]),
            vpn_key=html.escape(vpn_key),
        )
    else:
        follow_text = t(
            lang,
            "vpn_os_pending_key_msg",
            app=html.escape(guide["app"]),
            url=html.escape(guide["url"]),
        )

    other_kb = _vpn_os_picker_keyboard(order_id, lang, exclude_os=os_key, include_back=True)
    kb_rows = [
        [InlineKeyboardButton(text=t(lang, "vpn_download_app_btn", app=guide["app"]), url=guide["url"])],
        *other_kb.inline_keyboard,
    ]
    await callback.message.bot.send_message(
        chat_id=callback.from_user.id,
        text=follow_text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows),
        disable_web_page_preview=True,
        parse_mode="HTML",
    )


# === 3. eSIM ===
@rt.message(F.text.in_(ALL_BTN_TEXTS["esim"]))
async def text_esim(message: Message, state: FSMContext):
    await state.clear()
    await send_esim_countries(message)


@rt.callback_query(F.data == "menu_esim")
async def menu_esim_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await send_esim_countries(callback)


async def send_esim_countries(event: Message | CallbackQuery):
    lang = _event_lang(event)
    countries = get_esim_countries(lang)
    rows = []
    for code, info in countries.items():
        suffix = t(lang, "esim_crypto_suffix") if info.get("crypto_only") else ""
        rows.append([InlineKeyboardButton(text=f"{info['name']}{suffix}", callback_data=f"esim_country_{code}")])
    wbtn = get_webapp_inline_button("esim", event.from_user.id, event.from_user.username or "", lang=lang)
    if wbtn:
        rows.append(wbtn)
    rows.append([InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")])
    await send_section(
        event,
        "esim",
        t(lang, "esim_section_text"),
        InlineKeyboardMarkup(inline_keyboard=rows),
        lang=lang,
    )


@rt.callback_query(F.data.startswith("esim_country_"))
async def esim_country_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    code = callback.data.replace("esim_country_", "", 1)
    await refresh_market_rates()
    countries = get_esim_countries(lang)
    cinfo = countries.get(code)
    items = get_esim_products_by_country(code, lang=lang)
    if not cinfo or not items:
        await callback.answer(t(lang, "esim_country_not_found"), show_alert=True)
        return
    rows = []
    for prod_key, pdata in items:
        short_label = pdata["title"].split("·", 1)[-1].strip()
        rows.append([InlineKeyboardButton(text=f"📶 {short_label}", callback_data=prod_key)])
    rows.append([InlineKeyboardButton(text=t(lang, "esim_all_countries"), callback_data="menu_esim")])

    note = (
        t(lang, "esim_note_crypto")
        if cinfo.get("crypto_only")
        else t(lang, "esim_note_all")
    )
    guide_lines = "\n".join(html.escape(line) for line in get_esim_card_guide(lang))
    country_desc = html.escape(cinfo.get("card_desc", ""))
    plans_hdr = html.escape(t(lang, "esim_country_plans", name=cinfo["name"]))
    text = (
        f"<b>{plans_hdr}</b>\n\n"
        f"<blockquote>"
        f"{f'{country_desc}' + chr(10) + chr(10) if country_desc else ''}"
        f"{guide_lines}\n\n"
        f"{note}"
        f"</blockquote>\n\n"
        f"{t(lang, 'esim_choose_plan')}"
    )
    await safe_edit(callback, text, InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


# === 4. ПОДПИСКИ (1 месяц) ===
@rt.message(F.text.in_(ALL_BTN_TEXTS["subs"]))
async def text_subscriptions(message: Message, state: FSMContext):
    await state.clear()
    lang = _event_lang(message)
    await refresh_market_rates()
    rows = []
    for btn_key, pk in (
        ("sub_yt_btn", "prod_sub_yt_1"),
        ("sub_sp_btn", "prod_sub_sp_1"),
        ("sub_nf_btn", "prod_sub_nf_1"),
    ):
        pinfo = get_product_info(pk, lang=lang) or {}
        rub_val = int(round(float(pinfo.get("amount") or 0)))
        usdt_val = float(pinfo.get("usdt") or 0)
        gram_val = _fmt_gram(float(pinfo.get("gram_est") or 0))
        rows.append([InlineKeyboardButton(text=t(lang, btn_key, rub=rub_val, usdt=usdt_val, gram=gram_val), callback_data=f"sub_pick_{pk}")])
    wbtn = get_webapp_inline_button("subs", message.from_user.id, message.from_user.username or "", lang=lang)
    if wbtn:
        rows.append(wbtn)
    rows.append([InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")])
    await send_section(
        message,
        "subs",
        t(lang, "subs_section_text"),
        InlineKeyboardMarkup(inline_keyboard=rows),
        lang=lang,
    )


@rt.callback_query(F.data.startswith("sub_pick_"))
async def subscription_pick_callback(callback: CallbackQuery, state: FSMContext):
    lang = _event_lang(callback)
    prod_key = callback.data.replace("sub_pick_", "", 1)
    pinfo = get_product_info(prod_key, lang=lang)
    if not pinfo:
        await callback.answer(t(lang, "prod_not_found"), show_alert=True)
        return
    await state.update_data(pending_prod_key=prod_key)
    await state.set_state(BuySteps.entering_details)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "btn_cancel"), callback_data="back_to_menu")]])
    guide_list = pinfo.get("card_guide") or []
    guide_html = "\n".join(html.escape(x) for x in guide_list) if guide_list else html.escape(pinfo.get("note", ""))
    eta_lbl = html.escape(pinfo.get("eta_label") or "1–15 min")
    await safe_edit(
        callback,
        f"<b>{html.escape(pinfo['title'])}</b>\n\n"
        f"<blockquote>{guide_html}\n\n{t(lang, 'sub_eta_label', eta=eta_lbl)}</blockquote>\n\n"
        f"✍️ <b>{html.escape(pinfo.get('input_prompt', ''))}</b>",
        kb,
    )
    await callback.answer()


@rt.message(BuySteps.entering_details)
async def subscription_details_input(message: Message, state: FSMContext):
    lang = _event_lang(message)
    details = (message.text or "").strip()
    if len(details) < 3:
        await message.answer(t(lang, "sub_short_input"))
        return
    data = await state.get_data()
    prod_key = data.get("pending_prod_key")
    await state.clear()
    if not prod_key or not get_product_info(prod_key, lang=lang):
        await message.answer(t(lang, "sub_expired"))
        return
    target_user = f"@{message.from_user.username}" if message.from_user.username else str(message.from_user.id)
    await present_payment_method_picker(message, message.from_user, prod_key, target_user, details=details, lang=lang)


# === ЕДИНОЕ ОФОРМЛЕНИЕ ОПЛАТЫ (СБП COINSO + CRYPTOBOT + XROCKET + DIRECT TON) ===
async def create_unified_checkout_data(
    buyer_id: int,
    buyer_username: str,
    prod_key: str,
    target_user: str,
    details: str = "",
    preferred_method: str | None = None,
    lang: str | None = None,
) -> dict:
    """Создаёт ссылки/реквизиты оплаты с учётом комиссий и сохраняет pending_order_meta."""
    eff_lang = normalize_lang(lang or get_effective_lang(buyer_id), "ru")
    await refresh_market_rates()
    pinfo = get_product_info(prod_key, lang=eff_lang)
    if not pinfo:
        return {"ok": False, "error": t(eff_lang, "api_prod_not_found")}

    order_id = f"GS_{uuid.uuid4().hex[:10].upper()}"
    rub_price = float(pinfo.get("amount") or 0)
    usdt_base = float(pinfo.get("usdt") or 0)
    crypto_only = bool(pinfo.get("crypto_only")) or rub_price <= 0
    pref = (preferred_method or "").strip().lower() or None

    if pref == "coinso":
        if crypto_only or rub_price < MIN_COINSO_SBP_RUB:
            return {"ok": False, "error": t(eff_lang, "err_sbp_min", min_sbp=MIN_COINSO_SBP_RUB)}
        if not is_coinso_configured():
            return {"ok": False, "error": t(eff_lang, "err_sbp_off")}

    coinso_rub = calc_gateway_rub(rub_price, "coinso")
    cbot_usdt = calc_gateway_usdt(usdt_base, "cryptobot")
    xr_usdt = calc_gateway_usdt(usdt_base, "xrocket")

    try:
        bot_db.cancel_pending_orders(user_id=buyer_id)
    except Exception:
        pass

    options = {}
    errors: dict[str, str] = {}

    async def _task_coinso():
        if pref and pref != "coinso":
            return None
        if not crypto_only and is_coinso_configured() and rub_price >= MIN_COINSO_SBP_RUB and (pref == "coinso" or eff_lang not in ("en", "es")):
            res = await create_coinso_payment(
                order_id=order_id,
                amount=coinso_rub,
                description=f"{pinfo['title']} ({target_user})",
                amount_currency="RUB",
                payment_method="sbp",
            )
            if res.get("ok") and res.get("url"):
                res["amount"] = coinso_rub
                res["fee_pct"] = FEE_COINSO_PCT
                return ("coinso", res)
            errors["coinso"] = str(res.get("error") or "Coinso unavailable")
        return None

    async def _task_cryptobot():
        if pref and pref != "cryptobot":
            return None
        if cryptopay is not None and cbot_usdt > 0:
            try:
                inv = await cryptopay.create_invoice(
                    asset="USDT",
                    amount=cbot_usdt,
                    description=f"{pinfo['title']} ({target_user})",
                    payload=f"{order_id}:{prod_key}:{target_user}",
                )
                return ("cryptobot", {
                    "invoice_id": str(inv.invoice_id),
                    "url": inv.bot_invoice_url,
                    "amount": cbot_usdt,
                    "fee_pct": FEE_CRYPTOBOT_PCT,
                })
            except Exception as e:
                logger.warning("CryptoBot invoice error: %s", e)
                errors["cryptobot"] = str(e)
        return None

    async def _task_xrocket():
        if pref and pref != "xrocket":
            return None
        if is_xrocket_configured() and xr_usdt > 0:
            res = await create_xrocket_invoice(
                amount=xr_usdt,
                currency="USDT",
                description=f"{pinfo['title']} ({target_user})",
                payload_str=f"{order_id}:{prod_key}:{target_user}",
            )
            if res.get("ok"):
                res["amount"] = xr_usdt
                res["fee_pct"] = FEE_XROCKET_PCT
                return ("xrocket", res)
            errors["xrocket"] = str(res.get("error") or "xRocket unavailable")
            logger.warning("xRocket unavailable for order %s: %s", order_id, res.get("error"))
        return None

    async def _task_ton():
        if pref and pref not in ("usdt", "gram", "ton"):
            return ("_ton", {})
        if is_ton_direct_configured() and usdt_base > 0:
            ton_rate = await get_ton_usd_rate("GRAM")
            ton_usdt, ton_gram = await asyncio.gather(
                build_ton_direct_payment(usdt_base, "USDT", rate_usd_override=1.0),
                build_ton_direct_payment(usdt_base, "GRAM", rate_usd_override=ton_rate),
            )
            out = {}
            if ton_usdt.get("ok"):
                out["USDT"] = ton_usdt
            if ton_gram.get("ok"):
                out["GRAM"] = ton_gram
            return ("_ton", out)
        return ("_ton", {})

    results = await asyncio.gather(_task_coinso(), _task_cryptobot(), _task_xrocket(), _task_ton())
    ton_options = {}
    for item in results:
        if not item:
            continue
        k, v = item
        if k == "_ton":
            ton_options = v
        else:
            options[k] = v

    if pref and not options and not ton_options:
        return {"ok": False, "error": errors.get(pref) or t(eff_lang, "err_invoice_fail")}

    primary_provider = (
        "Coinso СБП" if "coinso" in options
        else "xRocket" if "xrocket" in options
        else "CryptoBot" if "cryptobot" in options
        else "GRAM (TON)" if (pref in ("gram", "ton") and ("GRAM" in ton_options or "TON" in ton_options))
        else "USDT (TON)"
    )
    coinso_inv_id = options.get("coinso", {}).get("invoice_id", "")
    ton_pref_coin = "GRAM" if pref in ("gram", "ton") else "USDT"
    ton_pref_info = ton_options.get(ton_pref_coin) or ton_options.get("TON") or ton_options.get("USDT") or {}
    bot_db.save_order_meta(
        order_id=order_id,
        user_id=buyer_id,
        username=buyer_username or "",
        prod_key=prod_key,
        target_user=target_user,
        rub_price=rub_price if not crypto_only else round(usdt_base * float(get_market_rates_cache().get("usd_rub") or FALLBACK_USD_RUB), 2),
        payment_id=coinso_inv_id or options.get("xrocket", {}).get("invoice_id", "") or options.get("cryptobot", {}).get("invoice_id", ""),
        payment_provider=primary_provider,
        memo_code=ton_pref_info.get("memo", ""),
        coin=ton_pref_coin if ton_pref_info else "",
        coin_amount=float(ton_pref_info.get("amount") or 0),
        details=details,
    )
    bot_db.add_transaction(
        order_id=order_id,
        user_id=buyer_id,
        amount=rub_price if not crypto_only else usdt_base,
        provider=primary_provider,
        status="in_progress",
    )
    PENDING_ORDERS[order_id] = {
        "order_id": order_id,
        "prod_key": prod_key,
        "target_user": target_user,
        "details": details,
        "user_id": buyer_id,
        "username": buyer_username or "",
        "preferred_method": pref or "",
        "options": options,
        "ton_options": ton_options,
        "created_at": time.time(),
        "processed": False,
    }
    return {
        "ok": True,
        "order_id": order_id,
        "product": pinfo,
        "options": options,
        "ton_options": ton_options,
        "crypto_only": crypto_only,
    }


def _cleanup_expired_drafts():
    now = time.time()
    stale = [k for k, v in PENDING_DRAFTS.items() if now - float(v.get("created_at") or 0) > 3600]
    for k in stale:
        PENDING_DRAFTS.pop(k, None)


async def _send_or_edit_checkout_ui(
    event: Message | CallbackQuery | None,
    buyer,
    msg_text: str,
    kb: InlineKeyboardMarkup,
    bot_override: Bot | None = None,
    chat_id_override: int | None = None,
):
    sent_msg = None
    if event is None:
        if bot_override and chat_id_override:
            sent_msg = await bot_override.send_message(chat_id_override, msg_text, reply_markup=kb, parse_mode="HTML")
        return sent_msg
    if isinstance(event, CallbackQuery):
        msg = event.message
        is_photo = bool(msg and (getattr(msg, "photo", None) or getattr(msg, "caption", None) is not None))
        if msg and not is_photo:
            try:
                res = await msg.edit_text(msg_text, reply_markup=kb, parse_mode="HTML")
                sent_msg = res if isinstance(res, Message) else msg
            except Exception as e:
                if "message is not modified" not in str(e).lower():
                    try:
                        await msg.delete()
                    except Exception:
                        pass
                    sent_msg = await event.bot.send_message(msg.chat.id, msg_text, reply_markup=kb, parse_mode="HTML")
                else:
                    sent_msg = msg
        else:
            if msg:
                try:
                    await msg.delete()
                except Exception:
                    pass
            chat_id = msg.chat.id if msg else buyer.id
            sent_msg = await event.bot.send_message(chat_id, msg_text, reply_markup=kb, parse_mode="HTML")
        try:
            await event.answer()
        except Exception:
            pass
        return sent_msg
    else:
        sent_msg = await event.answer(msg_text, reply_markup=kb, parse_mode="HTML")
        return sent_msg


async def present_payment_method_picker(
    event: Message | CallbackQuery,
    buyer,
    prod_key: str,
    target_user: str,
    details: str = "",
    draft_id_override: str | None = None,
    lang: str | None = None,
):
    eff_lang = normalize_lang(lang or get_effective_lang(buyer.id, getattr(buyer, "language_code", "") or ""), "ru")
    await refresh_market_rates()
    pinfo = get_product_info(prod_key, lang=eff_lang)
    if not pinfo:
        if isinstance(event, CallbackQuery):
            await event.answer(t(eff_lang, "prod_not_found"), show_alert=True)
        return

    _cleanup_expired_drafts()
    draft_id = draft_id_override or uuid.uuid4().hex[:8]
    PENDING_DRAFTS[draft_id] = {
        "draft_id": draft_id,
        "buyer_id": buyer.id,
        "buyer_username": getattr(buyer, "username", "") or "",
        "prod_key": prod_key,
        "target_user": target_user,
        "details": details,
        "created_at": time.time(),
    }

    rub_price = float(pinfo.get("amount") or 0)
    usdt_base = float(pinfo.get("usdt") or 0)
    crypto_only = bool(pinfo.get("crypto_only")) or rub_price <= 0

    coinso_rub = calc_gateway_rub(rub_price, "coinso")
    cbot_usdt = calc_gateway_usdt(usdt_base, "cryptobot")
    xr_usdt = calc_gateway_usdt(usdt_base, "xrocket")
    ton_est = float(pinfo.get("ton_est") or 0)
    gram_est = float(pinfo.get("gram_est") or 0)

    auth_q = make_webapp_auth_params(buyer.id, getattr(buyer, "username", "") or "", eff_lang)

    def _pay_btn(label: str, method_key: str) -> InlineKeyboardButton:
        if WEBAPP_URL:
            verify_url = f"{WEBAPP_URL}/webapp?mode=verify&draft={draft_id}&method={method_key}{auth_q}"
            return InlineKeyboardButton(text=label, web_app=WebAppInfo(url=verify_url))
        return InlineKeyboardButton(text=label, callback_data=f"pick_pay_{method_key}_{draft_id}")

    buttons = []

    if not crypto_only and is_coinso_configured() and rub_price >= MIN_COINSO_SBP_RUB and eff_lang not in ("en", "es"):
        buttons.append([_pay_btn(t(eff_lang, "pay_btn_sbp", amt=coinso_rub, pct=f"{FEE_COINSO_PCT:g}"), "coinso")])

    if cryptopay is not None and cbot_usdt > 0:
        buttons.append([_pay_btn(t(eff_lang, "pay_btn_cbot", amt=cbot_usdt, pct=f"{FEE_CRYPTOBOT_PCT:g}"), "cryptobot")])

    if is_xrocket_configured() and xr_usdt > 0:
        buttons.append([_pay_btn(t(eff_lang, "pay_btn_xrocket", amt=xr_usdt, pct=f"{FEE_XROCKET_PCT:g}"), "xrocket")])

    if is_ton_direct_configured() and usdt_base > 0:
        buttons.append([_pay_btn(t(eff_lang, "pay_btn_usdt", amt=usdt_base), "usdt")])
        buttons.append([_pay_btn(t(eff_lang, "pay_btn_gram", amt=_fmt_gram(ton_est or gram_est)), "gram")])

    has_gateways = bool(buttons)
    buttons.append([InlineKeyboardButton(text=t(eff_lang, "btn_back_menu"), callback_data="back_to_menu")])

    details_line = f"\n{t(eff_lang, 'lbl_details')} <code>{html.escape(details)}</code>" if details else ""
    msg_text = (
        f"{t(eff_lang, 'pick_pay_title')}\n\n"
        f"<blockquote>"
        f"{t(eff_lang, 'lbl_product')} {html.escape(pinfo['title'])}\n"
        f"{t(eff_lang, 'lbl_recipient')} <code>{html.escape(target_user)}</code>"
        f"{details_line}"
        f"</blockquote>"
    )
    if not has_gateways:
        msg_text += f"\n\n{t(eff_lang, 'gateways_unavailable')}"

    sent_msg = await _send_or_edit_checkout_ui(event, buyer, msg_text, InlineKeyboardMarkup(inline_keyboard=buttons))
    if sent_msg and draft_id in PENDING_DRAFTS:
        PENDING_DRAFTS[draft_id]["prompt_chat_id"] = sent_msg.chat.id
        PENDING_DRAFTS[draft_id]["prompt_msg_id"] = sent_msg.message_id


def _method_display_name(method: str, lang: str = "ru") -> str:
    return {
        "coinso": t(lang, "method_sbp"),
        "cryptobot": t(lang, "method_cbot", pct=f"{FEE_CRYPTOBOT_PCT:g}"),
        "xrocket": t(lang, "method_xr", pct=f"{FEE_XROCKET_PCT:g}"),
        "usdt": t(lang, "method_usdt"),
        "ton": t(lang, "method_ton"),
        "gram": t(lang, "method_gram"),
    }.get(method, t(lang, "method_default"))


@rt.callback_query(F.data.startswith("pick_pay_"))
async def pick_payment_method_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    rest = callback.data.replace("pick_pay_", "", 1)
    if "_" not in rest:
        await callback.answer(t(lang, "err_bad_choice"), show_alert=True)
        return
    method, draft_id = rest.split("_", 1)
    draft = PENDING_DRAFTS.get(draft_id)
    if not draft or draft.get("buyer_id") != callback.from_user.id:
        await callback.answer(t(lang, "err_choice_expired"), show_alert=True)
        return
    draft["selected_method"] = method
    draft["prompt_chat_id"] = callback.message.chat.id if callback.message else callback.from_user.id
    draft["prompt_msg_id"] = callback.message.message_id if callback.message else None

    pinfo = get_product_info(draft["prod_key"], lang=lang) or {"title": draft["prod_key"]}
    m_label = _method_display_name(method, lang=lang)

    if WEBAPP_URL:
        auth_q = make_webapp_auth_params(callback.from_user.id, callback.from_user.username or "", lang)
        verify_url = f"{WEBAPP_URL}/webapp?mode=verify&draft={draft_id}{auth_q}"
        text = (
            f"{t(lang, 'verify_human_title')}\n\n"
            f"<blockquote>"
            f"{t(lang, 'lbl_product')} {html.escape(pinfo['title'])}\n"
            f"💳 <b>{m_label}</b>"
            f"</blockquote>\n\n"
            f"{t(lang, 'verify_human_desc')}"
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=t(lang, "verify_human_btn"), web_app=WebAppInfo(url=verify_url))],
                [InlineKeyboardButton(text=t(lang, "verify_back_methods"), callback_data=f"reopen_draft_{draft_id}")],
            ]
        )
        await _send_or_edit_checkout_ui(callback, callback.from_user, text, kb)
        return

    # Если WEBAPP_URL не задан - выполняем автоматическую задержку-проверку прямо в чате
    try:
        await callback.answer(t(lang, "verify_auto_toast"))
    except Exception:
        pass
    await _send_or_edit_checkout_ui(
        callback,
        callback.from_user,
        t(lang, "verify_auto_wait", title=html.escape(pinfo["title"]), method=m_label),
        InlineKeyboardMarkup(inline_keyboard=[]),
    )
    await asyncio.sleep(1.5)
    PENDING_DRAFTS.pop(draft_id, None)
    await present_payment_checkout(
        callback,
        callback.from_user,
        draft["prod_key"],
        draft["target_user"],
        details=draft.get("details", ""),
        preferred_method=method,
        lang=lang,
    )


async def complete_draft_verification(
    bot_obj: Bot,
    draft_id: str,
    user_id: int,
    method_override: str = "",
    lang: str | None = None,
) -> dict:
    """Вызывается Mini App после автоматической 2-секундной проверки - удаляет экран выбора оплаты и присылает счёт в чат."""
    eff_lang = normalize_lang(lang or get_effective_lang(int(user_id)), "ru")
    draft = PENDING_DRAFTS.get(draft_id)
    if not draft or int(draft.get("buyer_id") or 0) != int(user_id):
        return {"ok": False, "error": t(eff_lang, "err_draft_expired")}
    if int(user_id) in USER_CHECKOUT_INFLIGHT:
        return {"ok": False, "error": t(eff_lang, "err_checkout_inflight")}

    allowed_methods = ("coinso", "cryptobot", "xrocket", "usdt", "gram", "ton")
    m_clean = str(method_override or "").strip().lower()
    chosen_method = m_clean if m_clean in allowed_methods else (draft.get("selected_method") or None)

    USER_CHECKOUT_INFLIGHT.add(int(user_id))
    PENDING_DRAFTS.pop(draft_id, None)
    try:
        chat_id = int(draft.get("prompt_chat_id") or user_id)
        prompt_msg_id = draft.get("prompt_msg_id")
        if prompt_msg_id:
            try:
                await bot_obj.delete_message(chat_id=chat_id, message_id=int(prompt_msg_id))
            except Exception:
                pass

        buyer_ns = SimpleNamespace(
            id=int(user_id),
            username=draft.get("buyer_username") or None,
            first_name=t(eff_lang, "client_default"),
        )
        await present_payment_checkout(
            None,
            buyer_ns,
            draft["prod_key"],
            draft["target_user"],
            details=draft.get("details", ""),
            preferred_method=chosen_method,
            bot_override=bot_obj,
            chat_id_override=chat_id,
            lang=eff_lang,
        )
        return {"ok": True}
    except Exception as e:
        logger.exception("complete_draft_verification error: %s", e)
        return {"ok": False, "error": str(e)}
    finally:
        USER_CHECKOUT_INFLIGHT.discard(int(user_id))


@rt.callback_query(F.data.startswith("reopen_draft_"))
async def reopen_draft_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    draft_id = callback.data.replace("reopen_draft_", "", 1)
    draft = PENDING_DRAFTS.get(draft_id)
    if not draft or draft.get("buyer_id") != callback.from_user.id:
        await callback.answer(t(lang, "err_choice_expired_menu"), show_alert=True)
        return
    await present_payment_method_picker(
        callback,
        callback.from_user,
        draft["prod_key"],
        draft["target_user"],
        details=draft.get("details", ""),
        draft_id_override=draft_id,
        lang=lang,
    )


@rt.callback_query(F.data.startswith("switch_pay_"))
async def switch_payment_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    order_id = callback.data.replace("switch_pay_", "", 1)
    pending = PENDING_ORDERS.get(order_id) or {}
    meta = bot_db.get_order_meta(order_id) or {}
    prod_key = pending.get("prod_key") or meta.get("prod_key")
    target_user = pending.get("target_user") or meta.get("target_user") or (
        f"@{callback.from_user.username}" if callback.from_user.username else str(callback.from_user.id)
    )
    details = pending.get("details") or meta.get("details") or ""
    if not prod_key or prod_key not in PRICES:
        await callback.answer(t(lang, "err_order_not_found"), show_alert=True)
        return
    await present_payment_method_picker(callback, callback.from_user, prod_key, target_user, details=details, lang=lang)


async def present_payment_checkout(
    event: Message | CallbackQuery | None,
    buyer,
    prod_key: str,
    target_user: str,
    details: str = "",
    preferred_method: str | None = None,
    bot_override: Bot | None = None,
    chat_id_override: int | None = None,
    lang: str | None = None,
):
    eff_lang = normalize_lang(lang or get_effective_lang(buyer.id, getattr(buyer, "language_code", "") or ""), "ru")
    checkout = await create_unified_checkout_data(
        buyer_id=buyer.id,
        buyer_username=getattr(buyer, "username", "") or "",
        prod_key=prod_key,
        target_user=target_user,
        details=details,
        preferred_method=preferred_method,
        lang=eff_lang,
    )
    if not checkout.get("ok"):
        err_msg = checkout.get("error") or t(eff_lang, "err_invoice_generic")
        await _send_or_edit_checkout_ui(
            event,
            buyer,
            f"⚠️ <b>{html.escape(str(err_msg))}</b>",
            InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text=t(eff_lang, "btn_back_menu"), callback_data="back_to_menu")]]
            ),
            bot_override=bot_override,
            chat_id_override=chat_id_override,
        )
        return

    order_id = checkout["order_id"]
    pinfo = checkout["product"]
    options = checkout["options"]
    ton_options = checkout["ton_options"]

    # Если выбран USDT (TON) или GRAM (TON) - сразу выдаём индивидуальный QR-код
    if preferred_method in ("usdt", "ton", "gram"):
        coin = "GRAM" if preferred_method in ("ton", "gram") else "USDT"
        info = ton_options.get(coin) or (ton_options.get("TON") if coin == "GRAM" else None)
        if info:
            await _send_ton_qr_checkout(
                event,
                buyer,
                order_id,
                coin,
                info,
                details=details,
                bot_override=bot_override,
                chat_id_override=chat_id_override,
                lang=eff_lang,
            )
            return

    buttons = []

    if "coinso" in options:
        rub_amt = options["coinso"].get("amount") or int(pinfo.get("amount") or 0)
        buttons.append([
            InlineKeyboardButton(
                text=t(eff_lang, "checkout_pay_sbp", amt=rub_amt),
                url=options["coinso"]["url"],
            )
        ])
        buttons.append([
            InlineKeyboardButton(
                text=t(eff_lang, "checkout_chk_sbp"),
                callback_data=f"chk_coinso_{order_id}",
            )
        ])

    if "cryptobot" in options:
        cbot_amt = options["cryptobot"]["amount"]
        buttons.append([
            InlineKeyboardButton(
                text=t(eff_lang, "checkout_pay_cbot", amt=cbot_amt),
                url=options["cryptobot"]["url"],
            )
        ])
        buttons.append([
            InlineKeyboardButton(
                text=t(eff_lang, "checkout_chk_cbot"),
                callback_data=f"chk_cbot_{order_id}",
            )
        ])

    if "xrocket" in options:
        xr_amt = options["xrocket"]["amount"]
        buttons.append([
            InlineKeyboardButton(
                text=t(eff_lang, "checkout_pay_xr", amt=xr_amt),
                url=options["xrocket"]["url"],
            )
        ])
        buttons.append([
            InlineKeyboardButton(
                text=t(eff_lang, "checkout_chk_xr"),
                callback_data=f"chk_xrocket_{order_id}",
            )
        ])

    if "USDT" in ton_options:
        u_amt = ton_options["USDT"]["amount"]
        buttons.append([
            InlineKeyboardButton(
                text=t(eff_lang, "checkout_ton_usdt", amt=u_amt),
                callback_data=f"pay_ton_coin_USDT_{order_id}",
            )
        ])

    gram_opt = ton_options.get("GRAM") or ton_options.get("TON")
    if gram_opt:
        g_amt = gram_opt["amount"]
        buttons.append([
            InlineKeyboardButton(
                text=t(eff_lang, "checkout_ton_gram", amt=g_amt),
                callback_data=f"pay_ton_coin_GRAM_{order_id}",
            )
        ])

    if is_admin(buyer.id) and (is_test_prices_active() or pinfo.get("is_test_price")):
        buttons.append([InlineKeyboardButton(text="🧪 Симулировать оплату (админ)", callback_data=f"test_sim_pay_{order_id}")])

    buttons.append([InlineKeyboardButton(text=t(eff_lang, "btn_switch_pay"), callback_data=f"switch_pay_{order_id}")])
    buttons.append([InlineKeyboardButton(text=t(eff_lang, "btn_cancel_order"), callback_data=f"cancel_order_{order_id}")])
    buttons.append([InlineKeyboardButton(text=t(eff_lang, "btn_back_menu"), callback_data="back_to_menu")])

    details_line = f"\n{t(eff_lang, 'lbl_details')} <code>{html.escape(details)}</code>" if details else ""
    msg_text = (
        f"{t(eff_lang, 'checkout_created', order_id=order_id)}\n\n"
        f"<blockquote>"
        f"{t(eff_lang, 'lbl_product')} {html.escape(pinfo['title'])}\n"
        f"{t(eff_lang, 'lbl_recipient')} <code>{html.escape(target_user)}</code>"
        f"{details_line}"
        f"</blockquote>\n\n"
        f"{t(eff_lang, 'checkout_autocheck_hint')}"
    )
    await _send_or_edit_checkout_ui(
        event,
        buyer,
        msg_text,
        InlineKeyboardMarkup(inline_keyboard=buttons),
        bot_override=bot_override,
        chat_id_override=chat_id_override,
    )


@rt.callback_query(F.data.startswith("prod_"))
async def direct_product_callback(callback: CallbackQuery, state: FSMContext):
    lang = _event_lang(callback)
    prod_key = callback.data
    if not get_product_info(prod_key, lang=lang):
        await callback.answer(t(lang, "prod_not_found"), show_alert=True)
        return
    uid = callback.from_user.id
    if uid in USER_CHECKOUT_INFLIGHT:
        await callback.answer(t(lang, "wait_short"), show_alert=False)
        return
    USER_CHECKOUT_INFLIGHT.add(uid)
    try:
        try:
            await callback.answer()
        except Exception:
            pass
        data = await state.get_data()
        target_user = data.get("target_user") or (
            f"@{callback.from_user.username}" if callback.from_user.username else str(callback.from_user.id)
        )
        details = data.get("details", "")
        await state.clear()
        await present_payment_method_picker(callback, callback.from_user, prod_key, target_user, details=details, lang=lang)
    finally:
        USER_CHECKOUT_INFLIGHT.discard(uid)


# === ПРЯМАЯ ОПЛАТА TON / USDT / GRAM ===
@rt.callback_query(F.data.startswith("pay_ton_menu_"))
async def pay_ton_menu_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    order_id = callback.data.replace("pay_ton_menu_", "", 1)
    pending = PENDING_ORDERS.get(order_id) or {}
    ton_options = pending.get("ton_options") or {}
    if not ton_options:
        await callback.answer(t(lang, "ton_stale"), show_alert=True)
        return
    rows = []
    if "USDT" in ton_options:
        info = ton_options["USDT"]
        rows.append([
            InlineKeyboardButton(
                text=t(lang, "checkout_ton_usdt", amt=info["amount"]),
                callback_data=f"pay_ton_coin_USDT_{order_id}",
            )
        ])
    gram_opt = ton_options.get("GRAM") or ton_options.get("TON")
    if gram_opt:
        rows.append([
            InlineKeyboardButton(
                text=t(lang, "checkout_ton_gram", amt=gram_opt["amount"]),
                callback_data=f"pay_ton_coin_GRAM_{order_id}",
            )
        ])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_switch_pay"), callback_data=f"switch_pay_{order_id}")])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_cancel_order"), callback_data=f"cancel_order_{order_id}")])
    await safe_edit(
        callback,
        t(lang, "ton_menu_title", order_id=order_id),
        InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await callback.answer()


async def _send_ton_qr_checkout(
    event: Message | CallbackQuery | None,
    buyer,
    order_id: str,
    coin: str,
    info: dict,
    details: str = "",
    bot_override: Bot | None = None,
    chat_id_override: int | None = None,
    lang: str | None = None,
):
    eff_lang = normalize_lang(lang or get_effective_lang(buyer.id, getattr(buyer, "language_code", "") or ""), "ru")
    pending = PENDING_ORDERS.get(order_id) or {}
    pinfo_cur = get_product_info(pending.get("prod_key", ""), lang=eff_lang) or {}
    bot_db.save_order_meta(
        order_id=order_id,
        user_id=buyer.id,
        username=getattr(buyer, "username", "") or "",
        prod_key=pending.get("prod_key", ""),
        target_user=pending.get("target_user", ""),
        rub_price=pinfo_cur.get("amount", 0),
        payment_provider=f"{coin} (TON)",
        memo_code=info["memo"],
        coin=coin,
        coin_amount=info["amount"],
        details=pending.get("details", details),
    )
    pay_url = info.get("tonkeeper_url") or info.get("ton_link")
    ton_rows = [
        [InlineKeyboardButton(text=t(eff_lang, "ton_pay_btn", coin=coin), url=pay_url)],
        [InlineKeyboardButton(text=t(eff_lang, "ton_chk_btn"), callback_data=f"chk_ton_{coin}_{order_id}")],
    ]
    if is_admin(buyer.id) and (is_test_prices_active() or pinfo_cur.get("is_test_price")):
        ton_rows.append([InlineKeyboardButton(text="🧪 Симулировать оплату (админ)", callback_data=f"test_sim_pay_{order_id}")])
    ton_rows.append([InlineKeyboardButton(text=t(eff_lang, "btn_switch_pay"), callback_data=f"switch_pay_{order_id}")])
    ton_rows.append([InlineKeyboardButton(text=t(eff_lang, "btn_back_menu_short"), callback_data="back_to_menu")])
    kb = InlineKeyboardMarkup(inline_keyboard=ton_rows)
    caption_text = t(
        eff_lang,
        "ton_qr_caption",
        order_id=order_id,
        coin=coin,
        amt=info["amount"],
        wallet=html.escape(info["wallet"]),
        memo=info["memo"],
    )
    qr_bytes = generate_ton_qr_png(info.get("ton_link", ""))
    if event is None:
        chat_id = chat_id_override or buyer.id
        bot_obj = bot_override
    elif isinstance(event, CallbackQuery):
        try:
            await event.answer()
        except Exception:
            pass
        chat_id = event.message.chat.id if event.message else buyer.id
        if event.message:
            try:
                await event.message.delete()
            except Exception:
                pass
        bot_obj = event.bot
    else:
        chat_id = event.chat.id
        bot_obj = event.bot

    if not bot_obj:
        return

    if qr_bytes:
        try:
            await bot_obj.send_photo(
                chat_id=chat_id,
                photo=BufferedInputFile(qr_bytes, filename=f"qr_{coin}_{order_id}.png"),
                caption=caption_text,
                reply_markup=kb,
                parse_mode="HTML",
            )
            return
        except Exception as e:
            logger.warning("send_photo QR error: %s", e)

    await bot_obj.send_message(
        chat_id=chat_id,
        text=caption_text,
        reply_markup=kb,
        parse_mode="HTML",
    )


@rt.callback_query(F.data.startswith("pay_ton_coin_"))
async def pay_ton_coin_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    rest = callback.data.replace("pay_ton_coin_", "", 1)
    coin, order_id = rest.split("_", 1)
    pending = PENDING_ORDERS.get(order_id) or {}
    info = (pending.get("ton_options") or {}).get(coin)
    if not info:
        await callback.answer(t(lang, "ton_details_missing"), show_alert=True)
        return
    await _send_ton_qr_checkout(callback, callback.from_user, order_id, coin, info, lang=lang)


@rt.callback_query(F.data.startswith("chk_ton_"))
async def check_ton_direct_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    rest = callback.data.replace("chk_ton_", "", 1)
    coin, order_id = rest.split("_", 1)
    meta = bot_db.get_order_meta(order_id) or {}
    if meta.get("paid") or bot_db.get_transaction_status(order_id) == "completed":
        await callback.answer(t(lang, "pay_already"), show_alert=True)
        return
    pending = PENDING_ORDERS.get(order_id) or {}
    info = (pending.get("ton_options") or {}).get(coin)
    memo = (info or {}).get("memo") or meta.get("memo_code", "")
    exp_amt = (info or {}).get("amount") or meta.get("coin_amount", 0)
    if not memo or not exp_amt:
        await callback.answer(t(lang, "ton_data_missing"), show_alert=True)
        return
    res = await check_ton_direct_transfer(memo=memo, expected_coin=coin, expected_amount=float(exp_amt))
    if res.get("is_paid"):
        await process_successful_gateway_payment(callback.bot, order_id, f"{coin} (TON)", callback.from_user)
        await callback.answer(t(lang, "ton_confirmed"), show_alert=True)
    else:
        await callback.answer(t(lang, "ton_pending"), show_alert=True)


@rt.callback_query(F.data.startswith("ton_manual_"))
async def ton_manual_notify_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    rest = callback.data.replace("ton_manual_", "", 1)
    coin, order_id = rest.split("_", 1)
    meta = bot_db.get_order_meta(order_id) or {}
    pending = PENDING_ORDERS.get(order_id) or {}
    info = (pending.get("ton_options") or {}).get(coin) or {}
    amt = info.get("amount") or meta.get("coin_amount") or "?"
    memo = info.get("memo") or meta.get("memo_code") or "-"
    prod_key = pending.get("prod_key") or meta.get("prod_key") or ""
    pinfo = PRICES.get(prod_key, {"title": prod_key})

    await callback.answer(t(lang, "ton_manual_sent_alert"), show_alert=True)
    await safe_edit(
        callback,
        t(lang, "ton_manual_sent_text", order_id=order_id, amt=amt, coin=coin, memo=memo),
        back_keyboard(lang),
    )
    await notify_admin_order(
        bot_obj=callback.bot,
        order_type=f"ПРОВЕРКА ПЕРЕВОДА {coin}",
        product_title=pinfo.get("title", prod_key),
        buyer=callback.from_user,
        amount_str=f"{amt} {coin}",
        method=f"Direct {coin} (TON)",
        status="⏳ Клиент нажал «Я перевёл» - проверьте кошелёк",
        extra=f"MEMO: {memo} | Данные: {meta.get('details') or pending.get('details') or '-'}",
        order_id=order_id,
    )


# === ПРОВЕРКА ОПЛАТЫ COINSO / CRYPTOBOT / XROCKET ===
@rt.callback_query(F.data.startswith("chk_coinso_"))
async def check_coinso_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    order_id = callback.data.replace("chk_coinso_", "", 1)
    meta = bot_db.get_order_meta(order_id) or {}
    if meta.get("paid") or bot_db.get_transaction_status(order_id) == "completed":
        await callback.answer(t(lang, "pay_already"), show_alert=True)
        return
    pending = PENDING_ORDERS.get(order_id) or {}
    inv_uuid = (pending.get("options", {}).get("coinso", {}).get("invoice_id")) or meta.get("payment_id") or order_id
    res = await check_coinso_status(inv_uuid)
    if res.get("is_paid"):
        await process_successful_gateway_payment(callback.bot, order_id, "СБП", callback.from_user)
        await callback.answer(t(lang, "pay_sbp_ok"), show_alert=True)
    else:
        await callback.answer(t(lang, "pay_sbp_wait"), show_alert=True)


@rt.callback_query(F.data.startswith("chk_cbot_"))
async def check_cbot_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    if cryptopay is None:
        await callback.answer(t(lang, "pay_cbot_off"), show_alert=True)
        return
    order_id = callback.data.replace("chk_cbot_", "", 1)
    meta = bot_db.get_order_meta(order_id) or {}
    if meta.get("paid") or bot_db.get_transaction_status(order_id) == "completed":
        await callback.answer(t(lang, "pay_already"), show_alert=True)
        return
    pending = PENDING_ORDERS.get(order_id) or {}
    cbot_id = (pending.get("options", {}).get("cryptobot", {}).get("invoice_id")) or meta.get("payment_id")
    if not cbot_id or not str(cbot_id).isdigit():
        await callback.answer(t(lang, "pay_cbot_missing"), show_alert=True)
        return
    res = await check_cryptobot_invoice(cbot_id, cryptopay_client=cryptopay)
    if res.get("is_paid"):
        await process_successful_gateway_payment(callback.bot, order_id, "CryptoBot (USDT)", callback.from_user)
        await callback.answer(t(lang, "pay_cbot_ok"), show_alert=True)
    else:
        await callback.answer(t(lang, "pay_cbot_wait"), show_alert=True)


@rt.callback_query(F.data.startswith("chk_xrocket_"))
async def check_xrocket_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    order_id = callback.data.replace("chk_xrocket_", "", 1)
    meta = bot_db.get_order_meta(order_id) or {}
    if meta.get("paid") or bot_db.get_transaction_status(order_id) == "completed":
        await callback.answer(t(lang, "pay_already"), show_alert=True)
        return
    pending = PENDING_ORDERS.get(order_id) or {}
    xr_id = (pending.get("options", {}).get("xrocket", {}).get("invoice_id")) or meta.get("payment_id")
    res = await check_xrocket_invoice(str(xr_id or ""))
    if res.get("is_paid"):
        await process_successful_gateway_payment(callback.bot, order_id, "xRocket (USDT)", callback.from_user)
        await callback.answer(t(lang, "pay_xr_ok"), show_alert=True)
    else:
        await callback.answer(t(lang, "pay_xr_wait"), show_alert=True)


# === АВТОВЫДАЧА ЗВЁЗД / PREMIUM И ЕДИНОЕ ЗАЧИСЛЕНИЕ ===
async def deliver_stars_via_fragment(recipient: str, quantity: int) -> dict:
    api_key = GRAMIX_API_KEY or FRAGMENT_API_KEY
    if not api_key:
        return {"ok": False, "error": "GRAMIX_API_KEY / FRAGMENT_API_KEY не задан"}
    clean_username = recipient.lstrip("@").strip().lower()
    headers = {
        "x-api-key": api_key,
        "idempotency-key": f"stars_{uuid.uuid4().hex[:20]}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    last_err = "Gramix API error"
    for currency in ["gram", "usdt"]:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
                async with session.post(
                    "https://api.gramix.io/api/v1/purchase/stars",
                    headers=headers,
                    json={"recipientName": clean_username, "paymentCurrency": currency, "stars": int(quantity)},
                ) as resp:
                    if "application/json" in resp.headers.get("Content-Type", ""):
                        data = await resp.json()
                        sc = data.get("statusCode", resp.status)
                        if resp.status in (200, 201) and sc in (200, 201):
                            return {"ok": True, "provider": "Gramix", "data": data}
                        last_err = f"Gramix ({sc}): {data.get('message') or data}"
        except Exception as e:
            last_err = str(e)
    return {"ok": False, "error": last_err}


async def deliver_premium_via_gramix(recipient: str, duration_months: int) -> dict:
    api_key = GRAMIX_API_KEY or FRAGMENT_API_KEY
    if not api_key:
        return {"ok": False, "error": "GRAMIX_API_KEY не задан"}
    clean_username = recipient.lstrip("@").strip()
    duration = duration_months if duration_months in (3, 6, 12) else 3
    headers = {
        "x-api-key": api_key,
        "idempotency-key": f"prem_{duration}_{uuid.uuid4().hex[:18]}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    for currency in ["gram", "usdt"]:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
                async with session.post(
                    f"https://api.gramix.io/api/v1/purchase/premium/{duration}",
                    headers=headers,
                    json={"recipientName": clean_username, "paymentCurrency": currency},
                ) as resp:
                    if "application/json" in resp.headers.get("Content-Type", ""):
                        data = await resp.json()
                        if resp.status in (200, 201) and data.get("statusCode", resp.status) in (200, 201):
                            return {"ok": True, "provider": "Gramix", "data": data}
        except Exception:
            pass
    return {"ok": False, "error": "Ручная выдача Premium"}


async def process_successful_gateway_payment(
    bot_obj: Bot,
    order_id: str,
    provider_display: str,
    buyer=None,
    simulate_test: bool = False,
):
    lock = ORDER_PROCESS_LOCKS.setdefault(str(order_id), asyncio.Lock())
    async with lock:
        pending = PENDING_ORDERS.get(order_id) or {}
        if pending.get("processed"):
            return
        meta = bot_db.get_order_meta(order_id) or {}
        if meta.get("paid") and bot_db.get_transaction_status(order_id) == "completed":
            return

        pending["processed"] = True
        bot_db.mark_order_meta_paid(order_id)

        prod_key = pending.get("prod_key") or meta.get("prod_key") or ""
        target_user = pending.get("target_user") or meta.get("target_user") or ""
        details = pending.get("details") or meta.get("details") or ""
        buyer_id = getattr(buyer, "id", None) or pending.get("user_id") or meta.get("user_id") or 0
        buyer_username = getattr(buyer, "username", None) or pending.get("username") or meta.get("username") or ""
        buyer_lang = get_effective_lang(int(buyer_id)) if buyer_id else "ru"
        if not buyer:
            buyer = SimpleNamespace(id=buyer_id, username=buyer_username or None, first_name="Клиент")

        pinfo = (
            pending.get("product_override")
            or get_product_info(prod_key, lang=buyer_lang)
            or {"title": prod_key, "amount": 0, "usdt": 0, "type": "other"}
        )
        admin_pinfo = (
            pending.get("product_override")
            or get_product_info(prod_key, lang="ru")
            or pinfo
        )
        is_test_order = bool(
            simulate_test
            or pinfo.get("is_test_price")
            or is_test_prices_active()
            or "тест" in str(provider_display or "").lower()
            or str(order_id).startswith("TEST_")
        )
        rub_price = float(pinfo.get("amount") or meta.get("rub_price") or 0)
        ptype = pinfo.get("type", "other")
        is_fulfilled = False
        tpl_hint = ""
        user_reply_markup = back_keyboard(buyer_lang)

        # 1. Автодоставка Stars
        if ptype == "stars":
            if is_test_order:
                is_fulfilled = True
            else:
                frag_res = await deliver_stars_via_fragment(target_user, int(pinfo.get("quantity", 50)))
                is_fulfilled = bool(frag_res.get("ok"))
            user_msg = (
                t(buyer_lang, "paid_stars_ok", title=html.escape(pinfo["title"]), target=html.escape(target_user))
                if is_fulfilled
                else t(buyer_lang, "paid_stars_manual", title=html.escape(pinfo["title"]))
            )
        # 2. Telegram Premium (Полуавтомат - админ оформляет вручную, до 24 ч при СБП)
        elif ptype == "premium":
            is_fulfilled = False
            is_sbp = ("сбп" in str(provider_display or "").lower()) or ("coinso" in str(provider_display or "").lower())
            prem_eta = t(buyer_lang, "paid_prem_sbp_eta" if is_sbp else "paid_prem_crypto_eta")
            user_msg = t(
                buyer_lang,
                "paid_order_accepted",
                order_id=order_id,
                title=html.escape(pinfo["title"]),
                target=html.escape(target_user),
                eta=prem_eta,
            )
        # 3. VPN (Выдача ключа + выбор устройства для фотоинструкции и ссылки)
        elif ptype == "vpn":
            months = int(pinfo.get("months") or 1)
            if is_test_order:
                vpn_key = "vless://test-demo-key-0000-0000@nl-ams.gumstars.test:443?security=reality&type=tcp#GumStars-Test-NL"
            else:
                vpn_key = bot_db.pop_vpn_key(months, str(order_id), int(buyer_id or 0))
            stock_after = bot_db.get_vpn_stock_counts()
            if vpn_key:
                _store_vpn_order_key(str(order_id), vpn_key)
                is_fulfilled = True
                tpl_hint = ""
                user_msg = t(
                    buyer_lang,
                    "paid_vpn_choose_os",
                    title=html.escape(pinfo["title"]),
                )
            else:
                is_fulfilled = False
                tpl_hint = "vpn"
                user_msg = t(
                    buyer_lang,
                    "paid_vpn_choose_os_manual",
                    order_id=order_id,
                    title=html.escape(pinfo["title"]),
                )
            user_reply_markup = _vpn_os_picker_keyboard(str(order_id), buyer_lang, include_back=True)
        # 4. eSIM / Подписки
        else:
            is_fulfilled = False
            if ptype == "esim":
                tpl_hint = "esim"
                eta_line = t(buyer_lang, "paid_esim_eta")
            elif ptype == "subscription":
                svc = pinfo.get("service", "")
                tpl_hint = "yt" if svc == "youtube" else ("sp" if svc == "spotify" else "nf")
                eta_key = "paid_yt_eta" if svc == "youtube" else ("paid_sp_eta" if svc == "spotify" else "paid_sub_eta")
                eta_line = t(buyer_lang, eta_key)
            else:
                eta_line = t(buyer_lang, "paid_other_eta")
            user_msg = t(
                buyer_lang,
                "paid_generic_accepted",
                order_id=order_id,
                title=html.escape(pinfo["title"]),
                eta=eta_line,
            )

        if buyer_id:
            try:
                await bot_obj.send_message(
                    chat_id=int(buyer_id),
                    text=user_msg,
                    reply_markup=user_reply_markup,
                    parse_mode="HTML",
                )
            except Exception as e:
                logger.warning("Notify buyer %s error: %s", buyer_id, e)

        extra_str = f"Получатель: {target_user}"
        if details:
            extra_str += f" | Данные клиента: {details}"
        if ptype == "vpn":
            m_cnt = int(pinfo.get("months") or 1)
            rem = stock_after.get(m_cnt, 0)
            if is_fulfilled:
                extra_str += f" | Автовыдача ключа + гайд (остаток {m_cnt} мес: {rem} шт.)"
            else:
                extra_str += f" | Гайд отправлен, склад пуст ({m_cnt} мес: 0 шт. - /addvpn)"
        amount_display = f"${pinfo.get('usdt', 0):.2f}" if float(pinfo.get("usdt") or 0) > 0 and is_test_order else (
            f"{int(rub_price)} ₽" if rub_price > 0 else f"${pinfo.get('usdt', 0):.2f}"
        )

        status_text = (
            "🧪 Тестовая автовыдача (без списания Gramix)"
            if (is_test_order and is_fulfilled)
            else ("✅ Автовыдача выполнена" if is_fulfilled else "⏳ Ожидает ручной выдачи")
        )
        await notify_admin_order(
            bot_obj=bot_obj,
            order_type=f"{'[ТЕСТ] ' if is_test_order else ''}ОПЛАЧЕНО ({provider_display})",
            product_title=admin_pinfo.get("title", prod_key),
            buyer=buyer,
            amount_str=amount_display,
            method=provider_display,
            status=status_text,
            extra=extra_str,
            order_id="" if is_fulfilled else order_id,
            buyer_id_override=int(buyer_id or 0),
            template_hint=tpl_hint,
        )

        if buyer_id:
            if not is_test_order:
                await _grant_referral_bonus_if_eligible(bot_obj, int(buyer_id), rub_price)
            bot_db.add_transaction(
                order_id=order_id,
                user_id=int(buyer_id),
                amount=float(pinfo.get("usdt", 0)) if is_test_order else (rub_price if rub_price > 0 else float(pinfo.get("usdt", 0))),
                provider=provider_display,
                status="completed" if is_fulfilled else "in_progress",
            )
        if not is_test_order:
            await publish_to_reviews_channel(order_id, admin_pinfo.get("title", prod_key), buyer, target_user, amount_display)


# === ВЕБХУКИ COINSO И XROCKET ===
async def handle_coinso_webhook(bot_obj: Bot, raw_body: bytes, headers: dict) -> tuple[int, dict]:
    if not is_coinso_configured():
        return 503, {"error": "Coinso not configured"}
    sig = ""
    for k, v in (headers or {}).items():
        if k.lower() == "x-signature":
            sig = str(v or "")
            break
    if not verify_coinso_signature(raw_body, sig):
        logger.warning("Coinso webhook invalid X-Signature")
        return 403, {"error": "Invalid signature"}

    try:
        data = json.loads(raw_body.decode("utf-8"))
    except Exception:
        return 400, {"error": "Invalid JSON"}

    # Игнорируем тестовые вебхуки!
    if data.get("test_mode") is True:
        logger.info("Coinso test_mode webhook ignored cleanly")
        return 200, {"ok": True, "ignored": "test_mode"}

    event = str(data.get("event") or "").lower()
    status = str(data.get("status") or "").lower()
    if event == "payment.success" or status in ("paid", "success", "completed"):
        order_id = str(data.get("custom") or "").strip()
        inv_id = str(data.get("invoice_id") or data.get("uuid") or "").strip()
        if not order_id and inv_id:
            meta = bot_db.get_order_meta_by_payment_id(inv_id)
            if meta:
                order_id = meta["order_id"]
        if order_id:
            if inv_id:
                st = await check_coinso_status(inv_id)
                if st.get("ok") and not st.get("is_paid"):
                    return 200, {"ok": True, "pending": True}
            asyncio.create_task(
                process_successful_gateway_payment(bot_obj, order_id, "СБП")
            )
    return 200, {"ok": True}


async def handle_xrocket_webhook(bot_obj: Bot, raw_body: bytes, headers: dict) -> tuple[int, dict]:
    if not is_xrocket_configured():
        return 503, {"error": "xRocket not configured"}
    sig = ""
    for k, v in (headers or {}).items():
        if k.lower() == "rocket-pay-signature":
            sig = str(v or "")
            break

    try:
        body = json.loads(raw_body.decode("utf-8"))
    except Exception:
        return 400, {"error": "Invalid JSON"}

    data = body.get("data") if isinstance(body, dict) and isinstance(body.get("data"), dict) else (body if isinstance(body, dict) else {})
    inv_id = str(data.get("id") or data.get("invoiceId") or "").strip()
    sig_ok = verify_xrocket_signature(raw_body, sig)

    payload_str = str(data.get("clientInvoiceId") or data.get("payload") or "")
    status = str(data.get("status") or body.get("status") or "").strip().lower()
    is_paid = status in ("paid", "completed", "success")

    # Если секрет вебхука не настроен или не совпал - обязательно перепроверяем статус счёта напрямую по API xRocket!
    if not sig_ok:
        if not inv_id:
            return 403, {"error": "Invalid signature"}
        chk = await check_xrocket_invoice(inv_id)
        if not chk.get("ok"):
            return 403, {"error": "Signature/API verification failed"}
        is_paid = bool(chk.get("is_paid"))
        payload_str = payload_str or str(chk.get("payload") or "")

    if is_paid:
        order_id = payload_str.split(":", 1)[0] if ":" in payload_str else payload_str.strip()
        if not order_id and inv_id:
            meta = bot_db.get_order_meta_by_payment_id(inv_id)
            if meta:
                order_id = meta["order_id"]
        if order_id:
            asyncio.create_task(
                process_successful_gateway_payment(bot_obj, order_id, "xRocket (USDT)")
            )
    return 200, {"ok": True}


# === 5. ПРОДАТЬ ЗВЁЗДЫ (ВЫКУП · ПОЛУАВТОМАТ) ===
def _is_valid_ton_address(addr: str) -> bool:
    clean = (addr or "").strip()
    return bool(re.fullmatch(r"(EQ|UQ|kQ|0Q)[A-Za-z0-9_-]{46}", clean))


@rt.message(F.text.in_(ALL_BTN_TEXTS["sell"]))
@rt.message(Command("sell"))
async def text_sell_stars(message: Message, state: FSMContext):
    await state.clear()
    lang = _event_lang(message)
    await state.set_state(SellStarsSteps.entering_amount)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⭐ 100", callback_data="sell_qty_100"),
                InlineKeyboardButton(text="⭐ 250", callback_data="sell_qty_250"),
                InlineKeyboardButton(text="⭐ 500", callback_data="sell_qty_500"),
                InlineKeyboardButton(text="⭐ 1000", callback_data="sell_qty_1000"),
            ],
            *([get_webapp_inline_button("sell", message.from_user.id, message.from_user.username or "", lang=lang)] if WEBAPP_URL else []),
            [InlineKeyboardButton(text=t(lang, "btn_cancel"), callback_data="back_to_menu")],
        ]
    )
    await send_section(
        message,
        "sell_stars",
        t(
            lang,
            "sell_intro",
            rate_usdt=SELL_STARS_RATE_USDT,
            rate_rub=SELL_STARS_RATE_RUB,
            min_s=SELL_STARS_MIN,
            max_s=SELL_STARS_MAX,
        ),
        kb,
        lang=lang,
    )


@rt.callback_query(SellStarsSteps.entering_amount, F.data.startswith("sell_qty_"))
async def sell_stars_preset_callback(callback: CallbackQuery, state: FSMContext):
    qty = int(callback.data.replace("sell_qty_", "", 1))
    await _proceed_sell_amount(callback, state, qty)
    await callback.answer()


@rt.message(SellStarsSteps.entering_amount)
async def sell_stars_text_amount(message: Message, state: FSMContext):
    lang = _event_lang(message)
    raw = (message.text or "").strip()
    if not re.fullmatch(r"\d+", raw):
        await message.answer(t(lang, "sell_bad_int"), parse_mode="HTML")
        return
    await _proceed_sell_amount(message, state, int(raw))


SELL_POPULAR_BANKS = ["Т-Банк", "Сбербанк", "Альфа-Банк", "ВТБ", "Озон Банк", "Яндекс Пэй"]


async def _proceed_sell_amount(event: Message | CallbackQuery, state: FSMContext, qty: int):
    lang = _event_lang(event)
    if qty < SELL_STARS_MIN or qty > SELL_STARS_MAX:
        err = t(lang, "sell_range_err", min_s=SELL_STARS_MIN, max_s=SELL_STARS_MAX)
        if isinstance(event, CallbackQuery):
            await event.answer(re.sub(r"<[^>]+>", "", err), show_alert=True)
        else:
            await event.answer(err, parse_mode="HTML")
        return

    payout_usdt = round(qty * SELL_STARS_RATE_USDT, 2)
    payout_rub = round(qty * SELL_STARS_RATE_RUB, 2)
    await state.update_data(sell_stars_qty=qty, sell_payout_usdt=payout_usdt, sell_payout_rub=payout_rub)
    await state.set_state(SellStarsSteps.choosing_method)
    text = t(lang, "sell_choose_method", qty=qty, rub=payout_rub, usdt=payout_usdt)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t(lang, "sell_method_sbp_btn", rub=payout_rub), callback_data="sell_method_sbp")],
            [InlineKeyboardButton(text=t(lang, "sell_method_usdt_btn", usdt=payout_usdt), callback_data="sell_method_usdt")],
            [InlineKeyboardButton(text=t(lang, "btn_cancel"), callback_data="back_to_menu")],
        ]
    )
    if isinstance(event, CallbackQuery):
        await safe_edit(event, text, kb)
    else:
        await event.answer(text, reply_markup=kb, parse_mode="HTML")


@rt.callback_query(SellStarsSteps.choosing_method, F.data == "sell_method_usdt")
async def sell_method_usdt_callback(callback: CallbackQuery, state: FSMContext):
    lang = _event_lang(callback)
    data = await state.get_data()
    qty = int(data.get("sell_stars_qty", 100))
    payout_usdt = float(data.get("sell_payout_usdt", round(qty * SELL_STARS_RATE_USDT, 2)))
    await state.update_data(sell_payout_method="usdt", sell_bank="", sell_card="")
    await state.set_state(SellStarsSteps.entering_wallet)
    text = t(lang, "sell_ask_wallet", qty=qty, usdt=payout_usdt)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "btn_cancel"), callback_data="back_to_menu")]])
    await safe_edit(callback, text, kb)
    await callback.answer()


@rt.callback_query(SellStarsSteps.choosing_method, F.data == "sell_method_sbp")
async def sell_method_sbp_callback(callback: CallbackQuery, state: FSMContext):
    lang = _event_lang(callback)
    data = await state.get_data()
    qty = int(data.get("sell_stars_qty", 100))
    payout_rub = float(data.get("sell_payout_rub", round(qty * SELL_STARS_RATE_RUB, 2)))
    await state.update_data(sell_payout_method="sbp", sell_wallet="")
    await state.set_state(SellStarsSteps.entering_bank)
    text = t(lang, "sell_ask_sbp_bank", qty=qty, rub=payout_rub)
    bank_rows = []
    for i in range(0, len(SELL_POPULAR_BANKS), 2):
        row = [
            InlineKeyboardButton(text=f"🏦 {b}", callback_data=f"sell_bank_{idx}")
            for idx, b in enumerate(SELL_POPULAR_BANKS[i:i + 2], start=i)
        ]
        bank_rows.append(row)
    bank_rows.append([InlineKeyboardButton(text=t(lang, "btn_cancel"), callback_data="back_to_menu")])
    await safe_edit(callback, text, InlineKeyboardMarkup(inline_keyboard=bank_rows))
    await callback.answer()


async def _proceed_sell_bank(event: Message | CallbackQuery, state: FSMContext, bank_name: str):
    lang = _event_lang(event)
    await state.update_data(sell_bank=bank_name.strip())
    await state.set_state(SellStarsSteps.entering_card)
    text = t(lang, "sell_ask_sbp_card", bank=html.escape(bank_name.strip()))
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t(lang, "sell_card_skip_btn"), callback_data="sell_card_skip")],
            [InlineKeyboardButton(text=t(lang, "btn_cancel"), callback_data="back_to_menu")],
        ]
    )
    if isinstance(event, CallbackQuery):
        await safe_edit(event, text, kb)
    else:
        await event.answer(text, reply_markup=kb, parse_mode="HTML")


@rt.callback_query(SellStarsSteps.entering_bank, F.data.startswith("sell_bank_"))
async def sell_stars_bank_callback(callback: CallbackQuery, state: FSMContext):
    try:
        idx = int(callback.data.replace("sell_bank_", "", 1))
        bank_name = SELL_POPULAR_BANKS[idx]
    except Exception:
        await callback.answer("❌", show_alert=False)
        return
    await _proceed_sell_bank(callback, state, bank_name)
    await callback.answer()


@rt.message(SellStarsSteps.entering_bank)
async def sell_stars_bank_input(message: Message, state: FSMContext):
    lang = _event_lang(message)
    bank_name = (message.text or "").strip()
    if len(bank_name) < 2:
        await message.answer(t(lang, "api_sell_bad_sbp_bank"), parse_mode="HTML")
        return
    await _proceed_sell_bank(message, state, bank_name)


async def _prompt_sell_phone(target_msg: Message, state: FSMContext, lang: str):
    await state.set_state(SellStarsSteps.sharing_phone)
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t(lang, "sell_share_contact_btn"), request_contact=True)],
            [KeyboardButton(text=btn_text(lang, "menu"))],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await target_msg.answer(t(lang, "sell_share_contact_text"), reply_markup=kb, parse_mode="HTML")


@rt.callback_query(SellStarsSteps.entering_card, F.data == "sell_card_skip")
async def sell_stars_card_skip_callback(callback: CallbackQuery, state: FSMContext):
    lang = _event_lang(callback)
    await state.update_data(sell_card="")
    await callback.answer()
    await _prompt_sell_phone(callback.message, state, lang)


@rt.message(SellStarsSteps.entering_card)
async def sell_stars_card_input(message: Message, state: FSMContext):
    lang = _event_lang(message)
    raw = (message.text or "").strip()
    digits = re.sub(r"[\s\-]+", "", raw)
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        await message.answer(t(lang, "sell_bad_card"), parse_mode="HTML")
        return
    await state.update_data(sell_card=digits)
    await _prompt_sell_phone(message, state, lang)


@rt.message(SellStarsSteps.entering_wallet)
async def sell_stars_wallet_input(message: Message, state: FSMContext):
    lang = _event_lang(message)
    wallet = (message.text or "").strip()
    if not _is_valid_ton_address(wallet):
        await message.answer(t(lang, "sell_bad_wallet"), parse_mode="HTML")
        return
    await state.update_data(sell_wallet=wallet, sell_payout_method="usdt")
    await _prompt_sell_phone(message, state, lang)


async def _finalize_sell_request(message: Message, state: FSMContext, phone: str):
    lang = _event_lang(message)
    data = await state.get_data()
    qty = int(data.get("sell_stars_qty", 100))
    method = str(data.get("sell_payout_method") or "usdt").lower()
    payout_usdt = float(data.get("sell_payout_usdt", round(qty * SELL_STARS_RATE_USDT, 2)))
    payout_rub = float(data.get("sell_payout_rub", round(qty * SELL_STARS_RATE_RUB, 2)))
    wallet = str(data.get("sell_wallet") or "")
    bank_name = str(data.get("sell_bank") or "")
    card_number = str(data.get("sell_card") or "")
    await state.clear()

    req_id = f"SELL_{uuid.uuid4().hex[:8].upper()}"
    if method == "sbp":
        bot_db.create_sell_request(
            request_id=req_id,
            user_id=message.from_user.id,
            username=message.from_user.username or "",
            phone=phone,
            stars_amount=qty,
            payout_usdt=0.0,
            ton_wallet="",
            payout_method="sbp",
            payout_rub=payout_rub,
            bank_name=bank_name,
            card_number=card_number,
        )
        invoice_desc = t(lang, "sell_invoice_desc_sbp", rub=payout_rub, bank=bank_name[:18], req_id=req_id)
    else:
        bot_db.create_sell_request(
            request_id=req_id,
            user_id=message.from_user.id,
            username=message.from_user.username or "",
            phone=phone,
            stars_amount=qty,
            payout_usdt=payout_usdt,
            ton_wallet=wallet,
            payout_method="usdt",
            payout_rub=0.0,
        )
        invoice_desc = t(lang, "sell_invoice_desc", usdt=payout_usdt, wallet=wallet[:12], req_id=req_id)

    await message.answer(
        t(lang, "sell_invoice_sent"),
        reply_markup=get_main_reply_keyboard(message.from_user.id, message.from_user.username or "", lang=lang),
    )
    await message.bot.send_invoice(
        chat_id=message.chat.id,
        title=t(lang, "sell_invoice_title", qty=qty),
        description=invoice_desc,
        payload=f"sell_stars:{req_id}",
        currency="XTR",
        prices=[LabeledPrice(label=f"{qty} Telegram Stars", amount=qty)],
    )


@rt.message(SellStarsSteps.sharing_phone, F.contact)
async def sell_stars_contact_received(message: Message, state: FSMContext):
    lang = _event_lang(message)
    contact = message.contact
    if not contact or (contact.user_id and contact.user_id != message.from_user.id):
        await message.answer(t(lang, "sell_bad_contact"))
        return
    await _finalize_sell_request(message, state, contact.phone_number or "")


@rt.message(SellStarsSteps.sharing_phone)
async def sell_stars_phone_text_received(message: Message, state: FSMContext):
    lang = _event_lang(message)
    raw = (message.text or "").strip()
    digits = re.sub(r"\D", "", raw)
    if not (10 <= len(digits) <= 15):
        await message.answer(t(lang, "sell_bad_phone"), parse_mode="HTML")
        return
    clean_phone = raw if raw.startswith("+") else f"+{digits}"
    await _finalize_sell_request(message, state, clean_phone)


# === ОПЛАТА XTR (TELEGRAM STARS) ===
@rt.pre_checkout_query()
async def pre_checkout_handler(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)


@rt.message(F.successful_payment)
async def successful_payment_handler(message: Message):
    payment_info = message.successful_payment
    payload = payment_info.invoice_payload or ""
    buyer = message.from_user
    lang = _event_lang(message)

    if payload.startswith("sell_stars:"):
        req_id = payload.split(":", 1)[1]
        charge_id = payment_info.telegram_payment_charge_id or ""
        bot_db.mark_sell_stars_received(req_id, charge_id)
        req = bot_db.get_sell_request(req_id) or {}
        stars_amt = req.get("stars_amount") or payment_info.total_amount
        payout_method = (req.get("payout_method") or "usdt").lower()
        phone = req.get("phone") or "-"

        buyer_label = f"@{buyer.username}" if buyer.username else html.escape(buyer.first_name or "Клиент")
        if payout_method == "sbp":
            payout_rub = req.get("payout_rub") or round(stars_amt * SELL_STARS_RATE_RUB, 2)
            bank_name = req.get("bank_name") or "-"
            card_num = req.get("card_number") or "—"
            bot_db.add_transaction(
                order_id=req_id,
                user_id=buyer.id,
                amount=stars_amt,
                provider="Выкуп Stars -> СБП / Карта",
                status="in_progress",
            )
            await message.answer(
                t(
                    lang,
                    "sell_stars_received_sbp",
                    req_id=req_id,
                    stars=stars_amt,
                    rub=payout_rub,
                    bank=html.escape(bank_name),
                    card=html.escape(card_num),
                    phone=html.escape(phone),
                ),
                reply_markup=get_main_reply_keyboard(buyer.id, buyer.username or "", lang=lang),
                parse_mode="HTML",
            )
            admin_text = (
                f"<b>💸 [ВЫКУП ЗВЁЗД · СБП/КАРТА] ЗАЯВКА #{req_id}</b>\n\n"
                f"<blockquote>"
                f"👤 <b>Продавец:</b> {buyer_label} (ID: <code>{buyer.id}</code>)\n"
                f"⭐ <b>Получено в бота:</b> <b>{stars_amt} ⭐</b>\n"
                f"💰 <b>Выплатить:</b> <b>{payout_rub} ₽</b>\n"
                f"🏦 <b>Банк:</b> <b>{html.escape(bank_name)}</b>\n"
                f"💳 <b>Карта:</b> <code>{html.escape(card_num)}</code>\n"
                f"📱 <b>Телефон (СБП):</b> <code>{html.escape(phone)}</code>"
                f"</blockquote>\n\n"
                f"<i>После перевода нажмите кнопку ниже:</i>"
            )
            paid_btn_text = "💸 Выплата СБП / на карту отправлена"
        else:
            payout_usdt = req.get("payout_usdt") or round(stars_amt * SELL_STARS_RATE_USDT, 2)
            wallet = req.get("ton_wallet") or "-"
            bot_db.add_transaction(
                order_id=req_id,
                user_id=buyer.id,
                amount=stars_amt,
                provider="Выкуп Stars -> USDT",
                status="in_progress",
            )
            await message.answer(
                t(
                    lang,
                    "sell_stars_received",
                    req_id=req_id,
                    stars=stars_amt,
                    usdt=payout_usdt,
                    wallet=html.escape(wallet),
                ),
                reply_markup=get_main_reply_keyboard(buyer.id, buyer.username or "", lang=lang),
                parse_mode="HTML",
            )
            admin_text = (
                f"<b>💸 [ВЫКУП ЗВЁЗД · USDT] ЗАЯВКА #{req_id}</b>\n\n"
                f"<blockquote>"
                f"👤 <b>Продавец:</b> {buyer_label} (ID: <code>{buyer.id}</code>)\n"
                f"📱 <b>Телефон:</b> <code>{html.escape(phone)}</code>\n"
                f"⭐ <b>Получено в бота:</b> <b>{stars_amt} ⭐</b>\n"
                f"💰 <b>Выплатить:</b> <b>{payout_usdt} USDT</b>\n"
                f"👛 <b>Кошелёк (TON):</b> <code>{html.escape(wallet)}</code>"
                f"</blockquote>\n\n"
                f"<i>После перевода USDT нажмите кнопку ниже:</i>"
            )
            paid_btn_text = "💸 Выплата USDT отправлена"

        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=paid_btn_text, callback_data=f"admin_sell_paid_{req_id}")],
                [InlineKeyboardButton(text="✉️ Написать продавцу", callback_data=f"admin_reply_{buyer.id}_{req_id}")],
            ]
        )
        for aid in list(set([ADMIN_ID] + ADMIN_IDS)):
            try:
                await message.bot.send_message(aid, admin_text, reply_markup=kb, parse_mode="HTML")
            except Exception:
                pass
        return

    ord_id = f"STAR_{message.message_id}_{random.randint(100, 999)}"
    bot_db.add_transaction(
        order_id=ord_id,
        user_id=buyer.id,
        amount=payment_info.total_amount,
        provider="Telegram Stars",
        status="completed",
    )
    await message.answer(
        t(lang, "xtr_paid_generic", amt=payment_info.total_amount, order_id=ord_id),
        reply_markup=get_main_reply_keyboard(buyer.id, buyer.username or "", lang=lang),
        parse_mode="HTML",
    )


# === ПРОФИЛЬ, ЗАКАЗЫ, ОТЗЫВЫ, РЕФЕРАЛЫ, ПОДДЕРЖКА, ПРОЧЕЕ ===
@rt.message(F.text.in_(ALL_BTN_TEXTS["orders"]))
@rt.message(Command("orders"))
async def text_orders(message: Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    lang = _event_lang(message)
    stats = bot_db.get_user_orders_stats(user_id)
    orders_list = bot_db.get_user_orders(user_id)
    if not orders_list:
        orders_text = t(lang, "orders_empty")
    else:
        items = []
        for o in orders_list[:8]:
            oid, amt, prov, st = o[0], o[1], o[2], str(o[3]).lower()
            icon = "🟢" if st in ("completed", "paid", "success") else ("🔵" if st in ("in_progress", "pending") else "🔴")
            items.append(f"• {icon} <b>#{html.escape(str(oid))}</b> - {amt} ({html.escape(str(prov))})")
        orders_text = "\n".join(items)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=t(lang, "orders_btn_prog", n=stats["in_progress"]), callback_data="orders_in_progress"),
                InlineKeyboardButton(text=t(lang, "orders_btn_comp", n=stats["completed"]), callback_data="orders_completed"),
            ],
            [InlineKeyboardButton(text=t(lang, "orders_btn_canc", n=stats["cancelled"]), callback_data="orders_cancelled")],
            [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
        ]
    )
    await send_section(
        message,
        "orders",
        f"{t(lang, 'orders_title')}\n\n<blockquote>{orders_text}</blockquote>",
        kb,
        lang=lang,
    )


@rt.callback_query(F.data.in_({"my_orders", "orders_in_progress", "orders_completed", "orders_cancelled"}))
async def my_orders_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    lang = _event_lang(callback)
    stats = bot_db.get_user_orders_stats(user_id)
    fmap = {"orders_in_progress": "in_progress", "orders_completed": "completed", "orders_cancelled": "cancelled"}
    orders_list = bot_db.get_user_orders(user_id, status=fmap.get(callback.data))
    if not orders_list:
        orders_text = t(lang, "orders_cat_empty")
    else:
        items = []
        for o in orders_list[:10]:
            oid, amt, prov, st = o[0], o[1], o[2], str(o[3]).lower()
            icon = "🟢" if st in ("completed", "paid", "success") else ("🔵" if st in ("in_progress", "pending") else "🔴")
            items.append(f"• {icon} <b>#{html.escape(str(oid))}</b> - {amt} ({html.escape(str(prov))})")
        orders_text = "\n".join(items)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=t(lang, "orders_btn_prog", n=stats["in_progress"]), callback_data="orders_in_progress"),
                InlineKeyboardButton(text=t(lang, "orders_btn_comp", n=stats["completed"]), callback_data="orders_completed"),
            ],
            [InlineKeyboardButton(text=t(lang, "orders_btn_canc", n=stats["cancelled"]), callback_data="orders_cancelled")],
            [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
        ]
    )
    await safe_edit(callback, f"{t(lang, 'orders_my_title')}\n\n<blockquote>{orders_text}</blockquote>", kb)
    await callback.answer()


@rt.message(F.text.in_(ALL_BTN_TEXTS["profile"]))
async def text_profile(message: Message, state: FSMContext):
    await state.clear()
    await _send_profile(message, message.from_user, via_section=True)


@rt.callback_query(F.data == "profile")
async def profile_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await _send_profile(callback, callback.from_user, via_section=False)
    await callback.answer()


async def _send_profile(event: Message | CallbackQuery, user, via_section: bool):
    uid = user.id
    lang = get_effective_lang(uid, getattr(user, "language_code", "") or "")
    uname = html.escape(user.first_name or t(lang, "friend_default"))
    orders = bot_db.get_user_orders(uid)
    total_spent = sum(float(o[1] or 0) for o in orders if str(o[3]).lower() in ("completed", "paid", "success"))
    active = sum(1 for o in orders if str(o[3]).lower() in ("in_progress", "pending"))
    text = t(
        lang,
        "profile_text",
        name=uname,
        uid=uid,
        lang_label=LANG_LABELS.get(lang, LANG_LABELS["ru"]),
        balance=get_balance(uid),
        total=len(orders),
        active=active,
        spent=total_spent,
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t(lang, "btn_my_orders"), callback_data="my_orders")],
            [InlineKeyboardButton(text=t(lang, "btn_ref_sys"), callback_data="ref")],
            [InlineKeyboardButton(text=t(lang, "btn_lang"), callback_data="open_lang_menu")],
            [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
        ]
    )
    if via_section:
        await send_section(event, "profile", text, kb, lang=lang)
    else:
        await safe_edit(event, text, kb)


@rt.message(F.text.in_(ALL_BTN_TEXTS["reviews"]))
async def text_reviews(message: Message, state: FSMContext):
    await state.clear()
    lang = _event_lang(message)
    raw_ch = REVIEW_CHANNEL_ID.strip()
    channel_url = f"https://t.me/{raw_ch.lstrip('@')}" if raw_ch and not raw_ch.startswith("-") else "https://t.me/GumStars"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t(lang, "btn_reviews_channel"), url=channel_url)],
            [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
        ]
    )
    await send_section(
        message,
        "reviews",
        t(lang, "reviews_text"),
        kb,
        lang=lang,
    )


@rt.message(F.text.in_(ALL_BTN_TEXTS["referrals"]))
async def text_ref(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    lang = _event_lang(message)
    bot_username = (await message.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{uid}"
    text = t(
        lang,
        "ref_section_text",
        bonus=REFERRAL_BONUS,
        min_amt=REFERRAL_MIN_AMOUNT,
        ref_link=ref_link,
        count=get_referrals_count(uid),
        balance=get_balance(uid),
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t(lang, "ref_btn_top"), callback_data="ref_leaderboard")],
            [InlineKeyboardButton(text=t(lang, "ref_btn_list"), callback_data="my_referrals_list")],
            [InlineKeyboardButton(text=t(lang, "ref_btn_withdraw"), callback_data="withdraw_stars")],
            [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
        ]
    )
    await send_section(message, "referrals", text, kb, lang=lang)


@rt.callback_query(F.data == "ref")
async def ref_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    uid = callback.from_user.id
    lang = _event_lang(callback)
    bot_username = (await callback.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{uid}"
    text = t(
        lang,
        "ref_cb_text",
        ref_link=ref_link,
        count=get_referrals_count(uid),
        balance=get_balance(uid),
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t(lang, "ref_btn_top"), callback_data="ref_leaderboard")],
            [InlineKeyboardButton(text=t(lang, "ref_btn_list"), callback_data="my_referrals_list")],
            [InlineKeyboardButton(text=t(lang, "ref_btn_withdraw"), callback_data="withdraw_stars")],
            [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
        ]
    )
    await safe_edit(callback, text, kb)
    await callback.answer()


@rt.callback_query(F.data == "ref_leaderboard")
async def ref_leaderboard_callback(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = _event_lang(callback)
    top_users = bot_db.get_top_referrers(10)
    lines = [t(lang, "ref_top_title")]
    if not top_users:
        lines.append(t(lang, "ref_top_empty"))
    else:
        for idx, (ref_id, cnt) in enumerate(top_users, 1):
            s = str(ref_id)
            masked = s[:4] + "***" if len(s) >= 6 else s
            you_tag = t(lang, "ref_top_you") if ref_id == uid else ""
            lines.append(f"{idx}. <code>ID {masked}</code>{you_tag} - <b>{t(lang, 'ref_top_cnt', cnt=cnt)}</b>")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "btn_back_arrow"), callback_data="ref")]])
    await safe_edit(callback, "\n".join(lines), kb)
    await callback.answer()


@rt.callback_query(F.data == "my_referrals_list")
async def my_referrals_list_callback(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = _event_lang(callback)
    ref_ids = bot_db.get_referrals_list(uid)
    lines = [t(lang, "ref_list_title", n=len(ref_ids))]
    for idx, r_id in enumerate(ref_ids[:20], 1):
        st = f"✅ +{REFERRAL_BONUS} ⭐" if bot_db.has_received_bonus_for(r_id) else t(lang, "ref_list_wait")
        lines.append(f"{idx}. <code>ID {str(r_id)[:4]}***</code> - {st}")
    if not ref_ids:
        lines.append(t(lang, "ref_list_empty"))
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "btn_back_arrow"), callback_data="ref")]])
    await safe_edit(callback, "\n".join(lines), kb)
    await callback.answer()


@rt.callback_query(F.data == "withdraw_stars")
async def withdraw_stars_callback(callback: CallbackQuery, state: FSMContext):
    lang = _event_lang(callback)
    bal = get_balance(callback.from_user.id)
    await state.set_state(WithdrawState.waiting_for_amount)
    await safe_edit(
        callback,
        t(lang, "withdraw_text", bal=bal, min_w=MIN_WITHDRAW),
        InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "btn_cancel"), callback_data="back_to_menu")]]),
    )
    await callback.answer()


@rt.message(WithdrawState.waiting_for_amount)
async def process_withdraw_amount(message: Message, state: FSMContext):
    lang = _event_lang(message)
    raw = (message.text or "").strip()
    if not re.fullmatch(r"\d+", raw):
        await message.answer(t(lang, "withdraw_bad_int"))
        return
    amt = int(raw)
    bal = get_balance(message.from_user.id)
    if amt < MIN_WITHDRAW or amt > bal:
        await message.answer(t(lang, "withdraw_range", min_w=MIN_WITHDRAW, bal=bal))
        return
    set_balance(message.from_user.id, bal - amt)
    await state.clear()
    await message.answer(
        t(lang, "withdraw_ok", amt=amt),
        reply_markup=get_main_reply_keyboard(message.from_user.id, message.from_user.username or "", lang=lang),
        parse_mode="HTML",
    )
    for aid in list(set([ADMIN_ID] + ADMIN_IDS)):
        try:
            await message.bot.send_message(
                aid,
                f"📤 <b>Заявка на вывод реф. звёзд:</b> <b>{amt} ⭐</b> от @{message.from_user.username or message.from_user.id} (ID: <code>{message.from_user.id}</code>)",
                parse_mode="HTML",
            )
        except Exception:
            pass


@rt.message(F.text.in_(ALL_BTN_TEXTS["support"]))
@rt.message(Command("more"))
@rt.message(Command("other"))
@rt.message(Command("docs"))
@rt.message(Command("contacts"))
async def text_support_and_other(message: Message, state: FSMContext):
    lang = _event_lang(message)
    await state.set_state(UserStates.waiting_for_support)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t(lang, "btn_support_dm"), url="https://t.me/bull9bull")],
            [InlineKeyboardButton(text=t(lang, "btn_oferta"), url=TERMS_URL)],
            [InlineKeyboardButton(text=t(lang, "btn_privacy"), url=PRIVACY_URL)],
            [InlineKeyboardButton(text=t(lang, "btn_refund"), url=REFUND_URL)],
            [InlineKeyboardButton(text=t(lang, "btn_back_menu"), callback_data="back_to_menu")],
        ]
    )
    await send_section(
        message,
        "support",
        t(lang, "support_text"),
        kb,
        lang=lang,
    )


@rt.callback_query(F.data.in_({"open_other_menu", "show_contacts_only"}))
async def open_other_callback(callback: CallbackQuery):
    lang = _event_lang(callback)
    await safe_edit(
        callback,
        t(lang, "contacts_text"),
        get_other_inline_keyboard(lang),
    )
    await callback.answer()


@rt.message(Command("privacy"))
@rt.message(Command("policy"))
@rt.message(Command("refund"))
@rt.message(Command("terms"))
@rt.message(Command("oferta"))
async def cmd_docs_teleg(message: Message, command: CommandObject = None):
    if is_admin(message.from_user.id) and command and (command.args or "").strip():
        await cmd_refund_stars(message, command)
        return
    lang = _event_lang(message)
    await message.answer(
        t(lang, "docs_title"),
        reply_markup=get_other_inline_keyboard(lang),
        parse_mode="HTML",
    )


@rt.message(UserStates.waiting_for_support)
async def process_support_message(message: Message, state: FSMContext):
    uid = message.from_user.id
    lang = _event_lang(message)
    uname = f"@{message.from_user.username}" if message.from_user.username else "без юзернейма"
    body = html.escape(message.text or message.caption or "[вложение]")
    admin_text = (
        f"<b>🛟 Обращение в поддержку</b>\n\n"
        f"<blockquote><b>От:</b> {html.escape(message.from_user.first_name or '')} ({uname})\n"
        f"<b>ID:</b> <code>{uid}</code>\n"
        f"<b>Текст:</b>\n{body}</blockquote>\n\n"
        f"💬 Ответить: <code>/reply {uid} ваш текст</code>"
    )
    for aid in list(set([ADMIN_ID] + ADMIN_IDS)):
        try:
            await message.bot.send_message(aid, admin_text, parse_mode="HTML")
            if not message.text:
                await message.copy_to(aid)
        except Exception:
            pass
    await message.answer(
        t(lang, "support_sent"),
        reply_markup=get_main_reply_keyboard(uid, message.from_user.username or "", lang=lang),
    )
    await state.clear()
