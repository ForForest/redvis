"use client";

import { useEffect, useState, use } from "react";

function xhsUrl(noteId: string) {
  return `https://www.xiaohongshu.com/explore/${noteId}`;
}

// ── Types ──────────────────────────────────────────────────────────────────────
interface NoteCard {
  id: string; title: string; author_nickname: string; author_type: string;
  keyword_type: string; brand: string; note_type: string;
  liked_count: number; collected_count: number; comment_count: number;
  share_count: number; description: string; tags: string[];
  cover_url: string; published_at: string;
}
interface DimStats {
  count: number; viral_rate: number; viral_count: number; note_ids: string[];
  top_keywords: string[];
}
interface BrandCommentStats {
  total: number;
  keyword_freq: { word: string; weight: number }[];
  positive_keyword_freq: { word: string; weight: number }[];
  negative_keyword_freq: { word: string; weight: number }[];
  competitor_mentions: Record<string, number>;
  positive_voices: { content: string; liked_count: number }[];
  negative_voices: { content: string; liked_count: number }[];
  sentiment_ratio?: number;
  keyword_clusters?: {
    positive_themes: { theme: string; keywords: string[]; count: number }[];
    negative_themes: { theme: string; keywords: string[]; count: number }[];
  };
}
interface FlatMarketingPoint {
  keyword: string;
  sources: string[];
  note_count: number;
  note_ids: string[];
  brands: string[];
}
interface MonitorReportData {
  brand: string; brand_keywords: string[]; competitor_keywords: string[];
  time_range_days?: number; task_type: string;
  note_stats: {
    total_notes: number; brand_notes_count: number; competitor_notes_count: number;
    matrix: Record<string, Record<string, DimStats>>;
    brand_summary: Record<string, DimStats>;
    negative_notes: { id: string; title: string; author_nickname: string; liked_count: number; published_at: string; negative_signals: string[]; brand: string; }[];
    all_notes: NoteCard[];
    benchmarks: { avg_viral_rate: number };
    topic_stats?: Record<string, { count: number; avg_liked: number; max_liked?: number; viral_count?: number; viral_rate?: number; brands: string[]; sample_titles: string[]; note_ids: string[] }>;
  };
  comment_stats: {
    total_comments: number;
    by_brand: Record<string, BrandCommentStats>;
    keyword_freq: { word: string; weight: number }[];
    high_liked_voices: { content: string; liked_count: number }[];
  };
  flat_marketing_points?: FlatMarketingPoint[];
  note_insights: {
    brand_strengths?: Record<string, string>;
    key_findings: { angle: string; finding: string; impact: string; evidence: string; note_ids: string[] }[];
    recommendations: { priority: string; action: string; rationale: string; note_ids?: string[] }[];
  };
  comment_insights: {
    by_brand: Record<string, { positive_summary: string; negative_summary: string; top_positive_quotes: string[]; top_negative_quotes: string[]; insight: string; }>;
    reputation_summary?: string;
    cross_brand_insight?: string;
    attack_angles?: { target: string; weakness: string; counter: string }[];
  };
  summary: { executive_summary: string; competitive_positioning?: string; };
  surprise_findings?: { title: string; detail: string; type: "opportunity" | "risk" | "anomaly" }[];
  notes_index: Record<string, NoteCard>;
}

// ── Small Components ────────────────────────────────────────────────────────────
function Badge({ label, variant = "default" }: { label: string; variant?: "default" | "brand" | "competitor" | "official" | "kol" | "opportunity" | "risk" | "anomaly" }) {
  const styles: Record<string, string> = {
    default: "bg-[#f0f0f0] text-[#555]",
    brand: "bg-[#e8f4fd] text-[#1a6fa8]",
    competitor: "bg-[#fef3e8] text-[#b85c00]",
    official: "bg-[#e8fdf0] text-[#1a7a3c]",
    kol: "bg-[#f3e8fd] text-[#7a1ab8]",
    opportunity: "bg-[#e8fdf0] text-[#1a7a3c]",
    risk: "bg-[#fef2f2] text-[#b91c1c]",
    anomaly: "bg-[#fef9e8] text-[#92400e]",
  };
  return (
    <span className={`inline-block text-xs px-2 py-0.5 rounded-full font-medium ${styles[variant]}`}>
      {label}
    </span>
  );
}

