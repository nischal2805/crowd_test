@echo off
REM ─────────────────────────────────────────────────────────────────────────
REM run_local.bat  —  start all services on the laptop (Windows)
REM
REM Runs: FastAPI backend + detection pipeline + React dev server
REM Stream source: set stream.source in config.yaml to your RPi/Jetson RTSP URL
REM ─────────────────────────────────────────────────────────────────────────
cd /d "%~dp0"

echo === Crowd Monitor - laptop ===
echo Backend:  http://localhost:8000
echo Frontend: http://localhost:5173
echo.

echo [backend] Starting FastAPI...
start "crowd-backend" cmd /c "set CROWD_CONFIG=config.yaml && uvicorn backend.main:app --host 0.0.0.0 --port 8000 --log-level warning"

timeout /t 2 /nobreak >nul

echo [pipeline] Starting detection pipeline...
start "crowd-pipeline" cmd /c "set CROWD_CONFIG=config.yaml && python detection\pipeline.py"

timeout /t 2 /nobreak >nul

echo [frontend] Starting React dev server...
start "crowd-frontend" cmd /c "cd frontend && npm install --silent && set VITE_BACKEND_URL=localhost && npm run dev"

echo.
echo All services starting in separate windows.
echo Open http://localhost:5173 in your browser.
echo Close each window manually to stop.
pause
