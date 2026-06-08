"use client";

import Link from "next/link";
import { useEffect, useState, use, useRef } from "react";
import { useRouter } from "next/navigation";

interface Step {
  time: string;
  message: string;
  type: "info" | "error";
}

interface Task {
  id: string;
  status: "pending" | "running" | "completed" | "failed";
  brand_keywords: string[];
  competitor_keywords: string[];
  email: string;
  sample_size: number;
  task_type?: string;
  progress: { steps: Step[]; counts: Record<string, number>; pct?: number; current_step?: string };
}

const DEPTH_LABEL: Record<number, { label: string; est: string }> = {
  2:   { label: "测试",  est: "约 2 分钟" },
  10:  { label: "快速",  est: "约 10 分钟" },
  50:  { label: "标准",  est: "约 25 分钟" },
  200: { label: "深度",  est: "约 60 分钟" },
};

function LogPanel({ steps, isRunning }: { steps: Step[]; isRunning: boolean }) {
  const bottomRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [steps.length]);

  return (
    <div className="bg-white/30 backdrop-blur-sm rounded-2xl border border-white/60 overflow-hidden">
      <div className="px-5 py-3 border-b border-white/40">
        <span className="text-xs font-semibold text-[#888] uppercase tracking-wider">执行日志</span>
      </div>
      <div className="p-5 space-y-2 min-h-[100px] max-h-56 overflow-y-auto">
        {steps.length === 0 ? (
          <p className="text-sm text-[#bbb]">等待后端启动...</p>
        ) : (
          steps.map((s, i) => (
            <div key={i} className="flex items-start gap-3">
              <span className="text-[#bbb] font-mono text-xs flex-shrink-0 mt-0.5 w-10">{s.time}</span>
              <span className={`text-xs ${s.type === "error" ? "text-red-500" : "text-[#555]"}`}>{s.message}</span>
            </div>
          ))
        )}
        {isRunning && (
          <div className="flex items-center gap-1.5 pt-1">
            {[0, 1, 2].map((i) => (
              <div key={i} className="w-1.5 h-1.5 rounded-full bg-blue-400 animate-bounce" style={{ animationDelay: `${i * 0.15}s` }} />
            ))}
          </div>
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}

// ── 海浪背景（与主页一致）─────────────────────────────────────────────────────
function FlowBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d")!;
    let raf: number;

    function resize() {
      canvas!.width = window.innerWidth;
      canvas!.height = window.innerHeight;
    }
    resize();
    window.addEventListener("resize", resize);

    const waves = [
      { A: 0.045, freq: 1.2,  speed: 0.18, yRatio: 0.62, color: "rgba(186,220,246,0.55)" },
      { A: 0.035, freq: 1.8,  speed: 0.24, yRatio: 0.68, color: "rgba(163,207,241,0.45)" },
      { A: 0.055, freq: 0.9,  speed: 0.14, yRatio: 0.74, color: "rgba(143,195,236,0.50)" },
      { A: 0.028, freq: 2.2,  speed: 0.30, yRatio: 0.80, color: "rgba(120,180,228,0.60)" },
      { A: 0.040, freq: 1.5,  speed: 0.20, yRatio: 0.88, color: "rgba(96,163,220,0.70)" },
    ];

    function draw() {
      const t = performance.now() / 1000;
      const W = canvas!.width, H = canvas!.height;
      ctx.clearRect(0, 0, W, H);

      const sky = ctx.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0,   "#f0f7ff");
      sky.addColorStop(0.5, "#deeefa");
      sky.addColorStop(1,   "#c8e4f5");
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, W, H);

      for (const wave of waves) {
        const baseY = wave.yRatio * H;
        const amp   = wave.A * H;
        ctx.beginPath();
        ctx.moveTo(0, H);
        for (let x = 0; x <= W; x += 3) {
          const y = baseY
            + Math.sin(x * wave.freq * (Math.PI * 2) / W + t * wave.speed) * amp
            + Math.sin(x * wave.freq * 0.6 * (Math.PI * 2) / W - t * wave.speed * 0.7) * amp * 0.4;
          ctx.lineTo(x, y);
        }
        ctx.lineTo(W, H);
        ctx.closePath();
        ctx.fillStyle = wave.color;
        ctx.fill();
      }

      raf = requestAnimationFrame(draw);
    }
    draw();

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
    };
  }, []);

  return (
    <canvas ref={canvasRef} className="fixed inset-0 w-full h-full pointer-events-none" style={{ zIndex: 0 }} />
  );
}

