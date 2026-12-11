@echo off
cd /d "%~dp0"
echo ============================================
echo  Multi-Site Accounting System - Setup
echo ============================================
echo.
echo Step 1: Installing Python dependencies...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo ERROR: Failed to install dependencies.
    pause
    exit /b 1
)
echo.
echo Step 2: Initializing database with schema and seed data...
python demo.py
if %errorlevel% neq 0 (
    echo ERROR: Failed to initialize database.
    pause
    exit /b 1
)
echo.
echo ============================================
echo  Setup complete!
echo ============================================
echo.
echo To start the web server:  start_web.bat   (or: python app.py)
echo Then open: http://127.0.0.1:5000
echo.
echo Demo login credentials:
echo   username: admin1   password: admin1
echo   username: accountant1   password: accountant1
echo   username: manager1   password: manager1
echo.
pause
