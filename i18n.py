"""
Локализация GumStars v2 для Telegram-бота и API (ru, en, es, uk).
"""

SUPPORTED_LANGS = ("ru", "en", "es", "uk")

LANG_LABELS = {
    "ru": "🇷🇺 Русский",
    "en": "🇬🇧 English",
    "es": "🇪🇸 Español",
    "uk": "🇺🇦 Українська",
}


def normalize_lang(code: str | None, default: str = "ru") -> str:
    raw = str(code or "").strip().lower()
    if not raw:
        return default
    short = raw.split("-")[0].split("_")[0]
    if short in ("ua", "uk"):
        return "uk"
    if short in SUPPORTED_LANGS:
        return short
    return default


# Тексты ReplyKeyboard по разделам (ключ -> {lang -> label})
REPLY_BTNS = {
    "stars": {
        "ru": "⭐ Звёзды и Premium",
        "en": "⭐ Stars & Premium",
        "es": "⭐ Estrellas y Premium",
        "uk": "⭐ Зірки та Premium",
    },
    "vpn": {
        "ru": "🛡 VPN",
        "en": "🛡 VPN",
        "es": "🛡 VPN",
        "uk": "🛡 VPN",
    },
    "esim": {
        "ru": "🌍 eSIM",
        "en": "🌍 eSIM",
        "es": "🌍 eSIM",
        "uk": "🌍 eSIM",
    },
    "subs": {
        "ru": "🎬 Подписки",
        "en": "🎬 Subscriptions",
        "es": "🎬 Suscripciones",
        "uk": "🎬 Підписки",
    },
    "sell": {
        "ru": "💸 Продать звёзды",
        "en": "💸 Sell Stars",
        "es": "💸 Vender Stars",
        "uk": "💸 Продати зірки",
    },
    "orders": {
        "ru": "📦 История заказов",
        "en": "📦 Order History",
        "es": "📦 Mis pedidos",
        "uk": "📦 Історія замовлень",
    },
    "profile": {
        "ru": "👤 Профиль",
        "en": "👤 Profile",
        "es": "👤 Perfil",
        "uk": "👤 Профіль",
    },
    "referrals": {
        "ru": "👥 Рефералы",
        "en": "👥 Referrals",
        "es": "👥 Referidos",
        "uk": "👥 Реферали",
    },
    "reviews": {
        "ru": "💬 Отзывы",
        "en": "💬 Reviews",
        "es": "💬 Opiniones",
        "uk": "💬 Відгуки",
    },
    "support": {
        "ru": "🛟 Поддержка & Прочее",
        "en": "🛟 Support & Docs",
        "es": "🛟 Soporte y Docs",
        "uk": "🛟 Підтримка та Доки",
    },
    "menu": {
        "ru": "🏠 Главное меню",
        "en": "🏠 Main Menu",
        "es": "🏠 Menú principal",
        "uk": "🏠 Головне меню",
    },
}

ALL_BTN_TEXTS = {
    "menu": set(REPLY_BTNS["menu"].values()) | {"Главное меню", "В главное меню", "Меню", "меню", "/menu", "Main Menu"},
    "stars": set(REPLY_BTNS["stars"].values()) | {"⭐ Купить звёзды", "Купить звёзды"},
    "vpn": set(REPLY_BTNS["vpn"].values()) | {"VPN", "впн"},
    "esim": set(REPLY_BTNS["esim"].values()) | {"eSIM", "есим"},
    "subs": set(REPLY_BTNS["subs"].values()) | {"Подписки", "подписки", "Subscriptions"},
    "sell": set(REPLY_BTNS["sell"].values()) | {"Продать звёзды", "Sell Stars"},
    "orders": set(REPLY_BTNS["orders"].values()) | {"История заказов", "Мои заказы", "Заказы", "Orders"},
    "profile": set(REPLY_BTNS["profile"].values()) | {"Профиль", "Profile"},
    "reviews": set(REPLY_BTNS["reviews"].values()) | {"Отзывы", "Reviews"},
    "referrals": set(REPLY_BTNS["referrals"].values()) | {"Рефералы", "Referrals"},
    "support": set(REPLY_BTNS["support"].values()) | {"🛟 Поддержка", "Поддержка", "⚙️ Прочее", "Прочее", "Support"},
}

