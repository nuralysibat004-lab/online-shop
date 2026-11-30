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
from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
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
    get_esim_products_by_country,
    get_product_info,
)
from config import (
    ADMIN_PASSWORD,
    ALLOWED_ADMIN_IDS,
    CRYPTO_BOT_TOKEN,
    DATABASE,
    FEE_COINSO_PCT,
    FEE_CRYPTOBOT_PCT,
    FEE_XROCKET_PCT,
    FRAGMENT_API_KEY,
    GRAMIX_API_KEY,
    MIN_COINSO_SBP_RUB,
    REVIEW_CHANNEL_ID,
    SELL_STARS_MAX,
    SELL_STARS_MIN,
    SELL_STARS_RATE_RUB,
    SELL_STARS_RATE_USDT,
    TOKEN,
    WEBAPP_URL,
    calc_gateway_rub,
    calc_gateway_usdt,
    is_test_prices_active,
    set_runtime_test_mode,
)
from db import BotDB
from payments import (
    build_ton_direct_payment,
    check_coinso_status,
    check_ton_direct_transfer,
    check_xrocket_invoice,
    create_coinso_payment,
    create_xrocket_invoice,
    generate_ton_qr_png,
    get_ton_usd_rate,
    is_coinso_configured,
    is_ton_direct_configured,
    is_xrocket_configured,
    verify_coinso_signature,
    verify_xrocket_signature,
)

logger = logging.getLogger(__name__)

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

OFERTA_URL = os.getenv(
    "OFERTA_URL",
    "https://telegra.ph/Publichnaya-oferta-i-Politika-vozvrata-GumStars-11-30",
).strip()
DOCS_URL = os.getenv(
    "DOCS_URL",
    "https://telegra.ph/Dokumenty-servisa-i-Politika-konfidencialnosti-GumStars-11-30",
).strip()


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID or user_id in ADMIN_IDS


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
    entering_wallet = State()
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
            await bot_obj.send_message(
                referrer_id,
                f"🎉 <b>Реферальный бонус!</b>\n\n"
                f"<blockquote>Ваш приглашённый друг совершил покупку на сумму от {REFERRAL_MIN_AMOUNT} ₽!\n"
                f"Вам начислено <b>+{REFERRAL_BONUS} ⭐</b> на баланс.</blockquote>",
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


def get_banner(name: str):
    try:
        db_file_id = bot_db.get_banner(name)
        if db_file_id:
            return db_file_id
    except Exception:
        pass
    banners = load_banners()
    if name in banners and banners[name]:
        return banners[name]
    for folder in ["images", "public/images", "."]:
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
        ADMIN_PASSWORD and len(parts) >= 3 and parts[2] == ADMIN_PASSWORD
    )
    if not allowed:
        return

    if len(parts) < 2:
        sections_list = "\n".join(
            [f"• <code>/banner {k}</code> — {v}" for k, v in SECTION_NAMES_RU.items()]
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

    save_banner_file_id(target_sec, photo_obj.file_id)
    await message.answer(
        f"✅ <b>Баннер для «{SECTION_NAMES_RU[target_sec]}» сохранён в облачную БД!</b>",
        parse_mode="HTML",
    )


@rt.message(Command("banners"))
async def cmd_banners_status(message: Message):
    if not is_admin(message.from_user.id):
        return
    lines = ["<b>📊 Статус баннеров разделов</b>\n"]
    for key, title in SECTION_NAMES_RU.items():
        status = "✅ Установлен" if get_banner(key) else "❌ Не установлен"
        lines.append(f"• {title}: {status} (<code>/banner {key}</code>)")
    await message.answer("\n".join(lines), parse_mode="HTML")


@rt.message(Command("debug_pay"))
async def cmd_debug_pay(message: Message):
    """Диагностика платёжных шлюзов для администратора."""
    if not is_admin(message.from_user.id):
        return
    status_msg = await message.answer("🔍 Проверяем платёжные шлюзы...")
    xr_res = await create_xrocket_invoice(1.0, "USDT", "GumStars test invoice", f"TEST_{uuid.uuid4().hex[:6]}") if is_xrocket_configured() else {"ok": False, "error": "XROCKET_API_KEY не задан"}
    ton_rate = await get_ton_usd_rate("GRAM") if is_ton_direct_configured() else 0.0
    cbot_status = "✅ Подключён" if cryptopay is not None else "❌ CRYPTO_BOT_TOKEN не задан"
    coinso_status = "✅ Настроен" if is_coinso_configured() else "⏸ Не задан (COINSO_PROJECT_ID / COINSO_SECRET_KEY)"
    xr_status = (
        f"✅ Работает ({xr_res.get('api_mode', 'api')})"
        if xr_res.get("ok")
        else f"❌ Ошибка: {xr_res.get('error', 'unknown')}"
    )
    ton_status = f"✅ Кошелёк задан (1 GRAM ≈ ${ton_rate:.3f})" if is_ton_direct_configured() else "❌ TON_WALLET_ADDRESS не задан"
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


async def send_section(
    event: Message | CallbackQuery,
    banner_name: str,
    caption: str,
    reply_markup=None,
):
    banner = get_banner(banner_name)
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


def make_webapp_auth_params(user_id: int | None = None, username: str = "") -> str:
    if not user_id:
        return ""
    clean_un = (username or "").strip().lstrip("@")
    if not TOKEN:
        return f"&uid={int(user_id)}&un={urllib.parse.quote(clean_un)}"
    msg = f"gs:{int(user_id)}:{clean_un}".encode("utf-8")
    key = hashlib.sha256(f"GumStarsWebApp:{TOKEN}".encode("utf-8")).digest()
    sig = hmac.new(key, msg, hashlib.sha256).hexdigest()[:32]
    return f"&uid={int(user_id)}&un={urllib.parse.quote(clean_un)}&sig={sig}"


def _reply_webapp_btn(label: str, tab: str, user_id: int | None = None, username: str = "") -> KeyboardButton:
    if WEBAPP_URL:
        auth_q = make_webapp_auth_params(user_id, username)
        return KeyboardButton(text=label, web_app=WebAppInfo(url=f"{WEBAPP_URL}/webapp?tab={tab}&single=1{auth_q}"))
    return KeyboardButton(text=label)


def get_main_reply_keyboard(user_id: int | None = None, username: str = ""):
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="⭐ Звёзды и Premium"),
                _reply_webapp_btn("🛡 VPN", "vpn", user_id, username),
            ],
            [
                _reply_webapp_btn("🌍 eSIM", "esim", user_id, username),
                _reply_webapp_btn("🎬 Подписки", "subs", user_id, username),
            ],
            [
                _reply_webapp_btn("💸 Продать звёзды", "sell", user_id, username),
                KeyboardButton(text="📦 История заказов"),
            ],
            [
                KeyboardButton(text="👤 Профиль"),
                KeyboardButton(text="👥 Рефералы"),
            ],
            [
                KeyboardButton(text="💬 Отзывы"),
                KeyboardButton(text="🛟 Поддержка & Прочее"),
            ],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите раздел 👇",
    )


def get_webapp_inline_button(section: str = "", user_id: int | None = None, username: str = "") -> list[InlineKeyboardButton]:
    if not WEBAPP_URL or not section:
        return []
    labels = {
        "vpn": "🛡 Открыть Mini App · VPN",
        "esim": "🌍 Открыть Mini App · eSIM",
        "subs": "🎬 Открыть Mini App · Подписки",
        "sell": "💸 Открыть Mini App · Выкуп ⭐",
    }
    label = labels.get(section)
    if not label:
        return []
    auth_q = make_webapp_auth_params(user_id, username)
    url = f"{WEBAPP_URL}/webapp?tab={section}&single=1{auth_q}"
    return [InlineKeyboardButton(text=label, web_app=WebAppInfo(url=url))]


def back_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")]]
    )


def get_other_inline_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📑 Публичная оферта", url=OFERTA_URL)],
            [InlineKeyboardButton(text="📄 Документы сервиса", url=DOCS_URL)],
            [InlineKeyboardButton(text="📬 Контакты поддержки", callback_data="show_contacts_only")],
            [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
        ]
    )


