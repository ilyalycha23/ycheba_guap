SELECT * FROM isup.authenticate('i.lavreshin', 'buh');
SELECT isup.register_payment(
    (SELECT id FROM isup.app_user WHERE login = 'i.lavreshin'),
    'out',
    (SELECT id FROM isup.counterparty WHERE inn = '7816123456'),
    NULL,
    'Счёт-118',
    120000,
    (SELECT id FROM isup.cashflow_item WHERE code = 'DDS-03'),
    (SELECT id FROM isup.cfo WHERE code = 'IT-1'),
    DATE '2026-12-22',
    'schet-118.pdf',
    'invoice',
    true
) AS new_id;
SELECT number, status, amount, basis FROM isup.payment ORDER BY number;
