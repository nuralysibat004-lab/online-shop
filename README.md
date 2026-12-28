# GumStars Bot v2

Telegram-бот и Mini App витрина на **aiogram 3 + aiohttp + PostgreSQL (Neon)**.

## Разделы
- ⭐ **Telegram Stars & Premium** - автовыдача Stars через Gramix/Fragment API, Premium на 3/6/12 мес.
- 🛡 **VPN (Нидерланды · Амстердам)** - VLESS Reality (1, 3, 6 мес, лимит 2 устройства).
- 🌍 **eSIM** - Турция, Китай, Таиланд, Грузия, Вьетнам, Европа+UK, Global (199 стран, только крипта).
- 🎬 **Подписки (1 месяц)** - YouTube Premium, Spotify Premium, Netflix Premium 4K.
- 💸 **Продать звёзды (полуавтомат)** - приём ⭐ в бота + заявка на выплату USDT на TON-кошелёк.

## Оплата и вебхуки
- **Coinso.io (СБП / карты РФ):** `POST /coinso/webhook` (проверка `X-Signature` HMAC-SHA256)
- **CryptoBot (USDT)**
- **xRocket Pay (USDT):** `POST /xrocket/webhook`
- **Прямые переводы TON / USDT-TON / GRAM-TON** с автопроверкой по MEMO через TonAPI
- **Mini App витрина:** `GET /webapp` (подключите `WEBAPP_URL=https://ваш-домен.onrender.com`)
- **UptimeRobot:** `GET /health`

## Языки и подписка на канал
- 🌐 **4 языка (`RU / EN / ES / UK`)**: при первом `/start` бот предлагает выбрать язык (или сменить его позже командой `/lang` и в разделе «Профиль»). На выбранный язык переключаются тексты, кнопки, Mini App витрина и обложки разделов (`banners/<lang>/`).
- 📢 **Обязательная подписка на канал**: включается через `REQUIRED_CHANNEL_ID` в `.env` или командой `/setchannel @ваш_канал` (бот должен быть администратором канала).

## Админ-команды
- `/rates` - посмотреть лайв-курс GRAM/TON, USD/RUB, себестоимость и чистую прибыль по всем пакетам Stars
- `/margin 10` / `/margin 10 8` / `/margin buffer 2.5` / `/margin on|off` - настроить минимальную прибыль (в ₽ и %), зазор спреда и режим лайв-курса
- `/setchannel @канал` / `/setchannel off` - включить или отключить проверку подписки на канал
- `/channel` - проверить права бота в обязательном канале
- `/reply <@username | user_id> <текст>` (или Reply на уведомление о заказе) - отправить ключ/инвайт клиенту
- `/templates` - просмотр готовых шаблонов ответов
- `/complete <order_id>` - перевести заказ в «Выполненные»
- `/banner <раздел> [ru|en|es|uk]` / `/banners` - загрузка и статус баннеров в облачную БД
- `/broadcast <текст>` - рассылка по всем пользователям
- `/refund_stars <user_id>` - возврат Stars