def _format_menu_caption(user_name: str, balance: int, ref_link: str | None = None) -> str:
    header = (
        f"✨ <b>Добро пожаловать в GumStars, {user_name}!</b>\n"
        f"Магазин Telegram Stars, Premium, VPN, eSIM и цифровых подписок.\n\n"
    )
    methods_active = ["CryptoBot", "TON/USDT/GRAM"]
    if is_coinso_configured():
        methods_active.insert(0, "СБП / Карты РФ")
    if is_xrocket_configured():
        methods_active.append("xRocket")
    methods_str = ", ".join(methods_active)

    if ref_link:
        info_block = (
            f"<blockquote>"
            f"⭐ <b>Ваш баланс:</b> <b>{balance}</b> звёзд\n"
            f"🎁 <b>Бонус +{REFERRAL_BONUS} ⭐</b> за первую покупку друга от {REFERRAL_MIN_AMOUNT} ₽\n"
            f"🔗 <b>Реф-ссылка:</b> <code>{ref_link}</code>"
            f"</blockquote>\n\n"
        )
    else:
        info_block = (
            f"<blockquote>"
            f"⭐ <b>Ваш баланс:</b> <b>{balance}</b> звёзд\n"
            f"💳 <b>Способы оплаты:</b> {methods_str}"
            f"</blockquote>\n\n"
        )
    footer = "Откройте удобный Mini App или выберите нужный раздел в меню ниже 👇"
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
        f"👤 <b>Покупатель:</b> {buyer_label} (ID: <code>{getattr(buyer, 'id', '—')}</code>)\n"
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
    vpn_prefixes = ("vless://", "vmess://", "trojan://", "ss://", "hy2://", "hysteria2://")
    is_vpn_key = bool(text_body and any(p in text_body for p in vpn_prefixes))
    caption_html = f"💬 <b>Сообщение от GumStars:</b>\n\n{html.escape(text_body)}" if text_body else "📦 <b>Выдача от GumStars</b>"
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
        await message.bot.send_message(
            chat_id=target_uid,
            text=(
                f"🔑 <b>Ваш ключ доступа VPN (нажмите, чтобы скопировать):</b>\n"
                f"<code>{html.escape(text_body)}</code>\n\n"
                f"{DELIVERY_TEMPLATES['vpn']['text']}"
            ),
            parse_mode="HTML",
        )
    else:
        await message.bot.send_message(
            chat_id=target_uid,
            text=f"💬 <b>Сообщение от GumStars:</b>\n\n{html.escape(text_body)}",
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
            f"📦 <b>Текущий остаток:</b> 1 мес — <b>{stock[1]}</b> шт. | 3 мес — <b>{stock[3]}</b> шт. | 6 мес — <b>{stock[6]}</b> шт.",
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
        "<blockquote>Нажмите любую кнопку ниже — бот симулирует успешную оплату и пришлёт вам оба сообщения как в бою: "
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
        "yt1": ("prod_sub_yt_1", None, 0, "subscription", "test.buyer@gmail.com (первая подписка)"),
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
    tpl = DELIVERY_TEMPLATES.get(tpl_key)
    if not tpl or not buyer_id_str.isdigit():
        await callback.answer("❌ Шаблон или получатель не найден.", show_alert=True)
        return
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
            vpn_prefixes = ("vless://", "vmess://", "trojan://", "ss://", "hy2://", "hysteria2://")
            is_vpn_key = bool(text_val and any(p in text_val for p in vpn_prefixes))
            await message.bot.send_message(
                chat_id=int(buyer_id),
                text=(
                    f"📦 <b>Выдача по заказу <code>#{html.escape(str(ord_id))}</code>:</b>\n\n"
                    f"🔑 <b>Ключ доступа VPN (нажмите, чтобы скопировать):</b>\n"
                    f"<code>{html.escape(text_val)}</code>\n\n"
                    f"{DELIVERY_TEMPLATES['vpn']['text']}"
                    if is_vpn_key
                    else f"📦 <b>Сообщение по заказу <code>#{html.escape(str(ord_id))}</code>:</b>\n\n{html.escape(text_val)}"
                ),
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
            await message.bot.send_message(
                chat_id=buyer_id,
                text=(
                    f"🎉 <b>Ваш заказ <code>#{html.escape(target_ord_id)}</code> выполнен!</b>\n\n"
                    "<blockquote>Спасибо за покупку в <b>GumStars</b>! ✨</blockquote>"
                ),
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
            await callback.bot.send_message(
                chat_id=buyer_id,
                text=f"🎉 <b>Ваш заказ <code>#{html.escape(ord_id)}</code> выполнен!</b> Спасибо за покупку в <b>GumStars</b>! ✨",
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
            await callback.bot.send_message(
                chat_id=req["user_id"],
                text=(
                    f"💸 <b>Выплата USDT отправлена!</b>\n\n"
                    f"<blockquote>🆔 Заявка: <code>#{html.escape(req_id)}</code>\n"
                    f"⭐ Звёзд продано: <b>{req['stars_amount']} ⭐</b>\n"
                    f"💰 Сумма выплаты: <b>{req['payout_usdt']} USDT</b>\n"
                    f"👛 Кошелёк: <code>{html.escape(req['ton_wallet'])}</code></blockquote>\n\n"
                    "Спасибо за продажу звёзд в <b>GumStars</b>!"
                ),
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


# === СТАРТ И НАВИГАЦИЯ ===
@rt.message(Command("start"))
async def start_handler(message: Message, state: FSMContext, command: CommandObject = None):
    await state.clear()
    user_id = message.from_user.id
    username = message.from_user.username or ""
    try:
        bot_db.cancel_pending_orders(user_id=user_id)
    except Exception:
        pass

    user_name = html.escape(message.from_user.first_name or "друг")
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
                await message.bot.send_message(
                    referrer_id,
                    f"🎉 По вашей ссылке зарегистрировался новый пользователь: <b>{user_name}</b>!",
                    parse_mode="HTML",
                )
            except Exception:
                pass
        else:
            bot_db.add_user(user_id, username=username)
    elif username:
        bot_db.update_username(user_id, username)

    balance = get_balance(user_id)
    bot_username = (await message.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
    text = _format_menu_caption(user_name, balance, ref_link)

    await send_section(message, "menu", text, get_main_reply_keyboard(user_id, username))


@rt.callback_query(F.data == "back_to_menu")
@rt.callback_query(F.data == "cancel_current_order")
@rt.callback_query(F.data.startswith("cancel_order_"))
async def back_to_menu_callback(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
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
            await callback.answer("❌ Заказ отменён!", show_alert=True)
        except Exception:
            pass
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="📦 Мои заказы", callback_data="my_orders")],
                [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
            ]
        )
        await safe_edit(callback, "❌ <b>Заказ отменён</b>\n\n<blockquote>Выберите другой товар в меню.</blockquote>", kb)
        return

    user_name = html.escape(callback.from_user.first_name or "друг")
    text = _format_menu_caption(user_name, get_balance(user_id))
    try:
        await callback.message.delete()
    except Exception:
        pass
    await send_section(callback, "menu", text, get_main_reply_keyboard(user_id, callback.from_user.username or ""))


@rt.message(F.text.in_({"🏠 Главное меню", "Главное меню", "В главное меню", "Меню", "меню", "/menu"}))
async def text_main_menu(message: Message, state: FSMContext):
    user_id = message.from_user.id
    if message.from_user.username:
        bot_db.update_username(user_id, message.from_user.username)
    try:
        bot_db.cancel_pending_orders(user_id=user_id)
    except Exception:
        pass
    await state.clear()
    user_name = html.escape(message.from_user.first_name or "друг")
    text = _format_menu_caption(user_name, get_balance(user_id))
    await send_section(message, "menu", text, get_main_reply_keyboard(user_id, message.from_user.username or ""))


# === 1. ЗВЁЗДЫ И TELEGRAM PREMIUM ===
@rt.message(F.text.in_({"⭐ Звёзды и Premium", "⭐ Купить звёзды", "Купить звёзды"}))
async def text_stars(message: Message, state: FSMContext):
    await state.clear()
    rows = [
        [InlineKeyboardButton(text="⭐ Купить Telegram Stars", callback_data="cat_stars")],
        [InlineKeyboardButton(text="💎 Купить Telegram Premium", callback_data="cat_premium")],
        [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
    ]
    await send_section(
        message,
        "stars",
        "<b>⭐ Telegram Stars & Premium</b>\n\n"
        "<blockquote>⭐ Stars — <b>Автовыдача (1–3 мин)</b>\n"
        "💎 Premium — <b>Полуавтомат (при оплате СБП — в течение 24 часов)</b></blockquote>\n\n"
        "Выберите категорию 👇",
        InlineKeyboardMarkup(inline_keyboard=rows),
    )


@rt.callback_query(F.data == "menu_stars")
async def menu_stars_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    rows = [
        [InlineKeyboardButton(text="⭐ Купить Telegram Stars", callback_data="cat_stars")],
        [InlineKeyboardButton(text="💎 Купить Telegram Premium", callback_data="cat_premium")],
        [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
    ]
    await safe_edit(
        callback,
        "<b>⭐ Магазин Telegram Stars & Premium</b>\n\nВыберите категорию 👇",
        InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await callback.answer()


@rt.callback_query(F.data.in_({"cat_stars", "cat_premium"}))
async def process_category(callback: CallbackQuery, state: FSMContext):
    category = "stars" if callback.data == "cat_stars" else "premium"
    await state.update_data(category=category)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="👤 Себе", callback_data="recipient_self")],
            [InlineKeyboardButton(text="🎁 Другу (по @username)", callback_data="recipient_friend")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="menu_stars")],
        ]
    )
    await safe_edit(callback, "<b>👤 Кому отправляем заказ?</b>", kb)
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
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="menu_stars")]])
    await safe_edit(callback, "<b>✏️ Отправьте @username получателя</b> (например: <code>@durov</code>):", kb)
    await state.set_state(BuySteps.entering_username)
    await callback.answer()


@rt.message(BuySteps.entering_username)
async def process_username_input(message: Message, state: FSMContext):
    clean_username = (message.text or "").strip().lstrip("@").lower()
    if len(clean_username) < 4 or not re.fullmatch(r"[a-z0-9_]{4,32}", clean_username):
        await message.answer("⚠️ Введите корректный @username (латиница, от 4 символов):")
        return
    await state.update_data(target_user=f"@{clean_username}", details="")
    await show_stars_or_premium_products(message, state)


async def show_stars_or_premium_products(event: Message | CallbackQuery, state: FSMContext):
    data = await state.get_data()
    category = data.get("category")
    if category == "stars":
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="⭐ 50 звёзд", callback_data="prod_stars_50")],
                [InlineKeyboardButton(text="⭐ 100 звёзд", callback_data="prod_stars_100")],
                [InlineKeyboardButton(text="⭐ 150 звёзд", callback_data="prod_stars_150")],
                [InlineKeyboardButton(text="⭐ 250 звёзд", callback_data="prod_stars_250")],
                [InlineKeyboardButton(text="⭐ 500 звёзд", callback_data="prod_stars_500")],
                [InlineKeyboardButton(text="⭐ 1000 звёзд", callback_data="prod_stars_1000")],
                [InlineKeyboardButton(text="⭐ 2500 звёзд", callback_data="prod_stars_2500")],
                [InlineKeyboardButton(text="🔙 Назад", callback_data="menu_stars")],
            ]
        )
        text = "<b>⭐ Выберите пакет Telegram Stars</b>"
    else:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="💎 3 месяца", callback_data="prod_prem_3")],
                [InlineKeyboardButton(text="💎 6 месяцев", callback_data="prod_prem_6")],
                [InlineKeyboardButton(text="💎 12 месяцев", callback_data="prod_prem_12")],
                [InlineKeyboardButton(text="🔙 Назад", callback_data="menu_stars")],
            ]
        )
        text = (
            "<b>💎 Выберите срок Telegram Premium</b>\n\n"
            "<blockquote>⏳ <b>Полуавтомат:</b> при оплате СБП выдача в течение <b>24 часов</b>, криптой — 5–20 мин.</blockquote>"
        )
    await state.set_state(BuySteps.choosing_product)
    if isinstance(event, CallbackQuery):
        await safe_edit(event, text, kb)
    else:
        await event.answer(text, reply_markup=kb, parse_mode="HTML")


