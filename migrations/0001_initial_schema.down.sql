-- 0001_initial_schema.down.sql
-- Reversión completa del esquema inicial

DROP TABLE IF EXISTS audit_logs;
DROP TABLE IF EXISTS ai_action_proposals;
DROP TABLE IF EXISTS ai_analysis_runs;
DROP TABLE IF EXISTS erp_webhook_events;
DROP TABLE IF EXISTS payment_orders;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS companies;
