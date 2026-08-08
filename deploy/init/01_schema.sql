-- 电商风险控制系统 — 表结构初始化（对齐设计 v1.1 + 需求 1.2.8）
-- 可重复执行

BEGIN;

-- 1) 风险事件
CREATE TABLE IF NOT EXISTS risk_events (
    id                  SERIAL PRIMARY KEY,
    event_type          VARCHAR(32)  NOT NULL,
    source_id           VARCHAR(64)  NOT NULL,
    user_id             VARCHAR(64)  NOT NULL,
    order_id            VARCHAR(64),
    event_payload_json  JSONB,
    created_at          TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_risk_events_source_id
    ON risk_events (source_id);

CREATE INDEX IF NOT EXISTS ix_risk_events_user_id
    ON risk_events (user_id);

-- 2) 风险评估
CREATE TABLE IF NOT EXISTS risk_assessments (
    id                  SERIAL PRIMARY KEY,
    event_id            INTEGER      NOT NULL REFERENCES risk_events(id),
    risk_score          INTEGER      NOT NULL,
    risk_level          VARCHAR(16)  NOT NULL,
    decision            VARCHAR(16)  NOT NULL,
    assessment_status   VARCHAR(16)  NOT NULL DEFAULT 'completed',
    decision_source     VARCHAR(32),
    created_at          TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_risk_assessments_event_id
    ON risk_assessments (event_id);

-- 3) 特征快照
CREATE TABLE IF NOT EXISTS feature_snapshots (
    id                  SERIAL PRIMARY KEY,
    assessment_id       INTEGER      NOT NULL REFERENCES risk_assessments(id),
    feature_json        JSONB        NOT NULL,
    created_at          TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_feature_snapshots_assessment_id
    ON feature_snapshots (assessment_id);

-- 4) 风险规则（含设计扩展：severity / hit_count / stop_on_hit）
CREATE TABLE IF NOT EXISTS risk_rules (
    id                  SERIAL PRIMARY KEY,
    rule_code           VARCHAR(64)  NOT NULL UNIQUE,
    rule_name           VARCHAR(128) NOT NULL,
    rule_status         VARCHAR(16)  NOT NULL DEFAULT 'enabled',
    priority            INTEGER      NOT NULL DEFAULT 0,
    score               INTEGER      NOT NULL DEFAULT 10,
    condition_json      JSONB        NOT NULL,
    description         VARCHAR(256),
    severity            VARCHAR(16)  NOT NULL DEFAULT 'gray',
    hit_count           INTEGER      NOT NULL DEFAULT 0,
    stop_on_hit         BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMP    NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_risk_rules_status_severity
    ON risk_rules (rule_status, severity);

-- 5) 规则命中
CREATE TABLE IF NOT EXISTS rule_hits (
    id                  SERIAL PRIMARY KEY,
    assessment_id       INTEGER      NOT NULL REFERENCES risk_assessments(id),
    rule_id             INTEGER      NOT NULL REFERENCES risk_rules(id),
    hit_score           INTEGER      NOT NULL,
    hit_message         VARCHAR(256),
    created_at          TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_rule_hits_assessment_id
    ON rule_hits (assessment_id);

CREATE INDEX IF NOT EXISTS ix_rule_hits_rule_id
    ON rule_hits (rule_id);

-- 6) 风险案件
CREATE TABLE IF NOT EXISTS risk_cases (
    id                  SERIAL PRIMARY KEY,
    assessment_id       INTEGER      NOT NULL REFERENCES risk_assessments(id),
    user_id             VARCHAR(64)  NOT NULL,
    order_id            VARCHAR(64),
    case_status         VARCHAR(16)  NOT NULL DEFAULT 'pending',
    reviewer_id         VARCHAR(64),
    review_result       VARCHAR(16),
    created_at          TIMESTAMP    NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_risk_cases_assessment_id
    ON risk_cases (assessment_id);

CREATE INDEX IF NOT EXISTS ix_risk_cases_status
    ON risk_cases (case_status);

-- 7) 黑名单
CREATE TABLE IF NOT EXISTS blacklists (
    id                  SERIAL PRIMARY KEY,
    blacklist_type      VARCHAR(32)  NOT NULL,
    blacklist_value     VARCHAR(256) NOT NULL,
    remark              VARCHAR(256),
    status              VARCHAR(16)  NOT NULL DEFAULT 'active',
    created_at          TIMESTAMP    NOT NULL DEFAULT NOW(),
    CONSTRAINT ux_blacklists_type_value UNIQUE (blacklist_type, blacklist_value)
);

CREATE INDEX IF NOT EXISTS ix_blacklists_type_status
    ON blacklists (blacklist_type, status);

-- 8) 审核日志
CREATE TABLE IF NOT EXISTS review_logs (
    id                  SERIAL PRIMARY KEY,
    case_id             INTEGER      NOT NULL REFERENCES risk_cases(id),
    operator_id         VARCHAR(64)  NOT NULL,
    action_type         VARCHAR(32)  NOT NULL,
    action_remark       VARCHAR(512),
    created_at          TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_review_logs_case_id
    ON review_logs (case_id);

COMMIT;