# === 2. VPN (VLESS Reality · Нидерланды, Амстердам) ===
@rt.message(F.text.in_({"🛡 VPN", "VPN", "впн"}))
async def text_vpn(message: Message, state: FSMContext):
    await state.clear()
    rows = [
        [InlineKeyboardButton(text="🛡 1 месяц", callback_data="prod_vpn_1")],
        [InlineKeyboardButton(text="🛡 3 месяца", callback_data="prod_vpn_3")],
        [InlineKeyboardButton(text="🛡 6 месяцев", callback_data="prod_vpn_6")],
    ]
    wbtn = get_webapp_inline_button("vpn", message.from_user.id, message.from_user.username or "")
    if wbtn:
        rows.append(wbtn)
    rows.append([InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")])
    await send_section(
        message,
        "vpn",
        "<b>🛡 VPN · Нидерланды (Амстердам)</b>\n\n"
        "<blockquote>⚡ <b>Автомат (1–5 мин)</b> · До 2 устройств · iOS, Android, PC</blockquote>\n\n"
        "Выберите срок 👇",
        InlineKeyboardMarkup(inline_keyboard=rows),
    )


# === 3. eSIM ===
@rt.message(F.text.in_({"🌍 eSIM", "eSIM", "есим"}))
async def text_esim(message: Message, state: FSMContext):
    await state.clear()
    await send_esim_countries(message)


@rt.callback_query(F.data == "menu_esim")
async def menu_esim_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await send_esim_countries(callback)


async def send_esim_countries(event: Message | CallbackQuery):
    rows = []
    for code, info in ESIM_COUNTRIES.items():
        suffix = " (только крипта)" if info.get("crypto_only") else ""
        rows.append([InlineKeyboardButton(text=f"{info['name']}{suffix}", callback_data=f"esim_country_{code}")])
    wbtn = get_webapp_inline_button("esim", event.from_user.id, event.from_user.username or "")
    if wbtn:
        rows.append(wbtn)
    rows.append([InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")])
    text = (
        "<b>🌍 eSIM</b>\n\n"
        "<blockquote>⏳ <b>Полуавтомат (5–20 мин)</b> · Только интернет · Global (199 стран) — только крипта\n"
        "📱 Проверьте поддержку eSIM на телефоне перед заказом (<code>*#06#</code> → должен быть <b>EID</b>)</blockquote>\n\n"
        "Выберите направление 👇"
    )
    await send_section(event, "esim", text, InlineKeyboardMarkup(inline_keyboard=rows))


@rt.callback_query(F.data.startswith("esim_country_"))
async def esim_country_callback(callback: CallbackQuery):
    code = callback.data.replace("esim_country_", "", 1)
    cinfo = ESIM_COUNTRIES.get(code)
    items = get_esim_products_by_country(code)
    if not cinfo or not items:
        await callback.answer("❌ Страна не найдена", show_alert=True)
        return
    rows = []
    for prod_key, pdata in items:
        short_label = pdata["title"].split("·", 1)[-1].strip()
        rows.append([InlineKeyboardButton(text=f"📶 {short_label}", callback_data=prod_key)])
    rows.append([InlineKeyboardButton(text="🔙 Все страны eSIM", callback_data="menu_esim")])

    note = (
        "⚠️ <b>Только крипта</b> (CryptoBot / xRocket / USDT / GRAM)."
        if cinfo.get("crypto_only")
        else "💳 Доступна оплата СБП и криптовалютой."
    )
    guide_lines = "\n".join(html.escape(line) for line in ESIM_CARD_GUIDE)
    country_desc = html.escape(cinfo.get("card_desc", ""))
    text = (
        f"<b>{cinfo['name']} — тарифы eSIM</b>\n\n"
        f"<blockquote>"
        f"{f'{country_desc}' + chr(10) + chr(10) if country_desc else ''}"
        f"{guide_lines}\n\n"
        f"{note}"
        f"</blockquote>\n\n"
        "Выберите пакет 👇"
    )
    await safe_edit(callback, text, InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


# === 4. ПОДПИСКИ (1 месяц) ===
@rt.message(F.text.in_({"🎬 Подписки", "Подписки", "подписки"}))
async def text_subscriptions(message: Message, state: FSMContext):
    await state.clear()
    rows = [
        [InlineKeyboardButton(text="▶️ YouTube Premium (1 мес)", callback_data="sub_pick_prod_sub_yt_1")],
        [InlineKeyboardButton(text="🎧 Spotify Premium (1 мес)", callback_data="sub_pick_prod_sub_sp_1")],
        [InlineKeyboardButton(text="🍿 Netflix Basic (1 мес)", callback_data="sub_pick_prod_sub_nf_1")],
    ]
    wbtn = get_webapp_inline_button("subs", message.from_user.id, message.from_user.username or "")
    if wbtn:
        rows.append(wbtn)
    rows.append([InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")])
    await send_section(
        message,
        "subs",
        "<b>🎬 Подписки (1 месяц)</b>\n\n"
        "<blockquote>⏳ Полуавтомат · Оплата СБП и криптой\n"
        "📖 Подробные условия, график и гайд подключения — в карточке каждого сервиса.</blockquote>\n\n"
        "Выберите сервис 👇",
        InlineKeyboardMarkup(inline_keyboard=rows),
    )


@rt.callback_query(F.data.startswith("sub_pick_"))
async def subscription_pick_callback(callback: CallbackQuery, state: FSMContext):
    prod_key = callback.data.replace("sub_pick_", "", 1)
    pinfo = get_product_info(prod_key)
    if not pinfo:
        await callback.answer("❌ Товар не найден", show_alert=True)
        return
    await state.update_data(pending_prod_key=prod_key)
    await state.set_state(BuySteps.entering_details)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ Отмена", callback_data="back_to_menu")]])
    guide_list = pinfo.get("card_guide") or []
    guide_html = "\n".join(html.escape(x) for x in guide_list) if guide_list else html.escape(pinfo.get("note", ""))
    eta_lbl = html.escape(pinfo.get("eta_label") or "1–15 мин (до 4 часов)")
    await safe_edit(
        callback,
        f"<b>{html.escape(pinfo['title'])}</b>\n\n"
        f"<blockquote>{guide_html}\n\n⏳ Оформление: {eta_lbl}</blockquote>\n\n"
        f"✍️ <b>{html.escape(pinfo.get('input_prompt', 'Введите данные для активации:'))}</b>",
        kb,
    )
    await callback.answer()


@rt.message(BuySteps.entering_details)
async def subscription_details_input(message: Message, state: FSMContext):
    details = (message.text or "").strip()
    if len(details) < 3:
        await message.answer("⚠️ Слишком короткое значение. Попробуйте ещё раз:")
        return
    data = await state.get_data()
    prod_key = data.get("pending_prod_key")
    await state.clear()
    if not prod_key or not get_product_info(prod_key):
        await message.answer("❌ Заказ устарел, выберите товар заново.")
        return
    target_user = f"@{message.from_user.username}" if message.from_user.username else str(message.from_user.id)
    await present_payment_method_picker(message, message.from_user, prod_key, target_user, details=details)


# === ЕДИНОЕ ОФОРМЛЕНИЕ ОПЛАТЫ (СБП COINSO + CRYPTOBOT + XROCKET + DIRECT TON) ===
async def create_unified_checkout_data(
    buyer_id: int,
    buyer_username: str,
    prod_key: str,
    target_user: str,
    details: str = "",
    preferred_method: str | None = None,
) -> dict:
    """Создаёт ссылки/реквизиты оплаты с учётом комиссий и сохраняет pending_order_meta."""
    pinfo = get_product_info(prod_key)
    if not pinfo:
        return {"ok": False, "error": "Товар не найден"}

    order_id = f"GS_{uuid.uuid4().hex[:10].upper()}"
    rub_price = float(pinfo.get("amount") or 0)
    usdt_base = float(pinfo.get("usdt") or 0)
    crypto_only = bool(pinfo.get("crypto_only")) or rub_price <= 0
    pref = (preferred_method or "").strip().lower() or None

    if pref == "coinso":
        if crypto_only or rub_price < MIN_COINSO_SBP_RUB:
            return {"ok": False, "error": f"СБП доступен только для заказов от {MIN_COINSO_SBP_RUB} ₽"}
        if not is_coinso_configured():
            return {"ok": False, "error": "Шлюз СБП временно недоступен"}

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
        if not crypto_only and is_coinso_configured() and rub_price >= MIN_COINSO_SBP_RUB:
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
            ton_usdt, ton_ton, ton_gram = await asyncio.gather(
                build_ton_direct_payment(usdt_base, "USDT", rate_usd_override=1.0),
                build_ton_direct_payment(usdt_base, "TON", rate_usd_override=ton_rate),
                build_ton_direct_payment(usdt_base, "GRAM", rate_usd_override=ton_rate),
            )
            out = {}
            if ton_usdt.get("ok"):
                out["USDT"] = ton_usdt
            if ton_ton.get("ok"):
                out["TON"] = ton_ton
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
        return {"ok": False, "error": errors.get(pref) or "Не удалось создать счёт для выбранного способа оплаты"}

    primary_provider = (
        "Coinso СБП" if "coinso" in options
        else "xRocket" if "xrocket" in options
        else "CryptoBot" if "cryptobot" in options
        else "GRAM (TON)" if (pref == "gram" and "GRAM" in ton_options)
        else "USDT (TON)"
    )
    coinso_inv_id = options.get("coinso", {}).get("invoice_id", "")
    ton_pref_coin = "GRAM" if pref == "gram" else "USDT"
    ton_pref_info = ton_options.get(ton_pref_coin) or ton_options.get("USDT") or {}
    bot_db.save_order_meta(
        order_id=order_id,
        user_id=buyer_id,
        username=buyer_username or "",
        prod_key=prod_key,
        target_user=target_user,
        rub_price=rub_price if not crypto_only else round(usdt_base * 92, 2),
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
):
    pinfo = get_product_info(prod_key)
    if not pinfo:
        if isinstance(event, CallbackQuery):
            await event.answer("❌ Товар не найден", show_alert=True)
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
    ton_rate = await get_ton_usd_rate("GRAM") if is_ton_direct_configured() else 1.0
    gram_est = round((usdt_base * 1.07) / max(ton_rate, 0.01), 2)

    auth_q = make_webapp_auth_params(buyer.id, getattr(buyer, "username", "") or "")

    def _pay_btn(label: str, method_key: str) -> InlineKeyboardButton:
        if WEBAPP_URL:
            verify_url = f"{WEBAPP_URL}/webapp?mode=verify&draft={draft_id}&method={method_key}{auth_q}"
            return InlineKeyboardButton(text=label, web_app=WebAppInfo(url=verify_url))
        return InlineKeyboardButton(text=label, callback_data=f"pick_pay_{method_key}_{draft_id}")

    buttons = []

    if not crypto_only and is_coinso_configured() and rub_price >= MIN_COINSO_SBP_RUB:
        buttons.append([_pay_btn(f"🇷🇺 СБП — {coinso_rub} ₽ (+{FEE_COINSO_PCT:g}%)", "coinso")])

    if cryptopay is not None and cbot_usdt > 0:
        buttons.append([_pay_btn(f"💎 CryptoBot — {cbot_usdt:.2f} USDT (+{FEE_CRYPTOBOT_PCT:g}%)", "cryptobot")])

    if is_xrocket_configured() and xr_usdt > 0:
        buttons.append([_pay_btn(f"🚀 xRocket Pay — {xr_usdt:.2f} USDT (+{FEE_XROCKET_PCT:g}%)", "xrocket")])

    if is_ton_direct_configured() and usdt_base > 0:
        buttons.append([_pay_btn(f"🟢 USDT (TON) — {usdt_base:.2f} USDT (0%)", "usdt")])
        buttons.append([_pay_btn(f"🔵 GRAM (TON) — ~{gram_est:.2f} GRAM (+7%)", "gram")])

    has_gateways = bool(buttons)
    buttons.append([InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")])

    details_line = f"\n📝 <b>Данные:</b> <code>{html.escape(details)}</code>" if details else ""
    msg_text = (
        f"<b>💳 Выберите способ оплаты</b>\n\n"
        f"<blockquote>"
        f"📦 <b>Товар:</b> {html.escape(pinfo['title'])}\n"
        f"👤 <b>Получатель:</b> <code>{html.escape(target_user)}</code>"
        f"{details_line}"
        f"</blockquote>"
    )
    if not has_gateways:
        msg_text += "\n\n<i>Платёжные шлюзы временно недоступны.</i>"

    sent_msg = await _send_or_edit_checkout_ui(event, buyer, msg_text, InlineKeyboardMarkup(inline_keyboard=buttons))
    if sent_msg and draft_id in PENDING_DRAFTS:
        PENDING_DRAFTS[draft_id]["prompt_chat_id"] = sent_msg.chat.id
        PENDING_DRAFTS[draft_id]["prompt_msg_id"] = sent_msg.message_id


def _method_display_name(method: str) -> str:
    return {
        "coinso": "🇷🇺 СБП",
        "cryptobot": f"💎 CryptoBot (+{FEE_CRYPTOBOT_PCT:g}%)",
        "xrocket": f"🚀 xRocket Pay (+{FEE_XROCKET_PCT:g}%)",
        "usdt": "🟢 USDT (TON) · QR",
        "gram": "🔵 GRAM (TON) · QR",
    }.get(method, "Оплата")


@rt.callback_query(F.data.startswith("pick_pay_"))
async def pick_payment_method_callback(callback: CallbackQuery):
    rest = callback.data.replace("pick_pay_", "", 1)
    if "_" not in rest:
        await callback.answer("❌ Некорректный выбор", show_alert=True)
        return
    method, draft_id = rest.split("_", 1)
    draft = PENDING_DRAFTS.get(draft_id)
    if not draft or draft.get("buyer_id") != callback.from_user.id:
        await callback.answer("❌ Выбор устарел, выберите товар заново.", show_alert=True)
        return
    draft["selected_method"] = method
    draft["prompt_chat_id"] = callback.message.chat.id if callback.message else callback.from_user.id
    draft["prompt_msg_id"] = callback.message.message_id if callback.message else None

    pinfo = get_product_info(draft["prod_key"]) or {"title": draft["prod_key"]}
    m_label = _method_display_name(method)

    if WEBAPP_URL:
        auth_q = make_webapp_auth_params(callback.from_user.id, callback.from_user.username or "")
        verify_url = f"{WEBAPP_URL}/webapp?mode=verify&draft={draft_id}{auth_q}"
        text = (
            f"🛡 <b>Проверка на человека</b>\n\n"
            f"<blockquote>"
            f"📦 <b>Товар:</b> {html.escape(pinfo['title'])}\n"
            f"💳 <b>Способ:</b> {m_label}"
            f"</blockquote>\n\n"
            f"Нажмите кнопку ниже — откроется мини-окно, которое проверит вас автоматически за 2 секунды и сразу выдаст счёт."
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🛡 Пройти проверку (авто · 2 сек)", web_app=WebAppInfo(url=verify_url))],
                [InlineKeyboardButton(text="⬅️ Назад к способам оплаты", callback_data=f"reopen_draft_{draft_id}")],
            ]
        )
        await _send_or_edit_checkout_ui(callback, callback.from_user, text, kb)
        return

    # Если WEBAPP_URL не задан — выполняем автоматическую задержку-проверку прямо в чате
    try:
        await callback.answer("🛡 Выполняется авто-проверка...")
    except Exception:
        pass
    await _send_or_edit_checkout_ui(
        callback,
        callback.from_user,
        f"🛡 <b>Автоматическая проверка безопасности...</b>\n\n<blockquote>📦 {html.escape(pinfo['title'])} · {m_label}</blockquote>\n<i>Подождите 2 секунды...</i>",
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
    )


async def complete_draft_verification(
    bot_obj: Bot,
    draft_id: str,
    user_id: int,
    method_override: str = "",
) -> dict:
    """Вызывается Mini App после автоматической 2-секундной проверки — удаляет экран выбора оплаты и присылает счёт в чат."""
    draft = PENDING_DRAFTS.get(draft_id)
    if not draft or int(draft.get("buyer_id") or 0) != int(user_id):
        return {"ok": False, "error": "Заявка на проверку устарела. Выберите товар в боте заново."}
    if int(user_id) in USER_CHECKOUT_INFLIGHT:
        return {"ok": False, "error": "Счёт уже формируется..."}

    allowed_methods = ("coinso", "cryptobot", "xrocket", "usdt", "gram")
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
            first_name="Клиент",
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
        )
        return {"ok": True}
    except Exception as e:
        logger.exception("complete_draft_verification error: %s", e)
        return {"ok": False, "error": str(e)}
    finally:
        USER_CHECKOUT_INFLIGHT.discard(int(user_id))


@rt.callback_query(F.data.startswith("reopen_draft_"))
async def reopen_draft_callback(callback: CallbackQuery):
    draft_id = callback.data.replace("reopen_draft_", "", 1)
    draft = PENDING_DRAFTS.get(draft_id)
    if not draft or draft.get("buyer_id") != callback.from_user.id:
        await callback.answer("❌ Выбор устарел, откройте товар из меню.", show_alert=True)
        return
    await present_payment_method_picker(
        callback,
        callback.from_user,
        draft["prod_key"],
        draft["target_user"],
        details=draft.get("details", ""),
        draft_id_override=draft_id,
    )


@rt.callback_query(F.data.startswith("switch_pay_"))
async def switch_payment_callback(callback: CallbackQuery):
    order_id = callback.data.replace("switch_pay_", "", 1)
    pending = PENDING_ORDERS.get(order_id) or {}
    meta = bot_db.get_order_meta(order_id) or {}
    prod_key = pending.get("prod_key") or meta.get("prod_key")
    target_user = pending.get("target_user") or meta.get("target_user") or (
        f"@{callback.from_user.username}" if callback.from_user.username else str(callback.from_user.id)
    )
    details = pending.get("details") or meta.get("details") or ""
    if not prod_key or prod_key not in PRICES:
        await callback.answer("❌ Заказ не найден, выберите товар заново.", show_alert=True)
        return
    await present_payment_method_picker(callback, callback.from_user, prod_key, target_user, details=details)


async def present_payment_checkout(
    event: Message | CallbackQuery | None,
    buyer,
    prod_key: str,
    target_user: str,
    details: str = "",
    preferred_method: str | None = None,
    bot_override: Bot | None = None,
    chat_id_override: int | None = None,
):
    checkout = await create_unified_checkout_data(
        buyer_id=buyer.id,
        buyer_username=getattr(buyer, "username", "") or "",
        prod_key=prod_key,
        target_user=target_user,
        details=details,
        preferred_method=preferred_method,
    )
    if not checkout.get("ok"):
        err_msg = checkout.get("error") or "Не удалось создать счёт"
        await _send_or_edit_checkout_ui(
            event,
            buyer,
            f"⚠️ <b>{html.escape(str(err_msg))}</b>",
            InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")]]
            ),
            bot_override=bot_override,
            chat_id_override=chat_id_override,
        )
        return

    order_id = checkout["order_id"]
    pinfo = checkout["product"]
    options = checkout["options"]
    ton_options = checkout["ton_options"]

    # Если выбран USDT (TON) или GRAM (TON) — сразу выдаём индивидуальный QR-код (адрес прежний, сумма + MEMO новые)
    if preferred_method in ("usdt", "gram"):
        coin = "GRAM" if preferred_method == "gram" else "USDT"
        info = ton_options.get(coin)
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
            )
            return

    buttons = []
    price_lines = []

    if "coinso" in options:
        rub_amt = options["coinso"].get("amount") or int(pinfo.get("amount") or 0)
        buttons.append([
            InlineKeyboardButton(
                text=f"🇷🇺 Оплатить СБП ({rub_amt} ₽)",
                url=options["coinso"]["url"],
            )
        ])
        buttons.append([
            InlineKeyboardButton(
                text="🔄 Проверить оплату СБП",
                callback_data=f"chk_coinso_{order_id}",
            )
        ])

    if "cryptobot" in options:
        cbot_amt = options["cryptobot"]["amount"]
        buttons.append([
            InlineKeyboardButton(
                text=f"💎 Оплатить через CryptoBot ({cbot_amt} USDT)",
                url=options["cryptobot"]["url"],
            )
        ])
        buttons.append([
            InlineKeyboardButton(
                text="🔄 Проверить CryptoBot",
                callback_data=f"chk_cbot_{order_id}",
            )
        ])

    if "xrocket" in options:
        xr_amt = options["xrocket"]["amount"]
        buttons.append([
            InlineKeyboardButton(
                text=f"🚀 Оплатить через xRocket ({xr_amt} USDT)",
                url=options["xrocket"]["url"],
            )
        ])
        buttons.append([
            InlineKeyboardButton(
                text="🔄 Проверить xRocket",
                callback_data=f"chk_xrocket_{order_id}",
            )
        ])

    if "USDT" in ton_options:
        u_amt = ton_options["USDT"]["amount"]
        buttons.append([
            InlineKeyboardButton(
                text=f"🟢 USDT (TON) — {u_amt} USDT (QR)",
                callback_data=f"pay_ton_coin_USDT_{order_id}",
            )
        ])

    if "GRAM" in ton_options:
        g_amt = ton_options["GRAM"]["amount"]
        buttons.append([
            InlineKeyboardButton(
                text=f"🔵 GRAM (TON) — {g_amt} GRAM (QR)",
                callback_data=f"pay_ton_coin_GRAM_{order_id}",
            )
        ])

    if is_admin(buyer.id) and (is_test_prices_active() or pinfo.get("is_test_price")):
        buttons.append([InlineKeyboardButton(text="🧪 Симулировать оплату (админ)", callback_data=f"test_sim_pay_{order_id}")])

    buttons.append([InlineKeyboardButton(text="💳 Другой способ оплаты", callback_data=f"switch_pay_{order_id}")])
    buttons.append([InlineKeyboardButton(text="❌ Отменить заказ", callback_data=f"cancel_order_{order_id}")])
    buttons.append([InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")])

    details_line = f"\n📝 <b>Данные:</b> <code>{html.escape(details)}</code>" if details else ""
    msg_text = (
        f"<b>✅ Заказ <code>#{order_id}</code> сформирован!</b>\n\n"
        f"<blockquote>"
        f"📦 <b>Товар:</b> {html.escape(pinfo['title'])}\n"
        f"👤 <b>Получатель:</b> <code>{html.escape(target_user)}</code>"
        f"{details_line}"
        f"</blockquote>\n\n"
        f"<i>После оплаты сработает авто-подтверждение (или нажмите «Проверить»).</i>"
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
    prod_key = callback.data
    if not get_product_info(prod_key):
        await callback.answer("❌ Товар не найден!", show_alert=True)
        return
    uid = callback.from_user.id
    if uid in USER_CHECKOUT_INFLIGHT:
        await callback.answer("⏳ Подождите...", show_alert=False)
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
        await present_payment_method_picker(callback, callback.from_user, prod_key, target_user, details=details)
    finally:
        USER_CHECKOUT_INFLIGHT.discard(uid)


# === ПРЯМАЯ ОПЛАТА TON / USDT / GRAM ===
@rt.callback_query(F.data.startswith("pay_ton_menu_"))
async def pay_ton_menu_callback(callback: CallbackQuery):
    order_id = callback.data.replace("pay_ton_menu_", "", 1)
    pending = PENDING_ORDERS.get(order_id) or {}
    ton_options = pending.get("ton_options") or {}
    if not ton_options:
        await callback.answer("❌ Реквизиты устарели, создайте заказ заново.", show_alert=True)
        return
    rows = []
    for coin in ("USDT", "TON", "GRAM"):
        if coin in ton_options:
            info = ton_options[coin]
            rows.append([
                InlineKeyboardButton(
                    text=f"🪙 {coin} (сеть TON) — {info['amount']} {coin}",
                    callback_data=f"pay_ton_coin_{coin}_{order_id}",
                )
            ])
    rows.append([InlineKeyboardButton(text="💳 Другой способ оплаты", callback_data=f"switch_pay_{order_id}")])
    rows.append([InlineKeyboardButton(text="❌ Отменить заказ", callback_data=f"cancel_order_{order_id}")])
    await safe_edit(
        callback,
        f"<b>👛 Прямая оплата в сети TON (Заказ <code>#{order_id}</code>)</b>\n\nВыберите монету для перевода 👇",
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
):
    pending = PENDING_ORDERS.get(order_id) or {}
    pinfo_cur = get_product_info(pending.get("prod_key", "")) or {}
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
        [InlineKeyboardButton(text=f"⚡ Оплатить счёт ({coin})", url=pay_url)],
        [InlineKeyboardButton(text="🔄 Проверить перевод", callback_data=f"chk_ton_{coin}_{order_id}")],
    ]
    if is_admin(buyer.id) and (is_test_prices_active() or pinfo_cur.get("is_test_price")):
        ton_rows.append([InlineKeyboardButton(text="🧪 Симулировать оплату (админ)", callback_data=f"test_sim_pay_{order_id}")])
    ton_rows.append([InlineKeyboardButton(text="💳 Другой способ оплаты", callback_data=f"switch_pay_{order_id}")])
    ton_rows.append([InlineKeyboardButton(text="🏠 В меню", callback_data="back_to_menu")])
    kb = InlineKeyboardMarkup(inline_keyboard=ton_rows)
    caption_text = (
        f"⚡ <b>Оплата заказа <code>#{order_id}</code> · {coin} (TON)</b>\n\n"
        f"📸 <b>Отсканируйте индивидуальный QR-код кошельком:</b> сумма и комментарий подставятся сами.\n\n"
        f"💵 <b>ТОЧНАЯ СУММА:</b> <code>{info['amount']}</code> <b>{coin}</b>\n\n"
        f"👛 <b>На кошелёк:</b>\n<code>{html.escape(info['wallet'])}</code>\n\n"
        f"💬 <b>ОБЯЗАТЕЛЬНО укажите комментарий (MEMO):</b>\n<code>{info['memo']}</code>\n\n"
        f"⚠️ <i>Держите на кошельке небольшой запас ~0.1 TON/GRAM на комиссию сети (иначе Tonkeeper может уменьшить сумму перевода). После транзакции сработает авто-подтверждение.</i>"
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
    rest = callback.data.replace("pay_ton_coin_", "", 1)
    coin, order_id = rest.split("_", 1)
    pending = PENDING_ORDERS.get(order_id) or {}
    info = (pending.get("ton_options") or {}).get(coin)
    if not info:
        await callback.answer("❌ Реквизиты не найдены.", show_alert=True)
        return
    await _send_ton_qr_checkout(callback, callback.from_user, order_id, coin, info)


@rt.callback_query(F.data.startswith("chk_ton_"))
async def check_ton_direct_callback(callback: CallbackQuery):
    rest = callback.data.replace("chk_ton_", "", 1)
    coin, order_id = rest.split("_", 1)
    pending = PENDING_ORDERS.get(order_id) or {}
    info = (pending.get("ton_options") or {}).get(coin)
    meta = bot_db.get_order_meta(order_id) or {}
    memo = (info or {}).get("memo") or meta.get("memo_code", "")
    exp_amt = (info or {}).get("amount") or meta.get("coin_amount", 0)
    if not memo or not exp_amt:
        await callback.answer("❌ Данные перевода не найдены.", show_alert=True)
        return
    res = await check_ton_direct_transfer(memo=memo, expected_coin=coin, expected_amount=float(exp_amt))
    if res.get("is_paid"):
        await process_successful_gateway_payment(callback.bot, order_id, f"{coin} (TON)", callback.from_user)
        await callback.answer("✅ Перевод подтверждён!", show_alert=True)
    else:
        await callback.answer("⏳ Транзакция ещё не дошла до блокчейна. Подождите 10–20 сек и нажмите снова.", show_alert=True)


@rt.callback_query(F.data.startswith("ton_manual_"))
async def ton_manual_notify_callback(callback: CallbackQuery):
    rest = callback.data.replace("ton_manual_", "", 1)
    coin, order_id = rest.split("_", 1)
    meta = bot_db.get_order_meta(order_id) or {}
    pending = PENDING_ORDERS.get(order_id) or {}
    info = (pending.get("ton_options") or {}).get(coin) or {}
    amt = info.get("amount") or meta.get("coin_amount") or "?"
    memo = info.get("memo") or meta.get("memo_code") or "—"
    prod_key = pending.get("prod_key") or meta.get("prod_key") or ""
    pinfo = PRICES.get(prod_key, {"title": prod_key})

    await callback.answer("✅ Уведомление отправлено администратору!", show_alert=True)
    await safe_edit(
        callback,
        f"⏳ <b>Заявка на проверку перевода <code>#{order_id}</code> отправлена!</b>\n\n"
        f"<blockquote>Администратор проверит поступление <b>{amt} {coin}</b> (MEMO: <code>{memo}</code>) и выдаст заказ.</blockquote>",
        back_keyboard(),
    )
    await notify_admin_order(
        bot_obj=callback.bot,
        order_type=f"ПРОВЕРКА ПЕРЕВОДА {coin}",
        product_title=pinfo.get("title", prod_key),
        buyer=callback.from_user,
        amount_str=f"{amt} {coin}",
        method=f"Direct {coin} (TON)",
        status="⏳ Клиент нажал «Я перевёл» — проверьте кошелёк",
        extra=f"MEMO: {memo} | Данные: {meta.get('details') or pending.get('details') or '—'}",
        order_id=order_id,
    )


# === ПРОВЕРКА ОПЛАТЫ COINSO / CRYPTOBOT / XROCKET ===
@rt.callback_query(F.data.startswith("chk_coinso_"))
async def check_coinso_callback(callback: CallbackQuery):
    order_id = callback.data.replace("chk_coinso_", "", 1)
    if bot_db.get_transaction_status(order_id) == "completed":
        await callback.answer("✅ Заказ уже оплачен!", show_alert=True)
        return
    meta = bot_db.get_order_meta(order_id) or {}
    pending = PENDING_ORDERS.get(order_id) or {}
    inv_uuid = (pending.get("options", {}).get("coinso", {}).get("invoice_id")) or meta.get("payment_id") or order_id
    res = await check_coinso_status(inv_uuid)
    if res.get("is_paid"):
        await process_successful_gateway_payment(callback.bot, order_id, "СБП", callback.from_user)
        await callback.answer("✅ Оплата СБП подтверждена!", show_alert=True)
    else:
        await callback.answer("⏳ Оплата ещё не поступила. Завершите платёж и нажмите снова.", show_alert=True)


@rt.callback_query(F.data.startswith("chk_cbot_"))
async def check_cbot_callback(callback: CallbackQuery):
    if cryptopay is None:
        await callback.answer("⚠️ CryptoBot не настроен.", show_alert=True)
        return
    order_id = callback.data.replace("chk_cbot_", "", 1)
    if bot_db.get_transaction_status(order_id) == "completed":
        await callback.answer("✅ Заказ уже оплачен!", show_alert=True)
        return
    pending = PENDING_ORDERS.get(order_id) or {}
    meta = bot_db.get_order_meta(order_id) or {}
    cbot_id = (pending.get("options", {}).get("cryptobot", {}).get("invoice_id")) or meta.get("payment_id")
    if not cbot_id or not str(cbot_id).isdigit():
        await callback.answer("❌ Счёт CryptoBot не найден.", show_alert=True)
        return
    res = await cryptopay.get_invoices(invoice_ids=int(cbot_id))
    inv = res[0] if isinstance(res, list) else res
    if inv and inv.status == "paid":
        await process_successful_gateway_payment(callback.bot, order_id, "CryptoBot (USDT)", callback.from_user)
        await callback.answer("✅ Оплата CryptoBot подтверждена!", show_alert=True)
    else:
        await callback.answer("⏳ Счёт ещё не оплачен.", show_alert=True)


@rt.callback_query(F.data.startswith("chk_xrocket_"))
async def check_xrocket_callback(callback: CallbackQuery):
    order_id = callback.data.replace("chk_xrocket_", "", 1)
    if bot_db.get_transaction_status(order_id) == "completed":
        await callback.answer("✅ Заказ уже оплачен!", show_alert=True)
        return
    pending = PENDING_ORDERS.get(order_id) or {}
    meta = bot_db.get_order_meta(order_id) or {}
    xr_id = (pending.get("options", {}).get("xrocket", {}).get("invoice_id")) or meta.get("payment_id")
    res = await check_xrocket_invoice(str(xr_id or ""))
    if res.get("is_paid"):
        await process_successful_gateway_payment(callback.bot, order_id, "xRocket (USDT)", callback.from_user)
        await callback.answer("✅ Оплата xRocket подтверждена!", show_alert=True)
    else:
        await callback.answer("⏳ Счёт xRocket ещё не оплачен.", show_alert=True)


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
        if not buyer:
            buyer = SimpleNamespace(id=buyer_id, username=buyer_username or None, first_name="Клиент")

        pinfo = (
            pending.get("product_override")
            or get_product_info(prod_key)
            or {"title": prod_key, "amount": 0, "usdt": 0, "type": "other"}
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

        # 1. Автодоставка Stars
        if ptype == "stars":
            if is_test_order:
                is_fulfilled = True
            else:
                frag_res = await deliver_stars_via_fragment(target_user, int(pinfo.get("quantity", 50)))
                is_fulfilled = bool(frag_res.get("ok"))
            user_msg = (
                f"<b>🎉 Оплата получена! Звёзды доставлены! ⭐</b>\n\n"
                f"<blockquote>📦 <b>Товар:</b> {html.escape(pinfo['title'])}\n🎯 <b>Получатель:</b> <code>{html.escape(target_user)}</code></blockquote>"
                if is_fulfilled
                else f"<b>✅ Оплата получена!</b>\n\n<blockquote>📦 <b>Товар:</b> {html.escape(pinfo['title'])}\n⏳ Звёзды будут доставлены администратором в ближайшее время.</blockquote>"
            )
        # 2. Telegram Premium (Полуавтомат — админ оформляет вручную, до 24 ч при СБП)
        elif ptype == "premium":
            is_fulfilled = False
            is_sbp = ("сбп" in str(provider_display or "").lower()) or ("coinso" in str(provider_display or "").lower())
            prem_eta = (
                "⏳ В течение 24 часов вам отправят и активируют Telegram Premium."
                if is_sbp
                else "⏳ Администратор активирует Telegram Premium (криптой 5–20 мин, при оплате СБП — в течение 24 часов)."
            )
            user_msg = (
                f"<b>✅ Оплата получена! Заказ <code>#{order_id}</code> принят!</b>\n\n"
                f"<blockquote>📦 <b>Товар:</b> {html.escape(pinfo['title'])}\n"
                f"🎯 <b>Получатель:</b> <code>{html.escape(target_user)}</code>\n"
                f"{prem_eta}</blockquote>"
            )
        # 3. VPN (Автовыдача ключа + гайд сразу, или гайд сразу + ручной ключ при пустом складе)
        elif ptype == "vpn":
            months = int(pinfo.get("months") or 1)
            if is_test_order:
                vpn_key = "vless://test-demo-key-0000-0000@nl-ams.gumstars.test:443?security=reality&type=tcp#GumStars-Test-NL"
            else:
                vpn_key = bot_db.pop_vpn_key(months, str(order_id), int(buyer_id or 0))
            stock_after = bot_db.get_vpn_stock_counts()
            if vpn_key:
                is_fulfilled = True
                tpl_hint = ""
                user_msg = (
                    f"<b>🎉 Оплата получена! Ваш VPN готов!</b>\n\n"
                    f"<blockquote>📦 <b>Товар:</b> {html.escape(pinfo['title'])}\n"
                    f"🔑 <b>Ключ доступа (нажмите, чтобы скопировать):</b>\n"
                    f"<code>{html.escape(vpn_key)}</code></blockquote>\n\n"
                    f"{DELIVERY_TEMPLATES['vpn']['text']}"
                )
            else:
                is_fulfilled = False
                tpl_hint = "vpn"
                user_msg = (
                    f"<b>✅ Оплата получена! Заказ <code>#{order_id}</code> принят!</b>\n\n"
                    f"<blockquote>📦 <b>Товар:</b> {html.escape(pinfo['title'])}\n"
                    f"⏳ Ключ доступа VPN будет отправлен в течение 1–5 минут — пока установите приложение по инструкции ниже.</blockquote>\n\n"
                    f"{DELIVERY_TEMPLATES['vpn']['text']}"
                )
        # 4. eSIM / Подписки
        else:
            is_fulfilled = False
            if ptype == "esim":
                tpl_hint = "esim"
                eta_line = (
                    "⏳ Администратор отправит вам QR-код eSIM в течение 5–20 минут.\n"
                    "💡 Сканируйте QR по Wi-Fi; по прилёте включите «Роуминг данных»."
                )
            elif ptype == "subscription":
                svc = pinfo.get("service", "")
                tpl_hint = "yt" if svc == "youtube" else ("sp" if svc == "spotify" else "nf")
                if svc == "youtube":
                    eta_line = (
                        "⏳ Приглашение отправим за 15–60 мин в рабочее время (09:00–19:00 МСК, до 12 ч макс.).\n"
                        "🌅 Заказы, оплаченные в нерабочее время, оформляются утром."
                    )
                else:
                    eta_line = (
                        "⏳ Администратор активирует подписку (обычно 1–15 мин, до 4 часов) и напишет вам."
                    )
            else:
                eta_line = "⏳ Администратор обработает ваш заказ в течение 5–20 минут."
            user_msg = (
                f"<b>✅ Оплата получена! Заказ <code>#{order_id}</code> принят!</b>\n\n"
                f"<blockquote>📦 <b>Товар:</b> {html.escape(pinfo['title'])}\n"
                f"{eta_line}</blockquote>"
            )

        if buyer_id:
            try:
                await bot_obj.send_message(
                    chat_id=int(buyer_id),
                    text=user_msg,
                    reply_markup=back_keyboard(),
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
                extra_str += f" | Гайд отправлен, склад пуст ({m_cnt} мес: 0 шт. — /addvpn)"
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
            product_title=pinfo.get("title", prod_key),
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
            await publish_to_reviews_channel(order_id, pinfo.get("title", prod_key), buyer, target_user, amount_display)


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

    # Если секрет вебхука не настроен или не совпал — обязательно перепроверяем статус счёта напрямую по API xRocket!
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


@rt.message(F.text.in_({"💸 Продать звёзды", "Продать звёзды"}))
@rt.message(Command("sell"))
async def text_sell_stars(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(SellStarsSteps.entering_amount)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⭐ 100", callback_data="sell_qty_100"),
                InlineKeyboardButton(text="⭐ 250", callback_data="sell_qty_250"),
                InlineKeyboardButton(text="⭐ 500", callback_data="sell_qty_500"),
                InlineKeyboardButton(text="⭐ 1000", callback_data="sell_qty_1000"),
            ],
            *([get_webapp_inline_button("sell", message.from_user.id, message.from_user.username or "")] if WEBAPP_URL else []),
            [InlineKeyboardButton(text="❌ Отмена", callback_data="back_to_menu")],
        ]
    )
    await send_section(
        message,
        "sell_stars",
        f"<b>💸 Продажа Telegram Stars</b>\n\n"
        f"<blockquote>"
        f"• ⏳ <b>Полуавтомат (5–20 мин)</b>\n"
        f"• Курс: <b>1 ⭐ = ${SELL_STARS_RATE_USDT:.4f} USDT</b> (~{SELL_STARS_RATE_RUB:.2f} ₽)\n"
        f"• Заявка: <b>{SELL_STARS_MIN}–{SELL_STARS_MAX} ⭐</b> · выплата в <b>USDT (TON)</b>"
        f"</blockquote>\n\n"
        f"👇 Выберите количество звёзд или напишите число:",
        kb,
    )


@rt.callback_query(SellStarsSteps.entering_amount, F.data.startswith("sell_qty_"))
async def sell_stars_preset_callback(callback: CallbackQuery, state: FSMContext):
    qty = int(callback.data.replace("sell_qty_", "", 1))
    await _proceed_sell_amount(callback, state, qty)
    await callback.answer()


@rt.message(SellStarsSteps.entering_amount)
async def sell_stars_text_amount(message: Message, state: FSMContext):
    raw = (message.text or "").strip()
    if not re.fullmatch(r"\d+", raw):
        await message.answer("❌ Введите целое число звёзд (например: <code>250</code>):", parse_mode="HTML")
        return
    await _proceed_sell_amount(message, state, int(raw))


async def _proceed_sell_amount(event: Message | CallbackQuery, state: FSMContext, qty: int):
    if qty < SELL_STARS_MIN or qty > SELL_STARS_MAX:
        err = f"❌ Допустимый диапазон: от <b>{SELL_STARS_MIN}</b> до <b>{SELL_STARS_MAX} ⭐</b>."
        if isinstance(event, CallbackQuery):
            await event.answer(re.sub(r"<[^>]+>", "", err), show_alert=True)
        else:
            await event.answer(err, parse_mode="HTML")
        return

    payout_usdt = round(qty * SELL_STARS_RATE_USDT, 2)
    await state.update_data(sell_stars_qty=qty, sell_payout_usdt=payout_usdt)
    await state.set_state(SellStarsSteps.entering_wallet)
    text = (
        f"<b>👛 Укажите ваш TON-кошелёк для получения USDT</b>\n\n"
        f"<blockquote>⭐ Отдаёте: <b>{qty} ⭐</b>\n"
        f"💰 Получите: <b>{payout_usdt} USDT (сеть TON)</b></blockquote>\n\n"
        "Отправьте адрес кошелька (начинается на <code>UQ...</code> или <code>EQ...</code>, 48 символов):"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ Отмена", callback_data="back_to_menu")]])
    if isinstance(event, CallbackQuery):
        await safe_edit(event, text, kb)
    else:
        await event.answer(text, reply_markup=kb, parse_mode="HTML")


@rt.message(SellStarsSteps.entering_wallet)
async def sell_stars_wallet_input(message: Message, state: FSMContext):
    wallet = (message.text or "").strip()
    if not _is_valid_ton_address(wallet):
        await message.answer(
            "❌ Неверный формат адреса TON.\nАдрес должен начинаться с <code>UQ</code> или <code>EQ</code> (ровно 48 символов).",
            parse_mode="HTML",
        )
        return
    await state.update_data(sell_wallet=wallet)
    await state.set_state(SellStarsSteps.sharing_phone)
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Поделиться контактом для проверки", request_contact=True)],
            [KeyboardButton(text="🏠 Главное меню")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await message.answer(
        "<b>🛡 Проверка безопасности</b>\n\n"
        "<blockquote>Нажмите кнопку «📱 Поделиться контактом» ниже — номер нужен для защиты от фрода перед отправкой инвойса звёзд.</blockquote>",
        reply_markup=kb,
        parse_mode="HTML",
    )


@rt.message(SellStarsSteps.sharing_phone, F.contact)
async def sell_stars_contact_received(message: Message, state: FSMContext):
    contact = message.contact
    if not contact or (contact.user_id and contact.user_id != message.from_user.id):
        await message.answer("❌ Нужно поделиться именно своим контактом через кнопку!")
        return

    data = await state.get_data()
    qty = int(data.get("sell_stars_qty", 100))
    payout_usdt = float(data.get("sell_payout_usdt", round(qty * SELL_STARS_RATE_USDT, 2)))
    wallet = data.get("sell_wallet", "")
    phone = contact.phone_number or ""
    await state.clear()

    req_id = f"SELL_{uuid.uuid4().hex[:8].upper()}"
    bot_db.create_sell_request(
        request_id=req_id,
        user_id=message.from_user.id,
        username=message.from_user.username or "",
        phone=phone,
        stars_amount=qty,
        payout_usdt=payout_usdt,
        ton_wallet=wallet,
    )

    await message.answer(
        "✅ Контакт подтверждён! Отправляю счёт для списания звёзд 👇",
        reply_markup=get_main_reply_keyboard(message.from_user.id, message.from_user.username or ""),
    )
    await message.bot.send_invoice(
        chat_id=message.chat.id,
        title=f"Продажа {qty} Telegram Stars",
        description=f"Выплата {payout_usdt} USDT на кошелёк {wallet[:12]}... (Заявка #{req_id})",
        payload=f"sell_stars:{req_id}",
        currency="XTR",
        prices=[LabeledPrice(label=f"{qty} Telegram Stars", amount=qty)],
    )


# === ОПЛАТА XTR (TELEGRAM STARS) ===
@rt.pre_checkout_query()
async def pre_checkout_handler(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)


@rt.message(F.successful_payment)
async def successful_payment_handler(message: Message):
    payment_info = message.successful_payment
    payload = payment_info.invoice_payload or ""
    buyer = message.from_user

    if payload.startswith("sell_stars:"):
        req_id = payload.split(":", 1)[1]
        charge_id = payment_info.telegram_payment_charge_id or ""
        bot_db.mark_sell_stars_received(req_id, charge_id)
        req = bot_db.get_sell_request(req_id) or {}
        stars_amt = req.get("stars_amount") or payment_info.total_amount
        payout_usdt = req.get("payout_usdt") or round(stars_amt * SELL_STARS_RATE_USDT, 2)
        wallet = req.get("ton_wallet") or "—"
        phone = req.get("phone") or "—"

        bot_db.add_transaction(
            order_id=req_id,
            user_id=buyer.id,
            amount=stars_amt,
            provider="Выкуп Stars -> USDT",
            status="in_progress",
        )
        await message.answer(
            f"<b>✅ Звёзды получены! Заявка <code>#{req_id}</code> принята в работу.</b>\n\n"
            f"<blockquote>"
            f"⭐ <b>Отправлено звёзд:</b> <b>{stars_amt} ⭐</b>\n"
            f"💰 <b>К выплате:</b> <b>{payout_usdt} USDT</b>\n"
            f"👛 <b>Кошелёк:</b> <code>{html.escape(wallet)}</code>\n"
            f"⏳ Ожидайте перевод от администратора (обычно 5–20 минут)."
            f"</blockquote>",
            reply_markup=get_main_reply_keyboard(buyer.id, buyer.username or ""),
            parse_mode="HTML",
        )

        buyer_label = f"@{buyer.username}" if buyer.username else html.escape(buyer.first_name or "Клиент")
        admin_text = (
            f"<b>💸 [ВЫКУП ЗВЁЗД] ЗАЯВКА #{req_id}</b>\n\n"
            f"<blockquote>"
            f"👤 <b>Продавец:</b> {buyer_label} (ID: <code>{buyer.id}</code>)\n"
            f"📱 <b>Телефон:</b> <code>{html.escape(phone)}</code>\n"
            f"⭐ <b>Получено в бота:</b> <b>{stars_amt} ⭐</b>\n"
            f"💰 <b>Выплатить:</b> <b>{payout_usdt} USDT</b>\n"
            f"👛 <b>Кошелёк (TON):</b> <code>{html.escape(wallet)}</code>"
            f"</blockquote>\n\n"
            f"<i>После перевода USDT нажмите кнопку ниже:</i>"
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="💸 Выплата USDT отправлена", callback_data=f"admin_sell_paid_{req_id}")],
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
        f"✅ Оплата <b>{payment_info.total_amount} ⭐</b> получена (Заказ #{ord_id}).",
        reply_markup=get_main_reply_keyboard(buyer.id, buyer.username or ""),
        parse_mode="HTML",
    )


# === ПРОФИЛЬ, ЗАКАЗЫ, ОТЗЫВЫ, РЕФЕРАЛЫ, ПОДДЕРЖКА, ПРОЧЕЕ ===
@rt.message(F.text.in_({"📦 История заказов", "История заказов", "Мои заказы", "Заказы"}))
@rt.message(Command("orders"))
async def text_orders(message: Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    stats = bot_db.get_user_orders_stats(user_id)
    orders_list = bot_db.get_user_orders(user_id)
    if not orders_list:
        orders_text = "<i>У вас пока нет оформленных заказов.</i>"
    else:
        items = []
        for o in orders_list[:8]:
            oid, amt, prov, st = o[0], o[1], o[2], str(o[3]).lower()
            icon = "🟢" if st in ("completed", "paid", "success") else ("🔵" if st in ("in_progress", "pending") else "🔴")
            items.append(f"• {icon} <b>#{html.escape(str(oid))}</b> — {amt} ({html.escape(str(prov))})")
        orders_text = "\n".join(items)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=f"🔵 В процессе ({stats['in_progress']})", callback_data="orders_in_progress"),
                InlineKeyboardButton(text=f"🟢 Выполненные ({stats['completed']})", callback_data="orders_completed"),
            ],
            [InlineKeyboardButton(text=f"🔴 Отменённые ({stats['cancelled']})", callback_data="orders_cancelled")],
            [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
        ]
    )
    await send_section(
        message,
        "orders",
        f"<b>📦 ИСТОРИЯ ЗАКАЗОВ</b>\n\n<blockquote>{orders_text}</blockquote>",
        kb,
    )


@rt.callback_query(F.data.in_({"my_orders", "orders_in_progress", "orders_completed", "orders_cancelled"}))
async def my_orders_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    stats = bot_db.get_user_orders_stats(user_id)
    fmap = {"orders_in_progress": "in_progress", "orders_completed": "completed", "orders_cancelled": "cancelled"}
    orders_list = bot_db.get_user_orders(user_id, status=fmap.get(callback.data))
    if not orders_list:
        orders_text = "<i>Заказов в этой категории нет.</i>"
    else:
        items = []
        for o in orders_list[:10]:
            oid, amt, prov, st = o[0], o[1], o[2], str(o[3]).lower()
            icon = "🟢" if st in ("completed", "paid", "success") else ("🔵" if st in ("in_progress", "pending") else "🔴")
            items.append(f"• {icon} <b>#{html.escape(str(oid))}</b> — {amt} ({html.escape(str(prov))})")
        orders_text = "\n".join(items)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=f"🔵 В процессе ({stats['in_progress']})", callback_data="orders_in_progress"),
                InlineKeyboardButton(text=f"🟢 Выполненные ({stats['completed']})", callback_data="orders_completed"),
            ],
            [InlineKeyboardButton(text=f"🔴 Отменённые ({stats['cancelled']})", callback_data="orders_cancelled")],
            [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
        ]
    )
    await safe_edit(callback, f"<b>📦 МОИ ЗАКАЗЫ</b>\n\n<blockquote>{orders_text}</blockquote>", kb)
    await callback.answer()


@rt.message(F.text.in_({"👤 Профиль", "Профиль"}))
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
    uname = html.escape(user.first_name or "друг")
    orders = bot_db.get_user_orders(uid)
    total_spent = sum(float(o[1] or 0) for o in orders if str(o[3]).lower() in ("completed", "paid", "success"))
    active = sum(1 for o in orders if str(o[3]).lower() in ("in_progress", "pending"))
    text = (
        "<b>👤 ЛИЧНЫЙ КАБИНЕТ</b>\n\n"
        f"<blockquote>"
        f"▸ <b>Имя:</b> {uname}\n"
        f"▸ <b>ID:</b> <code>{uid}</code>\n"
        f"▸ <b>Баланс звёзд:</b> <b>{get_balance(uid)}</b> ⭐\n"
        f"▸ <b>Всего заказов:</b> <b>{len(orders)}</b> (активных: <b>{active}</b>)\n"
        f"▸ <b>Сумма покупок:</b> <b>{total_spent:.2f}</b>"
        f"</blockquote>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📦 Мои заказы", callback_data="my_orders")],
            [InlineKeyboardButton(text="👥 Реферальная система", callback_data="ref")],
            [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
        ]
    )
    if via_section:
        await send_section(event, "profile", text, kb)
    else:
        await safe_edit(event, text, kb)


@rt.message(F.text.in_({"💬 Отзывы", "Отзывы"}))
async def text_reviews(message: Message, state: FSMContext):
    await state.clear()
    raw_ch = REVIEW_CHANNEL_ID.strip()
    channel_url = f"https://t.me/{raw_ch.lstrip('@')}" if raw_ch and not raw_ch.startswith("-") else "https://t.me/GumNyam1"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⭐ Перейти в канал с отзывами", url=channel_url)],
            [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
        ]
    )
    await send_section(
        message,
        "reviews",
        "<b>💬 Отзывы и выполненные заказы</b>\n\n<blockquote>Все выполненные заказы и отзывы покупателей публикуются в нашем канале.</blockquote>",
        kb,
    )