STRINGS: dict[str, dict[str, str]] = {
    "ru": {
        "btn_back_menu": "🏠 В главное меню",
        "btn_back_menu_short": "🏠 В меню",
        "btn_back": "🔙 Назад",
        "btn_back_arrow": "« Назад",
        "btn_cancel": "❌ Отмена",
        "btn_lang": "🌐 Язык / Language",
        "btn_my_orders": "📦 Мои заказы",
        "btn_ref_sys": "👥 Реферальная система",
        "btn_oferta": "📄 Пользовательское соглашение",
        "btn_privacy": "🔒 Политика конфиденциальности",
        "btn_refund": "↩️ Политика возврата",
        "btn_docs": "📄 Документы сервиса",
        "btn_contacts": "📬 Контакты поддержки",
        "btn_support_dm": "💬 Написать в ЛС (@bull9bull)",
        "btn_reviews_channel": "⭐ Перейти в канал с отзывами",
        "btn_subscribe_channel": "📢 Перейти в канал",
        "btn_check_sub": "✅ Проверить подписку",
        "btn_webapp_vpn": "🛡 Открыть Mini App · VPN",
        "btn_webapp_esim": "🌍 Открыть Mini App · eSIM",
        "btn_webapp_subs": "🎬 Открыть Mini App · Подписки",
        "btn_webapp_sell": "💸 Открыть Mini App · Выкуп ⭐",
        "placeholder_menu": "Выберите раздел 👇",
        "friend_default": "друг",
        "client_default": "Клиент",

        "lang_choose_title": (
            "🌐 <b>Выберите язык / Choose your language</b>\n\n"
            "<blockquote>Под этот язык автоматически переключатся тексты, кнопки и обложки бота.</blockquote>"
        ),
        "lang_updated_alert": "✅ Язык переключён на Русский",

        "sub_gate_text": (
            "📢 <b>Подпишитесь на наш канал, чтобы пользоваться ботом</b>\n\n"
            "<blockquote>1. Нажмите «📢 Перейти в канал» и подпишитесь.\n"
            "2. Вернитесь сюда и нажмите «✅ Проверить подписку».</blockquote>"
        ),
        "sub_not_found_alert": "⚠️ Вы ещё не подписались на канал! Подпишитесь и нажмите «Проверить».",
        "sub_confirmed_alert": "✅ Подписка подтверждена! Добро пожаловать в GumStars!",

        "menu_header": (
            "✨ <b>Добро пожаловать в GumStars, {user_name}!</b>\n"
            "Магазин Telegram Stars, Premium, VPN, eSIM и цифровых подписок.\n\n"
        ),
        "menu_info_ref": (
            "<blockquote>"
            "⭐ <b>Ваш баланс:</b> <b>{balance}</b> звёзд\n"
            "🎁 <b>Бонус +{bonus} ⭐</b> за первую покупку друга от {min_amt} ₽\n"
            "🔗 <b>Реф-ссылка:</b> <code>{ref_link}</code>"
            "</blockquote>\n\n"
        ),
        "menu_info_plain": (
            "<blockquote>"
            "⭐ <b>Ваш баланс:</b> <b>{balance}</b> звёзд\n"
            "💳 <b>Способы оплаты:</b> {methods}"
            "</blockquote>\n\n"
        ),
        "menu_footer": "Откройте удобный Mini App или выберите нужный раздел в меню ниже 👇",
        "payment_sbp": "СБП / Карты РФ",

        "new_ref_notify": "🎉 По вашей ссылке зарегистрировался новый пользователь: <b>{user_name}</b>!",
        "ref_bonus_notify": (
            "🎉 <b>Реферальный бонус!</b>\n\n"
            "<blockquote>Ваш приглашённый друг совершил покупку на сумму от {min_amt} ₽!\n"
            "Вам начислено <b>+{bonus} ⭐</b> на баланс.</blockquote>"
        ),

        "order_cancelled_alert": "❌ Заказ отменён!",
        "order_cancelled_msg": "❌ <b>Заказ отменён</b>\n\n<blockquote>Выберите другой товар в меню.</blockquote>",

        "stars_section_text": (
            "<b>⭐ Telegram Stars & Premium</b>\n\n"
            "<blockquote>⭐ Stars - <b>Автовыдача (1–3 мин)</b>\n"
            "💎 Premium - <b>Полуавтомат (при оплате СБП - в течение 24 часов)</b></blockquote>\n\n"
            "Выберите категорию 👇"
        ),
        "stars_menu_edit": "<b>⭐ Магазин Telegram Stars & Premium</b>\n\nВыберите категорию 👇",
        "btn_buy_stars": "⭐ Купить Telegram Stars",
        "btn_buy_premium": "💎 Купить Telegram Premium",
        "ask_recipient": "<b>👤 Кому отправляем заказ?</b>",
        "btn_rec_self": "👤 Себе",
        "btn_rec_friend": "🎁 Другу (по @username)",
        "ask_friend_username": "<b>✏️ Отправьте @username получателя</b> (например: <code>@durov</code>):",
        "invalid_username": "⚠️ Введите корректный @username (латиница, от 4 символов):",
        "stars_pack_title": "<b>⭐ Выберите пакет Telegram Stars</b>",
        "stars_pack_btn": "⭐ {qty} звёзд",
        "prem_pack_title": (
            "<b>💎 Выберите срок Telegram Premium</b>\n\n"
            "<blockquote>⏳ <b>Полуавтомат:</b> криптой 5–20 мин (06:00–21:00 МСК), ночные заказы утром; при оплате СБП - до 24 часов.</blockquote>"
        ),
        "prem_pack_btn": "💎 {months} мес.",

        "vpn_section_text": (
            "<b>🛡 VPN · Нидерланды (Амстердам)</b>\n\n"
            "<blockquote>⚡ <b>Автомат (1–5 мин)</b> · До 2 устройств · iOS (V2Box) · Android / Windows (Hiddify)</blockquote>\n\n"
            "Выберите срок 👇"
        ),
        "vpn_1m": "🛡 1 мес",
        "vpn_3m": "🛡 3 мес",
        "vpn_6m": "🛡 6 мес",

        "esim_section_text": (
            "<b>🌍 eSIM</b>\n\n"
            "<blockquote>⏳ <b>Полуавтомат: 5–20 мин</b> (06:00–21:00 МСК, ночные заказы утром) · Global (199 стран) - только крипта\n"
            "📱 Проверьте поддержку eSIM на телефоне перед заказом (<code>*#06#</code> → должен быть <b>EID</b>)</blockquote>\n\n"
            "Выберите направление 👇"
        ),
        "esim_crypto_suffix": " (только крипта)",
        "esim_country_not_found": "❌ Страна не найдена",
        "esim_all_countries": "🔙 Все страны eSIM",
        "esim_note_crypto": "⚠️ <b>Только крипта</b> (CryptoBot / xRocket / USDT / GRAM).",
        "esim_note_all": "💳 Доступна оплата СБП и криптовалютой.",
        "esim_country_plans": "{name} - тарифы eSIM",
        "esim_choose_plan": "Выберите пакет 👇",

        "subs_section_text": (
            "<b>🎬 Подписки (1 месяц)</b>\n\n"
            "<blockquote>⏳ <b>Полуавтомат:</b>\n"
            "• YouTube и Netflix — 5–20 мин (06:00–21:00 МСК)\n"
            "• Spotify — обычно ~1 ч, макс. до 6 ч (08:00–22:00 МСК)\n"
            "🌅 Ночные заказы выполняются утром. Подробные условия — в карточке каждого сервиса.</blockquote>\n\n"
            "Выберите сервис 👇"
        ),
        "sub_yt_btn": "▶️ YouTube",
        "sub_sp_btn": "🎧 Spotify",
        "sub_nf_btn": "🍿 Netflix",
        "sub_eta_label": "⏳ Оформление: {eta}",
        "sub_short_input": "⚠️ Слишком короткое значение. Попробуйте ещё раз:",
        "sub_expired": "❌ Заказ устарел, выберите товар заново.",
        "prod_not_found": "❌ Товар не найден",
        "wait_short": "⏳ Подождите...",

        "err_sbp_min": "СБП доступен только для заказов от {min_sbp} ₽",
        "err_sbp_off": "Шлюз СБП временно недоступен",
        "err_invoice_fail": "Не удалось создать счёт для выбранного способа оплаты",
        "err_invoice_generic": "Не удалось создать счёт",
        "err_bad_choice": "❌ Некорректный выбор",
        "err_choice_expired": "❌ Выбор устарел, выберите товар заново.",
        "err_choice_expired_menu": "❌ Выбор устарел, откройте товар из меню.",
        "err_order_not_found": "❌ Заказ не найден, выберите товар заново.",
        "err_draft_expired": "Заявка на проверку устарела. Выберите товар в боте заново.",
        "err_checkout_inflight": "Счёт уже формируется...",

        "pick_pay_title": "<b>💳 Выберите способ оплаты</b>",
        "lbl_product": "📦 <b>Товар:</b>",
        "lbl_recipient": "👤 <b>Получатель:</b>",
        "lbl_details": "📝 <b>Данные:</b>",
        "gateways_unavailable": "<i>Платёжные шлюзы временно недоступны.</i>",
        "pay_btn_sbp": "🇷🇺 СБП - {amt} ₽ (+{pct}%)",
        "pay_btn_cbot": "💎 CryptoBot - {amt:.2f} USDT (+{pct}%)",
        "pay_btn_xrocket": "🚀 xRocket Pay - {amt:.2f} USDT (+{pct}%)",
        "pay_btn_usdt": "🟢 USDT (TON) - {amt:.2f} USDT (0%)",
        "pay_btn_ton": "💎 GRAM (TON) - ~{amt:.2f} GRAM (+7%)",
        "pay_btn_gram": "💎 GRAM (TON) - ~{amt} GRAM (+7%)",
        "method_sbp": "🇷🇺 СБП",
        "method_cbot": "💎 CryptoBot (+{pct}%)",
        "method_xr": "🚀 xRocket Pay (+{pct}%)",
        "method_usdt": "🟢 USDT (TON) · QR",
        "method_ton": "💎 GRAM (TON) · QR",
        "method_gram": "💎 GRAM (TON) · QR",
        "method_default": "Оплата",

        "verify_human_title": "🛡 <b>Проверка на человека</b>",
        "verify_human_desc": "Нажмите кнопку ниже - откроется мини-окно, которое проверит вас автоматически за 2 секунды и сразу выдаст счёт.",
        "verify_human_btn": "🛡 Пройти проверку (авто · 2 сек)",
        "verify_back_methods": "⬅️ Назад к способам оплаты",
        "verify_auto_toast": "🛡 Выполняется авто-проверка...",
        "verify_auto_wait": "🛡 <b>Автоматическая проверка безопасности...</b>\n\n<blockquote>📦 {title} · {method}</blockquote>\n<i>Подождите 2 секунды...</i>",

        "checkout_created": "<b>✅ Заказ <code>#{order_id}</code> сформирован!</b>",
        "checkout_autocheck_hint": "<i>После оплаты сработает авто-подтверждение (или нажмите «Проверить»).</i>",
        "checkout_pay_sbp": "🇷🇺 Оплатить СБП ({amt} ₽)",
        "checkout_chk_sbp": "🔄 Проверить оплату СБП",
        "checkout_pay_cbot": "💎 Оплатить через CryptoBot ({amt} USDT)",
        "checkout_chk_cbot": "🔄 Проверить CryptoBot",
        "checkout_pay_xr": "🚀 Оплатить через xRocket ({amt} USDT)",
        "checkout_chk_xr": "🔄 Проверить xRocket",
        "checkout_ton_usdt": "🟢 USDT (TON) - {amt} USDT (QR)",
        "checkout_ton_ton": "💎 GRAM (TON) - {amt} GRAM (QR)",
        "checkout_ton_gram": "💎 GRAM (TON) - {amt} GRAM (QR)",
        "btn_switch_pay": "💳 Другой способ оплаты",
        "btn_cancel_order": "❌ Отменить заказ",

        "ton_menu_title": "<b>👛 Прямая оплата в сети TON (Заказ <code>#{order_id}</code>)</b>\n\nВыберите монету для перевода 👇",
        "ton_stale": "❌ Реквизиты устарели, создайте заказ заново.",
        "ton_coin_btn": "🪙 {coin} (TON) - {amt} {coin}",
        "ton_qr_caption": (
            "⚡ <b>Оплата заказа <code>#{order_id}</code> · {coin} (TON)</b>\n\n"
            "📸 <b>Отсканируйте индивидуальный QR-код кошельком:</b> сумма и комментарий подставятся сами.\n\n"
            "💵 <b>ТОЧНАЯ СУММА:</b> <code>{amt}</code> <b>{coin}</b>\n\n"
            "👛 <b>На кошелёк:</b>\n<code>{wallet}</code>\n\n"
            "💬 <b>ОБЯЗАТЕЛЬНО укажите комментарий (MEMO):</b>\n<code>{memo}</code>\n\n"
            "⚠️ <i>Держите на кошельке небольшой запас ~0.1 GRAM на комиссию сети TON (иначе Tonkeeper может уменьшить сумму перевода). После транзакции сработает авто-подтверждение.</i>"
        ),
        "ton_pay_btn": "⚡ Оплатить счёт ({coin})",
        "ton_chk_btn": "🔄 Проверить перевод",
        "ton_details_missing": "❌ Реквизиты не найдены.",
        "ton_data_missing": "❌ Данные перевода не найдены.",
        "ton_confirmed": "✅ Перевод подтверждён!",
        "ton_pending": "⏳ Транзакция ещё не дошла до блокчейна. Подождите 10–20 сек и нажмите снова.",
        "ton_manual_sent_alert": "✅ Уведомление отправлено администратору!",
        "ton_manual_sent_text": (
            "⏳ <b>Заявка на проверку перевода <code>#{order_id}</code> отправлена!</b>\n\n"
            "<blockquote>Администратор проверит поступление <b>{amt} {coin}</b> (MEMO: <code>{memo}</code>) и выдаст заказ.</blockquote>"
        ),

        "pay_already": "✅ Заказ уже оплачен!",
        "pay_sbp_ok": "✅ Оплата СБП подтверждена!",
        "pay_sbp_wait": "⏳ Оплата ещё не поступила. Завершите платёж и нажмите снова.",
        "pay_cbot_off": "⚠️ CryptoBot не настроен.",
        "pay_cbot_missing": "❌ Счёт CryptoBot не найден.",
        "pay_cbot_ok": "✅ Оплата CryptoBot подтверждена!",
        "pay_cbot_wait": "⏳ Счёт ещё не оплачен.",
        "pay_xr_ok": "✅ Оплата xRocket подтверждена!",
        "pay_xr_wait": "⏳ Счёт xRocket ещё не оплачен.",

        "paid_stars_ok": "<b>🎉 Оплата получена! Звёзды доставлены! ⭐</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n🎯 <b>Получатель:</b> <code>{target}</code></blockquote>",
        "paid_stars_manual": "<b>✅ Оплата получена!</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n⏳ Звёзды будут доставлены администратором в ближайшее время.</blockquote>",
        "paid_prem_sbp_eta": "⏳ В течение 24 часов вам отправят и активируют Telegram Premium.",
        "paid_prem_crypto_eta": "⏳ Активируем Telegram Premium за 5–20 мин (06:00–21:00 МСК; при оплате СБП - до 24 часов). Ночные заказы выполняются утром.",
        "paid_order_accepted": "<b>✅ Оплата получена! Заказ <code>#{order_id}</code> принят!</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n🎯 <b>Получатель:</b> <code>{target}</code>\n{eta}</blockquote>",
        "paid_vpn_auto": "<b>🎉 Оплата получена! Ваш VPN готов!</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n🔑 <b>Ключ доступа (нажмите, чтобы скопировать):</b>\n<code>{vpn_key}</code></blockquote>\n\n{guide}",
        "paid_vpn_manual": "<b>✅ Оплата получена! Заказ <code>#{order_id}</code> принят!</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n⏳ Ключ доступа VPN будет отправлен в течение 1–5 минут — пока установите приложение по инструкции ниже.</blockquote>\n\n{guide}",
        "paid_vpn_choose_os": (
            "<b>🎉 Оплата получена! Ваш VPN готов!</b>\n\n"
            "<blockquote>📦 <b>Товар:</b> {title}\n"
            "📱 <b>Выберите ваше устройство</b> — отправлю фотоинструкцию, ссылку на скачивание и ваш VPN-ключ:</blockquote>"
        ),
        "paid_vpn_choose_os_manual": (
            "<b>✅ Оплата получена! Заказ <code>#{order_id}</code> принят!</b>\n\n"
            "<blockquote>📦 <b>Товар:</b> {title}\n"
            "⏳ Ключ будет отправлен администратором за 1–5 минут.\n"
            "📱 <b>Выберите ваше устройство</b> — отправлю фотоинструкцию и ссылку на приложение:</blockquote>"
        ),
        "vpn_download_app_btn": "📲 Скачать {app}",
        "vpn_os_key_msg": (
            "🔗 <b>Ссылка на {app}:</b>\n{url}\n\n"
            "🔑 <b>Ваш VPN-ключ (нажмите, чтобы скопировать):</b>\n<code>{vpn_key}</code>\n\n"
            "<i>Если подключаете второе устройство с другой ОС — нажмите кнопку ниже:</i>"
        ),
        "vpn_os_pending_key_msg": (
            "🔗 <b>Ссылка на {app}:</b>\n{url}\n\n"
            "⏳ <b>Ваш VPN-ключ уже готовится</b> и придёт отдельным сообщением в течение 1–5 минут.\n\n"
            "<i>Если подключаете второе устройство с другой ОС — нажмите кнопку ниже:</i>"
        ),
        "paid_esim_eta": "⏳ Администратор отправит вам QR-код eSIM за 5–20 мин (06:00–21:00 МСК).\n🌅 Ночные заказы выполняются утром. Сканируйте QR по Wi-Fi.",
        "paid_yt_eta": "⏳ Ссылку активации отправим за 5–20 мин (06:00–21:00 МСК).\n🌅 Ночные заказы оформляются утром (ссылка действует 2 часа после выдачи).",
        "paid_sp_eta": "⏳ Активируем Spotify на ваш аккаунт обычно за 1 час, максимум до 6 часов (08:00–22:00 МСК).\n🌅 Ночные заказы выполняются утром.",
        "paid_sub_eta": "⏳ Активируем подписку за 5–20 мин (06:00–21:00 МСК).\n🌅 Ночные заказы выполняются утром.",
        "paid_other_eta": "⏳ Обработаем заказ за 5–20 мин (06:00–21:00 МСК). Ночные заказы выполняются утром.",
        "paid_generic_accepted": "<b>✅ Оплата получена! Заказ <code>#{order_id}</code> принят!</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n{eta}</blockquote>",

        "buyer_order_completed": "🎉 <b>Ваш заказ <code>#{order_id}</code> выполнен!</b>\n\n<blockquote>Спасибо за покупку в <b>GumStars</b>! ✨</blockquote>",
        "buyer_order_completed_short": "🎉 <b>Ваш заказ <code>#{order_id}</code> выполнен!</b> Спасибо за покупку в <b>GumStars</b>! ✨",
        "buyer_sell_paid": (
            "💸 <b>Выплата USDT отправлена!</b>\n\n"
            "<blockquote>🆔 Заявка: <code>#{req_id}</code>\n"
            "⭐ Звёзд продано: <b>{stars} ⭐</b>\n"
            "💰 Сумма выплаты: <b>{usdt} USDT</b>\n"
            "👛 Кошелёк: <code>{wallet}</code></blockquote>\n\n"
            "Спасибо за продажу звёзд в <b>GumStars</b>!"
        ),
        "buyer_sell_paid_sbp": (
            "💸 <b>Выплата по СБП / на карту отправлена!</b>\n\n"
            "<blockquote>🆔 Заявка: <code>#{req_id}</code>\n"
            "⭐ Звёзд продано: <b>{stars} ⭐</b>\n"
            "💰 Сумма выплаты: <b>{rub} ₽</b>\n"
            "🏦 Банк: <b>{bank}</b>\n"
            "💳 Карта: <code>{card}</code>\n"
            "📱 Телефон: <code>{phone}</code></blockquote>\n\n"
            "Спасибо за продажу звёзд в <b>GumStars</b>!"
        ),

        "sell_intro": (
            "<b>💸 Продажа Telegram Stars</b>\n\n"
            "<blockquote>"
            "• ⏳ <b>Полуавтомат (5–20 мин)</b>\n"
            "• Курс: <b>1 ⭐ = {rate_rub:.2f} ₽ (СБП / карта)</b> или <b>${rate_usdt:.4f} USDT</b>\n"
            "• Заявка: <b>{min_s}–{max_s} ⭐</b> · вывод в <b>разные банки РФ/СНГ (СБП / карта)</b> или <b>USDT (TON)</b>"
            "</blockquote>\n\n"
            "👇 Выберите количество звёзд или напишите число:"
        ),
        "sell_bad_int": "❌ Введите целое число звёзд (например: <code>250</code>):",
        "sell_range_err": "❌ Допустимый диапазон: от <b>{min_s}</b> до <b>{max_s} ⭐</b>.",
        "sell_choose_method": (
            "<b>💳 Куда выплатить за {qty} ⭐?</b>\n\n"
            "<blockquote>"
            "🇷🇺 <b>СБП / Карта банка:</b> <b>{rub} ₽</b> (разные банки, по номеру карты или телефона)\n"
            "💎 <b>USDT (TON):</b> <b>{usdt} USDT</b>"
            "</blockquote>\n\n"
            "Выберите способ выплаты 👇"
        ),
        "sell_method_sbp_btn": "🇷🇺 СБП / Карта ({rub} ₽)",
        "sell_method_usdt_btn": "💎 USDT TON (${usdt})",
        "sell_ask_sbp_bank": (
            "<b>🏦 Укажите ваш банк для выплаты {rub} ₽</b>\n\n"
            "<blockquote>⭐ Отдаёте: <b>{qty} ⭐</b>\n"
            "💰 Получите: <b>{rub} ₽</b></blockquote>\n\n"
            "Выберите банк кнопкой ниже или напишите название любого банка вручную:"
        ),
        "sell_ask_sbp_card": (
            "<b>💳 Укажите номер карты ({bank})</b>\n\n"
            "<blockquote>Отправьте 16–19 цифр номера карты — удобно если перевод на карту.\n"
            "Либо нажмите «Пропустить», если нужен перевод только по номеру телефона (СБП):</blockquote>"
        ),
        "sell_card_skip_btn": "⏭ Пропустить (только по СБП телефону)",
        "sell_bad_card": "❌ Введите корректный номер карты (13–19 цифр без букв) или нажмите «Пропустить».",
        "sell_bad_phone": "❌ Введите корректный номер телефона (например <code>+79991234567</code>) или поделитесь контактом.",
        "sell_ask_wallet": (
            "<b>👛 Укажите ваш TON-кошелёк для получения USDT</b>\n\n"
            "<blockquote>⭐ Отдаёте: <b>{qty} ⭐</b>\n"
            "💰 Получите: <b>{usdt} USDT (сеть TON)</b></blockquote>\n\n"
            "Отправьте адрес кошелька (начинается на <code>UQ...</code> или <code>EQ...</code>, 48 символов):"
        ),
        "sell_bad_wallet": "❌ Неверный формат адреса TON.\nАдрес должен начинаться с <code>UQ</code> или <code>EQ</code> (ровно 48 символов).",
        "sell_share_contact_btn": "📱 Поделиться контактом для проверки",
        "sell_share_contact_text": "<b>📱 Телефон и проверка безопасности</b>\n\n<blockquote>Нажмите кнопку «📱 Поделиться контактом» ниже или напишите номер телефона для СБП (<code>+7...</code>).</blockquote>",
        "sell_bad_contact": "❌ Нужно поделиться именно своим контактом через кнопку или написать номер текстом!",
        "sell_invoice_sent": "✅ Реквизиты подтверждены! Отправляю счёт для списания звёзд 👇",
        "sell_invoice_title": "Продажа {qty} Telegram Stars",
        "sell_invoice_desc": "Выплата {usdt} USDT на кошелёк {wallet}... (Заявка #{req_id})",
        "sell_invoice_desc_sbp": "Выплата {rub} ₽ ({bank}) · Заявка #{req_id}",
        "sell_stars_received": (
            "<b>✅ Звёзды получены! Заявка <code>#{req_id}</code> принята в работу.</b>\n\n"
            "<blockquote>"
            "⭐ <b>Отправлено звёзд:</b> <b>{stars} ⭐</b>\n"
            "💰 <b>К выплате:</b> <b>{usdt} USDT</b>\n"
            "👛 <b>Кошелёк:</b> <code>{wallet}</code>\n"
            "⏳ Ожидайте перевод от администратора (обычно 5–20 минут)."
            "</blockquote>"
        ),
        "sell_stars_received_sbp": (
            "<b>✅ Звёзды получены! Заявка <code>#{req_id}</code> принята в работу.</b>\n\n"
            "<blockquote>"
            "⭐ <b>Отправлено звёзд:</b> <b>{stars} ⭐</b>\n"
            "💰 <b>К выплате:</b> <b>{rub} ₽</b>\n"
            "🏦 <b>Банк:</b> <b>{bank}</b>\n"
            "💳 <b>Карта:</b> <code>{card}</code>\n"
            "📱 <b>Телефон (СБП):</b> <code>{phone}</code>\n"
            "⏳ Ожидайте перевод от администратора (обычно 5–20 минут)."
            "</blockquote>"
        ),
        "xtr_paid_generic": "✅ Оплата <b>{amt} ⭐</b> получена (Заказ #{order_id}).",

        "orders_title": "<b>📦 ИСТОРИЯ ЗАКАЗОВ</b>",
        "orders_my_title": "<b>📦 МОИ ЗАКАЗЫ</b>",
        "orders_empty": "<i>У вас пока нет оформленных заказов.</i>",
        "orders_cat_empty": "<i>Заказов в этой категории нет.</i>",
        "orders_btn_prog": "🔵 В процессе ({n})",
        "orders_btn_comp": "🟢 Выполненные ({n})",
        "orders_btn_canc": "🔴 Отменённые ({n})",

        "profile_text": (
            "<b>👤 ЛИЧНЫЙ КАБИНЕТ</b>\n\n"
            "<blockquote>"
            "▸ <b>Имя:</b> {name}\n"
            "▸ <b>ID:</b> <code>{uid}</code>\n"
            "▸ <b>Язык:</b> {lang_label}\n"
            "▸ <b>Баланс звёзд:</b> <b>{balance}</b> ⭐\n"
            "▸ <b>Всего заказов:</b> <b>{total}</b> (активных: <b>{active}</b>)\n"
            "▸ <b>Сумма покупок:</b> <b>{spent:.2f}</b>"
            "</blockquote>"
        ),

        "reviews_text": "<b>💬 Отзывы и выполненные заказы</b>\n\n<blockquote>Все выполненные заказы и отзывы покупателей публикуются в нашем канале.</blockquote>",
        "ref_section_text": (
            "<b>👥 РЕФЕРАЛЬНАЯ СИСТЕМА</b>\n\n"
            "Приглашай друзей и получай <b>+{bonus} ⭐</b> за каждого друга (покупка от {min_amt} ₽).\n\n"
            "<blockquote>🔗 <b>Ссылка:</b> <code>{ref_link}</code>\n"
            "👥 <b>Приглашено:</b> <b>{count}</b>\n"
            "⭐ <b>Баланс:</b> <b>{balance}</b></blockquote>"
        ),
        "ref_cb_text": (
            "<b>👥 РЕФЕРАЛЬНАЯ СИСТЕМА</b>\n\n"
            "<blockquote>🔗 <b>Ссылка:</b> <code>{ref_link}</code>\n"
            "👥 <b>Приглашено:</b> <b>{count}</b>\n"
            "⭐ <b>Баланс:</b> <b>{balance}</b></blockquote>"
        ),
        "ref_btn_top": "🏆 Лидерборд",
        "ref_btn_list": "📋 Мои рефералы",
        "ref_btn_withdraw": "📤 Вывести звёзды",
        "ref_top_title": "<b>🏆 ЛИДЕРБОРД РЕФЕРАЛОВ</b>\n",
        "ref_top_empty": "<i>Пока никто не пригласил друзей.</i>",
        "ref_top_you": " (Вы)",
        "ref_top_cnt": "{cnt} чел.",
        "ref_list_title": "<b>📋 ВАШИ РЕФЕРАЛЫ ({n})</b>\n",
        "ref_list_wait": "⏳ Ждём покупку",
        "ref_list_empty": "<i>Список пуст.</i>",
        "withdraw_text": "<b>📤 ВЫВОД БОНУСНЫХ ЗВЁЗД</b>\n\n<blockquote>Баланс: <b>{bal} ⭐</b> | Минимум: <b>{min_w} ⭐</b></blockquote>\n\nНапишите число:",
        "withdraw_bad_int": "❌ Введите целое число.",
        "withdraw_range": "❌ Доступно от {min_w} до {bal} ⭐.",
        "withdraw_ok": "✅ Заявка на вывод <b>{amt} ⭐</b> отправлена администратору!",

        "support_text": (
            "<b>🛟 Поддержка и документы GumStars</b>\n\n"
            "<blockquote>Опишите вашу проблему или номер заказа прямо в этот чат — сообщение попадёт администратору.\n\n"
            "👤 <b>Telegram:</b> @bull9bull\n"
            "📢 <b>Канал:</b> @GumStars\n"
            "💬 <b>Чат:</b> @GumsChat\n"
            "📧 <b>Email:</b> <code>gumsupport@gmail.com</code></blockquote>"
        ),
        "contacts_text": (
            "<b>⚙️ Контакты и документы GumStars</b>\n\n"
            "<blockquote>👤 <b>Telegram:</b> @bull9bull\n"
            "📢 <b>Канал:</b> @GumStars\n"
            "💬 <b>Чат:</b> @GumsChat\n"
            "📧 <b>Email:</b> <code>gumsupport@gmail.com</code></blockquote>"
        ),
        "docs_title": "📑 <b>Пользовательское соглашение, конфиденциальность и возврат GumStars</b>",
        "support_sent": "✅ Сообщение отправлено в поддержку!",

        "api_open_from_bot": "Откройте витрину через /start в Telegram-боте",
        "api_open_verify_from_bot": "Откройте проверку из Telegram-бота",
        "api_captcha_fail": "Пройдите автоматическую проверку безопасности",
        "api_verify_fail": "Проверка не завершена, попробуйте снова",
        "api_prod_not_found": "Товар не найден",
        "api_sell_range": "От {min_s} до {max_s} звёзд",
        "api_sell_bad_wallet": "Неверный TON-адрес (48 символов, EQ/UQ...)",
        "api_sell_bad_sbp_bank": "Укажите название банка для выплаты",
        "api_sell_bad_sbp_card": "Неверный номер карты (нужно 13–19 цифр)",
        "api_sell_bad_sbp_details": "Укажите корректный номер телефона для СБП и/или номер карты",
        "api_no_draft": "Не указан ID черновика",
        "buyer_msg_caption": "💬 <b>Сообщение от GumStars:</b>\n\n{body}",
        "buyer_delivery_caption": "📦 <b>Выдача от GumStars</b>",
        "buyer_vpn_key_msg": "🔑 <b>Ваш ключ доступа VPN (нажмите, чтобы скопировать):</b>\n<code>{vpn_key}</code>\n\n{guide}",
        "buyer_order_vpn_key_msg": "📦 <b>Выдача по заказу <code>#{order_id}</code>:</b>\n\n🔑 <b>Ключ доступа VPN (нажмите, чтобы скопировать):</b>\n<code>{vpn_key}</code>\n\n{guide}",
        "buyer_order_msg": "📦 <b>Сообщение по заказу <code>#{order_id}</code>:</b>\n\n{body}",
    },

    "en": {
        "btn_back_menu": "🏠 Main Menu",
        "btn_back_menu_short": "🏠 Menu",
        "btn_back": "🔙 Back",
        "btn_back_arrow": "« Back",
        "btn_cancel": "❌ Cancel",
        "btn_lang": "🌐 Язык / Language",
        "btn_my_orders": "📦 My Orders",
        "btn_ref_sys": "👥 Referral System",
        "btn_oferta": "📄 Terms of Service",
        "btn_privacy": "🔒 Privacy Policy",
        "btn_refund": "↩️ Refund Policy",
        "btn_docs": "📄 Service Docs",
        "btn_contacts": "📬 Support Contacts",
        "btn_support_dm": "💬 Message Support (@bull9bull)",
        "btn_reviews_channel": "⭐ Open Reviews Channel",
        "btn_subscribe_channel": "📢 Join Channel",
        "btn_check_sub": "✅ Check Subscription",
        "btn_webapp_vpn": "🛡 Open Mini App · VPN",
        "btn_webapp_esim": "🌍 Open Mini App · eSIM",
        "btn_webapp_subs": "🎬 Open Mini App · Subscriptions",
        "btn_webapp_sell": "💸 Open Mini App · Sell ⭐",
        "placeholder_menu": "Choose a section 👇",
        "friend_default": "friend",
        "client_default": "Customer",

        "lang_choose_title": (
            "🌐 <b>Choose your language / Выберите язык</b>\n\n"
            "<blockquote>Bot texts, buttons, and section covers will automatically switch to your selected language.</blockquote>"
        ),
        "lang_updated_alert": "✅ Language set to English",

        "sub_gate_text": (
            "📢 <b>Subscribe to our channel to use the bot</b>\n\n"
            "<blockquote>1. Tap «📢 Join Channel» and subscribe.\n"
            "2. Come back here and tap «✅ Check Subscription».</blockquote>"
        ),
        "sub_not_found_alert": "⚠️ You haven't subscribed yet! Join the channel and tap «Check Subscription».",
        "sub_confirmed_alert": "✅ Subscription verified! Welcome to GumStars!",

        "menu_header": (
            "✨ <b>Welcome to GumStars, {user_name}!</b>\n"
            "Shop for Telegram Stars, Premium, VPN, eSIM & digital subscriptions.\n\n"
        ),
        "menu_info_ref": (
            "<blockquote>"
            "⭐ <b>Your balance:</b> <b>{balance}</b> Stars\n"
            "🎁 <b>Bonus +{bonus} ⭐</b> on your friend's first order ({min_amt} ₽ / ~$3.5+)\n"
            "🔗 <b>Referral link:</b> <code>{ref_link}</code>"
            "</blockquote>\n\n"
        ),
        "menu_info_plain": (
            "<blockquote>"
            "⭐ <b>Your balance:</b> <b>{balance}</b> Stars\n"
            "💳 <b>Payment methods:</b> {methods}"
            "</blockquote>\n\n"
        ),
        "menu_footer": "Open the Mini App or pick a section from the menu below 👇",
        "payment_sbp": "SBP (RU Banks)",

        "new_ref_notify": "🎉 A new user joined via your link: <b>{user_name}</b>!",
        "ref_bonus_notify": (
            "🎉 <b>Referral bonus!</b>\n\n"
            "<blockquote>Your invited friend completed a purchase of {min_amt} ₽ (~$3.5)+!\n"
            "<b>+{bonus} ⭐</b> has been credited to your balance.</blockquote>"
        ),

        "order_cancelled_alert": "❌ Order cancelled!",
        "order_cancelled_msg": "❌ <b>Order cancelled</b>\n\n<blockquote>Choose another item from the menu.</blockquote>",

        "stars_section_text": (
            "<b>⭐ Telegram Stars & Premium</b>\n\n"
            "<blockquote>⭐ Stars - <b>Auto-delivery (1–3 min)</b>\n"
            "💎 Premium - <b>Semi-auto (5–20 min)</b></blockquote>\n\n"
            "Select a category 👇"
        ),
        "stars_menu_edit": "<b>⭐ Telegram Stars & Premium Shop</b>\n\nSelect a category 👇",
        "btn_buy_stars": "⭐ Buy Telegram Stars",
        "btn_buy_premium": "💎 Buy Telegram Premium",
        "ask_recipient": "<b>👤 Who is the recipient?</b>",
        "btn_rec_self": "👤 For myself",
        "btn_rec_friend": "🎁 For a friend (@username)",
        "ask_friend_username": "<b>✏️ Send recipient @username</b> (e.g. <code>@durov</code>):",
        "invalid_username": "⚠️ Enter a valid @username (Latin letters, 4+ chars):",
        "stars_pack_title": "<b>⭐ Choose a Telegram Stars pack</b>",
        "stars_pack_btn": "⭐ {qty} Stars",
        "prem_pack_title": (
            "<b>💎 Choose Telegram Premium duration</b>\n\n"
            "<blockquote>⏳ <b>Semi-auto:</b> 5–20 min (06:00–21:00 MSK / UTC+3), night orders next morning.</blockquote>"
        ),
        "prem_pack_btn": "💎 {months} mo.",

        "vpn_section_text": (
            "<b>🛡 VPN · Netherlands (Amsterdam)</b>\n\n"
            "<blockquote>⚡ <b>Auto-delivery (1–5 min)</b> · Up to 2 devices · iOS (V2Box) · Android / Windows (Hiddify)</blockquote>\n\n"
            "Select duration 👇"
        ),
        "vpn_1m": "🛡 1 mo",
        "vpn_3m": "🛡 3 mo",
        "vpn_6m": "🛡 6 mo",

        "esim_section_text": (
            "<b>🌍 eSIM</b>\n\n"
            "<blockquote>⏳ <b>Semi-auto: 5–20 min</b> (06:00–21:00 MSK / UTC+3, night orders next morning) · Global (199 countries) - crypto only\n"
            "📱 Check eSIM support before ordering (dial <code>*#06#</code> → look for <b>EID</b>)</blockquote>\n\n"
            "Select a destination 👇"
        ),
        "esim_crypto_suffix": " (crypto only)",
        "esim_country_not_found": "❌ Country not found",
        "esim_all_countries": "🔙 All eSIM countries",
        "esim_note_crypto": "⚠️ <b>Crypto only</b> (CryptoBot / xRocket / USDT / GRAM).",
        "esim_note_all": "💎 Crypto payments (CryptoBot / xRocket / USDT / GRAM).",
        "esim_country_plans": "{name} - eSIM plans",
        "esim_choose_plan": "Select a plan 👇",

        "subs_section_text": (
            "<b>🎬 Subscriptions (1 month)</b>\n\n"
            "<blockquote>⏳ <b>Semi-auto:</b>\n"
            "• YouTube & Netflix — 5–20 min (06:00–21:00 MSK / UTC+3)\n"
            "• Spotify — usually ~1h, max 6h (08:00–22:00 MSK / UTC+3)\n"
            "🌅 Night orders are fulfilled next morning. Full terms are inside each service card.</blockquote>\n\n"
            "Select a service 👇"
        ),
        "sub_yt_btn": "▶️ YouTube",
        "sub_sp_btn": "🎧 Spotify",
        "sub_nf_btn": "🍿 Netflix",
        "sub_eta_label": "⏳ Delivery: {eta}",
        "sub_short_input": "⚠️ Too short. Please try again:",
        "sub_expired": "❌ Session expired, please choose the item again.",
        "prod_not_found": "❌ Product not found",
        "wait_short": "⏳ Please wait...",

        "err_sbp_min": "SBP (RU banks) requires orders from {min_sbp} ₽",
        "err_sbp_off": "SBP gateway is temporarily unavailable",
        "err_invoice_fail": "Could not create an invoice for the selected payment method",
        "err_invoice_generic": "Failed to create invoice",
        "err_bad_choice": "❌ Invalid selection",
        "err_choice_expired": "❌ Selection expired, please choose the item again.",
        "err_choice_expired_menu": "❌ Selection expired, open the item from the menu.",
        "err_order_not_found": "❌ Order not found, please choose the item again.",
        "err_draft_expired": "Verification request expired. Please select the product again.",
        "err_checkout_inflight": "Invoice is already being created...",

        "pick_pay_title": "<b>💳 Choose a payment method</b>",
        "lbl_product": "📦 <b>Product:</b>",
        "lbl_recipient": "👤 <b>Recipient:</b>",
        "lbl_details": "📝 <b>Details:</b>",
        "gateways_unavailable": "<i>Payment gateways are temporarily unavailable.</i>",
        "pay_btn_sbp": "🇷🇺 SBP (RU) - {amt} ₽ (+{pct}%)",
        "pay_btn_cbot": "💎 CryptoBot - {amt:.2f} USDT (+{pct}%)",
        "pay_btn_xrocket": "🚀 xRocket Pay - {amt:.2f} USDT (+{pct}%)",
        "pay_btn_usdt": "🟢 USDT (TON) - {amt:.2f} USDT (0%)",
        "pay_btn_ton": "💎 GRAM (TON) - ~{amt:.2f} GRAM (+7%)",
        "pay_btn_gram": "💎 GRAM (TON) - ~{amt} GRAM (+7%)",
        "method_sbp": "🇷🇺 SBP",
        "method_cbot": "💎 CryptoBot (+{pct}%)",
        "method_xr": "🚀 xRocket Pay (+{pct}%)",
        "method_usdt": "🟢 USDT (TON) · QR",
        "method_ton": "💎 GRAM (TON) · QR",
        "method_gram": "💎 GRAM (TON) · QR",
        "method_default": "Payment",

        "verify_human_title": "🛡 <b>Human verification</b>",
        "verify_human_desc": "Tap below to open a mini-window that completes automatic verification in 2 seconds and sends your invoice.",
        "verify_human_btn": "🛡 Verify (auto · 2 sec)",
        "verify_back_methods": "⬅️ Back to payment methods",
        "verify_auto_toast": "🛡 Running security check...",
        "verify_auto_wait": "🛡 <b>Automatic security check...</b>\n\n<blockquote>📦 {title} · {method}</blockquote>\n<i>Please wait 2 seconds...</i>",

        "checkout_created": "<b>✅ Order <code>#{order_id}</code> created!</b>",
        "checkout_autocheck_hint": "<i>Auto-confirmation runs after payment (or tap «Check»).</i>",
        "checkout_pay_sbp": "🇷🇺 Pay via SBP ({amt} ₽)",
        "checkout_chk_sbp": "🔄 Check SBP Payment",
        "checkout_pay_cbot": "💎 Pay via CryptoBot ({amt} USDT)",
        "checkout_chk_cbot": "🔄 Check CryptoBot",
        "checkout_pay_xr": "🚀 Pay via xRocket ({amt} USDT)",
        "checkout_chk_xr": "🔄 Check xRocket",
        "checkout_ton_usdt": "🟢 USDT (TON) - {amt} USDT (QR)",
        "checkout_ton_ton": "💎 GRAM (TON) - {amt} GRAM (QR)",
        "checkout_ton_gram": "💎 GRAM (TON) - {amt} GRAM (QR)",
        "btn_switch_pay": "💳 Other payment method",
        "btn_cancel_order": "❌ Cancel order",

        "ton_menu_title": "<b>👛 Direct TON Transfer (Order <code>#{order_id}</code>)</b>\n\nSelect a coin 👇",
        "ton_stale": "❌ Payment details expired, please create a new order.",
        "ton_coin_btn": "🪙 {coin} (TON) - {amt} {coin}",
        "ton_qr_caption": (
            "⚡ <b>Order <code>#{order_id}</code> · {coin} (TON)</b>\n\n"
            "📸 <b>Scan the personal QR code with your wallet:</b> amount and memo will prefill automatically.\n\n"
            "💵 <b>EXACT AMOUNT:</b> <code>{amt}</code> <b>{coin}</b>\n\n"
            "👛 <b>Wallet address:</b>\n<code>{wallet}</code>\n\n"
            "💬 <b>REQUIRED comment (MEMO):</b>\n<code>{memo}</code>\n\n"
            "⚠️ <i>Keep ~0.1 GRAM in your wallet for TON network fees so Tonkeeper won't deduct from the transfer amount. Auto-confirmation runs right after on-chain confirmation.</i>"
        ),
        "ton_pay_btn": "⚡ Pay Invoice ({coin})",
        "ton_chk_btn": "🔄 Check Transfer",
        "ton_details_missing": "❌ Payment details not found.",
        "ton_data_missing": "❌ Transfer data not found.",
        "ton_confirmed": "✅ Transfer confirmed!",
        "ton_pending": "⏳ Transaction not yet seen on-chain. Wait 10–20 sec and try again.",
        "ton_manual_sent_alert": "✅ Admin has been notified!",
        "ton_manual_sent_text": (
            "⏳ <b>Transfer check request <code>#{order_id}</code> sent!</b>\n\n"
            "<blockquote>An admin will verify <b>{amt} {coin}</b> (MEMO: <code>{memo}</code>) and deliver your order.</blockquote>"
        ),

        "pay_already": "✅ Order already paid!",
        "pay_sbp_ok": "✅ SBP payment confirmed!",
        "pay_sbp_wait": "⏳ Payment not received yet. Complete the payment and try again.",
        "pay_cbot_off": "⚠️ CryptoBot is not configured.",
        "pay_cbot_missing": "❌ CryptoBot invoice not found.",
        "pay_cbot_ok": "✅ CryptoBot payment confirmed!",
        "pay_cbot_wait": "⏳ Invoice is not paid yet.",
        "pay_xr_ok": "✅ xRocket payment confirmed!",
        "pay_xr_wait": "⏳ xRocket invoice is not paid yet.",

        "paid_stars_ok": "<b>🎉 Payment received! Stars delivered! ⭐</b>\n\n<blockquote>📦 <b>Product:</b> {title}\n🎯 <b>Recipient:</b> <code>{target}</code></blockquote>",
        "paid_stars_manual": "<b>✅ Payment received!</b>\n\n<blockquote>📦 <b>Product:</b> {title}\n⏳ An admin will deliver your Stars shortly.</blockquote>",
        "paid_prem_sbp_eta": "⏳ Your Telegram Premium will be sent and activated within 24 hours.",
        "paid_prem_crypto_eta": "⏳ Admin will activate Telegram Premium (5–20 min during 06:00–21:00 MSK; night orders next morning).",
        "paid_order_accepted": "<b>✅ Payment received! Order <code>#{order_id}</code> accepted!</b>\n\n<blockquote>📦 <b>Product:</b> {title}\n🎯 <b>Recipient:</b> <code>{target}</code>\n{eta}</blockquote>",
        "paid_vpn_auto": "<b>🎉 Payment received! Your VPN is ready!</b>\n\n<blockquote>📦 <b>Product:</b> {title}\n🔑 <b>Access key (tap to copy):</b>\n<code>{vpn_key}</code></blockquote>\n\n{guide}",
        "paid_vpn_manual": "<b>✅ Payment received! Order <code>#{order_id}</code> accepted!</b>\n\n<blockquote>📦 <b>Product:</b> {title}\n⏳ Your VPN key will arrive in 1–5 min — meanwhile install the app using the guide below.</blockquote>\n\n{guide}",
        "paid_vpn_choose_os": (
            "<b>🎉 Payment received! Your VPN is ready!</b>\n\n"
            "<blockquote>📦 <b>Product:</b> {title}\n"
            "📱 <b>Choose your device</b> — I will send the photo guide, app download link, and your VPN key:</blockquote>"
        ),
        "paid_vpn_choose_os_manual": (
            "<b>✅ Payment received! Order <code>#{order_id}</code> accepted!</b>\n\n"
            "<blockquote>📦 <b>Product:</b> {title}\n"
            "⏳ An admin will send your key within 1–5 min.\n"
            "📱 <b>Choose your device</b> — I will send the photo guide and download link right now:</blockquote>"
        ),
        "vpn_download_app_btn": "📲 Download {app}",
        "vpn_os_key_msg": (
            "🔗 <b>Download {app}:</b>\n{url}\n\n"
            "🔑 <b>Your VPN key (tap to copy):</b>\n<code>{vpn_key}</code>\n\n"
            "<i>Setting up a second device on another OS? Tap below:</i>"
        ),
        "vpn_os_pending_key_msg": (
            "🔗 <b>Download {app}:</b>\n{url}\n\n"
            "⏳ <b>Your VPN key is on the way</b> and will arrive in a separate message within 1–5 min.\n\n"
            "<i>Setting up a second device on another OS? Tap below:</i>"
        ),
        "paid_esim_eta": "⏳ Admin will send your eSIM QR code within 5–20 min (06:00–21:00 MSK / UTC+3).\n🌅 Night orders are fulfilled next morning. Scan QR on Wi-Fi.",
        "paid_yt_eta": "⏳ Activation link will be sent in 5–20 min (06:00–21:00 MSK / UTC+3).\n🌅 Night orders are fulfilled next morning (link stays valid for 2 hours).",
        "paid_sp_eta": "⏳ Admin will activate Spotify on your account usually within 1 hour, max up to 6 hours (08:00–22:00 MSK / UTC+3).\n🌅 Night orders are fulfilled next morning.",
        "paid_sub_eta": "⏳ Admin will activate your subscription in 5–20 min (06:00–21:00 MSK / UTC+3).\n🌅 Night orders are fulfilled next morning.",
        "paid_other_eta": "⏳ Admin will process your order within 5–20 min (06:00–21:00 MSK). Night orders are processed next morning.",
        "paid_generic_accepted": "<b>✅ Payment received! Order <code>#{order_id}</code> accepted!</b>\n\n<blockquote>📦 <b>Product:</b> {title}\n{eta}</blockquote>",

        "buyer_order_completed": "🎉 <b>Your order <code>#{order_id}</code> is completed!</b>\n\n<blockquote>Thank you for shopping at <b>GumStars</b>! ✨</blockquote>",
        "buyer_order_completed_short": "🎉 <b>Your order <code>#{order_id}</code> is completed!</b> Thank you for shopping at <b>GumStars</b>! ✨",
        "buyer_sell_paid": (
            "💸 <b>USDT payout sent!</b>\n\n"
            "<blockquote>🆔 Request: <code>#{req_id}</code>\n"
            "⭐ Stars sold: <b>{stars} ⭐</b>\n"
            "💰 Payout: <b>{usdt} USDT</b>\n"
            "👛 Wallet: <code>{wallet}</code></blockquote>\n\n"
            "Thanks for selling Stars with <b>GumStars</b>!"
        ),
        "buyer_sell_paid_sbp": (
            "💸 <b>Bank / SBP payout sent!</b>\n\n"
            "<blockquote>🆔 Request: <code>#{req_id}</code>\n"
            "⭐ Stars sold: <b>{stars} ⭐</b>\n"
            "💰 Payout: <b>{rub} ₽</b>\n"
            "🏦 Bank: <b>{bank}</b>\n"
            "💳 Card: <code>{card}</code>\n"
            "📱 Phone: <code>{phone}</code></blockquote>\n\n"
            "Thanks for selling Stars with <b>GumStars</b>!"
        ),

        "sell_intro": (
            "<b>💸 Sell Telegram Stars</b>\n\n"
            "<blockquote>"
            "• ⏳ <b>Semi-auto (5–20 min)</b>\n"
            "• Rate: <b>1 ⭐ = {rate_rub:.2f} ₽ (SBP / Card)</b> or <b>${rate_usdt:.4f} USDT</b>\n"
            "• Limits: <b>{min_s}–{max_s} ⭐</b> · payout to <b>Bank / SBP</b> or <b>USDT (TON)</b>"
            "</blockquote>\n\n"
            "👇 Pick an amount or type a number:"
        ),
        "sell_bad_int": "❌ Enter a whole number of Stars (e.g. <code>250</code>):",
        "sell_range_err": "❌ Allowed range: from <b>{min_s}</b> to <b>{max_s} ⭐</b>.",
        "sell_choose_method": (
            "<b>💳 Choose payout method for {qty} ⭐</b>\n\n"
            "<blockquote>"
            "🇷🇺 <b>SBP / Bank Card:</b> <b>{rub} ₽</b> (to card or SBP phone)\n"
            "💎 <b>USDT (TON):</b> <b>{usdt} USDT</b>"
            "</blockquote>\n\n"
            "Select payout method 👇"
        ),
        "sell_method_sbp_btn": "🇷🇺 SBP / Bank Card ({rub} ₽)",
        "sell_method_usdt_btn": "💎 USDT TON (${usdt})",
        "sell_ask_sbp_bank": (
            "<b>🏦 Enter your bank name for {rub} ₽ payout</b>\n\n"
            "<blockquote>⭐ Selling: <b>{qty} ⭐</b>\n"
            "💰 Payout: <b>{rub} ₽</b></blockquote>\n\n"
            "Tap a bank button below or type any bank name:"
        ),
        "sell_ask_sbp_card": (
            "<b>💳 Enter your bank card number ({bank})</b>\n\n"
            "<blockquote>Send 13–19 card digits, or tap «Skip» if you want SBP transfer by phone number only:</blockquote>"
        ),
        "sell_card_skip_btn": "⏭ Skip (SBP phone only)",
        "sell_bad_card": "❌ Enter a valid card number (13–19 digits) or tap «Skip».",
        "sell_bad_phone": "❌ Enter a valid phone number (e.g. <code>+79991234567</code>) or share your contact.",
        "sell_ask_wallet": (
            "<b>👛 Enter your TON wallet to receive USDT</b>\n\n"
            "<blockquote>⭐ Selling: <b>{qty} ⭐</b>\n"
            "💰 You get: <b>{usdt} USDT (TON network)</b></blockquote>\n\n"
            "Send your wallet address (starts with <code>UQ...</code> or <code>EQ...</code>, 48 chars):"
        ),
        "sell_bad_wallet": "❌ Invalid TON address.\nAddress must start with <code>UQ</code> or <code>EQ</code> (48 chars).",
        "sell_share_contact_btn": "📱 Share Contact to Verify",
        "sell_share_contact_text": "<b>📱 Phone & Security Check</b>\n\n<blockquote>Tap «📱 Share Contact» below or type your phone number for SBP transfer.</blockquote>",
        "sell_bad_contact": "❌ Please share your own contact or enter a phone number!",
        "sell_invoice_sent": "✅ Details confirmed! Sending Stars invoice 👇",
        "sell_invoice_title": "Sell {qty} Telegram Stars",
        "sell_invoice_desc": "Payout {usdt} USDT to {wallet}... (Request #{req_id})",
        "sell_invoice_desc_sbp": "Payout {rub} ₽ ({bank}) · Request #{req_id}",
        "sell_stars_received": (
            "<b>✅ Stars received! Request <code>#{req_id}</code> is in progress.</b>\n\n"
            "<blockquote>"
            "⭐ <b>Stars sent:</b> <b>{stars} ⭐</b>\n"
            "💰 <b>Payout:</b> <b>{usdt} USDT</b>\n"
            "👛 <b>Wallet:</b> <code>{wallet}</code>\n"
            "⏳ Please wait for the transfer from an admin (usually 5–20 min)."
            "</blockquote>"
        ),
        "sell_stars_received_sbp": (
            "<b>✅ Stars received! Request <code>#{req_id}</code> is in progress.</b>\n\n"
            "<blockquote>"
            "⭐ <b>Stars sent:</b> <b>{stars} ⭐</b>\n"
            "💰 <b>Payout:</b> <b>{rub} ₽</b>\n"
            "🏦 <b>Bank:</b> <b>{bank}</b>\n"
            "💳 <b>Card:</b> <code>{card}</code>\n"
            "📱 <b>Phone:</b> <code>{phone}</code>\n"
            "⏳ Please wait for the transfer from an admin (usually 5–20 min)."
            "</blockquote>"
        ),
        "xtr_paid_generic": "✅ Payment of <b>{amt} ⭐</b> received (Order #{order_id}).",

        "orders_title": "<b>📦 ORDER HISTORY</b>",
        "orders_my_title": "<b>📦 MY ORDERS</b>",
        "orders_empty": "<i>You don't have any orders yet.</i>",
        "orders_cat_empty": "<i>No orders in this category.</i>",
        "orders_btn_prog": "🔵 In Progress ({n})",
        "orders_btn_comp": "🟢 Completed ({n})",
        "orders_btn_canc": "🔴 Cancelled ({n})",

        "profile_text": (
            "<b>👤 PERSONAL PROFILE</b>\n\n"
            "<blockquote>"
            "▸ <b>Name:</b> {name}\n"
            "▸ <b>ID:</b> <code>{uid}</code>\n"
            "▸ <b>Language:</b> {lang_label}\n"
            "▸ <b>Stars balance:</b> <b>{balance}</b> ⭐\n"
            "▸ <b>Total orders:</b> <b>{total}</b> (active: <b>{active}</b>)\n"
            "▸ <b>Total spent:</b> <b>{spent:.2f}</b>"
            "</blockquote>"
        ),

        "reviews_text": "<b>💬 Reviews & Completed Orders</b>\n\n<blockquote>All completed orders and customer reviews are posted in our channel.</blockquote>",
        "ref_section_text": (
            "<b>👥 REFERRAL SYSTEM</b>\n\n"
            "Invite friends and earn <b>+{bonus} ⭐</b> per friend (first order from {min_amt} ₽ / ~$3.5).\n\n"
            "<blockquote>🔗 <b>Link:</b> <code>{ref_link}</code>\n"
            "👥 <b>Invited:</b> <b>{count}</b>\n"
            "⭐ <b>Balance:</b> <b>{balance}</b></blockquote>"
        ),
        "ref_cb_text": (
            "<b>👥 REFERRAL SYSTEM</b>\n\n"
            "<blockquote>🔗 <b>Link:</b> <code>{ref_link}</code>\n"
            "👥 <b>Invited:</b> <b>{count}</b>\n"
            "⭐ <b>Balance:</b> <b>{balance}</b></blockquote>"
        ),
        "ref_btn_top": "🏆 Leaderboard",
        "ref_btn_list": "📋 My Referrals",
        "ref_btn_withdraw": "📤 Withdraw Stars",
        "ref_top_title": "<b>🏆 REFERRAL LEADERBOARD</b>\n",
        "ref_top_empty": "<i>No referrals yet.</i>",
        "ref_top_you": " (You)",
        "ref_top_cnt": "{cnt} invited",
        "ref_list_title": "<b>📋 YOUR REFERRALS ({n})</b>\n",
        "ref_list_wait": "⏳ Waiting for purchase",
        "ref_list_empty": "<i>List is empty.</i>",
        "withdraw_text": "<b>📤 WITHDRAW BONUS STARS</b>\n\n<blockquote>Balance: <b>{bal} ⭐</b> | Minimum: <b>{min_w} ⭐</b></blockquote>\n\nEnter amount:",
        "withdraw_bad_int": "❌ Enter a whole number.",
        "withdraw_range": "❌ Available from {min_w} to {bal} ⭐.",
        "withdraw_ok": "✅ Withdrawal request for <b>{amt} ⭐</b> sent to admin!",

        "support_text": (
            "<b>🛟 Support & Docs - GumStars</b>\n\n"
            "<blockquote>Describe your issue or order ID right here in chat - your message goes straight to an admin.\n\n"
            "👤 <b>Telegram:</b> @bull9bull\n"
            "📢 <b>Channel:</b> @GumStars\n"
            "💬 <b>Chat:</b> @GumsChat\n"
            "📧 <b>Email:</b> <code>gumsupport@gmail.com</code></blockquote>"
        ),
        "contacts_text": (
            "<b>⚙️ Contacts & Docs - GumStars</b>\n\n"
            "<blockquote>👤 <b>Telegram:</b> @bull9bull\n"
            "📢 <b>Channel:</b> @GumStars\n"
            "💬 <b>Chat:</b> @GumsChat\n"
            "📧 <b>Email:</b> <code>gumsupport@gmail.com</code></blockquote>"
        ),
        "docs_title": "📑 <b>Terms of Service, Privacy & Refund Policy - GumStars</b>",
        "support_sent": "✅ Message sent to support!",

        "api_open_from_bot": "Open the store via /start in the Telegram bot",
        "api_open_verify_from_bot": "Open verification from the Telegram bot",
        "api_captcha_fail": "Complete automatic security verification",
        "api_verify_fail": "Verification incomplete, please try again",
        "api_prod_not_found": "Product not found",
        "api_sell_range": "From {min_s} to {max_s} Stars",
        "api_sell_bad_wallet": "Invalid TON address (48 chars, EQ/UQ...)",
        "api_sell_bad_sbp_bank": "Enter your bank name",
        "api_sell_bad_sbp_card": "Invalid card number (13–19 digits required)",
        "api_sell_bad_sbp_details": "Enter a valid SBP phone number and/or card number",
        "api_no_draft": "Missing draft ID",
        "buyer_msg_caption": "💬 <b>Message from GumStars:</b>\n\n{body}",
        "buyer_delivery_caption": "📦 <b>Delivery from GumStars</b>",
        "buyer_vpn_key_msg": "🔑 <b>Your VPN access key (tap to copy):</b>\n<code>{vpn_key}</code>\n\n{guide}",
        "buyer_order_vpn_key_msg": "📦 <b>Order <code>#{order_id}</code> delivery:</b>\n\n🔑 <b>VPN access key (tap to copy):</b>\n<code>{vpn_key}</code>\n\n{guide}",
        "buyer_order_msg": "📦 <b>Message regarding order <code>#{order_id}</code>:</b>\n\n{body}",
    },

    "es": {
        "btn_back_menu": "🏠 Menú principal",
        "btn_back_menu_short": "🏠 Menú",
        "btn_back": "🔙 Atrás",
        "btn_back_arrow": "« Atrás",
        "btn_cancel": "❌ Cancelar",
        "btn_lang": "🌐 Idioma / Language",
        "btn_my_orders": "📦 Mis pedidos",
        "btn_ref_sys": "👥 Referidos",
        "btn_oferta": "📄 Términos de uso",
        "btn_privacy": "🔒 Política de privacidad",
        "btn_refund": "↩️ Política de reembolso",
        "btn_docs": "📄 Documentos",
        "btn_contacts": "📬 Contacto de soporte",
        "btn_support_dm": "💬 Escribir al soporte (@bull9bull)",
        "btn_reviews_channel": "⭐ Canal de reseñas",
        "btn_subscribe_channel": "📢 Unirse al canal",
        "btn_check_sub": "✅ Verificar suscripción",
        "btn_webapp_vpn": "🛡 Abrir Mini App · VPN",
        "btn_webapp_esim": "🌍 Abrir Mini App · eSIM",
        "btn_webapp_subs": "🎬 Abrir Mini App · Suscripciones",
        "btn_webapp_sell": "💸 Abrir Mini App · Vender ⭐",
        "placeholder_menu": "Elige una sección 👇",
        "friend_default": "amigo",
        "client_default": "Cliente",

        "lang_choose_title": (
            "🌐 <b>Elige tu idioma / Choose your language</b>\n\n"
            "<blockquote>Los textos, botones y portadas cambiarán automáticamente al idioma elegido.</blockquote>"
        ),
        "lang_updated_alert": "✅ Idioma cambiado a Español",

        "sub_gate_text": (
            "📢 <b>Suscríbete a nuestro canal para usar el bot</b>\n\n"
            "<blockquote>1. Pulsa «📢 Unirse al canal» y suscríbete.\n"
            "2. Vuelve aquí y pulsa «✅ Verificar suscripción».</blockquote>"
        ),
        "sub_not_found_alert": "⚠️ ¡Aún no te has suscrito! Únete al canal y pulsa «Verificar suscripción».",
        "sub_confirmed_alert": "✅ ¡Suscripción verificada! ¡Bienvenido a GumStars!",

        "menu_header": (
            "✨ <b>¡Bienvenido a GumStars, {user_name}!</b>\n"
            "Tienda de Telegram Stars, Premium, VPN, eSIM y suscripciones.\n\n"
        ),
        "menu_info_ref": (
            "<blockquote>"
            "⭐ <b>Tu saldo:</b> <b>{balance}</b> Stars\n"
            "🎁 <b>Bono +{bonus} ⭐</b> por la 1.ª compra de tu amigo ({min_amt} ₽ / ~$3.5+)\n"
            "🔗 <b>Enlace ref:</b> <code>{ref_link}</code>"
            "</blockquote>\n\n"
        ),
        "menu_info_plain": (
            "<blockquote>"
            "⭐ <b>Tu saldo:</b> <b>{balance}</b> Stars\n"
            "💳 <b>Métodos de pago:</b> {methods}"
            "</blockquote>\n\n"
        ),
        "menu_footer": "Abre la Mini App o elige una sección en el menú 👇",
        "payment_sbp": "SBP (Bancos RU)",

        "new_ref_notify": "🎉 ¡Nuevo usuario registrado con tu enlace: <b>{user_name}</b>!",
        "ref_bonus_notify": (
            "🎉 <b>¡Bono de referido!</b>\n\n"
            "<blockquote>¡Tu amigo realizó una compra de {min_amt} ₽ (~$3.5) o más!\n"
            "Has recibido <b>+{bonus} ⭐</b> en tu saldo.</blockquote>"
        ),

        "order_cancelled_alert": "❌ ¡Pedido cancelado!",
        "order_cancelled_msg": "❌ <b>Pedido cancelado</b>\n\n<blockquote>Elige otro producto en el menú.</blockquote>",

        "stars_section_text": (
            "<b>⭐ Telegram Stars & Premium</b>\n\n"
            "<blockquote>⭐ Stars - <b>Entrega automática (1–3 min)</b>\n"
            "💎 Premium - <b>Semiautomático (5–20 min)</b></blockquote>\n\n"
            "Elige una categoría 👇"
        ),
        "stars_menu_edit": "<b>⭐ Tienda Telegram Stars & Premium</b>\n\nElige una categoría 👇",
        "btn_buy_stars": "⭐ Comprar Telegram Stars",
        "btn_buy_premium": "💎 Comprar Telegram Premium",
        "ask_recipient": "<b>👤 ¿Para quién es el pedido?</b>",
        "btn_rec_self": "👤 Para mí",
        "btn_rec_friend": "🎁 Para un amigo (@username)",
        "ask_friend_username": "<b>✏️ Envía el @username del destinatario</b> (ej: <code>@durov</code>):",
        "invalid_username": "⚠️ Introduce un @username válido (letras latinas, mín. 4 caracteres):",
        "stars_pack_title": "<b>⭐ Elige un paquete de Telegram Stars</b>",
        "stars_pack_btn": "⭐ {qty} Stars",
        "prem_pack_title": (
            "<b>💎 Elige duración de Telegram Premium</b>\n\n"
            "<blockquote>⏳ <b>Semiautomático:</b> 5–20 min (06:00–21:00 MSK / UTC+3), pedidos nocturnos por la mañana.</blockquote>"
        ),
        "prem_pack_btn": "💎 {months} meses",

        "vpn_section_text": (
            "<b>🛡 VPN · Países Bajos (Ámsterdam)</b>\n\n"
            "<blockquote>⚡ <b>Automático (1–5 min)</b> · Hasta 2 dispositivos · iOS (V2Box) · Android / Windows (Hiddify)</blockquote>\n\n"
            "Elige el plazo 👇"
        ),
        "vpn_1m": "🛡 1 mes",
        "vpn_3m": "🛡 3 meses",
        "vpn_6m": "🛡 6 meses",

        "esim_section_text": (
            "<b>🌍 eSIM</b>\n\n"
            "<blockquote>⏳ <b>Semiautomático: 5–20 min</b> (06:00–21:00 MSK / UTC+3, nocturnos por la mañana) · Global (199 países) - solo cripto\n"
            "📱 Verifica soporte eSIM en tu teléfono (<code>*#06#</code> → debe mostrar <b>EID</b>)</blockquote>\n\n"
            "Elige destino 👇"
        ),
        "esim_crypto_suffix": " (solo cripto)",
        "esim_country_not_found": "❌ País no encontrado",
        "esim_all_countries": "🔙 Todos los países eSIM",
        "esim_note_crypto": "⚠️ <b>Solo cripto</b> (CryptoBot / xRocket / USDT / GRAM).",
        "esim_note_all": "💎 Pago con criptomonedas (CryptoBot / xRocket / USDT / GRAM).",
        "esim_country_plans": "{name} - planes eSIM",
        "esim_choose_plan": "Elige un paquete 👇",

        "subs_section_text": (
            "<b>🎬 Suscripciones (1 mes)</b>\n\n"
            "<blockquote>⏳ <b>Semiautomático:</b>\n"
            "• YouTube y Netflix — 5–20 min (06:00–21:00 MSK / UTC+3)\n"
            "• Spotify — normalmente ~1h, máx. 6h (08:00–22:00 MSK / UTC+3)\n"
            "🌅 Los pedidos nocturnos se atienden por la mañana. Términos completos en cada servicio.</blockquote>\n\n"
            "Elige servicio 👇"
        ),
        "sub_yt_btn": "▶️ YouTube",
        "sub_sp_btn": "🎧 Spotify",
        "sub_nf_btn": "🍿 Netflix",
        "sub_eta_label": "⏳ Entrega: {eta}",
        "sub_short_input": "⚠️ Demasiado corto. Inténtalo de nuevo:",
        "sub_expired": "❌ El pedido expiró, elige el producto de nuevo.",
        "prod_not_found": "❌ Producto no encontrado",
        "wait_short": "⏳ Espera...",

        "err_sbp_min": "SBP (bancos RU) disponible para pedidos desde {min_sbp} ₽",
        "err_sbp_off": "Pasarela SBP temporalmente no disponible",
        "err_invoice_fail": "No se pudo crear la factura para este método",
        "err_invoice_generic": "No se pudo crear la factura",
        "err_bad_choice": "❌ Selección inválida",
        "err_choice_expired": "❌ Selección expirada, elige el producto otra vez.",
        "err_choice_expired_menu": "❌ Selección expirada, abre el producto desde el menú.",
        "err_order_not_found": "❌ Pedido no encontrado, elige el producto otra vez.",
        "err_draft_expired": "Solicitud de verificación expirada. Elige el producto de nuevo.",
        "err_checkout_inflight": "La factura ya se está generando...",

        "pick_pay_title": "<b>💳 Elige método de pago</b>",
        "lbl_product": "📦 <b>Producto:</b>",
        "lbl_recipient": "👤 <b>Destinatario:</b>",
        "lbl_details": "📝 <b>Datos:</b>",
        "gateways_unavailable": "<i>Pasarelas de pago temporalmente no disponibles.</i>",
        "pay_btn_sbp": "🇷🇺 SBP (RU) - {amt} ₽ (+{pct}%)",
        "pay_btn_cbot": "💎 CryptoBot - {amt:.2f} USDT (+{pct}%)",
        "pay_btn_xrocket": "🚀 xRocket Pay - {amt:.2f} USDT (+{pct}%)",
        "pay_btn_usdt": "🟢 USDT (TON) - {amt:.2f} USDT (0%)",
        "pay_btn_ton": "💎 GRAM (TON) - ~{amt:.2f} GRAM (+7%)",
        "pay_btn_gram": "💎 GRAM (TON) - ~{amt} GRAM (+7%)",
        "method_sbp": "🇷🇺 SBP",
        "method_cbot": "💎 CryptoBot (+{pct}%)",
        "method_xr": "🚀 xRocket Pay (+{pct}%)",
        "method_usdt": "🟢 USDT (TON) · QR",
        "method_ton": "💎 GRAM (TON) · QR",
        "method_gram": "💎 GRAM (TON) · QR",
        "method_default": "Pago",

        "verify_human_title": "🛡 <b>Verificación humana</b>",
        "verify_human_desc": "Pulsa abajo para completar la verificación automática en 2 segundos y recibir tu factura.",
        "verify_human_btn": "🛡 Verificar (auto · 2 seg)",
        "verify_back_methods": "⬅️ Volver a métodos de pago",
        "verify_auto_toast": "🛡 Verificando seguridad...",
        "verify_auto_wait": "🛡 <b>Verificación de seguridad automática...</b>\n\n<blockquote>📦 {title} · {method}</blockquote>\n<i>Espera 2 segundos...</i>",

        "checkout_created": "<b>✅ ¡Pedido <code>#{order_id}</code> creado!</b>",
        "checkout_autocheck_hint": "<i>Se confirmará automáticamente tras pagar (o pulsa «Verificar»).</i>",
        "checkout_pay_sbp": "🇷🇺 Pagar con SBP ({amt} ₽)",
        "checkout_chk_sbp": "🔄 Verificar pago SBP",
        "checkout_pay_cbot": "💎 Pagar con CryptoBot ({amt} USDT)",
        "checkout_chk_cbot": "🔄 Verificar CryptoBot",
        "checkout_pay_xr": "🚀 Pagar con xRocket ({amt} USDT)",
        "checkout_chk_xr": "🔄 Verificar xRocket",
        "checkout_ton_usdt": "🟢 USDT (TON) - {amt} USDT (QR)",
        "checkout_ton_ton": "💎 GRAM (TON) - {amt} GRAM (QR)",
        "checkout_ton_gram": "💎 GRAM (TON) - {amt} GRAM (QR)",
        "btn_switch_pay": "💳 Otro método de pago",
        "btn_cancel_order": "❌ Cancelar pedido",

        "ton_menu_title": "<b>👛 Pago directo en red TON (Pedido <code>#{order_id}</code>)</b>\n\nElige moneda 👇",
        "ton_stale": "❌ Datos expirados, crea un pedido nuevo.",
        "ton_coin_btn": "🪙 {coin} (TON) - {amt} {coin}",
        "ton_qr_caption": (
            "⚡ <b>Pago del pedido <code>#{order_id}</code> · {coin} (TON)</b>\n\n"
            "📸 <b>Escanea este QR con tu wallet:</b> el importe y el MEMO se rellenarán solos.\n\n"
            "💵 <b>IMPORTE EXACTO:</b> <code>{amt}</code> <b>{coin}</b>\n\n"
            "👛 <b>Dirección:</b>\n<code>{wallet}</code>\n\n"
            "💬 <b>MEMO obligatorio:</b>\n<code>{memo}</code>\n\n"
            "⚠️ <i>Deja ~0.1 GRAM extra para comisiones de red TON para que Tonkeeper no reduzca el envío. Se confirmará automáticamente tras confirmarse en la red.</i>"
        ),
        "ton_pay_btn": "⚡ Pagar factura ({coin})",
        "ton_chk_btn": "🔄 Verificar transferencia",
        "ton_details_missing": "❌ Datos no encontrados.",
        "ton_data_missing": "❌ Datos de transferencia no encontrados.",
        "ton_confirmed": "✅ ¡Transferencia confirmada!",
        "ton_pending": "⏳ La transacción aún no aparece en blockchain. Espera 10–20 seg e intenta de nuevo.",
        "ton_manual_sent_alert": "✅ ¡Aviso enviado al administrador!",
        "ton_manual_sent_text": (
            "⏳ <b>¡Solicitud de revisión <code>#{order_id}</code> enviada!</b>\n\n"
            "<blockquote>Un admin verificará <b>{amt} {coin}</b> (MEMO: <code>{memo}</code>) y entregará tu pedido.</blockquote>"
        ),

        "pay_already": "✅ ¡Pedido ya pagado!",
        "pay_sbp_ok": "✅ ¡Pago SBP confirmado!",
        "pay_sbp_wait": "⏳ Pago aún no recibido. Completa el pago e intenta de nuevo.",
        "pay_cbot_off": "⚠️ CryptoBot no configurado.",
        "pay_cbot_missing": "❌ Factura de CryptoBot no encontrada.",
        "pay_cbot_ok": "✅ ¡Pago de CryptoBot confirmado!",
        "pay_cbot_wait": "⏳ La factura aún no está pagada.",
        "pay_xr_ok": "✅ ¡Pago de xRocket confirmado!",
        "pay_xr_wait": "⏳ La factura de xRocket aún no está pagada.",

        "paid_stars_ok": "<b>🎉 ¡Pago recibido! ¡Stars entregadas! ⭐</b>\n\n<blockquote>📦 <b>Producto:</b> {title}\n🎯 <b>Destinatario:</b> <code>{target}</code></blockquote>",
        "paid_stars_manual": "<b>✅ ¡Pago recibido!</b>\n\n<blockquote>📦 <b>Producto:</b> {title}\n⏳ Un administrador entregará tus Stars pronto.</blockquote>",
        "paid_prem_sbp_eta": "⏳ Tu Telegram Premium se activará en un plazo de 24 horas.",
        "paid_prem_crypto_eta": "⏳ El admin activará Telegram Premium (5–20 min en horario 06:00–21:00 MSK; pedidos nocturnos por la mañana).",
        "paid_order_accepted": "<b>✅ ¡Pago recibido! ¡Pedido <code>#{order_id}</code> aceptado!</b>\n\n<blockquote>📦 <b>Producto:</b> {title}\n🎯 <b>Destinatario:</b> <code>{target}</code>\n{eta}</blockquote>",
        "paid_vpn_auto": "<b>🎉 ¡Pago recibido! ¡Tu VPN está listo!</b>\n\n<blockquote>📦 <b>Producto:</b> {title}\n🔑 <b>Clave de acceso (toca para copiar):</b>\n<code>{vpn_key}</code></blockquote>\n\n{guide}",
        "paid_vpn_manual": "<b>✅ ¡Pago recibido! ¡Pedido <code>#{order_id}</code> aceptado!</b>\n\n<blockquote>📦 <b>Producto:</b> {title}\n⏳ Tu clave VPN llegará en 1–5 min — instala la app con esta guía.</blockquote>\n\n{guide}",
        "paid_vpn_choose_os": (
            "<b>🎉 ¡Pago recibido! ¡Tu VPN está listo!</b>\n\n"
            "<blockquote>📦 <b>Producto:</b> {title}\n"
            "📱 <b>Elige tu dispositivo</b> — te enviaré la guía con fotos, el enlace de descarga y tu clave VPN:</blockquote>"
        ),
        "paid_vpn_choose_os_manual": (
            "<b>✅ ¡Pago recibido! ¡Pedido <code>#{order_id}</code> aceptado!</b>\n\n"
            "<blockquote>📦 <b>Producto:</b> {title}\n"
            "⏳ Un admin enviará tu clave en 1–5 min.\n"
            "📱 <b>Elige tu dispositivo</b> — te envío la guía con fotos y el enlace ahora mismo:</blockquote>"
        ),
        "vpn_download_app_btn": "📲 Descargar {app}",
        "vpn_os_key_msg": (
            "🔗 <b>Enlace para {app}:</b>\n{url}\n\n"
            "🔑 <b>Tu clave VPN (toca para copiar):</b>\n<code>{vpn_key}</code>\n\n"
            "<i>Si conectas un segundo dispositivo con otro sistema, elige abajo:</i>"
        ),
        "vpn_os_pending_key_msg": (
            "🔗 <b>Enlace para {app}:</b>\n{url}\n\n"
            "⏳ <b>Tu clave VPN está en camino</b> y llegará aparte en 1–5 min.\n\n"
            "<i>Si conectas un segundo dispositivo con otro sistema, elige abajo:</i>"
        ),
        "paid_esim_eta": "⏳ Un admin enviará tu código QR eSIM en 5–20 min (06:00–21:00 MSK / UTC+3).\n🌅 Pedidos nocturnos se atienden por la mañana. Escanea con Wi-Fi.",
        "paid_yt_eta": "⏳ El enlace de activación se envía en 5–20 min (06:00–21:00 MSK / UTC+3).\n🌅 Pedidos nocturnos se atienden por la mañana (enlace válido 2 horas).",
        "paid_sp_eta": "⏳ El admin activará Spotify en tu cuenta normalmente en 1 hora, máx. 6 horas (08:00–22:00 MSK / UTC+3).\n🌅 Pedidos nocturnos se atienden por la mañana.",
        "paid_sub_eta": "⏳ El admin activará tu suscripción en 5–20 min (06:00–21:00 MSK / UTC+3).\n🌅 Pedidos nocturnos se atienden por la mañana.",
        "paid_other_eta": "⏳ Un admin procesará tu pedido en 5–20 min (06:00–21:00 MSK). Pedidos nocturnos por la mañana.",
        "paid_generic_accepted": "<b>✅ ¡Pago recibido! ¡Pedido <code>#{order_id}</code> aceptado!</b>\n\n<blockquote>📦 <b>Producto:</b> {title}\n{eta}</blockquote>",

        "buyer_order_completed": "🎉 <b>¡Tu pedido <code>#{order_id}</code> ha sido completado!</b>\n\n<blockquote>¡Gracias por comprar en <b>GumStars</b>! ✨</blockquote>",
        "buyer_order_completed_short": "🎉 <b>¡Tu pedido <code>#{order_id}</code> ha sido completado!</b> ¡Gracias por comprar en <b>GumStars</b>! ✨",
        "buyer_sell_paid": (
            "💸 <b>¡Pago en USDT enviado!</b>\n\n"
            "<blockquote>🆔 Solicitud: <code>#{req_id}</code>\n"
            "⭐ Stars vendidas: <b>{stars} ⭐</b>\n"
            "💰 Pago: <b>{usdt} USDT</b>\n"
            "👛 Wallet: <code>{wallet}</code></blockquote>\n\n"
            "¡Gracias por vender Stars en <b>GumStars</b>!"
        ),
        "buyer_sell_paid_sbp": (
            "💸 <b>¡Pago por SBP / Tarjeta enviado!</b>\n\n"
            "<blockquote>🆔 Solicitud: <code>#{req_id}</code>\n"
            "⭐ Stars vendidas: <b>{stars} ⭐</b>\n"
            "💰 Pago: <b>{rub} ₽</b>\n"
            "🏦 Banco: <b>{bank}</b>\n"
            "💳 Tarjeta: <code>{card}</code>\n"
            "📱 Teléfono: <code>{phone}</code></blockquote>\n\n"
            "¡Gracias por vender Stars en <b>GumStars</b>!"
        ),

        "sell_intro": (
            "<b>💸 Vender Telegram Stars</b>\n\n"
            "<blockquote>"
            "• ⏳ <b>Semiautomático (5–20 min)</b>\n"
            "• Tasa: <b>1 ⭐ = {rate_rub:.2f} ₽ (SBP / Tarjeta)</b> o <b>${rate_usdt:.4f} USDT</b>\n"
            "• Rango: <b>{min_s}–{max_s} ⭐</b> · pago en <b>SBP / Tarjeta</b> o <b>USDT (TON)</b>"
            "</blockquote>\n\n"
            "👇 Elige una cantidad o escribe un número:"
        ),
        "sell_bad_int": "❌ Introduce un número entero de Stars (ej: <code>250</code>):",
        "sell_range_err": "❌ Rango permitido: de <b>{min_s}</b> a <b>{max_s} ⭐</b>.",
        "sell_choose_method": (
            "<b>💳 Elige método de cobro por {qty} ⭐</b>\n\n"
            "<blockquote>"
            "🇷🇺 <b>SBP / Tarjeta:</b> <b>{rub} ₽</b>\n"
            "💎 <b>USDT (TON):</b> <b>{usdt} USDT</b>"
            "</blockquote>\n\n"
            "Elige cómo recibir el pago 👇"
        ),
        "sell_method_sbp_btn": "🇷🇺 SBP / Tarjeta ({rub} ₽)",
        "sell_method_usdt_btn": "💎 USDT TON (${usdt})",
        "sell_ask_sbp_bank": (
            "<b>🏦 Indica tu banco para recibir {rub} ₽</b>\n\n"
            "<blockquote>⭐ Entregas: <b>{qty} ⭐</b>\n"
            "💰 Recibes: <b>{rub} ₽</b></blockquote>\n\n"
            "Elige un banco abajo o escribe el nombre manualmente:"
        ),
        "sell_ask_sbp_card": (
            "<b>💳 Indica tu número de tarjeta ({bank})</b>\n\n"
            "<blockquote>Envía 13–19 dígitos o pulsa «Omitir» para cobrar solo por teléfono SBP:</blockquote>"
        ),
        "sell_card_skip_btn": "⏭ Omitir (solo teléfono SBP)",
        "sell_bad_card": "❌ Número de tarjeta inválido (13–19 dígitos) o pulsa «Omitir».",
        "sell_bad_phone": "❌ Introduce un teléfono válido o comparte tu contacto.",
        "sell_ask_wallet": (
            "<b>👛 Indica tu wallet TON para recibir USDT</b>\n\n"
            "<blockquote>⭐ Entregas: <b>{qty} ⭐</b>\n"
            "💰 Recibes: <b>{usdt} USDT (red TON)</b></blockquote>\n\n"
            "Envía tu dirección (empieza por <code>UQ...</code> o <code>EQ...</code>, 48 caracteres):"
        ),
        "sell_bad_wallet": "❌ Formato TON inválido.\nDebe empezar por <code>UQ</code> o <code>EQ</code> (48 caracteres).",
        "sell_share_contact_btn": "📱 Compartir contacto para verificar",
        "sell_share_contact_text": "<b>📱 Teléfono y verificación</b>\n\n<blockquote>Pulsa «📱 Compartir contacto» abajo o escribe tu número de teléfono para SBP.</blockquote>",
        "sell_bad_contact": "❌ ¡Comparte tu contacto o escribe tu número!",
        "sell_invoice_sent": "✅ ¡Datos confirmados! Enviando factura de Stars 👇",
        "sell_invoice_title": "Venta de {qty} Telegram Stars",
        "sell_invoice_desc": "Pago de {usdt} USDT a {wallet}... (#{req_id})",
        "sell_invoice_desc_sbp": "Pago de {rub} ₽ ({bank}) · #{req_id}",
        "sell_stars_received": (
            "<b>✅ ¡Stars recibidas! Solicitud <code>#{req_id}</code> en proceso.</b>\n\n"
            "<blockquote>"
            "⭐ <b>Stars enviadas:</b> <b>{stars} ⭐</b>\n"
            "💰 <b>A recibir:</b> <b>{usdt} USDT</b>\n"
            "👛 <b>Wallet:</b> <code>{wallet}</code>\n"
            "⏳ Espera la transferencia del administrador (5–20 min)."
            "</blockquote>"
        ),
        "sell_stars_received_sbp": (
            "<b>✅ ¡Stars recibidas! Solicitud <code>#{req_id}</code> en proceso.</b>\n\n"
            "<blockquote>"
            "⭐ <b>Stars enviadas:</b> <b>{stars} ⭐</b>\n"
            "💰 <b>A recibir:</b> <b>{rub} ₽</b>\n"
            "🏦 <b>Banco:</b> <b>{bank}</b>\n"
            "💳 <b>Tarjeta:</b> <code>{card}</code>\n"
            "📱 <b>Teléfono:</b> <code>{phone}</code>\n"
            "⏳ Espera la transferencia del administrador (5–20 min)."
            "</blockquote>"
        ),
        "xtr_paid_generic": "✅ Pago de <b>{amt} ⭐</b> recibido (Pedido #{order_id}).",

        "orders_title": "<b>📦 HISTORIAL DE PEDIDOS</b>",
        "orders_my_title": "<b>📦 MIS PEDIDOS</b>",
        "orders_empty": "<i>Aún no tienes pedidos.</i>",
        "orders_cat_empty": "<i>No hay pedidos en esta categoría.</i>",
        "orders_btn_prog": "🔵 En proceso ({n})",
        "orders_btn_comp": "🟢 Completados ({n})",
        "orders_btn_canc": "🔴 Cancelados ({n})",

        "profile_text": (
            "<b>👤 PERFIL PERSONAL</b>\n\n"
            "<blockquote>"
            "▸ <b>Nombre:</b> {name}\n"
            "▸ <b>ID:</b> <code>{uid}</code>\n"
            "▸ <b>Idioma:</b> {lang_label}\n"
            "▸ <b>Saldo Stars:</b> <b>{balance}</b> ⭐\n"
            "▸ <b>Pedidos totales:</b> <b>{total}</b> (activos: <b>{active}</b>)\n"
            "▸ <b>Total gastado:</b> <b>{spent:.2f}</b>"
            "</blockquote>"
        ),

        "reviews_text": "<b>💬 Opiniones y pedidos completados</b>\n\n<blockquote>Todos los pedidos completados y opiniones se publican en nuestro canal.</blockquote>",
        "ref_section_text": (
            "<b>👥 SISTEMA DE REFERIDOS</b>\n\n"
            "Invita amigos y gana <b>+{bonus} ⭐</b> por cada uno (compra desde {min_amt} ₽ / ~$3.5).\n\n"
            "<blockquote>🔗 <b>Enlace:</b> <code>{ref_link}</code>\n"
            "👥 <b>Invitados:</b> <b>{count}</b>\n"
            "⭐ <b>Saldo:</b> <b>{balance}</b></blockquote>"
        ),
        "ref_cb_text": (
            "<b>👥 SISTEMA DE REFERIDOS</b>\n\n"
            "<blockquote>🔗 <b>Enlace:</b> <code>{ref_link}</code>\n"
            "👥 <b>Invitados:</b> <b>{count}</b>\n"
            "⭐ <b>Saldo:</b> <b>{balance}</b></blockquote>"
        ),
        "ref_btn_top": "🏆 Ranking",
        "ref_btn_list": "📋 Mis referidos",
        "ref_btn_withdraw": "📤 Retirar Stars",
        "ref_top_title": "<b>🏆 RANKING DE REFERIDOS</b>\n",
        "ref_top_empty": "<i>Nadie ha invitado amigos aún.</i>",
        "ref_top_you": " (Tú)",
        "ref_top_cnt": "{cnt} inv.",
        "ref_list_title": "<b>📋 TUS REFERIDOS ({n})</b>\n",
        "ref_list_wait": "⏳ Esperando compra",
        "ref_list_empty": "<i>Lista vacía.</i>",
        "withdraw_text": "<b>📤 RETIRAR STARS BONO</b>\n\n<blockquote>Saldo: <b>{bal} ⭐</b> | Mínimo: <b>{min_w} ⭐</b></blockquote>\n\nEscribe la cantidad:",
        "withdraw_bad_int": "❌ Introduce un número entero.",
        "withdraw_range": "❌ Disponible entre {min_w} y {bal} ⭐.",
        "withdraw_ok": "✅ ¡Solicitud de retiro de <b>{amt} ⭐</b> enviada al administrador!",

        "support_text": (
            "<b>🛟 Soporte y documentos GumStars</b>\n\n"
            "<blockquote>Describe tu problema o número de pedido aquí - tu mensaje llegará al administrador.\n\n"
            "👤 <b>Telegram:</b> @bull9bull\n"
            "📢 <b>Canal:</b> @GumStars\n"
            "💬 <b>Chat:</b> @GumsChat\n"
            "📧 <b>Email:</b> <code>gumsupport@gmail.com</code></blockquote>"
        ),
        "contacts_text": (
            "<b>⚙️ Contacto y documentos GumStars</b>\n\n"
            "<blockquote>👤 <b>Telegram:</b> @bull9bull\n"
            "📢 <b>Canal:</b> @GumStars\n"
            "💬 <b>Chat:</b> @GumsChat\n"
            "📧 <b>Email:</b> <code>gumsupport@gmail.com</code></blockquote>"
        ),
        "docs_title": "📑 <b>Términos, privacidad y reembolsos - GumStars</b>",
        "support_sent": "✅ ¡Mensaje enviado a soporte!",

        "api_open_from_bot": "Abre la tienda desde /start en el bot de Telegram",
        "api_open_verify_from_bot": "Abre la verificación desde el bot de Telegram",
        "api_captcha_fail": "Completa la verificación automática de seguridad",
        "api_verify_fail": "Verificación incompleta, inténtalo de nuevo",
        "api_prod_not_found": "Producto no encontrado",
        "api_sell_range": "De {min_s} a {max_s} Stars",
        "api_sell_bad_wallet": "Dirección TON inválida (48 caracteres, EQ/UQ...)",
        "api_sell_bad_sbp_bank": "Indica el nombre del banco",
        "api_sell_bad_sbp_card": "Número de tarjeta inválido (13–19 dígitos)",
        "api_sell_bad_sbp_details": "Indica un teléfono válido para SBP y/o número de tarjeta",
        "api_no_draft": "Falta el ID de borrador",
        "buyer_msg_caption": "💬 <b>Mensaje de GumStars:</b>\n\n{body}",
        "buyer_delivery_caption": "📦 <b>Entrega de GumStars</b>",
        "buyer_vpn_key_msg": "🔑 <b>Tu clave VPN (toca para copiar):</b>\n<code>{vpn_key}</code>\n\n{guide}",
        "buyer_order_vpn_key_msg": "📦 <b>Entrega del pedido <code>#{order_id}</code>:</b>\n\n🔑 <b>Clave VPN (toca para copiar):</b>\n<code>{vpn_key}</code>\n\n{guide}",
        "buyer_order_msg": "📦 <b>Mensaje sobre el pedido <code>#{order_id}</code>:</b>\n\n{body}",
    },

    "uk": {
        "btn_back_menu": "🏠 Головне меню",
        "btn_back_menu_short": "🏠 В меню",
        "btn_back": "🔙 Назад",
        "btn_back_arrow": "« Назад",
        "btn_cancel": "❌ Скасувати",
        "btn_lang": "🌐 Мова / Language",
        "btn_my_orders": "📦 Мої замовлення",
        "btn_ref_sys": "👥 Реферальна система",
        "btn_oferta": "📄 Угода користувача",
        "btn_privacy": "🔒 Політика конфіденційності",
        "btn_refund": "↩️ Політика повернення",
        "btn_docs": "📄 Документи сервісу",
        "btn_contacts": "📬 Контакти підтримки",
        "btn_support_dm": "💬 Написати в ПП (@bull9bull)",
        "btn_reviews_channel": "⭐ Канал з відгуками",
        "btn_subscribe_channel": "📢 Перейти в канал",
        "btn_check_sub": "✅ Перевірити підписку",
        "btn_webapp_vpn": "🛡 Відкрити Mini App · VPN",
        "btn_webapp_esim": "🌍 Відкрити Mini App · eSIM",
        "btn_webapp_subs": "🎬 Відкрити Mini App · Підписки",
        "btn_webapp_sell": "💸 Відкрити Mini App · Викуп ⭐",
        "placeholder_menu": "Оберіть розділ 👇",
        "friend_default": "друже",
        "client_default": "Клієнт",

        "lang_choose_title": (
            "🌐 <b>Оберіть мову / Choose your language</b>\n\n"
            "<blockquote>Під обрану мову автоматично перемкнуться тексти, кнопки та обкладинки бота.</blockquote>"
        ),
        "lang_updated_alert": "✅ Мову змінено на Українську",

        "sub_gate_text": (
            "📢 <b>Підпишіться на наш канал, щоб користуватися ботом</b>\n\n"
            "<blockquote>1. Натисніть «📢 Перейти в канал» та підпишіться.\n"
            "2. Поверніться сюди й натисніть «✅ Перевірити підписку».</blockquote>"
        ),
        "sub_not_found_alert": "⚠️ Ви ще не підписалися на канал! Підпишіться та натисніть «Перевірити підписку».",
        "sub_confirmed_alert": "✅ Підписку підтверджено! Ласкаво просимо до GumStars!",

        "menu_header": (
            "✨ <b>Ласкаво просимо до GumStars, {user_name}!</b>\n"
            "Магазин Telegram Stars, Premium, VPN, eSIM та цифрових підписок.\n\n"
        ),
        "menu_info_ref": (
            "<blockquote>"
            "⭐ <b>Ваш баланс:</b> <b>{balance}</b> зірок\n"
            "🎁 <b>Бонус +{bonus} ⭐</b> за першу покупку друга від {min_amt} ₽\n"
            "🔗 <b>Реф-посилання:</b> <code>{ref_link}</code>"
            "</blockquote>\n\n"
        ),
        "menu_info_plain": (
            "<blockquote>"
            "⭐ <b>Ваш баланс:</b> <b>{balance}</b> зірок\n"
            "💳 <b>Способи оплати:</b> {methods}"
            "</blockquote>\n\n"
        ),
        "menu_footer": "Відкрийте зручний Mini App або оберіть розділ у меню нижче 👇",
        "payment_sbp": "СБП / Карти РФ",

        "new_ref_notify": "🎉 За вашим посиланням зареєструвався новий користувач: <b>{user_name}</b>!",
        "ref_bonus_notify": (
            "🎉 <b>Реферальний бонус!</b>\n\n"
            "<blockquote>Ваш запрошений друг зробив покупку на суму від {min_amt} ₽!\n"
            "Вам нараховано <b>+{bonus} ⭐</b> на баланс.</blockquote>"
        ),

        "order_cancelled_alert": "❌ Замовлення скасовано!",
        "order_cancelled_msg": "❌ <b>Замовлення скасовано</b>\n\n<blockquote>Оберіть інший товар у меню.</blockquote>",

        "stars_section_text": (
            "<b>⭐ Telegram Stars & Premium</b>\n\n"
            "<blockquote>⭐ Stars - <b>Автовидача (1–3 хв)</b>\n"
            "💎 Premium - <b>Напівавтомат (СБП до 24 год, крипта 5–20 хв)</b></blockquote>\n\n"
            "Оберіть категорію 👇"
        ),
        "stars_menu_edit": "<b>⭐ Магазин Telegram Stars & Premium</b>\n\nОберіть категорію 👇",
        "btn_buy_stars": "⭐ Купити Telegram Stars",
        "btn_buy_premium": "💎 Купити Telegram Premium",
        "ask_recipient": "<b>👤 Кому надсилаємо замовлення?</b>",
        "btn_rec_self": "👤 Собі",
        "btn_rec_friend": "🎁 Другу (за @username)",
        "ask_friend_username": "<b>✏️ Надішліть @username отримувача</b> (наприклад: <code>@durov</code>):",
        "invalid_username": "⚠️ Введіть коректний @username (латиниця, від 4 символів):",
        "stars_pack_title": "<b>⭐ Оберіть пакет Telegram Stars</b>",
        "stars_pack_btn": "⭐ {qty} зірок",
        "prem_pack_title": (
            "<b>💎 Оберіть термін Telegram Premium</b>\n\n"
            "<blockquote>⏳ <b>Напівавтомат:</b> криптою 5–20 хв (06:00–21:00 МСК), нічні замовлення вранці; при оплаті СБП - до 24 годин.</blockquote>"
        ),
        "prem_pack_btn": "💎 {months} міс.",

        "vpn_section_text": (
            "<b>🛡 VPN · Нідерланди (Амстердам)</b>\n\n"
            "<blockquote>⚡ <b>Автомат (1–5 хв)</b> · До 2 пристроїв · iOS (V2Box) · Android / Windows (Hiddify)</blockquote>\n\n"
            "Оберіть термін 👇"
        ),
        "vpn_1m": "🛡 1 міс",
        "vpn_3m": "🛡 3 міс",
        "vpn_6m": "🛡 6 міс",

        "esim_section_text": (
            "<b>🌍 eSIM</b>\n\n"
            "<blockquote>⏳ <b>Напівавтомат: 5–20 хв</b> (06:00–21:00 МСК, нічні замовлення вранці) · Global (199 країн) - лише крипта\n"
            "📱 Перевірте підтримку eSIM перед замовленням (<code>*#06#</code> → має бути <b>EID</b>)</blockquote>\n\n"
            "Оберіть напрямок 👇"
        ),
        "esim_crypto_suffix": " (лише крипта)",
        "esim_country_not_found": "❌ Країну не знайдено",
        "esim_all_countries": "🔙 Усі країни eSIM",
        "esim_note_crypto": "⚠️ <b>Лише крипта</b> (CryptoBot / xRocket / USDT / GRAM).",
        "esim_note_all": "💳 Доступна оплата СБП та криптовалютою.",
        "esim_country_plans": "{name} - тарифи eSIM",
        "esim_choose_plan": "Оберіть пакет 👇",

        "subs_section_text": (
            "<b>🎬 Підписки (1 місяць)</b>\n\n"
            "<blockquote>⏳ <b>Напівавтомат:</b>\n"
            "• YouTube і Netflix — 5–20 хв (06:00–21:00 МСК)\n"
            "• Spotify — зазвичай ~1 год, макс. 6 год (08:00–22:00 МСК)\n"
            "🌅 Нічні замовлення виконуються вранці. Детальні умови — у картці кожного сервісу.</blockquote>\n\n"
            "Оберіть сервіс 👇"
        ),
        "sub_yt_btn": "▶️ YouTube",
        "sub_sp_btn": "🎧 Spotify",
        "sub_nf_btn": "🍿 Netflix",
        "sub_eta_label": "⏳ Оформлення: {eta}",
        "sub_short_input": "⚠️ Надто коротке значення. Спробуйте ще раз:",
        "sub_expired": "❌ Замовлення застаріло, оберіть товар заново.",
        "prod_not_found": "❌ Товар не знайдено",
        "wait_short": "⏳ Зачекайте...",

        "err_sbp_min": "СБП доступний лише для замовлень від {min_sbp} ₽",
        "err_sbp_off": "Шлюз СБП тимчасово недоступний",
        "err_invoice_fail": "Не вдалося створити рахунок для обраного способу оплати",
        "err_invoice_generic": "Не вдалося створити рахунок",
        "err_bad_choice": "❌ Некоректний вибір",
        "err_choice_expired": "❌ Вибір застарів, оберіть товар заново.",
        "err_choice_expired_menu": "❌ Вибір застарів, відкрийте товар з меню.",
        "err_order_not_found": "❌ Замовлення не знайдено, оберіть товар заново.",
        "err_draft_expired": "Запит на перевірку застарів. Оберіть товар у боті заново.",
        "err_checkout_inflight": "Рахунок вже формується...",

        "pick_pay_title": "<b>💳 Оберіть спосіб оплати</b>",
        "lbl_product": "📦 <b>Товар:</b>",
        "lbl_recipient": "👤 <b>Отримувач:</b>",
        "lbl_details": "📝 <b>Дані:</b>",
        "gateways_unavailable": "<i>Платіжні шлюзи тимчасово недоступні.</i>",
        "pay_btn_sbp": "🇷🇺 СБП - {amt} ₽ (+{pct}%)",
        "pay_btn_cbot": "💎 CryptoBot - {amt:.2f} USDT (+{pct}%)",
        "pay_btn_xrocket": "🚀 xRocket Pay - {amt:.2f} USDT (+{pct}%)",
        "pay_btn_usdt": "🟢 USDT (TON) - {amt:.2f} USDT (0%)",
        "pay_btn_ton": "💎 GRAM (TON) - ~{amt:.2f} GRAM (+7%)",
        "pay_btn_gram": "💎 GRAM (TON) - ~{amt} GRAM (+7%)",
        "method_sbp": "🇷🇺 СБП",
        "method_cbot": "💎 CryptoBot (+{pct}%)",
        "method_xr": "🚀 xRocket Pay (+{pct}%)",
        "method_usdt": "🟢 USDT (TON) · QR",
        "method_ton": "💎 GRAM (TON) · QR",
        "method_gram": "💎 GRAM (TON) · QR",
        "method_default": "Оплата",

        "verify_human_title": "🛡 <b>Перевірка на людину</b>",
        "verify_human_desc": "Натисніть кнопку нижче - відкриється міні-вікно, яке автоматично перевірить вас за 2 секунди і надішле рахунок.",
        "verify_human_btn": "🛡 Пройти перевірку (авто · 2 сек)",
        "verify_back_methods": "⬅️ Назад до способів оплати",
        "verify_auto_toast": "🛡 Виконується авто-перевірка...",
        "verify_auto_wait": "🛡 <b>Автоматична перевірка безпеки...</b>\n\n<blockquote>📦 {title} · {method}</blockquote>\n<i>Зачекайте 2 секунди...</i>",

        "checkout_created": "<b>✅ Замовлення <code>#{order_id}</code> сформовано!</b>",
        "checkout_autocheck_hint": "<i>Після оплати спрацює авто-підтвердження (або натисніть «Перевірити»).</i>",
        "checkout_pay_sbp": "🇷🇺 Сплатити СБП ({amt} ₽)",
        "checkout_chk_sbp": "🔄 Перевірити оплату СБП",
        "checkout_pay_cbot": "💎 Сплатити через CryptoBot ({amt} USDT)",
        "checkout_chk_cbot": "🔄 Перевірити CryptoBot",
        "checkout_pay_xr": "🚀 Сплатити через xRocket ({amt} USDT)",
        "checkout_chk_xr": "🔄 Перевірити xRocket",
        "checkout_ton_usdt": "🟢 USDT (TON) - {amt} USDT (QR)",
        "checkout_ton_ton": "💎 GRAM (TON) - {amt} GRAM (QR)",
        "checkout_ton_gram": "💎 GRAM (TON) - {amt} GRAM (QR)",
        "btn_switch_pay": "💳 Інший спосіб оплати",
        "btn_cancel_order": "❌ Скасувати замовлення",

        "ton_menu_title": "<b>👛 Пряма оплата в мережі TON (Замовлення <code>#{order_id}</code>)</b>\n\nОберіть монету 👇",
        "ton_stale": "❌ Реквізити застаріли, створіть замовлення заново.",
        "ton_coin_btn": "🪙 {coin} (TON) - {amt} {coin}",
        "ton_qr_caption": (
            "⚡ <b>Оплата замовлення <code>#{order_id}</code> · {coin} (TON)</b>\n\n"
            "📸 <b>Відскануйте індивідуальний QR-код гаманцем:</b> сума та коментар підставляться самі.\n\n"
            "💵 <b>ТОЧНА СУМА:</b> <code>{amt}</code> <b>{coin}</b>\n\n"
            "👛 <b>На гаманець:</b>\n<code>{wallet}</code>\n\n"
            "💬 <b>ОБОВ'ЯЗКОВО вкажіть коментар (MEMO):</b>\n<code>{memo}</code>\n\n"
            "⚠️ <i>Тримайте на гаманці невеликий запас ~0.1 GRAM на комісію мережі TON (інакше Tonkeeper може зменшити суму переказу). Після транзакції спрацює авто-підтвердження.</i>"
        ),
        "ton_pay_btn": "⚡ Сплатити рахунок ({coin})",
        "ton_chk_btn": "🔄 Перевірити переказ",
        "ton_details_missing": "❌ Реквізити не знайдено.",
        "ton_data_missing": "❌ Дані переказу не знайдено.",
        "ton_confirmed": "✅ Переказ підтверджено!",
        "ton_pending": "⏳ Транзакція ще не дійшла до блокчейну. Зачекайте 10–20 сек і натисніть знову.",
        "ton_manual_sent_alert": "✅ Сповіщення надіслано адміністратору!",
        "ton_manual_sent_text": (
            "⏳ <b>Заявку на перевірку переказу <code>#{order_id}</code> надіслано!</b>\n\n"
            "<blockquote>Адміністратор перевірить надходження <b>{amt} {coin}</b> (MEMO: <code>{memo}</code>) та видасть замовлення.</blockquote>"
        ),

        "pay_already": "✅ Замовлення вже оплачено!",
        "pay_sbp_ok": "✅ Оплату СБП підтверджено!",
        "pay_sbp_wait": "⏳ Оплата ще не надійшла. Завершіть платіж і спробуйте знову.",
        "pay_cbot_off": "⚠️ CryptoBot не налаштований.",
        "pay_cbot_missing": "❌ Рахунок CryptoBot не знайдено.",
        "pay_cbot_ok": "✅ Оплату CryptoBot підтверджено!",
        "pay_cbot_wait": "⏳ Рахунок ще не оплачено.",
        "pay_xr_ok": "✅ Оплату xRocket підтверджено!",
        "pay_xr_wait": "⏳ Рахунок xRocket ще не оплачено.",

        "paid_stars_ok": "<b>🎉 Оплату отримано! Зірки доставлено! ⭐</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n🎯 <b>Отримувач:</b> <code>{target}</code></blockquote>",
        "paid_stars_manual": "<b>✅ Оплату отримано!</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n⏳ Зірки будуть доставлені адміністратором найближчим часом.</blockquote>",
        "paid_prem_sbp_eta": "⏳ Протягом 24 годин вам надішлють та активують Telegram Premium.",
        "paid_prem_crypto_eta": "⏳ Адміністратор активує Telegram Premium за 5–20 хв (06:00–21:00 МСК; при оплаті СБП - до 24 годин). Нічні замовлення виконуються вранці.",
        "paid_order_accepted": "<b>✅ Оплату отримано! Замовлення <code>#{order_id}</code> прийнято!</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n🎯 <b>Отримувач:</b> <code>{target}</code>\n{eta}</blockquote>",
        "paid_vpn_auto": "<b>🎉 Оплату отримано! Ваш VPN готовий!</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n🔑 <b>Ключ доступу (натисніть, щоб скопіювати):</b>\n<code>{vpn_key}</code></blockquote>\n\n{guide}",
        "paid_vpn_manual": "<b>✅ Оплату отримано! Замовлення <code>#{order_id}</code> прийнято!</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n⏳ Ключ VPN буде надіслано за 1–5 хв — поки встановіть додаток за інструкцією нижче.</blockquote>\n\n{guide}",
        "paid_vpn_choose_os": (
            "<b>🎉 Оплату отримано! Ваш VPN готовий!</b>\n\n"
            "<blockquote>📦 <b>Товар:</b> {title}\n"
            "📱 <b>Оберіть ваш пристрій</b> — надішлю фотоінструкцію, посилання на завантаження та ваш VPN-ключ:</blockquote>"
        ),
        "paid_vpn_choose_os_manual": (
            "<b>✅ Оплату отримано! Замовлення <code>#{order_id}</code> прийнято!</b>\n\n"
            "<blockquote>📦 <b>Товар:</b> {title}\n"
            "⏳ Ключ надішле адміністратор за 1–5 хв.\n"
            "📱 <b>Оберіть ваш пристрій</b> — надішлю фотоінструкцію та посилання на додаток:</blockquote>"
        ),
        "vpn_download_app_btn": "📲 Завантажити {app}",
        "vpn_os_key_msg": (
            "🔗 <b>Посилання на {app}:</b>\n{url}\n\n"
            "🔑 <b>Ваш VPN-ключ (натисніть, щоб скопіювати):</b>\n<code>{vpn_key}</code>\n\n"
            "<i>Якщо підключаєте другий пристрій з іншою ОС — натисніть кнопку нижче:</i>"
        ),
        "vpn_os_pending_key_msg": (
            "🔗 <b>Посилання на {app}:</b>\n{url}\n\n"
            "⏳ <b>Ваш VPN-ключ уже готується</b> і прийде окремим повідомленням за 1–5 хв.\n\n"
            "<i>Якщо підключаєте другий пристрій з іншою ОС — натисніть кнопку нижче:</i>"
        ),
        "paid_esim_eta": "⏳ Адміністратор надішле вам QR-код eSIM за 5–20 хв (06:00–21:00 МСК).\n🌅 Нічні замовлення виконуються вранці. Скануйте QR по Wi-Fi.",
        "paid_yt_eta": "⏳ Посилання активації надішлемо за 5–20 хв (06:00–21:00 МСК).\n🌅 Нічні замовлення оформлюються вранці (посилання діє 2 години після видачі).",
        "paid_sp_eta": "⏳ Активуємо Spotify на ваш акаунт зазвичай за 1 годину, максимум до 6 годин (08:00–22:00 МСК).\n🌅 Нічні замовлення виконуються вранці.",
        "paid_sub_eta": "⏳ Адміністратор активує підписку за 5–20 хв (06:00–21:00 МСК).\n🌅 Нічні замовлення виконуються вранці.",
        "paid_other_eta": "⏳ Адміністратор обробить ваше замовлення за 5–20 хв (06:00–21:00 МСК). Нічні замовлення виконуються вранці.",
        "paid_generic_accepted": "<b>✅ Оплату отримано! Замовлення <code>#{order_id}</code> прийнято!</b>\n\n<blockquote>📦 <b>Товар:</b> {title}\n{eta}</blockquote>",

        "buyer_order_completed": "🎉 <b>Ваше замовлення <code>#{order_id}</code> виконано!</b>\n\n<blockquote>Дякуємо за покупку в <b>GumStars</b>! ✨</blockquote>",
        "buyer_order_completed_short": "🎉 <b>Ваше замовлення <code>#{order_id}</code> виконано!</b> Дякуємо за покупку в <b>GumStars</b>! ✨",
        "buyer_sell_paid": (
            "💸 <b>Виплату USDT надіслано!</b>\n\n"
            "<blockquote>🆔 Заявка: <code>#{req_id}</code>\n"
            "⭐ Зірок продано: <b>{stars} ⭐</b>\n"
            "💰 Сума виплати: <b>{usdt} USDT</b>\n"
            "👛 Гаманець: <code>{wallet}</code></blockquote>\n\n"
            "Дякуємо за продаж зірок у <b>GumStars</b>!"
        ),
        "buyer_sell_paid_sbp": (
            "💸 <b>Виплату на банк / СБП надіслано!</b>\n\n"
            "<blockquote>🆔 Заявка: <code>#{req_id}</code>\n"
            "⭐ Зірок продано: <b>{stars} ⭐</b>\n"
            "💰 Сума виплати: <b>{rub} ₽</b>\n"
            "🏦 Банк: <b>{bank}</b>\n"
            "💳 Картка: <code>{card}</code>\n"
            "📱 Телефон: <code>{phone}</code></blockquote>\n\n"
            "Дякуємо за продаж зірок у <b>GumStars</b>!"
        ),

        "sell_intro": (
            "<b>💸 Продаж Telegram Stars</b>\n\n"
            "<blockquote>"
            "• ⏳ <b>Напівавтомат (5–20 хв)</b>\n"
            "• Курс: <b>1 ⭐ = {rate_rub:.2f} ₽ (СБП / картка)</b> або <b>${rate_usdt:.4f} USDT</b>\n"
            "• Заявка: <b>{min_s}–{max_s} ⭐</b> · виплата на <b>банк (СБП / картка)</b> або <b>USDT (TON)</b>"
            "</blockquote>\n\n"
            "👇 Оберіть кількість зірок або напишіть число:"
        ),
        "sell_bad_int": "❌ Введіть ціле число зірок (наприклад: <code>250</code>):",
        "sell_range_err": "❌ Допустимий діапазон: від <b>{min_s}</b> до <b>{max_s} ⭐</b>.",
        "sell_choose_method": (
            "<b>💳 Куди виплатити за {qty} ⭐?</b>\n\n"
            "<blockquote>"
            "🇷🇺 <b>СБП / Картка банку:</b> <b>{rub} ₽</b>\n"
            "💎 <b>USDT (TON):</b> <b>{usdt} USDT</b>"
            "</blockquote>\n\n"
            "Оберіть спосіб виплати 👇"
        ),
        "sell_method_sbp_btn": "🇷🇺 СБП / Картка ({rub} ₽)",
        "sell_method_usdt_btn": "💎 USDT TON (${usdt})",
        "sell_ask_sbp_bank": (
            "<b>🏦 Вкажіть ваш банк для виплати {rub} ₽</b>\n\n"
            "<blockquote>⭐ Віддаєте: <b>{qty} ⭐</b>\n"
            "💰 Отримаєте: <b>{rub} ₽</b></blockquote>\n\n"
            "Оберіть банк кнопкою нижче або напишіть назву вручну:"
        ),
        "sell_ask_sbp_card": (
            "<b>💳 Вкажіть номер картки ({bank})</b>\n\n"
            "<blockquote>Надішліть 13–19 цифр номера картки або натисніть «Пропустити», якщо переказ лише за телефоном (СБП):</blockquote>"
        ),
        "sell_card_skip_btn": "⏭ Пропустити (лише СБП телефон)",
        "sell_bad_card": "❌ Введіть коректний номер картки (13–19 цифр) або натисніть «Пропустити».",
        "sell_bad_phone": "❌ Введіть коректний номер телефону або поділіться контактом.",
        "sell_ask_wallet": (
            "<b>👛 Вкажіть ваш TON-гаманець для отримання USDT</b>\n\n"
            "<blockquote>⭐ Віддаєте: <b>{qty} ⭐</b>\n"
            "💰 Отримаєте: <b>{usdt} USDT (мережа TON)</b></blockquote>\n\n"
            "Надішліть адресу гаманця (починається на <code>UQ...</code> або <code>EQ...</code>, 48 символів):"
        ),
        "sell_bad_wallet": "❌ Невірний формат адреси TON.\nАдреса має починатися з <code>UQ</code> або <code>EQ</code> (48 символів).",
        "sell_share_contact_btn": "📱 Поділитися контактом для перевірки",
        "sell_share_contact_text": "<b>📱 Телефон і перевірка безпеки</b>\n\n<blockquote>Натисніть «📱 Поділитися контактом» нижче або напишіть номер телефону для СБП.</blockquote>",
        "sell_bad_contact": "❌ Потрібно поділитися контактом або ввести номер телефону!",
        "sell_invoice_sent": "✅ Реквізити підтверджено! Надсилаю рахунок для списання зірок 👇",
        "sell_invoice_title": "Продаж {qty} Telegram Stars",
        "sell_invoice_desc": "Виплата {usdt} USDT на гаманець {wallet}... (Заявка #{req_id})",
        "sell_invoice_desc_sbp": "Виплата {rub} ₽ ({bank}) · Заявка #{req_id}",
        "sell_stars_received": (
            "<b>✅ Зірки отримано! Заявку <code>#{req_id}</code> прийнято в роботу.</b>\n\n"
            "<blockquote>"
            "⭐ <b>Надіслано зірок:</b> <b>{stars} ⭐</b>\n"
            "💰 <b>До виплати:</b> <b>{usdt} USDT</b>\n"
            "👛 <b>Гаманець:</b> <code>{wallet}</code>\n"
            "⏳ Очікуйте переказ від адміністратора (зазвичай 5–20 хв)."
            "</blockquote>"
        ),
        "sell_stars_received_sbp": (
            "<b>✅ Зірки отримано! Заявку <code>#{req_id}</code> прийнято в роботу.</b>\n\n"
            "<blockquote>"
            "⭐ <b>Надіслано зірок:</b> <b>{stars} ⭐</b>\n"
            "💰 <b>До виплати:</b> <b>{rub} ₽</b>\n"
            "🏦 <b>Банк:</b> <b>{bank}</b>\n"
            "💳 <b>Картка:</b> <code>{card}</code>\n"
            "📱 <b>Телефон (СБП):</b> <code>{phone}</code>\n"
            "⏳ Очікуйте переказ від адміністратора (зазвичай 5–20 хв)."
            "</blockquote>"
        ),
        "xtr_paid_generic": "✅ Оплату <b>{amt} ⭐</b> отримано (Замовлення #{order_id}).",

        "orders_title": "<b>📦 ІСТОРІЯ ЗАМОВЛЕНЬ</b>",
        "orders_my_title": "<b>📦 МОЇ ЗАМОВЛЕННЯ</b>",
        "orders_empty": "<i>У вас поки немає оформлених замовлень.</i>",
        "orders_cat_empty": "<i>Замовлень у цій категорії немає.</i>",
        "orders_btn_prog": "🔵 В процесі ({n})",
        "orders_btn_comp": "🟢 Виконані ({n})",
        "orders_btn_canc": "🔴 Скасовані ({n})",

        "profile_text": (
            "<b>👤 ОСОБИСТИЙ КАБІНЕТ</b>\n\n"
            "<blockquote>"
            "▸ <b>Ім'я:</b> {name}\n"
            "▸ <b>ID:</b> <code>{uid}</code>\n"
            "▸ <b>Мова:</b> {lang_label}\n"
            "▸ <b>Баланс зірок:</b> <b>{balance}</b> ⭐\n"
            "▸ <b>Всього замовлень:</b> <b>{total}</b> (активних: <b>{active}</b>)\n"
            "▸ <b>Сума покупок:</b> <b>{spent:.2f}</b>"
            "</blockquote>"
        ),

        "reviews_text": "<b>💬 Відгуки та виконані замовлення</b>\n\n<blockquote>Усі виконані замовлення та відгуки покупців публікуються в нашому каналі.</blockquote>",
        "ref_section_text": (
            "<b>👥 РЕФЕРАЛЬНА СИСТЕМА</b>\n\n"
            "Запрошуй друзів і отримуй <b>+{bonus} ⭐</b> за кожного друга (покупка від {min_amt} ₽).\n\n"
            "<blockquote>🔗 <b>Посилання:</b> <code>{ref_link}</code>\n"
            "👥 <b>Запрошено:</b> <b>{count}</b>\n"
            "⭐ <b>Баланс:</b> <b>{balance}</b></blockquote>"
        ),
        "ref_cb_text": (
            "<b>👥 РЕФЕРАЛЬНА СИСТЕМА</b>\n\n"
            "<blockquote>🔗 <b>Посилання:</b> <code>{ref_link}</code>\n"
            "👥 <b>Запрошено:</b> <b>{count}</b>\n"
            "⭐ <b>Баланс:</b> <b>{balance}</b></blockquote>"
        ),
        "ref_btn_top": "🏆 Лідерборд",
        "ref_btn_list": "📋 Мої реферали",
        "ref_btn_withdraw": "📤 Вивести зірки",
        "ref_top_title": "<b>🏆 ЛІДЕРБОРД РЕФЕРАЛІВ</b>\n",
        "ref_top_empty": "<i>Поки ніхто не запросив друзів.</i>",
        "ref_top_you": " (Ви)",
        "ref_top_cnt": "{cnt} осіб",
        "ref_list_title": "<b>📋 ВАШІ РЕФЕРАЛИ ({n})</b>\n",
        "ref_list_wait": "⏳ Чекаємо покупку",
        "ref_list_empty": "<i>Список порожній.</i>",
        "withdraw_text": "<b>📤 ВИВІД БОНУСНИХ ЗІРОК</b>\n\n<blockquote>Баланс: <b>{bal} ⭐</b> | Мінімум: <b>{min_w} ⭐</b></blockquote>\n\nНапишіть число:",
        "withdraw_bad_int": "❌ Введіть ціле число.",
        "withdraw_range": "❌ Доступно від {min_w} до {bal} ⭐.",
        "withdraw_ok": "✅ Заявку на вивід <b>{amt} ⭐</b> надіслано адміністратору!",

        "support_text": (
            "<b>🛟 Підтримка та документи GumStars</b>\n\n"
            "<blockquote>Опишіть вашу проблему або номер замовлення прямо в цей чат - повідомлення потрапить адміністратору.\n\n"
            "👤 <b>Telegram:</b> @bull9bull\n"
            "📢 <b>Канал:</b> @GumStars\n"
            "💬 <b>Чат:</b> @GumsChat\n"
            "📧 <b>Email:</b> <code>gumsupport@gmail.com</code></blockquote>"
        ),
        "contacts_text": (
            "<b>⚙️ Контакти та документи GumStars</b>\n\n"
            "<blockquote>👤 <b>Telegram:</b> @bull9bull\n"
            "📢 <b>Канал:</b> @GumStars\n"
            "💬 <b>Чат:</b> @GumsChat\n"
            "📧 <b>Email:</b> <code>gumsupport@gmail.com</code></blockquote>"
        ),
        "docs_title": "📑 <b>Угода, конфіденційність та повернення GumStars</b>",
        "support_sent": "✅ Повідомлення надіслано в підтримку!",

        "api_open_from_bot": "Відкрийте вітрину через /start у Telegram-боті",
        "api_open_verify_from_bot": "Відкрийте перевірку з Telegram-бота",
        "api_captcha_fail": "Пройдіть автоматичну перевірку безпеки",
        "api_verify_fail": "Перевірку не завершено, спробуйте знову",
        "api_prod_not_found": "Товар не знайдено",
        "api_sell_range": "Від {min_s} до {max_s} зірок",
        "api_sell_bad_wallet": "Невірна TON-адреса (48 символів, EQ/UQ...)",
        "api_sell_bad_sbp_bank": "Вкажіть назву банку для виплати",
        "api_sell_bad_sbp_card": "Невірний номер картки (потрібно 13–19 цифр)",
        "api_sell_bad_sbp_details": "Вкажіть коректний номер телефону для СБП та/або картки",
        "api_no_draft": "Не вказано ID чернетки",
        "buyer_msg_caption": "💬 <b>Повідомлення від GumStars:</b>\n\n{body}",
        "buyer_delivery_caption": "📦 <b>Видача від GumStars</b>",
        "buyer_vpn_key_msg": "🔑 <b>Ваш ключ доступу VPN (натисніть, щоб скопіювати):</b>\n<code>{vpn_key}</code>\n\n{guide}",
        "buyer_order_vpn_key_msg": "📦 <b>Видача за замовленням <code>#{order_id}</code>:</b>\n\n🔑 <b>Ключ доступу VPN (натисніть, щоб скопіювати):</b>\n<code>{vpn_key}</code>\n\n{guide}",
        "buyer_order_msg": "📦 <b>Повідомлення щодо замовлення <code>#{order_id}</code>:</b>\n\n{body}",
    },
}


def t(lang: str | None, key: str, **kwargs) -> str:
    l = normalize_lang(lang, "ru")
    val = STRINGS.get(l, STRINGS["ru"]).get(key) or STRINGS["ru"].get(key) or key
    if kwargs:
        try:
            return val.format(**kwargs)
        except Exception:
            return val
    return val


def btn_text(lang: str | None, section: str) -> str:
    l = normalize_lang(lang, "ru")
    return REPLY_BTNS[section].get(l) or REPLY_BTNS[section]["ru"]
