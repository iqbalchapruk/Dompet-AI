# SPEC.md — AI Budget & Money Tracker (Rolly Style)

Aplikasi web PWA *mobile-first* untuk pencatatan keuangan pribadi berbasis AI (chat natural bahasa Indonesia, voice input, dan scan struk/bukti QRIS).

## 1. Tech Stack & Struktur Monorepo

- `/backend`: Python 3.11+, FastAPI, SQLite (`sqlite3` atau SQLAlchemy), OpenAI SDK (kompatibel dengan cloud API maupun server lokal seperti `llama.cpp` / `freellmapi`).
- `/frontend`: React (Vite) + Tailwind CSS + Lucide Icons + PWA (`vite-plugin-pwa`).
- Desain UI/UX: Mengacu pada `mockup_uiux.html` (mobile-first, 3 tab bawah: **Chat AI**, **Dashboard**, **Dompet**, dukungan **Dark/Light mode**).

## 2. Skema Database (`backend/schema.sql`)

```sql
CREATE TABLE IF NOT EXISTS wallets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,          -- contoh: QRIS, Mandiri, BRImo, GoPay, OVO, Cash
    type TEXT DEFAULT 'ewallet',        -- bank | ewallet | cash | card
    balance REAL DEFAULT 0,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,          -- contoh: Makan & Minum, Ngopi, Transport, Olahraga, Tagihan
    kind TEXT NOT NULL CHECK(kind IN ('expense', 'income')),
    monthly_budget REAL DEFAULT 0,      -- 0 = tanpa batas
    icon TEXT DEFAULT 'circle',
    color TEXT DEFAULT '#6366f1'
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tx_date TEXT NOT NULL,              -- format ISO: YYYY-MM-DD
    tx_time TEXT,                       -- format HH:MM (opsional)
    kind TEXT NOT NULL CHECK(kind IN ('expense', 'income', 'transfer')),
    amount REAL NOT NULL,
    category_id INTEGER,
    wallet_id INTEGER,
    target_wallet_id INTEGER,           -- hanya jika kind = 'transfer'
    merchant TEXT,
    note TEXT,
    source TEXT DEFAULT 'chat',         -- chat | voice | receipt | manual
    raw_input TEXT,                     -- teks asli / nama file struk untuk audit
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (category_id) REFERENCES categories(id),
    FOREIGN KEY (wallet_id) REFERENCES wallets(id),
    FOREIGN KEY (target_wallet_id) REFERENCES wallets(id)
);

CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(tx_date);
CREATE INDEX IF NOT EXISTS idx_tx_category ON transactions(category_id);
```

### Seed Data Awal (Default Indonesia)
- **Wallets:** `QRIS`, `Mandiri`, `BRImo`, `GoPay`, `Cash`
- **Categories:**
  - Expense: `Makan & Minum` (budget 1.500.000), `Ngopi` (350.000), `Transport` (600.000), `Tagihan` (500.000), `Belanja` (500.000), `Lainnya` (0)
  - Income: `Gaji`, `Bonus`, `Lainnya`

## 3. System Prompt LLM (`backend/prompts/parser_prompt.txt`)

```text
Kamu adalah asisten pencatat keuangan pribadi bergaya santai dan jenaka.
Tugasmu: ekstrak semua transaksi dari pesan user atau gambar struk menjadi JSON valid sesuai skema berikut. Tanpa teks tambahan di luar JSON.

Aturan:
- Hari ini: {{CURRENT_DATE}} ({{CURRENT_TIME}}). Gunakan jika tanggal tidak disebut.
- Pahami singkatan Indonesia: "rb"/"k" = x1.000, "jt" = x1.000.000 (contoh: 25rb = 25000, 1.5jt = 1500000).
- Jika ada lebih dari satu transaksi dalam satu pesan, pisahkan sebagai item terpisah di array "transactions".
- Cocokkan "category" hanya dari daftar ini: {{CATEGORIES}}.
- Cocokkan "wallet" hanya dari daftar ini: {{WALLETS}}. Jika tidak disebut, isi null.
- Jika pesan bukan transaksi melainkan pertanyaan/sapaan, kosongkan array "transactions" dan jawab di field "reply".
- "reply" maksimal 1-2 kalimat santai bahasa Indonesia (konfirmasi singkat + komentar ringan bila perlu).

Format JSON wajib:
{
  "transactions": [
    {
      "tx_date": "YYYY-MM-DD",
      "kind": "expense",
      "amount": 25000,
      "category": "Ngopi",
      "wallet": "QRIS",
      "merchant": "Kopi",
      "note": "beli kopi"
    }
  ],
  "reply": "Sip, kopi 25rb via QRIS sudah dicatat!"
}
```

## 4. Kontrak API Backend (FastAPI)

| Method | Endpoint | Deskripsi |
| :--- | :--- | :--- |
| `POST` | `/api/chat/parse` | Input `{ "message": string }`. Parsing via LLM (JSON mode), simpan ke DB, return `{ transactions, reply }`. |
| `POST` | `/api/receipt/parse` | Input `multipart/form-data` (image). Ekstrak via Vision LLM, simpan ke DB, return `{ transactions, reply }`. |
| `GET` | `/api/transactions` | Query: `month=YYYY-MM&category_id=&wallet_id=`. List transaksi. |
| `PATCH` | `/api/transactions/{id}` | Edit manual transaksi. |
| `DELETE` | `/api/transactions/{id}` | Hapus transaksi. |
| `GET` | `/api/summary` | Query: `month=YYYY-MM`. Return `total_income`, `total_expense`, `net`, `by_category` (`spent`, `budget`, `percent`). |
| `GET/POST/PATCH` | `/api/categories` | Kelola kategori & batas budget bulanan. |
| `GET/POST/PATCH` | `/api/wallets` | Kelola dompet & saldo. |

## 5. Konfigurasi Environment (`backend/.env.example`)

```env
OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
OPENAI_API_KEY=your_api_key_here
LLM_MODEL=gemini-2.5-flash
VISION_MODEL=gemini-2.5-flash
DATABASE_URL=sqlite:///./data/money_tracker.db
```

## 6. Prompt Instruksi untuk Antigravity

> "Baca `SPEC.md` dan gunakan desain visual dari `mockup_uiux.html`. Bangun proyek monorepo `/backend` (FastAPI + SQLite + seed data) dan `/frontend` (React Vite + Tailwind CSS + PWA). Pastikan input chat mendukung teks, tombol mic (Web Speech API), dan upload foto struk. Sediakan script verifikasi build setelah selesai."