@rt.message(F.text.in_({"👥 Рефералы", "Рефералы"}))
async def text_ref(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    bot_username = (await message.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{uid}"
    text = (
        "<b>👥 РЕФЕРАЛЬНАЯ СИСТЕМА</b>\n\n"
        f"Приглашай друзей и получай <b>+{REFERRAL_BONUS} ⭐</b> за каждого друга (покупка от {REFERRAL_MIN_AMOUNT} ₽).\n\n"
        f"<blockquote>🔗 <b>Ссылка:</b> <code>{ref_link}</code>\n"
        f"👥 <b>Приглашено:</b> <b>{get_referrals_count(uid)}</b>\n"
        f"⭐ <b>Баланс:</b> <b>{get_balance(uid)}</b></blockquote>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏆 Лидерборд", callback_data="ref_leaderboard")],
            [InlineKeyboardButton(text="📋 Мои рефералы", callback_data="my_referrals_list")],
            [InlineKeyboardButton(text="📤 Вывести звёзды", callback_data="withdraw_stars")],
            [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
        ]
    )
    await send_section(message, "referrals", text, kb)


@rt.callback_query(F.data == "ref")
async def ref_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    uid = callback.from_user.id
    bot_username = (await callback.bot.get_me()).username
    ref_link = f"https://t.me/{bot_username}?start=ref_{uid}"
    text = (
        "<b>👥 РЕФЕРАЛЬНАЯ СИСТЕМА</b>\n\n"
        f"<blockquote>🔗 <b>Ссылка:</b> <code>{ref_link}</code>\n"
        f"👥 <b>Приглашено:</b> <b>{get_referrals_count(uid)}</b>\n"
        f"⭐ <b>Баланс:</b> <b>{get_balance(uid)}</b></blockquote>"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏆 Лидерборд", callback_data="ref_leaderboard")],
            [InlineKeyboardButton(text="📋 Мои рефералы", callback_data="my_referrals_list")],
            [InlineKeyboardButton(text="📤 Вывести звёзды", callback_data="withdraw_stars")],
            [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
        ]
    )
    await safe_edit(callback, text, kb)
    await callback.answer()


