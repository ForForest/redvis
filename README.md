# Redvis · 小红书营销洞察工具

输入品牌 / 竞品关键词，自动采集小红书笔记与评论，输出一份可以直接开会用的分析报告。
面向品牌市场负责人，每一个分析结论旁都直接嵌入用户真实原声作为证据，让结论可被验证。

## 功能

- **评论分析**：关注点 Top10、问题类型分类、竞品提及、高赞原声、高咨询笔记
- **笔记分析**：品牌 vs 竞品主题对比、图文 vs 视频表现差异、官号 vs 达人结构差异，各自附爆款共性
- **核心结论 + 行动建议**：3 条数据支撑的结论 + 3-5 条带执行角度的建议

报告 JSON 结构与示例见 [`DECISIONS.md`](DECISIONS.md) 和 [`demo_report.json`](demo_report.json)。

## 技术栈

- **前端** `frontend/`：Next.js + TailwindCSS + shadcn/ui + Recharts
- **后端** `backend/`：Python + Supabase（PostgreSQL）
- **数据采集**：TikHub API
- **AI 分析**：Gemini（Google AI Studio）
- **媒体分析**：Modal

## 本地运行

```bash
# 1. 后端
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt          # 若无 requirements.txt，按 import 安装依赖
cp .env.example .env                      # 填入真实密钥
python server.py                          # 默认 http://localhost:8787

# 2. 前端
cd frontend
npm install
cp .env.example .env.local                # 填入真实密钥
npm run dev                               # http://localhost:3000
```

或在项目根目录直接 `./start.sh` 同时启动前后端。

> 所有密钥放在 `.env` / `.env.local` 中，已被 `.gitignore` 排除，不会提交到仓库。
