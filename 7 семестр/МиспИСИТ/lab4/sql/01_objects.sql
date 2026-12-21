DROP SCHEMA IF EXISTS node51 CASCADE;
DROP SCHEMA IF EXISTS office CASCADE;
CREATE SCHEMA office;
CREATE SCHEMA node51;

CREATE TABLE office."Сотрудник" (
  "ID" integer PRIMARY KEY,
  "ФИО" varchar(100) NOT NULL,
  "ID_аптеки" integer NOT NULL
);
CREATE TABLE node51."Сотрудник" (LIKE office."Сотрудник" INCLUDING ALL);

CREATE TABLE office."Рекламная_акция" (
  "ID" integer PRIMARY KEY,
  "Название" varchar(150) NOT NULL
);
CREATE TABLE node51."Рекламная_акция" (LIKE office."Рекламная_акция" INCLUDING ALL);

CREATE OR REPLACE FUNCTION office.copy_sotrudnik()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW."ID_аптеки" = 51 THEN
    INSERT INTO node51."Сотрудник" ("ID", "ФИО", "ID_аптеки")
    VALUES (NEW."ID", NEW."ФИО", NEW."ID_аптеки");
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER frag
  AFTER INSERT ON office."Сотрудник"
  FOR EACH ROW EXECUTE FUNCTION office.copy_sotrudnik();

CREATE OR REPLACE FUNCTION office.check_conflict()
RETURNS void LANGUAGE plpgsql AS $$
DECLARE a text; b text;
BEGIN
  SELECT "Название" INTO a FROM office."Рекламная_акция" WHERE "ID" = 7;
  SELECT "Название" INTO b FROM node51."Рекламная_акция" WHERE "ID" = 7;
  IF a IS DISTINCT FROM b THEN
    RAISE EXCEPTION 'конфликт репликации: центр [%], узел [%]', a, b;
  END IF;
END;
$$;