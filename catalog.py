"""
Единый каталог товаров GumStars v2 для Telegram-бота и Mini App.
"""

import math

from config import (
    FALLBACK_USD_RUB,
    GRAM_VOLATILITY_BUFFER_PCT,
    MIN_COINSO_SBP_RUB,
    get_live_pricing_config,
    get_market_rates_cache,
    get_price_overrides,
    is_test_prices_active,
)

ESIM_COUNTRIES = {
    "turkey": {
        "name": "🇹🇷 Турция", "short": "Турция", "crypto_only": False,
        "tag": "Установите до вылета",
        "card_desc": "Только Турция · 4G/5G. Из-за местных регуляторных правил установите eSIM дома до вылета.",
    },
    "china": {
        "name": "🇨🇳 Китай", "short": "Китай", "crypto_only": False,
        "tag": "Без VPN (YouTube/TG)",
        "card_desc": "Только Китай · Работает без VPN: Google, Instagram, WhatsApp, Telegram и YouTube доступны сразу.",
    },
    "thailand": {
        "name": "🇹🇭 Таиланд", "short": "Таиланд", "crypto_only": False,
        "tag": "4G/5G + Wi-Fi раздача",
        "card_desc": "Только Таиланд (Пхукет, Бангкок, Паттайя, Самуи и др.) · 4G/5G, раздача Wi-Fi работает.",
    },
    "georgia": {
        "name": "🇬🇪 Грузия", "short": "Грузия", "crypto_only": False,
        "tag": "4G/5G + Wi-Fi раздача",
        "card_desc": "Только Грузия (Тбилиси, Батуми, Кутаиси, Гудаури и др.) · 4G/5G, раздача Wi-Fi работает.",
    },
    "vietnam": {
        "name": "🇻🇳 Вьетнам", "short": "Вьетнам", "crypto_only": False,
        "tag": "4G/5G + Wi-Fi раздача",
        "card_desc": "Только Вьетнам (Нячанг, Дананг, Фукуок, Ханой и др.) · 4G/5G, раздача Wi-Fi работает.",
    },
    "europe": {
        "name": "🇪🇺 Европа + UK (28 стран)", "short": "Европа + UK", "crypto_only": False,
        "tag": "28 стран ЕС + UK",
        "card_desc": "28 стран Европы и Великобритания (Франция, Германия, Италия, Испания, Польша, Нидерланды, UK и др.) - одна eSIM на весь маршрут.",
    },
    "global": {
        "name": "🌐 Global (199 стран)", "short": "Global 199", "crypto_only": True,
        "tag": "199 стран · Крипта",
        "card_desc": "Одна eSIM автоматически работает в 199 странах мира (идеально для пересадок и туров). Оплата только криптой.",
    },
}

ESIM_CARD_GUIDE = [
    "📶 Только интернет 4G/5G (без номера, звонков и SMS); ваша основная SIM продолжает работать, раздача Wi-Fi поддерживается.",
    "📱 Проверка до покупки: наберите *#06# (должна быть строка EID) или проверьте «Добавить eSIM» в настройках (телефон без SIM-lock).",
    "⏱ Срок начинается с первого подключения к сети в стране поездки (установить по QR можно заранее). Не удаляйте eSIM до конца поездки - восстановить нельзя.",
    "🔌 Как подключить: 1) Отсканируйте QR по Wi-Fi → 2) Включите eSIM для данных → 3) По прилёте включите «Роуминг данных».",
]

VPN_CARD_GUIDE = [
    "📲 Приложения: iOS — V2Box · Android и Windows — Hiddify (ссылки и пошаговые скриншоты бот выдаст после оплаты).",
    "🔑 После оплаты выберите своё устройство (iOS / Android / Windows) — бот пришлёт фотоинструкцию, ссылку на скачивание и ваш ключ (vless://).",
    "🛡 Сервер: Нидерланды (Амстердам) · Безлимитный трафик · Лимит: до 2 устройств одновременно.",
]