@rt.callback_query(F.data == "ref_leaderboard")
async def ref_leaderboard_callback(callback: CallbackQuery):
    uid = callback.from_user.id
    top_users = bot_db.get_top_referrers(10)
    lines = ["<b>🏆 ЛИДЕРБОРД РЕФЕРАЛОВ</b>\n"]
    if not top_users:
        lines.append("<i>Пока никто не пригласил друзей.</i>")
    else:
        for idx, (ref_id, cnt) in enumerate(top_users, 1):
            s = str(ref_id)
            masked = s[:4] + "***" if len(s) >= 6 else s
            lines.append(f"{idx}. <code>ID {masked}</code>{' (Вы)' if ref_id == uid else ''} — <b>{cnt}</b> чел.")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="« Назад", callback_data="ref")]])
    await safe_edit(callback, "\n".join(lines), kb)
    await callback.answer()


@rt.callback_query(F.data == "my_referrals_list")
async def my_referrals_list_callback(callback: CallbackQuery):
    uid = callback.from_user.id
    ref_ids = bot_db.get_referrals_list(uid)
    lines = [f"<b>📋 ВАШИ РЕФЕРАЛЫ ({len(ref_ids)})</b>\n"]
    for idx, r_id in enumerate(ref_ids[:20], 1):
        st = f"✅ +{REFERRAL_BONUS} ⭐" if bot_db.has_received_bonus_for(r_id) else "⏳ Ждём покупку"
        lines.append(f"{idx}. <code>ID {str(r_id)[:4]}***</code> — {st}")
    if not ref_ids:
        lines.append("<i>Список пуст.</i>")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="« Назад", callback_data="ref")]])
    await safe_edit(callback, "\n".join(lines), kb)
    await callback.answer()


