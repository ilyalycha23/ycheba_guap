# pgAdmin: старт кластера _pgdata, сервер «ИСУП курсовая» :55441, показ таблицы payment (без пересоздания БД).
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$data = Join-Path $root "_pgdata"
$log = Join-Path $root "_pg.log"
$env:PGCLIENTENCODING = "UTF8"
$env:PGUSER = "postgres"
$env:PGHOST = "127.0.0.1"
$env:PGPORT = "55441"
$env:PGPASSWORD = ""
$serverName = "ИСУП курсовая"

# Находит psql/pg_ctl и pgAdmin4.exe (PostgreSQL 18).
function Resolve-IsupToolPaths {
  $bin = "C:\Program Files\PostgreSQL\18\bin"
  $psql = Join-Path $bin "psql.exe"
  if (-not (Test-Path $psql)) {
    $alt = Get-ChildItem -Path (Join-Path $env:ProgramFiles "PostgreSQL") -Filter psql.exe -Recurse -ErrorAction SilentlyContinue |
      Where-Object { $_.FullName -match "\\18\\bin\\psql\.exe$" } | Select-Object -First 1
    if ($alt) { $bin = Split-Path $alt.FullName -Parent }
    $psql = Join-Path $bin "psql.exe"
  }

  $pgAdminCandidates = @(
    "C:\Program Files\PostgreSQL\18\pgAdmin 4\runtime\pgAdmin4.exe",
    (Join-Path $env:ProgramFiles "pgAdmin 4\runtime\pgAdmin4.exe")
  )
  $pgAdmin = $pgAdminCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
  if (-not $pgAdmin) {
    $found = Get-ChildItem -Path (Join-Path $env:ProgramFiles "PostgreSQL") -Filter pgAdmin4.exe -Recurse -ErrorAction SilentlyContinue |
      Select-Object -First 1
    if ($found) { $pgAdmin = $found.FullName }
  }

  $pgAdminPython = $null
  if ($pgAdmin) {
    $pgAdminRoot = Split-Path (Split-Path $pgAdmin -Parent) -Parent
    $pgAdminPython = Join-Path $pgAdminRoot "python\python.exe"
    if (-not (Test-Path $pgAdminPython)) {
      $pgAdminPython = "C:\Program Files\PostgreSQL\18\pgAdmin 4\python\python.exe"
    }
  }

  return @{ Bin = $bin; Psql = $psql; PgAdmin = $pgAdmin; PgAdminPython = $pgAdminPython }
}

$tools = Resolve-IsupToolPaths
$bin = $tools.Bin
$psql = $tools.Psql
$pgAdmin = $tools.PgAdmin
$pgAdminPython = $tools.PgAdminPython

if (-not (Test-Path $psql)) {
  throw "Не найден PostgreSQL 18. Сначала запустите Установить_всё.cmd"
}
if (-not $pgAdmin -or -not (Test-Path $pgAdmin)) {
  throw "Не найден pgAdmin 4. Сначала запустите Установить_всё.cmd"
}

if (-not (Test-Path (Join-Path $data "PG_VERSION"))) {
  Write-Output "Каталог базы ещё не создан. Сначала один раз запустите Запустить_курсовую.cmd."
  exit 1
}

$ready = & "$bin\pg_isready.exe" -h 127.0.0.1 -p 55441
if ($LASTEXITCODE -ne 0) {
  Write-Output "Запускаю локальный сервер PostgreSQL на порту 55441..."
  & "$bin\pg_ctl.exe" -D $data -l $log start
  Start-Sleep -Seconds 2
}

$exists = & $psql -h 127.0.0.1 -p 55441 -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'isup'"
if ($exists -ne "1") {
  Write-Output "База isup отсутствует. Создаю её скриптами поставки..."
  & powershell -ExecutionPolicy Bypass -File (Join-Path $root "install_db.ps1")
}

$registerPy = @'
import os, sqlite3, sys
db = os.path.join(os.environ["APPDATA"], "pgadmin", "pgadmin4.db")
if not os.path.exists(db):
    print("missing-db")
    sys.exit(0)
