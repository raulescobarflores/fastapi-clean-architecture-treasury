-- 0001_initial_schema.up.sql
-- Esquema inicial de TreasurySync API (PostgreSQL 16)

CREATE TABLE IF NOT EXISTS companies (
    id               UUID PRIMARY KEY,
    country_code     CHAR(2) NOT NULL CHECK (country_code IN ('CL', 'PE', 'CO', 'MX')),
    legal_name       VARCHAR(150) NOT NULL,
    tax_id           VARCHAR(32) NOT NULL,
    default_currency CHAR(3) NOT NULL CHECK (default_currency IN ('CLP', 'PEN', 'COP', 'MXN', 'USD')),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (country_code, tax_id)
);

CREATE TABLE IF NOT EXISTS users (
    id              UUID PRIMARY KEY,
    email           VARCHAR(255) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    full_name       VARCHAR(150) NOT NULL,
    role            VARCHAR(20) NOT NULL CHECK (role IN ('analyst', 'approver', 'regional_admin')),
    country_code    CHAR(2) NOT NULL CHECK (country_code IN ('CL', 'PE', 'CO', 'MX')),
    company_id      UUID NOT NULL REFERENCES companies(id),
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS payment_orders (
    id                       UUID PRIMARY KEY,
    country_code             CHAR(2) NOT NULL CHECK (country_code IN ('CL', 'PE', 'CO', 'MX')),
    company_id               UUID NOT NULL REFERENCES companies(id),
    created_by               UUID NOT NULL REFERENCES users(id),
    approved_by              UUID REFERENCES users(id),
    beneficiary_name         VARCHAR(150) NOT NULL,
    beneficiary_tax_id       VARCHAR(32) NOT NULL,
    beneficiary_bank_account VARCHAR(64) NOT NULL,
    amount                   NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    currency                 CHAR(3) NOT NULL CHECK (currency IN ('CLP', 'PEN', 'COP', 'MXN', 'USD')),
    description              TEXT NOT NULL DEFAULT '',
    status                   VARCHAR(24) NOT NULL CHECK (
                                 status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'SYNCED_ERP')
                             ),
    rejection_reason         TEXT,
    erp_reference_id         VARCHAR(100),
    erp_sync_attempts        INT NOT NULL DEFAULT 0,
    erp_last_error           TEXT,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    approved_at              TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS erp_webhook_events (
    id                  UUID PRIMARY KEY,
    external_event_id   VARCHAR(128) NOT NULL UNIQUE,
    event_type          VARCHAR(50) NOT NULL,
    country_code        CHAR(2) NOT NULL CHECK (country_code IN ('CL', 'PE', 'CO', 'MX')),
    company_id          UUID NOT NULL REFERENCES companies(id),
    payment_order_id    UUID REFERENCES payment_orders(id),
    payload             JSONB NOT NULL,
    processed_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ai_analysis_runs (
    id                  UUID PRIMARY KEY,
    country_code        CHAR(2) NOT NULL CHECK (country_code IN ('CL', 'PE', 'CO', 'MX')),
    company_id          UUID NOT NULL REFERENCES companies(id),
    triggered_by        UUID NOT NULL REFERENCES users(id),
    model_name          VARCHAR(80) NOT NULL,
    prompt_tokens       INT NOT NULL CHECK (prompt_tokens >= 0),
    completion_tokens   INT NOT NULL CHECK (completion_tokens >= 0),
    estimated_cost_usd  NUMERIC(12, 6) NOT NULL CHECK (estimated_cost_usd >= 0),
    summary             TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ai_action_proposals (
    id                  UUID PRIMARY KEY,
    analysis_run_id     UUID NOT NULL REFERENCES ai_analysis_runs(id),
    country_code        CHAR(2) NOT NULL CHECK (country_code IN ('CL', 'PE', 'CO', 'MX')),
    company_id          UUID NOT NULL REFERENCES companies(id),
    payment_order_id    UUID NOT NULL REFERENCES payment_orders(id),
    anomaly_type        VARCHAR(40) NOT NULL CHECK (
                            anomaly_type IN ('POTENTIAL_DUPLICATE', 'OUTLIER_AMOUNT', 'SUSPICIOUS_PATTERN')
                        ),
    proposed_action     VARCHAR(40) NOT NULL CHECK (
                            proposed_action IN ('REJECT_ORDER', 'FLAG_FOR_REVIEW')
                        ),
    confidence_score    NUMERIC(4, 3) NOT NULL CHECK (confidence_score >= 0 AND confidence_score <= 1),
    rationale           TEXT NOT NULL,
    status              VARCHAR(32) NOT NULL CHECK (
                            status IN ('PENDING_HUMAN_CONFIRMATION', 'CONFIRMED', 'DISCARDED')
                        ),
    reviewed_by         UUID REFERENCES users(id),
    reviewed_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id                  UUID PRIMARY KEY,
    country_code        CHAR(2) NOT NULL CHECK (country_code IN ('CL', 'PE', 'CO', 'MX')),
    company_id          UUID NOT NULL REFERENCES companies(id),
    actor_id            UUID REFERENCES users(id),
    action              VARCHAR(64) NOT NULL,
    resource_type       VARCHAR(64) NOT NULL,
    resource_id         UUID NOT NULL,
    masked_changes      JSONB NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
