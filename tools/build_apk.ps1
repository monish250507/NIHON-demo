# Builds the Android app and saves it as apk\nihon.apk, ready to be downloaded from http://<laptop>:8000/phone
#
# Usage (from the project folder):
#   powershell -ExecutionPolicy Bypass -File tools\build_apk.ps1
#   powershell -ExecutionPolicy Bypass -File tools\build_apk.ps1 -Server http://192.168.1.7:8000   (use your laptop's own Wi-Fi address)
#
# -Server is the address the app uses to find the server on this laptop. It is baked in as the default
# (the app lets you change it). Without it, this laptop's Wi-Fi address is used.
param([string]$Server = "")
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$sdk  = Join-Path $env:LOCALAPPDATA "Android\Sdk"
$jbr  = "C:\Program Files\Android\Android Studio\jbr"   # the JDK that ships with Android Studio (21). The PC's own newer JDK is too new for this Gradle.

if (-not (Test-Path "$jbr\bin\java.exe")) { throw "Android Studio's JDK was not found at $jbr. Install Android Studio first." }
if (-not (Test-Path "$sdk\platforms"))   { throw "The Android SDK was not found at $sdk. Open Android Studio once so it installs it." }

if (-not $Server) {
    Push-Location "$root\backend"
    $ip = (& ".\.venv\Scripts\python.exe" -c "from app.api.phone import lan_ips; print((lan_ips() or ['localhost'])[0])").Trim()
    Pop-Location
    $Server = "http://${ip}:8000"
}
Write-Host "Default server address inside the app: $Server" -ForegroundColor Cyan

$env:JAVA_HOME = $jbr
$env:ANDROID_HOME = $sdk
$env:ANDROID_SDK_ROOT = $sdk
$env:VITE_DEFAULT_SERVER = $Server
"sdk.dir=" + ($sdk -replace '\\', '/') | Set-Content -Path "$root\frontend\android\local.properties" -Encoding ascii

Write-Host "1/3 Building the web app and copying it into the Android project..." -ForegroundColor Cyan
Push-Location "$root\frontend"
npm run build:app
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "The web build failed." }
Pop-Location

Write-Host "2/3 Building the APK with Gradle (the first run downloads Android libraries and can take several minutes)..." -ForegroundColor Cyan
Push-Location "$root\frontend\android"
& .\gradlew.bat assembleDebug --console=plain
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "The Gradle build failed." }
Pop-Location

Write-Host "3/3 Saving the app file..." -ForegroundColor Cyan
$built = "$root\frontend\android\app\build\outputs\apk\debug\app-debug.apk"
if (-not (Test-Path $built)) { throw "Gradle finished but $built is missing." }
New-Item -ItemType Directory -Force -Path "$root\apk" | Out-Null
Copy-Item $built "$root\apk\nihon.apk" -Force
Set-Content -Path "$root\apk\server.txt" -Value $Server -Encoding ascii   # lets /phone and run_phone.ps1 notice when the Wi-Fi address changes
$kb = [math]::Round((Get-Item "$root\apk\nihon.apk").Length / 1KB)
Write-Host ""
Write-Host "Done: apk\nihon.apk ($kb KB). Start the server, then open http://localhost:8000/phone for the QR code." -ForegroundColor Green
