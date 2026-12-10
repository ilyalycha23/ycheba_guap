-- Держатель
BEGIN;
UPDATE "Наличие" SET "Цена" = "Цена"
WHERE "ID_аптеки" = 50 AND "ID_медикамента" = 50000;

-- Ожидающий (другое подключение)
BEGIN;
SELECT "Цена" FROM "Наличие"
WHERE "ID_аптеки" = 50 AND "ID_медикамента" = 50000
FOR SHARE;

-- Мониторинг
SELECT pg_blocking_pids(<pid ожидающего>);