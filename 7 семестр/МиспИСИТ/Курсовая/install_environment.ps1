# Установить_всё.cmd: winget → PostgreSQL 18, pgAdmin, Node 20, npm install в app\.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$appDir = Join-Path $root "app"
$pgPsql = "C:\Program Files\PostgreSQL\18\bin\psql.exe"

# Вывод заголовка шага установки.
function Write-Step([string]$Message) {
  Write-Output ""
  Write-Output "== $Message"
}

# Обновить PATH после winget (node/npm в новом процессе).
function Refresh-ShellPath {
  $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
    [System.Environment]::GetEnvironmentVariable("Path", "User")
}

# Проверка наличия winget (App Installer).
function Test-WingetOk {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw @"
На этом компьютере нет winget (менеджер установки Windows).
Установите «Установщик приложений» / App Installer из Microsoft Store и запустите скрипт снова.
"@
  }
}

# Установка пакета с повышением прав; допускает код «уже установлено».
function Invoke-WingetInstall([string]$PackageId, [string]$Title) {
  Test-WingetOk
  Write-Step $Title
  Write-Output "Может появиться окно UAC — подтвердите права администратора."
  Write-Output "Загрузка и установка могут занять несколько минут."

  $wingetArgs = @(
    "install",
    "--id", $PackageId,
    "--exact",
    "--source", "winget",
    "--accept-package-agreements",
    "--accept-source-agreements"
  )

  $proc = Start-Process -FilePath "winget" -ArgumentList $wingetArgs -Wait -PassThru -Verb RunAs
  $code = $proc.ExitCode
  if ($code -eq 0) {
    Write-Output "Установлено: $Title"
    return
  }

  # Уже установлено / подходящая версия уже есть
  if ($code -in @(-1978335189, -1978335212, 2316632101)) {
    Write-Output "Похоже, уже установлено: $Title (код winget $code)"
    return
  }

  Write-Output "winget завершился с кодом $code. Проверяю результат вручную..."
}

# Путь к pgAdmin4.exe после установки PostgreSQL.
function Find-PgAdminExe {
  $candidates = @(
    "C:\Program Files\PostgreSQL\18\pgAdmin 4\runtime\pgAdmin4.exe",
    (Join-Path $env:ProgramFiles "pgAdmin 4\runtime\pgAdmin4.exe")
  )
  foreach ($path in $candidates) {
    if (Test-Path $path) { return $path }
  }
  $found = Get-ChildItem -Path (Join-Path $env:ProgramFiles "PostgreSQL") -Filter pgAdmin4.exe -Recurse -ErrorAction SilentlyContinue |
    Select-Object -First 1
  if ($found) { return $found.FullName }
  return $null
}

Write-Output "ИСУП — автоматическая установка всего необходимого"
Write-Output "Папка курсовой: $root"
Write-Output "Нужны: интернет, Windows 10/11, права администратора для установки ПО."

if (-not (Test-Path $pgPsql)) {
  Invoke-WingetInstall "PostgreSQL.PostgreSQL.18" "PostgreSQL 18 (утилиты БД, обычно вместе с pgAdmin)"
  Refresh-ShellPath
} else {
  Write-Output "PostgreSQL 18 уже найден: $pgPsql"
}

if (-not (Test-Path $pgPsql)) {
  throw @"
PostgreSQL 18 не обнаружен по пути:
  C:\Program Files\PostgreSQL\18\bin
Перезагрузите компьютер и запустите Установить_всё.cmd ещё раз.
Если не помогло — установите PostgreSQL 18 вручную с postgresql.org (компонент pgAdmin).
"@
}

$pgAdmin = Find-PgAdminExe
if (-not $pgAdmin) {
  Invoke-WingetInstall "PostgreSQL.pgAdmin" "pgAdmin 4"
  Refresh-ShellPath
  $pgAdmin = Find-PgAdminExe
}
if ($pgAdmin) {
  Write-Output "pgAdmin 4: $pgAdmin"
} else {
  Write-Output "Внимание: pgAdmin пока не найден. Открыть_базу.cmd может не сработать до установки pgAdmin."
}

$nodeVersion = $null
try {
  Refresh-ShellPath
  $nodeVersion = & node --version 2>$null
} catch {
  $nodeVersion = $null
}

if (-not $nodeVersion) {
  Invoke-WingetInstall "OpenJS.NodeJS.20" "Node.js 20 LTS"
  Refresh-ShellPath
  $nodeVersion = & node --version
}

if (-not $nodeVersion) {
  throw "Node.js не найден после установки. Перезапустите компьютер и повторите скрипт."
}
Write-Output "Node.js: $nodeVersion"

if (-not (Test-Path (Join-Path $appDir "package.json"))) {
  throw "Не найдена папка app с package.json рядом со скриптом."
}

Write-Step "Загрузка npm-пакетов для веб-приложения"
Push-Location $appDir
& npm install
if ($LASTEXITCODE -ne 0) {
  Pop-Location
  throw "npm install завершился с ошибкой $LASTEXITCODE"
}
Pop-Location
Write-Output "npm install выполнен."

Write-Step "Готово"
Write-Output "Дальше на этом компьютере:"
Write-Output "  1. Запустить_курсовую.cmd — подготовить базу и открыть сайт http://127.0.0.1:4319"
Write-Output "  2. Открыть_базу.cmd — показать базу в pgAdmin"
Write-Output ""
Write-Output "Скопируйте на ноутбук всю папку сдачи целиком (включая _pgdata, app, sql)."