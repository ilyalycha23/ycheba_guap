UPDATE node51."Рекламная_акция"
SET "Название" = (
  SELECT "Название" FROM office."Рекламная_акция" WHERE "ID" = 7
) WHERE "ID" = 7;

SELECT office.check_conflict();

SELECT 'центр' AS сторона, "Название"
FROM office."Рекламная_акция" WHERE "ID" = 7
UNION ALL
SELECT 'узел_51', "Название"
FROM node51."Рекламная_акция" WHERE "ID" = 7;