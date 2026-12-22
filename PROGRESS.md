# PROGRESS.md — DompetAI

Pelacak progres pengerjaan lintas-sesi dan lintas-agent.  
**Aturan:** Setiap agent yang menyelesaikan tugas wajib memperbarui status checkbox, tanggal, dan catatan singkat di bagian **Log Perubahan**.

---

## Ringkasan Status

- **Tahap aktif:** `Tahap 4 — Live via Tailscale HTTPS` ✅ (`https://dompet-ai.<your-tailnet>.ts.net/` + Pengaturan AI/LLM runtime aktif di server)
- **Tahap berikutnya:** `Cloudflare Tunnel/Access (https://dompet.example.com) & Tahap 5 — Android APK (Capacitor)`
- **Versi skema DB:** `v2` (`backend/schema.sql`)

---

## Checklist Milestone

### Tahap 0 — Spesifikasi, Skema & Workflow (Selesai)
- [x] Audit `SPEC_v1_original.md` dan `docs/mockup_uiux.html`
- [x] Perbaiki skema SQLite (`backend/schema.sql` v2):
  - [x] Ganti `REAL` menjadi `INTEGER` untuk nominal Rupiah
  - [x] Perbaiki `UNIQUE(name, kind)` pada `categories` (bug bentrok `Lainnya`)
  - [x] Tambah `CHECK` constraints lintas kolom (`transfer`, `amount > 0`, format tanggal/waktu)
  - [x] Tambah view `v_wallet_balances` (saldo real-time bebas drift)
  - [x] Tambah tabel `chat_messages` & `settings`
  - [x] Tambah soft delete (`is_deleted` / `is_active`) dan trigger `updated_at`
- [x] Buat seed data idempotent (`backend/seed.sql`)
- [x] Perbarui `backend/prompts/parser_prompt.txt` (dukungan `transfer`, `target_wallet`, `tx_time`, validasi nominal)
- [x] Perbarui `SPEC.md` ke v2
- [x] Buat `WORKFLOW.md`, `AGENTS.md`, `README.md`, `.gitignore`, dan `backend/.env.example`
- [x] Verifikasi skema SQLite + uji constraint negatif & positif
- [x] Publikasi ke GitHub (`iqbalchapruk/Dompet-AI`, public, default branch `main`, fresh 1-commit history)
- [x] Sinkronisasi ekosistem **Proxmox LXC + Tailscale HTTPS + Cloudflare Tunnel/Access + PWA & Capacitor APK** di seluruh dokumentasi (`docs/DEPLOY_ECOSYSTEM.md`, `WORKFLOW.md`, `SPEC.md`, `AGENTS.md`, `README.md`, `.env.example`, `.gitignore`)

### Tahap 1 — Fondasi Backend & CRUD API (`/backend`)
- [x] Siapkan CI GitHub Actions: job `security-guard` (guard file terlarang) aktif sejak awal; job backend (`pytest`) otomatis berjalan setelah `backend/requirements.txt` + `backend/app/` tersedia (`.github/workflows/ci.yml`)
- [x] Buat `backend/requirements.txt` & struktur `backend/app/`
- [x] Setup koneksi SQLite dengan `PRAGMA foreign_keys = ON`, `WAL`, `busy_timeout = 5000`
- [x] Auto-init `schema.sql` & `seed.sql` saat startup (idempotent)
- [x] Implementasi `GET /api/health`
- [x] Implementasi CRUD `/api/wallets` (membaca saldo dari `v_wallet_balances`)
- [x] Implementasi CRUD `/api/categories` (termasuk soft delete)
- [x] Implementasi CRUD `/api/transactions` (termasuk `transfer`, soft delete, `restore`)
- [x] Implementasi `GET /api/summary?month=YYYY-MM` (kecualikan `transfer` dari income/expense)
- [x] Tulis unit/integration test (`pytest`) untuk semua endpoint & edge case
- [x] Verifikasi `pytest` lulus 100% (29 tes: database rollback/readonly, auth Bearer, health + placeholder key, wallets + saldo `v_wallet_balances`, categories + proteksi ubah `kind`, transactions + null clearing + FK + filter, summary bulanan + kategori nonaktif)
- [x] Review & hardening Tahap 1 selesai (lihat [`docs/REVIEW_TAHAP1.md`](docs/REVIEW_TAHAP1.md))