PRICES = {
    # === TELEGRAM STARS (автовыдача Gramix / Fragment) ===
    "prod_stars_50": {
        "amount": 78, "crypto_rub": 70, "usdt": 0.86,
        "title": "50 Telegram Stars", "type": "stars", "quantity": 50,
    },
    "prod_stars_100": {
        "amount": 156, "crypto_rub": 140, "usdt": 1.73,
        "title": "100 Telegram Stars", "type": "stars", "quantity": 100,
    },
    "prod_stars_150": {
        "amount": 234, "crypto_rub": 210, "usdt": 2.59,
        "title": "150 Telegram Stars", "type": "stars", "quantity": 150,
    },
    "prod_stars_250": {
        "amount": 390, "crypto_rub": 350, "usdt": 4.32,
        "title": "250 Telegram Stars", "type": "stars", "quantity": 250,
    },
    "prod_stars_500": {
        "amount": 780, "crypto_rub": 700, "usdt": 8.64,
        "title": "500 Telegram Stars", "type": "stars", "quantity": 500,
    },
    "prod_stars_1000": {
        "amount": 1560, "crypto_rub": 1400, "usdt": 17.28,
        "title": "1000 Telegram Stars", "type": "stars", "quantity": 1000,
    },
    "prod_stars_2500": {
        "amount": 3900, "crypto_rub": 3500, "usdt": 43.21,
        "title": "2500 Telegram Stars", "type": "stars", "quantity": 2500,
    },

    # === TELEGRAM PREMIUM (Полуавтомат: крипта 5–20 мин, СБП - до 24 часов) ===
    "prod_prem_3": {
        "amount": 1190, "crypto_rub": 1190, "usdt": 14.39,
        "title": "Telegram Premium (3 месяца)", "type": "premium", "months": 3, "crypto_only": False,
    },
    "prod_prem_6": {
        "amount": 1590, "crypto_rub": 1590, "usdt": 19.25,
        "title": "Telegram Premium (6 месяцев)", "type": "premium", "months": 6, "crypto_only": False,
    },
    "prod_prem_12": {
        "amount": 2890, "crypto_rub": 2890, "usdt": 34.95,
        "title": "Telegram Premium (12 месяцев)", "type": "premium", "months": 12, "crypto_only": False,
    },

    # === VPN (Нидерланды, Амстердам · до 2 устройств) ===
    "prod_vpn_1": {
        "amount": 179, "crypto_rub": 179, "usdt": 2.00,
        "title": "VPN Нидерланды (Амстердам) · 1 месяц", "type": "vpn", "months": 1,
        "note": "До 2 устройств · безлимитный трафик · Автомат (1–5 мин)",
    },
    "prod_vpn_3": {
        "amount": 429, "crypto_rub": 429, "usdt": 4.80,
        "title": "VPN Нидерланды (Амстердам) · 3 месяца", "type": "vpn", "months": 3,
        "note": "До 2 устройств · безлимитный трафик · Автомат (1–5 мин)",
    },
    "prod_vpn_6": {
        "amount": 799, "crypto_rub": 799, "usdt": 8.90,
        "title": "VPN Нидерланды (Амстердам) · 6 месяцев", "type": "vpn", "months": 6,
        "note": "До 2 устройств · безлимитный трафик · Автомат (1–5 мин)",
    },

    # === ПОДПИСКИ (1 месяц) ===
    "prod_sub_yt_1": {
        "amount": 499, "crypto_rub": 499, "usdt": 5.50,
        "title": "YouTube Premium · 1 месяц (Индивидуальная ссылка)", "type": "subscription",
        "service": "youtube",
        "eta_label": "5–20 мин (06:00–21:00 МСК)",
        "input_prompt": "Укажите ваш @username или email (ссылка придёт сюда в бот)",
        "note": "5–20 мин (06:00–21:00 МСК). Ночные заказы выполняются утром. Без входа в аккаунт, по ссылке.",
        "card_summary": "Индивидуальная · Без пароля (по ссылке) + YT Music",
        "card_guide": [
            "🎬 YouTube без рекламы, фоновый режим, офлайн-скачивание + YouTube Music (работает по всему миру).",
            "🔗 Индивидуальный план без пароля и входа в аккаунт: после оплаты отправим вам персональную ссылку активации.",
            "⏰ График выдачи: 5–20 мин (06:00–21:00 МСК). Ночные заказы обрабатываются утром.",
            "⚠️ На момент активации на аккаунте не должно быть активной подписки YouTube Premium.",
            "⏱ Ссылка действует 2 часа после выдачи (если не успели нажать, напишите в @bull9bull для перевыпуска).",
        ],
    },
    "prod_sub_sp_1": {
        "amount": 439, "crypto_rub": 439, "usdt": 4.85,
        "title": "Spotify Premium · 1 месяц (На ваш аккаунт)", "type": "subscription",
        "service": "spotify",
        "eta_label": "обычно ~1 ч, макс. до 6 ч (08:00–22:00 МСК)",
        "input_prompt": "Введите логин (или email) и пароль от вашего аккаунта Spotify",
        "note": "Ручная активация на ваш аккаунт: обычно до 1 часа, максимум до 6 часов (08:00–22:00 МСК). Ночные заказы выполняются утром.",
        "card_summary": "На ваш аккаунт · Гарантия 30 дней · Обычно ~1 ч (до 6 ч)",
        "card_guide": [
            "🎧 Официальная подписка Spotify Premium на 30 дней на ваш личный аккаунт (музыка без рекламы, офлайн, подкасты, 320 кбит/с).",
            "🌍 Работает в любой стране и регионе (при входе из РФ может понадобиться VPN).",
            "⏰ График выдачи: обычно ~1 час, максимум до 6 часов (08:00–22:00 МСК). Ночные заказы обрабатываются утром.",
            "🔐 Понадобятся логин (или email) и пароль от Spotify; на аккаунте не должно быть активной подписки Premium.",
            "🛡 Полная гарантия на весь период (30 дней): при сбое или отмене напишите в @bull9bull для замены или возврата.",
        ],
    },
    "prod_sub_nf_1": {
        "amount": 479, "crypto_rub": 479, "usdt": 5.30,
        "title": "Netflix Premium 4K · 1 месяц (1 устройство)", "type": "subscription",
        "service": "netflix",
        "eta_label": "5–20 мин (10:00–00:00 МСК)",
        "input_prompt": "Укажите устройство (Smart TV / телефон / ПК) и @username для выдачи",
        "note": "5–20 мин (10:00–00:00 МСК). Ночные заказы выполняются утром. Готовый профиль 4K Ultra HD.",
        "card_summary": "4K Ultra HD · 1 устройство · Готовый профиль",
        "card_guide": [
            "🍿 Полный каталог Netflix на 30 дней в максимальном качестве Ultra HD (4K) на 1 устройство.",
            "⏰ График выдачи: 5–20 мин (10:00–00:00 МСК). Ночные заказы обрабатываются утром.",
            "🔑 Выдаём готовый настроенный профиль с активной подпиской (для Smart TV поможем с кодом входа).",
            "⚠️ Не меняйте почту/пароль, не трогайте чужие профили и не входите с 2+ устройств; из РФ нужен VPN.",
        ],
    },

    # === eSIM (Только интернет-трафик, без номера телефона) ===
    "prod_esim_turkey_7d_1gb": {
        "amount": 165, "crypto_rub": 165, "usdt": 1.70,
        "title": "eSIM Турция · 7 дней · 1 ГБ", "type": "esim", "country": "turkey", "crypto_only": False,
    },
    "prod_esim_turkey_15d_3gb": {
        "amount": 370, "crypto_rub": 370, "usdt": 3.90,
        "title": "eSIM Турция · 15 дней · 3 ГБ", "type": "esim", "country": "turkey", "crypto_only": False,
    },
    "prod_esim_turkey_30d_3gb": {
        "amount": 390, "crypto_rub": 390, "usdt": 4.10,
        "title": "eSIM Турция · 30 дней · 3 ГБ", "type": "esim", "country": "turkey", "crypto_only": False,
    },
    "prod_esim_china_7d_1gb": {
        "amount": 165, "crypto_rub": 165, "usdt": 1.70,
        "title": "eSIM Китай · 7 дней · 1 ГБ", "type": "esim", "country": "china", "crypto_only": False,
    },
    "prod_esim_china_15d_3gb": {
        "amount": 360, "crypto_rub": 360, "usdt": 3.80,
        "title": "eSIM Китай · 15 дней · 3 ГБ", "type": "esim", "country": "china", "crypto_only": False,
    },
    "prod_esim_thailand_7d_1gb": {
        "amount": 179, "crypto_rub": 179, "usdt": 1.85,
        "title": "eSIM Таиланд · 7 дней · 1 ГБ", "type": "esim", "country": "thailand", "crypto_only": False,
    },
    "prod_esim_thailand_30d_3gb": {
        "amount": 450, "crypto_rub": 450, "usdt": 4.70,
        "title": "eSIM Таиланд · 30 дней · 3 ГБ", "type": "esim", "country": "thailand", "crypto_only": False,
    },
    "prod_esim_georgia_7d_1gb": {
        "amount": 275, "crypto_rub": 275, "usdt": 2.90,
        "title": "eSIM Грузия · 7 дней · 1 ГБ", "type": "esim", "country": "georgia", "crypto_only": False,
    },
    "prod_esim_georgia_15d_3gb": {
        "amount": 540, "crypto_rub": 540, "usdt": 5.70,
        "title": "eSIM Грузия · 15 дней · 3 ГБ", "type": "esim", "country": "georgia", "crypto_only": False,
    },
    "prod_esim_vietnam_7d_1gb": {
        "amount": 190, "crypto_rub": 190, "usdt": 2.00,
        "title": "eSIM Вьетнам · 7 дней · 1 ГБ", "type": "esim", "country": "vietnam", "crypto_only": False,
    },
    "prod_esim_vietnam_15d_3gb": {
        "amount": 319, "crypto_rub": 319, "usdt": 3.35,
        "title": "eSIM Вьетнам · 15 дней · 3 ГБ", "type": "esim", "country": "vietnam", "crypto_only": False,
    },
    "prod_esim_europe_7d_1gb": {
        "amount": 240, "crypto_rub": 240, "usdt": 2.50,
        "title": "eSIM Европа + UK (28 стран) · 7 дней · 1 ГБ", "type": "esim", "country": "europe", "crypto_only": False,
    },
    "prod_esim_europe_15d_2gb": {
        "amount": 445, "crypto_rub": 445, "usdt": 4.65,
        "title": "eSIM Европа + UK (28 стран) · 15 дней · 2 ГБ", "type": "esim", "country": "europe", "crypto_only": False,
    },
    "prod_esim_europe_30d_3gb": {
        "amount": 495, "crypto_rub": 495, "usdt": 5.20,
        "title": "eSIM Европа + UK (28 стран) · 30 дней · 3 ГБ", "type": "esim", "country": "europe", "crypto_only": False,
    },
    "prod_esim_global_7d_1gb": {
        "amount": 0, "crypto_rub": 0, "usdt": 6.70,
        "title": "eSIM Global (199 стран) · 7 дней · 1 ГБ", "type": "esim", "country": "global", "crypto_only": True,
    },
    "prod_esim_global_30d_3gb": {
        "amount": 0, "crypto_rub": 0, "usdt": 11.90,
        "title": "eSIM Global (199 стран) · 30 дней · 3 ГБ", "type": "esim", "country": "global", "crypto_only": True,
    },
}

# Готовые шаблоны ответов администратору для ручной выдачи
DELIVERY_TEMPLATES = {
    "yt": {
        "btn": "▶️ Шаблон YouTube (ссылка)",
        "text": (
            "🎉 <b>YouTube Premium (1 месяц) — инструкция по активации:</b>\n\n"
            "<blockquote>1. Войдите в ваш аккаунт Google в браузере (на аккаунте не должно быть действующей подписки YouTube Premium).\n"
            "2. Откройте персональную ссылку активации, которую администратор отправит следующим сообщением, и подтвердите подключение.\n"
            "3. Ссылка действует <b>2 часа</b> — активируйте сразу после получения.</blockquote>\n\n"
            "<i>⚠️ Если ссылка истекла или возникла ошибка региона — напишите в @bull9bull для перевыпуска.</i>"
        ),
    },
    "sp": {
        "btn": "🎧 Шаблон Spotify (активировано)",
        "text": (
            "🎧 <b>Spotify Premium (1 месяц) активирован на ваш аккаунт!</b>\n\n"
            "<blockquote>Подписка подключена на 30 дней (полная гарантия на весь период). Перезапустите приложение Spotify, чтобы статус обновился.</blockquote>\n\n"
            "<i>При входе из РФ может понадобиться VPN. Если возникнут вопросы — напишите в @bull9bull.</i>"
        ),
    },
    "nf": {
        "btn": "🍿 Шаблон Netflix (4K, 1 мес)",
        "text": (
            "🍿 <b>Netflix Premium 4K (1 месяц) готов к выдаче!</b>\n\n"
            "<blockquote>Не меняйте пароль/почту, не трогайте чужие профили и используйте только на 1 устройстве (тариф Premium 4K Ultra HD).</blockquote>\n\n"
            "<i>Администратор приложит данные входа следующим сообщением (или используйте команду /reply).</i>"
        ),
    },
    "vpn": {
        "btn": "🛡 Шаблон VPN (гайд подключения)",
        "text": (
            "🛡 <b>Ваш VPN (Нидерланды · Амстердам) — инструкция по подключению:</b>\n\n"
            "<blockquote>1. Скачайте приложение для вашего устройства:\n"
            "• <b>iOS (V2Box):</b> https://apps.apple.com/us/app/v2box-v2ray-client/id6446814690?l=ru\n"
            "• <b>Android (Hiddify):</b> https://play.google.com/store/apps/details?id=app.hiddify.com\n"
            "• <b>Windows (Hiddify):</b> https://hiddify.com\n"
            "2. Скопируйте выданный ключ (vless://), откройте приложение, нажмите <b>«+» → «Clipboard»</b> (в V2Box — раздел <b>Configs → Clipboard</b>) и подключитесь.\n"
            "3. Лимит: <b>до 2 устройств</b> одновременно.</blockquote>"
        ),
    },
    "esim": {
        "btn": "🌍 Шаблон eSIM (гайд установки)",
        "text": (
            "🌍 <b>Ваша eSIM готова к установке!</b>\n\n"
            "<blockquote>• Включён <b>только интернет-трафик</b> (без номера телефона).\n"
            "• <b>iPhone:</b> Настройки ➔ Сотовая связь ➔ Добавить eSIM ➔ Отсканировать QR-код.\n"
            "• <b>Android:</b> Настройки ➔ Подключения ➔ Диспетчер SIM ➔ Добавить eSIM.\n"
            "• По прилёте включите <b>Роуминг данных (Data Roaming)</b> для этой eSIM.</blockquote>"
        ),
    },
}


