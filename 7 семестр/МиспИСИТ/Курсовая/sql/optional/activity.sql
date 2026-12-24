SELECT pid, datname, state, xact_start, backend_xmin, left(query, 100)
FROM pg_stat_activity
WHERE datname IS NOT NULL
ORDER BY pid;
