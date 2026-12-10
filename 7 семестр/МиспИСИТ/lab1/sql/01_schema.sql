CREATE TABLE "Производитель" (
    "ID_производителя" integer PRIMARY KEY,
    "Название" varchar(120) NOT NULL UNIQUE
);

CREATE TABLE "МНН" (
    "ID_МНН" integer PRIMARY KEY,
    "Название" varchar(160) NOT NULL UNIQUE
);

CREATE TABLE "Медикамент" (
    "ID_медикамента" integer PRIMARY KEY,
    "ID_МНН" integer NOT NULL REFERENCES "МНН" ("ID_МНН"),
    "Торговое_наименование" varchar(160) NOT NULL,
    "Состав" varchar(200) NOT NULL,
    "Дозировка" varchar(40) NOT NULL,
    "Упаковка" varchar(40) NOT NULL,
    "Форма_выпуска" varchar(40) NOT NULL,
    "ID_производителя" integer NOT NULL REFERENCES "Производитель" ("ID_производителя")
);

CREATE TABLE "Аптека" (
    "ID_аптеки" integer PRIMARY KEY,
    "Название" varchar(160) NOT NULL,
    "Адрес" varchar(200) NOT NULL
);

CREATE TABLE "Наличие" (
    "ID_аптеки" integer NOT NULL REFERENCES "Аптека" ("ID_аптеки"),
    "ID_медикамента" integer NOT NULL REFERENCES "Медикамент" ("ID_медикамента"),
    "Цена" numeric(10, 2) NOT NULL CHECK ("Цена" > 0),
    PRIMARY KEY ("ID_аптеки", "ID_медикамента")
);
