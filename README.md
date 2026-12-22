# DompetAI — AI Budget & Money Tracker

Aplikasi pencatatan keuangan pribadi berbasis AI (chat natural bahasa Indonesia, voice input, dan scan struk/bukti QRIS) yang dirancang untuk:
- **Mobile Web-Based App (PWA)** di **iPhone** & **Android**
- **Android APK** melalui **Capacitor** (1 codebase dengan frontend PWA)
- **Self-hosted** dengan Docker Compose di **Proxmox LXC**, VPS, atau lokal — dengan akses aman HTTPS via **Tailscale Serve** dan/atau **Cloudflare Tunnel + Cloudflare Access**

## Fitur Utama
- **Chat AI natural bahasa Indonesia** (pengeluaran, pemasukan, transfer, multi-transaksi, `rb`/`k`/`jt`).
- **Voice input** (Web Speech API `id-ID` dengan fallback ramah) & **Scan foto struk/QRIS** (auto-resize & kompres di browser sebelum dikirim ke Vision LLM; gambar tidak disimpan ke disk, otomatis `needs_review = 1`).
- **Dashboard & Edit Budget Bulanan** — ringkasan bulanan dinamis, edit budget per kategori lewat modal, dan saldo dompet dihitung lewat view SQLite `v_wallet_balances`.
- **Clear Chat + Riwayat per Bulan & Hari** — bersihkan tampilan chat utama tanpa menghapus transaksi atau riwayat percakapan; buka kembali lewat menu **Riwayat**.
- **Pengaturan AI/LLM langsung di aplikasi** — edit **LLM Base URL**, **API Key** (disimpan di SQLite `settings`, fallback `.env`, selalu dimask), **Model Chat**, **Model Vision**, **Tes Koneksi**, dan **Reset ke `.env`**.
- **Mobile-first UI** — viewport terkunci (tanpa bounce/pinch-zoom), dark/light mode, dan PWA dengan auto-update Service Worker.
- **Keamanan:** `APP_ACCESS_TOKEN` Bearer auth (constant-time `secrets.compare_digest`), CORS ketat, nol `dangerouslySetInnerHTML`, dan CI `security-guard`.

## Quick Start (Docker Compose — Paling Cepat)

```bash
git clone https://github.com/iqbalchapruk/Dompet-AI.git
cd Dompet-AI

# (Opsional) Salin .env untuk mengatur API key & token akses di awal
cp deploy/.env.example deploy/.env && chmod 600 deploy/.env
# Edit deploy/.env: isi OPENAI_API_KEY (OpenAI-compatible / Gemini API key) dan APP_ACCESS_TOKEN

docker compose -f deploy/docker-compose.yml up -d --build
```

Buka **`http://localhost:8080`** di browser:
- Health check: `http://localhost:8080/api/health`
- API key & base URL AI juga bisa langsung diatur lewat ikon **Pengaturan (⚙️) → Provider AI / LLM** di dalam aplikasi.

### Contoh Konfigurasi Provider AI (OpenAI-compatible)
- **Google Gemini API (Google AI Studio):**
  - Base URL: `https://generativelanguage.googleapis.com/v1beta/openai/`
  - Model Chat / Vision: `gemini-3.5-flash-lite` *(atau `gemini-4-hydrogen` / `gemini-3.8-flash`)*
- **OpenAI:**
  - Base URL: `https://api.openai.com/v1`
  - Model Chat / Vision: `gpt-4o-mini` *(atau model aktif pilihan Anda)*

## Quick Start (Development Lokal)

### 1. Backend (FastAPI + SQLite)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env bila ingin langsung mencoba fitur AI

uvicorn app.main:app --reload --port 8000
```
Jalankan test backend:
```bash
pytest -v
```

### 2. Frontend (React 18 + Vite 6 + Tailwind CSS)
```bash
cd frontend
npm install
npm run dev
```
Buka **`http://localhost:5173`** (Vite sudah mem-proxy `/api/*` ke `http://127.0.0.1:8000`).

Build produksi:
```bash
npm run build
```

## Deploy Self-Hosted di Proxmox LXC (Ubuntu 24.04)
```bash
cp deploy/.env.example deploy/.env && chmod 600 deploy/.env
# Isi OPENAI_API_KEY (opsional: CLOUDFLARE_TUNNEL_TOKEN)
sudo bash deploy/deploy.sh
```
Script `deploy/deploy.sh` bersifat idempotent dan otomatis memasang Docker, membuat `APP_ACCESS_TOKEN` acak bila kosong, menjalankan stack 1-origin (Caddy + FastAPI + SQLite WAL), memasang cron backup harian SQLite (`03:00`, retensi 14 hari), dan mengaktifkan `tailscale serve` bila Tailscale sudah login.

## Dokumentasi
- [`SPEC.md`](SPEC.md) — Spesifikasi teknis v2 (single source of truth)
- [`PROGRESS.md`](PROGRESS.md) — Pelacak progres, milestone & log perubahan
- [`WORKFLOW.md`](WORKFLOW.md) — Alur kerja aman & protokol handoff lintas-agent
- [`AGENTS.md`](AGENTS.md) — Panduan singkat untuk AI agent
- [`docs/DEPLOY_ECOSYSTEM.md`](docs/DEPLOY_ECOSYSTEM.md) — Panduan deployment Proxmox LXC, Tailscale, Cloudflare Tunnel/Access, PWA & Android APK
- [`docs/HANDOFF_HERMES_TAHAP4.md`](docs/HANDOFF_HERMES_TAHAP4.md) — Runbook deploy minimal 3 langkah
- [`docs/REVIEW_TAHAP1.md`](docs/REVIEW_TAHAP1.md) & [`docs/REVIEW_TAHAP2.md`](docs/REVIEW_TAHAP2.md) — Catatan audit & pencegahan bug Tahap 1–2
- [`backend/schema.sql`](backend/schema.sql), [`backend/seed.sql`](backend/seed.sql), [`backend/prompts/parser_prompt.txt`](backend/prompts/parser_prompt.txt)

## Lisensi
Didistribusikan dengan lisensi **MIT** — lihat file [`LICENSE`](LICENSE).
