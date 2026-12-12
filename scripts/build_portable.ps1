# Skrip pengemasan portabel Windows untuk flashdisk (Rilis 2)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Error "Virtual environment .venv belum ada. Jalankan uv venv terlebih dahulu."
}

.venv\Scripts\python.exe -m pip show pyinstaller 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    uv pip install --python .venv\Scripts\python.exe pyinstaller
}

.venv\Scripts\pyinstaller.exe `
    --noconfirm `
    --clean `
    --onedir `
    --name NoteLens `
    --add-data "app/ui;app/ui" `
    --add-data "config.yaml;." `
    notelens.py

if (Test-Path "models") {
    Copy-Item -Recurse -Force "models" "dist\NoteLens\models"
}
New-Item -ItemType Directory -Force -Path "dist\NoteLens\data\.notelens" | Out-Null
Write-Host "Paket portabel siap di dist\NoteLens\"