@rt.callback_query(F.data == "withdraw_stars")
async def withdraw_stars_callback(callback: CallbackQuery, state: FSMContext):
    bal = get_balance(callback.from_user.id)
    await state.set_state(WithdrawState.waiting_for_amount)
    await safe_edit(
        callback,
        f"<b>📤 ВЫВОД БОНУСНЫХ ЗВЁЗД</b>\n\n<blockquote>Баланс: <b>{bal} ⭐</b> | Минимум: <b>{MIN_WITHDRAW} ⭐</b></blockquote>\n\nНапишите число:",
        InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ Отмена", callback_data="back_to_menu")]]),
    )
    await callback.answer()


@rt.message(WithdrawState.waiting_for_amount)
async def process_withdraw_amount(message: Message, state: FSMContext):
    raw = (message.text or "").strip()
    if not re.fullmatch(r"\d+", raw):
        await message.answer("❌ Введите целое число.")
        return
    amt = int(raw)
    bal = get_balance(message.from_user.id)
    if amt < MIN_WITHDRAW or amt > bal:
        await message.answer(f"❌ Доступно от {MIN_WITHDRAW} до {bal} ⭐.")
        return
    set_balance(message.from_user.id, bal - amt)
    await state.clear()
    await message.answer(f"✅ Заявка на вывод <b>{amt} ⭐</b> отправлена администратору!", reply_markup=get_main_reply_keyboard(message.from_user.id, message.from_user.username or ""), parse_mode="HTML")
    for aid in list(set([ADMIN_ID] + ADMIN_IDS)):
        try:
            await message.bot.send_message(
                aid,
                f"📤 <b>Заявка на вывод реф. звёзд:</b> <b>{amt} ⭐</b> от @{message.from_user.username or message.from_user.id} (ID: <code>{message.from_user.id}</code>)",
                parse_mode="HTML",
            )
        except Exception:
            pass


