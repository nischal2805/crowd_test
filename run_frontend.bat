@echo off
REM ─────────────────────────────────────────────────────────────────────────
REM run_frontend.bat  —  run React dev server on LAPTOP (Windows)
REM
REM Proxies /api/* → Jetson backend.
REM Edit JETSON_IP below or set it as an env var before running.
REM ─────────────────────────────────────────────────────────────────────────
set JETSON_IP=10.30.157.240
if not "%1"=="" set JETSON_IP=%1

cd /d "%~dp0frontend"

echo === Crowd Monitor - Frontend (laptop) ===
echo Proxying /api to http://%JETSON_IP%:8000
echo Open: http://localhost:5173
echo.

set VITE_BACKEND_URL=%JETSON_IP%
call npm install
call npm run dev
