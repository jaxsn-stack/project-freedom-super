@echo off
REM Windows batch script to start development environment

echo.
echo 🚀 Starting Lottery Prediction UI Development Environment
echo.

REM Start backend
echo 📍 Backend Server...
cd backend

if not exist venv (
    echo Creating Python virtual environment...
    python -m venv venv
)

call venv\Scripts\activate.bat
pip install -r requirements.txt > nul 2>&1
echo ✓ Backend dependencies installed

echo.
echo Starting FastAPI server on http://localhost:8000
start cmd /k "uvicorn app.main:app --reload"

REM Wait for backend to start
timeout /t 3 /nobreak > nul

REM Start frontend
echo.
echo 📍 Frontend Setup...
cd ..\frontend

if not exist node_modules (
    echo Installing frontend dependencies...
    call npm install > nul 2>&1
)

echo ✓ Frontend dependencies installed

echo.
echo Starting React development server on http://localhost:3000
start cmd /k "npm run dev"

echo.
echo ✅ Development Environment Started!
echo.
echo Frontend: http://localhost:3000
echo Backend: http://localhost:8000
echo Backend Docs: http://localhost:8000/docs
echo.
echo Close the command windows to stop servers.
echo.

cd ../..