con = sqlite3.connect(db, timeout=10)
cur = con.cursor()
row = cur.execute(
    "SELECT id FROM server WHERE name = ? AND port = ?",
    ("ИСУП курсовая", 55441),
).fetchone()
if row:
    cur.execute(
        """
        UPDATE server
           SET host = '127.0.0.1',
               maintenance_db = 'isup',
               username = 'postgres',
               passexec_cmd = 'cmd /c echo.',
               passexec_expiration = 0,
               post_connection_sql = 'SET search_path TO isup, public;',
               connection_params = '{"sslmode": "prefer", "connect_timeout": 10}'
         WHERE id = ?
        """,
        (row[0],),
    )
    con.commit()
    print("exists", row[0])
else:
    user = cur.execute("SELECT id FROM user ORDER BY id LIMIT 1").fetchone()
    group = cur.execute("SELECT id FROM servergroup ORDER BY id LIMIT 1").fetchone()
    if not user or not group:
        print("no-user")
        sys.exit(1)
    cur.execute(
        """
        INSERT INTO server (
            user_id, servergroup_id, name, host, port, maintenance_db, username,
            comment, save_password, shared, kerberos_conn, connection_params,
            tunnel_port, tunnel_keep_alive, is_adhoc, db_res_type,
            passexec_cmd, passexec_expiration, post_connection_sql
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user[0], group[0], "ИСУП курсовая", "127.0.0.1", 55441, "isup", "postgres",
            "Учебная база курсовой работы, схема isup",
            0, 0, 0, '{"sslmode": "prefer", "connect_timeout": 10}',
            22, 0, 0, "databases", "cmd /c echo.", 0,
            "SET search_path TO isup, public;",
        ),
    )
    con.commit()
    print("inserted", cur.lastrowid)
cur.execute("DELETE FROM application_state")
con.commit()
print("cleared_state")
'@

$python = $null
if (Test-Path $pgAdminPython) { $python = $pgAdminPython }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $python = "python" }

$pgAdminWasRunning = [bool](Get-Process pgAdmin4 -ErrorAction SilentlyContinue)
$registerResult = "skipped"
if ($python) {
  $tmpPy = Join-Path $env:TEMP "isup_register_pgadmin.py"
  Set-Content -Path $tmpPy -Value $registerPy -Encoding UTF8
  $registerResult = (& $python $tmpPy | Select-Object -Last 1)
  Remove-Item $tmpPy -ErrorAction SilentlyContinue
}

if ($registerResult -eq "missing-db" -or $registerResult -eq "skipped") {
  if (-not $pgAdminWasRunning) {
    Write-Output "Первый запуск pgAdmin: создаю профиль и регистрирую сервер..."
    Start-Process $pgAdmin
    $deadline = (Get-Date).AddSeconds(45)
    do {
      Start-Sleep -Seconds 2
    } while (-not (Test-Path (Join-Path $env:APPDATA "pgadmin\pgadmin4.db")) -and (Get-Date) -lt $deadline)
    if ($python -and (Test-Path (Join-Path $env:APPDATA "pgadmin\pgadmin4.db"))) {
      $tmpPy = Join-Path $env:TEMP "isup_register_pgadmin.py"
      Set-Content -Path $tmpPy -Value $registerPy -Encoding UTF8
      $registerResult = (& $python $tmpPy | Select-Object -Last 1)
      Remove-Item $tmpPy -ErrorAction SilentlyContinue
    }
    Get-Process pgAdmin4 -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep -Seconds 2
    $pgAdminWasRunning = $false
  }
}

if ($registerResult -like "inserted*" -and $pgAdminWasRunning) {
  Write-Output "Сервер добавлен в pgAdmin, перезапускаю окно..."
  Get-Process pgAdmin4 -ErrorAction SilentlyContinue | Stop-Process -Force
  Start-Sleep -Seconds 2
  $pgAdminWasRunning = $false
}

Get-Process pgAdmin4 -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2
Write-Output "Открываю pgAdmin 4..."
Start-Process $pgAdmin

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class IsupUi {
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
  [DllImport("user32.dll")] public static extern void mouse_event(int dwFlags, int dx, int dy, int dwData, int dwExtraInfo);
}
"@
[void][IsupUi]::SetProcessDPIAware()

# Окно pgAdmin по заголовку (для UI-автоматизации).
function Get-PgAdminWindow {
  $root = [System.Windows.Automation.AutomationElement]::RootElement
  $cond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::NameProperty, "pgAdmin 4")
  return $root.FindFirst([System.Windows.Automation.TreeScope]::Children, $cond)
}

# Элемент виден в области экрана (не нулевой размер).
function Test-OnScreen($el) {
  $rect = $el.Current.BoundingRectangle
  if ([double]::IsInfinity($rect.X) -or [double]::IsInfinity($rect.Y)) { return $false }
  if ($rect.Width -le 1 -or $rect.Height -le 1) { return $false }
  if ($rect.X -lt 0 -or $rect.Y -lt 0) { return $false }
  return $true
}

# Узлы дерева pgAdmin с точным Name (Accessibility).
function Get-NamedNodes($window, [string]$name) {
  if (-not $window) { return @() }
  $all = $window.FindAll(
    [System.Windows.Automation.TreeScope]::Descendants,
    [System.Windows.Automation.Condition]::TrueCondition)
  $hits = @()
  foreach ($el in $all) {
    $n = [string]$el.Current.Name
    if (-not ($n -eq $name -or $n -like "$name (*)" -or $n.Trim() -eq $name)) { continue }
    if (-not (Test-OnScreen $el)) { continue }
    $hits += $el
  }
  return @($hits | Sort-Object { $_.Current.BoundingRectangle.Y }, { $_.Current.BoundingRectangle.X })
}

# Узлы, в имени которых есть подстрока (диалоги RU/EN).
function Get-ContainsNodes($window, [string]$text) {
  if (-not $window) { return @() }
  $all = $window.FindAll(
    [System.Windows.Automation.TreeScope]::Descendants,
    [System.Windows.Automation.Condition]::TrueCondition)
  $hits = @()
  foreach ($el in $all) {
    $n = [string]$el.Current.Name
    if ($n -and $n.Contains($text)) { $hits += $el }
  }
  return @($hits)
}

# Клик по элементу UI Automation (дерево, кнопки).
function Click-Element($el, [int]$count = 1) {
  if (-not $el -or -not (Test-OnScreen $el)) { return $false }
  $rect = $el.Current.BoundingRectangle
  $x = [int]($rect.X + $rect.Width / 2)
  $y = [int]($rect.Y + $rect.Height / 2)
  [void][IsupUi]::SetCursorPos($x, $y)
  Start-Sleep -Milliseconds 80
  for ($i = 0; $i -lt $count; $i++) {
    [IsupUi]::mouse_event(0x0002, 0, 0, 0, 0)
    [IsupUi]::mouse_event(0x0004, 0, 0, 0, 0)
    Start-Sleep -Milliseconds 90
  }
  return $true
}

# Активировать окно pgAdmin.
function Focus-PgAdmin($window) {
  if (-not $window) { return }
  $hwnd = [IntPtr]$window.Current.NativeWindowHandle
  [void][IsupUi]::ShowWindow($hwnd, 3)
  [void][IsupUi]::SetForegroundWindow($hwnd)
}

# Кнопки в диалоге (Отмена/Cancel и т.д.).
function Get-DialogButtons($window, [string[]]$dialogTexts, [string[]]$buttonTexts) {
  $dialogs = @()
  foreach ($dt in $dialogTexts) {
    $dialogs += @(Get-ContainsNodes $window $dt | Where-Object {
      $_.Current.ControlType.ProgrammaticName -eq "ControlType.Window" -and (Test-OnScreen $_)
    })
  }
  $buttons = @()
  foreach ($dialog in $dialogs) {
    $found = $dialog.FindAll(
      [System.Windows.Automation.TreeScope]::Descendants,
      [System.Windows.Automation.Condition]::TrueCondition)
    foreach ($el in $found) {
      $n = ([string]$el.Current.Name).Trim()
      if ($el.Current.ControlType.ProgrammaticName -ne "ControlType.Button" -or -not (Test-OnScreen $el)) { continue }
      foreach ($bt in $buttonTexts) {
        if ($n -like "*$bt*") { $buttons += $el; break }
      }
    }
  }
  return @($buttons | Select-Object -Unique)
}

# Текст диалога запроса пароля (лабораторный PostgreSQL 18).
function Get-PasswordDialogText($window) {
  $markers = @(
    "Please enter the password",
    "connection timeout",
    "Введите пароль",
    "пароль для пользователя"
  )
  $parts = @()
  foreach ($m in $markers) {
    $parts += @(Get-ContainsNodes $window $m | Where-Object { Test-OnScreen $_ })
  }
  return (($parts | ForEach-Object { $_.Current.Name }) -join " ")
}

# Закрыть чужие диалоги пароля (localhost:5432), не трогая курсовой сервер.
function Dismiss-LabDialogs($window) {
  $saveCancel = @(Get-DialogButtons $window @("Save query changes?", "Сохранить изменения") @("Cancel", "Отмена")) | Select-Object -First 1
  if ($saveCancel) {
    [void](Click-Element $saveCancel 1)
    Start-Sleep -Milliseconds 300
  }

  $dialogText = Get-PasswordDialogText $window
  if (-not $dialogText) { return }

  $connDialogs = @("Connect to server", "Подключиться к серверу", "Подключение к серверу")
  $okButtons = @(Get-DialogButtons $window $connDialogs @("OK", "ОК", "Ok"))
  $cancelButtons = @(Get-DialogButtons $window $connDialogs @("Cancel", "Отмена"))

  if ($dialogText -match "ИСУП|55441|isup") {
    $ok = $okButtons | Select-Object -First 1
    if ($ok) { [void](Click-Element $ok 1) }
    return
  }

  $cancel = $cancelButtons | Select-Object -First 1
  if ($cancel) {
    [void](Click-Element $cancel 1)
  } else {
    [System.Windows.Forms.SendKeys]::SendWait("{ESC}")
  }
}

# Дождаться появления главного окна pgAdmin после запуска.
function Wait-PgAdminReady {
  $deadline = (Get-Date).AddSeconds(120)
  $readySince = $null
  do {
    $window = Get-PgAdminWindow
    if ($window) {
      Focus-PgAdmin $window
      Dismiss-LabDialogs $window
      $hasTree = @(Get-NamedNodes $window "Servers").Count -gt 0 -or @(Get-NamedNodes $window $serverName).Count -gt 0
      $blocked = [bool](Get-PasswordDialogText $window)
      if ($hasTree -and -not $blocked) {
        if (-not $readySince) { $readySince = Get-Date }
        if (((Get-Date) - $readySince).TotalSeconds -ge 2) { return $window }
      } else {
        $readySince = $null
      }
    }
    Start-Sleep -Milliseconds 700
  } while ((Get-Date) -lt $deadline)

  $window = Get-PgAdminWindow
  if ($window) {
    Focus-PgAdmin $window
    for ($i = 0; $i -lt 15; $i++) {
      Dismiss-LabDialogs $window
      Start-Sleep -Milliseconds 400
      if (@(Get-NamedNodes $window "Servers").Count -gt 0) { return $window }
    }
    Write-Output ""
    Write-Output "pgAdmin открылся, но авто-раскрытие не успело."
    Write-Output "Если видите запрос пароля к «PostgreSQL 18» (порт 5432) — нажмите «Отмена»."
    Write-Output "Слева: Servers → «ИСУП курсовая» (двойной щелчок). Пароль postgres — пустой."
    return $window
  }
  throw "pgAdmin 4 не открылся. Установите pgAdmin (Установить_всё.cmd) и сначала Запустить_курсовую.cmd."
}

# Ждать узел дерева с заданным Name (раскрытие сервера/БД).
function Wait-Node([string]$name, [int]$seconds = 20) {
  $deadline = (Get-Date).AddSeconds($seconds)
  do {
    $window = Get-PgAdminWindow
    Focus-PgAdmin $window
    Dismiss-LabDialogs $window
    $nodes = @(Get-NamedNodes $window $name)
    if ($nodes.Count -gt 0) { return $nodes }
    Start-Sleep -Milliseconds 500
  } while ((Get-Date) -lt $deadline)
  return @()
}

# Раскрыть ветку дерева, если дочерний узел ещё не виден.
function Expand-IfNeeded([string]$nodeName, [string]$childName, [int]$childIndex = 0) {
  $window = Get-PgAdminWindow
  Focus-PgAdmin $window
  $children = Get-NamedNodes $window $childName
  if ($children.Count -gt $childIndex) { return }
  $nodes = @(Get-NamedNodes $window $nodeName)
  if ($nodes.Count -eq 0) { throw "В pgAdmin не найден узел: $nodeName" }
  [void](Click-Element $nodes[0] 2)
  $found = @(Wait-Node $childName 15)
  if ($found.Count -eq 0) {
    [void](Click-Element $nodes[0] 2)
    $null = Wait-Node $childName 10
  }
}

Write-Output "Жду окно pgAdmin..."
$window = Wait-PgAdminReady
Focus-PgAdmin $window

$automationOk = $true
try {
if (@(Get-NamedNodes $window $serverName).Count -eq 0) {
  Expand-IfNeeded "Servers" $serverName
}

$window = Get-PgAdminWindow
if ((Get-NamedNodes $window "Databases").Count -eq 0) {
  $serverNodes = Get-NamedNodes $window $serverName
  if ($serverNodes.Count -eq 0) { throw "В pgAdmin нет сервера «ИСУП курсовая»." }
  [void](Click-Element $serverNodes[0] 2)
  $deadline = (Get-Date).AddSeconds(25)
  do {
    $window = Get-PgAdminWindow
    Focus-PgAdmin $window
    Dismiss-LabDialogs $window
    if ((Get-NamedNodes $window "Databases").Count -gt 0) { break }
    Start-Sleep -Milliseconds 500
  } while ((Get-Date) -lt $deadline)
}

if ((Get-NamedNodes (Get-PgAdminWindow) "Databases").Count -eq 0) {
  throw "Не удалось подключиться к серверу «ИСУП курсовая»."
}

Expand-IfNeeded "Databases" "isup"
$window = Get-PgAdminWindow
$dbNodes = Get-NamedNodes $window "isup"
if ($dbNodes.Count -eq 0) { throw "База isup не видна в pgAdmin." }
if ((Get-NamedNodes $window "Schemas").Count -eq 0) {
  [void](Click-Element $dbNodes[0] 2)
  $null = Wait-Node "Schemas" 15
}

Expand-IfNeeded "Schemas" "public"
$window = Get-PgAdminWindow
$schemaNodes = Get-NamedNodes $window "isup"
if ($schemaNodes.Count -lt 2) {
  if ($schemaNodes.Count -eq 1) {
    [void](Click-Element $schemaNodes[0] 2)
  }
  $null = Wait-Node "Tables" 15
} elseif ((Get-NamedNodes $window "Tables").Count -eq 0) {
  [void](Click-Element $schemaNodes[1] 2)
  $null = Wait-Node "Tables" 15
}

Expand-IfNeeded "Tables" "payment"
$paymentNodes = Wait-Node "payment" 15
if ($paymentNodes.Count -eq 0) { throw "Таблицы схемы isup не раскрылись." }
[void](Click-Element $paymentNodes[0] 1)
Start-Sleep -Milliseconds 400

$window = Get-PgAdminWindow
$hasPaymentData = @(Get-ContainsNodes $window "PL-245" | Where-Object { Test-OnScreen $_ }).Count -gt 0
if (-not $hasPaymentData) {
  $allRows = @(Get-NamedNodes $window "All Rows") | Select-Object -First 1
  if ($allRows) {
    [void](Click-Element $allRows 1)
    Start-Sleep -Seconds 2
  }
}

for ($i = 0; $i -lt 8; $i++) {
  $window = Get-PgAdminWindow
  Focus-PgAdmin $window
  Dismiss-LabDialogs $window
  Start-Sleep -Milliseconds 400
}

$window = Get-PgAdminWindow
$paymentTab = @(Get-ContainsNodes $window "isup.payment" | Where-Object {
  $_.Current.ControlType.ProgrammaticName -eq "ControlType.TabItem" -and (Test-OnScreen $_)
}) | Select-Object -First 1
if ($paymentTab) { [void](Click-Element $paymentTab 1) }

} catch {
  $automationOk = $false
  Write-Output ""
  Write-Output "Авто-навигация не удалась: $($_.Exception.Message)"
}

Focus-PgAdmin (Get-PgAdminWindow)
Write-Output ""
if ($automationOk) {
  Write-Output "pgAdmin открыт: сервер «ИСУП курсовая», база isup, схема isup."
  Write-Output "Слева видны таблицы, справа — данные таблицы payment."
} else {
  Write-Output "pgAdmin открыт. Вручную: Servers → ИСУП курсовая → Databases → isup → Schemas → isup → Tables → payment → правый клик View/Edit Data → All Rows."
  Write-Output "Пароль для «ИСУП курсовая» не вводите (оставьте пустым)."
}
