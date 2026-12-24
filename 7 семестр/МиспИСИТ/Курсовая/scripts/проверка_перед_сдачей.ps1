# Быстрая проверка перед защитой (из корня курсовой)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $root
$appDir = Join-Path $root "app"
$healthUrl = "http://127.0.0.1:4319/api/health"

function Wait-IsupHealth {
  for ($i = 0; $i -lt 40; $i++) {
    try {
      $r = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec 2
      if ($r.StatusCode -eq 200) { return $true }
    } catch {}
    Start-Sleep -Milliseconds 500
  }
  return $false
}

function Start-IsupServerIfNeeded {
  if (Wait-IsupHealth) {
    Write-Host "Сервер уже слушает 4319." -ForegroundColor DarkGray
    return $null
  }
  Write-Host "Запуск node server.js в фоне..." -ForegroundColor Yellow
  $proc = Start-Process -FilePath "node" -ArgumentList "server.js" -WorkingDirectory $appDir -PassThru -WindowStyle Hidden
  if (-not (Wait-IsupHealth)) {
    if ($proc -and -not $proc.HasExited) { $proc | Stop-Process -Force -ErrorAction SilentlyContinue }
    throw "Не удалось дождаться $healthUrl — проверьте PostgreSQL (install_db.ps1)."
  }
  return $proc
}

Set-Location $root

Write-Host "1/4 База PostgreSQL..." -ForegroundColor Cyan
& powershell -ExecutionPolicy Bypass -File (Join-Path $root "install_db.ps1")

$serverProc = Start-IsupServerIfNeeded

Write-Host "2/4 API-тесты (8 проверок UC)..." -ForegroundColor Cyan
Set-Location $appDir
npm test 2>&1 | Tee-Object -FilePath (Join-Path $root "evidence\api-tests.txt")
if ($LASTEXITCODE -ne 0) { throw "npm test завершился с ошибкой" }

Write-Host "3/4 Сквозной демо-сценарий..." -ForegroundColor Cyan
node scripts/run_demo.mjs 2>&1 | Tee-Object -FilePath (Join-Path $root "evidence\demo-flow-run.txt")

Write-Host "4/4 Готово. UI: http://127.0.0.1:4319" -ForegroundColor Green
if ($serverProc) {
  Write-Host "Сервер запущен этим скриптом (PID $($serverProc.Id)). Остановите окно node или taskkill при необходимости." -ForegroundColor DarkGray
}