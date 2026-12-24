-- Проверка репликации: INSERT/UPDATE на издателе; конфликт слияния лимита office vs node_fes.
\connect isup
INSERT INTO isup.counterparty (inn, name, bank_account, bik)
VALUES ('7817000111', 'ООО «Реплика-Тест»', '40702810100000000999', '044030001')
ON CONFLICT (inn) DO UPDATE SET name = EXCLUDED.name;

UPDATE isup.counterparty SET name = 'ООО «Реплика-Тест» обновлён' WHERE inn = '7817000111';

-- Независимые правки общего лимита на центре и узле.
UPDATE office.approval_limit SET title = 'Лимит центральной службы', limit_amount = 120000, version = version + 1 WHERE id = 7;
UPDATE node_fes.approval_limit SET title = 'Лимит узла ФЭС', limit_amount = 90000, version = version + 1 WHERE id = 7;
