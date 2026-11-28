# GumStars Bot v2

Telegram-бот и Mini App витрина на **aiogram 3 + aiohttp + PostgreSQL (Neon)**.

## Разделы
- ⭐ **Telegram Stars & Premium** — автовыдача Stars через Gramix/Fragment API, Premium на 3/6/12 мес.
- 🛡 **VPN (Нидерланды · Амстердам)** — VLESS Reality (1, 3, 6 мес, лимит 2 устройства).
- 🌍 **eSIM** — Турция, Китай, Таиланд, Грузия, Вьетнам, Европа+UK, Global (199 стран, только крипта).
- 🎬 **Подписки (1 месяц)** — YouTube Premium, Spotify Premium, Netflix Basic.
- 💸 **Продать звёзды (полуавтомат)** — приём ⭐ в бота + заявка на выплату USDT на TON-кошелёк.

## Оплата и вебхуки
- **Coinso.io (СБП / карты РФ):** `POST /coinso/webhook` (проверка `X-Signature` HMAC-SHA256)
- **CryptoBot (USDT)**
- **xRocket Pay (USDT):** `POST /xrocket/webhook`
- **Прямые переводы TON / USDT-TON / GRAM-TON** с автопроверкой по MEMO через TonAPI
- **Mini App витрина:** `GET /webapp` (подключите `WEBAPP_URL=https://ваш-домен.onrender.com`)
- **UptimeRobot:** `GET /health`

## Админ-команды
- `/reply <@username | user_id> <текст>` (или Reply на уведомление о заказе) — отправить ключ/инвайт клиенту
- `/templates` — просмотр готовых шаблонов ответов
- `/complete <order_id>` — перевести заказ в «Выполненные»
- `/banner <раздел>` / `/banners` — загрузка баннеров в облачную БД
- `/broadcast <текст>` — рассылка по всем пользователям
- `/refund_stars <user_id>` — возврат Stars
