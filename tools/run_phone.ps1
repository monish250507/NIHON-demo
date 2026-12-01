# Builds the app and serves it (API + installable web app) on your Wi-Fi so a phone can open it.
# Usage:  powershell -ExecutionPolicy Bypass -File tools\run_phone.ps1
$root = Split-Path -Parent $PSScriptRoot
Push-Location "$root\frontend"
npm run build
Pop-Location
$ip = (& "$root\backend\.venv\Scripts\python.exe" -c "from app.api.phone import lan_ips; print((lan_ips() or ['localhost'])[0])")
Write-Host ""
Write-Host "Open this page ON THIS COMPUTER to get the QR code:  http://localhost:8000/phone" -ForegroundColor Cyan
Write-Host "Phone address (same Wi-Fi):                          http://${ip}:8000" -ForegroundColor Cyan
Write-Host ""
Push-Location "$root\backend"
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Pop-Location