### Tahap 2 — Integrasi AI Parsing & Vision OCR (`/backend`)
- [x] Service LLM OpenAI-compatible (`services/llm_parser.py`) — klien injectable, default pakai SDK OpenAI-compatible (teks & Vision)
- [x] Parsing defensif (strip markdown fence + validasi Pydantic + fallback `Lainnya` + `needs_review`)
- [x] Implementasi `GET /api/chat/messages` & `POST /api/chat/parse` (dukung `source: chat|voice`)
- [x] Implementasi `POST /api/receipt/parse` (validasi MIME & ukuran file maks 5 MB, tanpa simpan gambar ke disk, `needs_review=1`)
- [x] Opsional: middleware auth `APP_ACCESS_TOKEN` jika diisi di `.env` (teruji di `test_auth.py`, `secrets.compare_digest`)
- [x] Tulis test dengan mock LLM response (normal, multi-transaksi, transfer, wallet null, JSON rusak, non-transaksi) + tes unit service & validasi MIME/ukuran receipt

### Tahap 3 — Frontend PWA Mobile-First (`/frontend`)
- [x] Scaffold React (Vite) + Tailwind CSS + Lucide Icons + `vite-plugin-pwa`
- [x] Layout mobile-first 3 tab (`Chat AI`, `Dashboard`, `Dompet`) + Dark/Light mode
- [x] Header dengan indikator status `/api/health` & pemilih bulan (`YYYY-MM`) + pengaturan koneksi
- [x] Tab `Chat AI`: riwayat dari DB, mini summary bar, quick chips, upload struk (JPEG/PNG/WebP ≤ 5 MB), mic (Web Speech API + fallback), kartu transaksi dengan tombol Edit/Hapus/Undo & badge `Perlu dicek`
- [x] Tab `Dashboard`: sisa budget dinamis (`SUM(monthly_budget)`), progress per kategori (hijau/kuning/merah), riwayat terbaru + filter + modal tambah/edit manual
- [x] Tab `Dompet`: list saldo dari `v_wallet_balances` + modal tambah/edit/nonaktifkan dompet & saldo awal
- [x] Konfigurasi API client terpusat (`VITE_API_BASE_URL`, default relative `/api`) & dukungan header `Authorization: Bearer <token>` opsional agar siap untuk PWA 1-origin maupun APK
- [x] Pengaturan AI/LLM runtime di aplikasi (`GET/PUT/DELETE /api/settings/llm` & `POST /api/settings/llm/test` — Base URL, API key dimask, Model Chat/Vision, Tes Koneksi, Reset ke `.env`)
- [x] Fix layar blank hitam (`import WalletModal` di `App.jsx` & meta `mobile-web-app-capable`)
- [x] Pastikan tidak ada `dangerouslySetInnerHTML`

### Tahap 4 — Verifikasi End-to-End & Deploy (Proxmox + Tailscale + Cloudflare)

#### 4.1 Verifikasi lokal (pra-deploy)
- [x] Script verifikasi build (`scripts/verify.sh`)
- [x] Jalankan test backend (`pytest`) & build frontend (`npm run build`); CI (`security-guard` + backend + frontend) hijau
- [ ] Uji alur lengkap di browser mobile viewport (chat, transfer, voice fallback, upload struk, ganti bulan, refresh halaman)

#### 4.2 Provisioning LXC di Proxmox (pelaksana: **@hermes** — lihat [`docs/HANDOFF_HERMES_TAHAP4.md`](docs/HANDOFF_HERMES_TAHAP4.md))
- [x] Buat **unprivileged LXC** (`LXC` di `<proxmox-node>`, Ubuntu 24.04, 2 vCPU, 2 GB RAM, 10 GB disk, IP statis LAN `<lxc-ip>`)
- [x] Jalankan `sudo bash deploy/deploy.sh` (exit 0; Docker 29.10 + Compose terpasang, kedua image ter-build, `APP_ACCESS_TOKEN` dibuat otomatis, cron backup harian terpasang)
- [x] Gabungkan tailnet (`tailscale up`) & catat hostname `https://dompet-ai.<your-tailnet>.ts.net/` (IP Tailscale `<tailscale-ip>`)
- [x] Jadwalkan snapshot/backup LXC Proxmox harian (`/usr/local/sbin/dompet-ai-daily-snapshot.sh` di `<proxmox-node>`, cron `0 4 * * *`, snapshot baseline `104/daily` dibuat `2026-12-22T17:58:48+07:00`)