def _norm_lang(lang: str | None) -> str:
    s = str(lang or "ru").strip().lower().split("-")[0].split("_")[0]
    if s in ("ua", "uk"):
        return "uk"
    return s if s in ("ru", "en", "es", "uk") else "ru"


ESIM_COUNTRIES_L10N = {
    "en": {
        "turkey": {
            "name": "🇹🇷 Turkey", "short": "Turkey",
            "tag": "Install before flight",
            "card_desc": "Turkey only · 4G/5G. Due to local regulations, install your eSIM at home before departure.",
        },
        "china": {
            "name": "🇨🇳 China", "short": "China",
            "tag": "No VPN needed",
            "card_desc": "China only · Works without VPN: Google, Instagram, WhatsApp, Telegram & YouTube work right away.",
        },
        "thailand": {
            "name": "🇹🇭 Thailand", "short": "Thailand",
            "tag": "4G/5G + Hotspot",
            "card_desc": "Thailand only (Phuket, Bangkok, Pattaya, Samui, etc.) · 4G/5G, Wi-Fi hotspot supported.",
        },
        "georgia": {
            "name": "🇬🇪 Georgia", "short": "Georgia",
            "tag": "4G/5G + Hotspot",
            "card_desc": "Georgia only (Tbilisi, Batumi, Kutaisi, Gudauri, etc.) · 4G/5G, Wi-Fi hotspot supported.",
        },
        "vietnam": {
            "name": "🇻🇳 Vietnam", "short": "Vietnam",
            "tag": "4G/5G + Hotspot",
            "card_desc": "Vietnam only (Nha Trang, Da Nang, Phu Quoc, Hanoi, etc.) · 4G/5G, Wi-Fi hotspot supported.",
        },
        "europe": {
            "name": "🇪🇺 Europe + UK (28 countries)", "short": "Europe + UK",
            "tag": "28 EU + UK",
            "card_desc": "28 European countries & UK (France, Germany, Italy, Spain, Poland, Netherlands, UK, etc.) - one eSIM for the whole trip.",
        },
        "global": {
            "name": "🌐 Global (199 countries)", "short": "Global 199",
            "tag": "199 countries · Crypto",
            "card_desc": "One eSIM works automatically in 199 countries worldwide (ideal for layovers and multi-country tours). Crypto only.",
        },
    },
    "es": {
        "turkey": {
            "name": "🇹🇷 Turquía", "short": "Turquía",
            "tag": "Instalar antes del vuelo",
            "card_desc": "Solo Turquía · 4G/5G. Por normativa local, instala la eSIM en casa antes de volar.",
        },
        "china": {
            "name": "🇨🇳 China", "short": "China",
            "tag": "Sin VPN (YouTube/TG)",
            "card_desc": "Solo China · Funciona sin VPN: Google, Instagram, WhatsApp, Telegram y YouTube disponibles.",
        },
        "thailand": {
            "name": "🇹🇭 Tailandia", "short": "Tailandia",
            "tag": "4G/5G + Hotspot",
            "card_desc": "Solo Tailandia (Phuket, Bangkok, Pattaya, Samui, etc.) · 4G/5G, compartir Wi-Fi compatible.",
        },
        "georgia": {
            "name": "🇬🇪 Georgia", "short": "Georgia",
            "tag": "4G/5G + Hotspot",
            "card_desc": "Solo Georgia (Tiflis, Batumi, Kutaisi, etc.) · 4G/5G, compartir Wi-Fi compatible.",
        },
        "vietnam": {
            "name": "🇻🇳 Vietnam", "short": "Vietnam",
            "tag": "4G/5G + Hotspot",
            "card_desc": "Solo Vietnam (Nha Trang, Da Nang, Phu Quoc, Hanói, etc.) · 4G/5G, compartir Wi-Fi compatible.",
        },
        "europe": {
            "name": "🇪🇺 Europa + UK (28 países)", "short": "Europa + UK",
            "tag": "28 UE + UK",
            "card_desc": "28 países de Europa y Reino Unido (Francia, Alemania, Italia, España, Polonia, Países Bajos, UK, etc.) - una sola eSIM.",
        },
        "global": {
            "name": "🌐 Global (199 países)", "short": "Global 199",
            "tag": "199 países · Cripto",
            "card_desc": "Una eSIM funciona automáticamente en 199 países (ideal para escalas y tours). Pago solo en cripto.",
        },
    },
    "uk": {
        "turkey": {
            "name": "🇹🇷 Туреччина", "short": "Туреччина",
            "tag": "Встановити до вильоту",
            "card_desc": "Лише Туреччина · 4G/5G. Через місцеві правила встановіть eSIM вдома до вильоту.",
        },
        "china": {
            "name": "🇨🇳 Китай", "short": "Китай",
            "tag": "Без VPN (YouTube/TG)",
            "card_desc": "Лише Китай · Працює без VPN: Google, Instagram, WhatsApp, Telegram та YouTube доступні одразу.",
        },
        "thailand": {
            "name": "🇹🇭 Таїланд", "short": "Таїланд",
            "tag": "4G/5G + Wi-Fi роздача",
            "card_desc": "Лише Таїланд (Пхукет, Бангкок, Паттайя, Самуї тощо) · 4G/5G, роздача Wi-Fi працює.",
        },
        "georgia": {
            "name": "🇬🇪 Грузія", "short": "Грузія",
            "tag": "4G/5G + Wi-Fi роздача",
            "card_desc": "Лише Грузія (Тбілісі, Батумі, Кутаїсі, Гудаурі тощо) · 4G/5G, роздача Wi-Fi працює.",
        },
        "vietnam": {
            "name": "🇻🇳 В'єтнам", "short": "В'єтнам",
            "tag": "4G/5G + Wi-Fi роздача",
            "card_desc": "Лише В'єтнам (Нячанг, Дананг, Фукуок, Ханой тощо) · 4G/5G, роздача Wi-Fi працює.",
        },
        "europe": {
            "name": "🇪🇺 Європа + UK (28 країн)", "short": "Європа + UK",
            "tag": "28 країн ЄС + UK",
            "card_desc": "28 країн Європи та Велика Британія (Франція, Німеччина, Італія, Іспанія, Польща, Нідерланди, UK тощо) - одна eSIM.",
        },
        "global": {
            "name": "🌐 Global (199 країн)", "short": "Global 199",
            "tag": "199 країн · Крипта",
            "card_desc": "Одна eSIM автоматично працює у 199 країнах світу (ідеально для пересадок і турів). Лише крипта.",
        },
    },
}

ESIM_CARD_GUIDE_L10N = {
    "en": [
        "📶 Data only 4G/5G (no phone number, calls or SMS); your primary SIM keeps working, Wi-Fi hotspot supported.",
        "📱 Check before purchase: dial *#06# (must show EID) or check «Add eSIM» in settings (carrier-unlocked phone).",
        "⏱ Validity starts on first network connection abroad (install QR beforehand). Do not delete eSIM before trip ends.",
        "🔌 How to connect: 1) Scan QR on Wi-Fi → 2) Enable eSIM for mobile data → 3) Turn on «Data Roaming» upon arrival.",
    ],
    "es": [
        "📶 Solo datos 4G/5G (sin número, llamadas ni SMS); tu SIM principal sigue funcionando y soporta hotspot.",
        "📱 Verifica antes de comprar: marca *#06# (debe aparecer EID) o revisa «Añadir eSIM» en ajustes (teléfono libre).",
        "⏱ El plazo inicia al conectarse por primera vez en el país destino (instala antes). No borres la eSIM.",
        "🔌 Conexión: 1) Escanea el QR por Wi-Fi → 2) Activa eSIM para datos → 3) Activa «Itinerancia de datos» al llegar.",
    ],
    "uk": [
        "📶 Лише інтернет 4G/5G (без номера, дзвінків і SMS); основна SIM працює далі, роздача Wi-Fi підтримується.",
        "📱 Перевірка до покупки: наберіть *#06# (має бути рядок EID) або перевірте «Додати eSIM» у налаштуваннях.",
        "⏱ Термін починається з першого підключення до мережі в країні подорожі. Не видаляйте eSIM до кінця поїздки.",
        "🔌 Як підключити: 1) Відскануйте QR по Wi-Fi → 2) Увімкніть eSIM для даних → 3) Увімкніть «Роумінг даних».",
    ],
}

