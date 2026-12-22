@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" -c "import psycopg,cryptography; assert psycopg.__version__=='3.3.10' and cryptography.__version__=='48.0.1'" >nul 2>nul
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 exit /b 1
)
if "%~1"=="--gui" (
    ".venv\Scripts\python.exe" -m lab.interface
) else (
    ".venv\Scripts\python.exe" main.py %*
)
exit /b %errorlevel%
