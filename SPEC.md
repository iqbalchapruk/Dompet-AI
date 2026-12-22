# SPEC.md — DompetAI (AI Budget & Money Tracker v2)

Aplikasi web PWA *mobile-first* untuk pencatatan keuangan pribadi berbasis AI (chat natural bahasa Indonesia, voice input, dan scan struk/bukti QRIS), dirancang untuk deployment self-hosted di **Proxmox LXC** (via **Tailscale HTTPS** dan/atau **Cloudflare Tunnel + Access**) serta akses multi-platform melalui **Mobile Web App (PWA iPhone & Android)** dan **Android APK (Capacitor)**.

> Referensi desain visual: [`docs/mockup_uiux.html`](docs/mockup_uiux.html)  
> Panduan ekosistem & deploy: [`docs/DEPLOY_ECOSYSTEM.md`](docs/DEPLOY_ECOSYSTEM.md)  
> Skema database aktif: [`backend/schema.sql`](backend/schema.sql)  
> Seed data awal: [`backend/seed.sql`](backend/seed.sql)  
> System prompt LLM: [`backend/prompts/parser_prompt.txt`](backend/prompts/parser_prompt.txt)

---

## 1. Tech Stack & Struktur Monorepo

```text
dompet-ai/
├── backend/
│   ├── prompts/
│   │   └── parser_prompt.txt     # System prompt ekstraksi JSON (expense/income/transfer)
│   ├── schema.sql                # Skema SQLite v2 (hardened + view saldo)
│   ├── seed.sql                  # Seed data idempotent (dompet & kategori ID)
│   ├── .env.example              # Template konfigurasi environment
│   ├── requirements.txt          # (Tahap 1) FastAPI, uvicorn, pydantic, openai, python-multipart
│   └── app/                      # (Tahap 1) Kode aplikasi FastAPI
├── frontend/                     # (Tahap 3) React (Vite) + Tailwind CSS + Lucide + PWA (+ Tahap 5 Capacitor APK)
├── deploy/                       # (Tahap 4) Konfigurasi Proxmox LXC: docker-compose.yml, Caddyfile
├── docs/
│   ├── DEPLOY_ECOSYSTEM.md       # Panduan Proxmox LXC, Tailscale, Cloudflare, PWA & APK
│   ├── mockup_uiux.html          # Referensi UI/UX mobile-first
│   └── SPEC_v1_original.md       # Arsip spesifikasi awal sebelum perbaikan
├── AGENTS.md                     # Panduan singkat untuk agent AI berikutnya
├── PROGRESS.md                   # Pelacak progres & status fitur
├── WORKFLOW.md                   # Alur kerja aman (branch, commit, ekosistem, keamanan)
└── SPEC.md                       # Dokumen ini (single source of truth)
```

---

## 2. Keputusan Desain & Perbaikan dari v1

1. **Nominal uang menggunakan `INTEGER` (Rupiah penuh):** Menghindari bug *floating-point rounding* pada `REAL`.
2. **Perbaikan `UNIQUE(name, kind)` pada `categories`:** Di v1 `name` dibuat `UNIQUE` global sehingga `Lainnya` untuk `expense` dan `income` bentrok saat seeding.
3. **Saldo dompet dihitung lewat VIEW `v_wallet_balances`:** Tidak ada kolom `balance` yang rawan tidak sinkron saat transaksi diedit/dihapus/transfer.
4. **Dukungan `transfer` penuh:** Baik di `CHECK` constraint SQL (`wallet_id != target_wallet_id`, `category_id IS NULL`) maupun di `parser_prompt.txt`.
5. **Soft delete (`is_deleted = 1`) pada `transactions`:** Mendukung fitur *Undo* dan audit, sementara `is_active = 0` dipakai untuk menonaktifkan kategori/dompet tanpa memutus `FOREIGN KEY`.
6. **Persistensi riwayat chat (`chat_messages`):** Percakapan tidak hilang saat halaman di-refresh.
7. **Target budget bulanan dinamis:** Dihitung dari `SUM(monthly_budget)` kategori `expense` aktif (seed default: **Rp 3.450.000**, bukan angka statis Rp 3.500.000).
8. **Daftar dompet konsisten:** Menggunakan 5 dompet default (`QRIS`, `Mandiri`, `BRImo`, `GoPay`, `Cash`) — UI tidak menggabungkan nama secara hardcode.

---

## 3. Aturan Koneksi SQLite (Wajib di Backend)

