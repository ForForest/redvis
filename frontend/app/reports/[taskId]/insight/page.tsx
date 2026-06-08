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
  note_type: string;
  liked_count: number;
  collected_count: number;
  comment_count: number;
  share_count: number;
  published_at: string;
}

interface OpportunityItem {
  title: string;
  evidence_data: string;
  evidence_text: string;
  action: string;
  note_ids: string[];
}

interface RecommendationItem {
  title: string;
  detail: string;
  priority: "high" | "medium" | "low";
  evidence?: string;
  note_ids?: string[];
}

interface InsightReportData {
  brand: string;
  brand_keywords: string[];
  industry_keywords?: string[];
  time_range_days?: number;
  task_type: string;
  note_stats: {
    total_notes: number;
    brand_summary?: Record<string, { count: number; viral_count: number; viral_rate: number }>;
    negative_notes: { id: string; title: string; author_nickname: string; liked_count: number; published_at: string; negative_signals: string[] }[];
    all_notes: NoteCard[];
    industry_notes?: NoteCard[];
  };
  comment_stats: {
    total_comments: number;
    by_brand: Record<string, {
      total: number;
      positive_voices: { content: string; liked_count: number }[];
      negative_voices: { content: string; liked_count: number }[];
      sentiment_ratio?: number;
      keyword_clusters?: {
        positive_themes: { theme: string; keywords: string[]; count: number }[];
        negative_themes: { theme: string; keywords: string[]; count: number }[];
      };
    }>;
  };
  hook?: { headline: string; subtext: string };
  industry_deep?: {
    viral_notes: { note_id: string; title: string; author_nickname: string; liked_count: number; note_type: string; why_viral: string }[];
    hot_kols: { author_id: string; author_nickname: string; total_liked: number; note_count: number; top_note_id: string; style_summary: string }[];
    hot_topics: { topic: string; count: number; viral_rate: number; max_liked: number; trend_signal?: string }[];
    core_demands: string[];
    industry_summary: string;
  };
  brand_overview?: { brand_presence: string; sentiment_summary: string; attention_signal: string };
  opportunities?: { items: OpportunityItem[]; total_count: number };
  insight_recommendations?: { 投放建议: RecommendationItem[]; 负面管理建议: RecommendationItem[]; 账号运营建议: RecommendationItem[] };
  comment_insights?: { by_brand: Record<string, { positive_summary: string; negative_summary: string }> };
  summary: { executive_summary: string };
  notes_index: Record<string, NoteCard>;
}

const NAVS = [
  { id: "hook", label: "发现" },
  { id: "industry", label: "行业" },
  { id: "brand", label: "品牌" },
  { id: "opportunities", label: "机会" },
  { id: "actions", label: "行动" },
  { id: "appendix", label: "附件" },
];

function Term({ text, explain }: { text: string; explain: string }) {
  return <span>{text}<span className="text-xs text-[#bbb] ml-0.5">（{explain}）</span></span>;
}

function SectionTitle({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <div className="mb-8">
      <h2 className="text-2xl font-bold text-[#111] mb-2">{title}</h2>
      {subtitle && <p className="text-[#888] text-sm">{subtitle}</p>}
    </div>
  );
}

function VoiceCard({ content, liked_count, variant }: { content: string; liked_count: number; variant: "positive" | "negative" }) {
  return (
    <div className={`rounded-xl px-5 py-4 ${variant === "positive" ? "bg-[#f0fdf4] border border-[#bbf7d0]" : "bg-[#fef2f2] border border-[#fecaca]"}`}>
      <p className="text-[#333] leading-relaxed mb-2">"{content}"</p>
      <p className="text-xs text-[#aaa]">👍 {liked_count}</p>
    </div>
  );
}

