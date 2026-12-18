-- 0002_indexes_and_constraints.up.sql
-- Índices compuestos optimizados para alcance multi-país/sociedad, reportes y duplicados

CREATE INDEX IF NOT EXISTS idx_payment_orders_tenant_status
    ON payment_orders (country_code, company_id, status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_payment_orders_cashflow
    ON payment_orders (country_code, company_id, currency, status)
    INCLUDE (amount);

CREATE INDEX IF NOT EXISTS idx_payment_orders_duplicate_check
    ON payment_orders (country_code, company_id, beneficiary_tax_id, amount, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_ai_proposals_tenant_status
    ON ai_action_proposals (country_code, company_id, status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_audit_logs_tenant_created
    ON audit_logs (country_code, company_id, created_at DESC);
