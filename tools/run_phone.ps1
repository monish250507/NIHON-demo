# Serves NIHON on your Wi-Fi: the website (also at http://localhost:8000 on this laptop) and the Android app download.
# Usage (from the project folder):  powershell -ExecutionPolicy Bypass -File tools\run_phone.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Push-Location "$root\frontend"
npm run build
Pop-Location

# This laptop's current Wi-Fi address (it can change from day to day)
Push-Location "$root\backend"
$ip = (& ".\.venv\Scripts\python.exe" -c "from app.api.phone import lan_ips; print((lan_ips() or ['localhost'])[0])").Trim()
Pop-Location
$server = "http://${ip}:8000"

# The Android app has a default server address built in. Rebuild it (a few minutes) when it is missing or the address changed.
$apk  = "$root\apk\nihon.apk"
$baked = if (Test-Path "$root\apk\server.txt") { (Get-Content "$root\apk\server.txt" -Raw).Trim() } else { "" }
if (-not (Test-Path $apk)) {
    Write-Host "Building the Android app for $server ..." -ForegroundColor Yellow
    & "$root\tools\build_apk.ps1" -Server $server
} elseif ($baked -ne $server) {
    Write-Host "The app was built for '$baked' but this laptop is now $server. Rebuilding the app..." -ForegroundColor Yellow
    & "$root\tools\build_apk.ps1" -Server $server
}

Write-Host ""
Write-Host "On this laptop:             http://localhost:8000" -ForegroundColor Cyan
Write-Host "QR code + app download:     http://localhost:8000/phone   (open this on the laptop)" -ForegroundColor Cyan
Write-Host "Phone address (same Wi-Fi): $server" -ForegroundColor Cyan
Write-Host ""
Push-Location "$root\backend"
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Pop-Location
