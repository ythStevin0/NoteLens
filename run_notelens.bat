@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
) else if exist "python\python.exe" (
    set "PY=python\python.exe"
) else (
    set "PY=python"
)

echo Menjalankan NoteLens di http://127.0.0.1:8765 (Mode Search-only default)...
"%PY%" notelens.py serve --open-browser
endlocal