function SectionHeader({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <div className="flex items-center gap-3 mb-4">
      <div className="w-1 h-5 bg-[#111] rounded-full shrink-0" />
      <div>
        <h2 className="text-base font-bold text-[#111]">{title}</h2>
        {subtitle && <p className="text-xs text-[#999] mt-0.5">{subtitle}</p>}
      </div>
    </div>
  );
}

function Quote({ content, liked_count, variant = "positive" }: { content: string; liked_count: number; variant?: "positive" | "negative" }) {
  const styles = variant === "positive"
    ? "border-[#bbf7d0] bg-[#f0fdf4]"
    : "border-[#fecaca] bg-[#fef2f2]";
  return (
    <div className={`border rounded-lg px-3 py-2.5 mb-2 ${styles}`}>
      <p className="text-sm text-[#333] leading-relaxed">"{content}"</p>
      <p className="text-xs text-[#999] mt-1.5">👍 {liked_count}</p>
    </div>
  );
}

function VoiceList({ voices, variant }: { voices: { content: string; liked_count: number }[]; variant: "positive" | "negative" }) {
  const [expanded, setExpanded] = useState(false);
  const THRESHOLD = 5;
  const display = expanded ? voices : voices.slice(0, THRESHOLD);
  return (
    <div>
      {display.map((v, i) => (
        <Quote key={i} content={v.content} liked_count={v.liked_count} variant={variant} />
      ))}
      {voices.length > THRESHOLD && (
        <button onClick={() => setExpanded(!expanded)} className="text-xs text-[#1a6fa8] hover:underline mt-1">
          {expanded ? "收起" : `展开全部 ${voices.length} 条`}
        </button>
      )}
    </div>
  );
}

function StatCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="bg-white rounded-xl border border-[#f0f0f0] p-4">
      <p className="text-xs text-[#999] mb-1">{label}</p>
      <p className="text-2xl font-bold text-[#111]">{value}</p>
      {sub && <p className="text-xs text-[#aaa] mt-0.5">{sub}</p>}
    </div>
  );
}

const DIM_LABEL: Record<string, string> = {
  official_image: "官号图文", official_video: "官号视频",
  ugc_image: "达人图文", ugc_video: "达人视频",
};

const ANGLE_LABEL: Record<string, string> = {
  content_health: "内容健康度",
  viral_pattern: "爆款规律",
  gap_opportunity: "内容缺口",
  own_roi: "自身 ROI",
  competitor_layout: "竞品布局",
  effect_comparison: "效果对比",
  copy_target: "参考目标",
};

const IMPACT_COLOR: Record<string, string> = {
  high: "text-red-600 bg-red-50 border-red-200",
  medium: "text-amber-600 bg-amber-50 border-amber-200",
  low: "text-[#555] bg-[#f5f5f5] border-[#e5e5e5]",
};

const PRIORITY_COLOR: Record<string, string> = {
  high: "border-l-red-400",
  medium: "border-l-amber-400",
  low: "border-l-[#ddd]",
};

