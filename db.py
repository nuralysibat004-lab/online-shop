import os
import logging
import sqlite3

logger = logging.getLogger(__name__)


class BotDB:
    """
    Универсальная база данных для Telegram-магазина GumStars v2.
    - Если задана переменная DATABASE_URL -> использует PostgreSQL (Neon / Render).
    - Если DATABASE_URL не задана -> автоматически использует локальный SQLite (bot_db.db).
    """

    def __init__(self, db_file="bot_db.db"):
        self.dsn = os.getenv("DATABASE_URL")
        self.is_postgres = bool(
            self.dsn and str(self.dsn).startswith(("postgres://", "postgresql://"))
        )
        self.sqlite_file = db_file or "bot_db.db"
        self.conn = None

        if self.is_postgres:
            import psycopg2
            self.psycopg2 = psycopg2
            logger.info("BotDB: Использование PostgreSQL (Neon)")
        else:
            logger.info("BotDB: Использование SQLite (bot_db.db)")

        self._create_tables()

    def _get_connection(self):
        if self.is_postgres:
            if self.conn is None or self.conn.closed:
                self.conn = self.psycopg2.connect(self.dsn, connect_timeout=15)
            return self.conn
        return sqlite3.connect(self.sqlite_file)

    def _run(self, query, params=None, fetch=None):
        params = params or ()
        if self.is_postgres:
            for _ in range(2):
                try:
                    conn = self._get_connection()
                    with conn.cursor() as cur:
                        cur.execute(query, params)
                        res = None
                        if fetch == "one":
                            res = cur.fetchone()
                        elif fetch == "all":
                            res = cur.fetchall()
                    conn.commit()
                    return res
                except Exception as e:
                    logger.warning(f"Postgres retry error: {e}")
                    if self.conn:
                        try:
                            self.conn.rollback()
                        except Exception:
                            pass
                    self.conn = None
        else:
            conn = self._get_connection()
            cur = conn.cursor()
            cur.execute(query, params)
            res = None
            if fetch == "one":
                res = cur.fetchone()
            elif fetch == "all":
                res = cur.fetchall()
            conn.commit()
            conn.close()
            return res

    def _create_tables(self):
        if self.is_postgres:
            try:
                self._run("""
                    DO $$
                    BEGIN
                        IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='users' AND column_name='telegram_id')
                           AND NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='users' AND column_name='user_id') THEN
                            ALTER TABLE users RENAME COLUMN telegram_id TO user_id;
                        END IF;
                    END $$;
                """)
            except Exception as e:
                logger.warning(f"Rename migration notice: {e}")

            self._run("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id BIGINT PRIMARY KEY,
                    balance INTEGER DEFAULT 0,
                    referrer_id BIGINT DEFAULT NULL,
                    username TEXT DEFAULT '',
                    lang TEXT DEFAULT ''
                );
            """)
            self._run("""
                CREATE TABLE IF NOT EXISTS completed_purchases (
                    user_id BIGINT PRIMARY KEY
                );
            """)
            self._run("""
                CREATE TABLE IF NOT EXISTS bot_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT DEFAULT ''
                );
            """)

            for stmt in [
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS user_id BIGINT;",
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS balance INTEGER DEFAULT 0;",
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS referrer_id BIGINT DEFAULT NULL;",
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS username TEXT DEFAULT '';",
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS lang TEXT DEFAULT '';",
            ]:
                try:
                    self._run(stmt)
                except Exception as e:
                    logger.warning(f"Column migration notice: {e}")

            self._run("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id SERIAL PRIMARY KEY,
                    order_id TEXT UNIQUE,
                    user_id BIGINT,
                    amount NUMERIC,
                    provider TEXT,
                    status TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            for stmt in [
                "ALTER TABLE transactions ADD COLUMN IF NOT EXISTS id SERIAL;",
                "ALTER TABLE transactions ADD COLUMN IF NOT EXISTS order_id TEXT;",
                "ALTER TABLE transactions ADD COLUMN IF NOT EXISTS user_id BIGINT;",
                "ALTER TABLE transactions ADD COLUMN IF NOT EXISTS amount NUMERIC;",
                "ALTER TABLE transactions ADD COLUMN IF NOT EXISTS provider TEXT;",
                "ALTER TABLE transactions ADD COLUMN IF NOT EXISTS status TEXT;",
                "ALTER TABLE transactions ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;",
                "ALTER TABLE transactions ALTER COLUMN user_id TYPE BIGINT USING user_id::BIGINT;",
                "ALTER TABLE transactions ALTER COLUMN amount TYPE NUMERIC USING amount::NUMERIC;",
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_transactions_order_id ON transactions(order_id);",
            ]:
                try:
                    self._run(stmt)
                except Exception as ex:
                    logger.warning(f"Transactions migration notice ({stmt}): {ex}")

            self._run("""
                CREATE TABLE IF NOT EXISTS bot_banners (
                    section_name TEXT PRIMARY KEY,
                    file_id TEXT NOT NULL
                );
            """)
            self._run("""
                CREATE TABLE IF NOT EXISTS pending_order_meta (
                    order_id TEXT PRIMARY KEY,
                    user_id BIGINT,
                    username TEXT,
                    prod_key TEXT,
                    target_user TEXT,
                    rub_price NUMERIC,
                    payment_id TEXT,
                    payment_provider TEXT DEFAULT '',
                    memo_code TEXT DEFAULT '',
                    coin TEXT DEFAULT '',
                    coin_amount NUMERIC DEFAULT 0,
                    details TEXT DEFAULT '',
                    paid INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            for stmt in [
                "ALTER TABLE pending_order_meta ADD COLUMN IF NOT EXISTS payment_provider TEXT DEFAULT '';",
                "ALTER TABLE pending_order_meta ADD COLUMN IF NOT EXISTS memo_code TEXT DEFAULT '';",
                "ALTER TABLE pending_order_meta ADD COLUMN IF NOT EXISTS coin TEXT DEFAULT '';",
                "ALTER TABLE pending_order_meta ADD COLUMN IF NOT EXISTS coin_amount NUMERIC DEFAULT 0;",
                "ALTER TABLE pending_order_meta ADD COLUMN IF NOT EXISTS details TEXT DEFAULT '';",
            ]:
                try:
                    self._run(stmt)
                except Exception as ex:
                    logger.warning(f"Meta migration notice: {ex}")

            self._run("""
                CREATE TABLE IF NOT EXISTS sell_stars_requests (
                    request_id TEXT PRIMARY KEY,
                    user_id BIGINT,
                    username TEXT DEFAULT '',
                    phone TEXT DEFAULT '',
                    stars_amount INTEGER,
                    payout_usdt NUMERIC,
                    ton_wallet TEXT,
                    payout_method TEXT DEFAULT 'usdt',
                    payout_rub NUMERIC DEFAULT 0,
                    bank_name TEXT DEFAULT '',
                    card_number TEXT DEFAULT '',
                    status TEXT DEFAULT 'awaiting_stars',
                    telegram_charge_id TEXT DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            for stmt in [
                "ALTER TABLE sell_stars_requests ADD COLUMN IF NOT EXISTS payout_method TEXT DEFAULT 'usdt';",
                "ALTER TABLE sell_stars_requests ADD COLUMN IF NOT EXISTS payout_rub NUMERIC DEFAULT 0;",
                "ALTER TABLE sell_stars_requests ADD COLUMN IF NOT EXISTS bank_name TEXT DEFAULT '';",
                "ALTER TABLE sell_stars_requests ADD COLUMN IF NOT EXISTS card_number TEXT DEFAULT '';",
            ]:
                try:
                    self._run(stmt)
                except Exception as ex:
                    logger.warning(f"Sell migration notice: {ex}")
            self._run("""
                CREATE TABLE IF NOT EXISTS vpn_keys (
                    id SERIAL PRIMARY KEY,
                    months INTEGER NOT NULL,
                    key_value TEXT NOT NULL,
                    used INTEGER DEFAULT 0,
                    order_id TEXT DEFAULT '',
                    buyer_id BIGINT DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
        else:
            self._run("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    balance INTEGER DEFAULT 0,
                    referrer_id INTEGER DEFAULT NULL,
                    username TEXT DEFAULT '',
                    lang TEXT DEFAULT ''
                );
            """)
            try:
                cols = [r[1] for r in (self._run("PRAGMA table_info(users);", fetch="all") or [])]
                if "username" not in cols:
                    self._run("ALTER TABLE users ADD COLUMN username TEXT DEFAULT '';")
                if "lang" not in cols:
                    self._run("ALTER TABLE users ADD COLUMN lang TEXT DEFAULT '';")
            except Exception:
                pass

            self._run("""
                CREATE TABLE IF NOT EXISTS bot_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT DEFAULT ''
                );
            """)
            self._run("""
                CREATE TABLE IF NOT EXISTS completed_purchases (
                    user_id INTEGER PRIMARY KEY
                );
            """)
            self._run("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id TEXT UNIQUE,
                    user_id INTEGER,
                    amount REAL,
                    provider TEXT,
                    status TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            self._run("""
                CREATE TABLE IF NOT EXISTS bot_banners (
                    section_name TEXT PRIMARY KEY,
                    file_id TEXT NOT NULL
                );
            """)
            self._run("""
                CREATE TABLE IF NOT EXISTS pending_order_meta (
                    order_id TEXT PRIMARY KEY,
                    user_id INTEGER,
                    username TEXT,
                    prod_key TEXT,
                    target_user TEXT,
                    rub_price REAL,
                    payment_id TEXT,
                    payment_provider TEXT DEFAULT '',
                    memo_code TEXT DEFAULT '',
                    coin TEXT DEFAULT '',
                    coin_amount REAL DEFAULT 0,
                    details TEXT DEFAULT '',
                    paid INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            try:
                pcols = [r[1] for r in (self._run("PRAGMA table_info(pending_order_meta);", fetch="all") or [])]
                for col, decl in [
                    ("payment_provider", "TEXT DEFAULT ''"),
                    ("memo_code", "TEXT DEFAULT ''"),
                    ("coin", "TEXT DEFAULT ''"),
                    ("coin_amount", "REAL DEFAULT 0"),
                    ("details", "TEXT DEFAULT ''"),
                ]:
                    if col not in pcols:
                        self._run(f"ALTER TABLE pending_order_meta ADD COLUMN {col} {decl};")
            except Exception:
                pass

            self._run("""
                CREATE TABLE IF NOT EXISTS sell_stars_requests (
                    request_id TEXT PRIMARY KEY,
                    user_id INTEGER,
                    username TEXT DEFAULT '',
                    phone TEXT DEFAULT '',
                    stars_amount INTEGER,
                    payout_usdt REAL,
                    ton_wallet TEXT,
                    payout_method TEXT DEFAULT 'usdt',
                    payout_rub REAL DEFAULT 0,
                    bank_name TEXT DEFAULT '',
                    card_number TEXT DEFAULT '',
                    status TEXT DEFAULT 'awaiting_stars',
                    telegram_charge_id TEXT DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            try:
                scols = [r[1] for r in (self._run("PRAGMA table_info(sell_stars_requests);", fetch="all") or [])]
                for col, decl in [
                    ("payout_method", "TEXT DEFAULT 'usdt'"),
                    ("payout_rub", "REAL DEFAULT 0"),
                    ("bank_name", "TEXT DEFAULT ''"),
                    ("card_number", "TEXT DEFAULT ''"),
                ]:
                    if col not in scols:
                        self._run(f"ALTER TABLE sell_stars_requests ADD COLUMN {col} {decl};")
            except Exception:
                pass
            self._run("""
                CREATE TABLE IF NOT EXISTS vpn_keys (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    months INTEGER NOT NULL,
                    key_value TEXT NOT NULL,
                    used INTEGER DEFAULT 0,
                    order_id TEXT DEFAULT '',
                    buyer_id INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

    def get_user(self, user_id: int):
        return self._run(
            "SELECT balance, referrer_id FROM users WHERE user_id = %s"
            if self.is_postgres
            else "SELECT balance, referrer_id FROM users WHERE user_id = ?",
            (user_id,),
            fetch="one",
        )

    def add_user(self, user_id: int, referrer_id: int = None, username: str = ""):
        clean_u = (username or "").lstrip("@").lower()
        if not self.get_user(user_id):
            ref = referrer_id if referrer_id and referrer_id != user_id else None
            q = (
                "INSERT INTO users (user_id, balance, referrer_id, username) VALUES (%s, 0, %s, %s)"
                if self.is_postgres
                else "INSERT INTO users (user_id, balance, referrer_id, username) VALUES (?, 0, ?, ?)"
            )
            self._run(q, (user_id, ref, clean_u))
        elif clean_u:
            self.update_username(user_id, clean_u)

    def update_username(self, user_id: int, username: str):
        clean_u = (username or "").lstrip("@").lower()
        if not clean_u:
            return
        q = (
            "UPDATE users SET username = %s WHERE user_id = %s"
            if self.is_postgres
            else "UPDATE users SET username = ? WHERE user_id = ?"
        )
        self._run(q, (clean_u, user_id))

    def get_user_lang(self, user_id: int) -> str:
        try:
            q = (
                "SELECT lang FROM users WHERE user_id = %s"
                if self.is_postgres
                else "SELECT lang FROM users WHERE user_id = ?"
            )
            row = self._run(q, (int(user_id),), fetch="one")
            raw = str(row[0] or "").strip().lower() if row and row[0] else ""
            if raw.startswith("ua"):
                return "uk"
            return raw if raw in ("ru", "en", "es", "uk") else ""
        except Exception:
            return ""

    def set_user_lang(self, user_id: int, lang: str) -> str:
        clean = str(lang or "").strip().lower()
        if clean.startswith("ua"):
            clean = "uk"
        if clean not in ("ru", "en", "es", "uk"):
            clean = "ru"
        if not self.get_user(user_id):
            self.add_user(user_id)
        q = (
            "UPDATE users SET lang = %s WHERE user_id = %s"
            if self.is_postgres
            else "UPDATE users SET lang = ? WHERE user_id = ?"
        )
        self._run(q, (clean, int(user_id)))
        return clean

    def get_setting(self, key: str, default: str = "") -> str:
        try:
            q = (
                "SELECT value FROM bot_settings WHERE key = %s"
                if self.is_postgres
                else "SELECT value FROM bot_settings WHERE key = ?"
            )
            row = self._run(q, (str(key),), fetch="one")
            return str(row[0]) if row and row[0] is not None else default
        except Exception:
            return default

    def set_setting(self, key: str, value: str):
        val = str(value if value is not None else "")
        if self.is_postgres:
            q = """
                INSERT INTO bot_settings (key, value)
                VALUES (%s, %s)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;
            """
        else:
            q = "INSERT OR REPLACE INTO bot_settings (key, value) VALUES (?, ?)"
        self._run(q, (str(key), val))

    def resolve_user_id(self, target: str) -> int | None:
        raw = str(target or "").strip()
        if not raw:
            return None
        if raw.isdigit():
            return int(raw)
        clean_u = raw.lstrip("@").lower()
        q = (
            "SELECT user_id FROM users WHERE LOWER(username) = %s LIMIT 1"
            if self.is_postgres
            else "SELECT user_id FROM users WHERE LOWER(username) = ? LIMIT 1"
        )
        row = self._run(q, (clean_u,), fetch="one")
        if row and row[0]:
            return int(row[0])
        # Fallback по pending_order_meta
        q2 = (
            "SELECT user_id FROM pending_order_meta WHERE LOWER(username) = %s ORDER BY created_at DESC LIMIT 1"
            if self.is_postgres
            else "SELECT user_id FROM pending_order_meta WHERE LOWER(username) = ? ORDER BY created_at DESC LIMIT 1"
        )
        row2 = self._run(q2, (clean_u,), fetch="one")
        return int(row2[0]) if row2 and row2[0] else None

    def update_balance(self, user_id: int, new_balance: int):
        q = (
            "UPDATE users SET balance = %s WHERE user_id = %s"
            if self.is_postgres
            else "UPDATE users SET balance = ? WHERE user_id = ?"
        )
        self._run(q, (new_balance, user_id))

    def count_referrals(self, user_id: int) -> int:
        q = (
            "SELECT COUNT(*) FROM users WHERE referrer_id = %s"
            if self.is_postgres
            else "SELECT COUNT(*) FROM users WHERE referrer_id = ?"
        )
        row = self._run(q, (user_id,), fetch="one")
        return row[0] if row else 0

    def get_referrals_list(self, user_id: int) -> list:
        q = (
            "SELECT user_id FROM users WHERE referrer_id = %s"
            if self.is_postgres
            else "SELECT user_id FROM users WHERE referrer_id = ?"
        )
        rows = self._run(q, (user_id,), fetch="all")
        return [int(r[0]) for r in rows if r and r[0]] if rows else []

    def has_received_bonus_for(self, user_id: int) -> bool:
        q = (
            "SELECT 1 FROM completed_purchases WHERE user_id = %s"
            if self.is_postgres
            else "SELECT 1 FROM completed_purchases WHERE user_id = ?"
        )
        return bool(self._run(q, (user_id,), fetch="one"))

    def mark_bonus_received(self, user_id: int):
        q = (
            "INSERT INTO completed_purchases (user_id) VALUES (%s) ON CONFLICT DO NOTHING"
            if self.is_postgres
            else "INSERT OR IGNORE INTO completed_purchases (user_id) VALUES (?)"
        )
        self._run(q, (user_id,))

    def get_banner(self, section_name: str):
        row = self._run(
            "SELECT file_id FROM bot_banners WHERE section_name = %s"
            if self.is_postgres
            else "SELECT file_id FROM bot_banners WHERE section_name = ?",
            (section_name,),
            fetch="one",
        )
        return row[0] if row else None

    def set_banner(self, section_name: str, file_id: str):
        if self.is_postgres:
            q = """
                INSERT INTO bot_banners (section_name, file_id)
                VALUES (%s, %s)
                ON CONFLICT (section_name) DO UPDATE SET file_id = EXCLUDED.file_id;
            """
        else:
            q = "INSERT OR REPLACE INTO bot_banners (section_name, file_id) VALUES (?, ?)"
        self._run(q, (section_name, file_id))

    def get_all_banners(self) -> dict:
        try:
            rows = self._run("SELECT section_name, file_id FROM bot_banners", fetch="all")
            return {r[0]: r[1] for r in rows} if rows else {}
        except Exception:
            return {}

    def get_all_user_ids(self) -> list:
        try:
            rows = self._run(
                "SELECT DISTINCT user_id FROM users WHERE user_id IS NOT NULL",
                fetch="all",
            )
            return [int(r[0]) for r in rows if r and r[0]] if rows else []
        except Exception as e:
            logger.error(f"get_all_user_ids error: {e}")
            return []

    def get_top_referrers(self, limit: int = 10) -> list:
        try:
            q = (
                """
                SELECT referrer_id, COUNT(*) as ref_count
                FROM users
                WHERE referrer_id IS NOT NULL AND referrer_id != 0
                GROUP BY referrer_id
                ORDER BY ref_count DESC
                LIMIT %s
                """
                if self.is_postgres
                else """
                SELECT referrer_id, COUNT(*) as ref_count
                FROM users
                WHERE referrer_id IS NOT NULL AND referrer_id != 0
                GROUP BY referrer_id
                ORDER BY ref_count DESC
                LIMIT ?
                """
            )
            rows = self._run(q, (limit,), fetch="all")
            return [(int(r[0]), int(r[1])) for r in rows if r and r[0]] if rows else []
        except Exception as e:
            logger.error(f"get_top_referrers error: {e}")
            return []

    def get_user_referral_rank(self, user_id: int) -> int:
        try:
            user_count = self.count_referrals(user_id)
            if user_count == 0:
                return 0
            q = (
                """
                SELECT COUNT(DISTINCT referrer_id) + 1
                FROM (
                    SELECT referrer_id, COUNT(*) as cnt
                    FROM users
                    WHERE referrer_id IS NOT NULL
                    GROUP BY referrer_id
                ) t
                WHERE t.cnt > %s
                """
                if self.is_postgres
                else """
                SELECT COUNT(DISTINCT referrer_id) + 1
                FROM (
                    SELECT referrer_id, COUNT(*) as cnt
                    FROM users
                    WHERE referrer_id IS NOT NULL
                    GROUP BY referrer_id
                )
                WHERE cnt > ?
                """
            )
            row = self._run(q, (user_count,), fetch="one")
            return row[0] if row else 1
        except Exception as e:
            logger.error(f"get_user_referral_rank error: {e}")
            return 1

    def add_transaction(
        self, order_id: str, user_id: int, amount: float, provider: str, status: str = "completed"
    ):
        order_str = str(order_id)
        uid = int(user_id)
        amt = float(amount or 0)
        try:
            if self.is_postgres:
                existing = self._run(
                    "SELECT order_id FROM transactions WHERE order_id = %s",
                    (order_str,),
                    fetch="one",
                )
                if existing:
                    self._run(
                        "UPDATE transactions SET status = %s, amount = %s, provider = %s, user_id = %s WHERE order_id = %s",
                        (status, amt, provider, uid, order_str),
                    )
                else:
                    self._run(
                        "INSERT INTO transactions (order_id, user_id, amount, provider, status) VALUES (%s, %s, %s, %s, %s)",
                        (order_str, uid, amt, provider, status),
                    )
            else:
                existing = self._run(
                    "SELECT order_id FROM transactions WHERE order_id = ?",
                    (order_str,),
                    fetch="one",
                )
                if existing:
                    self._run(
                        "UPDATE transactions SET status = ?, amount = ?, provider = ?, user_id = ? WHERE order_id = ?",
                        (status, amt, provider, uid, order_str),
                    )
                else:
                    self._run(
                        "INSERT INTO transactions (order_id, user_id, amount, provider, status) VALUES (?, ?, ?, ?, ?)",
                        (order_str, uid, amt, provider, status),
                    )
        except Exception as e:
            logger.error(f"add_transaction error: {e}", exc_info=True)

    def get_transaction_status(self, order_id: str) -> str | None:
        order_str = str(order_id)
        try:
            q = (
                "SELECT status FROM transactions WHERE order_id = %s"
                if self.is_postgres
                else "SELECT status FROM transactions WHERE order_id = ?"
            )
            row = self._run(q, (order_str,), fetch="one")
            return str(row[0]).lower() if row and row[0] else None
        except Exception as e:
            logger.warning(f"get_transaction_status error: {e}")
            return None

    def get_user_orders(self, user_id: int, status: str = None) -> list:
        uid_str = str(user_id)
        uid_int = int(user_id) if str(user_id).isdigit() else 0
        try:
            st_cond_pg = ""
            st_cond_sq = ""
            if status:
                st_lower = status.lower().strip()
                if st_lower in ("in_progress", "pending", "в процессе"):
                    st_cond_pg = "AND LOWER(status) IN ('in_progress', 'pending', 'в процессе')"
                    st_cond_sq = "AND LOWER(status) IN ('in_progress', 'pending', 'в процессе')"
                elif st_lower in ("completed", "paid", "success", "выполненные", "выполнен"):
                    st_cond_pg = "AND LOWER(status) IN ('completed', 'paid', 'success', 'выполненные', 'выполнен')"
                    st_cond_sq = "AND LOWER(status) IN ('completed', 'paid', 'success', 'выполненные', 'выполнен')"
                elif st_lower in ("cancelled", "canceled", "failed", "отменённые", "отмененные", "отменен", "отменено", "отменён"):
                    st_cond_pg = "AND LOWER(status) IN ('cancelled', 'canceled', 'failed', 'отменённые', 'отмененные', 'отменен', 'отменено', 'отменён')"
                    st_cond_sq = "AND LOWER(status) IN ('cancelled', 'canceled', 'failed', 'отменённые', 'отмененные', 'отменен', 'отменено', 'отменён')"

            q = (
                "SELECT order_id, amount, provider, status, created_at FROM transactions WHERE (user_id::text = %s OR user_id = %s) "
                + st_cond_pg
                + " ORDER BY id DESC"
                if self.is_postgres
                else "SELECT order_id, amount, provider, status, created_at FROM transactions WHERE (CAST(user_id AS TEXT) = ? OR user_id = ?) "
                + st_cond_sq
                + " ORDER BY id DESC"
            )
            rows = self._run(q, (uid_str, uid_int), fetch="all")
            return rows or []
        except Exception as e:
            logger.error(f"get_user_orders error: {e}")
            return []

    def get_user_orders_stats(self, user_id: int) -> dict:
        try:
            orders = self.get_user_orders(user_id)
            stats = {"total": len(orders), "in_progress": 0, "completed": 0, "cancelled": 0}
            for o in orders:
                st = str(o[3]).lower().strip()
                if st in ("in_progress", "pending", "в процессе"):
                    stats["in_progress"] += 1
                elif st in ("completed", "paid", "success", "выполненные", "выполнен"):
                    stats["completed"] += 1
                elif st in ("cancelled", "canceled", "failed", "отменённые", "отмененные", "отменен", "отменено", "отменён"):
                    stats["cancelled"] += 1
                else:
                    stats["completed"] += 1
            return stats
        except Exception as e:
            logger.error(f"get_user_orders_stats error: {e}")
            return {"total": 0, "in_progress": 0, "completed": 0, "cancelled": 0}

    def cancel_pending_orders(self, user_id: int, order_id: str = None):
        uid_str = str(user_id)
        uid_int = int(user_id) if str(user_id).isdigit() else 0
        try:
            if order_id:
                q = (
                    "UPDATE transactions SET status = 'cancelled' WHERE order_id = %s"
                    if self.is_postgres
                    else "UPDATE transactions SET status = 'cancelled' WHERE order_id = ?"
                )
                self._run(q, (str(order_id),))
            else:
                q = (
                    """
                    UPDATE transactions
                    SET status = 'cancelled'
                    WHERE (user_id::text = %s OR user_id = %s)
                      AND LOWER(status) IN ('in_progress', 'pending', 'в процессе');
                    """
                    if self.is_postgres
                    else """
                    UPDATE transactions
                    SET status = 'cancelled'
                    WHERE (CAST(user_id AS TEXT) = ? OR user_id = ?)
                      AND LOWER(status) IN ('in_progress', 'pending', 'в процессе');
                    """
                )
                self._run(q, (uid_str, uid_int))
        except Exception as e:
            logger.error(f"cancel_pending_orders error: {e}")

    def cancel_order(self, order_id: str):
        return self.cancel_pending_orders(user_id=0, order_id=order_id)

    def complete_order(self, order_id: str):
        order_str = str(order_id)
        try:
            q_get = (
                "SELECT user_id FROM transactions WHERE order_id = %s"
                if self.is_postgres
                else "SELECT user_id FROM transactions WHERE order_id = ?"
            )
            row = self._run(q_get, (order_str,), fetch="one")

            q_upd = (
                "UPDATE transactions SET status = 'completed' WHERE order_id = %s"
                if self.is_postgres
                else "UPDATE transactions SET status = 'completed' WHERE order_id = ?"
            )
            self._run(q_upd, (order_str,))
            return int(row[0]) if row and row[0] else None
        except Exception as e:
            logger.error(f"complete_order error: {e}")
            return None

    def save_order_meta(
        self,
        order_id: str,
        user_id: int,
        username: str,
        prod_key: str,
        target_user: str,
        rub_price: float,
        payment_id: str = "",
        payment_provider: str = "",
        memo_code: str = "",
        coin: str = "",
        coin_amount: float = 0.0,
        details: str = "",
    ):
        """Сохраняет полные метаданные заказа (для автопроверки вебхуками и Mini App)"""
        try:
            if self.is_postgres:
                q = """
                    INSERT INTO pending_order_meta (
                        order_id, user_id, username, prod_key, target_user, rub_price,
                        payment_id, payment_provider, memo_code, coin, coin_amount, details, paid
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0)
                    ON CONFLICT (order_id) DO UPDATE SET
                        user_id = EXCLUDED.user_id,
                        username = EXCLUDED.username,
                        prod_key = EXCLUDED.prod_key,
                        target_user = EXCLUDED.target_user,
                        rub_price = EXCLUDED.rub_price,
                        payment_id = EXCLUDED.payment_id,
                        payment_provider = EXCLUDED.payment_provider,
                        memo_code = EXCLUDED.memo_code,
                        coin = EXCLUDED.coin,
                        coin_amount = EXCLUDED.coin_amount,
                        details = EXCLUDED.details;
                """
            else:
                q = """
                    INSERT OR REPLACE INTO pending_order_meta (
                        order_id, user_id, username, prod_key, target_user, rub_price,
                        payment_id, payment_provider, memo_code, coin, coin_amount, details, paid
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """
            self._run(
                q,
                (
                    str(order_id),
                    int(user_id or 0),
                    str(username or ""),
                    str(prod_key or ""),
                    str(target_user or ""),
                    float(rub_price or 0),
                    str(payment_id or ""),
                    str(payment_provider or ""),
                    str(memo_code or ""),
                    str(coin or ""),
                    float(coin_amount or 0),
                    str(details or ""),
                ),
            )
        except Exception as e:
            logger.warning(f"save_order_meta error: {e}")

    def get_order_meta(self, order_id: str) -> dict | None:
        try:
            q = (
                """
                SELECT order_id, user_id, username, prod_key, target_user, rub_price,
                       payment_id, payment_provider, memo_code, coin, coin_amount, details, paid
                FROM pending_order_meta WHERE order_id = %s
                """
                if self.is_postgres
                else """
                SELECT order_id, user_id, username, prod_key, target_user, rub_price,
                       payment_id, payment_provider, memo_code, coin, coin_amount, details, paid
                FROM pending_order_meta WHERE order_id = ?
                """
            )
            row = self._run(q, (str(order_id),), fetch="one")
            if not row:
                return None
            return {
                "order_id": row[0],
                "user_id": int(row[1]) if row[1] else 0,
                "username": row[2] or "",
                "prod_key": row[3] or "",
                "target_user": row[4] or "",
                "rub_price": float(row[5] or 0),
                "payment_id": row[6] or "",
                "payment_provider": row[7] or "",
                "memo_code": row[8] or "",
                "coin": row[9] or "",
                "coin_amount": float(row[10] or 0),
                "details": row[11] or "",
                "paid": bool(row[12]),
            }
        except Exception as e:
            logger.warning(f"get_order_meta error: {e}")
            return None

    def get_order_meta_by_payment_id(self, payment_id: str) -> dict | None:
        try:
            q = (
                "SELECT order_id FROM pending_order_meta WHERE payment_id = %s LIMIT 1"
                if self.is_postgres
                else "SELECT order_id FROM pending_order_meta WHERE payment_id = ? LIMIT 1"
            )
            row = self._run(q, (str(payment_id),), fetch="one")
            if row and row[0]:
                return self.get_order_meta(row[0])
            return None
        except Exception:
            return None

    def mark_order_meta_paid(self, order_id: str, payment_id: str = ""):
        try:
            if self.is_postgres:
                q = "UPDATE pending_order_meta SET paid = 1, payment_id = COALESCE(NULLIF(%s, ''), payment_id) WHERE order_id = %s"
                params = (str(payment_id or ""), str(order_id))
            else:
                q = "UPDATE pending_order_meta SET paid = 1, payment_id = CASE WHEN ? != '' THEN ? ELSE payment_id END WHERE order_id = ?"
                params = (str(payment_id or ""), str(payment_id or ""), str(order_id))
            self._run(q, params)
        except Exception as e:
            logger.warning(f"mark_order_meta_paid error: {e}")

    # === ВЫКУП ЗВЁЗД (SELL STARS) ===
    def create_sell_request(
        self,
        request_id: str,
        user_id: int,
        username: str,
        phone: str,
        stars_amount: int,
        payout_usdt: float,
        ton_wallet: str,
        payout_method: str = "usdt",
        payout_rub: float = 0.0,
        bank_name: str = "",
        card_number: str = "",
    ):
        try:
            if self.is_postgres:
                q = """
                    INSERT INTO sell_stars_requests (
                        request_id, user_id, username, phone, stars_amount, payout_usdt, ton_wallet,
                        payout_method, payout_rub, bank_name, card_number, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'awaiting_stars')
                    ON CONFLICT (request_id) DO NOTHING;
                """
            else:
                q = """
                    INSERT OR REPLACE INTO sell_stars_requests (
                        request_id, user_id, username, phone, stars_amount, payout_usdt, ton_wallet,
                        payout_method, payout_rub, bank_name, card_number, status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'awaiting_stars')
                """
            self._run(
                q,
                (
                    str(request_id),
                    int(user_id),
                    str(username or ""),
                    str(phone or ""),
                    int(stars_amount),
                    float(payout_usdt or 0),
                    str(ton_wallet or ""),
                    str(payout_method or "usdt"),
                    float(payout_rub or 0),
                    str(bank_name or ""),
                    str(card_number or ""),
                ),
            )
        except Exception as e:
            logger.error(f"create_sell_request error: {e}")

    def get_sell_request(self, request_id: str) -> dict | None:
        try:
            q = (
                """
                SELECT request_id, user_id, username, phone, stars_amount, payout_usdt, ton_wallet,
                       payout_method, payout_rub, bank_name, card_number, status, telegram_charge_id
                FROM sell_stars_requests WHERE request_id = %s
                """
                if self.is_postgres
                else """
                SELECT request_id, user_id, username, phone, stars_amount, payout_usdt, ton_wallet,
                       payout_method, payout_rub, bank_name, card_number, status, telegram_charge_id
                FROM sell_stars_requests WHERE request_id = ?
                """
            )
            row = self._run(q, (str(request_id),), fetch="one")
            if not row:
                return None
            return {
                "request_id": row[0],
                "user_id": int(row[1]),
                "username": row[2] or "",
                "phone": row[3] or "",
                "stars_amount": int(row[4]),
                "payout_usdt": float(row[5] or 0),
                "ton_wallet": row[6] or "",
                "payout_method": (row[7] or "usdt").lower(),
                "payout_rub": float(row[8] or 0),
                "bank_name": row[9] or "",
                "card_number": row[10] or "",
                "status": row[11] or "",
                "telegram_charge_id": row[12] or "",
            }
        except Exception as e:
            logger.warning(f"get_sell_request error: {e}")
            return None

    def mark_sell_stars_received(self, request_id: str, charge_id: str):
        try:
            q = (
                "UPDATE sell_stars_requests SET status = 'waiting_payout', telegram_charge_id = %s WHERE request_id = %s"
                if self.is_postgres
                else "UPDATE sell_stars_requests SET status = 'waiting_payout', telegram_charge_id = ? WHERE request_id = ?"
            )
            self._run(q, (str(charge_id or ""), str(request_id)))
        except Exception as e:
            logger.error(f"mark_sell_stars_received error: {e}")

    def mark_sell_payout_completed(self, request_id: str):
        try:
            q = (
                "UPDATE sell_stars_requests SET status = 'paid' WHERE request_id = %s"
                if self.is_postgres
                else "UPDATE sell_stars_requests SET status = 'paid' WHERE request_id = ?"
            )
            self._run(q, (str(request_id),))
        except Exception as e:
            logger.error(f"mark_sell_payout_completed error: {e}")

    # === АВТОВЫДАЧА КЛЮЧЕЙ VPN ===
    def add_vpn_keys(self, months: int, keys: list[str]) -> int:
        m = int(months or 1)
        added = 0
        for raw_key in keys:
            k = str(raw_key or "").strip()
            if not k:
                continue
            q = (
                "INSERT INTO vpn_keys (months, key_value, used) VALUES (%s, %s, 0)"
                if self.is_postgres
                else "INSERT INTO vpn_keys (months, key_value, used) VALUES (?, ?, 0)"
            )
            self._run(q, (m, k))
            added += 1
        return added

    def pop_vpn_key(self, months: int, order_id: str = "", buyer_id: int = 0) -> str | None:
        m = int(months or 1)
        ord_s = str(order_id or "")
        uid = int(buyer_id or 0)
        try:
            if self.is_postgres:
                row = self._run(
                    """
                    UPDATE vpn_keys
                    SET used = 1, order_id = %s, buyer_id = %s
                    WHERE id = (
                        SELECT id FROM vpn_keys
                        WHERE months = %s AND used = 0
                        ORDER BY id ASC
                        LIMIT 1
                        FOR UPDATE SKIP LOCKED
                    )
                    RETURNING key_value;
                    """,
                    (ord_s, uid, m),
                    fetch="one",
                )
                return str(row[0]) if row and row[0] else None
            else:
                conn = self._get_connection()
                try:
                    conn.isolation_level = None
                    cur = conn.cursor()
                    cur.execute("BEGIN IMMEDIATE")
                    cur.execute(
                        "SELECT id, key_value FROM vpn_keys WHERE months = ? AND used = 0 ORDER BY id ASC LIMIT 1",
                        (m,),
                    )
                    row = cur.fetchone()
                    if not row:
                        conn.commit()
                        return None
                    key_id, key_val = int(row[0]), str(row[1])
                    cur.execute(
                        "UPDATE vpn_keys SET used = 1, order_id = ?, buyer_id = ? WHERE id = ? AND used = 0",
                        (ord_s, uid, key_id),
                    )
                    conn.commit()
                    return key_val
                except Exception:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                    raise
                finally:
                    conn.close()
        except Exception as e:
            logger.error(f"pop_vpn_key error: {e}")
            return None

    def get_vpn_stock_counts(self) -> dict[int, int]:
        counts = {1: 0, 3: 0, 6: 0}
        try:
            rows = self._run(
                "SELECT months, COUNT(*) FROM vpn_keys WHERE used = 0 GROUP BY months",
                fetch="all",
            )
            for row in rows or []:
                if row and row[0] is not None:
                    counts[int(row[0])] = int(row[1] or 0)
        except Exception as e:
            logger.warning(f"get_vpn_stock_counts error: {e}")
        return counts

    def get_vpn_key_by_order(self, order_id: str) -> str:
        oid = str(order_id or "").strip()
        if not oid:
            return ""
        try:
            q = (
                "SELECT key_value FROM vpn_keys WHERE order_id = %s ORDER BY id DESC LIMIT 1"
                if self.is_postgres
                else "SELECT key_value FROM vpn_keys WHERE order_id = ? ORDER BY id DESC LIMIT 1"
            )
            row = self._run(q, (oid,), fetch="one")
            return str(row[0]) if row and row[0] else ""
        except Exception as e:
            logger.warning(f"get_vpn_key_by_order error: {e}")
            return ""

