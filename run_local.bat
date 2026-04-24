@echo off
REM ─────────────────────────────────────────────────────────────────────────
REM run_local.bat  —  start all services on Windows (CPU, webcam)
REM ─────────────────────────────────────────────────────────────────────────
cd /d "%~dp0"

IF NOT EXIST "frontend\dist" (
    echo [frontend] Building React app...
    cd frontend
    call npm install
    call npm run build
    cd ..
)

echo [backend] Starting FastAPI on port 8000...
start "crowd-backend" cmd /c "set CROWD_CONFIG=config.yaml && uvicorn backend.main:app --host 0.0.0.0 --port 8000"

timeout /t 2 /nobreak >nul

echo [pipeline] Starting detection pipeline...
echo            Press q in the video window to stop.
set CROWD_CONFIG=config.yaml
python detection\pipeline.py

echo.
echo Done. Close the backend window manually.
pause
