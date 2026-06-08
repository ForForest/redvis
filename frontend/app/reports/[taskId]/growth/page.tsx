"use client";

import Link from "next/link";
import { useEffect, useState, use } from "react";

function xhsUrl(noteId: string) {
  return `https://www.xiaohongshu.com/explore/${noteId}`;
}

interface NoteCard {
  id: string;
  title: string;
  author_nickname: string;
  author_type: string;
  keyword_type: string;
  brand: string;
  note_type: string;
  liked_count: number;
  collected_count: number;
  comment_count: number;
  share_count: number;
  description: string;
  tags: string[];
  cover_url: string;
  published_at: string;
}

interface DimStats {
  count: number;
  viral_rate: number;
  viral_count: number;
  note_ids: string[];
  top_keywords: string[];
}

interface CommentBrandStats {
  total: number;
  positive_voices: { content: string; liked_count: number }[];
  negative_voices: { content: string; liked_count: number }[];
  positive_keyword_freq?: { word: string; weight: number }[];
  negative_keyword_freq?: { word: string; weight: number }[];
  sentiment_ratio?: number;
  keyword_clusters?: {
    positive_themes: { theme: string; keywords: string[]; count: number }[];
    negative_themes: { theme: string; keywords: string[]; count: number }[];
  };
}

interface GrowthRecommendationItem {
  title: string;
  detail: string;
  priority: "high" | "medium" | "low";
  note_ids?: string[];
}

interface GrowthReportData {
  brand: string;
  brand_keywords: string[];
  industry_keywords?: string[];
  time_range_days?: number;
  task_type: string;
  note_stats: {
    total_notes: number;
    brand_notes_count: number;
    competitor_notes_count: number;
    matrix: Record<string, Record<string, DimStats>>;
    brand_summary: Record<string, DimStats>;
    negative_notes: { id: string; title: string; author_nickname: string; liked_count: number; published_at: string; negative_signals: string[]; brand: string }[];
    all_notes: NoteCard[];
    industry_notes?: NoteCard[];
    industry_topic_stats?: Record<string, { count: number; avg_liked: number; max_liked?: number; viral_count?: number; viral_rate?: number; brands: string[]; sample_titles: string[]; note_ids: string[] }>;
  };
  comment_stats: {
    total_comments: number;
    by_brand: Record<string, CommentBrandStats>;
  };
  industry_insights?: {
    hot_topics: { topic: string; viral_rate: number; count: number; max_liked: number; note_ids?: string[] }[];
    opportunity_gaps: string[];
    industry_insight: string;
  };
  growth_recommendations?: {
    投放建议: GrowthRecommendationItem[];
    负面管理建议: GrowthRecommendationItem[];
    账号运营建议: GrowthRecommendationItem[];
  };
  comment_insights?: {
    by_brand: Record<string, { positive_summary: string; negative_summary: string; top_positive_quotes: string[]; top_negative_quotes: string[]; insight: string }>;
  };
  summary: { executive_summary: string };
  surprise_findings?: { title: string; detail: string; type: "opportunity" | "risk" | "anomaly" }[];
  notes_index: Record<string, NoteCard>;
}

