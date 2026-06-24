#!/usr/bin/env bash
# ─── ERMMCEO local dev launcher (macOS / Linux) ─────────────────
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "[setup] Creating virtual environment..."
  python3 -m venv .venv
fi
source .venv/bin/activate

echo "[setup] Installing requirements..."
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

cat <<'BANNER'
────────────────────────────────────────────────────────────────
 ERMMCEO is starting...
 Public form:   http://localhost:8000/
 Admin login:   http://localhost:8000/admin/login
 Default creds: commerce / adminjain   (change in .env)
 Press Ctrl+C to stop.
────────────────────────────────────────────────────────────────
BANNER

uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
