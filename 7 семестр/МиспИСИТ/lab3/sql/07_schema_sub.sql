SELECT column_name AS "столбец"
FROM information_schema.columns
WHERE table_schema = 'sub' AND table_name = 'Аптека'
ORDER BY ordinal_position;