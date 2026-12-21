DELETE FROM pub."Аптека" WHERE "ID_аптеки" = 1;
SELECT count(*) AS "строк_на_узле" FROM sub."Аптека";