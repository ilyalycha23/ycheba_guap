DROP PUBLICATION IF EXISTS pub_apt;
DROP SCHEMA IF EXISTS sub CASCADE;
DROP SCHEMA IF EXISTS pub CASCADE;
CREATE SCHEMA pub;
CREATE SCHEMA sub;

CREATE TABLE pub."Аптека" (
    "ID_аптеки" integer PRIMARY KEY,
    "Название" varchar(160) NOT NULL,
    "Адрес" varchar(200) NOT NULL
);

CREATE TABLE sub."Аптека" (
    "ID_аптеки" integer PRIMARY KEY,
    "Название" varchar(160) NOT NULL,
    "Адрес" varchar(200) NOT NULL
);

CREATE OR REPLACE FUNCTION pub.copy_apteka()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'INSERT' THEN
    INSERT INTO sub."Аптека" ("ID_аптеки", "Название", "Адрес")
    VALUES (NEW."ID_аптеки", NEW."Название", NEW."Адрес");
    RETURN NEW;
  ELSIF TG_OP = 'UPDATE' THEN
    UPDATE sub."Аптека"
    SET "Название" = NEW."Название", "Адрес" = NEW."Адрес"
    WHERE "ID_аптеки" = NEW."ID_аптеки";
    RETURN NEW;
  ELSIF TG_OP = 'DELETE' THEN
    DELETE FROM sub."Аптека" WHERE "ID_аптеки" = OLD."ID_аптеки";
    RETURN OLD;
  END IF;
  RETURN NULL;
END;
$$;

CREATE TRIGGER repl
  AFTER INSERT OR UPDATE OR DELETE ON pub."Аптека"
  FOR EACH ROW EXECUTE FUNCTION pub.copy_apteka();

CREATE PUBLICATION pub_apt FOR TABLE pub."Аптека";