# WORKFLOW.md — Alur Kerja Aman & Kolaborasi Lintas-Agent

Panduan ini memastikan pekerjaan aman, mudah di-review, bebas konflik, dan bisa dilanjutkan kapan saja oleh agent lain atau developer manusia — mulai dari kode inti hingga deployment ekosistem **Proxmox LXC**, **Tailscale**, **Cloudflare**, **PWA**, dan **Android APK (Capacitor)**.

---

## 1. Strategi Branching Git

- **Branch default remote saat ini:** `feat/initial` (push langsung ke `main` di GitHub saat ini terkena policy HTTP 403). Buat feature branch dari `feat/initial` hingga branch `main` tersedia/di-merge via Pull Request.
- **`main`**: Nantinya dijaga selalu dalam kondisi stabil (skema valid, test lulus, build hijau). **Jangan** commit langsung eksperimen besar atau kode setengah jadi ke `main`.
- **Feature branch** (wajib untuk Tahap 1 ke atas):
  - Format: `<tipe>/<tahap-atau-fitur>`
  - Contoh:
    - `feat/backend-crud`
    - `feat/ai-parser-vision`
    - `feat/frontend-pwa`
    - `infra/proxmox-docker`
    - `infra/cloudflare-tunnel`
    - `feat/capacitor-apk`
    - `fix/transfer-validation`
    - `docs/update-spec`
- Setelah selesai & lulus verifikasi: merge via Pull Request (atau sesuai kebijakan branch repo) dan perbarui `PROGRESS.md`.

---

## 2. Format Commit

Gunakan **Conventional Commits** yang singkat dan jelas:

- `feat:` fitur baru (mis. `feat: add wallet balance view and CRUD endpoints`)
- `fix:` perbaikan bug (mis. `fix: prevent duplicate Lainnya category across kinds`)
- `infra:` konfigurasi Proxmox, Docker, Caddy/Nginx, Tailscale, atau Cloudflare (mis. `infra: add 1-origin Caddyfile and compose setup`)
- `docs:` dokumentasi/spesifikasi (mis. `docs: sync ecosystem workflow`)
- `test:` pengujian (mis. `test: add sqlite constraint verification`)
- `chore:` konfigurasi/maintenance (mis. `chore: add gitignore and env example`)

---

## 3. Workflow Pembangunan Ekosistem (Bertahap & Aman)

Ikuti urutan ini agar setiap lapisan terverifikasi sebelum lapisan berikutnya dibuka:

**Aturan CI (wajib di seluruh tahap):** repo menjalankan GitHub Actions (`.github/workflows/ci.yml`) — job `security-guard` (guard file terlarang §4) aktif sejak awal; job backend (`pytest`) dan frontend (`npm run build`) berjalan otomatis begitu kodenya tersedia. Branch/PR hanya boleh di-merge bila CI hijau.

### Tahap A — Aplikasi Inti (Backend → AI → Frontend PWA)
1. Bangun backend FastAPI + SQLite v2 (`PRAGMA foreign_keys = ON`, `WAL`, `busy_timeout = 5000`) dan lulus `pytest`.
2. Bangun integrasi LLM & Vision OCR dengan validasi defensif dan mock test.
3. Bangun frontend React + Vite + Tailwind + `vite-plugin-pwa`.
   - **Wajib:** pusatkan pemanggilan API lewat `VITE_API_BASE_URL` (default kosong `""` → relative `/api`) agar jalan mulus di mode 1-origin PWA sekaligus siap untuk cross-origin Android APK (Capacitor).
   - **Wajib:** siapkan pengiriman header `Authorization: Bearer <token>` bila `APP_ACCESS_TOKEN` diaktifkan.

### Tahap B — Proxmox LXC (Self-Hosted Runtime) — pelaksana: **@hermes** (PVE admin API)
1. Buat 1 **unprivileged LXC** (Ubuntu 24.04 / Debian 12, 1–2 vCPU, 1–2 GB RAM, 8–10 GB disk, IP statis pada LAN lokal).
2. Pasang di dalam LXC: Docker + plugin Compose, `sqlite3`, `tailscale`, `cloudflared`.
3. Gabungkan ke tailnet (`tailscale up`) dan catat hostname Tailscale LXC (`https://<hostname>.<tailnet>.ts.net`) sebagai rujukan Jalur A.
4. Deploy stack 1-origin di `deploy/` (`docker-compose.yml` + `Caddyfile` / Nginx):
   - `/*` → `frontend/dist/` (SPA fallback)
   - `/api/*` → FastAPI (`127.0.0.1:8000`)
   - SQLite WAL disimpan di volume persisten `/data/money_tracker.db`.