export default function TaskPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const [task, setTask] = useState<Task | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let timer: ReturnType<typeof setInterval>;

    async function fetchTask() {
      try {
        const res = await fetch(`/api/tasks/${id}`);
        if (!res.ok) { setError("任务不存在"); return; }
        const data = await res.json();
        setTask(data);
        if (data.status === "completed") {
          clearInterval(timer);
          let reportPath = `/reports/${id}`;
          if (data.task_type === "monitor") {
            reportPath = `/reports/${id}/monitor`;
          } else if (data.task_type === "growth") {
            reportPath = `/reports/${id}/growth`;
          } else if (data.task_type === "insight") {
            reportPath = `/reports/${id}/insight`;
          }
          setTimeout(() => router.push(reportPath), 1200);
        } else if (data.status === "failed") {
          clearInterval(timer);
        }
      } catch {
        setError("获取任务状态失败");
      }
    }

    fetchTask();
    timer = setInterval(fetchTask, 2500);
    return () => clearInterval(timer);
  }, [id, router]);

  if (error) return (
    <div className="min-h-screen flex items-center justify-center text-red-500">
      <FlowBackground />
      <span className="relative z-10">{error}</span>
    </div>
  );

  if (!task) return (
    <div className="min-h-screen flex items-center justify-center text-[#999] text-sm">
      <FlowBackground />
      <span className="relative z-10">加载中...</span>
    </div>
  );

  const steps = task.progress?.steps || [];
  const isRunning = task.status === "running" || task.status === "pending";
  const isCompleted = task.status === "completed";
  const isFailed = task.status === "failed";
  const depthInfo = DEPTH_LABEL[task.sample_size] || { label: "标准", est: "约 25 分钟" };
  // 优先用后端写入的 pct，fallback 到步骤数估算
  const progressPct = isCompleted ? 100 : isFailed ? 0 : (task.progress?.pct ?? Math.min(88, steps.length * 8));
  const currentStep = task.progress?.current_step || (steps.length > 0 ? steps[steps.length - 1].message : "");

  return (
    <div className="min-h-screen relative">
      <FlowBackground />

      {/* Nav */}
      <header className="relative z-10 px-8 py-5 flex items-center gap-3">
        <Link href="/" className="text-base font-bold tracking-tight text-[#111]">Redvis</Link>
        <span className="text-xs text-[#999] border border-[#ddd] rounded-md px-1.5 py-0.5 bg-white/50 backdrop-blur-sm">Beta</span>
        <Link href="/" className="ml-auto text-xs text-[#777] hover:text-[#111] transition-colors">返回首页</Link>
      </header>

      <div className="relative z-10 flex items-center justify-center min-h-[calc(100vh-72px)] px-4 py-8">
        <div className="bg-white/40 backdrop-blur-2xl rounded-3xl border border-white/70 shadow-2xl p-10 w-full max-w-lg">

          {/* 状态标题 */}
          <div className="flex items-center gap-3 mb-5">
            {isRunning && (
              <div className="relative w-3 h-3 flex-shrink-0">
                <div className="absolute inset-0 rounded-full bg-blue-500 animate-ping opacity-60" />
                <div className="relative w-3 h-3 rounded-full bg-blue-500" />
              </div>
            )}
            {isCompleted && <div className="w-3 h-3 rounded-full bg-emerald-500 flex-shrink-0" />}
            {isFailed && <div className="w-3 h-3 rounded-full bg-red-500 flex-shrink-0" />}
            <h1 className="text-xl font-bold text-[#111]">
              {isCompleted ? "分析完成 🎉" : isFailed ? "分析失败" : "正在分析中..."}
            </h1>
          </div>

          {/* 关键词标签 */}
          <div className="flex flex-wrap gap-2 mb-6">
            {task.brand_keywords.map((k) => (
              <span key={k} className="text-sm bg-[#111] text-white px-3 py-1 rounded-full font-medium">{k}</span>
            ))}
            {task.competitor_keywords.map((k) => (
              <span key={k} className="text-sm bg-white/60 text-[#555] px-3 py-1 rounded-full border border-white/80 backdrop-blur-sm">竞品: {k}</span>
            ))}
          </div>

          {/* 进度条 */}
          <div className="mb-2">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs text-[#999]">
                {isRunning && currentStep ? currentStep : isCompleted ? "报告已生成" : isFailed ? "分析失败" : "等待启动"}
              </span>
              <span className="text-xs font-mono text-[#bbb]">{progressPct}%</span>
            </div>
            <div className="h-1.5 bg-white/50 rounded-full overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-700"
                style={{
                  width: `${progressPct}%`,
                  background: isCompleted ? "#10b981" : isFailed ? "#ef4444" : "linear-gradient(90deg,#6366f1,#3b82f6)",
                }}
              />
            </div>
          </div>

          <p className="text-xs text-[#999] mb-8">
            {isRunning && `${depthInfo.label}模式 · 预计${depthInfo.est}完成，完成后自动跳转`}
            {isCompleted && <span className="text-emerald-600">报告已生成，正在跳转...</span>}
            {isFailed && <span className="text-red-500">分析失败，请返回重新提交</span>}
          </p>

          {/* 执行日志 */}
          <LogPanel steps={steps} isRunning={isRunning} />

          {isFailed && (
            <Link href="/" className="mt-5 block text-center text-sm text-[#555] hover:text-[#111] transition-colors">
              ← 返回重新提交
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