function Badge({ label, variant = "default" }: { label: string; variant?: "default" | "official" | "ugc" | "high" | "medium" | "low" | "opportunity" | "risk" | "anomaly" }) {
  const styles: Record<string, string> = {
    default: "bg-[#f0f0f0] text-[#555]",
    official: "bg-[#e8fdf0] text-[#1a7a3c]",
    ugc: "bg-[#e8f4fd] text-[#1a6fa8]",
    high: "bg-red-50 text-red-600",
    medium: "bg-amber-50 text-amber-700",
    low: "bg-[#f5f5f5] text-[#666]",
    opportunity: "bg-[#e8fdf0] text-[#1a7a3c]",
    risk: "bg-[#fef2f2] text-[#b91c1c]",
    anomaly: "bg-[#fef9e8] text-[#92400e]",
  };
  return <span className={`inline-block text-xs px-2 py-0.5 rounded-full font-medium ${styles[variant]}`}>{label}</span>;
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

function VoiceList({ voices, variant }: { voices: { content: string; liked_count: number }[]; variant: "positive" | "negative" }) {
  if (!voices?.length) return <p className="text-xs text-[#aaa]">暂无数据</p>;
  return (
    <div className="space-y-2">
      {voices.slice(0, 6).map((v, i) => (
        <div key={i} className={`border rounded-lg px-3 py-2.5 ${variant === "positive" ? "border-[#bbf7d0] bg-[#f0fdf4]" : "border-[#fecaca] bg-[#fef2f2]"}`}>
          <p className="text-sm text-[#333] leading-relaxed">“{v.content}”</p>
          <p className="text-xs text-[#999] mt-1.5">👍 {v.liked_count}</p>
        </div>
      ))}
    </div>
  );
}

function MatrixCell({ stats }: { stats?: DimStats }) {
  if (!stats || stats.count === 0) {
    return <td className="border border-[#f0f0f0] px-3 py-2 text-center text-[#ccc] text-xs">—</td>;
  }
  const rate = stats.viral_rate ?? 0;
  const color = rate >= 30 ? "text-[#16a34a]" : rate >= 15 ? "text-[#ca8a04]" : "text-[#999]";
  return (
    <td className="border border-[#f0f0f0] px-3 py-2 text-center">
      <div className="text-sm font-semibold text-[#111]">{stats.count}</div>
      <div className={`text-xs ${color}`}>{rate}%爆</div>
    </td>
  );
}

const NAVS = [
  { id: "summary", label: "总结" },
  { id: "industry", label: "行业洞察" },
  { id: "brand", label: "品牌现状" },
  { id: "actions", label: "增长建议" },
  { id: "appendix", label: "附件" },
];

export default function GrowthReportPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = use(params);
  const [report, setReport] = useState<GrowthReportData | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`/api/reports/${taskId}`)
      .then((r) => r.json())
      .then((d) => setReport(d.content ?? d))
      .catch(() => setError("报告加载失败"));
  }, [taskId]);

  if (error) return <div className="min-h-screen flex items-center justify-center text-red-500">{error}</div>;
  if (!report) return <div className="min-h-screen flex items-center justify-center text-[#999] text-sm">加载中...</div>;

  const { brand, brand_keywords = [], industry_keywords = [], note_stats, comment_stats, industry_insights, growth_recommendations, comment_insights, summary, surprise_findings = [], notes_index } = report;
  const brandSummary = note_stats.brand_summary?.[brand] || { count: 0, viral_rate: 0, viral_count: 0, note_ids: [] };
  const brandComments = comment_stats.by_brand?.[brand] || { total: 0, positive_voices: [], negative_voices: [], sentiment_ratio: 0 };
  const avgLiked = note_stats.all_notes?.length ? Math.round(note_stats.all_notes.reduce((sum, n) => sum + (n.liked_count || 0), 0) / note_stats.all_notes.length) : 0;
  const dimLabels: Record<string, string> = {
    official_image: "官号图文",
    official_video: "官号视频",
    ugc_image: "达人图文",
    ugc_video: "达人视频",
  };

  const recommendationSections = [
    { key: "投放建议", items: growth_recommendations?.投放建议 || [] },
    { key: "负面管理建议", items: growth_recommendations?.负面管理建议 || [] },
    { key: "账号运营建议", items: growth_recommendations?.账号运营建议 || [] },
  ] as const;

  return (
    <div className="min-h-screen bg-[#f8f9fa]">
      <header className="bg-white border-b border-[#f0f0f0] sticky top-0 z-20">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <Link href="/" className="text-base font-bold tracking-tight text-[#111]">Redvis</Link>
              <span className="text-xs text-[#999] border border-[#ddd] rounded-md px-1.5 py-0.5">增长建议</span>
              <span className="text-sm text-[#555] font-medium">{brand}</span>
            </div>
            <p className="text-xs text-[#bbb] mt-1">品牌词：{brand_keywords.join("、") || "—"} · 行业词：{industry_keywords.join("、") || "—"}</p>
          </div>
          <div className="text-xs text-[#999]">{note_stats.total_notes} 篇笔记 · {comment_stats.total_comments} 条评论</div>
        </div>
        <div className="max-w-5xl mx-auto px-4 sm:px-6 overflow-x-auto">
          <div className="flex gap-6 text-sm text-[#888] py-3 whitespace-nowrap">
            {NAVS.map((nav) => (
              <a key={nav.id} href={`#${nav.id}`} className="hover:text-[#111] transition-colors">{nav.label}</a>
            ))}
          </div>
        </div>
      </header>

      <div className="bg-[#f0f6ff] border-b border-[#dce8f8] px-4 sm:px-6 py-3">
        <div className="max-w-5xl mx-auto flex flex-wrap items-center gap-x-6 gap-y-1.5 text-xs text-[#444]">
          <span><span className="font-semibold text-[#111]">{note_stats.total_notes}</span> 篇品牌笔记</span>
          <span><span className="font-semibold text-[#111]">{note_stats.industry_notes?.length || 0}</span> 篇行业笔记</span>
          <span><span className="font-semibold text-[#111]">{comment_stats.total_comments}</span> 条评论</span>
          <span>近 <span className="font-semibold text-[#111]">{report.time_range_days ?? 30}</span> 天</span>
        </div>
      </div>

      <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-10">
        <section id="summary">
          <SectionHeader title="总结概览" subtitle="行业趋势 × 品牌现状 × 下一步动作" />
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
            <div className="bg-white rounded-xl border border-[#f0f0f0] p-4"><p className="text-xs text-[#999] mb-1">品牌笔记数</p><p className="text-2xl font-bold text-[#111]">{note_stats.total_notes}</p></div>
            <div className="bg-white rounded-xl border border-[#f0f0f0] p-4"><p className="text-xs text-[#999] mb-1">平均点赞</p><p className="text-2xl font-bold text-[#111]">{avgLiked}</p></div>
            <div className="bg-white rounded-xl border border-[#f0f0f0] p-4"><p className="text-xs text-[#999] mb-1">爆款率</p><p className="text-2xl font-bold text-[#111]">{brandSummary.viral_rate || 0}%</p></div>
            <div className="bg-white rounded-xl border border-[#f0f0f0] p-4"><p className="text-xs text-[#999] mb-1">总评论数</p><p className="text-2xl font-bold text-[#111]">{comment_stats.total_comments}</p></div>
          </div>
          <div className="bg-white rounded-xl border border-[#f0f0f0] p-5 mb-4">
            <p className="text-xs text-[#999] mb-2 font-semibold uppercase tracking-wider">执行摘要</p>
            <p className="text-sm text-[#333] leading-relaxed whitespace-pre-line">{summary.executive_summary || "—"}</p>
          </div>
          {surprise_findings.length > 0 && (
            <div className="grid md:grid-cols-3 gap-3">
              {surprise_findings.map((item, i) => (
                <div key={i} className="bg-white rounded-xl border border-[#f0f0f0] p-4">
                  <div className="mb-2"><Badge label={item.type === "opportunity" ? "机会" : item.type === "risk" ? "风险" : "异常"} variant={item.type} /></div>
                  <p className="text-sm font-semibold text-[#111] mb-1">{item.title}</p>
                  <p className="text-xs text-[#666] leading-relaxed">{item.detail}</p>
                </div>
              ))}
            </div>
          )}
        </section>

        <section id="industry">
          <SectionHeader title="行业洞察" subtitle="行业热点和品牌尚未覆盖的机会" />
          {industry_insights?.hot_topics?.length ? (
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3 mb-4">
              {industry_insights.hot_topics
                .sort((a, b) => (b.viral_rate || 0) - (a.viral_rate || 0))
                .map((topic) => {
                  const border = topic.viral_rate >= 30 ? "border-emerald-400" : topic.viral_rate >= 15 ? "border-amber-400" : "border-[#f0f0f0]";
                  return (
                    <div key={topic.topic} className={`bg-white rounded-xl border ${border} p-4`}>
                      <p className="text-sm font-semibold text-[#111] mb-2">{topic.topic}</p>
                      <div className="flex items-center gap-3 text-xs text-[#666] mb-1">
                        <span>{topic.count} 篇</span>
                        <span className={topic.viral_rate >= 30 ? "text-emerald-600" : topic.viral_rate >= 15 ? "text-amber-600" : "text-[#999]"}>爆款率 {topic.viral_rate}%</span>
                      </div>
                      <p className="text-xs text-[#aaa]">最高 {topic.max_liked} 赞</p>
                    </div>
                  );
                })}
            </div>
          ) : (
            <div className="bg-white rounded-xl border border-[#f0f0f0] p-6 text-sm text-[#aaa] mb-4">未设置行业关键词，行业洞察区块暂无数据</div>
          )}
          {industry_insights?.opportunity_gaps?.length ? (
            <div className="bg-white rounded-xl border border-[#f0f0f0] p-5 mb-4">
              <p className="text-xs text-[#999] mb-3 font-semibold uppercase tracking-wider">机会差距</p>
              <div className="space-y-2">
                {industry_insights.opportunity_gaps.map((gap, i) => <p key={i} className="text-sm text-[#333]">• {gap}</p>)}
              </div>
            </div>
          ) : null}
          <div className="bg-white rounded-xl border border-[#f0f0f0] p-5">
            <p className="text-xs text-[#999] mb-2 font-semibold uppercase tracking-wider">一句话总结</p>
            <p className="text-sm text-[#333] leading-relaxed">{industry_insights?.industry_insight || "未设置行业关键词，行业洞察区块暂无数据"}</p>
          </div>
        </section>

        <section id="brand">
          <SectionHeader title="品牌现状" subtitle="品牌内容表现和评论反馈" />
          <div className="bg-white rounded-xl border border-[#f0f0f0] p-5 mb-4">
            <p className="text-xs text-[#999] mb-3 font-semibold uppercase tracking-wider">内容矩阵</p>
            <div className="overflow-x-auto">
              <table className="w-full text-sm border-collapse min-w-[420px]">
                <thead>
                  <tr className="bg-[#f9f9f9]">
                    <th className="border border-[#f0f0f0] px-3 py-2 text-left text-xs text-[#999] font-medium">品牌</th>
                    {Object.entries(dimLabels).map(([key, label]) => <th key={key} className="border border-[#f0f0f0] px-3 py-2 text-center text-xs text-[#999] font-medium">{label}</th>)}
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td className="border border-[#f0f0f0] px-3 py-2 text-sm font-medium text-[#111]">{brand}</td>
                    {Object.keys(dimLabels).map((key) => <MatrixCell key={key} stats={note_stats.matrix?.[brand]?.[key]} />)}
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid md:grid-cols-2 gap-4 mb-4">
            <div className="bg-white rounded-xl border border-[#f0f0f0] p-5">
              <p className="text-xs text-[#999] mb-3 font-semibold uppercase tracking-wider">评论亮点</p>
              {comment_insights?.by_brand?.[brand] && (
                <div className="grid gap-3 mb-4 text-xs">
                  <div className="bg-emerald-50 rounded-lg p-3"><p className="font-semibold text-emerald-800 mb-1">正面</p><p className="text-emerald-700">{comment_insights.by_brand[brand].positive_summary}</p></div>
                  <div className="bg-red-50 rounded-lg p-3"><p className="font-semibold text-red-800 mb-1">负面</p><p className="text-red-700">{comment_insights.by_brand[brand].negative_summary}</p></div>
                </div>
              )}
              <div className="grid grid-cols-2 gap-3 mb-4">
                <div className="bg-[#fafafa] rounded-lg p-3"><p className="text-xs text-[#999] mb-1">正面评论占比</p><p className="text-xl font-bold text-[#111]">{brandComments.sentiment_ratio ?? 0}%</p></div>
                <div className="bg-[#fafafa] rounded-lg p-3"><p className="text-xs text-[#999] mb-1">评论总量</p><p className="text-xl font-bold text-[#111]">{brandComments.total}</p></div>
              </div>
              <div className="grid md:grid-cols-2 gap-4">
                <div>
                  <p className="text-xs font-semibold text-[#555] mb-2">正面原声</p>
                  <VoiceList voices={brandComments.positive_voices || []} variant="positive" />
                </div>
                <div>
                  <p className="text-xs font-semibold text-[#555] mb-2">负面原声</p>
                  <VoiceList voices={brandComments.negative_voices || []} variant="negative" />
                </div>
              </div>
            </div>

            <div className="bg-white rounded-xl border border-[#f0f0f0] p-5">
              <p className="text-xs text-[#999] mb-3 font-semibold uppercase tracking-wider">负面监控</p>
              {note_stats.negative_notes?.length ? (
                <div className="space-y-3">
                  {note_stats.negative_notes
                    .sort((a, b) => new Date(b.published_at).getTime() - new Date(a.published_at).getTime())
                    .map((n) => (
                      <a key={n.id} href={xhsUrl(n.id)} target="_blank" rel="noopener noreferrer" className="block border border-[#fecaca] rounded-xl p-3 bg-[#fef2f2] hover:border-[#ef4444] transition-colors">
                        <p className="text-sm font-medium text-[#111] line-clamp-2 mb-1">{n.title || "无标题"}</p>
                        <div className="flex items-center gap-3 text-xs text-[#999] mb-2"><span>@{n.author_nickname}</span><span>👍 {n.liked_count}</span><span>{n.published_at?.slice(0, 10)}</span></div>
                        <div className="flex flex-wrap gap-1">{n.negative_signals.map((sig, i) => <span key={i} className="text-xs bg-[#ef4444] text-white px-1.5 py-0.5 rounded">{sig}</span>)}</div>
                      </a>
                    ))}
                </div>
              ) : <p className="text-sm text-[#999]">暂无负面笔记</p>}
            </div>
          </div>
        </section>

        <section id="actions">
          <SectionHeader title="增长建议" subtitle="按投放、负面管理、账号运营拆分" />
          <div className="grid gap-4 md:grid-cols-3">
            {recommendationSections.map((section) => (
              <div key={section.key} className="bg-white rounded-xl border border-[#f0f0f0] p-5">
                <p className="text-sm font-semibold text-[#111] mb-4">{section.key}</p>
                <div className="space-y-3">
                  {section.items.length > 0 ? section.items.map((item, i) => (
                    <div key={i} className="border border-[#f0f0f0] rounded-xl p-4">
                      <div className="flex items-center gap-2 mb-2">
                        <p className="text-sm font-medium text-[#111] flex-1">{item.title}</p>
                        <Badge label={item.priority === "high" ? "高优先" : item.priority === "medium" ? "中优先" : "低优先"} variant={item.priority} />
                      </div>
                      <p className="text-xs text-[#666] leading-relaxed mb-2">{item.detail}</p>
                      {item.note_ids?.length ? (
                        <div className="flex flex-wrap gap-1.5">
                          {item.note_ids.slice(0, 3).map((nid) => {
                            const note = notes_index[nid];
                            return note ? <a key={nid} href={xhsUrl(nid)} target="_blank" rel="noopener noreferrer" className="text-[10px] bg-[#f5f5f5] text-[#1a6fa8] px-2 py-0.5 rounded hover:underline">参考笔记: {note.title?.slice(0, 12) || nid.slice(0, 8)}...</a> : null;
                          })}
                        </div>
                      ) : null}
                    </div>
                  )) : <p className="text-xs text-[#aaa]">暂无建议</p>}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section id="appendix">
          <SectionHeader title="附件" subtitle="品牌笔记和行业笔记，按发布时间倒序" />
          {[
            { title: "品牌笔记", notes: note_stats.all_notes || [] },
            { title: "行业笔记", notes: note_stats.industry_notes || [] },
          ].map((group) => (
            <div key={group.title} className="bg-white rounded-xl border border-[#f0f0f0] mb-4">
              <div className="px-5 py-3 border-b border-[#f0f0f0] flex items-center gap-2">
                <span className="font-semibold text-[#111]">{group.title}</span>
                <span className="text-xs text-[#aaa]">{group.notes.length} 篇</span>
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
                    {group.notes
                      .slice()
                      .sort((a, b) => new Date(b.published_at).getTime() - new Date(a.published_at).getTime())
                      .map((note) => (
                        <tr key={note.id} className="hover:bg-[#fafafa]">
                          <td className="border border-[#f0f0f0] px-3 py-2 max-w-[220px]"><a href={xhsUrl(note.id)} target="_blank" rel="noopener noreferrer" className="text-[#1a6fa8] hover:underline line-clamp-2">{note.title || "无标题"}</a></td>
                          <td className="border border-[#f0f0f0] px-3 py-2 text-[#555]">@{note.author_nickname}</td>
                          <td className="border border-[#f0f0f0] px-3 py-2 text-center text-[#555]">{note.author_type === "official" ? "官号" : "达人"}·{note.note_type === "video" ? "视频" : "图文"}</td>
                          <td className="border border-[#f0f0f0] px-3 py-2 text-center text-[#111] font-medium">{note.liked_count}</td>
                          <td className="border border-[#f0f0f0] px-3 py-2 text-center text-[#555]">{note.collected_count}</td>
                          <td className="border border-[#f0f0f0] px-3 py-2 text-center text-[#999]">{note.published_at?.slice(0, 10)}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </section>
      </div>
    </div>
  );
}