VPN_CARD_GUIDE_L10N = {
    "en": [
        "📲 Apps: iOS — V2Box · Android & Windows — Hiddify (download links and step-by-step screenshots sent after payment).",
        "🔑 After payment choose your OS (iOS / Android / Windows) — the bot sends photo steps, download link, and your key (vless://).",
        "🛡 Server: Netherlands (Amsterdam) · Unlimited traffic · Up to 2 devices simultaneously.",
    ],
    "es": [
        "📲 Apps: iOS — V2Box · Android y Windows — Hiddify (el bot envía enlaces y capturas paso a paso tras el pago).",
        "🔑 Tras pagar elige tu sistema (iOS / Android / Windows) y recibirás guía con fotos, enlace y clave (vless://).",
        "🛡 Servidor: Países Bajos (Ámsterdam) · Tráfico ilimitado · Hasta 2 dispositivos a la vez.",
    ],
    "uk": [
        "📲 Додатки: iOS — V2Box · Android і Windows — Hiddify (посилання та фотоінструкцію бот надішле після оплати).",
        "🔑 Після оплати оберіть пристрій (iOS / Android / Windows) — бот надішле фото-кроки, посилання та ключ (vless://).",
        "🛡 Сервер: Нідерланди (Амстердам) · Безлімітний трафік · Ліміт: до 2 пристроїв одночасно.",
    ],
}

DELIVERY_TEMPLATES_L10N = {
    "en": {
        "yt": (
            "🎉 <b>YouTube Premium (1 month) - activation guide:</b>\n\n"
            "<blockquote>1. Sign in to your Google account in your browser (make sure no active YouTube Premium is currently running).\n"
            "2. Open the personal activation link sent by the admin and confirm activation.\n"
            "3. The link is valid for <b>2 hours</b> - please activate right after receiving it.</blockquote>\n\n"
            "<i>⚠️ If the link expires or you see a region issue, message @bull9bull for a reissue.</i>"
        ),
        "sp": (
            "🎧 <b>Spotify Premium (1 month) activated on your account!</b>\n\n"
            "<blockquote>Subscription is active for 30 days (full warranty for the whole period). Restart the Spotify app to refresh your status.</blockquote>\n\n"
            "<i>If you need help or a replacement, contact @bull9bull.</i>"
        ),
        "nf": (
            "🍿 <b>Netflix Premium 4K (1 month) is ready!</b>\n\n"
            "<blockquote>Do not change the password/email, do not edit other profiles, and use on 1 device only (Premium 4K Ultra HD).</blockquote>\n\n"
            "<i>An admin will send your login details next.</i>"
        ),
        "vpn": (
            "🛡 <b>Your VPN (Netherlands · Amsterdam) — setup guide:</b>\n\n"
            "<blockquote>1. Download the app for your device:\n"
            "• <b>iOS (V2Box):</b> https://apps.apple.com/us/app/v2box-v2ray-client/id6446814690?l=ru\n"
            "• <b>Android (Hiddify):</b> https://play.google.com/store/apps/details?id=app.hiddify.com\n"
            "• <b>Windows (Hiddify):</b> https://hiddify.com\n"
            "2. Copy the key (vless://), open the app, tap <b>«+» → «Clipboard»</b> (in V2Box: <b>Configs → Clipboard</b>) and connect.\n"
            "3. Limit: <b>up to 2 devices</b> simultaneously.</blockquote>"
        ),
        "esim": (
            "🌍 <b>Your eSIM is ready to install!</b>\n\n"
            "<blockquote>• Includes <b>mobile data only</b> (no phone number).\n"
            "• <b>iPhone:</b> Settings ➔ Cellular ➔ Add eSIM ➔ Scan QR code.\n"
            "• <b>Android:</b> Settings ➔ Connections ➔ SIM Manager ➔ Add eSIM.\n"
            "• Turn on <b>Data Roaming</b> for this eSIM once you arrive.</blockquote>"
        ),
    },
    "es": {
        "yt": (
            "🎉 <b>YouTube Premium (1 mes) - guía de activación:</b>\n\n"
            "<blockquote>1. Inicia sesión en tu cuenta Google en el navegador (sin suscripción activa actual).\n"
            "2. Abre el enlace personal de activación que enviará el administrador y confirma.\n"
            "3. El enlace caduca en <b>2 horas</b> - actívalo en cuanto lo recibas.</blockquote>\n\n"
            "<i>⚠️ Si caduca el enlace o hay error de región, escribe a @bull9bull para reemitirlo.</i>"
        ),
        "sp": (
            "🎧 <b>¡Spotify Premium (1 mes) activado en tu cuenta!</b>\n\n"
            "<blockquote>Suscripción activa por 30 días (garantía total durante todo el período). Reinicia la app de Spotify para ver el estado.</blockquote>\n\n"
            "<i>¿Dudas o soporte? Escribe a @bull9bull.</i>"
        ),
        "nf": (
            "🍿 <b>¡Netflix Premium 4K (1 mes) listo!</b>\n\n"
            "<blockquote>No cambies contraseña/correo ni toques otros perfiles; úsalo solo en 1 dispositivo (Ultra HD 4K).</blockquote>\n\n"
            "<i>El administrador te enviará los datos de acceso a continuación.</i>"
        ),
        "vpn": (
            "🛡 <b>Tu VPN (Países Bajos · Ámsterdam) — guía rápida:</b>\n\n"
            "<blockquote>1. Descarga la app para tu dispositivo:\n"
            "• <b>iOS (V2Box):</b> https://apps.apple.com/us/app/v2box-v2ray-client/id6446814690?l=ru\n"
            "• <b>Android (Hiddify):</b> https://play.google.com/store/apps/details?id=app.hiddify.com\n"
            "• <b>Windows (Hiddify):</b> https://hiddify.com\n"
            "2. Copia tu clave (vless://), abre la app, pulsa <b>«+» → «Clipboard»</b> (en V2Box: <b>Configs → Clipboard</b>) y conéctate.\n"
            "3. Límite: <b>hasta 2 dispositivos</b> a la vez.</blockquote>"
        ),
        "esim": (
            "🌍 <b>¡Tu eSIM está lista para instalar!</b>\n\n"
            "<blockquote>• Incluye <b>solo datos móviles</b> (sin número telefónico).\n"
            "• <b>iPhone:</b> Ajustes ➔ Datos móviles ➔ Añadir eSIM ➔ Escanear QR.\n"
            "• <b>Android:</b> Ajustes ➔ Conexiones ➔ Gestor SIM ➔ Añadir eSIM.\n"
            "• Activa <b>Itinerancia de datos</b> al llegar a destino.</blockquote>"
        ),
    },
    "uk": {
        "yt": (
            "🎉 <b>YouTube Premium (1 місяць) - інструкція з активації:</b>\n\n"
            "<blockquote>1. Увійдіть у ваш акаунт Google у браузері (на акаунті не повинно бути активної підписки зараз).\n"
            "2. Відкрийте персональне посилання активації, яке надішле адміністратор, і підтвердіть підключення.\n"
            "3. Посилання діє <b>2 години</b> - активуйте одразу після отримання.</blockquote>\n\n"
            "<i>⚠️ Якщо посилання спливло або виникла помилка регіону - напишіть @bull9bull для перевипуску.</i>"
        ),
        "sp": (
            "🎧 <b>Spotify Premium (1 місяць) активовано на ваш акаунт!</b>\n\n"
            "<blockquote>Підписку підключено на 30 днів (повна гарантія на весь період). Перезапустіть додаток Spotify, щоб оновився статус.</blockquote>\n\n"
            "<i>Якщо виникнуть питання — напишіть @bull9bull.</i>"
        ),
        "nf": (
            "🍿 <b>Netflix Premium 4K (1 місяць) готовий до видачі!</b>\n\n"
            "<blockquote>Не змінюйте пароль/пошту, не чіпайте чужі профілі та використовуйте лише на 1 пристрої (Ultra HD 4K).</blockquote>\n\n"
            "<i>Адміністратор надішле дані входу наступним повідомленням.</i>"
        ),
        "vpn": (
            "🛡 <b>Ваш VPN (Нідерланди · Амстердам) — інструкція з підключення:</b>\n\n"
            "<blockquote>1. Завантажте додаток для вашого пристрою:\n"
            "• <b>iOS (V2Box):</b> https://apps.apple.com/us/app/v2box-v2ray-client/id6446814690?l=ru\n"
            "• <b>Android (Hiddify):</b> https://play.google.com/store/apps/details?id=app.hiddify.com\n"
            "• <b>Windows (Hiddify):</b> https://hiddify.com\n"
            "2. Скопіюйте ключ (vless://), відкрийте додаток, натисніть <b>«+» → «Clipboard»</b> (у V2Box — <b>Configs → Clipboard</b>) та підключіться.\n"
            "3. Ліміт: <b>до 2 пристроїв</b> одночасно.</blockquote>"
        ),
        "esim": (
            "🌍 <b>Ваша eSIM готова до встановлення!</b>\n\n"
            "<blockquote>• Включено <b>лише інтернет-трафік</b> (без номера телефону).\n"
            "• <b>iPhone:</b> Параметри ➔ Стільникові дані ➔ Додати eSIM ➔ Сканувати QR-код.\n"
            "• <b>Android:</b> Налаштування ➔ Підключення ➔ Диспетчер SIM ➔ Додати eSIM.\n"
            "• Після прильоту увімкніть <b>Роумінг даних</b> для цієї eSIM.</blockquote>"
        ),
    },
}

