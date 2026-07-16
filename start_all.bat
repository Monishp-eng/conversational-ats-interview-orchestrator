@echo off
echo ===================================================
echo   Starting ATS Orchestrator Unified Monolith App
echo ===================================================

:: Start local API Gateway Monolith
start "API Monolith" /B cmd /c "python backend/gateway/main.py"

:: Wait 3 seconds for backend to start loading models
timeout /t 3 /nobreak > nul

:: Start Vite Frontend Dev Server
start "Vite Frontend" /B cmd /c "npm run dev --prefix frontend"

echo.
echo Application is starting up!
echo   - Backend API:   http://localhost:8000
echo   - Frontend UI:   http://localhost:8080
echo.
echo Press Ctrl+C in this terminal window to stop all services.
echo ===================================================

:: Keep batch script running to keep processes alive in background
pause > nul
