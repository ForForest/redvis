-- 注册码表
CREATE TABLE IF NOT EXISTS licenses (
  id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  email TEXT,
  plan TEXT DEFAULT 'basic',
  quota INTEGER DEFAULT 10,
  used INTEGER DEFAULT 0,
  expires_at TIMESTAMPTZ NOT NULL,
  activated_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 插入一个测试码（10次，90天）
INSERT INTO licenses (code, plan, quota, expires_at)
VALUES ('REDVIS-TEST-0001', 'basic', 10, NOW() + INTERVAL '90 days')
ON CONFLICT (code) DO NOTHING;
