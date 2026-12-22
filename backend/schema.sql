-- =============================================================================
-- DompetAI — SQLite Schema (v2 — Hardened)
-- =============================================================================
-- PENTING untuk backend SQLite:
-- Jalankan PRAGMA berikut di SETIAP koneksi baru:
--   PRAGMA foreign_keys = ON;
--   PRAGMA journal_mode = WAL;
--   PRAGMA busy_timeout = 5000;
--
-- Prinsip desain:
-- 1. Nominal uang (amount, balance, budget) memakai INTEGER (Rupiah penuh)
--    untuk menghindari bug floating-point.
-- 2. Saldo dompet TIDAK di-update manual di tabel wallets — saldo dihitung
--    dinamis melalui view `v_wallet_balances` agar tidak pernah tidak sinkron
--    saat transaksi di-edit, dihapus, atau berupa transfer.
-- 3. `categories` memakai UNIQUE(name, kind) sehingga 'Lainnya' bisa ada di
--    'expense' maupun 'income'.
-- =============================================================================

PRAGMA foreign_keys = ON;

-- -----------------------------------------------------------------------------
-- 1. App Settings (key-value sederhana & tracking versi skema)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- -----------------------------------------------------------------------------
-- 2. Wallets (Dompet & Akun)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS wallets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
    type TEXT NOT NULL DEFAULT 'ewallet'
        CHECK(type IN ('bank', 'ewallet', 'cash', 'card')),
    initial_balance INTEGER NOT NULL DEFAULT 0,
    icon TEXT NOT NULL DEFAULT 'wallet',
    color TEXT NOT NULL DEFAULT '#6366f1',
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK(is_active IN (0, 1)),
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- -----------------------------------------------------------------------------
-- 3. Categories (Kategori Pengeluaran & Pemasukan)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE,
    kind TEXT NOT NULL
        CHECK(kind IN ('expense', 'income')),
    monthly_budget INTEGER NOT NULL DEFAULT 0
        CHECK(monthly_budget >= 0), -- 0 = tanpa batas
    icon TEXT NOT NULL DEFAULT 'circle',
    color TEXT NOT NULL DEFAULT '#6366f1',
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK(is_active IN (0, 1)),
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(name, kind)
);

-- -----------------------------------------------------------------------------
-- 4. Chat Messages (Riwayat percakapan agar tidak hilang saat refresh)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL
        CHECK(role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'chat'
        CHECK(source IN ('chat', 'voice', 'receipt')),
    attachment_name TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- -----------------------------------------------------------------------------
-- 5. Transactions (Pengeluaran, Pemasukan, Transfer)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tx_date TEXT NOT NULL
        CHECK(tx_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    tx_time TEXT
        CHECK(tx_time IS NULL OR tx_time GLOB '[0-9][0-9]:[0-9][0-9]'),
    kind TEXT NOT NULL
        CHECK(kind IN ('expense', 'income', 'transfer')),
    amount INTEGER NOT NULL
        CHECK(amount > 0),
    category_id INTEGER,
    wallet_id INTEGER,
    target_wallet_id INTEGER,
    merchant TEXT,
    note TEXT,
    source TEXT NOT NULL DEFAULT 'chat'
        CHECK(source IN ('chat', 'voice', 'receipt', 'manual')),
    raw_input TEXT,
    chat_message_id INTEGER,
    needs_review INTEGER NOT NULL DEFAULT 0
        CHECK(needs_review IN (0, 1)),
    is_deleted INTEGER NOT NULL DEFAULT 0
        CHECK(is_deleted IN (0, 1)),
    deleted_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),

    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    FOREIGN KEY (wallet_id) REFERENCES wallets(id) ON DELETE RESTRICT,
    FOREIGN KEY (target_wallet_id) REFERENCES wallets(id) ON DELETE RESTRICT,
    FOREIGN KEY (chat_message_id) REFERENCES chat_messages(id) ON DELETE SET NULL,

    -- Aturan integritas lintas kolom:
    -- * transfer wajib punya wallet_id != target_wallet_id dan category_id IS NULL
    -- * expense/income tidak boleh punya target_wallet_id
    CHECK (
        (kind = 'transfer'
            AND wallet_id IS NOT NULL
            AND target_wallet_id IS NOT NULL
            AND wallet_id != target_wallet_id
            AND category_id IS NULL)
        OR
        (kind IN ('expense', 'income')
            AND target_wallet_id IS NULL)
    )
);

-- -----------------------------------------------------------------------------
-- 6. Indexes (Partial indexes hanya untuk transaksi aktif)
-- -----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_tx_date
    ON transactions(tx_date) WHERE is_deleted = 0;

CREATE INDEX IF NOT EXISTS idx_tx_kind_date
    ON transactions(kind, tx_date) WHERE is_deleted = 0;

CREATE INDEX IF NOT EXISTS idx_tx_category
    ON transactions(category_id) WHERE is_deleted = 0 AND category_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_tx_wallet
    ON transactions(wallet_id) WHERE is_deleted = 0 AND wallet_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_tx_target_wallet
    ON transactions(target_wallet_id) WHERE is_deleted = 0 AND target_wallet_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_tx_needs_review
    ON transactions(needs_review) WHERE is_deleted = 0 AND needs_review = 1;

CREATE INDEX IF NOT EXISTS idx_chat_created_at
    ON chat_messages(created_at);

-- -----------------------------------------------------------------------------
-- 7. Triggers (Auto-update updated_at)
-- -----------------------------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS trg_wallets_updated_at
AFTER UPDATE ON wallets
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE wallets SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trg_categories_updated_at
AFTER UPDATE ON categories
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE categories SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS trg_transactions_updated_at
AFTER UPDATE ON transactions
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE transactions SET updated_at = datetime('now') WHERE id = NEW.id;
END;

-- -----------------------------------------------------------------------------
-- 8. Views (Saldo dompet real-time, bebas drift)
-- -----------------------------------------------------------------------------
CREATE VIEW IF NOT EXISTS v_wallet_balances AS
SELECT
    w.id,
    w.name,
    w.type,
    w.initial_balance,
    w.icon,
    w.color,
    w.is_active,
    w.sort_order,
    w.initial_balance + COALESCE(SUM(
        CASE
            WHEN t.kind = 'income'   AND t.wallet_id = w.id        THEN  t.amount
            WHEN t.kind = 'expense'  AND t.wallet_id = w.id        THEN -t.amount
            WHEN t.kind = 'transfer' AND t.wallet_id = w.id        THEN -t.amount
            WHEN t.kind = 'transfer' AND t.target_wallet_id = w.id THEN  t.amount
            ELSE 0
        END
    ), 0) AS current_balance
FROM wallets w
LEFT JOIN transactions t
    ON t.is_deleted = 0
   AND (t.wallet_id = w.id OR t.target_wallet_id = w.id)
GROUP BY w.id;