@rt.message(F.text.in_({"🛟 Поддержка & Прочее", "🛟 Поддержка", "Поддержка", "⚙️ Прочее", "Прочее"}))
@rt.message(Command("more"))
@rt.message(Command("other"))
@rt.message(Command("docs"))
@rt.message(Command("contacts"))
async def text_support_and_other(message: Message, state: FSMContext):
    await state.set_state(UserStates.waiting_for_support)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💬 Написать в ЛС (@bull9bull)", url="https://t.me/bull9bull")],
            [InlineKeyboardButton(text="📑 Публичная оферта", url=OFERTA_URL)],
            [InlineKeyboardButton(text="📄 Документы сервиса", url=DOCS_URL)],
            [InlineKeyboardButton(text="🏠 В главное меню", callback_data="back_to_menu")],
        ]
    )
    await send_section(
        message,
        "support",
        "<b>🛟 Поддержка и документы GumStars</b>\n\n"
        "<blockquote>Опишите вашу проблему или номер заказа прямо в этот чат — сообщение попадёт администратору.\n\n"
        "👤 <b>Telegram:</b> @bull9bull\n"
        "📧 <b>Почта:</b> <code>gumsupport@gmail.com</code></blockquote>",
        kb,
    )


@rt.callback_query(F.data.in_({"open_other_menu", "show_contacts_only"}))
async def open_other_callback(callback: CallbackQuery):
    await safe_edit(
        callback,
        "<b>⚙️ Документы и контакты GumStars</b>\n\n"
        "<blockquote>👤 Telegram: @bull9bull\n📧 Почта: <code>gumsupport@gmail.com</code></blockquote>",
        get_other_inline_keyboard(),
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
    await message.answer(
        "📑 <b>Оферта, документы и политика возврата GumStars</b>",
        reply_markup=get_other_inline_keyboard(),
        parse_mode="HTML",
    )


@rt.message(UserStates.waiting_for_support)
async def process_support_message(message: Message, state: FSMContext):
    uid = message.from_user.id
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
    await message.answer("✅ Сообщение отправлено в поддержку!", reply_markup=get_main_reply_keyboard(uid, message.from_user.username or ""))
    await state.clear()
