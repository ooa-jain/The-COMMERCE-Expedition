@echo off
REM ─── ERMMCEO local dev launcher (Windows) ──────────────────────
setlocal
cd /d "%~dp0"

if not exist .venv (
    echo [setup] Creating virtual environment...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo [setup] Installing requirements...
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

echo.
echo ────────────────────────────────────────────────────────────────
echo  ERMMCEO is starting...
echo  Public form:   http://localhost:8000/
echo  Admin login:   http://localhost:8000/admin/login
echo  Default creds: commerce / adminjain   (change in .env)
echo  Press Ctrl+C to stop.
echo ────────────────────────────────────────────────────────────────
echo.

uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