PRODUCT_L10N = {
    "en": {
        "prod_prem_3": {"title": "Telegram Premium (3 months)"},
        "prod_prem_6": {"title": "Telegram Premium (6 months)"},
        "prod_prem_12": {"title": "Telegram Premium (12 months)"},
        "prod_vpn_1": {"title": "VPN Netherlands (Amsterdam) · 1 month", "note": "Up to 2 devices · unlimited traffic · Auto (1–5 min)"},
        "prod_vpn_3": {"title": "VPN Netherlands (Amsterdam) · 3 months", "note": "Up to 2 devices · unlimited traffic · Auto (1–5 min)"},
        "prod_vpn_6": {"title": "VPN Netherlands (Amsterdam) · 6 months", "note": "Up to 2 devices · unlimited traffic · Auto (1–5 min)"},
        "prod_sub_yt_1": {
            "title": "YouTube Premium · 1 month (Individual Link)",
            "eta_label": "5–20 min (06:00–21:00 MSK / UTC+3)",
            "input_prompt": "Enter your @username or email (we'll send the activation link here)",
            "note": "5–20 min (06:00–21:00 MSK). Night orders are fulfilled next morning. No login required.",
            "card_summary": "Individual · No password (via link) + YT Music",
            "card_guide": [
                "🎬 Ad-free YouTube, background play, offline downloads + YouTube Music (worldwide).",
                "🔗 Individual plan with no password or account login: you receive a personal activation link.",
                "⏰ Delivery hours: 5–20 min (06:00–21:00 MSK / UTC+3). Night orders are processed next morning.",
                "⚠️ You must have no active YouTube Premium subscription on your account when activating.",
                "⏱ Activation link is valid for 2 hours after delivery (contact @bull9bull to reissue if needed).",
            ],
        },
        "prod_sub_sp_1": {
            "title": "Spotify Premium · 1 month (On your account)",
            "eta_label": "usually ~1h, max 6h (08:00–22:00 MSK / UTC+3)",
            "input_prompt": "Enter your Spotify username (or email) and password",
            "note": "Manual activation on your account: usually within 1 hour, max up to 6 hours (08:00–22:00 MSK). Night orders fulfilled next morning.",
            "card_summary": "On your account · 30-day warranty · Usually ~1h (up to 6h)",
            "card_guide": [
                "🎧 Official Spotify Premium for 30 days on your personal account (ad-free, offline, podcasts, 320 kbps).",
                "🌍 Works in any country/region (VPN may be needed in restricted regions).",
                "⏰ Delivery schedule: usually ~1 hour, max up to 6 hours (08:00–22:00 MSK / UTC+3). Night orders are processed next morning.",
                "🔐 Enter your Spotify username (or email) and password; your account must have no active Premium plan.",
                "🛡 Full warranty for the entire paid period (30 days): contact @bull9bull for replacement or refund if needed.",
            ],
        },
        "prod_sub_nf_1": {
            "title": "Netflix Premium 4K · 1 month (1 device)",
            "eta_label": "5–20 min (10:00–00:00 MSK / UTC+3)",
            "input_prompt": "Enter your device (Smart TV / phone / PC) & @username",
            "note": "5–20 min (10:00–00:00 MSK). Night orders are fulfilled next morning. Ready 4K profile.",
            "card_summary": "4K Ultra HD · 1 device · Ready profile",
            "card_guide": [
                "🍿 Full Netflix catalog for 30 days in Ultra HD (4K) on 1 device.",
                "⏰ Delivery hours: 5–20 min (10:00–00:00 MSK / UTC+3). Night orders are processed next morning.",
                "🔑 You receive a ready-made profile with an active subscription (we assist with Smart TV login codes).",
                "⚠️ Do not change email/password, touch other profiles, or log in on 2+ devices.",
            ],
        },
        "prod_esim_turkey_7d_1gb": {"title": "eSIM Turkey · 7 days · 1 GB"},
        "prod_esim_turkey_15d_3gb": {"title": "eSIM Turkey · 15 days · 3 GB"},
        "prod_esim_turkey_30d_3gb": {"title": "eSIM Turkey · 30 days · 3 GB"},
        "prod_esim_china_7d_1gb": {"title": "eSIM China · 7 days · 1 GB"},
        "prod_esim_china_15d_3gb": {"title": "eSIM China · 15 days · 3 GB"},
        "prod_esim_thailand_7d_1gb": {"title": "eSIM Thailand · 7 days · 1 GB"},
        "prod_esim_thailand_30d_3gb": {"title": "eSIM Thailand · 30 days · 3 GB"},
        "prod_esim_georgia_7d_1gb": {"title": "eSIM Georgia · 7 days · 1 GB"},
        "prod_esim_georgia_15d_3gb": {"title": "eSIM Georgia · 15 days · 3 GB"},
        "prod_esim_vietnam_7d_1gb": {"title": "eSIM Vietnam · 7 days · 1 GB"},
        "prod_esim_vietnam_15d_3gb": {"title": "eSIM Vietnam · 15 days · 3 GB"},
        "prod_esim_europe_7d_1gb": {"title": "eSIM Europe + UK (28 countries) · 7 days · 1 GB"},
        "prod_esim_europe_15d_2gb": {"title": "eSIM Europe + UK (28 countries) · 15 days · 2 GB"},
        "prod_esim_europe_30d_3gb": {"title": "eSIM Europe + UK (28 countries) · 30 days · 3 GB"},
        "prod_esim_global_7d_1gb": {"title": "eSIM Global (199 countries) · 7 days · 1 GB"},
        "prod_esim_global_30d_3gb": {"title": "eSIM Global (199 countries) · 30 days · 3 GB"},
    },
    "es": {
        "prod_prem_3": {"title": "Telegram Premium (3 meses)"},
        "prod_prem_6": {"title": "Telegram Premium (6 meses)"},
        "prod_prem_12": {"title": "Telegram Premium (12 meses)"},
        "prod_vpn_1": {"title": "VPN Países Bajos (Ámsterdam) · 1 mes", "note": "Hasta 2 dispositivos · tráfico ilimitado · Auto (1–5 min)"},
        "prod_vpn_3": {"title": "VPN Países Bajos (Ámsterdam) · 3 meses", "note": "Hasta 2 dispositivos · tráfico ilimitado · Auto (1–5 min)"},
        "prod_vpn_6": {"title": "VPN Países Bajos (Ámsterdam) · 6 meses", "note": "Hasta 2 dispositivos · tráfico ilimitado · Auto (1–5 min)"},
        "prod_sub_yt_1": {
            "title": "YouTube Premium · 1 mes (Enlace individual)",
            "eta_label": "5–20 min (06:00–21:00 MSK / UTC+3)",
            "input_prompt": "Escribe tu @username o correo (enviaremos el enlace aquí)",
            "note": "5–20 min (06:00–21:00 MSK). Pedidos nocturnos se entregan por la mañana. Sin contraseña.",
            "card_summary": "Individual · Sin contraseña (por enlace) + YT Music",
            "card_guide": [
                "🎬 YouTube sin anuncios, reproducción en segundo plano, descargas + YouTube Music.",
                "🔗 Plan individual sin contraseña ni acceso a la cuenta: recibes tu enlace de activación.",
                "⏰ Horario: 5–20 min (06:00–21:00 MSK / UTC+3). Los pedidos nocturnos se atienden por la mañana.",
                "⚠️ No debes tener una suscripción activa de YouTube Premium al activar.",
                "⏱ El enlace dura 2 horas tras enviarlo (escribe a @bull9bull si necesitas reemitirlo).",
            ],
        },
        "prod_sub_sp_1": {
            "title": "Spotify Premium · 1 mes (En tu cuenta)",
            "eta_label": "normalmente ~1h, máx. 6h (08:00–22:00 MSK / UTC+3)",
            "input_prompt": "Escribe tu usuario (o correo) y contraseña de Spotify",
            "note": "Activación manual en tu cuenta: normalmente en 1 hora, máx. 6 horas (08:00–22:00 MSK). Los pedidos nocturnos se entregan por la mañana.",
            "card_summary": "En tu cuenta · Garantía 30 días · Normalmente ~1h (máx. 6h)",
            "card_guide": [
                "🎧 Spotify Premium oficial por 30 días en tu cuenta personal (sin anuncios, offline, podcasts, 320 kbps).",
                "🌍 Funciona en cualquier país y región (puede requerir VPN en regiones restringidas).",
                "⏰ Horario de entrega: normalmente ~1 hora, máx. 6 horas (08:00–22:00 MSK / UTC+3). Los pedidos nocturnos se atienden por la mañana.",
                "🔐 Necesitamos tu usuario (o correo) y contraseña de Spotify; la cuenta no debe tener Premium activo.",
                "🛡 Garantía completa durante todo el período (30 días): escribe a @bull9bull para reemplazo o reembolso si falla.",
            ],
        },
        "prod_sub_nf_1": {
            "title": "Netflix Premium 4K · 1 mes (1 dispositivo)",
            "eta_label": "5–20 min (10:00–00:00 MSK / UTC+3)",
            "input_prompt": "Indica tu dispositivo (Smart TV / móvil / PC) y @username",
            "note": "5–20 min (10:00–00:00 MSK). Pedidos nocturnos se entregan por la mañana. Perfil 4K listo.",
            "card_summary": "4K Ultra HD · 1 dispositivo · Perfil listo",
            "card_guide": [
                "🍿 Catálogo completo de Netflix por 30 días en Ultra HD (4K) para 1 dispositivo.",
                "⏰ Horario: 5–20 min (10:00–00:00 MSK / UTC+3). Pedidos nocturnos se atienden por la mañana.",
                "🔑 Recibes un perfil listo con suscripción activa (ayudamos con el código en Smart TV).",
                "⚠️ No cambies correo/contraseña, otros perfiles ni entres desde 2+ dispositivos.",
            ],
        },
        "prod_esim_turkey_7d_1gb": {"title": "eSIM Turquía · 7 días · 1 GB"},
        "prod_esim_turkey_15d_3gb": {"title": "eSIM Turquía · 15 días · 3 GB"},
        "prod_esim_turkey_30d_3gb": {"title": "eSIM Turquía · 30 días · 3 GB"},
        "prod_esim_china_7d_1gb": {"title": "eSIM China · 7 días · 1 GB"},
        "prod_esim_china_15d_3gb": {"title": "eSIM China · 15 días · 3 GB"},
        "prod_esim_thailand_7d_1gb": {"title": "eSIM Tailandia · 7 días · 1 GB"},
        "prod_esim_thailand_30d_3gb": {"title": "eSIM Tailandia · 30 días · 3 GB"},
        "prod_esim_georgia_7d_1gb": {"title": "eSIM Georgia · 7 días · 1 GB"},
        "prod_esim_georgia_15d_3gb": {"title": "eSIM Georgia · 15 días · 3 GB"},
        "prod_esim_vietnam_7d_1gb": {"title": "eSIM Vietnam · 7 días · 1 GB"},
        "prod_esim_vietnam_15d_3gb": {"title": "eSIM Vietnam · 15 días · 3 GB"},
        "prod_esim_europe_7d_1gb": {"title": "eSIM Europa + UK (28 países) · 7 días · 1 GB"},
        "prod_esim_europe_15d_2gb": {"title": "eSIM Europa + UK (28 países) · 15 días · 2 GB"},
        "prod_esim_europe_30d_3gb": {"title": "eSIM Europa + UK (28 países) · 30 días · 3 GB"},
        "prod_esim_global_7d_1gb": {"title": "eSIM Global (199 países) · 7 días · 1 GB"},
        "prod_esim_global_30d_3gb": {"title": "eSIM Global (199 países) · 30 días · 3 GB"},
    },
    "uk": {
        "prod_prem_3": {"title": "Telegram Premium (3 місяці)"},
        "prod_prem_6": {"title": "Telegram Premium (6 місяців)"},
        "prod_prem_12": {"title": "Telegram Premium (12 місяців)"},
        "prod_vpn_1": {"title": "VPN Нідерланди (Амстердам) · 1 місяць", "note": "До 2 пристроїв · безліміт · Автомат (1–5 хв)"},
        "prod_vpn_3": {"title": "VPN Нідерланди (Амстердам) · 3 місяці", "note": "До 2 пристроїв · безліміт · Автомат (1–5 хв)"},
        "prod_vpn_6": {"title": "VPN Нідерланди (Амстердам) · 6 місяців", "note": "До 2 пристроїв · безліміт · Автомат (1–5 хв)"},
        "prod_sub_yt_1": {
            "title": "YouTube Premium · 1 місяць (Індивідуальне посилання)",
            "eta_label": "5–20 хв (06:00–21:00 МСК)",
            "input_prompt": "Вкажіть ваш @username або email (посилання надійде сюди в бот)",
            "note": "5–20 хв (06:00–21:00 МСК). Нічні замовлення виконуються вранці. Без пароля.",
            "card_summary": "Індивідуальна · Без пароля (за посиланням) + YT Music",
            "card_guide": [
                "🎬 YouTube без реклами, фоновий режим, офлайн + YouTube Music (працює по всьому світу).",
                "🔗 Індивідуальний план без пароля і входу в акаунт: отримуєте персональне посилання активації.",
                "⏰ Графік видачі: 5–20 хв (06:00–21:00 МСК). Нічні замовлення оформлюються вранці.",
                "⚠️ На момент активації на акаунті не повинно бути активної підписки YouTube Premium.",
                "⏱ Посилання діє 2 години після видачі (для перевипуску напишіть @bull9bull).",
            ],
        },
        "prod_sub_sp_1": {
            "title": "Spotify Premium · 1 місяць (На ваш акаунт)",
            "eta_label": "зазвичай ~1 год, макс. 6 год (08:00–22:00 МСК)",
            "input_prompt": "Введіть логін (або email) та пароль від вашого акаунту Spotify",
            "note": "Ручна активація на ваш акаунт: зазвичай протягом 1 години, максимум до 6 годин (08:00–22:00 МСК). Нічні замовлення вранці.",
            "card_summary": "На ваш акаунт · Гарантія 30 днів · Зазвичай ~1 год (до 6 год)",
            "card_guide": [
                "🎧 Офіційна підписка Spotify Premium на 30 днів на ваш особистий акаунт (без реклами, офлайн, подкасти, 320 кбіт/с).",
                "🌍 Працює в будь-якій країні та регіоні (при вході з РФ може знадобитися VPN).",
                "⏰ Графік видачі: зазвичай ~1 година, максимум до 6 годин (08:00–22:00 МСК). Нічні замовлення виконуються вранці.",
                "🔐 Потрібні логін (або email) та пароль від Spotify; на акаунті не повинно бути активної підписки Premium.",
                "🛡 Повна гарантія на весь оплачений період (30 днів): за потреби напишіть @bull9bull для заміни або повернення.",
            ],
        },
        "prod_sub_nf_1": {
            "title": "Netflix Premium 4K · 1 місяць (1 пристрій)",
            "eta_label": "5–20 хв (10:00–00:00 МСК)",
            "input_prompt": "Вкажіть пристрій (Smart TV / телефон / ПК) та @username",
            "note": "5–20 хв (10:00–00:00 МСК). Нічні замовлення виконуються вранці. Готовий 4K профіль.",
            "card_summary": "4K Ultra HD · 1 пристрій · Готовий профіль",
            "card_guide": [
                "🍿 Повний каталог Netflix на 30 днів у якості Ultra HD (4K) на 1 пристрій.",
                "⏰ Графік видачі: 5–20 хв (10:00–00:00 МСК). Нічні замовлення оформлюються вранці.",
                "🔑 Видаємо готовий профіль з активною підпискою (допоможемо з кодом для Smart TV).",
                "⚠️ Не змінюйте пошту/пароль, не чіпайте чужі профілі та не входьте з 2+ пристроїв.",
            ],
        },
        "prod_esim_turkey_7d_1gb": {"title": "eSIM Туреччина · 7 днів · 1 ГБ"},
        "prod_esim_turkey_15d_3gb": {"title": "eSIM Туреччина · 15 днів · 3 ГБ"},
        "prod_esim_turkey_30d_3gb": {"title": "eSIM Туреччина · 30 днів · 3 ГБ"},
        "prod_esim_china_7d_1gb": {"title": "eSIM Китай · 7 днів · 1 ГБ"},
        "prod_esim_china_15d_3gb": {"title": "eSIM Китай · 15 днів · 3 ГБ"},
        "prod_esim_thailand_7d_1gb": {"title": "eSIM Таїланд · 7 днів · 1 ГБ"},
        "prod_esim_thailand_30d_3gb": {"title": "eSIM Таїланд · 30 днів · 3 ГБ"},
        "prod_esim_georgia_7d_1gb": {"title": "eSIM Грузія · 7 днів · 1 ГБ"},
        "prod_esim_georgia_15d_3gb": {"title": "eSIM Грузія · 15 днів · 3 ГБ"},
        "prod_esim_vietnam_7d_1gb": {"title": "eSIM В'єтнам · 7 днів · 1 ГБ"},
        "prod_esim_vietnam_15d_3gb": {"title": "eSIM В'єтнам · 15 днів · 3 ГБ"},
        "prod_esim_europe_7d_1gb": {"title": "eSIM Європа + UK (28 країн) · 7 днів · 1 ГБ"},
        "prod_esim_europe_15d_2gb": {"title": "eSIM Європа + UK (28 країн) · 15 днів · 2 ГБ"},
        "prod_esim_europe_30d_3gb": {"title": "eSIM Європа + UK (28 країн) · 30 днів · 3 ГБ"},
        "prod_esim_global_7d_1gb": {"title": "eSIM Global (199 країн) · 7 днів · 1 ГБ"},
        "prod_esim_global_30d_3gb": {"title": "eSIM Global (199 країн) · 30 днів · 3 ГБ"},
    },
}


