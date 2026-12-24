-- Индексы для ускорения выборок в bootstrap, отчётах и UC (см. 07_index_measure.sql).
\connect isup
SET search_path TO isup, public;

-- payment_* — фильтры по статусу, дате, связям со справочниками
CREATE INDEX payment_status_idx ON payment (status);
CREATE INDEX payment_due_date_idx ON payment (due_date);
CREATE INDEX payment_counterparty_idx ON payment (counterparty_id);
CREATE INDEX payment_cfo_idx ON payment (cfo_id);
CREATE INDEX payment_cashflow_idx ON payment (cashflow_item_id);
CREATE INDEX payment_basis_idx ON payment (basis);
CREATE INDEX approval_task_status_idx ON approval_task (status);
CREATE INDEX statement_line_statement_idx ON statement_line (statement_id);
CREATE INDEX audit_log_occurred_idx ON audit_log (occurred_at);
CREATE INDEX attachment_payment_idx ON attachment (payment_id);