5. Pasang cron backup harian `sqlite3 .backup` (aman untuk mode WAL) dan jadwalkan snapshot LXC Proxmox harian — **sebelum** setiap migrasi skema atau pembaruan besar.

### Tahap C — Konektivitas HTTPS: Tailscale & Cloudflare
1. **Verifikasi lokal terlebih dahulu:** pastikan `http://127.0.0.1:8080/api/health` sehat di dalam LXC.
2. **Jalur Privat (Tailscale):** jalankan `tailscale serve --bg 8080` untuk mendapat HTTPS `https://<hostname>.<tailnet>.ts.net` di dalam tailnet (tanpa buka port router).
3. **Jalur Publik Terproteksi (Cloudflare — `https://dompet.example.com`, zone `example.com`) — semua pekerjaan Cloudflare (tunnel, Access, DNS, settings zona) dieksekusi via @network-manager:**
   - Gunakan `cloudflared` dengan *remotely managed / token-based tunnel* (token hanya lewat environment/secret server), rute *published application* `dompet.example.com` → `http://127.0.0.1:8080`.
   - **DNS:** untuk *published hostname*, record `dompet.example.com` dibuat otomatis oleh Cloudflare — verifikasi resolve + HTTPS setelah tunnel live. Bila memakai tunnel manual, @network-manager menambah record (CNAME/A) pada zone `example.com`.
   - Pasang **Cloudflare Access** (*default-deny* + reusable policy **Allow** untuk email pribadi/IdP); untuk APK Android siapkan policy **Service Auth** (Service Token `CF-Access-Client-Id` & `CF-Access-Client-Secret`).
   - **HSTS level zone (`includeSubdomains`)** hanya boleh diaktifkan **setelah `dompet.example.com` terverifikasi sehat di HTTPS**, karena HSTS zona berlaku untuk semua subdomain `example.com`.
   - **Keputusan proteksi final:** **Cloudflare Access (Zero Trust) + `APP_ACCESS_TOKEN`**. Untuk APK Android / client non-browser, arahkan lewat **Tailscale HTTPS** atau buat policy **Service Auth** dengan Service Token (`CF-Access-Client-Id` & `CF-Access-Client-Secret`).

### Tahap D — Distribusi Web-Based App (PWA iPhone & Android)
1. Uji akses melalui URL HTTPS (Tailscale / `https://dompet.example.com`) dan pastikan sertifikat TLS valid.
2. Verifikasi PWA manifest & ikon.
3. Uji *Add to Home Screen* di **iPhone (Safari)** dan *Install App* di **Android (Chrome)**.
4. Uji kamera/upload struk dan pastikan fallback Web Speech API di Safari iOS tampil ramah.

### Tahap E — Distribusi Android APK (Capacitor)
1. Pastikan `VITE_API_BASE_URL` mengarah ke URL HTTPS backend Proxmox (Tailscale atau `https://dompet.example.com` dengan Service Token `Service Auth`) dan tambahkan origin Capacitor (`https://localhost`, `capacitor://localhost`) ke `CORS_ORIGINS` di `backend/.env`.
2. Inisialisasi Capacitor di `/frontend`, jalankan `npm run build` → `npx cap sync android`.
3. Pertimbangkan plugin native (kamera/galeri & Speech Recognition native) untuk stabilitas di Android.
4. Build APK (lokal / CI aman tanpa commit keystore), install di perangkat Android, dan uji end-to-end ke backend Proxmox.

Lihat detail teknis & perintah operasional di [`docs/DEPLOY_ECOSYSTEM.md`](docs/DEPLOY_ECOSYSTEM.md).

---

## 4. Aturan Keamanan (Wajib)

1. **Jangan pernah commit secret/data pribadi:**
   - `.env` (hanya `.env.example` yang boleh di-commit)
   - File database SQLite (`*.db`, `*.db-wal`, `*.db-shm`) dan file backup DB
   - Foto struk/bukti pembayaran (`uploads/`, `*.jpg`, `*.png` di folder data)
   - Token & kredensial Cloudflare (`CLOUDFLARE_TUNNEL_TOKEN`, `CF-Access-Client-Id`, `CF-Access-Client-Secret`, `cloudflared/*.json`, `*.pem`, `*.key`)
   - Auth key / konfigurasi privat Tailscale
   - Keystore signing Android Capacitor (`*.jks`, `*.keystore`, `local.properties`) dan binary hasil build (`*.apk`, `*.aab`)
