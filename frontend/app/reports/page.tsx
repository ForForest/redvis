"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

interface TaskItem {
  id: string;
  brand_keywords: string[];
  competitor_keywords: string[];
  status: string;
  created_at: string;
  completed_at: string;
}

export default function ReportsListPage() {
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [loading, setLoading] = useState(true);
  const router = useRouter();

  useEffect(() => {
    fetch("/api/reports")
      .then(r => r.json())
      .then(data => { setTasks(Array.isArray(data) ? data : []); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-white">
      <header className="border-b border-[#e5e5e5] px-6 py-4 flex items-center gap-4">
        <a href="/" className="text-sm font-semibold text-[#111]">Redvis</a>
        <span className="text-[#ccc]">/</span>
        <span className="text-sm text-[#999]">历史报告</span>
      </header>

      <div className="max-w-2xl mx-auto px-4 py-10">
        <h1 className="text-xl font-bold text-[#111] mb-6">历史报告</h1>

        {loading ? (
          <p className="text-sm text-[#999]">加载中...</p>
        ) : tasks.length === 0 ? (
          <div className="text-center py-16 text-[#bbb]">
            <p className="text-sm mb-4">暂无报告</p>
            <a href="/" className="text-sm text-[#111] underline underline-offset-2">开始第一次分析 →</a>
          </div>
        ) : (
          <div className="space-y-3">
            {tasks.map(t => (
              <button key={t.id} onClick={() => router.push(`/reports/${t.id}`)}
                className="w-full text-left border border-[#e5e5e5] rounded-xl p-5 hover:border-[#bbb] hover:shadow-sm transition-all">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap gap-1.5 mb-2">
                      {t.brand_keywords.map(k => (
                        <span key={k} className="text-xs bg-[#111] text-white px-2.5 py-0.5 rounded-full font-medium">{k}</span>
                      ))}
                      {t.competitor_keywords.map(k => (
                        <span key={k} className="text-xs bg-[#f5f5f4] text-[#555] px-2.5 py-0.5 rounded-full">竞品: {k}</span>
                      ))}
                    </div>
                    <p className="text-xs text-[#bbb]">
                      {new Date(t.created_at).toLocaleDateString("zh-CN", { year: "numeric", month: "long", day: "numeric", hour: "2-digit", minute: "2-digit" })}
                    </p>
                  </div>
                  <span className="text-xs text-blue-600 flex-shrink-0 mt-1">查看报告 →</span>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
