@echo off
setlocal enabledelayedexpansion

echo ============================================
echo   MediBridge - Starting Application Stack
echo ============================================

set "ROOT_DIR=%~dp0"
set "BACKEND_DIR=%ROOT_DIR%backend"
set "FRONTEND_DIR=%ROOT_DIR%frontend"
set "BACKEND_PORT=8010"
set "FRONTEND_PORT=5174"

if not exist "%BACKEND_DIR%\.venv\Scripts\python.exe" (
    echo [ERROR] Backend virtual environment not found at "%BACKEND_DIR%\.venv".
    echo Please create it and install requirements.txt first.
    pause
    exit /b 1
)

if not exist "%FRONTEND_DIR%\node_modules" (
    echo [INFO] Installing frontend dependencies...
    pushd "%FRONTEND_DIR%"
    call npm install
    popd
)

echo [1/4] Applying database migrations...
pushd "%BACKEND_DIR%"
call "%BACKEND_DIR%\.venv\Scripts\alembic.exe" upgrade head
if errorlevel 1 (
    echo [ERROR] Database migration failed.
    popd
    pause
    exit /b 1
)

echo [2/4] Ensuring development demo data is seeded...
call "%BACKEND_DIR%\.venv\Scripts\python.exe" seed_dev.py
popd

echo [3/4] Starting FastAPI backend on http://127.0.0.1:%BACKEND_PORT% ...
start "MediBridge Backend (Port %BACKEND_PORT%)" cmd /k "cd /d "%BACKEND_DIR%" && "%BACKEND_DIR%\.venv\Scripts\uvicorn.exe" app.main:app --host 127.0.0.1 --port %BACKEND_PORT% --reload"

echo [4/4] Starting Vite frontend on http://localhost:%FRONTEND_PORT% ...
start "MediBridge Frontend (Port %FRONTEND_PORT%)" cmd /k "cd /d "%FRONTEND_DIR%" && set VITE_BACKEND_URL=http://127.0.0.1:%BACKEND_PORT% && set VITE_API_BASE_URL=/api/v1 && npm run dev -- --port %FRONTEND_PORT%"

timeout /t 3 /nobreak >nul
start "" "http://localhost:%FRONTEND_PORT%"

echo.
echo MediBridge is running!
echo   Frontend: http://localhost:%FRONTEND_PORT%
echo   Backend:  http://127.0.0.1:%BACKEND_PORT%
echo   API Docs: http://127.0.0.1:%BACKEND_PORT%/docs
echo.
endlocal
