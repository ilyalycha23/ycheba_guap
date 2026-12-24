-- Фиксирует search_path у функций и роли postgres — защита от подмены схемы (best practice PG).
\connect isup
ALTER FUNCTION isup.next_number(text, text) SET search_path = isup, public;
ALTER FUNCTION isup.write_audit(integer, text, text, text, jsonb) SET search_path = isup, public;
ALTER FUNCTION isup.user_has_role(integer, text) SET search_path = isup, public;
ALTER FUNCTION isup.authenticate(text, text) SET search_path = isup, public;
ALTER FUNCTION isup.pick_route(numeric) SET search_path = isup, public;
ALTER FUNCTION isup.trg_payment_touch() SET search_path = isup, public;
ALTER FUNCTION isup.trg_registry_line_guard() SET search_path = isup, public;
ALTER FUNCTION isup.trg_audit_counterparty() SET search_path = isup, public;
ALTER FUNCTION isup.register_payment(integer, text, integer, integer, text, numeric, integer, integer, date, text, text, boolean) SET search_path = isup, public;
ALTER FUNCTION isup.submit_payment(integer, integer) SET search_path = isup, public;
ALTER FUNCTION isup.decide_payment(integer, integer, boolean, text) SET search_path = isup, public;
ALTER FUNCTION isup.create_and_send_registry(integer, integer[]) SET search_path = isup, public;
ALTER FUNCTION isup.match_statement_line(integer, integer, integer, boolean, text) SET search_path = isup, public;
ALTER FUNCTION isup.dds_report(date, date) SET search_path = isup, public;
ALTER FUNCTION isup.deactivate_counterparty(integer, integer) SET search_path = isup, public;
ALTER ROLE postgres IN DATABASE isup SET search_path = isup, public;
