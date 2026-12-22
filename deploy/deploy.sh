#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# DompetAI — 1-Command Turnkey Deploy Script untuk Ubuntu 24.04 LXC (Proxmox)
# =============================================================================
# Penggunaan:
#   sudo bash deploy/deploy.sh
#
# Script ini bersifat idempotent (aman dijalankan ulang saat update).
# =============================================================================

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${DEPLOY_DIR}/.." && pwd)"
ENV_FILE="${DEPLOY_DIR}/.env"
ENV_EXAMPLE="${DEPLOY_DIR}/.env.example"
BACKUP_SCRIPT="${DEPLOY_DIR}/backup_sqlite.sh"

echo "==> [1/6] Memastikan dependensi dasar (curl, sqlite3, openssl, docker)..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq curl sqlite3 openssl ca-certificates >/dev/null

if ! command -v docker >/dev/null 2>&1; then
  echo "    Memasang Docker Engine + Compose plugin..."
  curl -fsSL https://get.docker.com | sh
fi
if ! docker compose version >/dev/null 2>&1; then
  apt-get install -y -qq docker-compose-plugin >/dev/null
fi

echo "==> [2/6] Menyiapkan deploy/.env & folder data..."
mkdir -p "${DEPLOY_DIR}/data"
if [[ ! -f "${ENV_FILE}" ]]; then
  cp "${ENV_EXAMPLE}" "${ENV_FILE}"
  chmod 600 "${ENV_FILE}"
  echo "    Dibuat: ${ENV_FILE} (dari .env.example)"
fi
chmod 600 "${ENV_FILE}"

# Auto-generate APP_ACCESS_TOKEN bila masih kosong
if ! grep -q '^APP_ACCESS_TOKEN=.\+' "${ENV_FILE}"; then
  NEW_TOKEN="$(openssl rand -hex 32)"
  if grep -q '^APP_ACCESS_TOKEN=' "${ENV_FILE}"; then
    sed -i "s|^APP_ACCESS_TOKEN=.*|APP_ACCESS_TOKEN=${NEW_TOKEN}|" "${ENV_FILE}"
  else
    echo "APP_ACCESS_TOKEN=${NEW_TOKEN}" >> "${ENV_FILE}"
  fi
  echo "    APP_ACCESS_TOKEN dibuat otomatis di ${ENV_FILE} (izin 600)."
fi

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

if [[ -z "${OPENAI_API_KEY:-}" || "${OPENAI_API_KEY}" == "your_api_key_here" ]]; then
  echo "    PERINGATAN: OPENAI_API_KEY di ${ENV_FILE} masih kosong/placeholder."
  echo "    Fitur Chat AI & Scan Struk akan mengembalikan HTTP 503 sampai key diisi."
fi

echo "==> [3/6] Build & jalankan stack Docker Compose..."
COMPOSE_ARGS=(-f "${DEPLOY_DIR}/docker-compose.yml")
if [[ -n "${CLOUDFLARE_TUNNEL_TOKEN:-}" ]]; then
  echo "    CLOUDFLARE_TUNNEL_TOKEN terdeteksi -> mengaktifkan profile cloudflare."
  COMPOSE_ARGS+=(--profile cloudflare)
fi

docker compose "${COMPOSE_ARGS[@]}" up -d --build

echo "==> [4/6] Menunggu /api/health siap di http://127.0.0.1:8080..."
READY=0
for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8080/api/health >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 2
done
if [[ "${READY}" -ne 1 ]]; then
  echo "GAGAL: /api/health belum merespons. Cek log: docker compose -f ${DEPLOY_DIR}/docker-compose.yml logs"
  exit 1
fi
echo "    Health check OK:"
curl -fsS http://127.0.0.1:8080/api/health
echo ""

echo "==> [5/6] Memasang cron backup harian SQLite WAL (03:00, retensi 14 hari)..."
chmod +x "${BACKUP_SCRIPT}"
CRON_LINE="0 3 * * * ${BACKUP_SCRIPT} >> /var/log/dompet-ai-backup.log 2>&1"
(crontab -l 2>/dev/null | grep -vF "${BACKUP_SCRIPT}" || true; echo "${CRON_LINE}") | crontab -

echo "==> [6/6] Mengonfigurasi Tailscale Serve (bila Tailscale sudah aktif)..."
if command -v tailscale >/dev/null 2>&1 && tailscale status >/dev/null 2>&1; then
  tailscale serve --bg 8080
  echo "    Tailscale Serve aktif:"
  tailscale serve status || true
else
  echo "    Tailscale belum terpasang/login. Setelah 'tailscale up', jalankan:"
  echo "      tailscale serve --bg 8080"
fi

echo ""
echo "====================================================================="
echo "  SELESAI! DompetAI berjalan di ${REPO_DIR}"
echo "  - Lokal LXC   : http://127.0.0.1:8080"
echo "  - File Secret : ${ENV_FILE} (chmod 600)"
echo "  - Backup DB   : ${BACKUP_SCRIPT} (cron harian 03:00)"
echo "  - Cloudflare  : $([[ -n "${CLOUDFLARE_TUNNEL_TOKEN:-}" ]] && echo "AKTIF (profile cloudflare)" || echo "Belum diisi CLOUDFLARE_TUNNEL_TOKEN")"
echo "====================================================================="
