# Panduan Deployment & Ekosistem: Proxmox LXC, Tailscale, Cloudflare, PWA & APK

Panduan ini menjadi acuan pembangunan ekosistem self-hosted **DompetAI** di server **Proxmox** rumah, akses aman HTTPS melalui **Tailscale** dan/atau **Cloudflare**, serta distribusi multi-platform sebagai **Mobile Web-Based App (PWA iPhone & Android)** dan **Android APK (Capacitor)** tanpa port-forwarding router.

---

## 1. Ekosistem Proxmox LXC (Self-Hosted Runtime)

### Spesifikasi Minimal LXC Container
- **OS:** Ubuntu 24.04 LTS atau Debian 12 (*unprivileged LXC*)
- **Resource:** 1–2 vCPU, 1–2 GB RAM, 8–10 GB disk
- **Perangkat lunak utama:**
  - `git`
  - Docker + Docker Compose plugin (atau Python 3.11+ & Node.js 22 jika menggunakan `systemd`)
  - `sqlite3` (untuk backup harian yang aman terhadap mode WAL)
  - `tailscale` (untuk jalur akses privat Tailscale)
  - `cloudflared` (jika mengaktifkan jalur akses Cloudflare Tunnel)

### Arsitektur Runtime 1-Origin (Rekomendasi Utama)

```text
Klien:
  - iPhone / Android (PWA)
  - Android APK (Capacitor)
   │
   ├── Jalur A (Privat): Tailscale Serve HTTPS (https://<hostname>.<tailnet>.ts.net)
   └── Jalur B (Publik Terproteksi): Cloudflare Tunnel (cloudflared) + Cloudflare Access
                                     (https://dompet.example.com)
   │
   ▼
HTTP 127.0.0.1:8080 (Reverse Proxy: Caddy / Nginx)
   ├── /*      -> frontend/dist/ (SPA fallback ke index.html)
   └── /api/*  -> backend FastAPI (127.0.0.1:8000)
                    └── SQLite WAL: /data/money_tracker.db (volume persisten)
```

Keuntungan arsitektur 1-origin:
- **HTTPS penuh** di sisi klien → syarat wajib instalasi **PWA**, akses **kamera/upload struk**, dan **mikrofon** di iPhone & Android.
- **Tanpa port-forwarding router** → server Proxmox tetap tersembunyi dari internet publik.
- **Bebas konflik CORS untuk PWA** → `/` dan `/api/*` berada pada origin yang sama.

Konfigurasi container/proxy nantinya ditempatkan di folder `deploy/` (`docker-compose.yml`, `Caddyfile`).

---

## 2. Jalur Akses HTTPS (Tailscale & Cloudflare — Hybrid / Sesuai Kebutuhan)

Kedua jalur ini **tidak saling meniadakan**. Anda bisa mulai dari **Tailscale** dulu untuk penggunaan pribadi, lalu menambahkan **Cloudflare** bila membutuhkan akses lewat domain sendiri tanpa menyalakan Tailscale di HP.

### Jalur A — Tailscale HTTPS (Privat dalam Tailnet)
Cocok untuk penggunaan pribadi, akses pengembangan dari laptop ke Proxmox, serta koneksi langsung dari PWA atau APK saat aplikasi Tailscale aktif di HP.

Setelah aplikasi berjalan di `127.0.0.1:8080` di dalam LXC:

```bash
# Aktifkan HTTPS proxy otomatis hanya untuk perangkat di dalam tailnet
tailscale serve --bg 8080

# Cek URL HTTPS aktif (https://<hostname>.<tailnet>.ts.net)
tailscale serve status
```

Untuk menghentikan bila perlu:
```bash
tailscale serve reset
```

### Jalur B — Cloudflare Tunnel (`cloudflared`) + Cloudflare Access (Zero Trust)
Target hostname produksi: **`https://dompet.example.com`** (pada zone `example.com` di Cloudflare). Cocok bila ingin mengakses DompetAI dari mana saja tanpa selalu menyalakan Tailscale di HP.

**Keputusan proteksi final:** **Cloudflare Access (Zero Trust) + `APP_ACCESS_TOKEN`** (pertahanan berlapis), dengan akses APK Android lewat **Tailscale HTTPS** atau **Cloudflare Access Service Token (policy `Service Auth`)**.

Prinsip konfigurasi aman:
1. **Gunakan *remotely managed / token-based tunnel*:** buat tunnel di dashboard Cloudflare Zero Trust, jalankan `cloudflared` di dalam LXC (via service/container) dengan `CLOUDFLARE_TUNNEL_TOKEN` dari environment/secret lokal (jangan pernah di-commit). Arahkan *published application route* `dompet.example.com` → `http://127.0.0.1:8080`.
2. **Jangan buka port router:** semua trafik masuk lewat koneksi keluar (*outbound*) `cloudflared`.
3. **Pasang Cloudflare Access di depan `dompet.example.com`:**
   - Kebijakan Cloudflare Access bersifat *default-deny*.
   - Buat reusable policy dengan aksi **Allow** yang dibatasi ke email pribadi / Identity Provider (IdP) Anda.
