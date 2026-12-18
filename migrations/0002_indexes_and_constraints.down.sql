-- 0002_indexes_and_constraints.down.sql
-- Reversión de índices compuestos

DROP INDEX IF EXISTS idx_audit_logs_tenant_created;
DROP INDEX IF EXISTS idx_ai_proposals_tenant_status;
DROP INDEX IF EXISTS idx_payment_orders_duplicate_check;
DROP INDEX IF EXISTS idx_payment_orders_cashflow;
DROP INDEX IF EXISTS idx_payment_orders_tenant_status;