2. **Jangan buka port-forwarding publik di router rumah** ke LXC Proxmox — seluruh akses eksternal wajib lewat **Tailscale** atau **Cloudflare Tunnel**.
3. **Proteksi berlapis saat diekspos via Cloudflare:** wajib kombinasikan **Cloudflare Access** (*default-deny*) + **`APP_ACCESS_TOKEN`** pada FastAPI.
4. **Jangan matikan `PRAGMA foreign_keys = ON`:** Semua mutasi SQLite wajib memakai parameter binding (`?`), dilarang string concatenation SQL.
5. **Upload file struk:** Validasi ukuran (`MAX_RECEIPT_SIZE_MB`) dan MIME type; jangan simpan permanen ke disk tanpa persetujuan user.
6. **Frontend safety:** Dilarang memakai `dangerouslySetInnerHTML`.
7. **Perubahan skema database:** Jangan ubah `schema.sql` secara destruktif setelah ada data produksi — buat file migrasi bernomor di `backend/migrations/` (mis. `002_add_xxx.sql`) dan naikkan `schema_version` di tabel `settings`.

---

## 5. Peta Tanggung Jawab Lintas-Bot (Responsibility Map)

| Domain | Pelaksana | Kanal akses |
| :--- | :--- | :--- |
| Proxmox: buat LXC, snapshot/backup, resource | **@hermes** | PVE admin API (token `hermes-proxmox@pve`) |
| Cloudflare: tunnel, Cloudflare Access, DNS, settings zona | **@network-manager** | Akun Cloudflare (zone `example.com`) |
| GitHub: repo, commit/PR, CI | **@application-manager** | Akses penuh GitHub |
| Kode & dokumentasi (repo ini) | Agent default / developer manusia | git + GitHub |

Aturan routing:
1. Pekerjaan LXC/Proxmox **tidak dieksekusi langsung** dari profil default — selalu via @hermes.
2. Pekerjaan Cloudflare (dashboard maupun API) selalu via @network-manager; profil default tidak menyimpan token CF.
3. Bila kerja @network-manager terblokir scope token (mis. `Zone · Settings · Edit`), jangan dipaksa — minta owner menambah scope, lalu lanjutkan via @network-manager.
4. Setiap handoff antar-bot harus dicatat di **Log Perubahan** `PROGRESS.md` (siapa, apa, hasil, langkah berikutnya).

---

## 6. Protokol Handoff Antar-Agent

Setiap kali sebuah agent **mulai** bekerja:
1. Baca `AGENTS.md`, `SPEC.md`, `PROGRESS.md`, dan [`docs/DEPLOY_ECOSYSTEM.md`](docs/DEPLOY_ECOSYSTEM.md) (jika menyentuh frontend API client, deploy, jaringan, atau APK).
2. Jalankan `git status` dan `git log -n 5 --oneline` untuk melihat konteks terakhir.
3. Buat/pindah ke feature branch yang sesuai dari `feat/initial` (atau `main` bila sudah tersedia).
4. Untuk pekerjaan lintas-domain, rujuk peta tanggung jawab (§5): LXC → @hermes, Cloudflare → @network-manager, GitHub → @application-manager.

Setiap kali sebuah agent **selesai** bekerja:
1. Jalankan verifikasi sesuai perubahan:
   - Skema SQLite berubah → uji `schema.sql` + `seed.sql` + constraint tests di DB in-memory.
   - Backend berubah → jalankan `pytest`.
   - Frontend berubah → jalankan `npm run build` (dan lint jika sudah dikonfigurasi).
   - Infra/deploy berubah → validasi sintaks compose/proxy (`docker compose config` / `caddy validate`) tanpa menjalankan perubahan destruktif di server.
2. Cek `git diff --staged` untuk memastikan tidak ada secret/file `.db`/`.env`/token/keystore ikut masuk.
3. Perbarui checkbox dan **Log Perubahan** di `PROGRESS.md`.
4. Commit & push ke GitHub, lalu laporkan ringkasan + langkah berikutnya yang jelas.

---

## 7. Checklist Pra-Push

- [ ] Tidak ada API key, token LLM, atau file `.env` di `git status`
- [ ] Tidak ada `CLOUDFLARE_TUNNEL_TOKEN`, `CF-Access-Client-Secret`, Tailscale auth key, atau file sertifikat/keystore Android (`*.jks`, `*.keystore`, `*.pem`, `*.key`, `local.properties`)
- [ ] Tidak ada file `*.db`, backup database, foto struk, atau binary `*.apk`/`*.aab`
- [ ] Skema/test/build yang relevan sudah dijalankan dan **lulus**
- [ ] CI hijau (job `security-guard` selalu aktif; `pytest`/`npm build` bila kode backend/frontend sudah ada)
- [ ] `PROGRESS.md` sudah diperbarui
- [ ] Pesan commit jelas dan sesuai Conventional Commits
