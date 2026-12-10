-- Сеанс 1
BEGIN;
UPDATE "Наличие" SET "Цена" = 777.77
WHERE "ID_аптеки" = 50 AND "ID_медикамента" = 50000;
-- не COMMIT; затем ROLLBACK;

-- Сеанс 2 (отдельное подключение)
BEGIN ISOLATION LEVEL READ UNCOMMITTED;
SELECT "Цена" FROM "Наличие"
WHERE "ID_аптеки" = 50 AND "ID_медикамента" = 50000;
SHOW transaction_isolation;
COMMIT;