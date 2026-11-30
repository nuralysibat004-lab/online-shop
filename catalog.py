"""
Единый каталог товаров GumStars v2 для Telegram-бота и Mini App.
"""

from config import MIN_COINSO_SBP_RUB, is_test_prices_active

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
        "card_desc": "28 стран Европы и Великобритания (Франция, Германия, Италия, Испания, Польша, Нидерланды, UK и др.) — одна eSIM на весь маршрут.",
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
    "⏱ Срок начинается с первого подключения к сети в стране поездки (установить по QR можно заранее). Не удаляйте eSIM до конца поездки — восстановить нельзя.",
    "🔌 Как подключить: 1) Отсканируйте QR по Wi-Fi → 2) Включите eSIM для данных → 3) По прилёте включите «Роуминг данных».",
]

VPN_CARD_GUIDE = [
    "📲 Скачайте приложение: iOS — V2Box или Streisand · Android — v2rayNG или Hiddify · Windows / Mac — Hiddify или Nekoray.",
    "🔑 Сразу после оплаты бот пришлёт ключ доступа (vless://) вместе с инструкцией — скопируйте его и нажмите в приложении «Добавить из буфера».",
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

    # === TELEGRAM PREMIUM (Полуавтомат: крипта 5–20 мин, СБП — до 24 часов) ===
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
        "amount": 329, "crypto_rub": 329, "usdt": 3.65,
        "title": "YouTube Premium · 1 месяц (Семейный инвайт)", "type": "subscription",
        "service": "youtube",
        "eta_label": "15–60 мин (09:00–19:00 МСК)",
        "input_prompt": "Введите почту Google (@gmail.com) и уточните: первая подписка или продление",
        "note": "15–60 мин в рабочее время (09:00–19:00 МСК, до 12 ч макс.). Заказы вне графика выполняются утром.",
        "card_summary": "Без рекламы + YouTube Music · На ваш @gmail.com",
        "card_guide": [
            "🎬 YouTube без рекламы, фоновый режим, офлайн-скачивание + YouTube Music (работает в РФ и по всему миру).",
            "⏰ Время выдачи: 15–60 мин в рабочее время (09:00–19:00 МСК, до 12 ч макс.). Заказы вне графика делаются следующим утром.",
            "📧 Нужен @gmail.com. Для первой подписки — без другой семьи за последние 12 мес. Для продления — не выходите из текущей семьи до ответа!",
            "🔌 Принятие инвайта: закройте старые платёжные профили (pay.google.com ➔ Настройки), включите VPN страны семьи и примите приглашение.",
            "⚠️ Самостоятельный выход из семейной группы раньше срока аннулирует гарантию (30 дней).",
        ],
    },
    "prod_sub_sp_1": {
        "amount": 439, "crypto_rub": 439, "usdt": 4.85,
        "title": "Spotify Premium · 1 месяц (Индивидуальная)", "type": "subscription",
        "service": "spotify",
        "eta_label": "1–15 мин (до 4 ч)",
        "input_prompt": "Введите почту и пароль от Spotify",
        "note": "Обычно 1–15 мин (до 4 часов). Подключение на ваш личный аккаунт.",
        "card_summary": "Музыка без рекламы + офлайн · Личный аккаунт",
        "card_guide": [
            "🎧 Музыка без рекламы, офлайн-загрузка, подкасты и звук до 320 кбит/с на 30 дней.",
            "🔐 Подключение напрямую на ваш личный аккаунт Spotify (понадобятся почта и пароль).",
            "⚡ Подписка видна в профиле сразу после активации; при входе из РФ может понадобиться VPN.",
        ],
    },
    "prod_sub_nf_1": {
        "amount": 479, "crypto_rub": 479, "usdt": 5.30,
        "title": "Netflix Basic · 1 месяц (1 экран)", "type": "subscription",
        "service": "netflix",
        "eta_label": "1–15 мин (до 4 ч)",
        "input_prompt": "Введите почту и пароль Netflix (или почту и желаемый пароль для нового)",
        "note": "Обычно 1–15 мин (до 4 часов). На личный или новый аккаунт.",
        "card_summary": "1 экран (720p) · Личный или новый аккаунт",
        "card_guide": [
            "🍿 Полный каталог Netflix на 30 дней (тариф Basic: 1 устройство, качество 720p).",
            "🔐 Можно активировать на ваш личный аккаунт или создать новый по вашим данным.",
            "⚠️ Не меняйте почту/пароль и не добавляйте лишние устройства; для просмотра из РФ нужен VPN.",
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
        "amount": 175, "crypto_rub": 175, "usdt": 1.85,
        "title": "eSIM Китай · 7 дней · 1 ГБ", "type": "esim", "country": "china", "crypto_only": False,
    },
    "prod_esim_china_15d_3gb": {
        "amount": 360, "crypto_rub": 360, "usdt": 3.80,
        "title": "eSIM Китай · 15 дней · 3 ГБ", "type": "esim", "country": "china", "crypto_only": False,
    },
    "prod_esim_thailand_7d_1gb": {
        "amount": 165, "crypto_rub": 165, "usdt": 1.70,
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
        "amount": 440, "crypto_rub": 440, "usdt": 4.60,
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
        "btn": "▶️ Шаблон YouTube (инвайт)",
        "text": (
            "🎉 <b>YouTube Premium (1 месяц) — инструкция перед принятием приглашения:</b>\n\n"
            "<blockquote>1. На аккаунте не должно быть активной подписки YouTube Premium и семейной группы за последние 12 месяцев.\n"
            "2. Если ранее была другая страна — закройте старые платёжные профили (<code>pay.google.com</code> ➔ Настройки ➔ Закрыть профиль).\n"
            "3. Включите VPN страны семейной группы (обычно <b>Bangladesh / Турция / Казахстан</b> — зависит от выданного инвайта) и примите приглашение с вашей почты.</blockquote>\n\n"
            "<i>⚠️ Если вы сами выйдете из семейной группы раньше срока, гарантия аннулируется. Вопросы — @bull9bull.</i>"
        ),
    },
    "sp": {
        "btn": "🎧 Шаблон Spotify (активировано)",
        "text": (
            "🎧 <b>Spotify Premium (1 месяц) активирован!</b>\n\n"
            "<blockquote>Подписка подключена на 30 дней. Перезапустите приложение Spotify, чтобы обновился статус аккаунта.</blockquote>\n\n"
            "<i>Если подписка не отобразилась сразу — напишите в поддержку @bull9bull.</i>"
        ),
    },
    "nf": {
        "btn": "🍿 Шаблон Netflix (Basic 1 мес)",
        "text": (
            "🍿 <b>Netflix Basic (1 месяц) готов к выдаче!</b>\n\n"
            "<blockquote>Не меняйте пароль/почту и не добавляйте лишние устройства (тариф Basic — 1 экран, 720p).</blockquote>\n\n"
            "<i>Администратор приложит данные входа следующим сообщением (или используйте команду /reply).</i>"
        ),
    },
    "vpn": {
        "btn": "🛡 Шаблон VPN (гайд подключения)",
        "text": (
            "🛡 <b>Ваш VPN (Нидерланды · Амстердам) — инструкция по подключению:</b>\n\n"
            "<blockquote>1. Скачайте приложение:\n"
            "• iOS: <b>V2Box</b> или <b>Streisand</b>\n"
            "• Android: <b>v2rayNG</b> или <b>Hiddify</b>\n"
            "• Windows / Mac: <b>Hiddify</b> или <b>Nekoray</b>\n"
            "2. Скопируйте ключ доступа (указан выше или придёт отдельным сообщением) и нажмите «Добавить из буфера».\n"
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


def get_product_info(prod_key: str) -> dict | None:
    base = PRICES.get(prod_key)
    if not base:
        return None
    item = dict(base)
    if is_test_prices_active():
        item["is_test_price"] = True
        item["usdt"] = 0.01
        if not item.get("crypto_only") and float(item.get("amount") or 0) > 0:
            item["amount"] = int(MIN_COINSO_SBP_RUB)
            item["crypto_rub"] = 1
        if item.get("type") == "stars":
            item["quantity"] = 1
            item["title"] = f"{item['title']} [ТЕСТ · 1⭐]"
        else:
            item["title"] = f"{item['title']} [ТЕСТ]"
    return item


def get_esim_products_by_country(country_code: str) -> list[tuple[str, dict]]:
    return [
        (k, v)
        for k, v in PRICES.items()
        if v.get("type") == "esim" and v.get("country") == country_code
    ]


def get_miniapp_catalog() -> dict:
    items = []
    for key in PRICES.keys():
        prod = get_product_info(key)
        if prod:
            items.append({"key": key, **prod})
    return {
        "countries": ESIM_COUNTRIES,
        "esim_guide": ESIM_CARD_GUIDE,
        "vpn_guide": VPN_CARD_GUIDE,
        "products": items,
        "test_mode": is_test_prices_active(),
    }