Setiap koneksi database baru **wajib** menjalankan:

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA busy_timeout = 5000;
```

- Gunakan **database transaction** (`BEGIN ... COMMIT / ROLLBACK`) saat menyimpan `chat_messages` + satu atau beberapa `transactions` hasil parsing AI.
- Saat menjalankan `schema.sql` dan `seed.sql` pada startup, keduanya bersifat *idempotent* (`CREATE ... IF NOT EXISTS`, `INSERT OR IGNORE`).

---

## 4. Kontrak API Backend (FastAPI)

> Jika `APP_ACCESS_TOKEN` di `.env` diisi (wajib saat diekspos melalui Cloudflare Tunnel), semua endpoint `/api/*` (kecuali `/api/health`) wajib menyertakan header `Authorization: Bearer <token>`.

| Method | Endpoint | Deskripsi |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Status server, versi skema DB, dan status konfigurasi LLM termasuk `llm.source` (`"db" \| "env" \| "none"`, tanpa membocorkan API key). |
| `GET` | `/api/settings/llm` | Mengambil konfigurasi LLM aktif (`base_url`, `llm_model`, `vision_model`, `has_api_key`, `api_key_masked`, `source`, `has_db_overrides`). Raw API key **tidak** pernah dikembalikan. |
| `PUT` | `/api/settings/llm` | Menyimpan override konfigurasi LLM ke tabel `settings` (validasi skema `http://`/`https://`; kolom `api_key` kosong mempertahankan key lama; dukung `clear_api_key`). |
| `DELETE` | `/api/settings/llm` | Menghapus semua override LLM dari DB sehingga kembali memakai `.env`. |
| `POST` | `/api/settings/llm/test` | Menguji koneksi ke provider LLM (`ok`, `model`, `base_url`, `latency_ms`, `reply`/`error`) tanpa membocorkan API key. |
| `GET` | `/api/chat/messages` | Query: `limit=50&before_id=&source=`. Mengambil riwayat chat beserta transaksi terkait. |
| `POST` | `/api/chat/parse` | Body: `{ "message": string, "source": "chat" \| "voice" }`. Validasi pesan, panggil LLM JSON mode, simpan `chat_messages` + `transactions`, return `{ user_message, assistant_message, transactions, reply }`. |
| `POST` | `/api/receipt/parse` | `multipart/form-data` (`file`: image `jpeg`/`png`/`webp`, maks `MAX_RECEIPT_SIZE_MB`). Ekstrak via Vision LLM (gambar **tidak** disimpan ke disk secara default demi privasi), tandai `needs_review = 1`, simpan DB, return `{ user_message, assistant_message, transactions, reply }`. |
| `GET` | `/api/transactions` | Query: `month=YYYY-MM&category_id=&wallet_id=&kind=&needs_review=&limit=&offset=`. List transaksi aktif (`is_deleted = 0`). |
| `POST` | `/api/transactions` | Input manual transaksi (`expense` / `income` / `transfer`). |
| `PATCH` | `/api/transactions/{id}` | Edit manual transaksi (validasi lintas kolom sama dengan SQL `CHECK`). Bisa menghapus flag `needs_review = 0`. |
| `DELETE` | `/api/transactions/{id}` | Soft delete (`is_deleted = 1, deleted_at = datetime('now')`). |
| `POST` | `/api/transactions/{id}/restore` | Mengembalikan transaksi yang baru saja di-soft-delete (*Undo*). |
| `GET` | `/api/summary` | Query: `month=YYYY-MM`. Return `total_income`, `total_expense`, `total_budget`, `remaining_budget`, `net`, dan `by_category` (`id`, `name`, `icon`, `color`, `spent`, `budget`, `percent`). **Catatan:** `transfer` tidak dihitung sebagai income/expense. |
| `GET` | `/api/categories` | Query: `kind=&include_inactive=false`. List kategori. |
| `POST` | `/api/categories` | Tambah kategori baru. |
| `PATCH` | `/api/categories/{id}` | Edit nama, budget, icon, warna, atau `is_active`. |
| `DELETE` | `/api/categories/{id}` | Soft delete (`is_active = 0`) agar histori transaksi tetap utuh. |
| `GET` | `/api/wallets` | Query: `include_inactive=false`. List dompet dari view `v_wallet_balances` (mengembalikan `initial_balance` dan `current_balance`). |
| `POST` | `/api/wallets` | Tambah dompet baru. |
| `PATCH` | `/api/wallets/{id}` | Edit nama, tipe, `initial_balance`, icon, warna, atau `is_active`. |
| `DELETE` | `/api/wallets/{id}` | Soft delete (`is_active = 0`). |

---

## 5. Validasi Output LLM & Keamanan

1. **Parsing defensif:** Strip markdown code fence (`` ```json ... ``` ``) jika LLM mengembalikannya, lalu validasi dengan Pydantic.
2. **Normalisasi nilai:**
   - `amount` harus integer `> 0`. Jika tidak valid, lewati item dan beri penjelasan di `reply`.
   - Cocokkan `category` dan `wallet` secara *case-insensitive* terhadap daftar aktif di DB. Jika `category` tidak ditemukan untuk `expense`/`income`, fallback ke `Lainnya` dan set `needs_review = 1`.
   - Jika `wallet` tidak disebut (`null`) pada `expense`/`income`, tetap simpan dengan `wallet_id = NULL` dan `needs_review = 1`.
   - Untuk `transfer`, jika `wallet_id` atau `target_wallet_id` kosong atau sama, **jangan** insert ke DB — minta klarifikasi di `reply`.
3. **Upload Struk:** Validasi MIME type (`image/jpeg`, `image/png`, `image/webp`) + ukuran file maks 5 MB.
4. **Frontend safety:** Tidak menggunakan `dangerouslySetInnerHTML`. Semua render teks chat dan catatan melalui escaping bawaan React.
5. **Web Speech API fallback:** Jika browser tidak mendukung `SpeechRecognition`/`webkitSpeechRecognition` (`id-ID`), tampilkan toast/pesan ramah dan sembunyikan/nonaktifkan tombol mic.

---

## 6. Standar UI/UX (Acuan `docs/mockup_uiux.html`)

- **3 Tab Bawah:** `Chat AI`, `Dashboard`, `Dompet`.
- **Header:** Logo DompetAI, status koneksi backend/AI (`GET /api/health`), **pemilih bulan** (mengirim `?month=YYYY-MM`), tombol **Dark/Light mode**.
- **Tab Chat AI:**
  - Mini summary bar (pengeluaran bulan aktif & sisa budget dinamis).
  - Bubble chat user & bot + **kartu transaksi hasil AI** dengan tombol cepat **Edit**, **Hapus (Undo)**, dan badge `Perlu dicek` jika `needs_review = 1`.
  - Quick suggestion chips, tombol kamera/upload struk, input teks, tombol mic (Web Speech API), tombol kirim.
- **Tab Dashboard:**
  - Card sisa budget bulanan (dinamis dari `SUM(monthly_budget)`), progress bar, total pemasukan & pengeluaran.
  - Progress bar budget per kategori (berubah warna saat >= 80% kuning, >= 100% merah).
  - Riwayat transaksi terbaru dengan filter sederhana & tombol `+ Tambah Manual`.
- **Tab Dompet:**
  - Daftar dompet aktif dengan `current_balance` dari `v_wallet_balances`.
  - Tombol `+ Tambah` (modal tambah/edit dompet & saldo awal).

---

## 7. Arsitektur Deployment & Distribusi Multi-Platform

Detail lengkap tersedia di [`docs/DEPLOY_ECOSYSTEM.md`](docs/DEPLOY_ECOSYSTEM.md).

- **Host self-hosted:** **Proxmox unprivileged LXC** menjalankan reverse proxy 1-origin (**Caddy / Nginx**) di `127.0.0.1:8080`:
  - `/*` → `frontend/dist/` (SPA fallback)
  - `/api/*` → FastAPI (`127.0.0.1:8000`) + SQLite WAL di volume persisten `/data/money_tracker.db`.
- **Jalur akses HTTPS (tanpa port-forwarding router):**
  - **Tailscale HTTPS** (`tailscale serve --bg 8080`): akses privat di dalam tailnet (`https://<hostname>.<tailnet>.ts.net`).
  - **Cloudflare Tunnel (`cloudflared`) + Cloudflare Access (`https://dompet.example.com`, zone `example.com`):** akses publik lewat domain sendiri dengan kebijakan *default-deny* (**Allow** untuk browser, **Service Auth** via Service Token untuk API/APK non-browser). Wajib mengaktifkan `APP_ACCESS_TOKEN` di backend; APK mengakses lewat **Tailscale HTTPS** atau **Service Token (`Service Auth`)**.
- **LLM Provider (OpenAI-compatible SDK):** gateway pribadi **`https://generativelanguage.googleapis.com/v1beta/openai/`** (dikonfigurasi lewat `OPENAI_BASE_URL` dan `OPENAI_API_KEY` di `backend/.env`, timeout `LLM_TIMEOUT_SECONDS=30`; key wajib di luar repo).
- **Distribusi klien (1 codebase frontend):**
  - **PWA (iPhone & Android):** `vite-plugin-pwa`, default mode 1-origin memanggil relative `/api`.
  - **Android APK (Capacitor):** membungkus `frontend/dist/`, mendukung cross-origin via `VITE_API_BASE_URL` dan penambahan origin Capacitor (`https://localhost`, `capacitor://localhost`) di `CORS_ORIGINS`.
- **Kontrak API client frontend (wajib diterapkan di Tahap 3):**
  - Gunakan helper API terpusat yang membaca `import.meta.env.VITE_API_BASE_URL || ""` (default relative `/api`).
  - Dukung pengiriman header `Authorization: Bearer <APP_ACCESS_TOKEN>` bila autentikasi backend diaktifkan (serta slot konfigurasi URL/header opsional untuk mode APK di balik Cloudflare Access).