def get_esim_countries(lang: str = "ru") -> dict:
    l = _norm_lang(lang)
    ov_map = ESIM_COUNTRIES_L10N.get(l, {})
    res = {}
    for code, data in ESIM_COUNTRIES.items():
        merged = dict(data)
        if code in ov_map:
            merged.update(ov_map[code])
        res[code] = merged
    return res


def get_esim_card_guide(lang: str = "ru") -> list[str]:
    l = _norm_lang(lang)
    return list(ESIM_CARD_GUIDE_L10N.get(l) or ESIM_CARD_GUIDE)


def get_vpn_card_guide(lang: str = "ru") -> list[str]:
    l = _norm_lang(lang)
    return list(VPN_CARD_GUIDE_L10N.get(l) or VPN_CARD_GUIDE)


def get_delivery_template(tpl_key: str, lang: str = "ru") -> dict:
    l = _norm_lang(lang)
    base = DELIVERY_TEMPLATES.get(tpl_key, {"btn": tpl_key, "text": ""})
    loc_text = DELIVERY_TEMPLATES_L10N.get(l, {}).get(tpl_key)
    return {"btn": base.get("btn", tpl_key), "text": loc_text or base.get("text", "")}


VPN_PLATFORM_GUIDES = {
    "ios": {
        "app": "V2Box",
        "url": "https://apps.apple.com/us/app/v2box-v2ray-client/id6446814690?l=ru",
        "photos_ru": ["ios_ru.jpg"],
        "photos_en": ["ios_en.jpg"],
        "label": {"ru": "🍎 iOS (V2Box)", "en": "🍎 iOS (V2Box)", "es": "🍎 iOS (V2Box)", "uk": "🍎 iOS (V2Box)"},
        "caption": {
            "ru": (
                "🍎 <b>Инструкция для iOS (V2Box)</b>\n\n"
                "1️⃣ Скачайте <b>V2Box</b> по ссылке из следующего сообщения (Install).\n"
                "2️⃣ Откройте V2Box и нажмите на строку с ключом (переход в <b>Configs</b>).\n"
                "3️⃣ Скопируйте ваш VPN-ключ из следующего сообщения и нажмите <b>Clipboard</b>.\n"
                "4️⃣ Нажмите на кнопку включения справа внизу — готово!"
            ),
            "en": (
                "🍎 <b>iOS Setup Guide (V2Box)</b>\n\n"
                "1️⃣ Install <b>V2Box</b> using the link in the next message.\n"
                "2️⃣ Open V2Box and tap the key selector row to open <b>Configs</b>.\n"
                "3️⃣ Copy your VPN key from the next message and tap <b>Clipboard</b>.\n"
                "4️⃣ Tap the Power button at the bottom right to connect!"
            ),
            "es": (
                "🍎 <b>Guía para iOS (V2Box)</b>\n\n"
                "1️⃣ Descarga <b>V2Box</b> con el enlace del siguiente mensaje.\n"
                "2️⃣ Abre V2Box y toca la fila de la llave para ir a <b>Configs</b>.\n"
                "3️⃣ Copia tu clave VPN del siguiente mensaje y pulsa <b>Clipboard</b>.\n"
                "4️⃣ Pulsa el botón de encendido abajo a la derecha ¡y listo!"
            ),
            "uk": (
                "🍎 <b>Інструкція для iOS (V2Box)</b>\n\n"
                "1️⃣ Завантажте <b>V2Box</b> за посиланням у наступному повідомленні.\n"
                "2️⃣ Відкрийте V2Box і натисніть рядок із ключем (перехід у <b>Configs</b>).\n"
                "3️⃣ Скопіюйте ваш VPN-ключ із наступного повідомлення та натисніть <b>Clipboard</b>.\n"
                "4️⃣ Натисніть кнопку увімкнення праворуч знизу — готово!"
            ),
        },
    },
    "android": {
        "app": "Hiddify",
        "url": "https://play.google.com/store/apps/details?id=app.hiddify.com",
        "photos_ru": ["android_ru.jpg"],
        "photos_en": ["android_en.jpg"],
        "label": {"ru": "🤖 Android (Hiddify)", "en": "🤖 Android (Hiddify)", "es": "🤖 Android (Hiddify)", "uk": "🤖 Android (Hiddify)"},
        "caption": {
            "ru": (
                "🤖 <b>Инструкция для Android (Hiddify)</b>\n\n"
                "1️⃣ Скачайте <b>Hiddify</b> в Google Play (ссылка в следующем сообщении).\n"
                "2️⃣ Откройте Hiddify и нажмите <b>«+»</b> в правом верхнем углу.\n"
                "3️⃣ Скопируйте ваш VPN-ключ из следующего сообщения и нажмите <b>Clipboard</b>.\n"
                "4️⃣ Нажмите <b>Tap to connect</b> — VPN включится!"
            ),
            "en": (
                "🤖 <b>Android Setup Guide (Hiddify)</b>\n\n"
                "1️⃣ Install <b>Hiddify</b> from Google Play (link in the next message).\n"
                "2️⃣ Open Hiddify and tap <b>«+»</b> in the top-right corner.\n"
                "3️⃣ Copy your VPN key from the next message and tap <b>Clipboard</b>.\n"
                "4️⃣ Tap <b>Tap to connect</b> to enable VPN!"
            ),
            "es": (
                "🤖 <b>Guía para Android (Hiddify)</b>\n\n"
                "1️⃣ Descarga <b>Hiddify</b> en Google Play (enlace en el siguiente mensaje).\n"
                "2️⃣ Abre Hiddify y pulsa <b>«+»</b> arriba a la derecha.\n"
                "3️⃣ Copia tu clave VPN del siguiente mensaje y pulsa <b>Clipboard</b>.\n"
                "4️⃣ Pulsa <b>Tap to connect</b> ¡y listo!"
            ),
            "uk": (
                "🤖 <b>Інструкція для Android (Hiddify)</b>\n\n"
                "1️⃣ Завантажте <b>Hiddify</b> у Google Play (посилання в наступному повідомленні).\n"
                "2️⃣ Відкрийте Hiddify та натисніть <b>«+»</b> у правому верхньому куті.\n"
                "3️⃣ Скопіюйте ваш VPN-ключ із наступного повідомлення та натисніть <b>Clipboard</b>.\n"
                "4️⃣ Натисніть <b>Tap to connect</b> — VPN підключено!"
            ),
        },
    },
    "windows": {
        "app": "Hiddify",
        "url": "https://hiddify.com",
        "photos_ru": ["windows_ru.jpg"],
        "photos_en": ["windows_en.jpg"],
        "label": {"ru": "💻 Windows (Hiddify)", "en": "💻 Windows (Hiddify)", "es": "💻 Windows (Hiddify)", "uk": "💻 Windows (Hiddify)"},
        "caption": {
            "ru": (
                "💻 <b>Инструкция для Windows (Hiddify)</b>\n\n"
                "1️⃣ Откройте <b>hiddify.com</b> (ссылка ниже) и нажмите <b>Get</b>.\n"
                "2️⃣ Выберите <b>Windows</b> и установите программу.\n"
                "3️⃣ Откройте Hiddify на ПК и нажмите <b>«+»</b> в правом верхнем углу.\n"
                "4️⃣ Скопируйте ваш VPN-ключ из следующего сообщения и нажмите <b>Clipboard</b>.\n"
                "5️⃣ Нажмите <b>Tap to connect</b> — готово!"
            ),
            "en": (
                "💻 <b>Windows Setup Guide (Hiddify)</b>\n\n"
                "1️⃣ Open <b>hiddify.com</b> (link below) and click <b>Get</b>.\n"
                "2️⃣ Click <b>Windows</b> and install the app.\n"
                "3️⃣ Open Hiddify on your PC and click <b>«+»</b> in the top right.\n"
                "4️⃣ Copy your VPN key from the next message and click <b>Clipboard</b>.\n"
                "5️⃣ Click <b>Tap to connect</b> to connect!"
            ),
            "es": (
                "💻 <b>Guía para Windows (Hiddify)</b>\n\n"
                "1️⃣ Abre <b>hiddify.com</b> (enlace abajo) y pulsa <b>Get</b>.\n"
                "2️⃣ Elige <b>Windows</b> e instala el programa.\n"
                "3️⃣ Abre Hiddify en tu PC y pulsa <b>«+»</b> arriba a la derecha.\n"
                "4️⃣ Copia tu clave VPN del siguiente mensaje y pulsa <b>Clipboard</b>.\n"
                "5️⃣ Pulsa <b>Tap to connect</b> ¡y listo!"
            ),
            "uk": (
                "💻 <b>Інструкція для Windows (Hiddify)</b>\n\n"
                "1️⃣ Відкрийте <b>hiddify.com</b> (посилання нижче) і натисніть <b>Get</b>.\n"
                "2️⃣ Оберіть <b>Windows</b> і встановіть програму.\n"
                "3️⃣ Відкрийте Hiddify на ПК і натисніть <b>«+»</b> у правому верхньому куті.\n"
                "4️⃣ Скопіюйте ваш VPN-ключ із наступного повідомлення та натисніть <b>Clipboard</b>.\n"
                "5️⃣ Натисніть <b>Tap to connect</b> — готово!"
            ),
        },
    },
}


