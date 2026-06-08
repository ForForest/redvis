# xhs-insight Skill

## 简介

**xhs-insight** 是一个小红书内容洞察工具，帮助品牌运营和内容策略师快速了解：

- 某关键词下的爆款规律和内容方向
- 某账号的选题结构和发布模式
- 某关键词下用户评论的真实需求和痛点

> 本工具输出的是**聚合洞察结果**，不输出全量原始数据。

---

## 能力列表

| 工具名 | 说明 | 消耗点数 |
|---|---|---|
| `xhs_keyword_insight` | 关键词爆款分析 | 3 点起 |
| `xhs_account_insight` | 账号内容拆解 | 3 点起 |
| `xhs_comment_insight` | 评论需求分析 | 2 点起 |

---

## 使用方式

### 关键词洞察

```
分析小红书关键词「防晒霜」的爆款规律
```

Skill 会调用 `xhs_keyword_insight`，返回：
- 爆款率、内容方向、选题分布
- 评论需求分类（可选）
- 少量样本笔记标题作为证据

### 账号拆解

```
拆解小红书账号 user_id=5a9f3c4e82ec39... 的内容结构
```

Skill 会调用 `xhs_account_insight`，返回：
- 官号/达人内容分布
- 图文/视频爆款率对比
- 发布时间规律

### 评论洞察

```
分析小红书「防晒霜」关键词下用户评论的痛点
```

Skill 会调用 `xhs_comment_insight`，返回：
- 正负面主题聚类
- 高频需求词
- 少量原声引用（去标识化）

---

## 计费说明

- 免费层：每个 API key 赠送 1 次免费分析（低样本，10 篇笔记，3 篇评论来源）
- 付费层：按点数消耗，大样本/深度评论按阶梯加点
- 缓存命中：同一关键词/账号在 48 小时内重复请求不重复扣费

---

## 配置

在 OpenClaw 中配置此 Skill 时，需要提供：

```json
{
  "api_base_url": "https://your-redvis-backend.com",
  "api_key": "your-api-key-here"
}
```

---

## 输出字段说明

### keyword_insight / account_insight

```json
{
  "type": "keyword_insight",
  "subject": "防晒霜",
  "coverage": {
    "notes_analyzed": 10,
    "comments_analyzed": 45,
    "note": "评论覆盖率受配额限制"
  },
  "content_overview": {
    "total_notes": 10,
    "matrix": { "防晒霜": { "ugc_image": { "count": 6, "viral_rate": 33.3 } } },
    "topic_clusters": [{ "topic": "防晒测评", "count": 4, "viral_rate": 50 }],
    "sample_notes": [{ "title": "...", "liked_count": 1200 }]
  },
  "insights": {
    "key_findings": [{ "angle": "own_roi", "finding": "...", "impact": "high" }],
    "recommendations": [{ "priority": "high", "action": "..." }]
  }
}
```

### comment_insight

```json
{
  "type": "comment_insight",
  "subject": "防晒霜",
  "comment_overview": {
    "by_brand": {
      "防晒霜": {
        "total": 45,
        "sentiment_ratio": 62.5,
        "positive_quotes": [{ "snippet": "...", "liked_count": 12 }],
        "negative_quotes": [{ "snippet": "...", "liked_count": 5 }]
      }
    }
  }
}
```

---

## 注意事项

- 本工具**不提供**全量原始笔记/评论导出
- 本工具**不提供**用户主页链接、头像、昵称等个人信息
- 本工具**不支持**自动发帖、自动评论、自动私信等操作
- 数据来源为公开内容，分析结果仅供内容策略参考

---

## 版本

- v0.1.0 — 初始版本，支持 keyword_insight / account_insight / comment_insight
