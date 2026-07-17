@echo off
echo ===================================================
echo   Starting ATS Orchestrator Unified Monolith App
echo ===================================================

:: Fix: Skip TensorFlow (incompatible with numpy 2.x)
set USE_TF=0
set TF_CPP_MIN_LOG_LEVEL=3

:: Start local API Gateway Monolith
start "API Monolith" /B cmd /c "set USE_TF=0 && set TF_CPP_MIN_LOG_LEVEL=3 && python backend/gateway/main.py"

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
