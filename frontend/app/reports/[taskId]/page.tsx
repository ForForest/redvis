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
  keyword_clusters?: {
    positive_themes: { theme: string; keywords: string[]; count: number }[];
    negative_themes: { theme: string; keywords: string[]; count: number }[];
  };
}
interface ReportData {
  brand: string; brand_keywords: string[]; competitor_keywords: string[];
  time_range_days?: number;
  note_stats: {
    total_notes: number; brand_notes_count: number; competitor_notes_count: number;
    matrix: Record<string, Record<string, DimStats>>;
    brand_summary: Record<string, DimStats>;
    kol_list: { author_id: string; author_nickname: string; note_id: string; note_title: string; note_type: string; liked_count: number; collected_count: number; published_at: string; brand: string; }[];
    kol_list_by_brand?: Record<string, { author_id: string; author_nickname: string; note_id: string; note_title: string; note_type: string; liked_count: number; collected_count: number; published_at: string; brand: string; }[]>;
    negative_notes: { id: string; title: string; author_nickname: string; liked_count: number; published_at: string; negative_signals: string[]; brand: string; }[];
    all_notes: NoteCard[];
    benchmarks: { avg_viral_rate: number };
  };
  comment_stats: {
    total_comments: number;
    by_brand: Record<string, BrandCommentStats>;
    keyword_freq: { word: string; weight: number }[];
    high_liked_voices: { content: string; liked_count: number }[];
    competitor_mentions: Record<string, number>;
  };
  note_insights: {
    brand_strengths?: Record<string, string>;
    key_findings: { angle: string; finding: string; impact: string; evidence: string; note_ids: string[] }[];
    recommendations: { priority: string; action: string; rationale: string; note_ids?: string[] }[];
  };
  comment_insights: {
    by_brand: Record<string, { positive_summary: string; negative_summary: string; top_positive_quotes: string[]; top_negative_quotes: string[]; insight: string; }>;
    cross_brand_insight: string;
    attack_angles?: { target: string; weakness: string; counter: string }[];
  };
  summary: { executive_summary: string; competitive_positioning: string; };
  surprise_findings?: { title: string; detail: string; type: "opportunity" | "risk" | "anomaly" }[];
  notes_index: Record<string, NoteCard>;
}