def get_vpn_platform_guide(os_key: str, lang: str = "ru") -> dict:
    l = _norm_lang(lang)
    k = str(os_key or "ios").strip().lower()
    if k not in VPN_PLATFORM_GUIDES:
        k = "ios"
    raw = VPN_PLATFORM_GUIDES[k]
    photos = list(raw["photos_ru"] if l == "ru" else raw["photos_en"])
    return {
        "os": k,
        "app": raw["app"],
        "url": raw["url"],
        "photos": photos,
        "label": raw["label"].get(l) or raw["label"]["ru"],
        "caption": raw["caption"].get(l) or raw["caption"]["ru"],
    }


def _calc_crypto_estimates(usdt_val: float, rates: dict | None = None) -> tuple[float, float]:
    r = rates or get_market_rates_cache()
    buf = 1.0 + max(0.0, float(GRAM_VOLATILITY_BUFFER_PCT)) / 100.0
    ton_usd = max(float(r.get("ton_usd") or 0.99), 0.05)
    ton_est = round((float(usdt_val) * buf) / ton_usd, 2)
    return (ton_est, ton_est)


def compute_live_stars_quote(quantity: int) -> dict:
    """
    Рассчитывает лайв-цену пакета Stars по актуальному курсу GRAM/TON и USD/RUB:
    - Себестоимость в USD: quantity * star_cost_usd
    - Зазор на биржевой спред / газ сети: +buffer_pct%
    - Желаемая чистая прибыль: max(profit_min_rub, cost_rub * profit_pct / 100)
    Комиссии платёжных шлюзов (СБП +9%, CryptoBot +3%, xRocket +1.5%, GRAM/TON +7%)
    дополнительно компенсируются поверх итоговой суммы на этапе чекаута.
    """
    cfg = get_live_pricing_config()
    rates = get_market_rates_cache()
    usd_rub = max(float(rates.get("usd_rub") or FALLBACK_USD_RUB), 10.0)
    qty = max(1, int(quantity or 50))
    wholesale_usd = qty * float(cfg.get("star_cost_usd") or 0.015)
    buffered_usd = wholesale_usd * (1.0 + float(cfg.get("buffer_pct") or 0.0) / 100.0)
    cost_rub = buffered_usd * usd_rub
    profit_rub = max(
        float(cfg.get("profit_min_rub") or 0.0),
        cost_rub * float(cfg.get("profit_pct") or 0.0) / 100.0,
    )
    final_rub = int(math.ceil(cost_rub + profit_rub))
    final_usdt = round(final_rub / usd_rub, 2)
    gram_est, ton_est = _calc_crypto_estimates(final_usdt, rates)
    return {
        "amount": final_rub,
        "crypto_rub": final_rub,
        "usdt": final_usdt,
        "gram_est": gram_est,
        "ton_est": ton_est,
        "cost_rub": round(cost_rub, 2),
        "profit_rub": round(final_rub - cost_rub, 2),
        "usd_rub": round(usd_rub, 2),
        "ton_usd": round(float(rates.get("ton_usd") or 0.0), 4),
        "ton_rub": round(float(rates.get("ton_rub") or 0.0), 2),
        "gram_jetton_usd": round(float(rates.get("gram_jetton_usd") or 0.0), 6),
        "gram_jetton_rub": round(float(rates.get("gram_jetton_rub") or 0.0), 4),
        "rate_source": rates.get("source", "fallback"),
    }