#### 4.3 Deploy stack 1-origin + jalur Tailscale
- [x] Siapkan konfigurasi `deploy/` (`docker-compose.yml`, `Caddyfile`, `deploy.sh`, `backup_sqlite.sh`, `.env.example`) dan `Dockerfile` backend/frontend (lihat [`docs/DEPLOY_ECOSYSTEM.md`](docs/DEPLOY_ECOSYSTEM.md))
- [x] Verifikasi `GET /api/health` sehat di `http://127.0.0.1:8080` dalam LXC (`{"status":"ok","llm":{"configured":true,...}}`)
- [x] Aktifkan akses privat via `tailscale serve --bg 8080` HTTPS (`https://dompet-ai.<your-tailnet>.ts.net/`, tailnet-only → `127.0.0.1:8080`)

#### 4.4 Jalur Cloudflare — `https://dompet.example.com` (Cloudflare selesai via Antigravity MCP; bind LAN LXC oleh **@hermes**)
- [x] Tambahkan rute ingress **`dompet.example.com` → `http://<lxc-ip>:8080`** pada shared tunnel sehat **`shared cloudflare tunnel`** (`<tunnel-id>`) + DNS CNAME proxied `dompet.example.com` → `<tunnel-id>.cfargotunnel.com` (tanpa perlu `cloudflared` tambahan di LXC)
- [x] Buat reusable policy **Cloudflare Access** `DompetAI Owner Allow` (`allow` hanya `owner@example.com`) + aplikasi self-hosted `DompetAI` (`dompet.example.com`, *default-deny*, `http_only_cookie_attribute: true`); *(opsional nanti: policy **Service Auth** bila APK Android lewat `dompet.example.com`)*
- [ ] Pastikan **HSTS level zone (`includeSubdomains`) hanya diaktifkan SETELAH `dompet.example.com` sehat di HTTPS** — HSTS zona berlaku untuk semua subdomain
- [x] Aktifkan `APP_ACCESS_TOKEN` di `deploy/.env` LXC (pertahanan berlapis untuk jalur `/api/*`)

#### 4.5 Secret & operasional
- [x] Simpan secret **di luar repo** (izin 600 di LXC `/opt/dompet-ai/deploy/.env`): `APP_ACCESS_TOKEN` ✅, API key LLM ✅ *(tidak butuh `CLOUDFLARE_TUNNEL_TOKEN` di LXC karena memakai shared `shared cloudflare tunnel`)*
- [x] Pasang cron backup harian SQLite (`sqlite3 .backup`, `03:00`, retensi 14 hari)

#### 4.6 E2E & go-live
- [ ] Uji install PWA di **iPhone (Safari)** & **Android (Chrome)** via HTTPS (Jalur A & Jalur B)
- [ ] Verifikasi E2E produksi: login Cloudflare Access → dashboard tampil di `https://dompet.example.com`; APK via Tailscale HTTPS atau Service Token
- [ ] Audit keamanan akhir (tidak ada `.env`, secret LLM/Cloudflare/Tailscale, keystore Android, atau file `.db` ter-commit; Cloudflare Access *default-deny* aktif; tidak ada port-forwarding publik di router rumah)

### Tahap 5 — Build APK Android (Capacitor) & Akses Multi-Platform
- [ ] Konfigurasi `VITE_API_BASE_URL` & `CORS_ORIGINS` (`https://localhost`, `capacitor://localhost`)
- [ ] Inisialisasi Capacitor di `/frontend` membungkus build `dist/`
- [ ] Integrasi plugin native (kamera/galeri & Speech Recognition)
- [ ] Build & uji `.apk` di Android (via Tailscale HTTPS dan/atau `https://dompet.example.com` dengan Cloudflare Service Token `Service Auth`)

---

## Log Perubahan

