# HANDOFF_HERMES_TAHAP4.md — Instruksi Minimal untuk Deploy di Proxmox

Seluruh kode backend, frontend PWA, `Dockerfile`, `Caddyfile`, `docker-compose.yml`, backup SQLite WAL, dan script 1-perintah `deploy/deploy.sh` **sudah siap di branch `feat/initial`**.

Pekerjaan **@hermes** dan **@network-manager** diminimalkan menjadi 3 langkah singkat:

---

## 1. @hermes — Buat LXC & Jalankan 1 Perintah Deploy

1. Buat **1 unprivileged LXC** Ubuntu 24.04 (2 vCPU, 2 GB RAM, 10 GB disk) dan jalankan `tailscale up` (catat hostname `https://<hostname>.<tailnet>.ts.net`).
2. Masuk ke LXC lalu jalankan:
   ```bash
   git clone https://github.com/iqbalchapruk/Dompet-AI.git /opt/dompet-ai
   cd /opt/dompet-ai
   cp deploy/.env.example deploy/.env
   chmod 600 deploy/.env
   # Isi OPENAI_API_KEY (dari https://generativelanguage.googleapis.com/v1beta/openai/)
   # dan opsional CLOUDFLARE_TUNNEL_TOKEN di deploy/.env
   sudo bash deploy/deploy.sh
   ```
   `deploy.sh` otomatis akan:
   - Memasang `curl`, `sqlite3`, `openssl`, Docker Engine + Compose plugin.
   - Meng-generate `APP_ACCESS_TOKEN` acak (bila masih kosong) di `deploy/.env` (`chmod 600`).
   - Mem-build & menjalankan `backend` (FastAPI) + `web` (Caddy 1-origin di `127.0.0.1:8080`), plus `cloudflared` bila `CLOUDFLARE_TUNNEL_TOKEN` diisi.
   - Mengecek `http://127.0.0.1:8080/api/health`.
   - Memasang cron backup harian SQLite WAL (`03:00`, retensi 14 hari).
   - Menjalankan `tailscale serve --bg 8080` bila Tailscale sudah login.
3. Jadwalkan snapshot LXC Proxmox harian.

## 2. @network-manager — Cloudflare (`https://dompet.example.com`)

1. Buat **Cloudflare Tunnel** (remotely managed) dengan rute *published application*:
   - `dompet.example.com` → `http://127.0.0.1:8080`
   - Kirim `CLOUDFLARE_TUNNEL_TOKEN` secara aman ke `deploy/.env` di LXC lalu jalankan ulang `sudo bash deploy/deploy.sh`.
2. Pasang aplikasi **Cloudflare Access** (*default-deny*) + policy **Allow** (email owner); opsional policy **Service Auth** bila APK Android mengakses via `dompet.example.com`.
3. Pastikan `dompet.example.com` sehat di HTTPS **sebelum** mengaktifkan HSTS level zone `example.com` (F1).

## 3. Verifikasi Akhir (Owner di HP)

- Buka URL Tailscale (`https://<hostname>.<tailnet>.ts.net`) dan/atau `https://dompet.example.com`.
- **iPhone (Safari):** Share → **Add to Home Screen**.
- **Android (Chrome):** **Install App / Add to Home Screen**.
- Masukkan `APP_ACCESS_TOKEN` dari `deploy/.env` melalui ikon **Pengaturan** di header aplikasi bila diminta.
- Laporkan hasil deploy di `PROGRESS.md`!
