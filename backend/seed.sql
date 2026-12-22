-- =============================================================================
-- DompetAI — Seed Data Awal (Idempotent: aman dijalankan berulang kali)
-- =============================================================================

PRAGMA foreign_keys = ON;

INSERT OR IGNORE INTO settings (key, value) VALUES
    ('schema_version', '2'),
    ('currency', 'IDR'),
    ('default_theme', 'dark'),
    ('timezone', 'Asia/Jakarta');

-- Dompet Default Indonesia
INSERT OR IGNORE INTO wallets (name, type, initial_balance, icon, color, sort_order) VALUES
    ('QRIS',    'ewallet', 0, 'qr-code',         '#6366f1', 1),
    ('Mandiri', 'bank',    0, 'landmark',        '#3b82f6', 2),
    ('BRImo',   'bank',    0, 'landmark',        '#0ea5e9', 3),
    ('GoPay',   'ewallet', 0, 'wallet',          '#10b981', 4),
    ('Cash',    'cash',    0, 'banknote',        '#22c55e', 5);

-- Kategori Expense (Total budget aktif = Rp 3.450.000)
INSERT OR IGNORE INTO categories (name, kind, monthly_budget, icon, color, sort_order) VALUES
    ('Makan & Minum', 'expense', 1500000, 'utensils',      '#10b981', 1),
    ('Ngopi',         'expense',  350000, 'coffee',        '#f59e0b', 2),
    ('Transport',     'expense',  600000, 'car',           '#6366f1', 3),
    ('Tagihan',       'expense',  500000, 'receipt',       '#0ea5e9', 4),
    ('Belanja',       'expense',  500000, 'shopping-bag',  '#ec4899', 5),
    ('Lainnya',       'expense',       0, 'circle',        '#94a3b8', 99);

-- Kategori Income
INSERT OR IGNORE INTO categories (name, kind, monthly_budget, icon, color, sort_order) VALUES
    ('Gaji',    'income', 0, 'briefcase', '#10b981', 1),
    ('Bonus',   'income', 0, 'gift',      '#22c55e', 2),
    ('Lainnya', 'income', 0, 'circle',    '#94a3b8', 99);