4. **Catatan penting untuk APK Android / non-browser client:**
   - Panggilan API langsung dari APK Android (bukan browser interaktif) akan tertahan halaman login jika hanya ada policy **Allow**.
   - Jika APK Android harus melewati `https://dompet.example.com`, buat policy **Service Auth** untuk Access Service Token dan kirim kedua header berikut pada setiap request:
     ```text
     CF-Access-Client-Id: <CLIENT_ID>
     CF-Access-Client-Secret: <CLIENT_SECRET>
     ```
   - Jika tidak ingin mengelola Service Token di dalam APK, arahkan APK lewat **Jalur A (Tailscale HTTPS)** sementara browser/PWA tetap dapat memakai `https://dompet.example.com`.
5. **Pertahanan berlapis (Defense-in-Depth):** tetap isi `APP_ACCESS_TOKEN` di `backend/.env` saat `https://dompet.example.com` diekspos via Cloudflare Tunnel sehingga endpoint `/api/*` (selain `/api/health`) selalu mewajibkan header `Authorization: Bearer <token>`.

### Perbandingan Singkat: Tailscale vs Cloudflare

| Aspek | Tailscale (`tailscale serve`) | Cloudflare Tunnel + Access |
| :--- | :--- | :--- |
| **Jangkauan** | Hanya perangkat dalam tailnet | Publik via domain sendiri, terproteksi Zero Trust |
| **Aplikasi di HP** | Wajib aktifkan Tailscale di HP | Tidak perlu VPN tambahan di browser |
| **TLS / HTTPS** | Otomatis (`*.ts.net`) | Otomatis (edge Cloudflare) |
| **Port-forwarding** | Tidak perlu | Tidak perlu |
| **Akses API dari APK** | Langsung ke `*.ts.net` | Butuh **Service Auth** (Service Token) + `APP_ACCESS_TOKEN` |
| **Rekomendasi peran** | Jalur utama pengembangan & privat harian | Jalur tambahan jika butuh akses browser tanpa VPN |

---

## 3. Rencana Akses Multi-Platform (Web-Based PWA & Android APK)

Frontend React + Vite dirancang dengan **1 codebase** yang melayani PWA maupun APK Android. Kuncinya adalah memusatkan pemanggilan API menggunakan variabel `VITE_API_BASE_URL` (default kosong `""` → relative `/api`).

### A. Mobile Web-Based App / PWA (iPhone & Android)
- Menggunakan `vite-plugin-pwa` dengan manifest & ikon lengkap.
- Memanggil `/api/*` secara relatif (mode 1-origin melalui Caddy/Nginx di Proxmox).
- **Cara install di HP:**
  - **iPhone (Safari):** Buka URL HTTPS (Tailscale atau Cloudflare) → tombol **Share** → **Add to Home Screen**.
  - **Android (Chrome):** Buka URL HTTPS yang sama → **Install App / Add to Home Screen**.
- **Catatan iOS Safari:** Upload foto/kamera struk berjalan normal. Dukungan **Web Speech API** (`id-ID`) di Safari iOS terkadang terbatas/kurang konsisten dibanding Chrome Android, sehingga UI wajib menyediakan pesan fallback yang ramah.

### B. Android APK (Capacitor)
Setelah PWA stabil di Proxmox:
1. Bungkus hasil build `frontend/dist/` menggunakan **Capacitor** di `/frontend`.
2. Atur `VITE_API_BASE_URL` (atau fitur konfigurasi URL server di dalam menu Pengaturan app) ke URL HTTPS backend Proxmox:
   - Tailscale: `https://<hostname>.<tailnet>.ts.net`
   - Cloudflare: `https://dompet.example.com` (dengan header Service Auth bila melewati Cloudflare Access)
3. Tambahkan origin Capacitor ke `CORS_ORIGINS` di `backend/.env`:
   ```env
   CORS_ORIGINS=https://localhost,capacitor://localhost,https://<hostname>.<tailnet>.ts.net
   ```
4. Pertimbangkan plugin native Capacitor untuk pengalaman lebih stabil:
   - Kamera & galeri foto struk.
   - Speech Recognition native (jauh lebih andal dibanding Web Speech API).
5. **Keamanan build APK:** jangan pernah commit keystore Android (`*.jks`, `*.keystore`), `local.properties`, atau kredensial Service Token ke Git.

---

## 4. Backup & Operasional Aman di Proxmox

### Backup Harian SQLite (Aman untuk Mode WAL)
Jangan menyalin file `.db` mentah saat server berjalan. Gunakan perintah `sqlite3 .backup` melalui crontab di LXC:

```bash
# Contoh crontab harian pukul 03:00 (retensi 14 hari)
0 3 * * * mkdir -p /var/backups/dompet-ai && sqlite3 /opt/dompet-ai/backend/data/money_tracker.db ".backup '/var/backups/dompet-ai/money_tracker_$(date +\%F).db'" && find /var/backups/dompet-ai -name '*.db' -mtime +14 -delete
```

Kombinasikan dengan **snapshot/backup LXC Proxmox** terjadwal (minimal sebelum migrasi skema atau pembaruan besar).

### Prosedur Update Aman
1. Ambil snapshot LXC Proxmox (atau jalankan backup SQLite manual).
2. `git pull` di direktori aplikasi (`/opt/dompet-ai`).
3. Jalankan test backend (`pytest`) dan build frontend (`npm run build`) / rebuild container Docker Compose.
4. Restart service & pastikan `GET /api/health` mengembalikan status sehat beserta versi skema DB terbaru.
5. Jika terjadi error, rollback ke commit sebelumnya dan pulihkan backup `.db` / snapshot LXC.
