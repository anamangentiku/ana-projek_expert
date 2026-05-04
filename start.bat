@echo off
REM ============================================
REM start.bat — Script untuk Windows
REM Double-click untuk menjalankan backend
REM ============================================

echo 🚀 Smart Academic Assistant — Starting...
echo.

REM Cek Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python tidak ditemukan. Install dari python.org
    pause
    exit /b
)

REM Cek .env
if not exist "backend\.env" (
    echo ⚠️  File .env tidak ditemukan.
    copy "backend\.env.example" "backend\.env"
    echo    Edit backend\.env dan isi ANTHROPIC_API_KEY kamu!
    echo.
    notepad backend\.env
)

REM Install dependencies
echo 📦 Menginstall dependencies...
cd backend
pip install -r requirements.txt

echo.
echo ✅ Server berjalan di http://localhost:5000
echo 🌐 Buka frontend\index.html di browser kamu
echo.
python app.py
pause
