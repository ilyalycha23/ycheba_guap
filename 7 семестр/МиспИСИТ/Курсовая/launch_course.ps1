# Запуск курсовой: поднять БД (install_db.ps1) и открыть сайт на http://127.0.0.1:4319
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$appDir = Join-Path $root "app"

$env:PGUSER = "postgres"
$env:PGHOST = "127.0.0.1"
$env:PGPORT = "55441"
$env:PGPASSWORD = ""

Write-Output "ИСУП — подготовка базы и запуск сервера..."
# Шаг 1: пересоздать isup (01…04.sql) — данные seed сбрасываются.
& powershell -ExecutionPolicy Bypass -File (Join-Path $root "install_db.ps1")
if ($LASTEXITCODE -ne 0) {
  Write-Output ""
  Write-Output "База не подготовилась. Установите PostgreSQL 18 (Установить_всё.cmd)."
  exit 1
}

if (-not (Test-Path (Join-Path $appDir "node_modules"))) {
  Write-Output "Устанавливаю npm-пакеты..."
  Push-Location $appDir
  & npm install
  $code = $LASTEXITCODE
  Pop-Location
  if ($code -ne 0) {
    Write-Output ""
    Write-Output "npm install не удался. Запустите Установить_всё.cmd или установите Node.js."
    exit 1
  }
}

# Шаг 2: зависимости Node; шаг 3: браузер; шаг 4: node server.js (блокирует окно).
Start-Process "http://127.0.0.1:4319"
Write-Output "Откройте http://127.0.0.1:4319"
Write-Output "Учётные записи — в файле Справка_для_защиты.txt"
Write-Output "Базу в pgAdmin: Открыть_базу.cmd"
Write-Output "Не закрывайте это окно во время работы с системой."
Write-Output ""

Push-Location $appDir
try {
  & node server.js
  $code = $LASTEXITCODE
} finally {
  Pop-Location
}

if ($code -ne 0) {
  Write-Output ""
  Write-Output "Сервер остановился с ошибкой. Возможно, порт 4319 занят — закройте старое окно курсовой."
  exit $code
}