| Tanggal (UTC) | Branch / Commit | Pelaku | Ringkasan |
| :--- | :--- | :--- | :--- |
| 2026-12-22 | `feat/initial` (init) | Antigravity | Inisialisasi repo, perbaikan skema SQLite v2, pembaruan `SPEC.md` & `parser_prompt.txt`, pembuatan `PROGRESS.md`, `WORKFLOW.md`, dan `AGENTS.md`. |
| 2026-12-22 | `feat/initial` | Antigravity | Tambah panduan deployment Proxmox LXC + Tailscale HTTPS (kini diperluas ke `docs/DEPLOY_ECOSYSTEM.md`) & opsi Capacitor APK di `PROGRESS.md`. |
| 2026-12-22 | `feat/initial` | Antigravity | Sinkronisasi seluruh dokumentasi & workflow untuk ekosistem Proxmox LXC, Tailscale HTTPS, Cloudflare Tunnel/Access, PWA (iPhone & Android), dan Android APK (Capacitor). |
| 2026-12-22 | `feat/initial` | Antigravity | Tetapkan hostname produksi Cloudflare `https://dompet.example.com` (zone `example.com`) dan model proteksi final (Cloudflare Access Zero Trust + `APP_ACCESS_TOKEN`; APK via Tailscale atau Service Token). |
| 2026-12-22 | `feat/initial` | Hermes (profil default) | Perbaikan temuan: tambah CI GitHub Actions (`.github/workflows/ci.yml` — job `security-guard` aktif sekarang; `pytest` & `npm build` auto-skip sampai kode ada). Restructure Tahap 4 menjadi sub-tahap 4.1–4.6: provisioning LXC via @hermes, jalur Cloudflare via @network-manager, koordinasi audit example.com (HSTS F1 setelah domain sehat), secret management, E2E go-live. Koreksi inkonsistensi branch di log (inisialisasi di `feat/initial`). |
| 2026-12-22 | `feat/initial` | Hermes (profil default) | Perluas `WORKFLOW.md`: peta tanggung jawab lintas-bot (PVE→@hermes, Cloudflare→@network-manager, GitHub→@application-manager), detail provisioning LXC, handoff Cloudflare + koordinasi audit, aturan CI dalam alur kerja. |
| 2026-12-22 | `feat/initial` | Hermes (profil default) | Selesaikan **Tahap 1 — Fondasi Backend & CRUD API**: `backend/requirements.txt`, `backend/app/` (config, database, auth, schemas, main + routers health/wallets/categories/transactions/summary), koneksi SQLite WAL + `init_db` idempotent, soft-delete & restore, saldo via `v_wallet_balances`. Tambah 14 unit/integration tes `pytest` (lulus 100% lokal) + fixture reset-DB per tes. Job CI backend kini berjalan (pytest aktif, bukan auto-skip). |
| 2026-12-22 | `fix/tahap1-backend-review` | Antigravity | Audit & perbaiki seluruh temuan Tahap 1 (`docs/REVIEW_TAHAP1.md`): fix rollback & readonly `database.py`, `PATCH` null clearing (`model_fields_set`) + validasi FK `400`, kecocokan `category.kind` vs `tx.kind`, regex `month`/`tx_time`, strip nama, lazy `config.py`, `compare_digest` auth, `lifespan`, hapus wildcard CORS fallback. Perluas tes menjadi **29 pytest** (termasuk `/api/summary`, saldo `v_wallet_balances`, `auth`, dan `database` rollback/readonly). |
| 2026-12-22 | `feat/tahap2-ai-parsing-ocr` | Hermes (profil default) | Selesaikan **Tahap 2 — Integrasi AI Parsing & Vision OCR**: `backend/app/services/llm_parser.py` (klien LLM injectable + parsing defensif: strip fence, validasi Pydantic, fallback kategori `Lainnya`/wallet null, aturan per-kind, penandaan `needs_review`), `POST /api/chat/parse` & `GET /api/chat/messages` (`source: chat\|voice`), `POST /api/receipt/parse` (validasi MIME `jpeg/png/webp` + batas 5 MB, tanpa simpan gambar ke disk, `needs_review=1`). Semua mutasi `chat_messages`+`transactions` dalam **satu transaksi DB**. Tambah **31 tes** baru (unit service + HTTP chat & receipt dengan mock LLM) → total **60 pytest lulus**. |
| 2026-12-22 | `feat/tahap2-ai-parsing-ocr` | Antigravity | Audit & perbaiki seluruh bug Tahap 2 (`docs/REVIEW_TAHAP2.md`): tolak `transfer` invalid (cegah HTTP 500 CHECK constraint), perbaiki fallback reply menyesatkan, teruskan MIME asli ke Vision LLM, perbaiki `_coerce_amount` desimal/negatif, pindahkan `call_llm()` ke luar transaksi DB + timeout & HTTP `502`/`503`, validasi kalender `tx_date`, `before_id` + `transactions` terkait di `/api/chat/messages`, `attachment_name` + bounded read di `/api/receipt/parse`, strip `message`, dan selaraskan `.env.example` ke `https://generativelanguage.googleapis.com/v1beta/openai/`. |
| 2026-12-22 | `feat/tahap3-frontend-pwa` | Antigravity | Selesaikan **Tahap 3 — Frontend PWA Mobile-First** (`/frontend`): scaffold React 18 + Vite 6 + Tailwind CSS + Lucide Icons + `vite-plugin-pwa`, layout 3 tab (`Chat AI`, `Dashboard`, `Dompet`) + Dark/Light mode, header `/api/health` + pemilih bulan + SettingsModal (API URL & Bearer token opsional), riwayat chat persisten + quick chips + upload struk + Web Speech API fallback, Undo toast via `/restore`, filter Dashboard + modal transaksi/dompet manual, dan nol `dangerouslySetInnerHTML`. |
| 2026-12-22 | `infra/tahap4-proxmox-deploy` | Antigravity | Siapkan paket deploy 1-perintah untuk Proxmox LXC: `backend/Dockerfile`, `frontend/Dockerfile`, `deploy/Caddyfile`, `deploy/docker-compose.yml` (dengan profile `cloudflared`), `deploy/.env.example`, `deploy/deploy.sh`, `deploy/backup_sqlite.sh`, `scripts/verify.sh`, dan runbook minimal `docs/HANDOFF_HERMES_TAHAP4.md`. |
| 2026-12-22 | `docs/update-lxc104-progress` | @hermes / Antigravity | LXC (`<proxmox-node>`, unprivileged, 2 vCPU/2 GB/10 GB, `<lxc-ip>`) live di `/opt/dompet-ai`: `deploy.sh` exit 0, `/api/health` OK (`llm.configured: true`), `APP_ACCESS_TOKEN` & `OPENAI_API_KEY` aktif (`chmod 600`), cron backup SQLite `03:00` (retensi 14 hari), dan snapshot harian `<proxmox-node>` `04:00` (`104/daily`). Menunggu: `tailscale serve`, Cloudflare Tunnel/Access `dompet.example.com`, dan uji PWA di HP. |
| 2026-12-22 | `docs/record-tailscale-live` | @hermes / Antigravity | Jalur A **Tailscale Serve HTTPS** live & terverifikasi di `https://dompet-ai.<your-tailnet>.ts.net/` (node `dompet-ai`, `<tailscale-ip>`, proxy → `127.0.0.1:8080`, tailnet-only). Sisa: Cloudflare Tunnel + Access pada `https://dompet.example.com` (`CLOUDFLARE_TUNNEL_TOKEN`) & uji install PWA di HP. |
| 2026-12-22 | `fix/missing-wallet-modal-import` (PR #7) | Antigravity | Fix layar blank hitam (`ReferenceError: WalletModal is not defined`) di `App.jsx` + tambah meta `mobile-web-app-capable` di `frontend/index.html`. |
| 2026-12-22 | `feat/editable-llm-settings` (PR #8) | Antigravity | Tambah fitur **Pengaturan AI/LLM runtime** di aplikasi: `services/llm_config.py`, router `/api/settings/llm` (`GET`/`PUT`/`DELETE`/`POST test`, key selalu dimask, prioritas DB `settings` → `.env`), update `health.py`/`llm_parser.py`/`SettingsModal.jsx`/`api.js`, dan 5 tes `test_settings.py`. |
| 2026-12-22 | `docs/sync-live-deployment-status` | Antigravity | Konfirmasi redeploy terbaru berhasil di server (`LXC`, `https://dompet-ai.<your-tailnet>.ts.net/`). Sinkronisasi `README.md`, `SPEC.md`, `AGENTS.md`, dan `PROGRESS.md`. |
| 2026-12-22 | `infra/cloudflare-dompet-route` | Antigravity | Konfigurasi Cloudflare selesai via MCP untuk `https://dompet.example.com`: rute ingress `dompet.example.com` → `http://<lxc-ip>:8080` pada `shared cloudflare tunnel` (v5), DNS CNAME proxied, reusable policy Access `DompetAI Owner Allow` (`owner@example.com`) + app self-hosted `DompetAI`. Tambah `WEB_BIND_HOST` di `deploy/docker-compose.yml` & `.env.example`. Menunggu bind `0.0.0.0:8080:80` di LXC oleh `@hermes` & verifikasi HTTPS sebelum HSTS. |
