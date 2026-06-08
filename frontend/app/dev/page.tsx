"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

// ⚠️ 内部测试入口，禁止向用户暴露
export default function DevPage() {
  const router = useRouter();
  const [brand, setBrand] = useState("测试品牌");
  const [competitor, setCompetitor] = useState("竞品A");
  const [custom, setCustom] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit() {
    if (!brand.trim()) return;
    setLoading(true);
    setError("");
    try {
      const res = await fetch("/api/tasks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: "dev@redvis.test",
          brand_keywords: [brand.trim()],
          competitor_keywords: competitor.trim() ? [competitor.trim()] : [],
          sample_size: 3,
          custom_requirements: custom || null,
          dev: true,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);
      router.push(`/tasks/${data.task_id}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "提交失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#fffbe8] flex flex-col items-center justify-center px-4">
      <div className="w-full max-w-sm">
        {/* Warning banner */}
        <div className="mb-6 bg-amber-100 border border-amber-300 rounded-xl px-4 py-3 text-xs text-amber-800 font-medium">
          ⚠️ 内部测试模式 · 仅抓 3 篇 · 跳过激活校验 · 请勿分享此链接
        </div>

        <div className="bg-white rounded-2xl border border-[#e5e5e5] shadow-sm p-6 space-y-4">
          <h1 className="text-base font-semibold text-[#111]">Dev 快速测试</h1>

          <div>
            <label className="block text-xs text-[#999] mb-1.5">品牌关键词</label>
            <input
              type="text"
              value={brand}
              onChange={(e) => setBrand(e.target.value)}
              className="w-full border border-[#e0e0e0] rounded-xl px-3 py-2.5 text-sm focus:outline-none focus:border-[#111] transition-colors"
            />
          </div>

          <div>
            <label className="block text-xs text-[#999] mb-1.5">竞品关键词（可选）</label>
            <input
              type="text"
              value={competitor}
              onChange={(e) => setCompetitor(e.target.value)}
              className="w-full border border-[#e0e0e0] rounded-xl px-3 py-2.5 text-sm focus:outline-none focus:border-[#111] transition-colors"
            />
          </div>

          <div>
            <label className="block text-xs text-[#999] mb-1.5">自定义需求（可选）</label>
            <textarea
              value={custom}
              onChange={(e) => setCustom(e.target.value)}
              rows={2}
              className="w-full border border-[#e0e0e0] rounded-xl px-3 py-2.5 text-sm focus:outline-none focus:border-[#111] transition-colors resize-none"
            />
          </div>

          {error && <p className="text-xs text-red-500">{error}</p>}

          <button
            onClick={handleSubmit}
            disabled={loading || !brand.trim()}
            className="w-full bg-amber-500 text-white rounded-xl py-2.5 text-sm font-semibold hover:bg-amber-600 disabled:opacity-40 transition-all"
          >
            {loading ? "提交中..." : "立即测试（3篇）"}
          </button>

          <p className="text-xs text-center text-[#bbb]">
            任务执行完后自动跳转报告页
          </p>
        </div>
      </div>
    </div>
  );
}
