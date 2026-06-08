-- ── Public API 计费与日志表 ──────────────────────────────────────────────────

-- API 密钥表（每个用户一把 key，plan / 初始额度在这里定义）
CREATE TABLE IF NOT EXISTS api_keys (
    key_id      VARCHAR(16)  PRIMARY KEY,          -- sha256(api_key)[:16]
    user_id     TEXT         NOT NULL,
    plan        VARCHAR(20)  NOT NULL DEFAULT 'free',
    label       TEXT,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- 余额表（credits_remaining / free_remaining，独立行方便原子更新）
CREATE TABLE IF NOT EXISTS api_key_balances (
    key_id              VARCHAR(16)  PRIMARY KEY REFERENCES api_keys(key_id),
    credits_remaining   INT          NOT NULL DEFAULT 0,
    free_remaining      INT          NOT NULL DEFAULT 0,
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- 扣费流水（幂等键 = key_id + request_id）
CREATE TABLE IF NOT EXISTS api_charges (
    id              UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    key_id          VARCHAR(16)  NOT NULL REFERENCES api_keys(key_id),
    request_id      TEXT         NOT NULL,
    tool            VARCHAR(50),
    charged_points  INT          NOT NULL DEFAULT 0,
    used_free       BOOLEAN      NOT NULL DEFAULT FALSE,
    cache_hit       BOOLEAN      NOT NULL DEFAULT FALSE,
    quote           JSONB,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    UNIQUE (key_id, request_id)
);

-- 请求日志（审计用，不存原始评论全文）
CREATE TABLE IF NOT EXISTS api_usage (
    id              UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         TEXT,
    key_id          VARCHAR(16),
    tool            VARCHAR(50),
    request_id      TEXT,
    plan            VARCHAR(20),
    sample_size     INT          DEFAULT 0,
    comment_note_limit INT       DEFAULT 0,
    pages_limit     INT          DEFAULT 0,
    charged_points  INT          DEFAULT 0,
    used_free       BOOLEAN      DEFAULT FALSE,
    cache_hit       BOOLEAN      DEFAULT FALSE,
    status          VARCHAR(20),
    error           TEXT,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- 响应缓存（cache_key = sha256(tool+plan+payload)，TTL 由应用层控制）
CREATE TABLE IF NOT EXISTS api_cache (
    cache_key   VARCHAR(64)  PRIMARY KEY,
    payload     JSONB        NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_api_usage_key_id    ON api_usage (key_id);
CREATE INDEX IF NOT EXISTS idx_api_usage_created   ON api_usage (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_api_charges_key_req ON api_charges (key_id, request_id);
CREATE INDEX IF NOT EXISTS idx_api_cache_created   ON api_cache (created_at DESC);
