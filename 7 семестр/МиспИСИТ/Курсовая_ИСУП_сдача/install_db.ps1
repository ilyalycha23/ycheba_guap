# Создание/пересоздание учебной БД isup в _pgdata (порт 55441). Скрипты sql\01…04 по порядку.
$ErrorActionPreference = "Stop"
$bin = "C:\Program Files\PostgreSQL\18\bin"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$data = Join-Path $root "_pgdata"
$log = Join-Path $root "_pg.log"
$env:PGCLIENTENCODING = "UTF8"
$env:PGUSER = "postgres"
$env:PGHOST = "127.0.0.1"
$env:PGPORT = "55441"
$env:PGPASSWORD = ""

# Первый запуск: создать кластер данных в _pgdata (не системный PostgreSQL на 5432).
if (-not (Test-Path (Join-Path $data "PG_VERSION"))) {
  & "$bin\initdb.exe" -D $data -U postgres -A trust -E UTF8 --locale=C --no-instructions
}

# Поднять сервер на порту 55441, если ещё не запущен.
$ready = & "$bin\pg_isready.exe" -h 127.0.0.1 -p 55441
if ($LASTEXITCODE -ne 0) {
  & "$bin\pg_ctl.exe" -D $data -l $log start
  Start-Sleep -Seconds 2
}

$psql = "$bin\psql.exe"
# Сброс подписок/слотов перед DROP DATABASE в 01_schema.sql.
& $psql -h 127.0.0.1 -p 55441 -U postgres -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN ('isup','isup_replica') AND pid <> pg_backend_pid();" | Out-Null
& $psql -h 127.0.0.1 -p 55441 -U postgres -d postgres -c "SELECT 1 FROM pg_database WHERE datname = 'isup_replica'" | Out-Null
$replica = & $psql -h 127.0.0.1 -p 55441 -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'isup_replica'"
if ($replica -eq "1") {
  & $psql -h 127.0.0.1 -p 55441 -U postgres -d isup_replica -c "DROP SUBSCRIPTION IF EXISTS isup_dict_sub;"
}
& $psql -h 127.0.0.1 -p 55441 -U postgres -d postgres -c "SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots WHERE slot_name = 'isup_dict_sub';" | Out-Null
# Основная цепочка: таблицы → функции → search_path → демо-данные → индексы.
foreach ($file in @("01_schema.sql", "02_routines.sql", "02b_search_path.sql", "03_seed.sql", "04_indexes.sql")) {
  & $psql -h 127.0.0.1 -p 55441 -U postgres -v ON_ERROR_STOP=1 -f (Join-Path $root "sql\$file")
  if ($LASTEXITCODE -ne 0) { throw "Ошибка выполнения $file" }
}
Write-Output "База isup подготовлена на 127.0.0.1:55441"
