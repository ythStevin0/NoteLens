@echo off
setlocal
cd /d "%~dp0"

set "MODEL=models\gguf\qwen2.5-3b-instruct-q4_k_m.gguf"
if not exist "%MODEL%" (
    echo Model GGUF tidak ditemukan di %MODEL%
    pause
    exit /b 1
)

set "LLAMA_EXE="
if exist "models\llama\llama-server.exe" (
    set "LLAMA_EXE=models\llama\llama-server.exe"
) else if exist "%LOCALAPPDATA%\Microsoft\WinGet\Packages\ggml.llamacpp_Microsoft.Winget.Source_8wekyb3d8bbwe\llama-server.exe" (
    set "LLAMA_EXE=%LOCALAPPDATA%\Microsoft\WinGet\Packages\ggml.llamacpp_Microsoft.Winget.Source_8wekyb3d8bbwe\llama-server.exe"
) else (
    for %%I in (llama-server.exe) do set "LLAMA_EXE=%%~$PATH:I"
)

if "%LLAMA_EXE%"=="" (
    echo llama-server.exe tidak ditemukan. Pastikan ggml.llamacpp sudah terpasang.
    pause
    exit /b 1
)

echo Menjalankan llama-server di http://127.0.0.1:8080/v1 dengan model %MODEL% ...
"%LLAMA_EXE%" -m "%MODEL%" --alias qwen2.5:3b --host 127.0.0.1 --port 8080 -c 4096
endlocal