// ── Small Components ────────────────────────────────────────────────────────────
function Badge({ label, variant = "default" }: { label: string; variant?: "default" | "brand" | "competitor" | "official" | "kol" }) {
  const styles: Record<string, string> = {
    default: "bg-[#f0f0f0] text-[#555]",
    brand: "bg-[#e8f4fd] text-[#1a6fa8]",
    competitor: "bg-[#fef3e8] text-[#b85c00]",
    official: "bg-[#e8fdf0] text-[#1a7a3c]",
    kol: "bg-[#f3e8fd] text-[#7a1ab8]",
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

// ── NoteDrawer ──────────────────────────────────────────────────────────────────
function NoteDrawer({ noteIds, notesIndex, onClose }: { noteIds: string[]; notesIndex: Record<string, NoteCard>; onClose: () => void }) {
  const notes = noteIds
    .map(id => notesIndex[id])
    .filter(Boolean)
    .sort((a, b) => (b.liked_count || 0) - (a.liked_count || 0));

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40" onClick={onClose}>
      <div className="bg-white w-full sm:max-w-lg max-h-[80vh] rounded-t-2xl sm:rounded-2xl overflow-hidden flex flex-col" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between px-5 py-4 border-b border-[#f0f0f0]">
          <span className="font-semibold text-[#111]">相关笔记 ({notes.length})</span>
          <button onClick={onClose} className="text-[#999] hover:text-[#333] text-xl">×</button>
        </div>
        <div className="overflow-y-auto flex-1 px-5 py-3 space-y-3">
          {notes.length === 0 && <p className="text-sm text-[#999] py-4 text-center">暂无笔记数据</p>}
          {notes.map(n => (
            <a key={n.id} href={xhsUrl(n.id)} target="_blank" rel="noopener noreferrer"
              className="block border border-[#f0f0f0] rounded-xl p-3 hover:border-[#ddd] transition-colors">
              <p className="text-sm font-medium text-[#111] line-clamp-2 mb-1">{n.title || "无标题"}</p>
              <div className="flex items-center gap-3 text-xs text-[#999]">
                <span>@{n.author_nickname}</span>
                <span>👍 {n.liked_count}</span>
                <span>⭐ {n.collected_count}</span>
                <span>{n.note_type === "video" ? "视频" : "图文"}</span>
              </div>
            </a>
          ))}
        </div>
      </div>
    </div>
  );
}

// ── MatrixCell ──────────────────────────────────────────────────────────────────
function MatrixCell({ stats, notesIndex, highlight }: { stats: DimStats | undefined; notesIndex: Record<string, NoteCard>; highlight?: boolean }) {
  const [open, setOpen] = useState(false);
  if (!stats || stats.count === 0) {
    return <td className="border border-[#f0f0f0] px-3 py-2 text-center text-[#ccc] text-xs">—</td>;
  }
  const rate = stats.viral_rate ?? 0;
  const rateColor = rate >= 30 ? "text-[#16a34a] font-bold" : rate >= 15 ? "text-[#ca8a04]" : "text-[#999]";
  const bgTint = rate >= 30 ? "bg-[#f0fdf4]" : rate >= 15 ? "bg-[#fefce8]" : "";
  return (
    <>
      <td
        className={`border border-[#f0f0f0] px-3 py-2 text-center cursor-pointer hover:bg-[#f5f5f5] transition-colors ${highlight ? "bg-[#ecfdf5]" : bgTint}`}
        onClick={() => setOpen(true)}
      >
        <div className="text-sm font-semibold text-[#111]">{stats.count}</div>
        <div className={`text-xs ${rateColor}`}>{rate.toFixed(0)}%爆</div>
        {stats.top_keywords?.length > 0 && (
          <div className="mt-1 flex flex-col gap-0.5 text-left">
            {stats.top_keywords.map((kw, i) => (
              <div key={i} className="text-xs text-[#555] bg-[#f5f5f5] rounded px-1.5 py-0.5 leading-snug">{kw}</div>
            ))}
          </div>
        )}
      </td>
      {open && <NoteDrawer noteIds={stats.note_ids || []} notesIndex={notesIndex} onClose={() => setOpen(false)} />}
    </>
  );
}

// ── ShareButton ─────────────────────────────────────────────────────────────────
function ShareButton({ taskId }: { taskId: string }) {
  const [copied, setCopied] = useState(false);
  const handleShare = async () => {
    try {
      const res = await fetch(`/api/reports/${taskId}/share`, { method: "POST" });
      const data = await res.json();
      if (data.share_url) {
        await navigator.clipboard.writeText(data.share_url);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      }
    } catch {
      const url = window.location.href;
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };
  return (
    <button onClick={handleShare} className="text-xs text-[#999] hover:text-[#333] border border-[#eee] rounded-lg px-3 py-1.5 transition-colors">
      {copied ? "已复制链接 ✓" : "分享报告"}
    </button>
  );
}

// ── Main Page ───────────────────────────────────────────────────────────────────
const TABS = [
  { id: "summary", label: "核心结论" },
  { id: "competitor", label: "竞品内容" },
  { id: "brand", label: "品牌自身" },
  { id: "comments", label: "评论分析" },
  { id: "negative", label: "负面监控" },
  { id: "kol", label: "达人名单" },
  { id: "actions", label: "行动建议" },
  { id: "appendix", label: "附件" },
];

export default function ReportPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = use(params);
  const [report, setReport] = useState<ReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    fetch(`/api/reports/${taskId}`)
      .then(r => r.json())
      .then(d => {
        if (d.error) setError(d.error);
        else setReport(d.content ?? d);
      })
      .catch(() => setError("加载失败"))
      .finally(() => setLoading(false));
  }, [taskId]);

  if (loading) return (
    <div className="min-h-screen flex items-center justify-center bg-[#fafafa]">
      <div className="text-center">
        <div className="w-8 h-8 border-2 border-[#111] border-t-transparent rounded-full animate-spin mx-auto mb-3" />
        <p className="text-sm text-[#999]">加载报告中…</p>
      </div>
    </div>
  );

  if (error || !report) return (
    <div className="min-h-screen flex items-center justify-center bg-[#fafafa]">
      <p className="text-sm text-[#999]">{error || "报告不存在"}</p>
    </div>
  );

  const c = report;
  const ns = c.note_stats;
  const cs = c.comment_stats;
  const ni = c.note_insights;
  const ci = c.comment_insights;
  const notesIndex = c.notes_index || {};
  const allBrands = [c.brand, ...(c.competitor_keywords || [])];
  const timeRange = c.time_range_days ?? 30;

  // Matrix dimensions
  const dimLabels: Record<string, string> = {
    "official_image": "官号·图文",
    "official_video": "官号·视频",
    "ugc_image": "达人·图文",
    "ugc_video": "达人·视频",
  };
  const dimKeys = Object.keys(dimLabels);

  return (
    <div className="min-h-screen bg-[#fafafa]">
      {/* Header */}
      <div className="bg-white border-b border-[#f0f0f0] sticky top-0 z-40">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-3 flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2">
              <span className="font-bold text-[#111] text-lg">{c.brand}</span>
              <span className="text-xs text-[#999] bg-[#f5f5f5] px-2 py-0.5 rounded-full">小红书竞品分析</span>
            </div>
            <p className="text-xs text-[#bbb] mt-0.5">
              品牌 {ns.brand_notes_count ?? 0} · 竞品 {ns.competitor_notes_count ?? 0} · 近{timeRange}天 · {ns.total_notes ?? 0} 篇笔记
            </p>
          </div>
          <ShareButton taskId={taskId} />
        </div>
        {/* Anchor Nav */}
        <div className="max-w-5xl mx-auto px-4 sm:px-6 overflow-x-auto">
          <div className="flex gap-0 min-w-max">
            {TABS.map(t => (
              <a
                key={t.id}
                href={`#${t.id}`}
                className="px-4 py-2.5 text-sm font-medium border-b-2 border-transparent text-[#999] hover:text-[#555] transition-colors whitespace-nowrap"
              >
                {t.label}
              </a>
            ))}
          </div>
        </div>
      </div>

      <div className="max-w-5xl mx-auto px-4 sm:px-6 py-6 space-y-6">

        {/* ── 核心结论 ── */}
        <div id="summary" className="space-y-5 scroll-mt-24">
            {/* Stat summary row */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { label: "笔记总数", value: ns.total_notes ?? 0, unit: "篇", color: "text-[#111]" },
                { label: "评论总数", value: cs.total_comments ?? 0, unit: "条", color: "text-[#111]" },
                { label: "品牌笔记", value: ns.brand_notes_count ?? 0, unit: "篇", color: "text-[#1a6fa8]" },
                { label: "平均爆款率", value: `${ns.benchmarks?.avg_viral_rate?.toFixed(1) ?? 0}%`, unit: "", color: (ns.benchmarks?.avg_viral_rate ?? 0) >= 20 ? "text-[#16a34a]" : "text-[#ca8a04]" },
              ].map((s, i) => (
                <div key={i} className="bg-white rounded-xl border border-[#f0f0f0] px-4 py-3 text-center">
                  <div className={`text-2xl font-bold ${s.color}`}>{s.value}{s.unit && <span className="text-xs font-normal text-[#999] ml-0.5">{s.unit}</span>}</div>
                  <div className="text-xs text-[#999] mt-0.5">{s.label}</div>
                </div>
              ))}
            </div>

            {/* Executive Summary */}
            <div className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
              <SectionHeader title="这场竞争，你现在处于什么位置" />
              <p className="text-sm text-[#444] leading-relaxed whitespace-pre-line">{c.summary?.executive_summary || "—"}</p>
            </div>

            {/* Competitive Positioning */}
            {c.summary?.competitive_positioning && (
              <div className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
                <SectionHeader title="和对手比，你的差距在哪" />
                <p className="text-sm text-[#444] leading-relaxed whitespace-pre-line">{c.summary.competitive_positioning}</p>
              </div>
            )}

            {/* Key Findings */}
            {ni?.key_findings?.length > 0 && (
              <div className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
                <SectionHeader title="我们发现了这几件事" />
                <div className="space-y-4">
                  {ni.key_findings.slice(0, 2).map((f, i) => {
                    const impactBorder = f.impact === "high" ? "border-[#ef4444]" : f.impact === "medium" ? "border-[#f59e0b]" : "border-[#d1d5db]";
                    const impactBg = f.impact === "high" ? "bg-[#fef2f2]" : f.impact === "medium" ? "bg-[#fffbeb]" : "bg-[#fafafa]";
                    const angleLabels: Record<string, string> = {
                      own_roi: "投放效率", competitor_layout: "竞品动向",
                      effect_comparison: "对比数据", copy_target: "可参考对象",
                    };
                    return (
                      <div key={i} className={`border-l-4 ${impactBorder} ${impactBg} pl-4 pr-3 py-3 rounded-r-xl`}>
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-xs font-bold text-[#555] bg-white px-2 py-0.5 rounded border border-[#e5e5e5]">{angleLabels[f.angle] || f.angle}</span>
                          {f.impact === "high" && <span className="text-xs text-[#ef4444] font-bold">高优先</span>}
                        </div>
                        <p className="text-sm font-semibold text-[#111] mb-1">{f.finding}</p>
                        <p className="text-xs text-[#777]">{f.evidence}</p>
                        {f.note_ids?.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-1">
                            {f.note_ids.slice(0, 3).map(id => (
                              <a key={id} href={xhsUrl(id)} target="_blank" rel="noopener noreferrer"
                                className="text-xs text-[#1a6fa8] hover:underline">
                                查看笔记 →
                              </a>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Surprise Findings */}
            {(c.surprise_findings?.length ?? 0) > 0 && (
              <div className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
                <SectionHeader title="有几个信号值得特别注意" />
                <div className="space-y-3">
                  {c.surprise_findings!.map((sf, i) => {
                    const typeStyle = sf.type === "opportunity" ? "bg-[#f0fdf4] border-[#86efac]" :
                      sf.type === "risk" ? "bg-[#fef2f2] border-[#fca5a5]" : "bg-[#fefce8] border-[#fde047]";
                    const typeLabel = sf.type === "opportunity" ? "机会" : sf.type === "risk" ? "风险" : "异常";
                    return (
                      <div key={i} className={`border rounded-xl p-4 ${typeStyle}`}>
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-xs font-bold">{typeLabel}</span>
                          <span className="text-sm font-semibold text-[#111]">{sf.title}</span>
                        </div>
                        <p className="text-xs text-[#555]">{sf.detail}</p>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

        {/* ── 竞品内容 ── */}
        <div id="competitor" className="space-y-5 scroll-mt-24">
            {/* 检索范围 */}
            <div className="bg-[#f9f9f9] rounded-xl px-4 py-3 flex flex-wrap gap-x-6 gap-y-1 text-xs text-[#777]">
              <span>时间范围：近 {timeRange} 天</span>
              <span>品牌词：{c.brand_keywords?.join("、") || "—"}</span>
              <span>竞品词：{c.competitor_keywords?.join("、") || "—"}</span>
              <span>共 {ns.total_notes ?? 0} 篇 · 品牌 {ns.brand_notes_count ?? 0} · 竞品 {ns.competitor_notes_count ?? 0}</span>
            </div>

            <div className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
              <SectionHeader title="内容矩阵分析" subtitle="各品牌在不同内容形式上的表现，点击格子可查看具体笔记" />
              <div className="overflow-x-auto">
                <table className="w-full text-sm border-collapse min-w-[500px]">
                  <thead>
                    <tr className="bg-[#f9f9f9]">
                      <th className="border border-[#f0f0f0] px-3 py-2 text-left text-xs text-[#999] font-medium">品牌</th>
                      {dimKeys.map(dk => (
                        <th key={dk} className="border border-[#f0f0f0] px-3 py-2 text-center text-xs text-[#999] font-medium">{dimLabels[dk]}</th>
                      ))}
                      <th className="border border-[#f0f0f0] px-3 py-2 text-center text-xs text-[#999] font-medium">汇总</th>
                    </tr>
                  </thead>
                  <tbody>
                    {allBrands.map(brand => {
                      const brandMatrix = ns.matrix?.[brand] || {};
                      const summary = ns.brand_summary?.[brand];
                      let bestDimKey = "";
                      let bestRate = -1;
                      dimKeys.forEach(dk => {
                        const s = brandMatrix[dk];
                        if (s && s.count > 0 && s.viral_rate > bestRate) {
                          bestRate = s.viral_rate;
                          bestDimKey = dk;
                        }
                      });
                      return (
                        <tr key={brand}>
                          <td className="border border-[#f0f0f0] px-3 py-2">
                            <div className="font-medium text-[#111] text-sm">{brand}</div>
                            {brand === c.brand ? (
                              <Badge label="本品" variant="brand" />
                            ) : (
                              <Badge label="竞品" variant="competitor" />
                            )}
                          </td>
                          {dimKeys.map(dk => (
                            <MatrixCell
                              key={dk}
                              stats={brandMatrix[dk]}
                              notesIndex={notesIndex}
                              highlight={dk === bestDimKey}
                            />
                          ))}
                          <td className="border border-[#f0f0f0] px-3 py-2 text-center bg-[#fafafa]">
                            {summary ? (
                              <>
                                <div className="text-sm font-semibold text-[#111]">{summary.count}</div>
                                <div className={`text-xs ${summary.viral_rate >= 30 ? "text-[#16a34a] font-bold" : summary.viral_rate >= 15 ? "text-[#ca8a04]" : "text-[#999]"}`}>
                                  {summary.viral_rate?.toFixed(0)}%爆
                                </div>
                                {bestDimKey && (
                                  <div className="text-xs text-[#16a34a] mt-0.5">优势: {dimLabels[bestDimKey]}</div>
                                )}
                              </>
                            ) : <span className="text-[#ccc]">—</span>}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {/* 各品牌核心优势 */}
              {ni?.brand_strengths && Object.keys(ni.brand_strengths).length > 0 && (
                <div className="mt-5 pt-4 border-t border-[#f0f0f0]">
                  <p className="text-xs font-semibold text-[#555] mb-3">各品牌核心优势</p>
                  <div className="space-y-2">
                    {allBrands.map(brand => {
                      const strength = ni.brand_strengths?.[brand];
                      if (!strength) return null;
                      return (
                        <div key={brand} className="flex items-start gap-2 text-xs">
                          <Badge label={brand === c.brand ? "本品" : "竞品"} variant={brand === c.brand ? "brand" : "competitor"} />
                          <span className="font-medium text-[#111] shrink-0">{brand}：</span>
                          <span className="text-[#555]">{strength}</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          </div>

        {/* ── 品牌自身 ── */}
        <div id="brand" className="space-y-5 scroll-mt-24">
            <div className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
              <h2 className="text-base font-bold text-[#111] mb-4">{c.brand} 内容表现</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-sm border-collapse min-w-[400px]">
                  <thead>
                    <tr className="bg-[#f9f9f9]">
                      <th className="border border-[#f0f0f0] px-3 py-2 text-left text-xs text-[#999] font-medium">维度</th>
                      {dimKeys.map(dk => (
                        <th key={dk} className="border border-[#f0f0f0] px-3 py-2 text-center text-xs text-[#999] font-medium">{dimLabels[dk]}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td className="border border-[#f0f0f0] px-3 py-2 text-sm font-medium text-[#111]">{c.brand}</td>
                      {dimKeys.map(dk => {
                        const stats = ns.matrix?.[c.brand]?.[dk];
                        return <MatrixCell key={dk} stats={stats} notesIndex={notesIndex} />;
                      })}
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>

        {/* ── 评论分析 ── */}
        <div id="comments" className="space-y-5 scroll-mt-24">
            {allBrands.map(brand => {
              const bcs = cs.by_brand?.[brand];
              const bci = ci.by_brand?.[brand];
              if (!bcs) return null;
              return (
                <div key={brand} className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
                  <div className="flex items-center gap-2 mb-4">
                    <h2 className="text-base font-bold text-[#111]">{brand}</h2>
                    <Badge label={brand === c.brand ? "本品" : "竞品"} variant={brand === c.brand ? "brand" : "competitor"} />
                    <span className="text-xs text-[#999]">共 {bcs.total} 条评论</span>
                  </div>

                  {/* 语义聚类（优先）/ 高频词（fallback） */}
                  {bcs.keyword_clusters ? (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
                      {bcs.keyword_clusters.positive_themes?.length > 0 && (
                        <div>
                          <p className="text-xs font-semibold text-[#16a34a] mb-2">用户在夸什么</p>
                          <div className="space-y-2">
                            {bcs.keyword_clusters.positive_themes.map((t, i) => (
                              <div key={i} className="bg-[#f0fdf4] border border-[#bbf7d0] rounded-lg px-3 py-2">
                                <div className="flex items-center justify-between mb-1">
                                  <span className="text-xs font-bold text-[#16a34a]">{t.theme}</span>
                                  <span className="text-xs text-[#86efac]">~{t.count}条</span>
                                </div>
                                <div className="flex flex-wrap gap-1">
                                  {t.keywords.map((kw, j) => (
                                    <span key={j} className="text-xs text-[#16a34a] bg-white px-1.5 py-0.5 rounded border border-[#bbf7d0]">{kw}</span>
                                  ))}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                      {bcs.keyword_clusters.negative_themes?.length > 0 && (
                        <div>
                          <p className="text-xs font-semibold text-[#ef4444] mb-2">用户在抱怨什么</p>
                          <div className="space-y-2">
                            {bcs.keyword_clusters.negative_themes.map((t, i) => (
                              <div key={i} className="bg-[#fef2f2] border border-[#fecaca] rounded-lg px-3 py-2">
                                <div className="flex items-center justify-between mb-1">
                                  <span className="text-xs font-bold text-[#ef4444]">{t.theme}</span>
                                  <span className="text-xs text-[#fca5a5]">~{t.count}条</span>
                                </div>
                                <div className="flex flex-wrap gap-1">
                                  {t.keywords.map((kw, j) => (
                                    <span key={j} className="text-xs text-[#ef4444] bg-white px-1.5 py-0.5 rounded border border-[#fecaca]">{kw}</span>
                                  ))}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
                      {bcs.positive_keyword_freq?.length > 0 && (
                        <div>
                          <p className="text-xs font-semibold text-[#16a34a] mb-2">用户在夸什么</p>
                          <div className="flex flex-wrap gap-1.5">
                            {bcs.positive_keyword_freq.slice(0, 12).map((kw, i) => (
                              <span key={i} className="text-xs bg-[#f0fdf4] text-[#16a34a] px-2 py-0.5 rounded-full border border-[#bbf7d0]">
                                {kw.word}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                      {bcs.negative_keyword_freq?.length > 0 && (
                        <div>
                          <p className="text-xs font-semibold text-[#ef4444] mb-2">用户在抱怨什么</p>
                          <div className="flex flex-wrap gap-1.5">
                            {bcs.negative_keyword_freq.slice(0, 12).map((kw, i) => (
                              <span key={i} className="text-xs bg-[#fef2f2] text-[#ef4444] px-2 py-0.5 rounded-full border border-[#fecaca]">
                                {kw.word}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Voices */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
                    {bcs.positive_voices?.length > 0 && (
                      <div>
                        <p className="text-xs font-semibold text-[#16a34a] mb-2">用户原声（好评）</p>
                        <VoiceList voices={bcs.positive_voices} variant="positive" />
                      </div>
                    )}
                    {bcs.negative_voices?.length > 0 && (
                      <div>
                        <p className="text-xs font-semibold text-[#ef4444] mb-2">用户原声（差评）</p>
                        <VoiceList voices={bcs.negative_voices} variant="negative" />
                      </div>
                    )}
                  </div>
                  {/* Competitor mentions */}
                  {bcs.competitor_mentions && Object.keys(bcs.competitor_mentions).length > 0 && (
                    <div className="mb-4">
                      <p className="text-xs font-semibold text-[#555] mb-2">评论中提及竞品</p>
                      <div className="flex flex-wrap gap-2">
                        {Object.entries(bcs.competitor_mentions).map(([name, cnt]) => (
                          <span key={name} className="text-xs bg-[#fef3e8] text-[#b85c00] px-2 py-0.5 rounded-full border border-[#fed7aa]">
                            {name} ×{cnt}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {/* AI insight */}
                  {bci?.insight && (
                    <div className="bg-[#f9f9f9] rounded-xl p-3">
                      <p className="text-xs text-[#555] leading-relaxed">{bci.insight}</p>
                    </div>
                  )}
                </div>
              );
            })}
            {/* Cross-brand insight */}
            {ci.cross_brand_insight && (
              <div className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
                <h2 className="text-base font-bold text-[#111] mb-3">竞品评论区在说什么</h2>
                <p className="text-sm text-[#444] leading-relaxed whitespace-pre-line">{ci.cross_brand_insight}</p>
              </div>
            )}
            {/* Attack angles */}
            {ci.attack_angles && ci.attack_angles.length > 0 && (
              <div className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
                <h2 className="text-base font-bold text-[#111] mb-4">对手的弱点在哪，你怎么打</h2>
                <div className="space-y-3">
                  {ci.attack_angles.slice(0, 1).map((a, i) => (
                    <div key={i} className="border border-[#f0f0f0] rounded-xl p-4">
                      <div className="flex items-center gap-2 mb-2">
                        <span className="text-xs font-bold text-[#b85c00] bg-[#fef3e8] px-2 py-0.5 rounded">攻击点</span>
                        <span className="text-sm font-semibold text-[#111]">{a.target}</span>
                      </div>
                      <p className="text-xs text-[#ef4444] mb-2">他们的问题：{a.weakness}</p>
                      <p className="text-xs text-[#16a34a]">你可以这样打：{a.counter}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

        {/* ── 负面监控 ── */}
        <div id="negative" className="space-y-5 scroll-mt-24">
            {allBrands.map(brand => {
              const brandNeg = (ns.negative_notes || []).filter(n => n.brand === brand);
              return (
                <div key={brand} className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
                  <div className="flex items-center gap-2 mb-4">
                    <h2 className="text-base font-bold text-[#111]">{brand}</h2>
                    <Badge label={brand === c.brand ? "本品" : "竞品"} variant={brand === c.brand ? "brand" : "competitor"} />
                    <span className="text-xs text-[#ef4444]">{brandNeg.length} 篇负面</span>
                  </div>
                  {brandNeg.length === 0 ? (
                    <p className="text-sm text-[#999]">暂无负面笔记</p>
                  ) : (
                    <div className="space-y-3">
                      {brandNeg
                        .sort((a, b) => new Date(b.published_at).getTime() - new Date(a.published_at).getTime())
                        .map(n => (
                          <a key={n.id} href={xhsUrl(n.id)} target="_blank" rel="noopener noreferrer"
                            className="block border border-[#fecaca] rounded-xl p-3 hover:border-[#ef4444] transition-colors bg-[#fef2f2]">
                            <p className="text-sm font-medium text-[#111] line-clamp-2 mb-1">{n.title || "无标题"}</p>
                            <div className="flex items-center gap-3 text-xs text-[#999] mb-2">
                              <span>@{n.author_nickname}</span>
                              <span>👍 {n.liked_count}</span>
                              <span>{n.published_at?.slice(0, 10)}</span>
                            </div>
                            {n.negative_signals?.length > 0 && (
                              <div className="flex flex-wrap gap-1">
                                {n.negative_signals.map((sig, i) => (
                                  <span key={i} className="text-xs bg-[#ef4444] text-white px-1.5 py-0.5 rounded">{sig}</span>
                                ))}
                              </div>
                            )}
                          </a>
                        ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

        {/* ── 达人名单 ── */}
        <div id="kol" className="space-y-5 scroll-mt-24">
            {allBrands.map(brand => {
              const brandKolsFull = (ns.kol_list_by_brand?.[brand] ?? [])
                .sort((a, b) => (b.liked_count || 0) - (a.liked_count || 0))
                .slice(0, 10);
              return (
                <div key={brand} className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
                  <div className="flex items-center gap-2 mb-4">
                    <h2 className="text-base font-bold text-[#111]">{brand}</h2>
                    <Badge label={brand === c.brand ? "本品" : "竞品"} variant={brand === c.brand ? "brand" : "competitor"} />
                    <span className="text-xs text-[#999]">达人 Top {brandKolsFull.length}</span>
                  </div>
                  {brandKolsFull.length === 0 ? (
                    <p className="text-sm text-[#999]">暂无达人数据</p>
                  ) : (
                    <div className="space-y-2">
                      {brandKolsFull.map((k, i) => {
                          const isViral = k.note_type === "video"
                            ? k.liked_count >= 100
                            : k.liked_count >= 20;
                          return (
                            <a key={k.note_id} href={xhsUrl(k.note_id)} target="_blank" rel="noopener noreferrer"
                              className="flex items-center gap-3 border border-[#f0f0f0] rounded-xl p-3 hover:border-[#ddd] transition-colors">
                              <span className={`text-sm font-bold w-5 text-center shrink-0 ${i < 3 ? "text-[#111]" : "text-[#ccc]"}`}>{i + 1}</span>
                              <div className="flex-1 min-w-0">
                                <div className="flex items-center gap-1.5 mb-0.5">
                                  <p className="text-sm font-medium text-[#111] truncate">@{k.author_nickname}</p>
                                  {isViral && <span className="text-xs bg-[#fef3e8] text-[#b85c00] px-1.5 py-0.5 rounded shrink-0">爆款</span>}
                                </div>
                                <p className="text-xs text-[#999] truncate">{k.note_title || "无标题"}</p>
                              </div>
                              <div className="text-right shrink-0 space-y-0.5">
                                <div className="text-sm font-semibold text-[#111]">👍 {k.liked_count}</div>
                                <div className="text-xs text-[#999]">⭐ {k.collected_count}</div>
                                <div className="text-xs text-[#bbb]">{k.note_type === "video" ? "视频" : "图文"}</div>
                              </div>
                            </a>
                          );
                        })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

        {/* ── 行动建议 ── */}
        <div id="actions" className="space-y-5 scroll-mt-24">
            <div className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
              <h2 className="text-base font-bold text-[#111] mb-4">接下来你可以做什么</h2>
              {!ni?.recommendations?.length ? (
                <p className="text-sm text-[#999]">暂无建议</p>
              ) : (
                <>
                  <div className="space-y-4">
                    {ni.recommendations.map((r, i) => {
                      const priorityStyle = r.priority === "high"
                        ? "border-[#ef4444] bg-[#fef2f2]"
                        : r.priority === "medium"
                        ? "border-[#f59e0b] bg-[#fffbeb]"
                        : "border-[#f0f0f0] bg-white";
                      const priorityLabel = r.priority === "high" ? "高优" : r.priority === "medium" ? "中优" : "低优";
                      const priorityColor = r.priority === "high" ? "text-[#ef4444]" : r.priority === "medium" ? "text-[#f59e0b]" : "text-[#999]";
                      return (
                        <div key={i} className={`border rounded-xl p-4 ${priorityStyle}`}>
                          <div className="flex items-center gap-2 mb-2">
                            <span className={`text-xs font-bold ${priorityColor}`}>{priorityLabel}</span>
                            <p className="text-sm font-semibold text-[#111]">{r.action}</p>
                          </div>
                          <p className="text-xs text-[#555] mb-2">{r.rationale}</p>
                          {r.note_ids && r.note_ids.length > 0 && (
                            <div className="flex flex-wrap gap-1">
                              {r.note_ids.slice(0, 3).map(id => (
                                <a key={id} href={xhsUrl(id)} target="_blank" rel="noopener noreferrer"
                                  className="text-xs text-[#1a6fa8] hover:underline">
                                  查看笔记 →
                                </a>
                              ))}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </>
              )}
            </div>
          </div>

        {/* ── 附件 ── */}
        <div id="appendix" className="space-y-5 scroll-mt-24">
            {allBrands.map(brand => {
              const brandNotes = (ns.all_notes || [])
                .filter(n => n.brand === brand)
                .sort((a, b) => new Date(b.published_at).getTime() - new Date(a.published_at).getTime());
              return (
                <div key={brand} className="bg-white rounded-2xl p-6 border border-[#f0f0f0]">
                  <div className="flex items-center gap-2 mb-4">
                    <h2 className="text-base font-bold text-[#111]">{brand}</h2>
                    <Badge label={brand === c.brand ? "本品" : "竞品"} variant={brand === c.brand ? "brand" : "competitor"} />
                    <span className="text-xs text-[#999]">{brandNotes.length} 篇</span>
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
          </div>

      </div>
    </div>
  );
}
