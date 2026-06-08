-- 分析任务表
CREATE TABLE IF NOT EXISTS analysis_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    status VARCHAR(20) DEFAULT 'pending',
    email TEXT,
    brand_keywords TEXT[],
    competitor_keywords TEXT[],
    industry_keywords TEXT[] DEFAULT '{}',
    official_account_urls JSONB,
    official_accounts JSONB,
    negative_keywords TEXT[],
    custom_requirements TEXT,
    task_type VARCHAR(20) DEFAULT 'benchmark',
    sample_size INT DEFAULT 5,
    official_sample_size INT DEFAULT 30,
    comment_limit INT DEFAULT 500,
    depth_key VARCHAR(20) DEFAULT 'standard',
    time_range_days INT DEFAULT 30,
    time_range_days_list INT[] DEFAULT '{30}',
    progress JSONB DEFAULT '{"steps": [], "counts": {"notes_found": 0, "notes_fetched": 0, "comments_fetched": 0}}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

-- 笔记表
CREATE TABLE IF NOT EXISTS notes (
    id VARCHAR(50) PRIMARY KEY,
    title TEXT,
    description TEXT,
    note_type VARCHAR(10),
    author_id VARCHAR(50),
    author_nickname VARCHAR(100),
    author_verified BOOLEAN DEFAULT FALSE,
    liked_count INT DEFAULT 0,
    collected_count INT DEFAULT 0,
    comment_count INT DEFAULT 0,
    share_count INT DEFAULT 0,
    cover_url TEXT,
    video_url TEXT,
    tags TEXT[],
    published_at TIMESTAMPTZ,
    ip_location VARCHAR(50),
    fetched_at TIMESTAMPTZ DEFAULT NOW()
);

-- 评论表
CREATE TABLE IF NOT EXISTS comments (
    id VARCHAR(50) PRIMARY KEY,
    note_id VARCHAR(50) REFERENCES notes(id),
    content TEXT,
    author_id VARCHAR(50),
    author_nickname VARCHAR(100),
    liked_count INT DEFAULT 0,
    published_at TIMESTAMPTZ,
    fetched_at TIMESTAMPTZ DEFAULT NOW()
);

-- 任务-笔记关联表
CREATE TABLE IF NOT EXISTS task_notes (
    task_id UUID REFERENCES analysis_tasks(id),
    note_id VARCHAR(50) REFERENCES notes(id),
    keyword VARCHAR(100),
    keyword_type VARCHAR(10),
    author_type VARCHAR(10),
    PRIMARY KEY (task_id, note_id)
);

-- 报告表
CREATE TABLE IF NOT EXISTS reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id UUID REFERENCES analysis_tasks(id),
    content JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 开启实时订阅
ALTER PUBLICATION supabase_realtime ADD TABLE analysis_tasks;

-- 日志表
CREATE TABLE IF NOT EXISTS logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    source VARCHAR(20),         -- 'frontend' | 'backend'
    event VARCHAR(50),          -- 'task_submit' | 'task_start' | 'task_complete' | 'task_failed' | 'http_request' | 'js_error' | 'quota_exceeded' | 'auth_fail'
    level VARCHAR(10) DEFAULT 'info',  -- 'info' | 'warn' | 'error'
    email TEXT,
    task_id UUID,
    message TEXT,
    meta JSONB
);
CREATE INDEX IF NOT EXISTS logs_created_at_idx ON logs(created_at DESC);
CREATE INDEX IF NOT EXISTS logs_email_idx ON logs(email);
CREATE INDEX IF NOT EXISTS logs_task_id_idx ON logs(task_id);

-- ── Migration: 对已存在的库补字段 ───────────────────────────────────────────────
-- 如果是全新部署直接跑上面 CREATE TABLE，以下 ALTER 仅在已有表升级时使用
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS negative_keywords TEXT[];
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS custom_requirements TEXT;
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS task_type VARCHAR(20) DEFAULT 'benchmark';
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS official_sample_size INT DEFAULT 30;
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS comment_limit INT DEFAULT 500;
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS depth_key VARCHAR(20) DEFAULT 'standard';
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS time_range_days INT DEFAULT 30;
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS time_range_days_list INT[] DEFAULT '{30}';
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS official_account_urls JSONB;
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS official_accounts JSONB;
ALTER TABLE analysis_tasks ADD COLUMN IF NOT EXISTS industry_keywords TEXT[] DEFAULT '{}';
