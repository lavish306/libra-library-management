@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || goto error
)
fc /b requirements.txt .venv\libra-requirements.txt >nul 2>&1
if errorlevel 1 (
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto error
  copy /y requirements.txt .venv\libra-requirements.txt >nul
)
.venv\Scripts\python.exe main.py
if errorlevel 1 goto error
exit /b 0
:error
echo Could not start LIBRA 2.0. Check Python, disk access and port 5050. See README.md.
pause
exit /b 1
