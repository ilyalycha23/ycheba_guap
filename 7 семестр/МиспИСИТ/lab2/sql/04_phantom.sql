BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT count(*) FROM "Наличие"
WHERE "ID_аптеки" = 51 AND "Цена" < 200;
-- INSERT во 2-м сеансе:
-- INSERT INTO "Наличие" ("ID_аптеки", "ID_медикамента", "Цена")
-- VALUES (51, 90001, 150.00);
SELECT count(*) FROM "Наличие"
WHERE "ID_аптеки" = 51 AND "Цена" < 200;
COMMIT;