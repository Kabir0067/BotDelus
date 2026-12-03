# Launch the full local BotDelus stack on Windows
# Usage: .\scripts\dev.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$BackEnd = Join-Path $Root "Back-End"
$FrontEnd = Join-Path $Root "Front-End"
$Py = Join-Path $BackEnd ".venv\Scripts\python.exe"

if (-not (Test-Path $Py)) {
    Write-Error "Virtualenv not found at $Py"
}

Write-Host "Starting BotDelus local stack..." -ForegroundColor Cyan

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BackEnd'; & '$Py' manage.py migrate --noinput; & '$Py' manage.py runserver 0.0.0.0:8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$FrontEnd'; npm run dev"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BackEnd'; & '$Py' manage.py run_scheduler"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BackEnd'; & '$Py' manage.py run_telegram_bots"

$envText = if (Test-Path (Join-Path $BackEnd ".env")) { Get-Content (Join-Path $BackEnd ".env") -Raw } else { "" }
if ($envText -match "WALLET_TELEGRAM_BOT_TOKEN=\S+" -and $envText -match "WALLET_TELEGRAM_CHAT_ID=\S+") {
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BackEnd'; & '$Py' manage.py run_wallet_bot"
}

Write-Host "Frontend: http://localhost:5173 | API Docs: http://localhost:8000/api/docs/" -ForegroundColor Green
