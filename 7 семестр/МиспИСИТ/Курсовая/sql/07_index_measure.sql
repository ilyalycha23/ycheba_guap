-- Демонстрация влияния индекса payment_status_idx: EXPLAIN ANALYZE до/после DROP/CREATE.
\connect isup
SET search_path TO isup, public;

-- 20 000 строк PX-* в статусе executed (не мешают учебным PL-* из seed)
INSERT INTO payment (
    number, direction, counterparty_id, basis, amount, cashflow_item_id, cfo_id, due_date, status, created_by
)
SELECT
    'PX-' || g,
    'out',
    (SELECT id FROM counterparty ORDER BY id LIMIT 1),
    'Нагрузка-' || g,
    1000 + (g % 500),
    (SELECT id FROM cashflow_item ORDER BY id LIMIT 1),
    (SELECT id FROM cfo ORDER BY id LIMIT 1),
    DATE '2026-11-01' + (g % 40),
    'executed',
    (SELECT id FROM app_user WHERE login = 'i.lavreshin')
FROM generate_series(1, 20000) AS g
ON CONFLICT (number) DO NOTHING;

ANALYZE payment;

DROP INDEX IF EXISTS payment_status_idx;
EXPLAIN (ANALYZE, BUFFERS)
SELECT number, amount, due_date
FROM payment
WHERE status = 'approval'
ORDER BY due_date;

CREATE INDEX payment_status_idx ON payment (status);
ANALYZE payment;

EXPLAIN (ANALYZE, BUFFERS)
SELECT number, amount, due_date
FROM payment
WHERE status = 'approval'
ORDER BY due_date;
