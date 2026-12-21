ALTER TABLE pub."Аптека" ADD COLUMN "Телефон" varchar(20);
UPDATE pub."Аптека" SET "Телефон" = '812-4321-00' WHERE "ID_аптеки" = 1;
SELECT "ID_аптеки", "Название", "Адрес", "Телефон" FROM pub."Аптека" WHERE "ID_аптеки" = 1;