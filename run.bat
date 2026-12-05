@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Chua co .venv. Hay tao moi truong theo README.md truoc.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m app.main