// ── Main Page ──────────────────────────────────────────────────────────────────
export default function MonitorReportPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = use(params);
  const [report, setReport] = useState<MonitorReportData | null>(null);
  const [error, setError] = useState("");
  const [noteDrawer, setNoteDrawer] = useState<NoteCard | null>(null);

  useEffect(() => {
    fetch(`/api/reports/${taskId}`)
      .then((r) => r.json())
      .then((d) => {
        const content = d.content ?? d;
        setReport(content);
      })
      .catch(() => setError("报告加载失败"));
  }, [taskId]);

  if (error) return <div className="min-h-screen flex items-center justify-center text-red-500">{error}</div>;
  if (!report) return <div className="min-h-screen flex items-center justify-center text-[#999] text-sm">加载中...</div>;

  const { brand, brand_keywords = [], competitor_keywords = [], note_stats, comment_stats, note_insights, comment_insights, summary, surprise_findings = [], flat_marketing_points = [], notes_index } = report;
  const hasCompetitors = competitor_keywords.length > 0;
  const allBrands = [brand, ...competitor_keywords];
  const brandStats = note_stats.brand_summary[brand] || { count: 0, viral_rate: 0, viral_count: 0, note_ids: [] };
  const brandComments = comment_stats.by_brand[brand] || { total: 0, positive_voices: [], negative_voices: [], sentiment_ratio: 0 };
  const sentimentRatio = brandComments.sentiment_ratio ?? 0;

  // Compute total viral count for brand
  const brandNegativeNotes = note_stats.negative_notes.filter(n => n.brand === brand);

  function openNote(noteId: string) {
    const n = notes_index[noteId];
    if (n) setNoteDrawer(n);
  }

  return (
    <div className="min-h-screen bg-[#f8f9fa]">
      {/* Nav */}
      <header className="bg-white border-b border-[#f0f0f0] px-6 py-4 flex items-center justify-between sticky top-0 z-20">
        <div className="flex items-center gap-3">
          <a href="/" className="text-base font-bold tracking-tight text-[#111]">Redvis</a>
          <span className="text-xs text-[#999] border border-[#ddd] rounded-md px-1.5 py-0.5">口碑监控</span>
          <span className="text-sm text-[#555] font-medium">{brand}</span>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-[#aaa]">{note_stats.total_notes} 篇笔记 · {comment_stats.total_comments} 条评论</span>
          {hasCompetitors && (
            <a href={`/reports/${taskId}`} className="text-xs text-[#1a6fa8] hover:underline">查看竞品对标版</a>
          )}
        </div>
      </header>

      {/* Analysis Overview Banner */}
      <div className="bg-[#f0f6ff] border-b border-[#dce8f8] px-6 py-3">
        <div className="max-w-4xl mx-auto flex flex-wrap items-center gap-x-6 gap-y-1.5 text-xs text-[#444]">
          {/* 搜索词 */}
          <div className="flex items-center gap-1.5">
            <span className="text-[#888]">搜索词</span>
            <div className="flex flex-wrap gap-1">
              {brand_keywords.map((kw) => (
                <span key={kw} className="bg-[#dce8f8] text-[#1a6fa8] px-2 py-0.5 rounded-full font-medium">{kw}</span>
              ))}
              {competitor_keywords.map((kw) => (
                <span key={kw} className="bg-[#fde8d4] text-[#b85c00] px-2 py-0.5 rounded-full font-medium">{kw}</span>
              ))}
            </div>
          </div>
          <span className="text-[#ccc] hidden sm:inline">|</span>
          {/* 数据规模 */}
          <div className="flex items-center gap-3">
            <span><span className="font-semibold text-[#111]">{note_stats.total_notes}</span> 篇笔记</span>
            <span><span className="font-semibold text-[#111]">{comment_stats.total_comments}</span> 条评论</span>
            <span>近 <span className="font-semibold text-[#111]">{report.time_range_days ?? 30}</span> 天</span>
          </div>
          <span className="text-[#ccc] hidden sm:inline">|</span>
          {/* 分析流程 */}
          <div className="flex items-center gap-1.5 text-[#888]">
            <span className="bg-white border border-[#ddd] rounded px-1.5 py-0.5">① 搜索采集</span>
            <span>→</span>
            <span className="bg-white border border-[#ddd] rounded px-1.5 py-0.5">② 话题聚类</span>
            <span>→</span>
            <span className="bg-white border border-[#ddd] rounded px-1.5 py-0.5">③ 评论分析</span>
            <span>→</span>
            <span className="bg-white border border-[#ddd] rounded px-1.5 py-0.5">④ AI 洞察</span>
          </div>
        </div>
      </div>

      {/* Anchor nav */}
      <div className="bg-white border-b border-[#f0f0f0] px-6 overflow-x-auto">
        <div className="flex gap-6 text-sm text-[#888] py-3 whitespace-nowrap">
          {["overview", "voices", "content", "negative", "actions", "appendix"].map((id, i) => (
            <a key={id} href={`#${id}`} className="hover:text-[#111] transition-colors">
              {["品牌概览", "用户在说什么", "话题分布", "负面监控", "行动建议", "附件"][i]}
            </a>
          ))}
        </div>
      </div>

      <div className="max-w-4xl mx-auto px-4 py-8 space-y-10">

        {/* ── 区块 1：品牌概览 ── */}
        <section id="overview">
          <SectionHeader title="品牌概览" subtitle={`近 ${report.time_range_days ?? 30} 天数据`} />

          {/* 4 数字卡片 */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
            <StatCard label="笔记总数" value={note_stats.total_notes} />
            <StatCard label="评论总数" value={comment_stats.total_comments} />
            <StatCard label="爆款率" value={`${brandStats.viral_rate}%`} sub={`${brandStats.viral_count} 篇爆款`} />
            <StatCard label="正面评论占比" value={`${sentimentRatio}%`} sub="基于正负面词判断" />
          </div>

          {/* 执行摘要 */}
          {summary.executive_summary && (
            <div className="bg-white rounded-xl border border-[#f0f0f0] p-5 mb-4">
              <p className="text-xs text-[#999] mb-2 font-semibold uppercase tracking-wider">执行摘要</p>
              <p className="text-sm text-[#333] leading-relaxed">{summary.executive_summary}</p>
            </div>
          )}

          {/* 异常信号 */}
          {surprise_findings.length > 0 && (
            <div className="space-y-3">
              {surprise_findings.map((f, i) => (
                <div key={i} className="bg-white rounded-xl border border-[#f0f0f0] p-4 flex gap-3">
                  <Badge label={f.type === "opportunity" ? "机会" : f.type === "risk" ? "风险" : "异常"} variant={f.type} />
                  <div>
                    <p className="text-sm font-semibold text-[#111] mb-1">{f.title}</p>
                    <p className="text-xs text-[#666] leading-relaxed">{f.detail}</p>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* 竞品对比数字行 */}
          {hasCompetitors && (
            <div className="mt-4 bg-white rounded-xl border border-[#f0f0f0] p-4">
              <p className="text-xs text-[#999] mb-3 font-semibold">竞品对比</p>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-xs text-[#999] border-b border-[#f0f0f0]">
                      <th className="text-left pb-2 font-medium">品牌</th>
                      <th className="text-right pb-2 font-medium">笔记数</th>
                      <th className="text-right pb-2 font-medium">爆款率</th>
                      <th className="text-right pb-2 font-medium">评论数</th>
                      <th className="text-right pb-2 font-medium">正面占比</th>
                    </tr>
                  </thead>
                  <tbody>
                    {allBrands.map((b) => {
                      const bs = note_stats.brand_summary[b] || { count: 0, viral_rate: 0 };
                      const bc = comment_stats.by_brand[b] || { total: 0, sentiment_ratio: 0 };
                      return (
                        <tr key={b} className={`border-b border-[#f8f8f8] ${b === brand ? "font-semibold" : ""}`}>
                          <td className="py-2">{b === brand ? `${b} ★` : b}</td>
                          <td className="text-right py-2">{bs.count}</td>
                          <td className="text-right py-2">{bs.viral_rate}%</td>
                          <td className="text-right py-2">{bc.total}</td>
                          <td className="text-right py-2">{bc.sentiment_ratio ?? 0}%</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>

        {/* ── 区块 2：用户在说什么 ── */}
        <section id="voices">
          <SectionHeader title="用户在说什么" />

          {allBrands.map((b) => {
            const bc = comment_stats.by_brand[b] || { total: 0, positive_voices: [], negative_voices: [] };
            const ci = comment_insights.by_brand?.[b];
            const clusters = bc.keyword_clusters;
            return (
              <div key={b} className="bg-white rounded-xl border border-[#f0f0f0] p-5 mb-4">
                <div className="flex items-center gap-2 mb-4">
                  {hasCompetitors && (
                    <Badge label={b === brand ? "自己品牌" : "竞品"} variant={b === brand ? "brand" : "competitor"} />
                  )}
                  <span className="font-semibold text-[#111]">{b}</span>
                  <span className="text-xs text-[#aaa]">{bc.total} 条评论</span>
                </div>

                {/* 语义聚类主题 */}
                {clusters && (
                  <div className="grid md:grid-cols-2 gap-4 mb-4">
                    <div>
                      <p className="text-xs font-semibold text-emerald-700 mb-2">正面主题</p>
                      {clusters.positive_themes.map((t, i) => (
                        <div key={i} className="flex items-center gap-2 mb-1.5">
                          <span className="text-xs bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5 rounded-full">{t.theme}</span>
                          <span className="text-xs text-[#aaa]">{t.keywords.slice(0, 3).join("、")}</span>
                          <span className="text-xs text-[#bbb] ml-auto">{t.count} 条</span>
                        </div>
                      ))}
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-red-700 mb-2">负面主题</p>
                      {clusters.negative_themes.map((t, i) => (
                        <div key={i} className="flex items-center gap-2 mb-1.5">
                          <span className="text-xs bg-red-50 text-red-700 border border-red-200 px-2 py-0.5 rounded-full">{t.theme}</span>
                          <span className="text-xs text-[#aaa]">{t.keywords.slice(0, 3).join("、")}</span>
                          <span className="text-xs text-[#bbb] ml-auto">{t.count} 条</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* AI 洞察 */}
                {ci && (
                  <div className="grid md:grid-cols-2 gap-3 mb-4 text-xs">
                    <div className="bg-emerald-50 rounded-lg p-3">
                      <p className="font-semibold text-emerald-800 mb-1">正面</p>
                      <p className="text-emerald-700">{ci.positive_summary}</p>
                    </div>
                    <div className="bg-red-50 rounded-lg p-3">
                      <p className="font-semibold text-red-800 mb-1">负面</p>
                      <p className="text-red-700">{ci.negative_summary}</p>
                    </div>
                  </div>
                )}

                {/* 原声 */}
                <div className="grid md:grid-cols-2 gap-4">
                  <div>
                    <p className="text-xs font-semibold text-[#555] mb-2">正面原声</p>
                    <VoiceList voices={bc.positive_voices} variant="positive" />
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-[#555] mb-2">负面原声</p>
                    <VoiceList voices={bc.negative_voices} variant="negative" />
                  </div>
                </div>
              </div>
            );
          })}

          {/* 跨品牌洞察 */}
          {hasCompetitors && comment_insights.cross_brand_insight && (
            <div className="bg-[#fffbeb] border border-amber-200 rounded-xl p-4">
              <p className="text-xs font-semibold text-amber-800 mb-1">跨品牌洞察</p>
              <p className="text-sm text-amber-900">{comment_insights.cross_brand_insight}</p>
            </div>
          )}
        </section>

        {/* ── 区块 3：话题分布 ── */}
        <section id="content">
          <SectionHeader title="话题分布" subtitle="用户在讨论什么，按爆款率排序" />

          {report.note_stats.topic_stats && Object.keys(report.note_stats.topic_stats).length > 0 ? (
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
              {Object.entries(report.note_stats.topic_stats)
                .sort((a, z) => {
                  const vr = (z[1].viral_rate ?? 0) - (a[1].viral_rate ?? 0);
                  return vr !== 0 ? vr : z[1].count - a[1].count;
                })
                .map(([topic, data]) => {
                  const viralRate = data.viral_rate ?? 0;
                  const borderClass = viralRate >= 30 ? "border-emerald-400" : viralRate >= 15 ? "border-amber-400" : "border-[#f0f0f0]";
                  return (
                    <div key={topic} className={`bg-white rounded-xl border ${borderClass} p-4 hover:border-[#ddd] transition-colors`}>
                      <p className="text-sm font-semibold text-[#111] mb-2">{topic}</p>
                      <div className="flex items-center gap-3 mb-1">
                        <span className="text-xs text-[#555]">{data.count} 篇</span>
                        <span className="text-xs text-[#aaa]">均赞 {data.avg_liked}</span>
                      </div>
                      {(data.viral_count !== undefined || data.viral_rate !== undefined) && (
                        <div className="flex items-center gap-2 mb-2">
                          <span className={`text-xs font-medium ${viralRate >= 30 ? "text-emerald-600" : viralRate >= 15 ? "text-amber-600" : "text-[#aaa]"}`}>
                            🔥 爆款率 {viralRate}%
                          </span>
                          {data.viral_count !== undefined && data.viral_count > 0 && (
                            <span className="text-xs text-[#aaa]">{data.viral_count} 篇爆款</span>
                          )}
                          {data.max_liked !== undefined && data.max_liked > 0 && (
                            <span className="text-xs text-[#bbb]">最高 {data.max_liked} 赞</span>
                          )}
                        </div>
                      )}
                      {hasCompetitors && data.brands.length > 0 && (
                        <div className="flex flex-wrap gap-1 mb-2">
                          {data.brands.map((b: string) => (
                            <Badge key={b} label={b === brand ? "自己" : b} variant={b === brand ? "brand" : "competitor"} />
                          ))}
                        </div>
                      )}
                      {data.sample_titles.length > 0 && (
                        <p className="text-[10px] text-[#bbb] leading-relaxed line-clamp-2">
                          {data.sample_titles[0]}
                        </p>
                      )}
                    </div>
                  );
                })}
            </div>
          ) : (
            <div className="bg-white rounded-xl border border-[#f0f0f0] p-8 text-center text-[#aaa] text-sm">
              话题数据生成中...
            </div>
          )}
        </section>

                {/* ── 区块 4：负面监控 ── */}
        <section id="negative">
          <SectionHeader title="负面监控" subtitle="含差评信号的笔记" />

          {allBrands.map((b) => {
            const negNotes = note_stats.negative_notes.filter(n => n.brand === b);
            if (negNotes.length === 0 && !hasCompetitors) return null;
            return (
              <div key={b} className="bg-white rounded-xl border border-[#f0f0f0] p-5 mb-4">
                <div className="flex items-center gap-2 mb-3">
                  {hasCompetitors && (
                    <Badge label={b === brand ? "自己品牌" : "竞品"} variant={b === brand ? "brand" : "competitor"} />
                  )}
                  <span className="font-semibold text-[#111]">{b}</span>
                  <span className="text-xs text-red-500 ml-auto">{negNotes.length} 篇负面笔记</span>
                </div>
                {negNotes.length === 0 ? (
                  <p className="text-xs text-[#aaa]">暂无负面笔记</p>
                ) : (
                  <div className="space-y-2">
                    {negNotes.slice(0, 10).map((n) => (
                      <div key={n.id} className="flex items-start gap-3 py-2 border-b border-[#f8f8f8] last:border-0">
                        <div className="flex-1 min-w-0">
                          <a href={xhsUrl(n.id)} target="_blank" rel="noopener noreferrer"
                            className="text-sm text-[#111] hover:text-[#1a6fa8] hover:underline line-clamp-1">
                            {n.title || "（无标题）"}
                          </a>
                          <div className="flex flex-wrap gap-1 mt-1">
                            {n.negative_signals.map((s) => (
                              <span key={s} className="text-[10px] bg-red-50 text-red-600 border border-red-200 px-1.5 py-0.5 rounded">{s}</span>
                            ))}
                          </div>
                        </div>
                        <div className="text-right flex-shrink-0">
                          <p className="text-xs text-[#aaa]">👍 {n.liked_count}</p>
                          <p className="text-[10px] text-[#bbb]">{n.published_at?.slice(0, 10)}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </section>

        {/* ── 区块 5：行动建议 ── */}
        <section id="actions">
          <SectionHeader title="行动建议" />

          {/* 核心发现 */}
          {note_insights.key_findings?.length > 0 && (
            <div className="space-y-3 mb-6">
              {note_insights.key_findings.map((f, i) => (
                <div key={i} className="bg-white rounded-xl border border-[#f0f0f0] p-4">
                  <div className="flex items-center gap-2 mb-2">
                    <span className="text-xs font-semibold text-[#555]">{ANGLE_LABEL[f.angle] ?? f.angle}</span>
                    <span className={`text-[10px] px-1.5 py-0.5 rounded border font-medium ${IMPACT_COLOR[f.impact] ?? IMPACT_COLOR.low}`}>
                      {f.impact === "high" ? "高优先" : f.impact === "medium" ? "中优先" : "低优先"}
                    </span>
                  </div>
                  <p className="text-sm text-[#333] mb-2">{f.finding}</p>
                  <p className="text-xs text-[#888] mb-2">{f.evidence}</p>
                  {f.note_ids?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {f.note_ids.slice(0, 3).map((nid) => {
                        const n = notes_index[nid];
                        return n ? (
                          <a key={nid} href={xhsUrl(nid)} target="_blank" rel="noopener noreferrer"
                            className="text-[10px] bg-[#f5f5f5] text-[#1a6fa8] px-2 py-0.5 rounded hover:underline">
                            {n.title?.slice(0, 15) || nid.slice(0, 8)}...
                          </a>
                        ) : null;
                      })}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* 行动建议列表 */}
          {note_insights.recommendations?.length > 0 && (
            <div className="space-y-3">
              <p className="text-xs text-[#999] font-semibold uppercase tracking-wider">具体行动</p>
              {note_insights.recommendations.map((r, i) => (
                <div key={i} className={`bg-white rounded-xl border border-[#f0f0f0] border-l-4 ${PRIORITY_COLOR[r.priority] ?? PRIORITY_COLOR.low} p-4`}>
                  <p className="text-sm font-medium text-[#111] mb-1">{r.action}</p>
                  <p className="text-xs text-[#888] mb-2">{r.rationale}</p>
                  {r.note_ids && r.note_ids.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {r.note_ids.slice(0, 2).map((nid) => {
                        const n = notes_index[nid];
                        return n ? (
                          <a key={nid} href={xhsUrl(nid)} target="_blank" rel="noopener noreferrer"
                            className="text-[10px] bg-[#f5f5f5] text-[#1a6fa8] px-2 py-0.5 rounded hover:underline">
                            参考笔记: {n.title?.slice(0, 12) || nid.slice(0, 8)}...
                          </a>
                        ) : null;
                      })}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        {/* ── 区块 6：附件 ── */}
        <section id="appendix">
          <SectionHeader title="附件" subtitle="全部采集笔记，按发布时间倒序" />
          {allBrands.map((b) => {
            const brandNotes = (note_stats.all_notes || [])
              .filter(n => n.brand === b)
              .sort((a, z) => new Date(z.published_at).getTime() - new Date(a.published_at).getTime());
            return (
              <div key={b} className="bg-white rounded-xl border border-[#f0f0f0] mb-4">
                <div className="flex items-center gap-2 px-5 py-3 border-b border-[#f0f0f0]">
                  {hasCompetitors && (
                    <Badge label={b === brand ? "自己品牌" : "竞品"} variant={b === brand ? "brand" : "competitor"} />
                  )}
                  <span className="font-semibold text-[#111]">{b}</span>
                  <span className="text-xs text-[#aaa]">{brandNotes.length} 篇</span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs border-collapse min-w-[600px]">
                    <thead>
                      <tr className="bg-[#f9f9f9]">
                        <th className="border border-[#f0f0f0] px-3 py-2 text-left text-[#999] font-medium">标题</th>
                        <th className="border border-[#f0f0f0] px-3 py-2 text-left text-[#999] font-medium">作者</th>
                        <th className="border border-[#f0f0f0] px-3 py-2 text-center text-[#999] font-medium">类型</th>
                        <th className="border border-[#f0f0f0] px-3 py-2 text-center text-[#999] font-medium">点赞</th>
                        <th className="border border-[#f0f0f0] px-3 py-2 text-center text-[#999] font-medium">收藏</th>
                        <th className="border border-[#f0f0f0] px-3 py-2 text-center text-[#999] font-medium">发布日期</th>
                      </tr>
                    </thead>
                    <tbody>
                      {brandNotes.map(n => (
                        <tr key={n.id} className="hover:bg-[#fafafa]">
                          <td className="border border-[#f0f0f0] px-3 py-2 max-w-[200px]">
                            <a href={xhsUrl(n.id)} target="_blank" rel="noopener noreferrer"
                              className="text-[#1a6fa8] hover:underline line-clamp-2">
                              {n.title || "无标题"}
                            </a>
                          </td>
                          <td className="border border-[#f0f0f0] px-3 py-2 text-[#555]">@{n.author_nickname}</td>
                          <td className="border border-[#f0f0f0] px-3 py-2 text-center text-[#555]">
                            {n.author_type === "official" ? "官号" : "达人"}·{n.note_type === "video" ? "视频" : "图文"}
                          </td>
                          <td className="border border-[#f0f0f0] px-3 py-2 text-center text-[#111] font-medium">{n.liked_count}</td>
                          <td className="border border-[#f0f0f0] px-3 py-2 text-center text-[#555]">{n.collected_count}</td>
                          <td className="border border-[#f0f0f0] px-3 py-2 text-center text-[#999]">{n.published_at?.slice(0, 10)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            );
          })}
        </section>

      </div>

      {/* Note Drawer */}
      {noteDrawer && (
        <div className="fixed inset-0 z-50 flex items-end md:items-center justify-center p-4">
          <div className="absolute inset-0 bg-black/40" onClick={() => setNoteDrawer(null)} />
          <div className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-md max-h-[80vh] overflow-y-auto">
            <button onClick={() => setNoteDrawer(null)} className="absolute top-4 right-4 text-[#aaa] hover:text-[#555]">✕</button>
            <div className="flex gap-2 mb-3">
              <Badge label={noteDrawer.author_type === "official" ? "官号" : "达人"} variant={noteDrawer.author_type === "official" ? "official" : "kol"} />
              <Badge label={noteDrawer.note_type === "video" ? "视频" : "图文"} />
            </div>
            <h3 className="font-semibold text-[#111] mb-2">{noteDrawer.title}</h3>
            <p className="text-xs text-[#888] mb-3">@{noteDrawer.author_nickname} · {noteDrawer.published_at?.slice(0, 10)}</p>
            <div className="flex gap-4 text-xs text-[#555] mb-3">
              <span>👍 {noteDrawer.liked_count}</span>
              <span>⭐ {noteDrawer.collected_count}</span>
              <span>💬 {noteDrawer.comment_count}</span>
            </div>
            {noteDrawer.description && <p className="text-sm text-[#555] mb-4 leading-relaxed">{noteDrawer.description}</p>}
            <a href={xhsUrl(noteDrawer.id)} target="_blank" rel="noopener noreferrer"
              className="block text-center bg-[#111] text-white rounded-xl py-2.5 text-sm font-medium hover:bg-[#333] transition-colors">
              在小红书查看 →
            </a>
          </div>
        </div>
      )}
    </div>
  );
}