def get_product_info(prod_key: str, lang: str = "ru") -> dict | None:
    base = PRICES.get(prod_key)
    if not base:
        return None
    item = dict(base)
    l = _norm_lang(lang)
    if l != "ru":
        ov = PRODUCT_L10N.get(l, {}).get(prod_key)
        if ov:
            item.update(ov)

    cfg = get_live_pricing_config()
    rates = get_market_rates_cache()
    usd_rub = max(float(rates.get("usd_rub") or FALLBACK_USD_RUB), 10.0)
    manual_ov = get_price_overrides().get(prod_key)

    if not is_test_prices_active():
        if manual_ov:
            item["is_manual_price"] = True
            if manual_ov.get("rub") is not None and not item.get("crypto_only"):
                rub_val = max(1, int(round(float(manual_ov["rub"]))))
                item["amount"] = rub_val
                item["crypto_rub"] = rub_val
                if manual_ov.get("usdt") is not None:
                    item["usdt"] = round(float(manual_ov["usdt"]), 2)
                else:
                    item["usdt"] = round(rub_val / usd_rub, 2)
            elif manual_ov.get("usdt") is not None:
                usdt_val = round(float(manual_ov["usdt"]), 2)
                item["usdt"] = usdt_val
                if not item.get("crypto_only"):
                    dyn_rub = int(math.ceil(usdt_val * usd_rub))
                    item["amount"] = dyn_rub
                    item["crypto_rub"] = dyn_rub
        elif cfg.get("enabled"):
            if item.get("type") == "stars":
                quote = compute_live_stars_quote(int(item.get("quantity") or 50))
                item["amount"] = quote["amount"]
                item["crypto_rub"] = quote["crypto_rub"]
                item["usdt"] = quote["usdt"]
                item["live_quote"] = quote
            elif not item.get("crypto_only") and float(item.get("amount") or 0) > 0:
                scale = usd_rub / max(float(FALLBACK_USD_RUB), 10.0)
                dyn_rub = int(math.ceil(float(item["amount"]) * scale))
                item["amount"] = dyn_rub
                item["crypto_rub"] = dyn_rub

    if is_test_prices_active():
        test_lbl = "TEST" if l == "en" else ("PRUEBA" if l == "es" else "ТЕСТ")
        item["is_test_price"] = True
        item["usdt"] = 0.01
        if not item.get("crypto_only") and float(item.get("amount") or 0) > 0:
            item["amount"] = int(MIN_COINSO_SBP_RUB)
            item["crypto_rub"] = 1
        if item.get("type") == "stars":
            item["quantity"] = 1
            item["title"] = f"{item['title']} [{test_lbl} · 1⭐]"
        else:
            item["title"] = f"{item['title']} [{test_lbl}]"

    gram_est, ton_est = _calc_crypto_estimates(float(item.get("usdt") or 0), rates)
    item["gram_est"] = gram_est
    item["ton_est"] = ton_est
    return item


def get_esim_products_by_country(country_code: str, lang: str = "ru") -> list[tuple[str, dict]]:
    out = []
    for k, v in PRICES.items():
        if v.get("type") == "esim" and v.get("country") == country_code:
            out.append((k, get_product_info(k, lang=lang) or dict(v)))
    return out


def get_miniapp_catalog(lang: str = "ru") -> dict:
    l = _norm_lang(lang)
    items = []
    for key in PRICES.keys():
        prod = get_product_info(key, lang=l)
        if prod:
            items.append({"key": key, **prod})
    return {
        "lang": l,
        "countries": get_esim_countries(l),
        "esim_guide": get_esim_card_guide(l),
        "vpn_guide": get_vpn_card_guide(l),
        "products": items,
        "test_mode": is_test_prices_active(),
        "live_pricing": {
            **get_live_pricing_config(),
            "rates": get_market_rates_cache(),
        },
    }
