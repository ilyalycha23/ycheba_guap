-- Сеанс 1: read committed
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT "Цена" FROM "Наличие"
WHERE "ID_аптеки" = 50 AND "ID_медикамента" = 50000;
-- Сеанс 2: UPDATE + COMMIT
BEGIN;
UPDATE "Наличие" SET "Цена" = 210.55
WHERE "ID_аптеки" = 50 AND "ID_медикамента" = 50000;
COMMIT;
SELECT "Цена" FROM "Наличие"
WHERE "ID_аптеки" = 50 AND "ID_медикамента" = 50000;
COMMIT;

-- Повторить логику на BEGIN ISOLATION LEVEL REPEATABLE READ;