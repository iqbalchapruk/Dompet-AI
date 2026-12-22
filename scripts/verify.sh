#!/usr/bin/env bash
set -euo pipefail

# Verifikasi lokal DompetAI (backend + frontend + compose).
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "==> [1/3] Backend: py_compile & pytest"
cd "${ROOT_DIR}/backend"
python3 -m py_compile app/*.py app/routers/*.py app/services/*.py tests/*.py
if python3 -m pytest --version >/dev/null 2>&1; then
  python3 -m pytest -v
else
  echo "    Skip pytest (tidak terpasang di env ini)."
fi

echo "==> [2/3] Frontend: npm build"
cd "${ROOT_DIR}/frontend"
if command -v npm >/dev/null 2>&1 && [[ -d node_modules ]]; then
  npm run build
else
  echo "    Skip npm run build (node_modules belum terpasang)."
fi

echo "==> [3/3] Deploy: docker compose config"
cd "${ROOT_DIR}"
if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  TMP_ENV="$(mktemp)"
  cp deploy/.env.example "${TMP_ENV}"
  docker compose -f deploy/docker-compose.yml --env-file "${TMP_ENV}" config -q
  rm -f "${TMP_ENV}"
  echo "    OK: docker-compose.yml valid."
else
  echo "    Skip docker compose config (docker belum terpasang)."
fi

echo "SELESAI: verifikasi selesai."