export default function InsightReportPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = use(params);
  const [report, setReport] = useState<InsightReportData | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`/api/reports/${taskId}`)
      .then((r) => r.json())
      .then((d) => setReport(d.content ?? d))
      .catch(() => setError("报告加载失败"));
  }, [taskId]);

  if (error) return <div className="min-h-screen flex items-center justify-center text-red-500">{error}</div>;
  if (!report) return <div className="min-h-screen flex items-center justify-center text-[#999] text-sm">加载中...</div>;

  const { brand, brand_keywords = [], industry_keywords = [], note_stats, comment_stats,
    hook, industry_deep, brand_overview, opportunities, insight_recommendations,
    comment_insights, summary, notes_index } = report;

  const brandComments = comment_stats.by_brand?.[brand] || { total: 0, positive_voices: [], negative_voices: [], sentiment_ratio: 0 };
  const brandCI = comment_insights?.by_brand?.[brand];
  const brandSummary = note_stats.brand_summary?.[brand] || { count: 0, viral_count: 0, viral_rate: 0 };
  const totalNotes = (note_stats.total_notes || 0) + (note_stats.industry_notes?.length || 0);
  const freeOpportunities = opportunities?.items || [];

  // 过滤无关笔记：标题或描述必须包含至少一个关键词（大小写不敏感）
  const relevantKeywords = [...brand_keywords, ...industry_keywords].map(k => k.toLowerCase());
  function isRelevantNote(title: string) {
    if (!relevantKeywords.length) return true;
    const t = (title || "").toLowerCase();
    return relevantKeywords.some(k => t.includes(k));
  }
  const allNotes = [
    ...(note_stats.all_notes || []),
    ...(note_stats.industry_notes || []).filter(n => !(note_stats.all_notes || []).find(b => b.id === n.id)),
  ].sort((a, b) => new Date(b.published_at).getTime() - new Date(a.published_at).getTime());

  const sentimentRatio = brandComments.sentiment_ratio ?? 0;
  const sentimentColor = sentimentRatio >= 80 ? "text-emerald-600" : sentimentRatio >= 60 ? "text-amber-600" : "text-red-500";
  const sentimentLabel = sentimentRatio >= 80 ? "口碑很健康" : sentimentRatio >= 60 ? "口碑基本正常，有风险信号" : "需要立刻关注负面";

  const FREE_RECS_LIMIT = Infinity;

  return (
    <div className="min-h-screen bg-[#fafafa]">
      {/* Header */}
      <header className="bg-white border-b border-[#f0f0f0] sticky top-0 z-20">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Link href="/" className="text-base font-bold tracking-tight text-[#111]">Redvis</Link>
            <span className="text-xs text-[#999] border border-[#ddd] rounded-md px-1.5 py-0.5">品牌洞察</span>
            <span className="text-sm text-[#555] font-medium">{brand}</span>
          </div>
          <div className="text-xs text-[#999] hidden sm:block">{note_stats.total_notes} 篇笔记 · {comment_stats.total_comments} 条评论</div>
        </div>
        <div className="max-w-3xl mx-auto px-4 sm:px-6 overflow-x-auto">
          <div className="flex gap-6 text-sm text-[#888] py-3 whitespace-nowrap">
            {NAVS.map((nav) => (
              <a key={nav.id} href={`#${nav.id}`} className="hover:text-[#111] transition-colors">{nav.label}</a>
            ))}
          </div>
        </div>
      </header>

      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-12 space-y-20">

        {/* ── 第一屏：钩子 ── */}
        <section id="hook">
          {hook?.headline ? (
            <div className="bg-white rounded-2xl border border-[#f0f0f0] px-8 py-12 text-center">
              <p className="text-sm text-[#aaa] mb-6">我们分析了 <span className="font-semibold text-[#555]">{totalNotes}</span> 篇小红书内容，发现了一件有意思的事——</p>
              <p className="text-xl sm:text-2xl font-bold text-[#111] leading-snug mb-5">
                {hook.headline}
              </p>
              <p className="text-sm text-[#666] leading-relaxed max-w-lg mx-auto">{hook.subtext}</p>
              <p className="text-xs text-[#bbb] mt-8">继续往下看 ↓</p>
            </div>
          ) : (
            <div className="bg-white rounded-2xl border border-[#f0f0f0] px-8 py-12">
              <p className="text-sm text-[#aaa] mb-4">执行摘要</p>
              <p className="text-[#333] leading-relaxed whitespace-pre-line">{summary.executive_summary}</p>
            </div>
          )}
        </section>

        {/* ── 第二屏：行业在发生什么 ── */}
        <section id="industry">
          <SectionTitle
            title="行业在发生什么"
            subtitle="先看看你所在的赛道里，什么内容最火、用户在关心什么"
          />

          {/* 行业概述 */}
          {industry_deep?.industry_summary && (
            <div className="bg-white rounded-2xl border border-[#f0f0f0] px-6 py-5 mb-10">
              <p className="text-sm text-[#555] leading-relaxed">{industry_deep.industry_summary}</p>
            </div>
          )}

          {/* 热门话题矩阵 */}
          {industry_deep?.hot_topics?.length ? (
            <div className="mb-12">
              <h3 className="text-base font-semibold text-[#111] mb-1">大家在聊什么话题</h3>
              <p className="text-xs text-[#aaa] mb-4">
                <Term text="爆款率" explain="这个话题里，有多少比例的内容点赞和收藏都很高" /> · 越高说明越值得发
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {industry_deep.hot_topics.map((topic, i) => {
                  const vr = topic.viral_rate ?? 0;
                  const bg = vr >= 30 ? "bg-emerald-50 border-emerald-200" : vr >= 15 ? "bg-amber-50 border-amber-200" : "bg-white border-[#f0f0f0]";
                  const vrColor = vr >= 30 ? "text-emerald-600" : vr >= 15 ? "text-amber-600" : "text-[#999]";
                  return (
                    <div key={topic.topic || i} className={`rounded-xl border px-4 py-3.5 ${bg}`}>
                      <p className="text-sm font-semibold text-[#111] mb-1 line-clamp-1">{topic.topic}</p>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs text-[#999]">{topic.count} 篇</span>
                        <span className={`text-xs font-bold ${vrColor}`}>爆{vr}%</span>
                      </div>
                      {topic.max_liked > 0 && (
                        <p className="text-xs text-[#bbb] mt-1">最高 {topic.max_liked?.toLocaleString()} 赞</p>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ) : null}

          {/* 用户在关心什么 */}
          {industry_deep?.core_demands?.length ? (
            <div className="mb-12">
              <h3 className="text-base font-semibold text-[#111] mb-1">用户真正在意什么</h3>
              <p className="text-xs text-[#aaa] mb-4">从大量笔记和评论里提炼出来的，用户反复提到的需求</p>
              <div className="space-y-3">
                {industry_deep.core_demands.map((d, i) => (
                  <div key={i} className="bg-white rounded-xl border border-[#f0f0f0] px-5 py-4 flex gap-4">
                    <span className="text-xs font-mono text-[#ccc] shrink-0 mt-0.5">{i + 1}</span>
                    <p className="text-sm text-[#333] leading-relaxed">"{d}"</p>
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          {/* 爆文证据（相关 Top 5） */}
          {industry_deep?.viral_notes?.length ? (() => {
            const relevantNotes = industry_deep.viral_notes.filter(n => isRelevantNote(n.title));
            if (!relevantNotes.length) return null;
            return (
            <div>
              <h3 className="text-base font-semibold text-[#111] mb-1">高互动内容证据</h3>
              <p className="text-xs text-[#aaa] mb-4">以下是点赞最高的相关笔记，可以感受一下什么内容最能打动用户</p>
              <div className="space-y-2">
                {relevantNotes.slice(0, 5).map((note, i) => (
                  note.note_id ? (
                    <a key={note.note_id} href={xhsUrl(note.note_id)} target="_blank" rel="noopener noreferrer"
                      className="flex items-center gap-4 bg-white rounded-xl border border-[#f0f0f0] px-4 py-3 hover:border-[#bbb] transition-colors group">
                      <span className="text-xs text-[#ddd] font-mono w-4 shrink-0">{i + 1}</span>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm text-[#1a6fa8] group-hover:underline line-clamp-1">{note.title || "无标题"}</p>
                        <p className="text-xs text-[#aaa] mt-0.5">@{note.author_nickname} · {note.note_type === "video" ? "视频" : "图文"}</p>
                        {note.why_viral && <p className="text-xs text-[#666] mt-1">{note.why_viral}</p>}
                      </div>
                      <div className="text-right shrink-0">
                        <p className="text-sm font-bold text-[#111]">{note.liked_count?.toLocaleString()}</p>
                        <p className="text-xs text-[#aaa]">赞</p>
                      </div>
                    </a>
                  ) : (
                    <div key={i} className="flex items-center gap-4 bg-white rounded-xl border border-[#f0f0f0] px-4 py-3">
                      <span className="text-xs text-[#ddd] font-mono w-4 shrink-0">{i + 1}</span>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm text-[#333] line-clamp-1">{note.title || "无标题"}</p>
                        <p className="text-xs text-[#aaa] mt-0.5">@{note.author_nickname}</p>
                      </div>
                      <div className="text-right shrink-0">
                        <p className="text-sm font-bold text-[#111]">{note.liked_count?.toLocaleString()}</p>
                        <p className="text-xs text-[#aaa]">赞</p>
                      </div>
                    </div>
                  )
                ))}
                {relevantNotes.length > 5 && (
                  <p className="text-xs text-[#aaa] text-center pt-2">
                    共 {relevantNotes.length} 篇相关内容，更多见底部「全量数据」
                  </p>
                )}
              </div>
            </div>
            );
          })() : null}
        </section>

        {/* ── 第三屏：你的品牌现在什么位置 ── */}
        <section id="brand">
          <SectionTitle
            title="你的品牌现在什么位置"
            subtitle="这些数据来自小红书上所有提到你们品牌的内容和评论"
          />

          {/* 4个数字卡片 — 单列，每个有白话解读 */}
          <div className="space-y-4 mb-12">
            <div className="bg-white rounded-2xl border border-[#f0f0f0] px-6 py-5 flex items-center justify-between">
              <div>
                <p className="text-sm text-[#888] mb-1">品牌相关内容</p>
                <p className="text-xs text-[#aaa] leading-relaxed max-w-sm">
                  小红书上共有这么多篇内容和你们品牌有关系，都是用户自发发布的
                </p>
              </div>
              <div className="text-right shrink-0 ml-6">
                <p className="text-3xl font-bold text-[#111]">{note_stats.total_notes}</p>
                <p className="text-xs text-[#aaa]">篇</p>
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-[#f0f0f0] px-6 py-5 flex items-center justify-between">
              <div>
                <p className="text-sm text-[#888] mb-1">
                  <Term text="破圈内容" explain="被大量不认识你们品牌的人看到并点赞的笔记" />
                </p>
                <p className="text-xs text-[#aaa] leading-relaxed max-w-sm">
                  有这么多篇被大量陌生人看到并点赞，相当于{brandSummary.viral_count}次免费广告
                </p>
              </div>
              <div className="text-right shrink-0 ml-6">
                <p className="text-3xl font-bold text-[#111]">{brandSummary.viral_count}</p>
                <p className="text-xs text-[#aaa]">篇</p>
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-[#f0f0f0] px-6 py-5 flex items-center justify-between">
              <div>
                <p className="text-sm text-[#888] mb-1">用户留下的评论</p>
                <p className="text-xs text-[#aaa] leading-relaxed max-w-sm">
                  用户主动留下的真实反馈，是了解用户怎么看你们的最直接方式
                </p>
              </div>
              <div className="text-right shrink-0 ml-6">
                <p className="text-3xl font-bold text-[#111]">{brandComments.total}</p>
                <p className="text-xs text-[#aaa]">条</p>
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-[#f0f0f0] px-6 py-5 flex items-center justify-between">
              <div>
                <p className="text-sm text-[#888] mb-1">好评比例</p>
                <p className={`text-xs leading-relaxed max-w-sm ${sentimentColor}`}>
                  {sentimentLabel}
                </p>
              </div>
              <div className="text-right shrink-0 ml-6">
                <p className={`text-3xl font-bold ${sentimentColor}`}>{sentimentRatio}%</p>
                <p className="text-xs text-[#aaa]">正面评论</p>
              </div>
            </div>
          </div>

          {/* 用户在夸什么 */}
          <div className="mb-10">
            <h3 className="text-base font-semibold text-[#111] mb-1">用户在夸什么</h3>
            {brandCI?.positive_summary && (
              <p className="text-sm text-emerald-700 bg-emerald-50 rounded-xl px-4 py-3 mb-4 leading-relaxed">
                {brandCI.positive_summary}
              </p>
            )}
            {brandComments.positive_voices?.length ? (
              <div className="space-y-3">
                {brandComments.positive_voices.slice(0, 4).map((v, i) => (
                  <VoiceCard key={i} content={v.content} liked_count={v.liked_count} variant="positive" />
                ))}
              </div>
            ) : <p className="text-sm text-[#aaa]">暂无正面评论数据</p>}
          </div>

          {/* 用户在抱怨什么 */}
          <div className="mb-10">
            <h3 className="text-base font-semibold text-[#111] mb-1">用户在抱怨什么</h3>
            <p className="text-xs text-[#aaa] mb-3">这些是需要认真对待的信号，说明有用户体验不好</p>
            {brandCI?.negative_summary && (
              <p className="text-sm text-red-700 bg-red-50 rounded-xl px-4 py-3 mb-4 leading-relaxed">
                {brandCI.negative_summary}
              </p>
            )}
            {brandComments.negative_voices?.length ? (
              <div className="space-y-3">
                {brandComments.negative_voices.slice(0, 4).map((v, i) => (
                  <VoiceCard key={i} content={v.content} liked_count={v.liked_count} variant="negative" />
                ))}
              </div>
            ) : <p className="text-sm text-[#aaa]">暂无负面评论数据</p>}
          </div>

          {/* 需要关注的负面笔记 */}
          {note_stats.negative_notes?.length ? (
            <div>
              <h3 className="text-base font-semibold text-[#111] mb-1">这些笔记需要关注</h3>
              <p className="text-xs text-[#aaa] mb-4">有用户发了对你们品牌不满的内容，建议尽快处理</p>
              <div className="space-y-3">
                {note_stats.negative_notes
                  .sort((a, b) => new Date(b.published_at).getTime() - new Date(a.published_at).getTime())
                  .map((n) => (
                    <a key={n.id} href={xhsUrl(n.id)} target="_blank" rel="noopener noreferrer"
                      className="block bg-white rounded-xl border border-[#fecaca] px-5 py-4 hover:border-red-400 transition-colors">
                      <p className="text-sm font-medium text-[#111] line-clamp-2 mb-2">{n.title || "无标题"}</p>
                      <div className="flex items-center gap-3 text-xs text-[#aaa] mb-2">
                        <span>@{n.author_nickname}</span>
                        <span>👍 {n.liked_count}</span>
                        <span>{n.published_at?.slice(0, 10)}</span>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {n.negative_signals.map((sig, i) => (
                          <span key={i} className="text-xs bg-red-500 text-white px-2 py-0.5 rounded">{sig}</span>
                        ))}
                      </div>
                    </a>
                  ))}
              </div>
            </div>
          ) : null}
        </section>

        {/* ── 第四屏：我们发现了这些 ── */}
        <section id="opportunities">
          <SectionTitle
            title="我们发现了这些"
            subtitle={`从 ${totalNotes} 篇内容里挖掘出来的，别人还没注意到的内容机会`}
          />

          {freeOpportunities.length > 0 ? (
            <div className="space-y-8">
              {freeOpportunities.map((item, i) => (
                <div key={i} className="bg-white rounded-2xl border border-[#f0f0f0] border-l-4 border-l-blue-400 px-6 sm:px-8 py-7">
                  <p className="text-xs font-semibold text-blue-500 uppercase tracking-wider mb-2">机会 {i + 1}</p>
                  <h3 className="text-lg font-bold text-[#111] mb-5">"{item.title}"</h3>

                  <div className="space-y-4">
                    <div>
                      <p className="text-xs font-semibold text-[#999] uppercase tracking-wider mb-1.5">数据证据</p>
                      <p className="text-sm text-[#333] leading-relaxed">{item.evidence_data}</p>
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-[#999] uppercase tracking-wider mb-1.5">这意味着什么</p>
                      <p className="text-sm text-[#333] leading-relaxed">{item.evidence_text}</p>
                    </div>
                    <div className="bg-[#f9f9f9] rounded-xl px-4 py-3">
                      <p className="text-xs font-semibold text-[#999] uppercase tracking-wider mb-1.5">建议行动</p>
                      <p className="text-sm text-[#111] font-medium leading-relaxed">{item.action}</p>
                    </div>
                    {item.note_ids?.length ? (
                      <div>
                        <p className="text-xs text-[#aaa] mb-1.5">参考笔记</p>
                        <div className="flex flex-wrap gap-2">
                          {item.note_ids.slice(0, 3).map((nid) => {
                            const note = notes_index?.[nid];
                            return note ? (
                              <a key={nid} href={xhsUrl(nid)} target="_blank" rel="noopener noreferrer"
                                className="text-xs bg-[#f0f6ff] text-[#1a6fa8] px-3 py-1 rounded-full hover:underline">
                                {note.title?.slice(0, 15) || nid.slice(0, 8)}...
                              </a>
                            ) : null;
                          })}
                        </div>
                      </div>
                    ) : null}
                  </div>
                </div>
              ))}

              {opportunities && opportunities.total_count > freeOpportunities.length && (
                <div className="text-xs text-[#aaa] text-center">共 {opportunities.total_count} 个内容机会</div>
              )}
            </div>
          ) : (
            <div className="bg-white rounded-2xl border border-[#f0f0f0] px-6 py-8 text-center text-[#aaa] text-sm">
              暂无机会数据，请重新生成报告
            </div>
          )}
        </section>

        {/* ── 第五屏：接下来可以做什么 ── */}
        <section id="actions">
          <SectionTitle
            title="接下来可以做什么"
            subtitle="基于以上发现，我们给出最重要的行动建议"
          />

          {/* 建议：单列，每类限2条免费 */}
          {insight_recommendations && (
            <div className="space-y-10 mb-12">
              {[
                { key: "投放建议" as const, label: "怎么做内容投放", desc: "什么类型的内容值得推广" },
                { key: "负面管理建议" as const, label: "怎么处理差评", desc: "如何应对用户的负面反馈" },
                { key: "账号运营建议" as const, label: "账号怎么运营", desc: "日常发内容的建议" },
              ].map(({ key, label, desc }) => {
                const items = insight_recommendations[key] || [];
                return (
                  <div key={key}>
                    <h3 className="text-base font-semibold text-[#111] mb-1">{label}</h3>
                    <p className="text-xs text-[#aaa] mb-4">{desc}</p>
                    <div className="space-y-4">
                      {items.map((item, i) => (
                        <div key={i} className="bg-white rounded-xl border border-[#f0f0f0] px-5 py-5">
                          <div className="flex items-start gap-3 mb-3">
                            <span className={`text-xs px-2 py-0.5 rounded-full shrink-0 mt-0.5 ${
                              item.priority === "high" ? "bg-red-50 text-red-600" :
                              item.priority === "medium" ? "bg-amber-50 text-amber-700" : "bg-[#f5f5f5] text-[#666]"
                            }`}>
                              {item.priority === "high" ? "优先做" : item.priority === "medium" ? "可以做" : "备选"}
                            </span>
                            <p className="text-sm font-semibold text-[#111]">{item.title}</p>
                          </div>
                          <p className="text-sm text-[#555] leading-relaxed mb-3">{item.detail}</p>
                          {item.evidence && (
                            <p className="text-xs text-[#888] bg-[#fafafa] rounded-lg px-3 py-2 leading-relaxed">依据：{item.evidence}</p>
                          )}
                          {item.note_ids?.length ? (
                            <div className="flex flex-wrap gap-2 mt-3">
                              {item.note_ids.slice(0, 2).map((nid) => {
                                const note = notes_index?.[nid];
                                return note ? (
                                  <a key={nid} href={xhsUrl(nid)} target="_blank" rel="noopener noreferrer"
                                    className="text-xs bg-[#f0f6ff] text-[#1a6fa8] px-2.5 py-1 rounded-full hover:underline">
                                    参考：{note.title?.slice(0, 12) || nid.slice(0, 8)}...
                                  </a>
                                ) : null;
                              })}
                            </div>
                          ) : null}
                        </div>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* 达人名单 */}
          {industry_deep?.hot_kols?.length ? (
            <div>
              <h3 className="text-base font-semibold text-[#111] mb-1">值得关注的达人</h3>
              <p className="text-xs text-[#aaa] mb-4">这些达人在相关话题上有不错的表现，可以考虑合作</p>
              <div className="space-y-3">
                {industry_deep.hot_kols.map((kol, i) => (
                  <div key={kol.author_id || i} className="bg-white rounded-xl border border-[#f0f0f0] px-5 py-4 flex items-start gap-4">
                    <span className="text-sm text-[#ccc] font-mono w-5 shrink-0 mt-0.5">{i + 1}</span>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-3 mb-1">
                        <span className="font-semibold text-[#111]">@{kol.author_nickname}</span>
                        <span className="text-xs text-[#aaa]">{kol.note_count} 篇 · 总赞 {kol.total_liked?.toLocaleString()}</span>
                      </div>
                      {kol.style_summary && <p className="text-xs text-[#666] mb-2">{kol.style_summary}</p>}
                      {kol.top_note_id && (
                        <a href={xhsUrl(kol.top_note_id)} target="_blank" rel="noopener noreferrer"
                          className="text-xs text-[#1a6fa8] hover:underline">查看最热笔记 →</a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </section>

        {/* ── 第六屏：附件 ── */}
        <section id="appendix">
          <SectionTitle
            title="全量数据"
            subtitle={`所有采集到的 ${allNotes.length} 篇笔记，按发布时间从新到旧排列`}
          />
          <div className="bg-white rounded-2xl border border-[#f0f0f0] overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse min-w-[560px]">
                <thead>
                  <tr className="bg-[#f9f9f9]">
                    <th className="border border-[#f0f0f0] px-4 py-3 text-left text-[#999] font-medium">标题</th>
                    <th className="border border-[#f0f0f0] px-4 py-3 text-left text-[#999] font-medium">作者</th>
                    <th className="border border-[#f0f0f0] px-4 py-3 text-center text-[#999] font-medium">类型</th>
                    <th className="border border-[#f0f0f0] px-4 py-3 text-center text-[#999] font-medium">点赞</th>
                    <th className="border border-[#f0f0f0] px-4 py-3 text-center text-[#999] font-medium">收藏</th>
                    <th className="border border-[#f0f0f0] px-4 py-3 text-center text-[#999] font-medium">发布日期</th>
                  </tr>
                </thead>
                <tbody>
                  {allNotes.map((note) => (
                    <tr key={note.id} className="hover:bg-[#fafafa]">
                      <td className="border border-[#f0f0f0] px-4 py-2.5 max-w-[220px]">
                        <a href={xhsUrl(note.id)} target="_blank" rel="noopener noreferrer"
                          className="text-[#1a6fa8] hover:underline line-clamp-2">{note.title || "无标题"}</a>
                      </td>
                      <td className="border border-[#f0f0f0] px-4 py-2.5 text-[#555]">@{note.author_nickname}</td>
                      <td className="border border-[#f0f0f0] px-4 py-2.5 text-center text-[#555]">
                        {note.note_type === "video" ? "视频" : "图文"}
                      </td>
                      <td className="border border-[#f0f0f0] px-4 py-2.5 text-center font-medium text-[#111]">{note.liked_count}</td>
                      <td className="border border-[#f0f0f0] px-4 py-2.5 text-center text-[#555]">{note.collected_count}</td>
                      <td className="border border-[#f0f0f0] px-4 py-2.5 text-center text-[#999]">{note.published_at?.slice(0, 10)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </section>

      </div>
    </div>
  );
}
