# AGENTS.md — Panduan Cepat untuk AI Agent

Selamat datang di repository **DompetAI** (AI Budget & Money Tracker PWA).

## Sebelum Menulis Kode
1. Baca [`SPEC.md`](SPEC.md) sebagai *single source of truth* (skema, API, validasi, UI/UX, arsitektur distribusi).
2. Baca [`PROGRESS.md`](PROGRESS.md) untuk melihat tahap mana yang sudah selesai dan tugas berikutnya.
3. Ikuti aturan keamanan, branching, dan ekosistem di [`WORKFLOW.md`](WORKFLOW.md).
4. Baca [`docs/DEPLOY_ECOSYSTEM.md`](docs/DEPLOY_ECOSYSTEM.md) bila menyentuh API client frontend, deployment Proxmox, Tailscale, Cloudflare, PWA, atau Android APK.
5. Baca [`docs/REVIEW_TAHAP1.md`](docs/REVIEW_TAHAP1.md) dan [`docs/REVIEW_TAHAP2.md`](docs/REVIEW_TAHAP2.md) untuk daftar bug Tahap 1–2 yang sudah diperbaiki dan checklist pencegahan agar tidak terulang di Tahap 3+.

## Fakta Teknis Penting (Jangan Dilanggar)
- Nominal uang (`amount`, `initial_balance`, `monthly_budget`) adalah **`INTEGER` (Rupiah penuh)**, bukan float.
- Saldo dompet dihitung dari view **`v_wallet_balances`** — jangan tambah kolom `balance` yang di-update manual.
- `categories` memakai **`UNIQUE(name, kind)`** karena `Lainnya` ada di `expense` dan `income`.
- Transaksi `transfer` wajib memiliki `wallet_id != target_wallet_id` dan `category_id IS NULL`. `transfer` tidak dihitung sebagai pemasukan/pengeluaran di `/api/summary`.
- Kategori transaksi `expense`/`income` wajib memiliki **`category.kind == tx.kind`** (dan `kind` kategori tidak boleh diubah bila masih dipakai transaksi aktif).
- Selalu aktifkan `PRAGMA foreign_keys = ON;`, `PRAGMA journal_mode = WAL;`, dan `PRAGMA busy_timeout = 5000;` pada koneksi SQLite **tulis** (`?mode=rwc`), dan gunakan **rollback on exception** (jangan `commit()` di `finally:`!). Koneksi `readonly=True` (`?mode=ro`) tidak boleh menjalankan `journal_mode = WAL` maupun `commit()`.
- Pada endpoint `PATCH` yang punya kolom nullable, gunakan **`payload.model_fields_set`** (bukan `if val is not None:`), dan validasi FK sebelum `UPDATE`.
- Validasi query `month` dengan regex **`^\d{4}-(0[1-9]|1[0-2])$`**, dan `tx_time` dengan **`^(?:[01]\d|2[0-3]):[0-5]\d$`**.
- Gunakan getter lazy di `backend/app/config.py` (jangan simpan snapshot `os.getenv` saat import). Untuk konfigurasi LLM runtime (URL, key, model chat/vision), selalu gunakan `get_effective_llm_config()` di `services/llm_config.py` (prioritas: SQLite `settings` → `.env`); **jangan pernah** mengembalikan raw API key dari `/api/settings/llm`.
- Gunakan **soft delete** (`is_deleted = 1` pada `transactions`, `is_active = 0` pada `categories`/`wallets`).
- Setiap klaim tes di `PROGRESS.md` wajib benar-benar memanggil & menguji endpoint tersebut (termasuk error case `400`/`401`/`409`/`422`), dan gunakan feature branch + PR sesuai `WORKFLOW.md §1`.
- Frontend wajib memanggil API lewat konfigurasi terpusat **`VITE_API_BASE_URL`** (default `""` / relative `/api`) agar berjalan mulus di mode 1-origin Proxmox PWA sekaligus mendukung build Android APK (Capacitor).
- Target ekosistem: **Proxmox LXC** (`LXC` di `<proxmox-node>`, live via Tailscale `https://dompet-ai.<your-tailnet>.ts.net/`) + **Cloudflare Tunnel/Access (`https://dompet.example.com`, Cloudflare Access + `APP_ACCESS_TOKEN`; APK via Tailscale / Service Token)** + **PWA (iPhone & Android)** & **Android APK (Capacitor)**.
- Jangan pernah commit `.env`, API key, token Cloudflare (`CLOUDFLARE_TUNNEL_TOKEN`, `CF-Access-Client-Secret`), key Tailscale, Android signing keystore (`*.jks`/`*.keystore`/`local.properties`), file `*.db`, binary `*.apk`/`*.aab`, atau gambar struk.
- Jangan gunakan `dangerouslySetInnerHTML` di frontend.
- Branch default remote GitHub saat ini adalah **`feat/initial`** (push langsung ke `main` terkena policy HTTP 403).

## Referensi Visual
- Mockup UI/UX lengkap tersedia di [`docs/mockup_uiux.html`](docs/mockup_uiux.html).
